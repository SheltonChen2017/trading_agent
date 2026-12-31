from pathlib import Path

import pytest

from research.target_price_revisions_qc import comparison_20261231_valuation_carry_progression as gate


HEAD = "a" * 40
STATUS_HEAD = "b" * 40
READER_HEAD = "c" * 40
CHILD = "d" * 32


def wire(value):
    return gate.api._canonical(value)


def digest(raw):
    return gate.api._sha(raw)


def descriptor(name, raw=b"bounded synthetic evidence"):
    return {"name": name, "bytes": len(raw), "sha256": digest(raw)}


def candidate(arm):
    number = gate.ARM_ORDER.index(arm) + 1
    hashes = {"main.py": digest(b"main")}
    return {
        "schema": "tpr-sid-cash-valuation-carry-project-bundle-v1",
        "source_epoch": gate.SOURCE_EPOCH, "study_id": gate.STUDY_ID, "arm": arm,
        "project_id": gate._project(arm), "valuation_carry_max_trading_sessions": 1,
        "carry_for_execution": False, "economics_accepted": False, "accepted_performance": None,
        "attempt": 2, "candidate_id": "candidate-" + arm, "operation_id": "financial-" + arm,
        "config_sha256": f"{number:064x}", "source_template_closure_sha256": "2" * 64,
        "rendered_source_closure_sha256": digest(wire(hashes)), "policy_sha256": "3" * 64,
        "calendar_sha256": "4" * 64, "latest_owner_instruction_sha256": "5" * 64,
        "prior_attempts_looks_sha256": "6" * 64, "cloud_source_hashes": hashes,
        "cloud_source_bytes": {"main.py": 4},
    }


def candidate_raw(arm):
    return wire(candidate(arm)) + b"\n"


def identity(report):
    return {key: report[key] for key in ("study_id", "project_id", "arm", "attempt",
        "candidate_id", "operation_id", "config_sha256")}


def financial_spec(report):
    return {key: report[key] for key in ("arm", "attempt", "operation_id",
        "latest_owner_instruction_sha256", "prior_attempts_looks_sha256")}


def plan(arm, operation, head):
    return {
        "mode": "production", "project_id": gate._project(arm), "arm": arm,
        "project_registration_key": gate.api.PROJECT_KEYS[arm],
        "owner_instruction_sha256": gate.job_status.CREATION_OWNER_SHA256,
        "project_bindings_sha256": gate.job_status.REGISTRY_SHA256,
        "git_head": head, "operation_id": operation,
        "candidate_config_sha256": candidate(arm)["config_sha256"], "candidate_attempt": 2,
    }


def seal(result):
    result.pop("receipt", None)
    result["receipt"] = descriptor(result["operation_id"] + ".result.json", wire(result))
    return result


def result_for(plan, **fields):
    return {
        **{key: plan[key] for key in ("project_id", "arm", "git_head", "operation_id",
            "candidate_config_sha256", "candidate_attempt")},
        "status": "completed", "receipt_published": True, "lock_cleanup_complete": True,
        "automatic_retry": False, "market_trading_authorized": False, "economics_accepted": False,
        **fields,
    }


def rows(operation, names):
    return [{"id": name, "status": "succeeded", "http_status": 200,
        "request_claim": descriptor(operation + "." + name + ".request.spent.json"),
        "projection": {}} for name in names]


def job(arm):
    return f"{gate.ARM_ORDER.index(arm) + 1:032x}"


def job_name(arm):
    return gate.NAME_PREFIX + gate.api.PROJECT_KEYS[arm] + "-A2"


