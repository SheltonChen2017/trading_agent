"""Synthetic replay fixtures for the specifically bound carry-forward variant."""
from copy import deepcopy
from fractions import Fraction
import json
from pathlib import Path
import sys
from types import ModuleType

import pytest

from research.target_price_revisions_qc import comparison_20261107_sid_cash_single_base_results as r
from research.target_price_revisions_qc import comparison_20261231_valuation_carry_results as carry
from research.target_price_revisions_qc import comparison_20261231_valuation_carry_bundle as bundle
import test_qc_comparison_20261107_sid_cash_single_base_results as prior

ROOT = Path(__file__).resolve().parents[2]
SID = prior.SID
SOURCE_DAY, CARRY_DAY, DECISION_DAY = "2021-01-07", "2021-01-08", "2021-01-11"


def _entry(p, kind, day, *, ordinary=False):
    return next(row for row in p["records"] if row["kind"] == kind
        and row["payload"].get("session") == day
        and (not ordinary or "record_type" not in row["payload"]))


@pytest.fixture(scope="module")
def base_sources():
    return {name: (ROOT / name).read_bytes() for name in r.REQUIRED_SOURCES}


@pytest.fixture(scope="module")
def carry_sources():
    return {name: (ROOT / name).read_bytes() for name in carry.REQUIRED_SOURCES}


def _package(base_sources, arm="cap_off", *, generated_metadata=None):
    p = prior.package(base_sources, arm)
    old = p["config"]["operation_id"]
    p["config"]["operation_id"] = old.replace("SYNTHETIC-", "VCARRY-SYNTHETIC-")
    config = p["config"]
    cfg_sha = prior.sha(prior.wire(config))
    old_prefix = p["prefix"]
    p["prefix"] = old_prefix.replace(old, config["operation_id"]).replace(p["summary"]["config_sha256"], cfg_sha)
    p["summary"].update(operation_id=config["operation_id"], config_sha256=cfg_sha)
    if generated_metadata is not None:
        expected = generated_metadata.EXPECTED_CONTEXT
        p["config"] = json.loads(generated_metadata.CONFIG_RAW)
        p["summary"].update({key: expected[key] for key in ("config_sha256", "source_template_closure_sha256")})
        p["prefix"] = p["prefix"].replace(cfg_sha, expected["config_sha256"])
        p["report"].update(template_source_hashes=expected["template_source_hashes"],
            cloud_source_hashes=expected["rendered_source_hashes"],
            rendered_source_closure_sha256=expected["rendered_source_closure_sha256"])
    p["summary"]["mark_verification"].update(valuation_only_carry_count=0,
        valuation_only_carry_sessions=0, deferred_stale_trades=0)
    for rec in p["records"]:
        row = rec["payload"]
        if type(row.get("claim_key")) is str and row["claim_key"].startswith(old_prefix):
            row["claim_key"] = p["prefix"] + row["claim_key"][len(old_prefix):]
    if arm != "cap_off":
        runtime = p["summary"]["signal_runtime_access"]
        runtime["claim_key"] = p["prefix"] + "signal-packet-access.json"
    return prior.rebuild(p)


def _mark_carry(p, day=CARRY_DAY, source_day=SOURCE_DAY, *, defer=True):
    target = _entry(p, "NAV", day, ordinary=True)
    source = _entry(p, "NAV", source_day, ordinary=True)["payload"]["raw_marks"][0]
    mark = target["payload"]["raw_marks"][0]
    mark["mark_utc"] = source["mark_utc"]
    note = {"record_type": r._CARRY_RECORD, "schema": r._CARRY_SCHEMA, "session": day,
        "security_id": SID, "prior_session": source_day, "prior_mark_utc": source["mark_utc"],
        "price": mark["price"], **{key: p["summary"][key] for key in ("project_id", "job_id",
            "config_sha256", "policy_sha256", "calendar_sha256", "source_template_closure_sha256")}}
    p["records"].insert(p["records"].index(target), {"kind": "NAV", "payload": note})
    marks = p["summary"]["mark_verification"]
    marks["strict_minute_marks"] -= 1
    marks["valuation_only_carry_count"] += 1
    marks["valuation_only_carry_sessions"] += 1
    if defer:
        plan = _entry(p, "ORDER", DECISION_DAY)["payload"]
        plan["planned"] = [{"security_id": SID, "requested": None, "submitted": 0, "reason": r._CARRY_DEFERRED}]
        if p["config"]["arm"] != "cap_off":
            plan["zero_weight_selected_count"] = 0
        marks["deferred_stale_trades"] += 1
        p["summary"]["reason_counts"][r._CARRY_DEFERRED] = 1
    return note


