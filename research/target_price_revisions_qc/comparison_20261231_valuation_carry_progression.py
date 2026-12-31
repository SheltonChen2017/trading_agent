"""Pure launch sequencing for the valuation-only carry research variant.

The caller supplies exact regenerated source manifests and results retained by
the fixed, claimed QuantConnect transports. This function checks their mutual
bindings, not their origin or custody. A returned arm is a candidate for the
next guarded launch, never execution authority or financial acceptance.
"""

from __future__ import annotations

import re

from . import comparison_20261029_project_api as api
from . import comparison_20261030_job_status as job_status


MODULE = "research/target_price_revisions_qc/comparison_20261231_valuation_carry_progression.py"
SOURCE_EPOCH = "TPR-SID-CASH-VALUATION-CARRY-20261231-v1"
READER_EPOCH = "TPR-SID-CASH-VALUATION-CARRY-NATIVE-RESULTS-20261231-v1"
STUDY_ID = "TPR-SIX-UNIVERSE-FIVE-ARM-SID-CASH-20261107-v1"
ARM_ORDER = ("cap_off", "cap_tilt_50", "cap_tilt_100", "cap_tilt_200", "pure_tpr")
NAME_PREFIX = "SID-CASH-VALUATION-CARRY-20261231-"
_READER_NAME_PREFIX = "SID-CASH-VALUATION-CARRY-RESULTS-20261231-"
_FINISHED = frozenset(("Completed", "Completed.", "Runtime Error", "RuntimeError",
    "Error", "Stopped", "Cancelled"))
_SUCCESS = frozenset(("Completed", "Completed."))
_ACCOUNTING_REQUIRED = (
    "carry_forward_reconciled", "supplied_evidence_accounting_reconciled",
    "cash_replay_within_cent", "daily_nav_replay_within_cent", "daily_nav_axis_complete",
    "quantity_replay_matches_journal", "native_journal_fill_fee_agreement",
    "native_nonzero_fill_fee_agreement", "native_zero_fill_event_observation_agreement",
    "native_zero_fill_fee_observation_complete", "summary_replayed_aggregates_agree",
    "journal_framing_replayed", "execution_cash_reconciliation_complete",
    "all_other_exact_weights_preserved_against_recorded_construction",
    "excluded_journal_holdings_orders_and_fills_zero", "excluded_runtime_final_census_zero",
)


class ProgressionRefusal(ValueError):
    """The supplied scope, lineage or accounting evidence was refused."""


def _fail():
    raise ProgressionRefusal("valuation carry progression refused") from None


def _hex(value, size):
    if type(value) is not str or re.fullmatch(r"[a-f0-9]{" + str(size) + r"}", value) is None or set(value) == {"0"}:
        _fail()
    return value


def _identity(value):
    if type(value) is not str or re.fullmatch(r"[A-Za-z0-9_.-]{1,160}", value) is None:
        _fail()
    return value


def _count(value, minimum, maximum):
    if type(value) is not int or not minimum <= value <= maximum:
        _fail()
    return value


def _project(arm):
    return api.REGISTERED_PROJECTS[api.PROJECT_KEYS[arm]]


def _match(value, expected):
    if type(value) is not dict or any(
            key not in value or type(value[key]) is not type(wanted) or value[key] != wanted
            for key, wanted in expected.items()):
        _fail()


def _closed(value, keys):
    if type(value) is not dict or set(value) != set(keys):
        _fail()


def _wire(value):
    return api._canonical(value)


def _digest(value):
    return api._sha(_wire(value))


def _descriptor(value, name, raw=None):
    _closed(value, ("name", "bytes", "sha256"))
    _identity(name)
    _match(value, {"name": name})
    _count(value["bytes"], 1, 4 * 1024 * 1024)
    _hex(value["sha256"], 64)
    if raw is not None:
        _match(value, {"bytes": len(raw), "sha256": api._sha(raw)})
    return value["sha256"]


