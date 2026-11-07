"""Fabricated source-format/native joins only; no USB, HTTP or outcomes."""
from __future__ import annotations

import copy
import gc
import importlib.util
import json
from pathlib import Path
import socket
import sys

import pytest

from data.hashing import canonical_json, hash_bytes
import research.short_interest_etf.native_dated_identity as identity
import research.short_interest_etf.native_dated_class_reference as classes
import research.short_interest_etf.native_population_class_matrix as matrices
import research.short_interest_etf.native_listed_venue_namespace as venues
from test_short_interest_firstrate_rows import prepared as row_fixture, archive, HEADER
from test_short_interest_native_dated_identity import page, row, NOW
from test_short_interest_native_population_class_matrix import fixture, bind, row as population_row
from test_short_interest_native_dated_class_reference import capture, result
from test_short_interest_sharadar_securities_master import archives, ticker


SOURCE = Path(__file__).resolve().parents[1] / "research/short_interest_etf/firstrate_native_candidates.py"
NEXT = 0


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def denied(*args, **kwargs): pytest.fail("network outside fabricated candidate model")
    monkeypatch.setattr(socket, "socket", denied)
    monkeypatch.setattr(socket, "getaddrinfo", denied)


def prepared(monkeypatch, *, full="2023-02-28,12,4,3\n", year="2023-02-28,12,4,3\n", label="SYN"):
    """The only alias seam is selected before binding this new RAM model."""
    global NEXT
    full_zip = archive(members=((label + "_short_interest.csv", HEADER + full),))
    year_zip = archive(members=((label + "_short_interest.csv", HEADER + year),))
    source_rows, blobs = row_fixture(monkeypatch, full=full_zip, year=year_zip)
    NEXT += 1; name = "_fabricated_firstrate_candidates_" + str(NEXT)
    spec = importlib.util.spec_from_file_location(name, SOURCE); q = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, name, q)
    code = SOURCE.read_text().replace("import research.short_interest_etf.firstrate_short_interest_rows as rows",
        "rows = sys.modules[" + repr(source_rows.__name__) + "]")
    exec(compile(code, str(SOURCE), "exec"), q.__dict__)
    return q, source_rows.build_registered_row_inventory(*blobs)


def native(*, dates=("2023-02-28",), entries=None, master_rows=None):
    master_rows = [ticker("SYN", "1")] if master_rows is None else master_rows
    original = archives({"tickers": master_rows, "actions": [], "descriptions": []})[0]
    index = identity.build_composite_native_index(original)
    reports = []
    for at in dates:
        records = [row()] if entries is None else entries[at] if type(entries) is dict else entries
        reports.append(identity.qualify_dated_identity((page(True, records, at=at), page(False, at=at)),
            index, query_date=at, started_at=NOW, retrieved_at=NOW))
    return tuple(reports), index, original


def class_reference(original, *, dates=("2023-02-28",), values=None):
    report, pages = fixture({1: [population_row("SYN", at) for at in dates]})
    matrix = matrices.freeze_native_population_class_matrix(bind(report), iter(pages))
    plan = classes.freeze_native_class_query_plan(matrix, mode="exact_cells")
    tickets = tuple(plan.iter_queries())
    values = [result("SYN")] * len(tickets) if values is None else values
    return classes.qualify_native_dated_class_reference(plan, original,
        (capture(ticket, value) for ticket, value in zip(tickets, values, strict=True)),
        retrieved_at="2026-10-14T02:01:00Z")


def execute(monkeypatch, *, source=None, entries=None, master_rows=None, count=False, values=None):
    q, rows = prepared(monkeypatch, **({} if source is None else source))
    dated, index, original = native(entries=entries, master_rows=master_rows)
    reference = class_reference(original, values=values) if count else None
    inventory = q.bind_first_rate_native_candidates(rows, dated, index, class_reference=reference)
    outputs = [json.loads(raw) for raw in inventory.iter_private_candidates()]
    return q, rows, inventory, outputs


