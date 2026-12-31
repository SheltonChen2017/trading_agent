"""Offline coverage of fixed valuation-carry project and reader actions."""

import json

import pytest

from research.target_price_revisions_qc import comparison_20261231_valuation_carry_actions as actions
from research.target_price_revisions_qc import comparison_20261231_valuation_carry_native_results as observer
import test_qc_comparison_20261107_sid_cash_single_base_actions as previous
import test_qc_comparison_20261107_sid_cash_single_base_native_results as prior_observer

financial = actions.financial
bundle = actions.bundle
ARMS = actions.progression.ARM_ORDER


def _public(required):
    return {path: (previous.ROOT / path).read_bytes() for path in required}


def _candidate(arm):
    args, _, _ = previous.common(arm)
    args["public_sources"] = _public(actions.required_sources())
    args["financial_spec"].update(operation_id=bundle._operation_prefix(arm) + "FIXTURE",
        latest_owner_instruction_sha256=bundle.OWNER_SHA256)
    _, files, report, report_raw = financial._candidate(args["public_sources"],
        args["project_bindings_raw"], args["expected_project_bindings_sha256"],
        args["financial_spec"], carry=True)
    args["source_inventory"] = {name: {"bytes": len(raw), "sha256": financial._sha(raw)}
        for name, raw in files.items()}
    return args, files, report, report_raw


@pytest.mark.parametrize("arm", ARMS)
def test_fixed_financial_and_native_reader_plans_for_each_arm(arm):
    args, files, report, report_raw = _candidate(arm)
    action = actions.prepare_compile(**args)
    assert financial._validate(action, args["public_sources"], carry=True) == action
    assert action["source_epoch"] == bundle.SOURCE_EPOCH
    assert action["candidate_report_sha256"] == financial._sha(report_raw)
    assert action["generated_source_hashes"] == report["cloud_source_hashes"]
    assert action["api_plan"]["candidate_config_sha256"] == report["config_sha256"]
    with pytest.raises(financial.ActionRefusal):
        financial.prepare_compile(**args)
    with pytest.raises(financial.ActionRefusal):
        financial.prepare_compile(**args, carry=True)
    assert len(action["api_plan"]["source_hashes"]) <= 48

    reader_args, _, _, _, _ = prior_observer.common(arm)
    reader_args["public_sources"] = _public(observer.required_sources())
    reader_args["native_spec"]["financial_spec"] = args["financial_spec"]
    reader_args["native_spec"]["operation_id"] = "TPR-SID-CASH-RESULTS-20261107-VCARRY-FIXTURE"
    reader_args["operation_id"] = "TPR-SID-CASH-NATIVE-20261107-VCARRY-FIXTURE"
    generated, raw_report = observer.build_native_candidate(
        public_sources=reader_args["public_sources"],
        project_bindings_raw=reader_args["project_bindings_raw"],
        expected_project_bindings_sha256=reader_args["expected_project_bindings_sha256"],
        **reader_args["native_spec"])
    assert json.loads(raw_report)["parent_config_sha256"] == report["config_sha256"]
    assert len(generated) == 4
    for name, raw in generated.items():
        assert len(raw) <= 60000
        compile(raw, name, "exec")
    reader_args["source_inventory"] = {name: {"bytes": len(raw), "sha256": financial._sha(raw)}
        for name, raw in {**files, **generated}.items()}
    check = observer.prepare_compile(**reader_args)
    assert observer.native._validate(check, reader_args["public_sources"], carry=True) == check
    assert check["source_epoch"] == observer.SOURCE_EPOCH