def _candidate(raw, arm):
    if type(raw) is not bytes or not 0 < len(raw) <= 262144:
        _fail()
    report = api._parse(raw)
    if raw != _wire(report) + b"\n":
        _fail()
    _match(report, {"schema": "tpr-sid-cash-valuation-carry-project-bundle-v1",
        "source_epoch": SOURCE_EPOCH, "study_id": STUDY_ID, "arm": arm,
        "project_id": _project(arm), "valuation_carry_max_trading_sessions": 1,
        "carry_for_execution": False, "economics_accepted": False, "accepted_performance": None})
    _count(report["attempt"], 1, 3)
    _identity(report["candidate_id"])
    _identity(report["operation_id"])
    for name in ("config_sha256", "source_template_closure_sha256", "rendered_source_closure_sha256",
            "policy_sha256", "calendar_sha256", "latest_owner_instruction_sha256",
            "prior_attempts_looks_sha256"):
        _hex(report[name], 64)
    hashes, sizes = report["cloud_source_hashes"], report["cloud_source_bytes"]
    if (type(hashes) is not dict or not 1 <= len(hashes) <= 25 or
            type(sizes) is not dict or set(hashes) != set(sizes) or
            _digest(hashes) != report["rendered_source_closure_sha256"]):
        _fail()
    for name, digest in hashes.items():
        if name not in api.WRITE_FILES:
            _fail()
        _hex(digest, 64)
        _count(sizes[name], 1, 60_000)
    return report


def _scope(plan, arm, operation=None, git_head=None):
    project = _project(arm)
    _match(plan, {"mode": "production", "project_id": project, "arm": arm,
        "project_registration_key": api.PROJECT_KEYS[arm],
        "owner_instruction_sha256": job_status.CREATION_OWNER_SHA256,
        "project_bindings_sha256": job_status.REGISTRY_SHA256})
    actual_head = _hex(plan["git_head"], 40)
    actual_operation = _identity(plan["operation_id"])
    if (git_head is not None and actual_head != git_head or
            operation is not None and actual_operation != operation):
        _fail()
    return actual_operation, actual_head


def _result_receipt(result, operation):
    _match(result, {"status": "completed", "receipt_published": True,
        "lock_cleanup_complete": True, "automatic_retry": False,
        "market_trading_authorized": False, "economics_accepted": False})
    _descriptor(result["receipt"], operation + ".result.json",
        _wire({key: value for key, value in result.items() if key != "receipt"}))


def _successful_rows(result, operation, names):
    rows = result["requests"]
    if type(rows) is not list or len(rows) != len(names):
        _fail()
    for expected, row in zip(names, rows):
        _match(row, {"id": expected, "status": "succeeded", "http_status": 200})
        _descriptor(row["request_claim"], operation + "." + expected + ".request.spent.json")
    return dict(zip(names, rows))