def test_exact_source_rows_preserved_full_primary_year_comparison_and_no_new_authority(monkeypatch):
    q, rows, value, outputs = execute(monkeypatch)
    assert len(outputs) == 2
    assert [p["contribution_role"] for p in outputs] == ["primary_full", "comparison_year_only"]
    assert all(p["first_rate_row"]["lexical_cells"] == ["2023-02-28", "12", "4", "3"] for p in outputs)
    assert all(p["native_candidate"]["provider_security_id"] == "sharadar:permaticker:1" for p in outputs)
    assert all(p["native_candidate"]["query_date"] == "2023-02-28" and p["historical_available_at"] is None for p in outputs)
    assert all(p["disposition"] == "exact_label_date_candidate_missing_count" for p in outputs)
    summary = value.private_summary()
    assert summary["source_rows_emitted"] == rows.private_summary()["all_lexical_rows_visited"] == 2
    assert summary["source_row_inventory_sha256"] == rows.sha256
    assert summary["full_primary_year_comparison_only"] is True
    assert summary["candidate_dispositions"] == {"exact_label_date_candidate_missing_count": 2}
    assert value.sha256 == hash_bytes(canonical_json(summary).encode())
    assert all(v is False if type(v) is bool else type(v) is int and v == 0 for k, v in summary["authority"].items()
        if k not in ("candidate_inventory_only", "owner_local_only"))
    assert not any(key in canonical_json(outputs).lower() for key in ('"s1"', '"ratio"', '"price"', '"return"'))
    with pytest.raises(q.FirstRateNativeCandidateRefusal, match="input"): value.require_actual_input()


def test_optional_genuine_same_date_class_count_retains_observation_without_division(monkeypatch):
    unused, unused_rows, value, outputs = execute(monkeypatch, count=True)
    assert all(p["disposition"] == "exact_label_date_and_count_candidate" for p in outputs)
    assert all(p["same_class_count_candidate"]["numerator"] == 123 and p["same_class_count_candidate"]["denominator"] == 1 for p in outputs)
    assert all(p["class_count_origins"] for p in outputs)
    assert value.private_summary()["native_input_pins"]["class_reference_sha256"] is not None


@pytest.mark.parametrize("changes,reason", [({"cik": None}, "positive_dated_CIK_missing_or_malformed"),
    ({"cik": "0000000000"}, "positive_dated_CIK_missing_or_malformed"),
    ({"currency_name": None}, "dated_USD_not_observed"), ({"currency_name": "USD"}, "dated_USD_not_observed"),
    ({"primary_exchange": "OTCM"}, "dated_primary_MIC_nonlisting_namespace"),
    ({"share_class_figi": None}, "dated_separate_composite_class_missing")])
def test_missing_identity_components_are_retained_with_explicit_local_disposition(monkeypatch, changes, reason):
    unused, unused_rows, value, outputs = execute(monkeypatch, entries=[row(**changes)])
    assert all(p["native_candidate"] is None and p["disposition"] == "candidate_refused" for p in outputs)
    assert all(reason in p["refusal_reasons"] for p in outputs)
    assert value.private_summary()["source_rows_emitted"] == 2


@pytest.mark.parametrize("peer", [row(), row(ticker=" SYN "), row(ticker="OTHER"),
    row(ticker="OTHER", composite_figi="BBG000000003")])
def test_every_identifiable_duplicate_or_class_conflict_peer_blocks_first_match(monkeypatch, peer):
    peer_master = ticker("OTHER", "2"); peer_master["figi"] = "BBG000000003"
    unused, unused_rows, value, outputs = execute(monkeypatch, entries=[row(), peer], master_rows=[ticker("SYN", "1"), peer_master])
    assert all(p["native_candidate"] is None for p in outputs)
    assert all(p["refusal_reasons"] for p in outputs)
    assert value.private_summary()["source_rows_emitted"] == 2


def test_ticker_reuse_binds_only_each_exact_date_native_identity_not_current_name(monkeypatch):
    q, rows = prepared(monkeypatch, full="2023-02-28,12,4,3\n2023-05-15,9,3,3\n", year="")
    second = ticker("OTHER", "2"); second["figi"] = "BBG000000003"
    dates = ("2023-02-28", "2023-05-15")
    dated, index, unused = native(dates=dates, entries={dates[0]: [row()], dates[1]: [row(composite_figi="BBG000000003", share_class_figi="BBG000000004")]},
        master_rows=[ticker("SYN", "1"), second])
    value = q.bind_first_rate_native_candidates(rows, dated, index)
    output = [json.loads(raw) for raw in value.iter_private_candidates()]
    assert [p["native_candidate"]["provider_security_id"] for p in output] == ["sharadar:permaticker:1", "sharadar:permaticker:2"]
    assert value.private_summary()["source_rows_emitted"] == 2


def test_no_date_backfill_or_symbol_rewriting(monkeypatch):
    unused, unused_rows, unused_value, output = execute(monkeypatch, source={"label": "SYN-A", "full": "2023-02-27,12,4,3\n", "year": ""})
    assert output[0]["native_candidate"] is None
    assert "exact_dated_label_identity_unobserved" in output[0]["refusal_reasons"]


