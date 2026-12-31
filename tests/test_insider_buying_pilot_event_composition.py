"""Invented source/reference-only causal tests; no data, QC or outcomes.

The full census and both temporal sources are made by their real upstream
factories. Every original parent is reparsed; no evidence seal is reminted.
Weekday fixtures are not authenticated exchange-calendar evidence.
"""
from dataclasses import replace
from decimal import Decimal, localcontext
import csv
import hashlib
import io
import json
import re
import zipfile

import pytest

from data.hashing import hash_bytes, hash_payload

pytest.importorskip("fcntl", reason="IBWIN-CR01: POSIX custody support; Windows custody port deferred")
from research import insider_buying_pilot_event_composition as m
from test_insider_buying_pilot_production_composition import (
    ingredients as original_ingredients, _registration_inputs, _source,
)
from test_insider_buying_pilot_sec_roster import corpus as roster_corpus, _manifest
from test_insider_buying_backtest_source_stream import _record
from test_insider_buying_backtest_evidence_pipeline import make_pipeline_fixture
from test_insider_buying_backtest_event_clock import listing_evidence
from test_insider_buying_pilot_2021_2025 import _entry


@pytest.fixture(scope="module")
def ingredients(original_ingredients, roster_corpus):
    _, images, _ = roster_corpus
    pure = m.pilot.roster.selector.pure
    changed = []
    for image in images:
        if image.period != "2023Q1":
            changed.append(image)
            continue
        sink = io.BytesIO()
        with zipfile.ZipFile(io.BytesIO(image.raw_bytes)) as old, zipfile.ZipFile(sink, "w", compression=zipfile.ZIP_DEFLATED) as new:
            for name in old.namelist():
                raw = old.read(name)
                if name == "SUBMISSION.tsv":
                    headers = next(csv.reader(io.StringIO(raw.decode()), delimiter="\t"))
                    text = io.StringIO(newline="")
                    writer = csv.writer(text, delimiter="\t", lineterminator="\n")
                    writer.writerow(headers)
                    forms = ("3", "3/A", "4", "4", "4", "4", "4/A", "5", "5/A")
                    for ordinal, form in enumerate(forms, 1):
                        values = dict.fromkeys(headers, "")
                        values.update(ACCESSION_NUMBER=f"0000000001-23-{ordinal:06d}", DOCUMENT_TYPE=form,
                            FILING_DATE="18-JAN-2023" if ordinal == 6 else "13-JAN-2023",
                            ISSUERCIK="0000000003", ISSUERNAME="Invented Issuer", ISSUERTRADINGSYMBOL="T00")
                        writer.writerow([values[name] for name in headers])
                    raw = text.getvalue().encode()
                new.writestr(name, raw)
        changed.append(pure.QuarterArchive(image.period, sink.getvalue()))
    images = tuple(changed)
    manifest = _manifest(images)
    bindings = pure.census._manifest_bindings(manifest)
    profile = pure.build_retained_82q_schema_profile_candidate()
    quarters = tuple(pure.census._census_quarter(image.raw_bytes, binding)
                     for image, binding in zip(images, bindings, strict=True))
    headers = tuple(pure.headers._quarter_headers(image.raw_bytes, image.period, profile) for image in images)
    census = pure._census_receipt(quarters, hash_bytes(manifest), len(manifest), True)
    header = pure._header_receipt(headers, census.sha256, True)
    selected = pure.select_affected_quarters(intake_manifest_raw=manifest, expected_manifest_sha256=hash_bytes(manifest),
        quarter_inputs=iter(images), expected_census_sha256=census.sha256,
        expected_header_preflight_sha256=header.sha256, fixture_only=True).to_payload()
    selected["fixture_only"] = False  # Existing selector-control fixture shape, never a production roster.
    selection = m._raw(selected)
    rows = []
    roster = m.pilot.roster.derive_pilot_sec_roster(intake_manifest_raw=manifest,
        expected_manifest_sha256=hash_bytes(manifest), selection_raw=selection,
        expected_selection_sha256=hash_bytes(selection),
        quarter_inputs=iter(image for image in images if image.period in m.pilot.roster.CONTEXT_PERIODS),
        consume_row=rows.append, fixture_only=True)
    arguments = {**original_ingredients[0], "full_census": roster,
        "trust_roots": replace(original_ingredients[0]["trust_roots"], full_census_sha256=roster.sha256)}
    return arguments, rows


@pytest.fixture(scope="module")
def registered(ingredients):
    return m.pilot.bind_pilot_production_registration(**_registration_inputs(ingredients))