def _launch(evidence, candidate, raw, source_head):
    if type(evidence) is not tuple or len(evidence) != 2:
        _fail()
    action, result = evidence
    arm, project, attempt = candidate["arm"], candidate["project_id"], candidate["attempt"]
    _match(action, {"schema": "tpr-cmp1107-sid-cash-financial-project-action-v1",
        "phase": "launch", "source_epoch": SOURCE_EPOCH, "study_id": STUDY_ID,
        "candidate_report_sha256": api._sha(raw), "generated_source_hashes": candidate["cloud_source_hashes"],
        "generated_source_bytes": candidate["cloud_source_bytes"]})
    _match(action["financial_spec"], {key: candidate[key] for key in ("arm", "attempt",
        "operation_id", "latest_owner_instruction_sha256", "prior_attempts_looks_sha256")})
    plan = action["api_plan"]
    operation, actual_head = _scope(plan, arm, git_head=source_head)
    _match(plan, {"candidate_config_sha256": candidate["config_sha256"], "candidate_attempt": attempt})
    requests = plan["requests"]
    if type(requests) is not list or len(requests) != 3:
        _fail()
    launch_name = NAME_PREFIX + api.PROJECT_KEYS[arm] + "-A" + str(attempt)
    _match(requests[1], {"id": "launch", "endpoint": "backtests/create"})
    _match(requests[1]["payload"], {"projectId": project, "backtestName": launch_name})
    _result_receipt(result, operation)
    _match(result, {"schema": "tpr-cmp1107-sid-cash-native-result-v1",
        "phase": "launch", "source_epoch": SOURCE_EPOCH, "study_id": STUDY_ID,
        "git_head": actual_head, "project_id": project, "arm": arm, "operation_id": operation,
        "candidate_config_sha256": candidate["config_sha256"], "candidate_attempt": attempt,
        "action_sha256": _digest(action), "plan_sha256": _digest(plan),
        "preflight_complete": True, "actual_new_backtests": 1, "new_observed_looks": 1})
    rows = _successful_rows(result, operation, ("metadata", "collaborators", "jobs", "before", "launch", "after"))
    inventory = action["source_inventory"]
    pin = _hex(action["source_inventory_sha256"], 64)
    if _digest(inventory) != pin:
        _fail()
    for name, digest in candidate["cloud_source_hashes"].items():
        _match(inventory[name], {"bytes": candidate["cloud_source_bytes"][name], "sha256": digest})
    job_id = _hex(rows["launch"]["backtest_id"], 32)
    _match(rows["launch"]["projection"], {"backtest_id": job_id})
    _match(result, {"observed_new_backtest_ids": [job_id]})
    for position in ("before", "after"):
        _match(rows[position]["projection"], {"source_inventory_sha256": action["source_inventory_sha256"]})
    return job_id, launch_name


def _terminal(evidence, candidate, job_id):
    if type(evidence) is not tuple or len(evidence) != 2:
        _fail()
    wrapped, result = evidence
    _match(wrapped, {"schema": "tpr-cmp30-job-status-plan-v1"})
    plan = wrapped["api_plan"]
    arm, project = candidate["arm"], candidate["project_id"]
    operation, actual_head = _scope(plan, arm)
    _match(plan, {"candidate_config_sha256": candidate["config_sha256"],
        "candidate_attempt": candidate["attempt"]})
    requests = plan["requests"]
    if type(requests) is not list or len(requests) != 1:
        _fail()
    _match(requests[0], {"id": "job", "endpoint": "backtests/read",
        "payload": {"projectId": project, "backtestId": job_id}})
    _result_receipt(result, operation)
    _match(result, {"schema": "tpr-cmp30-job-status-result-v1", "git_head": actual_head,
        "project_id": project, "backtest_id": job_id, "operation_id": operation,
        "plan_sha256": _digest(wrapped), "http_status": 200, "actual_new_backtests": 0,
        "new_observed_looks": 0})
    metadata = result["metadata"]
    _match(metadata, {"schema": "tpr-cmp30-job-status-projection-v1", "project_id": project,
        "backtest_id": job_id, "entire_wire_validated": True,
        "credential_echo_refused_before_retention": True, "financial_fields_projected": False,
        "economics_accepted": False, "native_origin_independently_attested": False,
        "max_json_nodes": job_status.MAX_NODES, "max_json_depth": job_status.MAX_DEPTH})
    _count(metadata["json_value_nodes"], 1, job_status.MAX_NODES)
    value = metadata["backtest_status"]
    if value not in job_status.KNOWN_STATUS:
        _fail()
    _match(metadata, {"backtest_completed": value in _FINISHED})
    _descriptor(result["request_claim"], operation + ".job.request.spent.json",
        _wire({"plan_sha256": result["plan_sha256"], "request": requests[0],
            "attempt_id": None, "reserved_look_id": None}))
    _descriptor(result["projection"], operation + ".job.projection.json", _wire(metadata))
    wire_digest = _descriptor(result["raw_response"], operation + ".job.response.raw")
    _match(metadata, {"original_wire_sha256": wire_digest,
        "original_wire_bytes": result["raw_response"]["bytes"]})
    _match(result, {"response_bytes": metadata["original_wire_bytes"]})
    return metadata