def launched(arm):
    report = candidate(arm)
    operation = "launch-" + arm
    inventory = {"main.py": {"bytes": 4, "sha256": digest(b"main")}}
    pin = digest(wire(inventory))
    request = {"id": "launch", "endpoint": "backtests/create", "payload": {
        "projectId": report["project_id"], "backtestName": job_name(arm)}}
    launch_plan = {**plan(arm, operation, HEAD), "requests": [{}, request, {}]}
    action = {
        "schema": "tpr-cmp1107-sid-cash-financial-project-action-v1",
        "phase": "launch", "source_epoch": gate.SOURCE_EPOCH, "study_id": gate.STUDY_ID,
        "candidate_report_sha256": digest(candidate_raw(arm)),
        "generated_source_hashes": report["cloud_source_hashes"],
        "generated_source_bytes": report["cloud_source_bytes"], "api_plan": launch_plan,
        "financial_spec": financial_spec(report), "source_inventory": inventory,
        "source_inventory_sha256": pin,
    }
    recorded = rows(operation, ("metadata", "collaborators", "jobs", "before", "launch", "after"))
    recorded[3]["projection"] = recorded[5]["projection"] = {"source_inventory_sha256": pin}
    recorded[4].update(backtest_id=job(arm), projection={"backtest_id": job(arm)})
    result = result_for(launch_plan, schema="tpr-cmp1107-sid-cash-native-result-v1",
        phase="launch", source_epoch=gate.SOURCE_EPOCH, study_id=gate.STUDY_ID,
        action_sha256=digest(wire(action)), plan_sha256=digest(wire(launch_plan)),
        preflight_complete=True, actual_new_backtests=1, new_observed_looks=1,
        observed_new_backtest_ids=[job(arm)], requests=recorded)
    return action, seal(result)


def observation(arm, state="Completed"):
    operation = "status-" + arm
    project = gate._project(arm)
    request = {"id": "job", "endpoint": "backtests/read", "payload": {
        "projectId": project, "backtestId": job(arm)}}
    status_plan = {**plan(arm, operation, STATUS_HEAD), "requests": [request]}
    wrapped = {"schema": "tpr-cmp30-job-status-plan-v1", "api_plan": status_plan}
    plan_sha = digest(wire(wrapped))
    raw = descriptor(operation + ".job.response.raw")
    metadata = {
        "schema": "tpr-cmp30-job-status-projection-v1", "project_id": project,
        "backtest_id": job(arm), "backtest_status": state,
        "backtest_completed": state in gate._FINISHED, "entire_wire_validated": True,
        "credential_echo_refused_before_retention": True, "financial_fields_projected": False,
        "economics_accepted": False, "native_origin_independently_attested": False,
        "max_json_nodes": gate.job_status.MAX_NODES, "max_json_depth": gate.job_status.MAX_DEPTH,
        "json_value_nodes": 6, "original_wire_sha256": raw["sha256"],
        "original_wire_bytes": raw["bytes"],
    }
    result = result_for(status_plan, schema="tpr-cmp30-job-status-result-v1",
        backtest_id=job(arm), plan_sha256=plan_sha, http_status=200, actual_new_backtests=0,
        new_observed_looks=0, metadata=metadata, raw_response=raw, response_bytes=raw["bytes"],
        request_claim=descriptor(operation + ".job.request.spent.json", wire({
            "plan_sha256": plan_sha, "request": request, "attempt_id": None, "reserved_look_id": None})),
        projection=descriptor(operation + ".job.projection.json", wire(metadata)))
    return wrapped, seal(result)