def _audit(p, *, enable=True):
    prior.rebuild(p)
    expected = dict(p["binding"])
    if enable:
        expected["valuation_carry_policy"] = r._CARRY_POLICY
    return r._audit_accounting(*p["raws"], binding=p["binding"], chunks=p["chunks"], expected=expected)


@pytest.mark.parametrize("arm", bundle.ARMS)
def test_all_arms_replay_the_one_session_mark_and_full_rebalance_deferral(base_sources, arm):
    p = _package(base_sources, arm)
    _mark_carry(p)
    result = _audit(p)
    assert result["carry_forward_reconciled"] and result["supplied_evidence_accounting_reconciled"]
    assert result["valuation_only_carry_count"] == result["valuation_only_carry_sessions"] == 1
    assert result["deferred_stale_trades"] == 1
    assert result["native_order_census"]["orders"] == 1
    assert result["strategy_accepted"] is False


@pytest.mark.parametrize("fault", ["chain", "late_basis", "split_warning", "aged_nav", "rounded_nav",
    "omit_deferred", "price_in_plan", "reported_count", "without_note"])
def test_replay_rejects_invalid_carry_or_deferred_orders(base_sources, fault):
    p = _package(base_sources)
    note = _mark_carry(p)
    plan = _entry(p, "ORDER", DECISION_DAY)["payload"]
    if fault == "chain":
        _mark_carry(p, DECISION_DAY, CARRY_DAY, defer=False)
    elif fault == "late_basis":
        p["records"].insert(p["records"].index(_entry(p, "NAV", CARRY_DAY, ordinary=True)),
            {"kind": "COVERAGE", "payload": {"kind": "valuation_carry_basis_change", "session": SOURCE_DAY,
                "security_id": SID, "utc": "2021-01-07T21:02:00+00:00"}})
    elif fault == "split_warning":
        row = _entry(p, "NAV", CARRY_DAY, ordinary=True)
        p["records"].insert(p["records"].index(row) - 1, {"kind": "ACTION", "payload": {"action": "split",
            "security_id": SID, "utc": "2021-01-08T14:00:00+00:00", "value": Fraction(2), "occurred": False,
            "cash_in_lieu_price": None}})
    elif fault == "aged_nav":
        plan["prior_nav"] = Fraction(99999)
    elif fault == "rounded_nav":
        _entry(p, "NAV", CARRY_DAY, ordinary=True)["payload"]["holdings"][0]["value"] = Fraction(1000001, 100000)
    elif fault == "omit_deferred":
        plan["planned"].clear()
        p["summary"]["mark_verification"]["deferred_stale_trades"] = 0
        p["summary"]["reason_counts"][r._CARRY_DEFERRED] = 0
    elif fault == "price_in_plan":
        plan["marks"][SID] = [Fraction(10), Fraction(0)]
    elif fault == "reported_count":
        p["summary"]["mark_verification"]["deferred_stale_trades"] = 2
    elif fault == "without_note":
        p["records"] = [row for row in p["records"] if row["payload"] is not note]
        p["summary"]["mark_verification"]["valuation_only_carry_count"] = 0
        p["summary"]["mark_verification"]["valuation_only_carry_sessions"] = 0
    try:
        report = _audit(p)
    except r.CompletionRefusal:
        return
    assert not report["carry_forward_reconciled"] and not report["supplied_evidence_accounting_reconciled"]


