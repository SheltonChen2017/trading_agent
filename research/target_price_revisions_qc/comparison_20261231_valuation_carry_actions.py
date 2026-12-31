"""Claimed financial cloud phases for the one-session valuation carry study."""

import re
import time

from . import comparison_20261030_job_status as status
from . import comparison_20261107_sid_cash_single_base_actions as financial
from . import comparison_20261231_valuation_carry_bundle as bundle
from . import comparison_20261231_valuation_carry_progression as progression

MODULE = bundle.PREFIX + "comparison_20261231_valuation_carry_actions.py"
SOURCE_EPOCH = bundle.SOURCE_EPOCH
ActionRefusal = financial.ActionRefusal
api, projects = financial.api, financial.projects
_, _, PRIVATE_ROOT, NATIVE_ROOT = financial._variant_values(True)


def required_sources():
    return financial._source_scope(True)[0]


def _prepare(phase, kwargs):
    try:
        return financial._prepare(phase, carry=True, **kwargs)
    except ActionRefusal:
        raise
    except Exception:
        financial._fail()


def prepare_upload(**kwargs):
    return _prepare("upload", kwargs)


def prepare_compile(**kwargs):
    return _prepare("compile", kwargs)


def prepare_build(**kwargs):
    return _prepare("build", kwargs)


def prepare_launch(**kwargs):
    return _prepare("launch", kwargs)


def _claim_read(descriptor, directory, name, *, claim, check):
    descriptor = financial._descriptor(descriptor)
    if descriptor["name"] != name:
        financial._fail()
    check(financial.SECONDS)
    claim({"input": descriptor})
    raw = financial._read_proof(directory, descriptor)
    check()
    return raw


def _history_entry(entry, action_root, receipt_root, claim, check, action_suffix):
    financial._closed(entry, ("operation_id", "action", "receipt"))
    operation = api._identity(entry["operation_id"])
    raw_action = _claim_read(entry["action"], action_root, operation + action_suffix,
        claim=claim, check=check)
    receipt_name = operation + ".result.json"
    raw_receipt = _claim_read(entry["receipt"], receipt_root, receipt_name, claim=claim, check=check)
    receipt = financial._parse(raw_receipt)
    if type(receipt) is not dict or "receipt" in receipt or financial._wire(receipt) != raw_receipt:
        financial._fail()
    return financial._parse(raw_action), {**receipt, "receipt": entry["receipt"]}


def _inventory_projection(raw, project):
    body = financial._parse(raw)
    if (type(body) is not dict or body.get("success") is not True or body.get("errors") not in (None, [])
            or "projectId" in body and projects._integer(body["projectId"]) != project):
        financial._fail()
    rows = body.get("backtests")
    if type(rows) is not list or type(body.get("count")) is not int or body["count"] != len(rows) or len(rows) > 1000:
        financial._fail()
    jobs = []
    for row in rows:
        if type(row) is not dict or "projectId" in row and projects._integer(row["projectId"]) != project:
            financial._fail()
        job_id, name, state, completed = (row.get(key) for key in
            ("backtestId", "name", "status", "completed"))
        if state == "In Queue...":
            state = "In Queue"
        if (type(job_id) is not str or re.fullmatch("[a-f0-9]{32}", job_id) is None
                or type(name) is not str or not 0 < len(name) <= 160
                or not name.isascii() or not name.isprintable()
                or type(state) is not str or state not in status.KNOWN_STATUS
                or type(completed) is not bool or completed != (state in financial.TERMINAL)):
            financial._fail()
        jobs.append({"job_id": job_id, "name": name, "status": state, "completed": completed})
    return {"project_id": project, "jobs": jobs}