def _off_accounting(evidence, candidate, terminal, job_id, tracked_jobs):
    if type(evidence) is not tuple or len(evidence) != 2:
        _fail()
    action, result = evidence
    project, terminal_sha = candidate["project_id"], _digest(terminal)
    _match(action, {"phase": "observe", "source_epoch": READER_EPOCH,
        "schema": "tpr-sid-cash-native-results-action-v1"})
    plan = action["api_plan"]
    operation, reader_head = _scope(plan, "cap_off")
    child_job = _hex(plan["child_job_id"], 32)
    reader_config = _hex(plan["candidate_config_sha256"], 64)
    index_sha = _hex(action["native_spec"]["index_descriptor"]["sha256"], 64)
    if child_job in tracked_jobs:
        _fail()
    _match(plan, {"source_epoch": READER_EPOCH, "parent_job_id": job_id,
        "candidate_attempt": candidate["attempt"], "terminal_evidence_sha256": terminal_sha})
    native_spec = action["native_spec"]
    _match(native_spec, {"parent_job_id": job_id, "git_head": reader_head,
        "terminal_evidence_sha256": terminal_sha})
    _match(action["financial_spec"], {key: candidate[key] for key in ("arm", "attempt",
        "operation_id", "latest_owner_instruction_sha256", "prior_attempts_looks_sha256")})
    _match(native_spec, {"financial_spec": action["financial_spec"]})
    _descriptor(action["parent_terminal_evidence"],
        action["parent_terminal_evidence"]["name"], _wire(terminal))
    expected = {"study_id": STUDY_ID, "project_id": project, "arm": "cap_off",
        **{key: candidate[key] for key in ("attempt", "candidate_id", "operation_id", "config_sha256")}}
    source = {key: candidate[key] for key in ("source_template_closure_sha256",
        "rendered_source_closure_sha256")}
    _match(plan["parent_expected"], {**expected, **source,
        **{key: candidate[key] for key in ("policy_sha256", "calendar_sha256")}})
    _result_receipt(result, operation)
    _match(result, {"schema": "tpr-sid-cash-native-results-receipt-v1",
        "phase": "observe", "source_epoch": READER_EPOCH, "study_id": STUDY_ID,
        "project_id": project, "arm": "cap_off", "parent_job_id": job_id,
        "candidate_config_sha256": reader_config, "candidate_attempt": candidate["attempt"],
        "operation_id": operation, "git_head": reader_head, "preflight_complete": True,
        "actual_new_backtests": 0, "new_observed_looks": 0, "observed_new_backtest_ids": [],
        "outcome_processing_looks_completed": 1, "financial_outcome_looks_count": 1,
        "financial_outcome_look": True, "one_of_five_economic_arms": False,
        "action_sha256": _digest(action), "plan_sha256": _digest(plan)})
    rows = _successful_rows(result, operation, ("metadata", "collaborators", "jobs",
        "parent_terminal", "before", "child_terminal", "result_log", "after"))
    for position, observed_job in (("parent_terminal", job_id), ("child_terminal", child_job)):
        _match(rows[position]["projection"], {"parent_job_id": observed_job,
            "parent_terminal_completed": True, "raw_wire_retained": False})
        projection = rows[position]["projection"]
        _hex(projection["parent_status_projection_sha256"], 64)
        projection_sha = _descriptor(rows[position]["raw_response"],
            operation + "." + position + ".projection.json")
        _match(projection, {"parent_status_projection_sha256": projection_sha})
    # An independent terminal reread can have a different original-wire digest.
    for position in ("before", "after"):
        _match(rows[position]["projection"], {"source_inventory_sha256": action["source_inventory_sha256"]})
    report = result["aggregate_report"]
    _match(report, {"source_epoch": READER_EPOCH, "schema": "tpr-sid-cash-native-results-report-v1",
        "status": "completed_private_native_accounting_replay", "root_head": reader_head,
        "parent_job_id": job_id, "actual_child_job_id": child_job,
        "operation_id": native_spec["operation_id"], "parent_config_sha256": candidate["config_sha256"],
        "reader_config_sha256": reader_config, "parent_terminal_evidence_sha256": terminal_sha,
        "end_runtime_custody": True, "completed_read_replay": True, "completed_accounting_processing": True,
        "raw_journal_or_sid_exported": False, "source_inputs_admitted": False,
        "strategy_accepted": False, "canonical_admission": False, "accepted_performance": None})
    _descriptor(result["outcome_processing_look_claim"],
        "observe-look-" + api._sha(_identity(plan["reserved_look_id"]).encode("ascii")) + ".spent.json")
    _descriptor(result["observed_result_frames"], operation + ".aggregate-frames.json")
    report_sha = _descriptor(result["observed_result_report"], operation + ".aggregate-report.json", _wire(report))
    _match(rows["result_log"]["projection"], {"schema": "tpr-sid-cash-aggregate-log-projection-v1",
        "project_id": project, "parent_job_id": job_id, "child_job_id": child_job,
        "reader_config_sha256": reader_config, "aggregate_report_sha256": report_sha,
        "entire_wire_credential_screened": True, "assembled_decoded_credential_screened": True,
        "raw_wire_retained": False, "discarded_prefixes_retained": False,
        "native_origin_authenticated": False, "strategy_accepted": False})
    _count(rows["result_log"]["projection"]["frames"], 1, 33)
    expected["job_id"] = job_id
    completion = report["completion_report"]
    _match(completion, {**expected, **source,
        "schema": "tpr-sid-cash-completion-framing-report-v1",
        "terminal_completed_as_supplied": True, "terminal_evidence_sha256": terminal_sha,
        "index_sha256": index_sha, "summary_index_binding_checked": True})
    chunks = _count(completion["journal_chunks_planned"], 1, 1024)
    _count(report["private_bytes"], chunks + 1, 258 * 1024 * 1024)
    _match(report, {"claims_same_node_verified": chunks + 3, "private_reads": chunks + 1})
    accounting = report["accounting_report"]
    _match(accounting, {**expected, "schema": "tpr-sid-cash-supplied-accounting-report-v1",
        "journal_index_sha256": index_sha, "daily_nav_observations": 1449,
        "execution_masks_replayed": 301, "replayed_position_mismatches": 0,
        "replayed_risk_breaches": 0, "fractional_held_splits_with_unobserved_cash_in_lieu": 0,
        "strategy_accepted": False, "canonical_admission": False, "accepted_performance": None})
    _match(accounting, dict.fromkeys(_ACCOUNTING_REQUIRED, True))
    sessions = _count(accounting["valuation_only_carry_sessions"], 0, 1449)
    count = _count(accounting["valuation_only_carry_count"], sessions, sessions * 4096)
    if bool(count) != bool(sessions):
        _fail()
    _count(accounting["deferred_stale_trades"], 0, 300_000)
    return child_job, _READER_NAME_PREFIX + "OFF-A" + str(candidate["attempt"])