def test_quarantined_and_malformed_duplicate_source_rows_keep_exact_tokens_and_origins(monkeypatch):
    unused, rows, value, output = execute(monkeypatch, source={"full": "2023-02-28,12,4,3\n2023-02-28,broken,4,3\nBAD,9,3,3\n", "year": ""})
    assert len(output) == 3 and all(p["native_candidate"] is None for p in output)
    assert [p["first_rate_row"]["lexical_cells"][1] for p in output] == ["12", "broken", "9"]
    assert len({p["first_rate_row"]["origin"]["row_ordinal"] for p in output}) == 3
    assert all(set(p["first_rate_row"]["quarantine_reasons"]) <= set(p["refusal_reasons"]) for p in output)
    assert value.private_summary()["source_rows_emitted"] == rows.private_summary()["all_lexical_rows_visited"] == 3


def test_class_mismatch_and_wrong_date_are_missing_count_not_global_failure(monkeypatch):
    unused, unused_rows, value, output = execute(monkeypatch, count=True, values=[result("SYN", share_class_figi="BBG000000009")])
    assert all(p["native_candidate"] is not None and p["same_class_count_candidate"] is None for p in output)
    assert all(p["disposition"] == "exact_label_date_candidate_missing_count" for p in output)
    assert value.private_summary()["source_rows_emitted"] == 2


@pytest.mark.parametrize("phase", ["before", "partial", "closed"])
def test_only_genuine_binder_and_source_exhaustion_complete_and_failure_latches(monkeypatch, phase):
    q, rows = prepared(monkeypatch); dated, index, unused = native()
    value = q.bind_first_rate_native_candidates(rows, dated, index)
    if phase != "before":
        it = value.iter_private_candidates(); next(it)
        if phase == "closed": it.close()
    with pytest.raises(q.FirstRateNativeCandidateRefusal): value.private_summary()
    q._ISSUED[id(value)][2]["failed"] = False
    with pytest.raises(q.FirstRateNativeCandidateRefusal, match="latched"): value.iter_private_candidates()


def test_external_source_drain_cannot_forge_complete_binder_conservation(monkeypatch):
    q, rows = prepared(monkeypatch, full="2023-02-28,12,4,3\n2023-03-15,9,3,3\n", year="")
    dated, index, unused = native(); value = q.bind_first_rate_native_candidates(rows, dated, index)
    it = value.iter_private_candidates(); next(it)
    list(q._ISSUED[id(value)][2]["source_iterator"])
    with pytest.raises(q.FirstRateNativeCandidateRefusal, match="conservation"): list(it)
    with pytest.raises(q.FirstRateNativeCandidateRefusal, match="latched"): value.private_summary()


def test_skipping_only_year_comparison_rows_still_refuses_source_conservation(monkeypatch):
    q, rows = prepared(monkeypatch); dated, index, unused = native()
    value = q.bind_first_rate_native_candidates(rows, dated, index)
    it = value.iter_private_candidates(); first = json.loads(next(it))
    assert first["contribution_role"] == "primary_full"
    source = q._ISSUED[id(value)][2]["source_iterator"]
    next(source)
    with pytest.raises(StopIteration): next(source)
    with pytest.raises(q.FirstRateNativeCandidateRefusal, match="conservation"): list(it)


def test_projection_maps_are_immutable_and_genuine_streaming_does_not_retain_rows(monkeypatch):
    q, rows = prepared(monkeypatch, full="2023-02-28,12,4,3\n" * 200, year="")
    dated, index, unused = native(); value = q.bind_first_rate_native_candidates(rows, dated, index)
    native_map, class_map = value._anchor[4]
    with pytest.raises(TypeError): native_map[("2023-02-28", "SYN")] = ()
    with pytest.raises(TypeError): class_map[("2023-02-28", "SYN")] = ()
    maximum = count = 0
    for raw in value.iter_private_candidates():
        assert type(raw) is bytes
        count += 1; gc.collect()
        maximum = max(maximum, len(q.rows._ROWS))
    assert count == 200 and maximum <= 2
    assert value.private_summary()["source_rows_emitted"] == 200


def test_foreign_generator_and_manual_completion_cannot_mint_terminal_report(monkeypatch):
    q, rows = prepared(monkeypatch); dated, index, unused = native()
    value = q.bind_first_rate_native_candidates(rows, dated, index)
    state = q._ISSUED[id(value)][2]
    with pytest.raises(q.FirstRateNativeCandidateRefusal, match="factory"):
        q._store_completion(value, state, b"{}", sys._getframe())
    value.iter_private_candidates()
    with pytest.raises(q.FirstRateNativeCandidateRefusal, match="factory"): next(q._iterate(value, state))
    with pytest.raises(q.FirstRateNativeCandidateRefusal, match="latched"): value.private_summary()