@pytest.mark.parametrize("active_arm", (None, "pure_tpr"))
def test_only_off_can_launch_with_zero_retained_receipts_and_all_projects_idle(monkeypatch, active_arm):
    args, _, _, _ = _candidate("cap_off")
    action = actions.prepare_compile(**args)
    calls, claims = [], []
    owner = 123
    active = actions.api.REGISTERED_PROJECTS[actions.api.PROJECT_KEYS[active_arm]] if active_arm else None

    def transport(endpoint, payload, seconds, maximum, expected_owner):
        project = json.loads(payload)["projectId"]
        expected = "progression-" + next(key for key, value in actions.api.REGISTERED_PROJECTS.items()
            if value == project) + ".request.spent.json"
        assert claims[-1][0] == expected
        rows = [{"backtestId": "a"*32, "projectId": project, "name": "older-run",
            "status": "In Progress...", "completed": False}] if project == active else []
        calls.append(project)
        assert (endpoint, seconds, maximum, expected_owner) == ("backtests/list", 20, 2*1024*1024, owner)
        return financial._wire({"success": True, "count": len(rows), "backtests": rows}), 200, "FAKE_TOKEN", owner

    def publish(name, raw):
        claims.append((name, json.loads(raw)))

    monkeypatch.setattr(actions.projects, "_native_request", transport)
    action["phase"] = "launch"
    if active_arm is not None:
        with pytest.raises(financial.ActionRefusal):
            actions._verify_progression(action, args["public_sources"], {"owner_id": owner},
                None, publish=publish, check=lambda *_: None)
    else:
        actions._verify_progression(action, args["public_sources"], {"owner_id": owner},
            None, publish=publish, check=lambda *_: None)
        assert claims[-1][1]["authorized_next_arm"] == "cap_off"
    assert calls == list(actions.api.REGISTERED_PROJECTS.values())
    args, _, _, _ = _candidate("cap_tilt_50")
    action = actions.prepare_compile(**args)
    action["phase"] = "launch"
    with pytest.raises(financial.ActionRefusal):
        actions._verify_progression(action, args["public_sources"], {"owner_id": owner},
            None, publish=publish, check=lambda *_: None)
    assert len(calls) == 5


def test_gate_accepts_the_launch_receipt_the_real_executor_writes(tmp_path, monkeypatch):
    """The gate's other tests use hand-written receipts; this one uses dispatched bytes."""
    monkeypatch.setattr(financial.ops, "_custody", lambda *_, **__: None)
    args, files, _, raw_report = _candidate("cap_off")
    args["source_inventory"]["research.ipynb"] = {"bytes": 3, "sha256": financial._sha(b"{}\n")}
    native_root = tmp_path / "native"

    def dispatch(action, root):
        monkeypatch.setattr(previous.m, "_dispatch_fixture", lambda action, root, native_root, **kwargs:
            financial._dispatch(action, root, native_root, root, guard=lambda _: None,
                monotonic=lambda: 0.0, fixture=True, carry=True,
                **{**kwargs, "public_sources": args["public_sources"]}))
        result = previous.native_fixture(action, root, native_root, files)
        assert result["status"] == "completed"
        return result

    def named(suffix):
        return {**args, "operation_id": "TPR-CMP29-API-SYNTHETIC-CARRY-" + suffix}

    compiled = actions.prepare_compile(**named("COMPILE"))
    first = dispatch(compiled, tmp_path / "compile")
    built = actions.prepare_build(**named("BUILD"), compile_id=previous.COMPILE_ID)
    second = dispatch(built, tmp_path / "build")
    names = {"compile_plan": named("COMPILE")["operation_id"] + ".operation.spent.json",
        "compile_result": named("COMPILE")["operation_id"] + ".result.json",
        "source_before": first["requests"][3]["raw_response"]["name"],
        "compile_response": first["requests"][4]["raw_response"]["name"],
        "source_after": first["requests"][5]["raw_response"]["name"],
        "build_plan": named("BUILD")["operation_id"] + ".operation.spent.json",
        "build_result": named("BUILD")["operation_id"] + ".result.json",
        "build_response": second["requests"][3]["raw_response"]["name"]}
    evidence = {key: {"name": name, "bytes": len((native_root / name).read_bytes()),
        "sha256": financial._sha((native_root / name).read_bytes())} for key, name in names.items()}
    launch = actions.prepare_launch(**named("LAUNCH"), compile_evidence=evidence, compile_id=previous.COMPILE_ID)
    result = dispatch(launch, tmp_path / "launch")
    operation = named("LAUNCH")["operation_id"]

    def entry(root, name):
        raw = (root / name).read_bytes()
        return {"name": name, "bytes": len(raw), "sha256": financial._sha(raw)}

    retained = actions._history_entry({"operation_id": operation,
        "action": entry(tmp_path / "launch", operation + ".action.spent.json"),
        "receipt": entry(native_root, operation + ".result.json")},
        tmp_path / "launch", native_root, lambda _: None, lambda *_: None, ".action.spent.json")
    assert retained == (launch, result)
    # Only the fixture registry and mode differ from a production plan.
    monkeypatch.setattr(actions.progression, "_scope", lambda plan, arm: (plan["operation_id"], plan["git_head"]))
    report = actions.progression._candidate(raw_report, "cap_off")
    assert actions.progression._launch(retained, report, raw_report) == (
        "1" * 32, "SID-CASH-VALUATION-CARRY-20261231-OFF-A1")