def _pair(ingredients, registered, *, entry="2023-01-13", stamps=None, shares=None, transaction_days=None, holdings=None,
          reference_edit=None, metadata_prior_listing=None):
    stamps = stamps or {}
    shares = shares or {}
    transaction_days = transaction_days or {}
    initial = _source(ingredients, entry=entry)
    if metadata_prior_listing is not None:
        context_raw = m._raw(_entry(ingredients[0]["pilot_plan"], entry=entry,
                                   prior_listing=metadata_prior_listing))
        initial.update(entry_context_raw=context_raw, expected_entry_context_sha256=hash_bytes(context_raw))
    coverages = initial["window_coverages"]
    periods = tuple(coverage.to_payload()["period"] for coverage in coverages)
    declarations, records = [], []
    defaults = {3:"20230113080000", 4:"20230113090000", 5:"20230113091500", 6:"20230118101112", 7:"20230113170000"}
    for coverage in coverages:
        period = coverage.to_payload()["period"]
        digest = hashlib.sha256()
        count = 0
        for row in ingredients[1]:
            if row["period"] != period or row["form_type"] not in {"4", "4/A"}:
                continue
            ordinal = row["source_record_ordinal"]
            stamp = (stamps.get(ordinal, defaults.get(ordinal, row["filing_date"].replace("-", "") + "101112"))
                     if period == "2023Q1" else row["filing_date"].replace("-", "") + "101112")
            spec = row["form_type"], row["filing_date"], row["raw_issuer_cik"], row["accession_number"], stamp
            amount = str(shares.get(ordinal, 250)).encode()
            transaction_day = transaction_days.get(ordinal, "2023-01-13").encode()
            def change(raw, amount=amount, transaction_day=transaction_day):
                changed = raw.replace(b"<transactionShares><value>500</value>", b"<transactionShares><value>" + amount + b"</value>").replace(
                    b"<transactionDate><value>2023-01-18</value>", b"<transactionDate><value>2023-01-13</value>")
                if holdings is not None:
                    changed = re.sub(rb"(<sharesOwnedFollowingTransaction><value>)[0-9]+", rb"\g<1>" + holdings, changed)
                return changed.replace(b"<transactionDate><value>2023-01-13</value>",
                    b"<transactionDate><value>" + transaction_day + b"</value>")
            record = _record(period, spec, raw_change=change)
            records.append(record)
            digest.update(record.entry_bytes + b"\n")
            count += 1
        declarations.append({"period": period, "coverage_sha256": coverage.sha256, "parent_count": count,
                             "ordered_parent_inventory_sha256": digest.hexdigest()})
    scope = m.pilot.compose_v2_scope_coverage(coverages, periods)
    population = m._raw({"schema":"insider-backtest-source-population-v2", "trust_scope":"fixture",
        "origin":"invented-complete-submission", "scope_sha256":scope.sha256,
        "expected_periods":list(periods), "quarters":declarations})
    plan = ingredients[0]["pilot_plan"].to_payload()
    days = [row["session"] for row in plan["calendar_sessions"]]
    index = days.index(entry)
    opening = plan["calendar_sessions"][index]["open_utc"]
    assessment = m.pilot.pilot.assess_entry_context(plan=ingredients[0]["pilot_plan"],
        metadata_raw=initial["entry_context_raw"], expected_metadata_sha256=initial["expected_entry_context_sha256"]).to_payload()
    source_args = dict(coverages=coverages, expected_periods=periods, population_manifest=population,
        population_sha256=hash_bytes(population), trust_scope="fixture",
        lookback_start_session=days[index-30], decision_session=entry)
    before_source = m.source_factory.build_stream_source_evidence(**source_args, parent_records=iter(records),
        decision_cutoff_utc=assessment["moo_prerequisite_cutoff_utc"])
    after_source = m.source_factory.build_stream_source_evidence(**source_args, parent_records=iter(records), decision_cutoff_utc=opening)
    entry_source = m.pilot.compose_pilot_entry_source(registration=registered, source_evidence=before_source,
        window_coverages=coverages, entry_context_raw=initial["entry_context_raw"],
        expected_entry_context_sha256=initial["expected_entry_context_sha256"])
    calendar = m._raw({"schema":"insider-backtest-calendar-v1", "trust_scope":"fixture", "sessions":plan["calendar_sessions"]})
    master = json.loads(make_pipeline_fixture({"stocks":4,"members":1})["security_master"])
    for offset, mapping in enumerate(master["mappings"]):
        mapping.update(issuer_cik="0000000003" if offset == 0 else f"{1000+offset:010d}",
            mapping_first_session="2010-01-04", mapping_last_session="2027-01-01", knowledge_at_utc="2010-01-01T00:00:00Z")
    master["source_exclusions"] = [{"issuer_cik":"0000000001", "security_class":"common_stock", "country":"CA", "reason":"non_us_security"}]
    master_raw = m._raw(master)
    context_rows = []
    for mapping in master["mappings"]:
        evidence = listing_evidence(mapping["qc_symbol_id"], "2010-01-04", published="2010-01-01T00:00:00Z", knowledge="2010-01-01T00:00:00Z")
        history = [{"session":day["session"], "raw_close_usd":"10", "volume_shares":"200000", "knowledge_at_utc":day["close_utc"]}
                   for day in plan["calendar_sessions"][index-60:index]]
        context_rows.append({"qc_symbol_id":mapping["qc_symbol_id"], "history":history,
            "first_listing_evidence":evidence, "first_listing_evidence_sha256":hash_payload(evidence)})
    context = {"schema":"insider-stock-context-v3", "trust_scope":"fixture", "calendar_sha256":hash_bytes(calendar),
               "decision_session":entry, "rows":context_rows}
    reference = {"schema":m.REFERENCE_SCHEMA, "trust_scope":"fixture", "calendar_sha256":hash_bytes(calendar),
        "security_master_sha256":hash_bytes(master_raw), "entry_session":entry,
        "knowledge_at_utc":plan["calendar_sessions"][index-1]["close_utc"], "regime":"bull",
        "eligible_control_security_ids":[row["qc_symbol_id"] for row in master["mappings"]],
        "stock_context":context, "stock_context_sha256":hash_payload(context)}
    if reference_edit:
        reference_edit(reference)
    reference_raw = m._raw(reference)
    exceptions = m._raw({"schema":"insider-common-equity-exceptions-v2", "trust_scope":"fixture", "exceptions":[]})
    roots = m.PilotEventTrustRoots("fixture", entry_source.sha256, after_source.sha256,
        hash_bytes(master_raw), hash_bytes(calendar), hash_bytes(exceptions), hash_bytes(reference_raw), "e"*64)
    return dict(entry_source=entry_source, first_open_source=after_source, security_master_raw=master_raw,
        calendar_raw=calendar, common_equity_exceptions_raw=exceptions, entry_reference_raw=reference_raw, trust_roots=roots)