@pytest.mark.parametrize("fault", ["foreign_job", "skipped_session", "wrong_price", "out_of_order"])
def test_replay_binds_carry_proof_to_exact_session_job_and_price(base_sources, fault):
    p = _package(base_sources)
    note = _mark_carry(p)
    if fault == "foreign_job":
        note["job_id"] = "a" * 32
    elif fault == "skipped_session":
        note.update(prior_session="2021-01-06", prior_mark_utc="2021-01-06T21:00:00+00:00")
    elif fault == "wrong_price":
        note["price"] = Fraction(11)
    else:
        record = next(row for row in p["records"] if row["payload"] is note)
        p["records"].remove(record)
        p["records"].insert(-1, record)
    try:
        report = _audit(p)
    except r.CompletionRefusal:
        return
    assert report["carry_forward_reconciled"] is False


def test_replay_rejects_basis_risk_between_consecutive_trading_sessions(base_sources):
    p = _package(base_sources)
    _mark_carry(p, DECISION_DAY, CARRY_DAY, defer=False)
    cap = _entry(p, "COVERAGE", DECISION_DAY)
    p["records"].insert(p["records"].index(cap), {"kind": "ACTION", "payload": {"action": "split",
        "security_id": SID, "utc": "2021-01-10T14:00:00+00:00", "value": Fraction(2), "occurred": False,
            "cash_in_lieu_price": None}})
    result = _audit(p)
    assert result["carry_forward_reconciled"] is False
    assert result["supplied_evidence_accounting_reconciled"] is False


def test_legacy_replay_refuses_carry_variant_even_with_matching_artifact_hashes(base_sources):
    p = _package(base_sources)
    _mark_carry(p)
    with pytest.raises(r.CompletionRefusal):
        _audit(p, enable=False)


@pytest.mark.parametrize("arm", bundle.ARMS)
def test_generated_carry_helpers_replay_the_exact_candidate(carry_sources, base_sources, arm, monkeypatch):
    registry_raw = prior.wire(prior.registry())
    spec = prior.spec(arm)
    spec["operation_id"] = spec["operation_id"].replace("SYNTHETIC-", "VCARRY-SYNTHETIC-")
    spec["latest_owner_instruction_sha256"] = bundle.OWNER_SHA256
    files, raw = carry.build_runtime_helpers(public_sources=carry_sources,
        project_bindings_raw=registry_raw, expected_project_bindings_sha256=prior.sha(registry_raw),
        financial_spec=spec, parent_job_id=prior.JOB,
        terminal_evidence_sha256=prior.arguments(base_sources)["terminal_evidence_sha256"])
    assert set(files) == {r.METADATA_HELPER, r.PRIMITIVES_HELPER, r.REPLAY_HELPER}
    assert all(len(data) <= 60000 for data in files.values())
    def load(name):
        module = ModuleType(name[:-3])
        monkeypatch.setitem(sys.modules, module.__name__, module)
        exec(compile(files[name], name, "exec"), module.__dict__)
        return module

    metadata = load(r.METADATA_HELPER)
    load(r.PRIMITIVES_HELPER)
    helper = load(r.REPLAY_HELPER)
    p = _package(base_sources, arm, generated_metadata=metadata)
    _mark_carry(p)
    prior.rebuild(p)
    binding = helper.make_binding(*p["raws"][:2])
    assert binding == p["binding"]
    assert helper.get_public_envelopes() == tuple(p["raws"][2:])
    result = helper.audit_evidence(*p["raws"], binding=binding, chunks=p["chunks"])
    assert result["carry_forward_reconciled"] and result["supplied_evidence_accounting_reconciled"]
    assert (result["valuation_only_carry_count"], result["valuation_only_carry_sessions"],
        result["deferred_stale_trades"]) == (1, 1, 1)
    assert metadata.EXPECTED_CONTEXT["valuation_carry_policy"] == r._CARRY_POLICY
    assert json.loads(raw)["source_epoch"] == carry.SOURCE_EPOCH
    assert all(SID.encode() not in data for data in files.values())


SPLIT_DAY, SPLIT_FACTOR = "2021-01-06", Fraction(666667, 1000000)