def accounting(terminal):
    arm, operation, reader_operation = "cap_off", "collect-off", "render-off-reader"
    report = candidate(arm)
    project, pinned = report["project_id"], identity(report)
    terminal_sha = digest(wire(terminal))
    closures = {key: report[key] for key in ("source_template_closure_sha256",
        "rendered_source_closure_sha256")}
    policy = {key: report[key] for key in ("policy_sha256", "calendar_sha256")}
    reader_config = "d" * 64
    index_sha = "e" * 64
    inventory_sha = "f" * 64
    observe_plan = {
        **plan(arm, operation, READER_HEAD), "source_epoch": gate.READER_EPOCH,
        "parent_job_id": job(arm), "child_job_id": CHILD,
        "candidate_config_sha256": reader_config, "parent_expected": {**pinned, **closures, **policy},
        "terminal_evidence_sha256": terminal_sha, "reserved_look_id": "off-accounting",
    }
    action = {
        "schema": "tpr-sid-cash-native-results-action-v1", "phase": "observe",
        "source_epoch": gate.READER_EPOCH, "api_plan": observe_plan,
        "native_spec": {"parent_job_id": job(arm), "git_head": READER_HEAD,
            "terminal_evidence_sha256": terminal_sha, "index_descriptor": {"sha256": index_sha},
            "operation_id": reader_operation, "financial_spec": financial_spec(report)},
        "financial_spec": financial_spec(report), "source_inventory_sha256": inventory_sha,
        "parent_terminal_evidence": descriptor("off-terminal.json", wire(terminal)),
    }
    completion = {
        **pinned, **closures, "job_id": job(arm), "schema": "tpr-sid-cash-completion-framing-report-v1",
        "terminal_completed_as_supplied": True, "terminal_evidence_sha256": terminal_sha,
        "index_sha256": index_sha, "summary_index_binding_checked": True, "journal_chunks_planned": 1024,
    }
    replayed = {
        **pinned, "job_id": job(arm), "schema": "tpr-sid-cash-supplied-accounting-report-v1",
        "journal_index_sha256": index_sha, "daily_nav_observations": 1449, "execution_masks_replayed": 301,
        "replayed_position_mismatches": 0, "replayed_risk_breaches": 0,
        "fractional_held_splits_with_unobserved_cash_in_lieu": 0, "accepted_performance": None,
        "strategy_accepted": False, "canonical_admission": False, "valuation_only_carry_sessions": 2,
        "valuation_only_carry_count": 3, "deferred_stale_trades": 5,
        **dict.fromkeys(gate._ACCOUNTING_REQUIRED, True),
    }
    aggregate = {
        "source_epoch": gate.READER_EPOCH, "schema": "tpr-sid-cash-native-results-report-v1",
        "status": "completed_private_native_accounting_replay", "root_head": READER_HEAD,
        "parent_job_id": job(arm), "actual_child_job_id": CHILD, "operation_id": reader_operation,
        "parent_config_sha256": report["config_sha256"], "reader_config_sha256": reader_config,
        "parent_terminal_evidence_sha256": terminal_sha, "end_runtime_custody": True,
        "completed_read_replay": True, "completed_accounting_processing": True,
        "raw_journal_or_sid_exported": False, "source_inputs_admitted": False,
        "strategy_accepted": False, "canonical_admission": False, "accepted_performance": None,
        "claims_same_node_verified": 1027, "private_bytes": 1025 * 2048, "private_reads": 1025,
        "completion_report": completion, "accounting_report": replayed,
    }
    calls = rows(operation, ("metadata", "collaborators", "jobs", "parent_terminal", "before",
        "child_terminal", "result_log", "after"))
    for position, name, observed in ((3, "parent_terminal", job(arm)), (5, "child_terminal", CHILD)):
        reread = descriptor(operation + "." + name + ".projection.json", b"independent reread")
        calls[position].update(raw_response=reread, projection={"parent_job_id": observed,
            "parent_terminal_completed": True, "raw_wire_retained": False,
            "parent_status_projection_sha256": reread["sha256"]})
    calls[4]["projection"] = calls[7]["projection"] = {"source_inventory_sha256": inventory_sha}
    calls[6]["projection"] = {
        "schema": "tpr-sid-cash-aggregate-log-projection-v1", "project_id": project,
        "parent_job_id": job(arm), "child_job_id": CHILD, "reader_config_sha256": reader_config,
        "entire_wire_credential_screened": True, "assembled_decoded_credential_screened": True,
        "raw_wire_retained": False, "discarded_prefixes_retained": False,
        "native_origin_authenticated": False, "strategy_accepted": False, "frames": 2,
    }
    result = result_for(observe_plan, schema="tpr-sid-cash-native-results-receipt-v1",
        phase="observe", source_epoch=gate.READER_EPOCH, study_id=gate.STUDY_ID,
        parent_job_id=job(arm), preflight_complete=True, actual_new_backtests=0, new_observed_looks=0,
        observed_new_backtest_ids=[], outcome_processing_looks_completed=1, financial_outcome_looks_count=1,
        financial_outcome_look=True, one_of_five_economic_arms=False, action_sha256=digest(wire(action)),
        plan_sha256=digest(wire(observe_plan)), requests=calls, aggregate_report=aggregate,
        outcome_processing_look_claim=descriptor("observe-look-" +
            digest(observe_plan["reserved_look_id"].encode("ascii")) + ".spent.json"),
        observed_result_frames=descriptor(operation + ".aggregate-frames.json"))
    return action, seal_accounting(result)