def test_completed_summary_mirror_and_payload_mutation_do_not_change_birth_authority(monkeypatch):
    q, rows = prepared(monkeypatch); dated, index, unused = native(); value = q.bind_first_rate_native_candidates(rows, dated, index)
    list(value.iter_private_candidates()); payload = value.private_summary(); payload["authority"]["source_admitted"] = True
    assert value.private_summary()["authority"]["source_admitted"] is False
    issued = q._COMPLETIONS[id(value)]; forged = (issued[0], issued[1], canonical_json(payload).encode())
    q._COMPLETIONS[id(value)] = q._ISSUED[id(value)][2]["completion"] = forged
    with pytest.raises(q.FirstRateNativeCandidateRefusal, match="incomplete"): value.private_summary()


@pytest.mark.parametrize("change", ["factory", "copied", "require", "registration", "native_method"])
def test_factory_and_registered_inputs_cannot_be_replaced_after_binding(monkeypatch, change):
    q, rows = prepared(monkeypatch); dated, index, unused = native(); value = q.bind_first_rate_native_candidates(rows, dated, index)
    if change == "factory":
        with pytest.raises(q.FirstRateNativeCandidateRefusal, match="factory"): q.FirstRateNativeCandidateInventory()
        return
    if change == "copied":
        with pytest.raises(q.FirstRateNativeCandidateRefusal): copy.copy(value).iter_private_candidates()
        return
    if change == "require": monkeypatch.setattr(q, "_require", lambda *args: None)
    elif change == "registration": monkeypatch.setattr(q, "_registered", lambda: None)
    else: monkeypatch.setattr(identity.CompositeNativeIndex, "lookup", lambda *args: ())
    with pytest.raises(q.FirstRateNativeCandidateRefusal, match="changed"): value.iter_private_candidates()


def test_untyped_inputs_and_foreign_row_namespace_rejected_before_payload_access(monkeypatch):
    q, rows = prepared(monkeypatch); dated, index, unused = native()
    class Fake:
        def to_payload(self): pytest.fail("untyped source read")
    for args in ((Fake(), dated, index), (rows, list(dated), index), (rows, dated, Fake())):
        with pytest.raises(q.FirstRateNativeCandidateRefusal, match="types"): q.bind_first_rate_native_candidates(*args)
    import research.short_interest_etf.firstrate_native_candidates as production
    with pytest.raises(production.FirstRateNativeCandidateRefusal, match="types"):
        production.bind_first_rate_native_candidates(rows, dated, index)


def test_reordered_duplicate_dates_and_exceeded_bound_refuse(monkeypatch):
    q, rows = prepared(monkeypatch); dated, index, unused = native(dates=("2023-02-28", "2023-05-15"))
    for dates in (dated[::-1], (dated[0], dated[0])):
        with pytest.raises(q.FirstRateNativeCandidateRefusal, match="native"): q.bind_first_rate_native_candidates(rows, dates, index)
    with pytest.raises(q.FirstRateNativeCandidateRefusal, match="types"):
        q.bind_first_rate_native_candidates(rows, (dated[0],) * (q.MAX_IDENTITY_DATES + 1), index)


def test_original_venue_globals_cannot_change_OTC_source_candidate_after_registration(monkeypatch):
    q, rows = prepared(monkeypatch)
    dated, index, unused = native(entries=[row(primary_exchange="OTCM")])
    policy_sha = hash_bytes(canonical_json(q.candidate_policy()).encode())
    monkeypatch.setattr(venues, "NONLISTING", venues.NONLISTING - {"OTCM"})
    monkeypatch.setattr(venues, "VENUES", venues.VENUES + (("OTCM", "Fabricated", "2000-01-01", "fabricated"),))
    assert hash_bytes(canonical_json(q.candidate_policy()).encode()) == policy_sha
    with pytest.raises(q.FirstRateNativeCandidateRefusal, match="changed"): q._registered()
    with pytest.raises(q.FirstRateNativeCandidateRefusal, match="changed"):
        q.bind_first_rate_native_candidates(rows, dated, index)


@pytest.mark.parametrize("binding", ["ROW_FIELDS", "_authority", "identity_policy", "venue_policy"])
def test_upstream_policy_and_row_schema_bindings_cannot_drift_after_registration(monkeypatch, binding):
    q, rows = prepared(monkeypatch); dated, index, unused = native()
    if binding == "ROW_FIELDS": monkeypatch.setattr(identity, binding, tuple(reversed(identity.ROW_FIELDS)))
    elif binding == "_authority": monkeypatch.setattr(identity, binding, lambda: {"source_admitted": True})
    elif binding == "identity_policy": monkeypatch.setattr(identity, binding, lambda: {})
    else: monkeypatch.setattr(venues, binding, lambda: {})
    with pytest.raises(q.FirstRateNativeCandidateRefusal, match="changed"):
        q.bind_first_rate_native_candidates(rows, dated, index)