def _split_three_for_two(p, *, journaled=Fraction(10), engine=Fraction(10)):
    """One held share becomes one share plus cash: exact ledger, rounded engine cash."""
    paid = (1 / SPLIT_FACTOR - 1) * engine
    native = Fraction(round(paid * 10**22), 10**22)
    ledger = paid if journaled is None else (1 / SPLIT_FACTOR - 1) * journaled
    p["records"].insert(p["records"].index(_entry(p, "NAV", SPLIT_DAY, ordinary=True)), {"kind": "ACTION",
        "payload": {"action": "split", "security_id": SID, "utc": SPLIT_DAY + "T05:00:00+00:00",
            "value": SPLIT_FACTOR, "occurred": True, "cash_in_lieu_price": journaled}})
    cash, nav, residual = 99990 + native, 100000 + native, abs(native - ledger)
    text = r.account._text
    for record in p["records"]:
        row = record["payload"]
        if record["kind"] == "NAV" and "record_type" not in row and row["session"] >= SPLIT_DAY:
            row.update(cash=text(cash), nav=text(nav), cash_ledger=99990 + ledger,
                cash_ledger_residual=text(residual), nav_ledger_residual=text(residual),
                gross_exposure=text(10 / nav), max_name_exposure=text(10 / nav))
        elif record["kind"] == "ORDER" and "planned" in row and row["session"] > SPLIT_DAY:
            row.update(prior_nav=nav, settled_cash=cash)
    p["summary"].update(max_cash_residual=residual, max_nav_residual=residual,
        last_observed_nav=nav, final_nav=nav)
    assert residual


@pytest.mark.parametrize("arm", ("cap_off", "cap_tilt_100"))
@pytest.mark.parametrize("carried", (False, True))
def test_priced_fractional_split_reconciles_alone_and_before_a_later_carry(base_sources, arm, carried):
    p = _package(base_sources, arm)
    _split_three_for_two(p)
    if carried:
        _mark_carry(p)
    result = _audit(p)
    assert result["fractional_held_splits_with_unobserved_cash_in_lieu"] == 0
    assert result["cash_replay_within_cent"] and result["carry_forward_reconciled"]
    assert result["supplied_evidence_accounting_reconciled"]
    assert result["valuation_only_carry_count"] == int(carried)


def test_unpriced_or_misstated_fractional_split_cash_never_reconciles(base_sources):
    p = _package(base_sources)
    _split_three_for_two(p, journaled=None)
    result = _audit(p)
    assert result["fractional_held_splits_with_unobserved_cash_in_lieu"] == 1
    assert not result["supplied_evidence_accounting_reconciled"]
    p = _package(base_sources)
    _split_three_for_two(p, journaled=Fraction(11))  # The engine actually paid at 10.
    with pytest.raises(r.CompletionRefusal):
        _audit(p)
    # Hiding the producer's own residual does not help: the replay recomputes it.
    p["summary"].update(max_cash_residual=Fraction(0), max_nav_residual=Fraction(0))
    for record in p["records"]:
        if record["kind"] == "NAV" and "record_type" not in record["payload"]:
            record["payload"].update(cash_ledger_residual="0", nav_ledger_residual="0")
    result = _audit(p)
    assert not result["cash_replay_within_cent"] and not result["supplied_evidence_accounting_reconciled"]


@pytest.mark.parametrize("fault", ("missing_field", "whole_split", "not_yet_occurred", "negative"))
def test_split_price_is_only_admitted_for_an_occurred_fractional_split(base_sources, fault):
    p = _package(base_sources)
    _split_three_for_two(p)
    action = next(row["payload"] for row in p["records"] if row["kind"] == "ACTION")
    if fault == "missing_field":
        action.pop("cash_in_lieu_price")
    elif fault == "whole_split":
        action["value"] = Fraction(1, 2)
    elif fault == "not_yet_occurred":
        action["occurred"] = False
    else:
        action["cash_in_lieu_price"] = Fraction(-10)
    with pytest.raises(r.CompletionRefusal):
        _audit(p)


def test_ordinary_ticker_change_of_a_held_stock_does_not_spoil_an_uncarried_week(base_sources):
    p = _package(base_sources)
    p["records"].insert(p["records"].index(_entry(p, "NAV", CARRY_DAY, ordinary=True)),
        {"kind": "COVERAGE", "payload": {"kind": "valuation_carry_basis_change", "session": CARRY_DAY,
            "security_id": SID, "utc": CARRY_DAY + "T05:00:00+00:00"}})
    result = _audit(p)
    assert result["carry_forward_reconciled"] and result["supplied_evidence_accounting_reconciled"]