def _verify_progression(action, sources, registry, continuation, *, publish, check):
    """Called inside the fixed executor's shared lock, before launch reservations."""
    plan = action["api_plan"]
    arm = plan["arm"]
    earlier = progression.ARM_ORDER[:progression.ARM_ORDER.index(arm)]
    if not earlier:
        if continuation is not None:
            financial._fail()
        continuation = {"financial_launches": {}, "terminal_statuses": {}, "off_accounting": None}
    financial._closed(continuation, ("financial_launches", "terminal_statuses", "off_accounting"))
    financial._closed(continuation["financial_launches"], earlier)
    financial._closed(continuation["terminal_statuses"], earlier)
    if bool(earlier) != (continuation["off_accounting"] is not None):
        financial._fail()
    lineage = {"git_head": plan["git_head"], "source_hashes": plan["source_hashes"],
        "owner_instruction_sha256": action["financial_spec"]["latest_owner_instruction_sha256"],
        "operation_id": plan["operation_id"], "attempt_id": plan["attempt_id"],
        "reserved_look_id": plan["reserved_look_id"], "action_sha256": financial._sha(financial._wire(action)),
        "created_utc": plan["created_utc"], "expires_utc": plan["expires_utc"]}
    read_limit = len(earlier) * 4 + 2 * bool(earlier)
    publish("progression.spent.json", financial._wire({**lineage, "continuation": continuation,
        "projects": api.REGISTERED_PROJECTS, "max_private_reads": read_limit,
        "max_private_bytes": read_limit * financial.MAX_INPUT_BYTES,
        "max_native_list_requests": len(progression.ARM_ORDER)}))
    reads = 0

    def claim(fields):
        nonlocal reads
        if reads >= read_limit:
            financial._fail()
        reads += 1
        publish("progression-" + str(reads) + ".read.spent.json", financial._wire({**lineage, **fields}))

    launches = {key: _history_entry(continuation["financial_launches"][key], PRIVATE_ROOT, NATIVE_ROOT,
        claim, check, ".action.spent.json") for key in earlier}
    terminals = {key: _history_entry(continuation["terminal_statuses"][key], status.PRIVATE_ROOT,
        status.PRIVATE_ROOT, claim, check, ".operation.spent.json") for key in earlier}
    accounting = None
    if earlier:
        from . import comparison_20261107_sid_cash_single_base_native_results as native
        _, _, _, observer_actions, observer_receipts = native._variant(True)
        accounting = _history_entry(continuation["off_accounting"], observer_actions, observer_receipts,
            claim, check, ".action.spent.json")
    reports = {}
    for key in progression.ARM_ORDER:
        spec = (launches[key][0]["financial_spec"] if key in earlier else action["financial_spec"]
            if key == arm else {"arm": key, "attempt": 1, "operation_id": bundle._operation_prefix(key) + "UNLAUNCHED",
                "prior_attempts_looks_sha256": action["financial_spec"]["prior_attempts_looks_sha256"],
                "latest_owner_instruction_sha256": bundle.OWNER_SHA256})
        _, _, _, reports[key] = financial._candidate(sources, plan["project_bindings_json"].encode("ascii"),
            plan["project_bindings_sha256"], spec, carry=True)
    if financial._sha(reports[arm]) != action["candidate_report_sha256"]:
        financial._fail()

    inventories = {}
    for key in progression.ARM_ORDER:
        project = api.REGISTERED_PROJECTS[api.PROJECT_KEYS[key]]
        request = financial._request("progression", "backtests/list", {"projectId": project})
        check(request["seconds"])
        prefix = "progression-" + api.PROJECT_KEYS[key]
        publish(prefix + ".request.spent.json", financial._wire({**lineage, "request": request}))
        raw, http, credential, owner = projects._native_request(request["endpoint"],
            api._canonical(request["payload"]), request["seconds"], request["max_response_bytes"],
            registry["owner_id"])
        publish(prefix + ".http.json", financial._wire({"http_status": http,
            "returned_bytes": len(raw) if type(raw) is bytes else None}))
        if (http != 200 or projects._integer(owner) != registry["owner_id"]
                or type(raw) is not bytes or not 0 < len(raw) <= request["max_response_bytes"]):
            financial._fail()
        financial.evidence.project_wire(raw, credential=credential)
        inventories[key] = _inventory_projection(raw, project)
        publish(prefix + ".projection.json", financial._wire(inventories[key]))
    check()
    if progression.next_arm(source_head=plan["git_head"], candidate_reports=reports,
            launch_receipts=launches, terminal_observations=terminals, inventories=inventories,
            off_accounting=accounting) != arm:
        financial._fail()
    publish("progression.accepted.json", financial._wire({**lineage, "authorized_next_arm": arm}))


def execute_action(action, *, continuation=None):
    """Execute one fixed action. Later launches require retained OFF and prior-arm receipts."""
    try:
        if continuation is not None and action["phase"] != "launch":
            financial._fail()
        if continuation is not None:
            if len(financial._wire(continuation)) > 32768:
                financial._fail()
            continuation = financial._clone(continuation)
        financial._spec(action["financial_spec"], carry=True)
        sources = financial._load_sources(action, carry=True)
        return financial._dispatch(action, PRIVATE_ROOT, NATIVE_ROOT, api.PRIVATE_ROOT,
            public_sources=sources, transport=projects._native_request, guard=financial._guard,
            clock=api._utcnow, monotonic=time.monotonic, fixture=False, carry=True,
            continuation=continuation)
    except (financial.ActionCancelled, financial.ActionFatal):
        raise
    except Exception:
        financial._fail()
