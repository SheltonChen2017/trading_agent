"""Private source-format evidence conservation; never custody or input admission.

The driver owns sequential original source leases and their successful exits.
This pure one-shot ledger conserves canonical producer observations and exact
monthly raw pages. Its completed iterator yields only a PROVISIONAL report;
neither canonical types nor saved JSON establish current filesystem custody.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
import json
import sys
from types import FrameType, GeneratorType

from data.hashing import canonical_json, hash_bytes, hash_payload
import research.short_interest_etf.native_monthly_market_qualification as monthly
import research.short_interest_etf.sharadar_terminal_consideration as terminal
import research.short_interest_etf.terminal_original_evidence as originals


SCHEMA = "si-retained-companion-ledger-v1"
MAX_MONTHLY_PANELS, MAX_MONTHLY_ROWS = 112, 32_000_000
MAX_MONTHLY_RAW_BYTES, MAX_PANEL_BYTES = 8 * 1024 ** 3, 256 * 1024 ** 2
MAX_COMPONENT_BYTES, MAX_RECORD_BYTES = 128 * 1024 ** 2, 256 * 1024 ** 2
MAX_RECORDS, MAX_OUTPUT_BYTES = 40_000_000, 64 * 1024 ** 3
_CATALOGUE = tuple((table, month) for month, unused_start, unused_end in monthly.inputs.MONTHS for table in monthly.inputs.TABLES)
_COMPONENTS = ("monthly", "selected_terminal_actions", "named_terminal_originals")
_CODES = frozenset("arguments types bounds factory changed started incomplete latched order conservation input".split())
_ISSUED, _FAILED, _STARTED = {}, set(), set()


class RetainedCompanionRefusal(ValueError):
    """Only fixed codes; private data and arbitrary exception text stay private."""


def _require(value, code):
    if not value: raise RetainedCompanionRefusal("REFUSED: " + code)


def failure_summary(error):
    code = None
    if type(error) is RetainedCompanionRefusal:
        args = BaseException.args.__get__(error, BaseException)
        if type(args) is tuple and len(args) == 1 and type(args[0]) is str:
            code = next((item for item in _CODES if args[0] == "REFUSED: " + item), None)
    return {"category": "local_contract_refusal" if code else "unknown_local_error", "contract_code": code, "errno_name": None}


def authority():
    return {"provisional_source_format_ledger_only": True,
        "source_custody_verified": False, "simultaneous_source_stability_claimed": False,
        "future_filesystem_custody_claimed": False, "source_admitted": False,
        "data_or_fitness_admitted": False, "native_identity_admitted": False,
        "share_class_admitted": False, "USD_currency_admitted": False,
        "session_eligibility_admitted": False, "candidate_pool_admitted": False,
        "terminal_economics_admitted": False, "payment_cash_clock_admitted": False,
        "historical_availability_verified": False, "point_in_time_data": False,
        "actual_input_execution_admitted": False, "ready_for_backtesting": False,
        "outcome_access_authorized": False, "qc_authorized": False, "trading_authority": False,
        "provider_HTTP": 0, "credential_reads": 0, "new_claims": 0, "new_STARTs": 0,
        "new_charged_bytes": 0, "outcome_looks": 0, "allocated_alpha": 0, "qc_attempts": 0}


def ledger_policy():
    return {"schema": SCHEMA + "-policy", "components": list(_COMPONENTS),
        "monthly_catalogue": [list(item) for item in _CATALOGUE],
        "monthly_policy_sha256": hash_payload(monthly.qualification_policy()),
        "consideration_protocol_sha256": terminal.PROTOCOL_SHA256,
        "original_evidence_protocol_sha256": originals.PROTOCOL_SHA256,
        "maximum_monthly_panels": MAX_MONTHLY_PANELS, "maximum_monthly_rows": MAX_MONTHLY_ROWS,
        "maximum_monthly_raw_bytes": MAX_MONTHLY_RAW_BYTES, "maximum_panel_bytes": MAX_PANEL_BYTES,
        "maximum_component_bytes": MAX_COMPONENT_BYTES, "maximum_record_bytes": MAX_RECORD_BYTES,
        "maximum_records": MAX_RECORDS, "maximum_output_bytes": MAX_OUTPUT_BYTES,
        "memory": "one_panel_or_bounded_component_and_one_record_not_all_corpus_outputs",
        "monthly": "exact_original_UTF8_raw_page_once_plus_unchanged_normalized_or_refused_producer_rows_and_metadata",
        "financials": "producer_exact_rationals_only_rawOHLC_adj_times_unadj_over_close_rawvol_volume_times_close_over_unadj_no_rounding",
        "daily_cap": "producer_issuer_USD_source_units_never_class_shares_or_currency_proof",
        "actions": "all_SELECTED_terminal_ACTIONS_dictionary_entries_packages_not_all_ACTIONS_rows",
        "originals": "named_TWTR_FRC_pilot_original_UTF8_raw_once_quotations_cues_overflow_and_null_semantics_not_full_study_coverage",
        "null": "producer_semantic_null_is_not_source_absence_no_pay_clock_cash_proxy_FIGI_or_availability_inference",
        "completion": "original_created_generators_single_owned_iterator_exact_catalogue_all_drains_and_boundary_checks_provisional_only",
        "custody": "driver_original_sequential_source_exits_and_code_runtime_witness_separate_no_expired_callback_reentry",
        "authority": authority()}


def _generator_status(stream):
    _require(type(stream) is GeneratorType, "types")
    return ("running" if stream.gi_running else "closed" if stream.gi_frame is None else
        "suspended" if stream.gi_suspended else "created")


def _created(stream):
    _require(type(stream) is GeneratorType and _generator_status(stream) == "created", "types")
    return (stream, stream.gi_frame, stream.gi_code, stream.gi_frame.f_globals, stream.gi_frame.f_lasti, "created")


def _watch(state):
    for stream, frame, code, namespace, offset, status in state["watches"].values():
        _require(type(stream) is GeneratorType and stream.gi_code is code and _generator_status(stream) == status, "changed")
        if status != "closed":
            _require(stream.gi_frame is frame and frame.f_globals is namespace and frame.f_lasti == offset, "changed")
        else: _require(stream.gi_frame is None, "changed")


def _next(state, role):
    _watch(state); stream, frame, code, namespace, unused_offset, unused_status = state["watches"][role]
    try: value = next(stream)
    except StopIteration:
        _require(_generator_status(stream) == "closed", "conservation")
        state["watches"][role] = stream, frame, code, namespace, None, "closed"
        return False, None
    _require(_generator_status(stream) == "suspended" and stream.gi_frame is frame, "changed")
    state["watches"][role] = stream, frame, code, namespace, frame.f_lasti, "suspended"
    return True, value


def _latch(value):
    _runtime_fail(value)



def _access(value):
    caller = sys._getframe(1)
    _require(caller.f_globals is globals() and caller.f_code in (_BUILD_CODE, _ITERATE_CODE, _SUMMARY_CODE, _START_CODE, _INPUT_CODE), "factory")
    row = _ISSUED.get(id(value))
    try:
        _require(type(value) is RetainedCompanionLedger and type(row) is tuple and len(row) == 3
            and row[0] is value and value._anchor is value._identity is row[1], "factory")
        _registered()
        return _runtime_state(value, caller)
    except BaseException:
        _latch(value); raise


@dataclass(frozen=True, slots=True, init=False, eq=False, repr=False)
class RetainedCompanionLedger:
    _anchor: tuple
    _identity: tuple
    def __init__(self): raise RetainedCompanionRefusal("REFUSED: factory")
    def __repr__(self): return "<RetainedCompanionLedger private provisional; no admission>"
    def iter_private_records(self):
        state = _access(self)
        try:
            _runtime_start(self)
            state["iterator"] = _iterate(self, state)
            _runtime_checkpoint(self, state)
            return state["iterator"]
        except BaseException: _latch(self); raise
    def provisional_summary(self):
        state = _access(self)
        try:
            own, source = state.get("iterator"), self._anchor[0]
            issued = _lookup_completion(self)
            _require(type(own) is GeneratorType and _generator_status(own) == "closed"
                and _generator_status(source) == "closed"
                and type(issued) is tuple and issued[0] is self and issued[1] is state
                and state.get("completion") is issued, "incomplete")
            return json.loads(issued[2])
        except BaseException: _latch(self); raise
    @property
    def provisional_sha256(self): return hash_bytes(canonical_json(self.provisional_summary()).encode())
    def require_actual_input(self):
        _access(self); _latch(self)
        raise RetainedCompanionRefusal("REFUSED: input")


def _monthly_records(stream, state):
    state["watches"]["monthly"] = _created(stream)
    for expected in _CATALOGUE:
        present, panel = _next(state, "monthly")
        _require(present and type(panel) is monthly.MonthlyMarketQualification, "types")
        panel._guard(); panel_anchor = panel._anchor; raw = panel.to_bytes()
        _require(type(raw) is bytes and len(raw) <= MAX_PANEL_BYTES, "bounds")
        digest = hash_bytes(raw); payload = json.loads(raw)
        _require(canonical_json(payload).encode() == raw and digest == panel.sha256
            and payload["schema"] == monthly.SCHEMA
            and (payload["table"], payload["month"]) == expected
            and payload["qualification_policy_sha256"] == hash_payload(monthly.qualification_policy()), "order")
        pages = panel._pages
        _require(canonical_json(payload["authority"]) == canonical_json(monthly._authority()), "changed")
        _require(type(pages) is tuple and len(pages) == len(payload["page_origins"])
            and 0 < len(pages) <= 64 and type(payload["rows"]) is list, "conservation")
        page_anchors = tuple((page, page._anchor) for page in pages)
        context = {"table": expected[0], "month": expected[1], "qualification_sha256": digest}
        yield "monthly_panel_header", context, {key: item for key, item in payload.items() if key != "rows"}
        for page, origin in zip(pages, payload["page_origins"], strict=True):
            page._guard(); source = page.raw
            _require(type(origin) is dict and type(origin["row_count"]) is int and 0 <= origin["row_count"] <= monthly.inputs.PAGE_LIMIT, "conservation")
            _require(type(source) is bytes and len(source) <= monthly.inputs.MAXIMUM_BYTES
                and hash_bytes(source) == page.source_file_sha256 == origin["source_file_sha256"], "changed")
            state["monthly_raw_bytes"] += len(source)
            _require(state["monthly_raw_bytes"] <= MAX_MONTHLY_RAW_BYTES, "bounds")
            yield "monthly_raw_page", context, {"capture": {name: getattr(page, name) for name in monthly._PAGE_FIELDS if name != "raw"},
                "original_raw_UTF8": source.decode("utf-8")}
        page_number = row_number = 0
        for record in payload["rows"]:
            while page_number < len(pages) and row_number == payload["page_origins"][page_number]["row_count"]:
                page_number += 1; row_number = 0
            _require(type(record) is dict and page_number < len(pages), "conservation")
            origin = record["source_origin"]
            _require(type(origin) is dict and type(origin["page_number"]) is int and type(origin["row_index"]) is int
                and origin["page_number"] == page_number and origin["row_index"] == row_number
                and origin["source_file_sha256"] == pages[page_number].source_file_sha256, "conservation")
            state["monthly_rows"] += 1; row_number += 1
            _require(state["monthly_rows"] <= MAX_MONTHLY_ROWS, "bounds")
            yield "monthly_" + expected[0] + "_row", context, record
        _require(sum(origin["row_count"] for origin in payload["page_origins"]) == len(payload["rows"]), "conservation")
        # Full original producer/snapshot checks occur once at the boundary,
        # never once per row; the source driver independently audits its lease.
        panel._guard(); _require(panel._anchor is panel_anchor and canonical_json(payload).encode() == raw
            and hash_bytes(panel.to_bytes()) == digest, "changed")
        for page, anchor in page_anchors:
            _require(page._anchor is anchor and page._identity is anchor, "changed")
            page._guard(); _require(hash_bytes(page.raw) == page.source_file_sha256, "changed")
        state["panels"].append(canonical_json(context).encode())
    present, unused = _next(state, "monthly")
    _require(not present and len(state["panels"]) == MAX_MONTHLY_PANELS, "conservation")
    state["monthly_exhausted"] = True
    del state["watches"]["monthly"]


def _consideration_records(value):
    _require(type(value) is terminal.SharadarTerminalConsideration, "types")
    _require(type(value._report_bytes) is bytes and len(value._report_bytes) <= MAX_COMPONENT_BYTES, "bounds")
    seal = value._seal
    payload = value.to_payload(); raw = canonical_json(payload).encode()
    _require(len(raw) <= MAX_COMPONENT_BYTES and raw == value._report_bytes, "changed")
    digest = hash_bytes(raw); context = {"report_bytes_sha256": digest, "producer_report_sha256": payload["report_sha256"]}
    roles = ("dictionary_entries", "terminal_events", "packages")
    _require(all(type(payload[name]) is list for name in roles)
        and len(payload["dictionary_entries"]) <= 100000 and len(payload["terminal_events"]) <= 2000000
        and len(payload["packages"]) <= 2000000 and payload["all_selected_rows_retained"] is True, "bounds")
    yield "selected_terminal_actions_header", context, {key: item for key, item in payload.items() if key not in roles}
    for name, role in (("dictionary_entries", "actiontypes_dictionary_entry"), ("terminal_events", "selected_terminal_action"), ("packages", "terminal_package")):
        for number, record in enumerate(payload[name]):
            yield role, {**context, "record_ordinal": number}, record
    _require(value._seal is seal and value._seal_anchor is seal and canonical_json(payload).encode() == raw
        and canonical_json(value.to_payload()).encode() == raw, "changed")


def _original_records(value):
    _require(type(value) is originals.TerminalOriginalEvidence, "types")
    _require(type(value._payload_json) is str and len(value._payload_json) <= MAX_COMPONENT_BYTES, "bounds")
    source = value.documents, value.retrieved_at, value._payload_json
    payload = value.to_payload(); raw = canonical_json(payload).encode()
    _require(len(raw) <= MAX_COMPONENT_BYTES and raw.decode() == value._payload_json, "bounds")
    digest = hash_bytes(raw); context = {"report_bytes_sha256": digest, "producer_report_sha256": payload["report_sha256"]}
    _require(type(payload["documents"]) is list and 0 < len(payload["documents"]) <= 2, "conservation")
    yield "named_terminal_originals_header", context, {key: item for key, item in payload.items() if key != "documents"}
    observed = Counter()
    document_fields = ("descriptor_json", "descriptor_sha256", "raw", "raw_sha256", "received_at", "content_type", "original_protocol_sha256", "original_report_sha256")
    document_anchors = tuple((item, tuple(getattr(item, field) for field in document_fields)) for item in value.documents)
    _require(len(document_anchors) == len(payload["documents"]), "conservation")
    for number, document in enumerate(payload["documents"]):
        case = document["descriptor"]["case"]; observed[case] += 1
        _require(case in {"TWTR", "FRC"} and type(document["assertions"]) is list and type(document["cue_inventory"]) is list, "conservation")
        own = {**context, "document_ordinal": number, "descriptor_sha256": document["descriptor_sha256"],
            "raw_document_sha256": document["raw_document_sha256"]}
        captured = document_anchors[number][0]
        _require(type(captured) is originals.CapturedTerminalOriginal, "types")
        captured.__post_init__()
        _require(len(captured.raw) <= originals.MAXIMUM_BYTES and captured.raw_sha256 == document["raw_document_sha256"], "bounds")
        yield "original_raw_document", own, {"capture": {field: getattr(captured, field) for field in document_fields if field != "raw"},
            "original_raw_UTF8": captured.raw.decode("utf-8")}
        yield "original_document", own, {key: item for key, item in document.items() if key not in {"assertions", "cue_inventory"}}
        for record in document["cue_inventory"]: yield "original_cue_inventory", own, record
        for record in document["assertions"]: yield "original_quotation", own, record
    for case in ("TWTR", "FRC"):
        if not observed[case]:
            yield "missing_named_pilot_case", context, {"case": case, "captured_in_this_pilot_evidence": False,
                "full_study_coverage_claimed": False, "semantic_or_cash_absence_inferred": False}
    _require(all(all(getattr(item, field) is original for field, original in zip(document_fields, values)) for item, values in document_anchors), "changed")
    _require(value.documents is source[0] and value.retrieved_at is source[1] and value._payload_json is source[2]
        and canonical_json(payload).encode() == raw and canonical_json(value.to_payload()).encode() == raw, "changed")


def _iterate(value, state):
    finished = False
    try:
        _require(_access(value) is state, "factory")
        _require(state["iterator"].gi_frame is sys._getframe() and state["iterator"].gi_running, "factory")
        state["counts"], state["chains"] = Counter(), {}
        state["all_chain"] = hash_payload([SCHEMA, hash_payload(ledger_policy())])
        for expected in _COMPONENTS:
            present, item = _next(state, "components")
            _require(present and type(item) is tuple and len(item) == 2 and item[0] == expected, "order")
            records = (_monthly_records(item[1], state) if expected == "monthly" else
                _consideration_records(item[1]) if expected == "selected_terminal_actions" else _original_records(item[1]))
            for role, origin, record in records:
                _require(_access(value) is state, "factory"); _watch(state)
                encoded = canonical_json({"schema": SCHEMA + "-record", "role": role, "origin": origin, "producer_record": record}).encode()
                state["total_bytes"] += len(encoded); state["total"] += 1
                _require(len(encoded) <= MAX_RECORD_BYTES and state["total"] <= MAX_RECORDS and state["total_bytes"] <= MAX_OUTPUT_BYTES, "bounds")
                state["counts"][role] += 1
                record_digest = hash_bytes(encoded)
                if role not in state["chains"]: state["chains"][role] = hash_payload([SCHEMA, role])
                state["chains"][role] = hash_payload([state["chains"][role], record_digest])
                state["all_chain"] = hash_payload([state["all_chain"], record_digest])
                _runtime_checkpoint(value, state)
                yield encoded
                _require(_access(value) is state, "factory"); _watch(state)
        present, unused = _next(state, "components")
        _require(not present and state["monthly_exhausted"], "conservation")
        state["watches"].clear()  # Do not retain ended source-generator frames.
        payload = {"schema": SCHEMA, "status": "provisional_source_format_evidence_only",
            "policy_sha256": hash_payload(ledger_policy()), "source_context_closure_attested": False,
            "monthly_panels": [json.loads(raw) for raw in state["panels"]], "monthly_rows": state["monthly_rows"], "monthly_raw_bytes": state["monthly_raw_bytes"],
            "record_counts": dict(sorted(state["counts"].items())), "record_chains": dict(sorted(state["chains"].items())),
            "records": state["total"], "encoded_record_bytes": state["total_bytes"], "all_records_sha256": state["all_chain"],
            "selected_ACTIONS_only": True, "named_originals_pilot_only": True, "authority": authority()}
        state["completion"] = _store_completion(value, state, canonical_json(payload).encode(), sys._getframe())
        _runtime_checkpoint(value, state)
        finished = True
    except BaseException: _latch(value); raise
    finally:
        if not finished: _latch(value)


def bind_retained_companion_ledger(components):
    _registered(); _runtime_begin(components)
    watch = _created(components)
    value = object.__new__(RetainedCompanionLedger)
    anchor = components, object()
    object.__setattr__(value, "_anchor", anchor); object.__setattr__(value, "_identity", anchor)
    state = {"failed": False, "watches": {"components": watch}, "panels": [], "monthly_rows": 0,
        "monthly_raw_bytes": 0, "monthly_exhausted": False, "total": 0, "total_bytes": 0, "counts": Counter(), "chains": {}, "all_chain": None}
    del watch
    _runtime_issue(value, anchor, state)
    _access(value); return value


def _runtime_registry():
    original = None; started = failed = attempted = False; signature = None; exposed = False; source = None
    error, getframe = RetainedCompanionRefusal, sys._getframe
    build_code, access_code, start_code, iterate_code = _BUILD_CODE, _access.__code__, _START_CODE, _ITERATE_CODE
    issued_mirror, failed_mirror, started_mirror = _ISSUED, _FAILED, _STARTED
    def refuse(code): raise error("REFUSED: " + code)
    def fail(value):
        nonlocal failed
        if original is not None and original[0] is value:
            failed = True; original[3]["failed"] = True; failed_mirror.add(id(value))
    def mirror():
        if original is None:
            if issued_mirror or failed_mirror or started_mirror: refuse("changed")
            return
        value, anchor, token, state, frame = original
        if not (len(issued_mirror) == 1 and issued_mirror.get(id(value)) is token
                and all(type(item) is int for item in failed_mirror | started_mirror)
                and failed_mirror == ({id(value)} if failed else set())
                and started_mirror == ({id(value)} if started else set())):
            fail(value); refuse("changed")
        if not (frame.f_code is build_code and frame.f_globals is globals()
                and frame.f_locals.get("value") is value and frame.f_locals.get("anchor") is anchor
                and frame.f_locals.get("state") is state): fail(value); refuse("factory")
    def stamp(state):
        # Only bounded metadata, identities and already-encoded panel headers;
        # never serialize/hash the source corpus per output record.
        if not (type(state) is dict and type(state.get("panels")) is list
                and all(type(item) is bytes for item in state["panels"])
                and type(state.get("watches")) is dict and type(state.get("counts")) is Counter
                and type(state.get("chains")) is dict): refuse("changed")
        for name in ("monthly_rows", "monthly_raw_bytes", "total", "total_bytes"):
            if type(state.get(name)) is not int or state[name] < 0: refuse("changed")
        if type(state.get("monthly_exhausted")) is not bool or type(state.get("failed")) is not bool: refuse("changed")
        return (id(state["watches"]), id(state["panels"]), id(state["counts"]), id(state["chains"]), state["failed"], state.get("iterator"), state["monthly_rows"], state["monthly_raw_bytes"],
            state["monthly_exhausted"], state["total"], state["total_bytes"], tuple(state["panels"]),
            tuple(sorted(state["watches"].items())), tuple(sorted(state["counts"].items())),
            tuple(sorted(state["chains"].items())), state["all_chain"])
    def begin(components):
        nonlocal attempted, source
        frame = getframe(1)
        if frame.f_code is not build_code or frame.f_globals is not globals() or frame.f_locals.get("components") is not components: refuse("factory")
        if attempted: refuse("bounds")
        attempted, source = True, components
    def issue(value, anchor, state):
        nonlocal original, signature, exposed
        frame = getframe(1)
        if not (frame.f_code is build_code and frame.f_globals is globals()
                and frame.f_locals.get("value") is value and frame.f_locals.get("anchor") is anchor
                and frame.f_locals.get("state") is state and attempted and source is anchor[0]): refuse("factory")
        mirror()
        if original is not None:
            fail(original[0]); refuse("bounds")
        token = value, anchor, object()
        original = value, anchor, token, state, frame
        issued_mirror[id(value)] = token; signature, exposed = stamp(state), True
    def access(value, caller):
        nonlocal exposed
        frame = getframe(1)
        if frame.f_code is not access_code or frame.f_globals is not globals() or frame.f_locals.get("caller") is not caller: refuse("factory")
        mirror()
        if original is None or original[0] is not value: refuse("factory")
        if failed or original[3]["failed"]: refuse("latched")
        if exposed:
            if stamp(original[3]) != signature: fail(value); refuse("changed")
            if caller.f_code is iterate_code: exposed = False
        return original[3]
    def start(value):
        nonlocal started
        frame = getframe(1)
        if frame.f_code is not start_code or frame.f_globals is not globals(): refuse("factory")
        mirror()
        if original is None or original[0] is not value: refuse("factory")
        if failed: refuse("latched")
        if started: fail(value); refuse("started")
        started = True; started_mirror.add(id(value))
    def checkpoint(value, state):
        nonlocal signature, exposed
        frame = getframe(1)
        if not (frame.f_globals is globals() and frame.f_code in (start_code, iterate_code)
                and frame.f_locals.get("self", frame.f_locals.get("value")) is value
                and frame.f_locals.get("state") is state): refuse("factory")
        mirror()
        if original is None or original[0] is not value or original[3] is not state: refuse("factory")
        if failed: refuse("latched")
        signature, exposed = stamp(state), True
    return begin, issue, access, start, fail, checkpoint


def _completion_registry():
    issued = {}; getframe, error = sys._getframe, RetainedCompanionRefusal
    iterate_code, summary_code = _ITERATE_CODE, _SUMMARY_CODE
    def store(value, state, raw, frame):
        caller = getframe(1)
        if not (caller is frame and frame.f_code is iterate_code and frame.f_globals is globals()
                and frame.f_locals.get("value") is value and frame.f_locals.get("state") is state
                and id(value) not in issued): raise error("REFUSED: factory")
        row = value, state, raw; issued[id(value)] = row
        return row
    def lookup(value):
        caller = getframe(1)
        if caller.f_code is not summary_code or caller.f_globals is not globals(): raise error("REFUSED: factory")
        return issued.get(id(value))
    return store, lookup



def _install_boundaries():
    namespace = globals(); check = check_code = None; bodies = []
    latch, error_class = _latch, RetainedCompanionRefusal
    def wrap(function, method):
        bodies.append((function, function.__code__))
        def boundary(*args, **kwargs):
            try:
                if check.__code__ is not check_code: raise error_class("REFUSED: changed")
                check(); return function(*args, **kwargs)
            except BaseException:
                if method and args: latch(args[0])
                raise
        boundary.__name__ = function.__name__
        return boundary
    for name in ("iter_private_records", "provisional_summary", "provisional_sha256", "require_actual_input"):
        original = RetainedCompanionLedger.__dict__[name]
        setattr(RetainedCompanionLedger, name, property(wrap(original.fget, True)) if isinstance(original, property) else wrap(original, True))
    namespace["bind_retained_companion_ledger"] = wrap(bind_retained_companion_ledger, False)
    names = tuple(name for name in namespace if name.startswith("MAX_") or name in {
        "SCHEMA", "_CATALOGUE", "_COMPONENTS", "_CODES", "_ISSUED", "_FAILED", "_STARTED", "_BUILD_CODE", "_ITERATE_CODE", "_SUMMARY_CODE", "_START_CODE", "_INPUT_CODE",
        "RetainedCompanionRefusal", "RetainedCompanionLedger", "_require", "failure_summary", "authority", "ledger_policy",
        "_generator_status", "_created", "_watch", "_next", "_latch", "_access", "_monthly_records", "_consideration_records", "_original_records",
        "_iterate", "bind_retained_companion_ledger", "_runtime_registry", "_runtime_begin", "_runtime_issue", "_runtime_state", "_runtime_start", "_runtime_fail", "_runtime_checkpoint", "_completion_registry", "_store_completion", "_lookup_completion",
        "canonical_json", "hash_bytes", "hash_payload", "Counter", "monthly", "terminal", "originals", "json", "sys", "GeneratorType", "FrameType"})
    objects = tuple((name, namespace[name]) for name in names)
    functions = tuple((item, item.__code__) for unused, item in objects if hasattr(item, "__code__")) + tuple(bodies)
    dependencies = ((monthly, "MonthlyMarketQualification"), (monthly, "CapturedMonthlyMarketPage"),
        (monthly, "qualification_policy"), (monthly, "_authority"), (monthly, "_PAGE_FIELDS"),
        (monthly.inputs, "market_input_protocol"), (monthly.inputs, "MONTHS"), (monthly.inputs, "TABLES"),
        (terminal, "SharadarTerminalConsideration"), (terminal, "consideration_protocol"), (terminal, "_authority"), (terminal, "PROTOCOL_SHA256"),
        (originals, "TerminalOriginalEvidence"), (originals, "CapturedTerminalOriginal"), (originals, "evidence_protocol"), (originals, "_authority"), (originals, "PROTOCOL_SHA256"),
        (json, "loads"), (json, "dumps"), (sys, "_getframe"), (Counter, "__init__"), (Counter, "__missing__"), (Counter, "update"))
    pins = tuple((owner, name, getattr(owner, name), getattr(getattr(owner, name), "__code__", None)) for owner, name in dependencies)
    classes = (RetainedCompanionLedger, monthly.MonthlyMarketQualification, monthly.CapturedMonthlyMarketPage,
        terminal.SharadarTerminalConsideration, originals.TerminalOriginalEvidence, originals.CapturedTerminalOriginal)
    methods = tuple((cls, name, item, item.fget if isinstance(item, property) else item,
        getattr(item.fget if isinstance(item, property) else item, "__code__", None))
        for cls in classes for name, item in cls.__dict__.items() if isinstance(item, property) or hasattr(item, "__code__"))
    def check():
        if not (namespace.get("_registered") is check and all(namespace.get(name) is item for name, item in objects)
            and all(function.__code__ is code for function, code in functions)
            and all(getattr(owner, name) is item and getattr(item, "__code__", None) is code for owner, name, item, code in pins)
            and all(cls.__dict__.get(name) is item and getattr(function, "__code__", None) is code for cls, name, item, function, code in methods)):
            raise error_class("REFUSED: changed")
    check_code = check.__code__
    return check


_BUILD_CODE, _ITERATE_CODE = bind_retained_companion_ledger.__code__, _iterate.__code__
_SUMMARY_CODE, _START_CODE = RetainedCompanionLedger.provisional_summary.__code__, RetainedCompanionLedger.iter_private_records.__code__
_INPUT_CODE = RetainedCompanionLedger.require_actual_input.__code__
_runtime_begin, _runtime_issue, _runtime_state, _runtime_start, _runtime_fail, _runtime_checkpoint = _runtime_registry()
_store_completion, _lookup_completion = _completion_registry()
_registered = _install_boundaries()