def test_real_causal_lot_threshold_snapshot_is_composed(ingredients, registered):
    arguments = _pair(ingredients, registered)
    result = m.compose_pilot_entry_events(**arguments)
    summary = result.to_payload()
    assert summary["disposition"] == "SOURCE_EVENTS_MOO_COMPATIBLE"
    assert summary["canonical_event_count"] == summary["canonical_counts"]["economic_lots_at_target"] == 1
    assert summary["source_submission_count"] == 15
    assert summary["all_six_form_source_counts"] == {"3":2,"3/A":2,"4":5,"4/A":2,"5":2,"5/A":2}
    assert summary["relevant_original_count"] == 7
    event = result.compatible_events()[0]
    assert event["entry_session"] == "2023-01-13" and event["available_at_utc"] == "2023-01-13T14:15:00Z"
    lot = result.event_lineage()[0]["payload"]["lots"][0]
    assert lot["purchase_value_usd"] == "75000" and len(lot["member_event_ids"]) == 3
    assert lot["first_threshold_at_utc"] == "2023-01-13T14:00:00Z"
    with localcontext(m.base.formula._new_decimal_context()):
        assert Decimal(event["score"]) == m.base.formula._event_formula(Decimal(75000), 0)[2]
    assert summary["asof_future_parent_count"] == summary["canonical_future_parent_count"] == 2
    assert summary["backtesting_ready"] is summary["old_full_study_manifest_seal_created"] is False
    assert summary["event_clock_basis"] == "SEC_ACCEPTANCE_MODEL"
    assert summary["historical_public_known_by_verified_here"] is False
    assert summary["research_looks_consumed"] == summary["qc_jobs"] == summary["backtests"] == 0


def test_distinct_lots_merge_one_issuer_entry_with_sum_of_frozen_log_scores(ingredients, registered):
    result = m.compose_pilot_entry_events(**_pair(ingredients, registered, shares={3:500}, transaction_days={3:"2023-01-12"}))
    assert result.to_payload()["canonical_event_count"] == 1
    assert result.to_payload()["canonical_counts"]["economic_lots_at_target"] == 2
    lots = result.event_lineage()[0]["payload"]["lots"]
    assert sorted(lot["transaction_date"] for lot in lots) == ["2023-01-12", "2023-01-13"]
    assert all(Decimal(lot["purchase_value_usd"]) == 50000 for lot in lots)
    with localcontext(m.base.formula._new_decimal_context()):
        expected = 2 * m.base.formula._event_formula(Decimal(50000), 0)[2]
        assert Decimal(result.compatible_events()[0]["score"]) == expected
        assert expected != m.base.formula._event_formula(Decimal(100000), 0)[2]


def test_ambient_decimal_context_cannot_change_causal_values_or_scores(ingredients, registered):
    arguments = _pair(ingredients, registered)
    expected = m.compose_pilot_entry_events(**arguments).canonical_events()
    with localcontext() as arithmetic:
        arithmetic.prec = 2
        observed = m.compose_pilot_entry_events(**arguments).canonical_events()
    assert observed == expected


@pytest.mark.parametrize("stamps,shares", [({5:"20230113092900"}, {}),
    ({5:"20230113092900"}, {3:240,4:240}), ({7:"20230113092900"}, {})])
def test_post_moo_addition_threshold_or_amendment_refuses_whole_window_without_dropping(ingredients, registered, stamps, shares):
    result = m.compose_pilot_entry_events(**_pair(ingredients, registered, stamps=stamps, shares=shares))
    body = result.to_payload()
    assert body["disposition"] == "REFUSED_TEMPORAL_INCOMPATIBILITY"
    assert body["whole_window_refusal_reasons"] == ["canonical_lot_or_entry_changed_after_moo_cutoff"]
    assert body["events_silently_dropped_or_delayed"] is body["later_facts_admitted_as_tradeable_moo_features"] is False
    assert len(result.canonical_events()) == body["canonical_event_count"]
    with pytest.raises(m.PilotEventCompositionError, match="whole_window"):
        result.compatible_events()
    assert body["backtesting_ready"] is False