def _live_inventory(inventories, launches, terminal, carrier_child):
    _closed(inventories, ARM_ORDER)
    seen = set()
    active = False
    for arm in ARM_ORDER:
        listing = inventories[arm]
        _closed(listing, ("project_id", "jobs"))
        _match(listing, {"project_id": _project(arm)})
        if type(listing["jobs"]) is not list or len(listing["jobs"]) > 1000:
            _fail()
        accounted = False
        for row in listing["jobs"]:
            _closed(row, ("job_id", "name", "status", "completed"))
            identity = _hex(row["job_id"], 32)
            name = row["name"]
            if (type(name) is not str or not 0 < len(name) <= 160 or not name.isascii()
                    or not name.isprintable() or identity in seen or row["status"] not in job_status.KNOWN_STATUS):
                _fail()
            seen.add(identity)
            complete = row["status"] in _FINISHED
            _match(row, {"completed": complete})
            active |= not complete
            if arm in launches and identity == launches[arm][0]:
                _match(row, {"name": launches[arm][1]})
                if arm in terminal:
                    _match(row, {"status": terminal[arm]["backtest_status"],
                        "completed": terminal[arm]["backtest_completed"]})
                accounted = True
            elif name.startswith(NAME_PREFIX):
                _fail()  # Include uncertain deliveries before considering another launch.
            if carrier_child is not None and identity == carrier_child[0]:
                if arm != "cap_off" or row["status"] not in _SUCCESS or name != carrier_child[1]:
                    _fail()
            elif name.startswith(_READER_NAME_PREFIX) and carrier_child is not None:
                if name == carrier_child[1]:
                    _fail()
        if arm in launches and not accounted:
            _fail()
    if carrier_child is not None and carrier_child[0] not in seen:
        _fail()
    return active