def seal_accounting(result):
    observed = descriptor(result["operation_id"] + ".aggregate-report.json", wire(result["aggregate_report"]))
    result["observed_result_report"] = observed
    result["requests"][6]["projection"]["aggregate_report_sha256"] = observed["sha256"]
    return seal(result)


def row(identity, name, state):
    return {"job_id": identity, "name": name, "status": state, "completed": state in gate._FINISHED}


def case(*states, include_accounting=False):
    inputs = {
        "candidate_reports": {arm: candidate_raw(arm) for arm in gate.ARM_ORDER},
        "launch_receipts": {}, "terminal_observations": {}, "inventories": {
            arm: {"project_id": gate._project(arm), "jobs": []} for arm in gate.ARM_ORDER},
    }
    for arm, state in zip(gate.ARM_ORDER, states):
        inputs["launch_receipts"][arm] = launched(arm)
        inputs["inventories"][arm]["jobs"].append(row(job(arm), job_name(arm), state))
        inputs["terminal_observations"][arm] = observation(arm, state)
    if include_accounting:
        inputs["off_accounting"] = accounting(inputs["terminal_observations"]["cap_off"][1]["metadata"])
        inputs["inventories"]["cap_off"]["jobs"].append(row(CHILD,
            "SID-CASH-VALUATION-CARRY-RESULTS-20261231-OFF-A2", "Completed"))
    return inputs


@pytest.mark.parametrize("states, has_accounting, expected", [
    ((), False, "cap_off"),
    (("In Progress...",), False, None),
    (("Completed",), False, None),
    (("Completed",), True, "cap_tilt_50"),
    (("Completed", "Runtime Error"), True, "cap_tilt_100"),
    (("Completed", "Completed", "Stopped"), True, "cap_tilt_200"),
    (("Completed", "Completed", "Completed", "Completed"), True, "pure_tpr"),
    (("Completed", "Completed", "Completed", "Completed", "Completed"), True, None),
])
def test_only_next_serial_guarded_arm_is_returned(states, has_accounting, expected):
    assert gate.next_arm(**case(*states, include_accounting=has_accounting)) == expected


def test_active_unrelated_job_blocks_launch_until_terminal():
    scope = case()
    scope["inventories"]["cap_tilt_200"]["jobs"].append(row("e" * 32, "Historical (a)", "Running"))
    assert gate.next_arm(**scope) is None
    scope["inventories"]["cap_tilt_200"]["jobs"][0].update(status="Runtime Error", completed=True)
    assert gate.next_arm(**scope) == "cap_off"


def test_unknown_current_job_or_missing_prior_evidence_never_advances():
    scope = case("Completed", include_accounting=True)
    scope["inventories"]["cap_tilt_50"]["jobs"].append(row(job("cap_tilt_50"),
        job_name("cap_tilt_50"), "Completed"))
    with pytest.raises(gate.ProgressionRefusal):
        gate.next_arm(**scope)
    scope = case("Completed", "Completed", include_accounting=True)
    scope["terminal_observations"].pop("cap_off")
    with pytest.raises(gate.ProgressionRefusal):
        gate.next_arm(**scope)


def test_terminal_job_cannot_advance_without_independent_exact_status_receipt():
    scope = case("Completed", "Completed", include_accounting=True)
    scope["terminal_observations"].pop("cap_tilt_50")
    assert gate.next_arm(**scope) is None
    with pytest.raises(gate.ProgressionRefusal):
        gate.next_arm(**case("Runtime Error"))