@pytest.mark.parametrize("ordinal", [5,7])
def test_exact_open_addition_or_amendment_cannot_rewrite_the_finalized_entry(ingredients, registered, ordinal):
    result = m.compose_pilot_entry_events(**_pair(ingredients, registered, stamps={ordinal:"20230113093000"}))
    assert result.to_payload()["disposition"] == "SOURCE_EVENTS_MOO_COMPATIBLE"
    lot = result.event_lineage()[0]["payload"]["lots"][0]
    assert lot["purchase_value_usd"] == ("50000" if ordinal == 5 else "75000")
    assert len(lot["member_event_ids"]) == (2 if ordinal == 5 else 3)


def test_exact_moo_addition_is_allowed_but_not_one_second_later(ingredients, registered):
    exact = m.compose_pilot_entry_events(**_pair(ingredients, registered, stamps={5:"20230113092800"}))
    assert exact.to_payload()["disposition"] == "SOURCE_EVENTS_MOO_COMPATIBLE"
    assert exact.compatible_events()[0]["available_at_utc"] == "2023-01-13T14:28:00Z"
    late = m.compose_pilot_entry_events(**_pair(ingredients, registered, stamps={5:"20230113092801"}))
    assert late.to_payload()["disposition"] == "REFUSED_TEMPORAL_INCOMPATIBILITY"


def test_first_threshold_exactly_at_open_schedules_next_open_not_current_entry(ingredients, registered):
    result = m.compose_pilot_entry_events(**_pair(ingredients, registered,
        stamps={5:"20230113093000"}, shares={3:200,4:200}))
    body = result.to_payload()
    assert body["disposition"] == "SOURCE_EVENTS_MOO_COMPATIBLE"
    assert body["canonical_event_count"] == body["provisional_event_count"] == 0
    assert body["canonical_counts"]["pending_first_opens_after_target"] == 1
    assert body["provisional_counts"]["below_threshold_lots"] == 1


def test_amendment_known_before_moo_is_conserved_zero_not_false_empty_source(ingredients, registered):
    result = m.compose_pilot_entry_events(**_pair(ingredients, registered, stamps={7:"20230113085900"}))
    body = result.to_payload()
    assert body["disposition"] == "SOURCE_EVENTS_MOO_COMPATIBLE" and body["canonical_event_count"] == 0
    assert body["canonical_exclusion_reason_counts"]["amendment_already_public_before_first_entry"] == 1
    assert body["canonical_exclusion_reason_counts"]["known_amendment_identity_retained_eligibility_not_evaluated"] == 2
    assert body["relevant_original_count"] == 7 and body["source_submission_count"] == 15


def test_under_threshold_never_invents_event_or_rounds_into_threshold(ingredients, registered):
    result = m.compose_pilot_entry_events(**_pair(ingredients, registered, shares={3:"166.6666666666666666",4:"166.6666666666666666",5:"166.6666666666666666"}))
    assert result.to_payload()["canonical_event_count"] == 0
    assert result.to_payload()["canonical_counts"]["below_threshold_lots"] == 1
    assert result.compatible_events() == []


def test_later_filing_of_consumed_lot_is_not_reset_or_retraded(ingredients, registered):
    result = m.compose_pilot_entry_events(**_pair(ingredients, registered, entry="2023-01-19"))
    body = result.to_payload()
    assert body["canonical_event_count"] == 0
    assert body["canonical_counts"]["late_members_not_reset_or_retraded"] == 1


def test_pre_source_facts_outside_target_preserve_complete_source_and_ordered_accounting(ingredients, registered):
    arguments = _pair(ingredients, registered, entry="2023-01-19",
                      stamps={3:"20230113091500",4:"20230113090000"},
                      transaction_days={3:"2022-09-30", 4:"2022-09-30"})
    result = m.compose_pilot_entry_events(**arguments)
    body = result.to_payload()
    assert body["disposition"] == "SOURCE_EVENTS_MOO_COMPATIBLE"
    assert body["canonical_event_count"] == body["provisional_event_count"] == 0
    assert body["source_submission_count"] == 15 and body["relevant_original_count"] == 7
    assert body["all_six_form_source_counts"] == {"3":2,"3/A":2,"4":5,"4/A":2,"5":2,"5/A":2}
    assert body["pre_source_target_relevance_policy"] == m.PRE_SOURCE_TARGET_RELEVANCE_POLICY
    assert body["historical_pre_source_lot_replay_or_carryin_used"] is False
    for prefix, source in (("provisional", arguments["entry_source"].source_evidence()),
                           ("canonical", arguments["first_open_source"])):
        rows = [row for row in source.transaction_rows()
                if row["issuer_cik"] == "0000000003" and row["transaction_date"] == "2022-09-30"]
        assert len(rows) == 2
        # The source census is ordinal ordered, whereas this projection is
        # acceptance ordered; the reversed timestamps make that observable.
        assert rows[0]["accepted_at_utc"] > rows[1]["accepted_at_utc"]
        descriptors = [{name:row[name] for name in
                       ("event_id", "transaction_sha256", "accepted_at_utc", "transaction_date")}
                       for row in sorted(rows, key=lambda row:row["accepted_at_utc"])]
        expected = hash_bytes(b"".join(m._raw(row) + b"\n" for row in descriptors))
        assert expected != hash_bytes(b"".join(m._raw(row) + b"\n" for row in reversed(descriptors)))
        assert body[prefix + "_counts"]["pre_source_facts_outside_target_first_open"] == 2
        assert body[prefix + "_exclusion_reason_counts"][m.base.LATE_PURCHASE_EXCLUSION] == 2
        assert body[prefix + "_pre_source_outside_target_rows_sha256"] == expected
        assert source.to_payload()["source_submission_count"] == body["source_submission_count"]
        assert len(source.quarter_receipts()) == 2
    assert body["canonical_amendment_eligibility_not_evaluated_count"] == 2
    assert body["canonical_exclusion_reason_counts"]["known_amendment_identity_retained_eligibility_not_evaluated"] == 2