def next_arm(*, source_head, candidate_reports, launch_receipts, terminal_observations,
        inventories, off_accounting=None):
    """Return the next arm in sequence, or None while work is active or complete.

    `source_head` names the fixed financial source at launch. The later native
    observer and status reads may have a distinct actual HEAD and are compared
    to their own plans and receipts. Inventories must be current, complete,
    claimed safe projections for the five registered projects. A failed OFF
    terminal or accounting replay refuses any signal arm. Later arms may follow
    a known terminal failure of a preceding signal arm, without resetting it.
    """
    try:
        _hex(source_head, 40)
        _closed(candidate_reports, ARM_ORDER)
        if type(launch_receipts) is not dict or type(terminal_observations) is not dict:
            _fail()
        prior = ARM_ORDER[:len(launch_receipts)]
        if set(launch_receipts) != set(prior) or not set(terminal_observations) <= set(prior):
            _fail()
        candidates = {arm: _candidate(candidate_reports[arm], arm) for arm in ARM_ORDER}
        if len({row["config_sha256"] for row in candidates.values()}) != len(ARM_ORDER):
            _fail()
        launches = {arm: _launch(launch_receipts[arm], candidates[arm], candidate_reports[arm],
            source_head) for arm in prior}
        jobs = {job for job, _ in launches.values()}
        if len(jobs) != len(launches):
            _fail()
        terminal = {arm: _terminal(evidence, candidates[arm], launches[arm][0])
            for arm, evidence in terminal_observations.items()}
        for arm in prior[:-1]:
            if arm not in terminal or terminal[arm]["backtest_completed"] is not True:
                _fail()  # A launched later arm can never repair a skipped gate.
        off_terminal = terminal.get("cap_off")
        child = None
        if off_accounting is not None:
            if off_terminal is None or off_terminal["backtest_status"] not in _SUCCESS:
                _fail()
            child = _off_accounting(off_accounting, candidates["cap_off"], off_terminal,
                launches["cap_off"][0], jobs)
        elif len(prior) > 1:
            _fail()
        if _live_inventory(inventories, launches, terminal, child):
            return None
        if not prior:
            return "cap_off"
        if (prior[-1] not in terminal or terminal[prior[-1]]["backtest_completed"] is not True
                or len(prior) == len(ARM_ORDER)):
            return None
        if off_terminal["backtest_status"] not in _SUCCESS:
            _fail()
        return ARM_ORDER[len(prior)] if child is not None else None
    except ProgressionRefusal:
        raise
    except (TypeError, ValueError, KeyError, AttributeError, RecursionError):
        _fail()