@pytest.mark.parametrize("field, invalid", [
    ("carry_forward_reconciled", False),
    ("cash_replay_within_cent", 1),
    ("daily_nav_observations", 1448),
    ("execution_masks_replayed", 300),
    ("native_nonzero_fill_fee_agreement", False),
    ("valuation_only_carry_count", 1),
    ("replayed_risk_breaches", 1),
    ("fractional_held_splits_with_unobserved_cash_in_lieu", 1),
])
def test_completed_native_child_does_not_replace_any_accounting_gate(field, invalid):
    scope = case("Completed", include_accounting=True)
    result = scope["off_accounting"][1]
    result["aggregate_report"]["accounting_report"][field] = invalid
    seal_accounting(result)
    with pytest.raises(gate.ProgressionRefusal):
        gate.next_arm(**scope)


@pytest.mark.parametrize("field, invalid", [
    ("parent_job_id", "e" * 32), ("reader_config_sha256", "e" * 64),
    ("root_head", HEAD), ("parent_config_sha256", "e" * 64),
    ("status", "private_read_or_native_replay_refused"), ("claims_same_node_verified", 1026),
    ("private_reads", 1024),
])
def test_accounting_report_refuses_other_lineage_even_with_rehashed_receipts(field, invalid):
    scope = case("Completed", include_accounting=True)
    result = scope["off_accounting"][1]
    result["aggregate_report"][field] = invalid
    seal_accounting(result)
    with pytest.raises(gate.ProgressionRefusal):
        gate.next_arm(**scope)


def test_inventory_has_to_include_exact_terminal_child():
    scope = case("Completed", include_accounting=True)
    scope["inventories"]["cap_off"]["jobs"].pop()
    with pytest.raises(gate.ProgressionRefusal):
        gate.next_arm(**scope)


def test_a_record_commit_between_arms_keeps_the_study_but_changed_source_does_not():
    scope = case("Completed", "Completed", include_accounting=True)
    action, result = scope["launch_receipts"]["cap_tilt_50"]
    action["api_plan"]["git_head"] = result["git_head"] = "9" * 40  # OFF launched from HEAD.
    result.update(action_sha256=digest(wire(action)), plan_sha256=digest(wire(action["api_plan"])))
    seal(result)
    assert gate.next_arm(**scope) == "cap_tilt_100"
    result["git_head"] = HEAD  # The receipt must still name its own launch commit.
    seal(result)
    with pytest.raises(gate.ProgressionRefusal):
        gate.next_arm(**scope)
    scope = case("Completed", include_accounting=True)
    changed = {**candidate("cap_off"), "source_template_closure_sha256": "8" * 64}
    scope["candidate_reports"]["cap_off"] = wire(changed) + b"\n"
    with pytest.raises(gate.ProgressionRefusal):
        gate.next_arm(**scope)


def test_launch_receipt_integrity_stays_bound():
    scope = case("Completed", include_accounting=True)
    scope["launch_receipts"]["cap_off"][1]["receipt"]["sha256"] = "a" * 64
    with pytest.raises(gate.ProgressionRefusal):
        gate.next_arm(**scope)


def test_regenerated_reports_for_every_arm_enter_the_first_gate():
    from research.target_price_revisions_qc import comparison_20261231_valuation_carry_bundle as bundle
    from test_qc_comparison_20261107_sid_cash_single_base_actions import registry

    root = Path(__file__).resolve().parents[2]
    sources = {path: (root / path).read_bytes() for path in bundle.REQUIRED_SOURCES}
    registry_raw = wire(registry())
    scope = case()
    for arm in gate.ARM_ORDER:
        _, scope["candidate_reports"][arm] = bundle.build_cash_candidate(public_sources=sources,
            project_bindings_raw=registry_raw, expected_project_bindings_sha256=digest(registry_raw),
            arm=arm, operation_id=bundle._operation_prefix(arm) + "SYNTHETIC",
            attempt=1, prior_attempts_looks_sha256="d" * 64,
            latest_owner_instruction_sha256=bundle.OWNER_SHA256)
    assert gate.next_arm(**scope) == "cap_off"