def _late_and_pre_window_audit(body, view="canonical"):
    counts = body[view + "_exclusion_reason_counts"]
    assert m.base.PRE_WINDOW_PURCHASE_EXCLUSION not in counts
    return (counts.get(m.base.LATE_PURCHASE_EXCLUSION, 0),
            body[view + "_counts"]["pre_source_facts_outside_target_first_open"])


@pytest.mark.parametrize("shares", [{3:1}, {3:500}, {3:1,4:1,5:1}])
def test_target_relevant_pre_source_purchase_is_excluded_whatever_its_value(ingredients, registered, shares):
    # Unknown earlier members might have consumed this lot, or might combine
    # with a tiny current member to make its first crossing. Neither a zero
    # assumption nor the visible amount proves the historical state.
    result = m.compose_pilot_entry_events(**_pair(ingredients, registered, shares=shares, transaction_days={3:"2022-09-30"}))
    body = result.to_payload()
    assert body["disposition"] == "SOURCE_EVENTS_MOO_COMPATIBLE"
    assert _late_and_pre_window_audit(body) == _late_and_pre_window_audit(body, "provisional") == (1, 0)
    assert all(lot["transaction_date"] != "2022-09-30" for row in result.event_lineage() for lot in row["payload"]["lots"])


def test_purchase_on_first_source_day_is_excluded_for_lateness_alone(ingredients, registered):
    result = m.compose_pilot_entry_events(**_pair(ingredients, registered, shares={3:500}, transaction_days={3:"2022-10-01"}))
    assert _late_and_pre_window_audit(result.to_payload()) == (1, 0)
    assert "2022-10-01" not in {lot["transaction_date"] for row in result.event_lineage() for lot in row["payload"]["lots"]}


def test_every_member_of_a_pre_source_lot_is_excluded(ingredients, registered):
    body = m.compose_pilot_entry_events(**_pair(ingredients, registered, entry="2023-01-19",
        transaction_days={3:"2022-09-30",6:"2022-09-30"})).to_payload()
    assert body["disposition"] == "SOURCE_EVENTS_MOO_COMPATIBLE" and _late_and_pre_window_audit(body) == (2, 1)


@pytest.mark.parametrize("stamp,in_interval", [("20230113092959",False), ("20230113093000",True)])
def test_late_pre_source_audit_distinguishes_exact_previous_open(ingredients, registered, stamp, in_interval):
    body = m.compose_pilot_entry_events(**_pair(ingredients, registered, entry="2023-01-16", stamps={3:stamp},
                                              transaction_days={3:"2022-09-30"})).to_payload()
    assert body["disposition"] == "SOURCE_EVENTS_MOO_COMPATIBLE"
    assert _late_and_pre_window_audit(body) == (1, 0 if in_interval else 1)


def test_pre_source_fact_at_exact_target_open_cannot_rewrite_finalized_event(ingredients, registered):
    arguments = _pair(ingredients, registered, stamps={5:"20230113093000"},
                      transaction_days={5:"2022-09-30"})
    result = m.compose_pilot_entry_events(**arguments)
    body = result.to_payload()
    assert body["disposition"] == "SOURCE_EVENTS_MOO_COMPATIBLE"
    assert result.event_lineage()[0]["payload"]["lots"][0]["purchase_value_usd"] == "50000"
    assert body["provisional_counts"]["pre_source_facts_outside_target_first_open"] == 0
    assert body["canonical_counts"]["pre_source_facts_outside_target_first_open"] == 1
    assert body["provisional_pre_source_outside_target_rows_sha256"] == hash_bytes(b"")
    assert _late_and_pre_window_audit(body, "provisional") == (0, 0)
    assert _late_and_pre_window_audit(body) == (1, 1)


def test_post_moo_pre_source_member_is_excluded_without_changing_the_event(ingredients, registered):
    arguments = _pair(ingredients, registered, stamps={5:"20230113092900"},
                      transaction_days={5:"2022-09-30"})
    assert not any(row["transaction_date"] == "2022-09-30" and row["issuer_cik"] == "0000000003"
                   for row in arguments["entry_source"].source_evidence().transaction_rows())
    assert any(row["transaction_date"] == "2022-09-30" and row["issuer_cik"] == "0000000003"
               for row in arguments["first_open_source"].transaction_rows())
    result = m.compose_pilot_entry_events(**arguments)
    body = result.to_payload()
    assert body["disposition"] == "SOURCE_EVENTS_MOO_COMPATIBLE"
    assert _late_and_pre_window_audit(body, "provisional") == (0, 0) and _late_and_pre_window_audit(body) == (1, 0)
    assert result.event_lineage()[0]["payload"]["lots"][0]["purchase_value_usd"] == "50000"


def test_reference_known_at0929_refuses_whole_population_not_backdated(ingredients, registered):
    result = m.compose_pilot_entry_events(**_pair(ingredients, registered,
        reference_edit=lambda row:row.update(knowledge_at_utc="2023-01-13T14:29:00Z")))
    body = result.to_payload()
    assert body["canonical_event_count"] == 1 and body["disposition"] == "REFUSED_TEMPORAL_INCOMPATIBILITY"
    assert body["whole_window_refusal_reasons"] == ["required_prerequisite_after_moo_cutoff"]
    with pytest.raises(m.PilotEventCompositionError):
        result.compatible_events()


def test_actual_context_bar_known_only_after_moo_is_not_backdated(ingredients, registered):
    def change(reference):
        reference["stock_context"]["rows"][0]["history"][-1]["knowledge_at_utc"] = "2023-01-13T14:29:00Z"
        reference["stock_context_sha256"] = hash_payload(reference["stock_context"])
    result = m.compose_pilot_entry_events(**_pair(ingredients, registered, reference_edit=change))
    assert result.to_payload()["disposition"] == "REFUSED_TEMPORAL_INCOMPATIBILITY"
    assert result.to_payload()["whole_window_refusal_reasons"] == ["required_prerequisite_after_moo_cutoff"]
    assert result.to_payload()["canonical_event_count"] == 1
    assert result.to_payload()["provisional_uses_same_canonical_reference_for_diagnostic_comparison"] is True
    assert result.to_payload()["later_facts_admitted_as_tradeable_moo_features"] is False
    assert "later_facts_used_as_moo_features" not in result.to_payload()
    with pytest.raises(m.PilotEventCompositionError, match="whole_window"):
        result.compatible_events()


def test_frozen_pilot_embargo_is_preserved_separately_from_source_compatibility(ingredients, registered):
    result = m.compose_pilot_entry_events(**_pair(ingredients, registered, entry="2024-01-02"))
    body = result.to_payload()
    assert body["disposition"] == "PILOT_SCHEDULE_EXCLUDED"
    assert body["whole_window_refusal_reasons"] == []
    assert "embargo_first60_phase_sessions" in body["pilot_schedule_exclusion_reasons"]
    assert body["source_submission_count"] == 12
    with pytest.raises(m.PilotEventCompositionError, match="whole_window"):
        result.compatible_events()


@pytest.mark.parametrize("prior", [0, 1, 60, 252, 253])
def test_single_security_context_cannot_select_the_whole_window(ingredients, registered, prior):
    baseline = m.compose_pilot_entry_events(**_pair(ingredients, registered))
    arguments = _pair(ingredients, registered, metadata_prior_listing=prior)
    selected_context = arguments["entry_source"].to_payload()["entry_context_assessment"]
    assert selected_context["declared_prior_listing_sessions"] == prior
    assert selected_context["metadata_disposition"] == (
        "EXCLUDED_METADATA" if prior < 253 else "CONTEXT_METADATA_COMPLETE")
    if prior < 253:
        assert "primary_factor_calibration_listing_seasoning_below_253_sessions" in selected_context["exclusion_reasons"]
    result = m.compose_pilot_entry_events(**arguments)
    body = result.to_payload()
    assert body["disposition"] == baseline.to_payload()["disposition"] == "SOURCE_EVENTS_MOO_COMPATIBLE"
    assert body["pilot_schedule_exclusion_reasons"] == []
    assert result.compatible_events() == baseline.compatible_events()
    assert body["canonical_event_inventory_sha256"] == baseline.to_payload()["canonical_event_inventory_sha256"]
    assert body["source_submission_count"] == baseline.to_payload()["source_submission_count"] == 15


@pytest.mark.parametrize("prior", [60, 252, 253])
def test_actual_event_security_still_requires253_prior_listing_sessions(ingredients, registered, prior):
    def change(reference):
        plan = ingredients[0]["pilot_plan"].to_payload()
        rows = plan["calendar_sessions"]
        index = next(i for i, row in enumerate(rows) if row["session"] == reference["entry_session"])
        subject = reference["stock_context"]["rows"][0]
        evidence = listing_evidence(subject["qc_symbol_id"], rows[index-prior]["session"],
            published=rows[index-prior]["open_utc"], knowledge=rows[index-prior]["open_utc"])
        subject.update(first_listing_evidence=evidence, first_listing_evidence_sha256=hash_payload(evidence))
        reference["stock_context_sha256"] = hash_payload(reference["stock_context"])
        if prior < 253:
            reference["eligible_control_security_ids"].remove(subject["qc_symbol_id"])
    result = m.compose_pilot_entry_events(**_pair(ingredients, registered, reference_edit=change,
                                               metadata_prior_listing=0))
    body = result.to_payload()
    assert body["disposition"] == "SOURCE_EVENTS_MOO_COMPATIBLE"
    assert body["pilot_schedule_exclusion_reasons"] == []
    assert body["canonical_event_count"] == (0 if prior < 253 else 1)
    assert body["canonical_exclusion_reason_counts"].get(m.causal.PRIMARY_SEASONING_EXCLUSION, 0) == (1 if prior < 253 else 0)
    assert len(result.compatible_events()) == body["canonical_event_count"]
    assert body["source_submission_count"] == 15 and body["relevant_original_count"] == 7


@pytest.mark.parametrize("entry,reason", [("2023-12-15", "purged_label_crosses_next_phase"),
                                         ("2024-01-02", "embargo_first60_phase_sessions")])
def test_plan_schedule_exclusion_does_not_report_selected_security_seasoning(ingredients, registered, entry, reason):
    arguments = _pair(ingredients, registered, entry=entry, metadata_prior_listing=0)
    assert "primary_factor_calibration_listing_seasoning_below_253_sessions" in arguments[
        "entry_source"].to_payload()["entry_context_assessment"]["exclusion_reasons"]
    result = m.compose_pilot_entry_events(**arguments)
    assert result.to_payload()["disposition"] == "PILOT_SCHEDULE_EXCLUDED"
    assert result.to_payload()["pilot_schedule_exclusion_reasons"] == [reason]
    assert result.to_payload()["whole_window_refusal_reasons"] == []
    with pytest.raises(m.PilotEventCompositionError, match="whole_window"):
        result.compatible_events()


def test_young_selected_context_cannot_mask_whole_window_temporal_refusal(ingredients, registered):
    result = m.compose_pilot_entry_events(**_pair(ingredients, registered, metadata_prior_listing=0,
        reference_edit=lambda row:row.update(knowledge_at_utc="2023-01-13T14:29:00Z")))
    body = result.to_payload()
    assert body["disposition"] == "REFUSED_TEMPORAL_INCOMPATIBILITY"
    assert body["whole_window_refusal_reasons"] == ["required_prerequisite_after_moo_cutoff"]
    assert body["pilot_schedule_exclusion_reasons"] == []
    assert body["canonical_event_count"] == 1
    with pytest.raises(m.PilotEventCompositionError, match="whole_window"):
        result.compatible_events()


def _with_control_mapping_knowledge(arguments, knowledge, *, omit_control=False):
    master = json.loads(arguments["security_master_raw"])
    reference = json.loads(arguments["entry_reference_raw"])
    last_mapping = master["mappings"][-1]
    last_mapping["knowledge_at_utc"] = knowledge
    if omit_control:
        omitted_sid = last_mapping["qc_symbol_id"]
        reference["eligible_control_security_ids"].remove(omitted_sid)
        reference["stock_context"]["rows"] = [row for row in reference["stock_context"]["rows"]
                                              if row["qc_symbol_id"] != omitted_sid]
        reference["stock_context_sha256"] = hash_payload(reference["stock_context"])
    arguments["security_master_raw"] = m._raw(master)
    reference["security_master_sha256"] = hash_bytes(arguments["security_master_raw"])
    arguments["entry_reference_raw"] = m._raw(reference)
    arguments["trust_roots"] = replace(arguments["trust_roots"],
        security_master_sha256=reference["security_master_sha256"],
        entry_reference_sha256=hash_bytes(arguments["entry_reference_raw"]))
    return arguments


def test_exact_open_active_mapping_cannot_disappear_from_the_control_cohort(ingredients, registered):
    arguments = _with_control_mapping_knowledge(_pair(ingredients, registered), "2023-01-13T14:30:00Z",
                                               omit_control=True)
    with pytest.raises(m.PilotEventCompositionError, match="^active_security_mapping_not_known_before_first_open$"):
        m.compose_pilot_entry_events(**arguments)


@pytest.mark.parametrize("stamp,expected", [
    ("2023-01-13T14:28:00Z", "SOURCE_EVENTS_MOO_COMPATIBLE"),
    ("2023-01-13T14:28:01Z", "REFUSED_TEMPORAL_INCOMPATIBILITY"),
])
def test_active_control_mapping_knowledge_preserves_inclusive_moo_cutoff(ingredients, registered, stamp, expected):
    arguments = _with_control_mapping_knowledge(_pair(ingredients, registered), stamp)
    summary = m.compose_pilot_entry_events(**arguments).to_payload()
    assert summary["disposition"] == expected
    assert summary["latest_prerequisite_knowledge_at_utc"] == stamp
    assert summary["canonical_event_count"] == 1


def test_missing_second_source_or_relabelled_cutoff_is_not_canonical_corroboration(ingredients, registered):
    arguments = _pair(ingredients, registered)
    for source in (None, arguments["entry_source"].source_evidence(), arguments["first_open_source"].to_payload()):
        changed = {**arguments, "first_open_source":source}
        if type(source) is m.source_factory.StreamSourceEvidence:
            changed["trust_roots"] = replace(arguments["trust_roots"], first_open_source_sha256=source.sha256)
        with pytest.raises(m.PilotEventCompositionError):
            m.compose_pilot_entry_events(**changed)


def test_different_real_parent_population_does_not_become_same_corpus_by_reanchoring(ingredients, registered):
    arguments = _pair(ingredients, registered)
    other = _pair(ingredients, registered, shares={3:251})["first_open_source"]
    changed = {**arguments, "first_open_source":other,
        "trust_roots":replace(arguments["trust_roots"], first_open_source_sha256=other.sha256)}
    with pytest.raises(m.PilotEventCompositionError, match="same_full_original_population"):
        m.compose_pilot_entry_events(**changed)


@pytest.mark.parametrize("edit", [lambda row:row.update(stock_context_sha256="f"*64),
    lambda row:row.update(eligible_control_security_ids=["SID00","SID01","SID02"]),
    lambda row:row["stock_context"]["rows"][0].update(history=[]),
    lambda row:row.update(knowledge_at_utc="2023-01-13T14:30:00Z"),
    lambda row:row.update(entry_session="2023-01-16"), lambda row:row.update(trust_scope="production")])
def test_missing_or_future_complete_reference_never_becomes_eligibility(ingredients, registered, edit):
    with pytest.raises(m.PilotEventCompositionError):
        m.compose_pilot_entry_events(**_pair(ingredients, registered, reference_edit=edit))


def test_no_old_manifest_seal_or_outcome_surface_is_called(monkeypatch, ingredients, registered):
    def forbidden(*args, **kwargs):
        raise AssertionError("old full-study factory is forbidden")
    monkeypatch.setattr(m.causal, "_seal_validated_manifest", forbidden)
    monkeypatch.setattr(m.causal, "build_source_event_study_manifest_v2", forbidden)
    result = m.compose_pilot_entry_events(**_pair(ingredients, registered))
    assert result.to_payload()["final_parent_and_event_inventory_registered"] is False
    assert result.to_payload()["actual_252_open_factor_intervals_verified"] is False
    assert result.to_payload()["both_earnings_diagnostics_evaluated"] is False
    assert result.to_payload()["order_engine_parity_verified"] is False


def test_seals_detach_views_and_refuse_reconstruction(ingredients, registered):
    result = m.compose_pilot_entry_events(**_pair(ingredients, registered))
    events = result.canonical_events()
    events[0]["score"] = "999"
    assert result.canonical_events()[0]["score"] != "999"
    with pytest.raises(m.PilotEventCompositionError, match="genuine_pilot_event"):
        replace(result).canonical_bytes()
    summary = result.to_payload()
    assert '"lots":' not in m._raw(summary).decode() and "purchase_value_usd" not in m._raw(summary).decode()


def test_refiled_purchase_is_one_purchase_in_the_pilot_replay(ingredients, registered):
    # Three 250-share filings at $100 cross $50,000 only as separate purchases.
    result = m.compose_pilot_entry_events(**_pair(ingredients, registered))
    assert result.to_payload()["canonical_event_count"] == 1
    result = m.compose_pilot_entry_events(**_pair(ingredients, registered, holdings=b"12000"))
    summary = result.to_payload()
    assert summary["canonical_event_count"] == 0
    assert summary["canonical_exclusion_reason_counts"][m.base.REPEATED_PURCHASE_EXCLUSION] == 2


def test_pilot_amendment_block_uses_the_shared_rule_at_the_target_open(monkeypatch, ingredients, registered):
    arguments = _pair(ingredients, registered, stamps={7: "20230113085900"})
    target = m.base._utc("2023-01-13T14:30:00Z")
    seen = []
    def expired(accepted, opens, entry_index):
        seen.append((accepted, opens[entry_index]))
        return False
    monkeypatch.setattr(m.base, "recently_amended", expired)
    assert m.compose_pilot_entry_events(**arguments).to_payload()["canonical_event_count"] == 1
    assert set(seen) == {(m.base._utc("2023-01-13T13:59:00Z"), target)}


@pytest.mark.parametrize("trade_day, late", [("2022-12-02", False), ("2022-12-01", True)])
def test_pilot_report_delay_cutoff_is_the_same_in_both_causal_views(ingredients, registered, trade_day, late):
    result = m.compose_pilot_entry_events(**_pair(
        ingredients, registered, shares={3: 500}, transaction_days={3: trade_day}
    ))
    body = result.to_payload()
    assert body["disposition"] == "SOURCE_EVENTS_MOO_COMPATIBLE"
    for view in ("provisional", "canonical"):
        counts = body[view + "_exclusion_reason_counts"]
        assert counts.get("purchase_reported_more_than_30_trading_sessions_late", 0) == int(late)
        assert counts.get(m.base.PRE_WINDOW_PURCHASE_EXCLUSION, 0) == 0
    days = {lot["transaction_date"] for row in result.event_lineage() for lot in row["payload"]["lots"]}
    assert days == ({"2023-01-13"} if late else {"2023-01-13", trade_day})
