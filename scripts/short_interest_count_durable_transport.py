"""Source-only count operator core; unregistered production paths fail closed.

HTTP observations are issued only by the fixed original GET path after a
genuine claim and START. No public payload, status or completion flag can mint
wire truth, chunk closure, source admission or a budget settlement witness.
"""
from contextlib import contextmanager
import _thread
import importlib
import json
import http.client
import dis
from pathlib import Path
import re
import time
import sys
from functools import wraps
from types import MappingProxyType

from data.hashing import canonical_json, hash_bytes, hash_payload
from research.short_interest_etf import native_dated_class_reference as references
from scripts import short_interest_count_durable_budget as accounting
from scripts import short_interest_recovery_transport as wire
from scripts import capture_short_interest_native_reported_count_round as legacy
from scripts import short_interest_recovery_diagnostics as diagnostics
from scripts.short_interest_keychain import KeychainSecret, read_named_keychain

ROOT = Path("/Users/sheltonchen/Documents/Codex/2026-09-03/f/trading_agent__short_interest")
PROTOCOL_SHA256, SOURCE_AUTHORITY_SHA256 = "660af15547c1d518df352f563adde4da1ebc4e4b88bbf5a75b06b271343906d9", "9d67d93ad79657031befd8849659bc20fc5834173d76a569bccb9307347e3a6c"
MAXIMUM_INFLIGHT, MAXIMUM_SECONDS, MAXIMUM_RESPONSE_BYTES = 8, 3600, 2 * 1024 ** 2
FINAL_ROLES = ("inventory", "provisional", "closed", "manifest")
_OPERATIONS, _FAILED, _OBSERVATIONS, _TERMINALS = {}, set(), {}, {}
_CANDIDATES, _RESPONSE_CAPS, _FINAL_CAPS, _WINDOWS = {}, {}, {}, {}
_VOLUMES, _RECEIVED_CAPS = {}, {}
_CAP_INDEXES, _CAP_INDEX_PINS, _CAP_INDEX_MINTS = {}, {}, {}
_DRAINED = {}
_DOWNGRADES, _DRAIN_ORIGINS = {}, {}
_OBS_COMPLETED = {}
_WIRE_RESULTS, _WIRE_ERROR_HOLD, _OBS_WIRE = {}, {}, {}
_REMOTE_BATCHES, _START_PERMISSIONS, _START_CONSUMED = {}, {}, set()
_HTTP_RESPONSE_TYPE, _HTTP_MESSAGE_TYPE = http.client.HTTPResponse, http.client.HTTPMessage
_HEADER_GET_ALL = http.client.HTTPMessage.get_all
_HEADER_CODE = _HEADER_GET_ALL.__code__
_DECODER_METHODS = tuple((name, getattr(http.client.HTTPResponse, name)) for name in (
    "read", "_read_chunked", "_get_chunk_left", "_safe_read", "_read_next_chunk_size",
    "_read_and_discard_trailer", "_close_conn", "close"))
_DECODER_CODES = tuple((function, function.__code__) for unused, function in _DECODER_METHODS)
_CHUNK_CODE = http.client.HTTPResponse._read_chunked.__code__
_SAFE_READ_CODE = http.client.HTTPResponse._safe_read.__code__


def _native_call_offsets(attribute):
    instructions = tuple(dis.get_instructions(_CHUNK_CODE)); result = []
    for index, instruction in enumerate(instructions):
        if instruction.opname == "LOAD_ATTR" and instruction.argval == attribute:
            following = next((item for item in instructions[index + 1:] if item.opname == "CALL"), None)
            if following is not None: result.append(following.offset)
    return frozenset(result)


_BODY_CALL_OFFSETS = _native_call_offsets("_safe_read")
_FRAMING_CALL_OFFSETS = _native_call_offsets("_get_chunk_left")
_WRAP_OFFSETS = frozenset(item.offset for item in dis.get_instructions(_CHUNK_CODE)
    if item.opname == "RAISE_VARARGS" and item.arg == 2)
_CODES = frozenset("""count_operator_factory_required count_operator_registration_pending
count_operator_source_not_registered count_operator_storage_not_registered
count_operator_binding_changed count_operator_latched_failure count_operator_not_live
count_operator_ticket_changed count_operator_claim_changed count_operator_START_changed
count_operator_dispatch_reused count_operator_inflight_cap count_operator_clock_refused
count_operator_window_exhausted count_operator_response_refused count_operator_echo_refused
count_operator_observation_required count_operator_observation_changed count_operator_final_incomplete
count_operator_final_role count_operator_not_closed count_operator_terminal_changed
count_operator_candidate_required count_operator_candidate_changed count_operator_retry_chain_refused
count_operator_retry_backoff_refused count_operator_wire_origin_refused""".split())
_CODES = _CODES | frozenset(("count_operator_START_permission_required", "count_operator_START_permission_changed",
    "count_operator_START_permission_spent", "count_operator_remote_batch_refused"))


class CountTransportRefusal(ValueError): pass


def require(value, code):
    if not value: raise CountTransportRefusal("REFUSED: " + code)


def authority():
    return {"source_only": True, "source_admitted": False, "denominator_admitted": False,
        "actual_input_execution_admitted": False, "ready_for_backtest": False,
        "outcome_looks": 0, "qc_attempts": 0, "trading_authority": False}


def policy():
    return {"schema": "si-durable-count-operator-policy-v1", "source_authority_sha256": SOURCE_AUTHORITY_SHA256,
        "root": str(ROOT), "maximum_inflight": MAXIMUM_INFLIGHT, "maximum_seconds": MAXIMUM_SECONDS,
        "maximum_response_bytes": MAXIMUM_RESPONSE_BYTES, "hidden_retries": 0,
        "source_request": "original_native_query_descriptor_SHA_excludes_Authorization_and_secret",
        "HTTP": "fixed_protected_GET_at_most_reserved_bytes_prefix_preserved_200_JSON_only_404_negative",
        "body_limit": "no_MAX_plus_one_MAX_requires_strict_original_Content_Length_and_successful_close",
        "framing": "genuine_HTTPMessage_exact_single_JSON_type_zero_or_one_CL_or_TE_no_duplicates_no_mixed_framing",
        "custody_lookup": "original_immutable_rosters_ticket_identity_index_nonce_only_one_full_cap_authentication_pass_at_freeze",
        "transfer_encoding": "single_chunked_only_exact_original_HTTPResponse_decoder_no_overrides_bounded_EOF_below_MAX",
        "content_encoding": "absent_or_exact_case_insensitive_single_identity_only",
        "incomplete_prefix": "exact_native_IncompleteRead_body_wrapping_frames_offsets_only_depth4_cycles_veto_private_error_hold",
        "physical_headroom": "original_active_volume_native_FDs_current_host9GiB_mount4GiB_before_key_and_GET",
        "remote_START_batch": "one_outstanding_batch_fresh_original_SourceLease_actual_ref_exact_1_to_8_ticket_roster_before_START_creator",
        "retry": "classification_only_allowlisted_statusless_open_transients_each_new_ticket_and_START",
        "retry_chain": "original_same_query_previous_completed_OPEN_transient_only_no_parallel_position_2_10_seconds",
        "final_roles": list(FINAL_ROLES), "closure": "original_outer_context_exit_and_postclose_witness_only",
        "authority": authority()}


def failure_summary(error):
    if type(error) is CountTransportRefusal:
        args = BaseException.args.__get__(error, BaseException)
        code = (next((name for name in _CODES if args[0] == "REFUSED: " + name), None)
            if type(args) is tuple and len(args) == 1 and type(args[0]) is str else None)
        return {"category": "local_contract_refusal", "contract_code": code, "errno_name": None}
    return diagnostics.fixed_local_failure(error)


def _controls(): return importlib.import_module("scripts.short_interest_count_control_custody")
def _responses(): return importlib.import_module("scripts.short_interest_count_response_custody")
def _coordinator(): return importlib.import_module("scripts.capture_short_interest_durable_counts")
def _volume_module(): return importlib.import_module("scripts.short_interest_count_response_volume")


def _registered(root, budget, head, remote, manifest):
    require(root == ROOT and root.resolve() == root and Path.cwd().resolve() == ROOT
        and type(budget) is accounting.DurableCountBudget
        and all(type(value) is str and re.fullmatch(r"[0-9a-f]{40}", value) for value in (head, remote))
        and type(manifest) is dict and bool(manifest)
        and all(type(key) is str and type(value) is str and re.fullmatch(r"[0-9a-f]{64}", value)
            for key, value in manifest.items())
        and re.fullmatch(r"[0-9a-f]{64}", SOURCE_AUTHORITY_SHA256)
        and re.fullmatch(r"[0-9a-f]{64}", PROTOCOL_SHA256)
        and hash_payload(policy()) == PROTOCOL_SHA256
        and (MAXIMUM_INFLIGHT, MAXIMUM_SECONDS, MAXIMUM_RESPONSE_BYTES) == (8, 3600, 2097152),
        "count_operator_registration_pending")


@contextmanager
def _registered_source_scope(root, budget, head, remote, manifest):
    # A real source/code/claim policy is a separate future registration. This
    # bounded core never adopts caller contexts, callbacks or a complete flag.
    raise CountTransportRefusal("REFUSED: count_operator_source_not_registered")
    yield


def _source_check(lease):
    return _coordinator().source_lease_live_binding(lease)


def _source_closed(lease):
    return _coordinator().source_lease_terminal_binding(lease)


def _capacity_before_dispatch(operation, ticket):
    volume = volume_for_operation(operation)
    require(type(volume) is (_volume_module().ProductionSourceVolumeView if production_operation_is_original_source(operation)
        else _volume_module().CountResponseVolume),"count_operator_storage_not_registered")
    volume.check_capacity_before_dispatch(ticket)


def _closed_storage(operation, bundle):
    # Only a registered storage implementation may supply the complete FINAL
    # recursive member/capability set and original closed-volume witness.
    raise CountTransportRefusal("REFUSED: count_operator_storage_not_registered")


def _latch(operation):
    if type(operation) is SourceProductionPreparingCountOperation:
        _source_production_preparing_operator_latch(operation); return
    if type(operation) is ProductionPreparingCountOperation:
        _production_preparing_operator_latch(operation); return
    if type(operation) is PreparingCountOperation:
        _preparing_operator_latch(operation); return
    if type(operation) is not CountCaptureOperation: return
    try:
        record = _OPERATIONS.get(operation)
        if type(record) is not tuple or len(record) != 2:
            _FAILED.add(operation); return
        anchor = record[0]
        if (type(anchor) is not tuple or len(anchor) != 14 or anchor[0] is not operation
                or type(anchor[11]) is not accounting._RLOCK_TYPE):
            _FAILED.add(operation); return
        with anchor[11]:  # Original shared op lock A, then original budget lock B.
            _FAILED.add(operation)  # Always first, even if the budget is corrupt.
            if production_operation_is_original_source(operation):
                _production_operation_fail(operation)
            budget = anchor[1]
            original = accounting._BUDGETS.get(budget) if type(budget) is accounting.DurableCountBudget else None
            lock = accounting._LOCKS.get(budget) if type(budget) is accounting.DurableCountBudget else None
            if (type(original) is not tuple or len(original) != 3 or original[0] is not budget
                    or type(original[1]) is not tuple or len(original[1]) != 5
                    or original[1][0] is not anchor[2] or original[1][3] is not anchor[3]
                    or type(lock) is not tuple or len(lock) != 2 or lock[0] is not budget
                    or lock[1] is not original[1][4] or type(lock[1]) is not accounting._RLOCK_TYPE): return
            with lock[1]:
                current = accounting._BUDGETS.get(budget)
                if type(current) is tuple and len(current) == 3 and current[0] is budget and current[1] is original[1]:
                    accounting._FAILED.add(budget)
    except BaseException:
        # Latching must never mask the original failure or discard returned
        # wire bytes. Normal corrupt-budget access still refuses on its own.
        _FAILED.add(operation); return


def _permanent(function):
    @wraps(function)
    def checked(self, *args, **kwargs):
        try: return function(self, *args, **kwargs)
        except BaseException: _latch(self); raise
    return checked


def _window(operation):
    began, previous = _WINDOWS[operation]
    now = time.monotonic()
    require(type(now) in (int, float) and 0 <= began <= previous <= now <= 2 ** 53,
        "count_operator_clock_refused")
    require(now - began <= MAXIMUM_SECONDS, "count_operator_window_exhausted")
    _WINDOWS[operation] = began, now


def bind_registered_operation(source_lease, budget):
    """Only Main's exact registered original source factory can bind an op."""
    coordinator = _coordinator()
    require(type(source_lease) is coordinator.CountSourceLease
        and type(budget) is accounting.DurableCountBudget, "count_operator_source_not_registered")
    source = coordinator.source_lease_live_binding(source_lease)
    require(type(source) is tuple and len(source) == 16 and source[0] is source_lease
        and source[1] == ROOT and source[4] is budget.plan and source[5] is budget
        and source[9] == SOURCE_AUTHORITY_SHA256 and source[10] == PROTOCOL_SHA256
        and type(source[11]) is type(ROOT) and source[11].is_absolute(), "count_operator_registration_pending")
    manifest = dict(source[7]); _registered(source[1], budget, source[2], source[3], manifest)
    value = object.__new__(CountCaptureOperation)
    chunk = budget.public_summary()["current_chunk"]
    registration = hash_payload({"plan_sha256": source[4].sha256, "chunk": chunk,
        "protocol_sha256": PROTOCOL_SHA256, "head": source[2], "remote": source[3],
        "code_identity_sha256": source[8], "code_manifest_sha256": hash_payload(manifest)})
    anchor = (value, budget, source[4], budget.budget_identity, chunk, PROTOCOL_SHA256, registration,
        source[1], source[2], source[3], source[4].sha256, source[12], source_lease, object())
    value._anchor = value._identity = anchor
    _OPERATIONS[value] = anchor, ("LIVE", (), (), (), None, None)
    _RESPONSE_CAPS[value], _RECEIVED_CAPS[value], _FINAL_CAPS[value] = (), (), ()
    _issue_cap_indexes(value, anchor, (), (), (), ())
    _WINDOWS[value] = source[14], source[14]
    return value


def operation_binding(operation):
    """Original14: op,budget,plan,budgetid,chunk,protocol,registration,root,
    HEAD,remote,planSHA,RLock,sourcelease,nonce. Read-only worker authentication.
    """
    if production_operation_is_original_source(operation):
        try:
            row=_production_operation_record(operation)
            require(row[0][5]==PRODUCTION_SOURCE_OPERATOR_PROTOCOL_SHA256,"count_operator_binding_changed")
            return row[0]
        except BaseException:
            _latch(operation)
            raise
    record = _OPERATIONS.get(operation) if type(operation) is CountCaptureOperation else None
    try:
        anchor = object.__getattribute__(operation, "_anchor")
        require(type(record) is tuple and len(record) == 2 and record[0] is anchor
            and object.__getattribute__(operation, "_identity") is anchor
            and type(anchor) is tuple and len(anchor) == 14 and anchor[0] is operation
            and operation not in _FAILED, "count_operator_binding_changed")
        with anchor[11]:
            require(anchor[5] == PROTOCOL_SHA256 and hash_payload(policy()) == anchor[5],
                "count_operator_binding_changed")
            return anchor
    except BaseException:
        _latch(operation); raise


def active_operation_binding(operation):
    if production_operation_is_original_source(operation):return _production_live_operation_binding(operation)
    anchor = operation_binding(operation)
    with anchor[11]:
        # Fixed budget native lock permits immutable worker authentication;
        # coordinator-only public mutation/read APIs are never called here.
        with accounting._lock(anchor[1]):
            plan, state = anchor[1]._guard(owner=False)
            require(_OPERATIONS[operation][1][0] == "LIVE" and plan is anchor[2]
                and anchor[1]._anchor[3] is anchor[3] and state[0] == anchor[4], "count_operator_not_live")
        return anchor


def _update(operation, state):
    anchor = operation_binding(operation)
    _OPERATIONS[operation] = anchor, state


def _query_for_ticket(ticket):
    original = accounting.active_ticket_binding(ticket)
    plan = original[2]; source_plan = plan._parts[1]._parts[1].query_plan
    selected = references.freeze_native_class_query_plan(source_plan._matrix,
        mode="explicit_anchors", selected_query_ordinals=(original[6],))
    query = next(selected.iter_queries())
    require(query.to_payload()["request_sha256"] == original[8], "count_operator_ticket_changed")
    return query


def _clock(): return legacy._utc_now()


class _WireResult:
    __slots__ = ("_anchor", "_identity")
    def __init__(self): raise CountTransportRefusal("REFUSED: count_operator_wire_origin_refused")
    def __repr__(self): return "<fixed count WireResult redacted>"


def _wire_result_binding(value, opener, request):
    original = _WIRE_RESULTS.get(value) if type(value) is _WireResult else None
    require(type(original) is tuple and len(original) == 10 and original[0] is value
        and value._anchor is value._identity is original and original[1] is opener and original[2] is request,
        "count_operator_wire_origin_refused")
    return original


def _framing_failure():
    return wire.RecoveryTransportFailure("response_contract_refused", phase="response",
        failure_class="response_contract", status=200)


def _chunk_decoder(response, *, initial=False, eof=False):
    """Exact original stdlib decoder origin, not a caller chunked flag."""
    if (http.client.HTTPResponse is not _HTTP_RESPONSE_TYPE or type(response) is not _HTTP_RESPONSE_TYPE
            or any(getattr(_HTTP_RESPONSE_TYPE, name) is not original for name, original in _DECODER_METHODS)
            or any(function.__code__ is not original for function, original in _DECODER_CODES)):
        raise _framing_failure()
    fields = object.__getattribute__(response, "__dict__")
    if (any(name in fields for name, unused in _DECODER_METHODS)
            or response.chunked is not True or response.length is not None
            or type(response._method) is not str or response._method != "GET"
            or (response.chunk_left is not None and (type(response.chunk_left) is not int or response.chunk_left < 0))
            or (initial and response.chunk_left is not None)
            or (eof and (response.chunk_left is not None or response.fp is not None))):
        raise _framing_failure()


def _response_framing(response, maximum):
    headers = response.headers
    if (http.client.HTTPMessage is not _HTTP_MESSAGE_TYPE or type(headers) is not _HTTP_MESSAGE_TYPE
            or _HTTP_MESSAGE_TYPE.get_all is not _HEADER_GET_ALL or _HEADER_GET_ALL.__code__ is not _HEADER_CODE):
        raise _framing_failure()
    values = tuple(_HEADER_GET_ALL(headers, name, []) for name in (
        "Content-Type", "Content-Length", "Transfer-Encoding", "Content-Encoding"))
    if (any(type(items) is not list or any(type(value) is not str for value in items) for items in values)
            or len(values[0]) != 1 or any(len(items) > 1 for items in values[1:])):
        raise _framing_failure()
    media = values[0][0]
    if len(media) > 256 or wire._JSON_MEDIA.fullmatch(media) is None:
        raise wire.RecoveryTransportFailure("content_type", phase="response", failure_class="content_type", status=200)
    declared = values[1][0] if values[1] else None
    transfer = values[2][0] if values[2] else None
    encoding = values[3][0] if values[3] else None
    if encoding is not None and encoding.lower() != "identity": raise _framing_failure()
    if declared is not None:
        if (re.fullmatch(r"0|[1-9][0-9]{0,9}", declared) is None or int(declared) > maximum or transfer is not None):
            raise _framing_failure()
        declared = int(declared)
    if transfer is not None:
        if transfer.lower() != "chunked": raise _framing_failure()
        _chunk_decoder(response, initial=True)
    return media, declared, transfer is not None


def _native_trace(error, response):
    trace = BaseException.__traceback__.__get__(error, BaseException); rows = []
    for unused in range(128):
        if trace is None: return tuple(rows)
        frame = trace.tb_frame
        rows.append((frame.f_code, trace.tb_lasti, frame.f_locals.get("self") is response))
        trace = trace.tb_next
    return None


def _incomplete_prefix(error, response):
    """Original native wrapping proves disjoint body pieces, never value dedup."""
    pieces, seen, current = [], set(), error
    for unused in range(4):
        if type(current) is not http.client.IncompleteRead or id(current) in seen: return tuple(pieces), True
        seen.add(id(current))
        partial = object.__getattribute__(current, "__dict__").get("partial")
        if type(partial) is not bytes: return tuple(pieces), True
        pieces.append(partial)
        cause = BaseException.__cause__.__get__(current, BaseException)
        if cause is None: return tuple(pieces), False
        trace = _native_trace(current, response)
        if (trace is None or not any(code is _CHUNK_CODE and offset in _WRAP_OFFSETS and own
                for code, offset, own in trace) or type(cause) is not http.client.IncompleteRead):
            return tuple(pieces), True
        child = _native_trace(cause, response)
        if child is None: return tuple(pieces), True
        original_body = any(code is _CHUNK_CODE and offset in _BODY_CALL_OFFSETS and own
            for code, offset, own in child)
        original_framing = any(code is _CHUNK_CODE and offset in _FRAMING_CALL_OFFSETS and own
            for code, offset, own in child)
        if original_framing and not original_body:
            # A partial chunk delimiter/size is framing, never response body.
            return tuple(pieces), False
        if not original_body or child[-1][0] is not _SAFE_READ_CODE or not child[-1][2]:
            return tuple(pieces), True
        current = cause
    return tuple(pieces), True


def _bounded_get(opener, request, maximum):
    """One GET; never request a byte outside the original page reservation.

    Returned bytes, including a genuine IncompleteRead partial, remain in an
    opaque private result on read/close failure. They never become qualified
    source or retry evidence. This changes no historical transport helper.
    """
    wire._require_capture_platform()
    require(type(maximum) is int and 1 <= maximum <= MAXIMUM_RESPONSE_BYTES,
        "count_operator_response_refused")
    response, status, media, failure, error_hold, prefix_blocked = None, None, None, None, None, False
    phase, parts, length, positive, preserve = "open", [], 0, False, False
    try:
        response = opener.open(request, timeout=30); phase = "response"
        status = wire._status(response.status)
        if status != 200:
            raise wire.RecoveryTransportFailure("http_not_200", phase=phase, failure_class="http_status", status=status)
        media, declared, chunked = _response_framing(response, maximum)
        phase = "read"; eof = False
        while length < maximum and (declared is None or length < declared):
            requested = min(65536, maximum - length, maximum if declared is None else declared - length)
            if chunked: _chunk_decoder(response)
            piece = response.read(requested)
            if type(piece) is not bytes:
                preserve = True
                raise wire.RecoveryTransportFailure("response_contract_refused", phase=phase, failure_class="response_contract", status=status)
            if chunked: _chunk_decoder(response, eof=piece == b"")
            # A conforming original HTTPResponse never returns more than the
            # requested bound. Preserve a violating return, and refuse it.
            if piece: parts.append(piece); length += len(piece)
            else: eof = True; break
            if len(piece) > requested:
                preserve = True
                raise wire.RecoveryTransportFailure("response_size_limit", phase=phase, failure_class="response_size", status=status)
        complete = (declared is not None and length == declared) or (declared is None and eof and length < maximum)
        if not complete:
            preserve = True
            raise wire.RecoveryTransportFailure("response_size_limit" if length == maximum else "response_contract_refused",
                phase=phase, failure_class="response_size" if length == maximum else "response_contract", status=status)
        positive = True
    except wire.RecoveryTransportFailure as error:
        failure = error
        if status is None: status = error.http_status
        if phase == "read": preserve = True
    except BaseException as error:
        if type(error) is http.client.IncompleteRead:
            partials, prefix_blocked = _incomplete_prefix(error, response)
            parts.extend(partials); length += sum(len(partial) for partial in partials)
            if prefix_blocked: error_hold = error
        if isinstance(error, wire.urllib.error.HTTPError):
            if response is None: response, status = error, wire._http_error_status(error)
            failure = wire.RecoveryTransportFailure("http_not_200", phase=phase, failure_class="http_status", status=status)
        else: failure = wire._network_failure(error, phase, status)
        preserve = preserve or phase == "read"
    finally:
        if response is not None:
            try: response.close()
            except BaseException as error:
                preserve = True; positive = False
                if failure is None: failure = wire._network_failure(error, "response", status)
    raw = b"".join(parts) if parts or positive else None
    if failure is not None: positive = False
    value = object.__new__(_WireResult)
    anchor = value, opener, request, raw, media, status, None if failure is None else tuple(failure.diagnostic().items()), positive, preserve, object()
    value._anchor = value._identity = anchor; _WIRE_RESULTS[value] = anchor
    if prefix_blocked: _WIRE_ERROR_HOLD[value] = anchor, error_hold, "native_partial_chain_unproven"
    return value


def _check_position_chain(operation, ticket, state):
    """Dispatch gate, independent of the coordinator's scheduling decisions."""
    original = accounting.active_ticket_binding(ticket)
    previous = tuple(item for item in state[1] if accounting.ticket_binding(item)[5] == original[5])
    require(not any(accounting.ticket_binding(item)[5] == original[5] for item in state[2]),
        "count_operator_retry_chain_refused")
    if not previous: return
    prior = previous[-1]
    obs = next((value for value in state[3] if type(value) is HttpObservation
        and _OBSERVATIONS.get(value, (None, None, None))[2] is prior), None)
    require(obs is not None and len(previous) < 3, "count_operator_retry_chain_refused")
    bound = http_observation_binding(obs); detail = dict(bound[13] or ())
    require(accounting.ticket_binding(prior)[8] == original[8] and bound[8] is True
        and bound[9] is None and bound[10] is None and set(detail) == {
            "code", "phase", "failure_class", "http_status", "retryable", "errno_name"}
        and detail["code"] == "network_failure" and detail["phase"] == "open"
        and type(detail["failure_class"]) is str and detail["failure_class"] in wire._TRANSIENT_CLASSES
        and detail["http_status"] is None and detail["retryable"] is True,
        "count_operator_retry_chain_refused")
    completed = _OBS_COMPLETED.get(obs); now = _WINDOWS[operation][1]
    require(type(completed) in (int, float) and completed <= now
        and now - completed >= (2 if len(previous) == 1 else 10), "count_operator_retry_backoff_refused")


def start_permission_binding(operation, ticket):
    """Original remote-ref roster slot; historical authentication, no grant flag."""
    try:
        anchor = operation_binding(operation)
        with anchor[11]:
            original = _START_PERMISSIONS.get(ticket)
            require(type(original) is tuple and len(original) == 7 and original[0] is operation
                and original[1] is ticket and original[2] is anchor,
                "count_operator_START_permission_required")
            batch = _coordinator().source_start_batch_binding(original[3])
            require(type(batch) is tuple and len(batch) == 8 and batch is original[4]
                and batch[1] is operation and batch[3] is anchor
                and type(original[5]) is int and 0 <= original[5] < len(batch[4]) <= 8
                and batch[4][original[5]] is ticket and any(saved is batch for saved in _REMOTE_BATCHES[operation]),
                "count_operator_START_permission_changed")
            bound = accounting.ticket_binding(ticket)
            require(bound[1] is anchor[1] and bound[2] is anchor[2] and bound[3] == anchor[4],
                "count_operator_START_permission_changed")
            return original
    except BaseException: _latch(operation); raise


class HttpObservation:
    __slots__ = ("_anchor", "_identity")
    def __init__(self): raise CountTransportRefusal("REFUSED: count_operator_observation_required")
    def __repr__(self): return "<HttpObservation redacted>"


class UnqualifiedHttpObservation:
    """Already-dispatched wire bytes retained in RAM; no publication authority."""
    __slots__ = ("_anchor", "_identity")
    def __init__(self): raise CountTransportRefusal("REFUSED: count_operator_observation_required")
    def __repr__(self): return "<UnqualifiedHttpObservation redacted; preservation required>"


def drained_http_observation_binding(observation):
    """Negative preservation only. Never accepted by qualified custody/reader."""
    original = _DRAINED.get(observation) if type(observation) is UnqualifiedHttpObservation else None
    require(type(original) is tuple and len(original) == 16 and original[0] is observation
        and observation._anchor is observation._identity is original, "count_operator_observation_changed")
    record = _OPERATIONS.get(original[1])
    require(type(record) is tuple and record[0][0] is original[1]
        and any(original[2] is ticket for ticket in record[1][1]), "count_operator_observation_changed")
    if observation in _DRAIN_ORIGINS:
        source, source_tuple, anchor = _DRAIN_ORIGINS[observation]
        require(type(source) is HttpObservation and _OBSERVATIONS.get(source) is source_tuple
            and source._anchor is source._identity is source_tuple
            and record[0] is anchor and original[1]._anchor is original[1]._identity is anchor
            and original[1] in _FAILED and _DOWNGRADES.get(source) is observation
            and all(left is right for left, right in zip(original[1:15], source_tuple[1:15])),
            "count_operator_observation_changed")
    return original


def unqualified_preservation_blocker(observation):
    """Fixed negative-only signal; original unresolved exception stays private."""
    bound = drained_http_observation_binding(observation)
    source = _DRAIN_ORIGINS[observation][0] if observation in _DRAIN_ORIGINS else observation
    saved = _OBS_WIRE.get(source)
    if saved is None: return None
    result, original = saved
    require(_WIRE_RESULTS.get(result) is original and result._anchor is result._identity is original
        and bound[10] is original[3], "count_operator_wire_origin_refused")
    held = _WIRE_ERROR_HOLD.get(result)
    if held is None: return None
    require(type(held) is tuple and len(held) == 3 and held[0] is original
        and type(held[1]) is http.client.IncompleteRead and type(held[2]) is str
        and held[2] == "native_partial_chain_unproven",
        "count_operator_wire_origin_refused")
    return held[2]


def downgrade_http_observation_for_preservation(observation):
    """Retain a prior genuine result after failure; grants no persistence authority.

    This deliberately authenticates the original registry and operation anchor,
    not the failed qualification path. It never reopens a source, changes a
    failure latch, or accepts caller bytes/status/claims.
    """
    original = _OBSERVATIONS.get(observation) if type(observation) is HttpObservation else None
    require(type(original) is tuple and len(original) == 16 and original[0] is observation
        and observation._anchor is observation._identity is original, "count_operator_observation_changed")
    operation = original[1]; record = _OPERATIONS.get(operation)
    require(type(record) is tuple and len(record) == 2 and type(record[0]) is tuple
        and len(record[0]) == 14 and record[0][0] is operation
        and operation._anchor is operation._identity is record[0], "count_operator_binding_changed")
    anchor = record[0]
    with anchor[11]:
        require(_OPERATIONS.get(operation)[0] is anchor and operation in _FAILED
            and any(item is observation for item in _OPERATIONS[operation][1][3])
            and any(item is original[2] for item in _OPERATIONS[operation][1][1]),
            "count_operator_observation_changed")
        if observation in _DOWNGRADES:
            value = _DOWNGRADES[observation]; drained_http_observation_binding(value); return value
        value = object.__new__(UnqualifiedHttpObservation)
        parts = (value, *original[1:15], object())
        value._anchor = value._identity = parts
        _DRAINED[value] = parts
        _DRAIN_ORIGINS[value] = observation, original, anchor
        _DOWNGRADES[observation] = value
        drained_http_observation_binding(value)
        return value


def http_observation_binding(observation):
    original = _OBSERVATIONS.get(observation) if type(observation) is HttpObservation else None
    require(type(original) is tuple and len(original) == 16 and original[0] is observation
        and observation._anchor is observation._identity is original, "count_operator_observation_changed")
    operation_binding(original[1]); accounting.ticket_binding(original[2])
    return original


def received_custody_binding(capability):
    """Typed positive-body or negative-receipt authentication, never a cast."""
    responses = _responses()
    if type(capability) is responses.CountResponseCustody:
        return responses.response_binding(capability)
    controls = _controls()
    if hasattr(controls, "CountReceived") and type(capability) is controls.CountReceived:
        return controls.received_binding(capability)
    raise CountTransportRefusal("REFUSED: count_operator_observation_changed")


def _issue_cap_indexes(operation, anchor, received, responses, received_entries, response_entries):
    """Original immutable identity indexes; no physical-completion authority."""
    require(sys._getframe(1).f_code in _INDEX_ISSUER_CODES, "count_operator_observation_changed")
    left = MappingProxyType({id(entry[0]): entry for entry in received_entries})
    right = MappingProxyType({id(entry[0]): entry for entry in response_entries})
    original = anchor, received, responses, left, right, received_entries, response_entries, object()
    previous = _CAP_INDEX_PINS.get(operation)
    _CAP_INDEXES[operation] = _CAP_INDEX_PINS[operation] = original
    _CAP_INDEX_MINTS[original[7]] = original
    # Only the current append-issued index is authority. Retaining every
    # superseded full map would itself grow quadratically across133 chunks.
    if previous is not None: del _CAP_INDEX_MINTS[previous[7]]
    return original


def _cap_indexes(operation, anchor):
    """Cheap ORIGINAL provenance only; freeze/terminal still audit every file."""
    original = _CAP_INDEXES.get(operation)
    require(type(original) is tuple and len(original) == 8 and original is _CAP_INDEX_PINS.get(operation)
        and original[0] is anchor and type(original[7]) is object
        and _CAP_INDEX_MINTS.get(original[7]) is original
        and original[1] is _RECEIVED_CAPS[operation] and original[2] is _RESPONSE_CAPS[operation],
        "count_operator_observation_changed")
    for roster, index, entries in ((original[1], original[3], original[5]), (original[2], original[4], original[6])):
        require(type(roster) is tuple and type(index) is MappingProxyType and type(entries) is tuple
            and len(roster) == len(index) == len(entries) <= 528
            and len({id(cap) for cap in roster}) == len(roster), "count_operator_observation_changed")
        for cap, entry in zip(roster, entries):
            require(type(entry) is tuple and len(entry) == 3 and entry[1] is cap
                and type(entry[2]) is tuple and len(entry[2]) in (12, 13)
                and entry[2][0] is cap and entry[2][1] is operation and entry[2][2] is entry[0]
                and index.get(id(entry[0])) is entry, "count_operator_observation_changed")
    return original


def _same_cap_binding(current, original):
    # CountReceived reconstructs its12tuple; each element still comes from
    # the EXACT original cap/observation/seal/nonce, not a new cached flag.
    return type(current) is tuple and len(current) == len(original) and all(
        left is right for left, right in zip(current, original))


PREPARING_PROTOCOL_SHA256 = "d02f3e478b6c08b09c7d5aefb5aba8cadaf8381999d21c00eb69bdb38f28b337"
_PREPARING_CODES = frozenset("count_preparing_factory count_preparing_changed count_preparing_spent count_preparing_failed count_preparing_pending".split())
_CODES = _CODES | _PREPARING_CODES


def preparing_policy():
    coordinator = _coordinator()
    return {"schema": "si-count-preparing-operation-v1", "session_schema": "si-count-source-free-preparing-session-v1",
        "session_protocol_sha256": coordinator.PREPARING_PROTOCOL_SHA256,
        "scope": "separate_exact_no_budget_preparing_operation_no_LIVE_or_source_lease",
        "origin": "original13_op_session_session14_plan_root_HEAD_remote_planSHA_chunk1_RLock_policy_registration_nonce",
        "birth": "same_original_closed_archive_conservative9_plan_permanent8_START_16MiB_floor",
        "budget": "none_no_tickets_reservations_or_settlement", "activation": "not_implemented_no_stub_flag",
        "maximum_seconds": 3600, "maximum_operations": 1,
        "storage": "separate_preparing_volume_and_negative_retention_only_no_oldLIVE_capability",
        "authority": coordinator.preparing_authority()}


class PreparingCountOperation:
    __slots__ = ("_anchor", "_identity")
    def __init__(self): raise CountTransportRefusal("REFUSED: count_preparing_factory")
    def __repr__(self): return "<PreparingCountOperation no budget or source permission>"


def _preparing_operator_registry():
    original, sessions, failed = {}, set(), set()
    operation_class = PreparingCountOperation
    def begin(session):
        frame = sys._getframe(1)
        require(frame.f_code is _PREPARING_BIND_CODE and frame.f_globals is globals(), "count_preparing_factory")
        require(type(session) is _coordinator().PreparedCountSession
            and type(session).__hash__ is object.__hash__ and type(session).__eq__ is object.__eq__,"count_preparing_factory")
        if session in sessions:
            for operation,row in original.items():
                if row[0][1] is session: fail(operation)
        require(session not in sessions and len(sessions) < 1, "count_preparing_spent")
        sessions.add(session)
    def issue(operation, origin, frame, source_pins):
        require(frame is sys._getframe(1) and frame.f_code is _PREPARING_BIND_CODE and frame.f_globals is globals()
            and frame.f_locals.get("operation") is operation and frame.f_locals.get("origin") is origin
            and origin[1] in sessions and operation not in original, "count_preparing_factory")
        original[operation] = origin, frame, source_pins
    def record(operation):
        require(PreparingCountOperation.__hash__ is object.__hash__ and PreparingCountOperation.__eq__ is object.__eq__, "count_preparing_changed")
        row = original.get(operation) if type(operation) is PreparingCountOperation else None
        require(type(row) is tuple and len(row) == 3 and type(row[0]) is tuple and len(row[0]) == 13
            and row[0][0] is operation and operation._anchor is operation._identity is row[0], "count_preparing_changed")
        require(operation not in failed, "count_preparing_failed")
        return row
    def fail(operation):
        if type(operation) is operation_class:
            failed.add(operation)
            row = original.get(operation)
            if type(row) is tuple:
                try: next(function for name,function,unused in row[2][1] if name=="prepared_session_latch")(row[0][1])
                except BaseException: pass
    def fail_all():
        for operation in tuple(original): fail(operation)
    return begin,issue,record,fail,fail_all


def bind_preparing_operation(session):
    """Source-free exact13 birth; never opens/accepts a DurableCountBudget."""
    preparing_registered(); coordinator = _coordinator()
    try:
        _preparing_operator_begin(session)
        require(type(session) is coordinator.PreparedCountSession, "count_preparing_factory")
        source = coordinator.prepared_session_binding(session)
        require(type(source) is tuple and len(source) == 14 and source[0] is session
            and source[5] == ROOT and type(source[10]) is accounting._RLOCK_TYPE,
            "count_preparing_changed")
        operation = object.__new__(PreparingCountOperation)
        registration = hash_payload({"schema": "si-count-preparing-operation-registration-v1",
            "session_policy": coordinator.PREPARING_PROTOCOL_SHA256, "operator_policy": PREPARING_PROTOCOL_SHA256,
            "plan_sha256": source[4].sha256, "code_identity_sha256": source[9],
            "runtime_head": source[6], "actual_remote": source[7], "chunk": 1})
        origin = (operation,session,source,source[4],source[5],source[6],source[7],source[4].sha256,
            1,source[10],PREPARING_PROTOCOL_SHA256,registration,object())
        operation._anchor = operation._identity = origin
        functions = tuple((name,getattr(coordinator,name),getattr(coordinator,name).__code__) for name in
            ("prepared_session_binding","prepared_session_latch","preparing_registered"))
        _preparing_operator_issue(operation,origin,sys._getframe(),(coordinator,functions))
        preparing_operation_binding(operation); return operation
    except BaseException:
        try: coordinator.prepared_session_latch(session)
        except BaseException: pass
        raise


def _preparing_operator_latch(operation):
    _preparing_operator_fail(operation)


def preparing_operation_binding(operation):
    """Original13 PREPARING facts, never the old LIVE14 operation binding."""
    try:
        preparing_registered(); row = _preparing_operator_record(operation); origin,frame,pins = row
        coordinator,functions = pins
        require(coordinator is _coordinator() and all(getattr(coordinator,name) is function and function.__code__ is code
            for name,function,code in functions), "count_preparing_changed")
        require(type(frame) is type(sys._getframe()) and frame.f_code is _PREPARING_BIND_CODE
            and frame.f_globals is globals() and frame.f_locals.get("operation") is operation
            and frame.f_locals.get("origin") is origin and origin[1] is frame.f_locals.get("session"), "count_preparing_factory")
        source = coordinator.prepared_session_binding(origin[1])
        require(source is origin[2] and source[4] is origin[3] and source[5] == origin[4] == ROOT
            and source[6] == origin[5] and source[7] == origin[6] and source[4].sha256 == origin[7]
            and type(origin[8]) is int and origin[8] == 1 and source[10] is origin[9]
            and origin[10] == PREPARING_PROTOCOL_SHA256 and type(origin[12]) is object,
            "count_preparing_changed")
        return origin
    except BaseException:
        _preparing_operator_latch(operation); raise


def preparing_session_for_operation(operation):
    return preparing_operation_binding(operation)[1]


def _preparing_operator_registration():
    reject, reject_code, error_class = require, require.__code__, CountTransportRefusal
    operation_class, constructor = PreparingCountOperation, PreparingCountOperation.__init__
    constructor_code = constructor.__code__
    names = ("_preparing_operator_begin","_preparing_operator_issue","_preparing_operator_record","_preparing_operator_fail",
        "_preparing_operator_latch","preparing_operation_binding","preparing_session_for_operation","bind_preparing_operation",
        "_preparing_operator_fail_all","preparing_policy")
    pinned = tuple((name,globals()[name],globals()[name].__code__) for name in names)
    def check():
        if require is not reject or reject.__code__ is not reject_code:
            raise error_class("REFUSED: count_preparing_pending")
        reject(globals().get("preparing_registered") is check
            and PreparingCountOperation is operation_class and operation_class.__init__ is constructor
            and constructor.__code__ is constructor_code and operation_class.__hash__ is object.__hash__ and operation_class.__eq__ is object.__eq__
            and all(globals().get(name) is function and function.__code__ is code for name,function,code in pinned)
            and type(PREPARING_PROTOCOL_SHA256) is str and re.fullmatch(r"[0-9a-f]{64}",PREPARING_PROTOCOL_SHA256)
            and hash_payload(preparing_policy()) == PREPARING_PROTOCOL_SHA256,
            "count_preparing_pending")
    return check


def _install_preparing_operator_checks():
    check = check_code = None; fail_all = _preparing_operator_fail_all
    error_class = CountTransportRefusal
    def wrap(function):
        def checked(*args,**kwargs):
            try:
                if check.__code__ is not check_code:
                    raise error_class("REFUSED: count_preparing_pending")
                check(); return function(*args,**kwargs)
            except BaseException:
                fail_all(); raise
        checked.__name__ = function.__name__
        return checked
    for name in ("bind_preparing_operation","preparing_operation_binding","preparing_session_for_operation"):
        globals()[name] = wrap(globals()[name])
    check = _preparing_operator_registration(); check_code = check.__code__
    return check


_PREPARING_BIND_CODE = bind_preparing_operation.__code__
_preparing_operator_begin,_preparing_operator_issue,_preparing_operator_record,_preparing_operator_fail,_preparing_operator_fail_all = _preparing_operator_registry()
preparing_registered = _install_preparing_operator_checks()


PRODUCTION_PREPARING_PROTOCOL_SHA256 = "5f97d2835105a11750001ccc2ab7882e0adce59a397f68715ca47f93fb1739f6"
_PRODUCTION_PREPARING_CODES = frozenset("count_production_preparing_factory count_production_preparing_changed count_production_preparing_spent count_production_preparing_failed count_production_preparing_pending".split())
_CODES = _CODES | _PRODUCTION_PREPARING_CODES


def production_preparing_policy():
    coordinator = _coordinator()
    return {"schema": "si-count-production-preparing-operation-v1", "session_schema": "si-count-production-preparing-session-v1",
        "session_protocol_sha256": coordinator.PRODUCTION_PREPARING_PROTOCOL_SHA256,
        "scope": "separate_exact_no_budget_production_preparing_operation_no_LIVE_or_source_lease",
        "origin": "original13_op_session_session14_plan_root_HEAD_remote_planSHA_chunk1_RLock_policy_registration_nonce",
        "birth": "same_original_closed_archive_conservative9_plan_permanent8_START_16MiB_floor",
        "budget": "none_no_tickets_reservations_or_settlement", "activation": "not_implemented_no_stub_flag",
        "maximum_seconds": 3600, "maximum_operations": 1,
        "storage": "separate_production_preparing_volume_and_negative_retention_only_no_oldLIVE_capability",
        "authority": coordinator.production_preparing_authority()}


class ProductionPreparingCountOperation:
    __slots__ = ("_anchor", "_identity")
    def __init__(self): raise CountTransportRefusal("REFUSED: count_production_preparing_factory")
    def __repr__(self): return "<ProductionPreparingCountOperation no budget or source permission>"


def _production_preparing_operator_registry():
    original, sessions, failed = {}, set(), set()
    operation_class = ProductionPreparingCountOperation
    def begin(session):
        frame = sys._getframe(1)
        require(frame.f_code is _PRODUCTION_PREPARING_BIND_CODE and frame.f_globals is globals(), "count_production_preparing_factory")
        require(type(session) is _coordinator().ProductionPreparedCountSession
            and type(session).__hash__ is object.__hash__ and type(session).__eq__ is object.__eq__,"count_production_preparing_factory")
        if session in sessions:
            for operation,row in original.items():
                if row[0][1] is session: fail(operation)
        require(session not in sessions and len(sessions) < 1, "count_production_preparing_spent")
        sessions.add(session)
    def issue(operation, origin, frame, source_pins):
        require(frame is sys._getframe(1) and frame.f_code is _PRODUCTION_PREPARING_BIND_CODE and frame.f_globals is globals()
            and frame.f_locals.get("operation") is operation and frame.f_locals.get("origin") is origin
            and origin[1] in sessions and operation not in original, "count_production_preparing_factory")
        original[operation] = origin, frame, source_pins
    def record(operation):
        require(ProductionPreparingCountOperation.__hash__ is object.__hash__ and ProductionPreparingCountOperation.__eq__ is object.__eq__, "count_production_preparing_changed")
        row = original.get(operation) if type(operation) is ProductionPreparingCountOperation else None
        require(type(row) is tuple and len(row) == 3 and type(row[0]) is tuple and len(row[0]) == 13
            and row[0][0] is operation and operation._anchor is operation._identity is row[0], "count_production_preparing_changed")
        require(operation not in failed, "count_production_preparing_failed")
        return row
    def fail(operation):
        if type(operation) is operation_class:
            failed.add(operation)
            row = original.get(operation)
            if type(row) is tuple:
                try: next(function for name,function,unused in row[2][1] if name=="production_prepared_session_latch")(row[0][1])
                except BaseException: pass
    def fail_all():
        for operation in tuple(original): fail(operation)
    return begin,issue,record,fail,fail_all


def bind_production_preparing_operation(session):
    """Source-free exact13 birth; never opens/accepts a DurableCountBudget."""
    production_preparing_registered(); coordinator = _coordinator()
    try:
        _production_preparing_operator_begin(session)
        require(type(session) is coordinator.ProductionPreparedCountSession, "count_production_preparing_factory")
        source = coordinator.production_prepared_session_binding(session)
        require(type(source) is tuple and len(source) == 14 and source[0] is session
            and source[5] == ROOT and type(source[10]) is accounting._RLOCK_TYPE,
            "count_production_preparing_changed")
        operation = object.__new__(ProductionPreparingCountOperation)
        registration = hash_payload({"schema": "si-count-production-preparing-operation-registration-v1",
            "session_policy": coordinator.PRODUCTION_PREPARING_PROTOCOL_SHA256, "operator_policy": PRODUCTION_PREPARING_PROTOCOL_SHA256,
            "plan_sha256": source[4].sha256, "code_identity_sha256": source[9],
            "runtime_head": source[6], "actual_remote": source[7], "chunk": 1})
        origin = (operation,session,source,source[4],source[5],source[6],source[7],source[4].sha256,
            1,source[10],PRODUCTION_PREPARING_PROTOCOL_SHA256,registration,object())
        operation._anchor = operation._identity = origin
        functions = tuple((name,getattr(coordinator,name),getattr(coordinator,name).__code__) for name in
            ("production_prepared_session_binding","production_prepared_session_latch","production_preparing_registered"))
        _production_preparing_operator_issue(operation,origin,sys._getframe(),(coordinator,functions))
        production_preparing_operation_binding(operation); return operation
    except BaseException:
        try: coordinator.production_prepared_session_latch(session)
        except BaseException: pass
        raise


def _production_preparing_operator_latch(operation):
    _production_preparing_operator_fail(operation)


def production_preparing_operation_binding(operation):
    """Original13 PREPARING facts, never the old LIVE14 operation binding."""
    try:
        production_preparing_registered(); row = _production_preparing_operator_record(operation); origin,frame,pins = row
        coordinator,functions = pins
        require(coordinator is _coordinator() and all(getattr(coordinator,name) is function and function.__code__ is code
            for name,function,code in functions), "count_production_preparing_changed")
        require(type(frame) is type(sys._getframe()) and frame.f_code is _PRODUCTION_PREPARING_BIND_CODE
            and frame.f_globals is globals() and frame.f_locals.get("operation") is operation
            and frame.f_locals.get("origin") is origin and origin[1] is frame.f_locals.get("session"), "count_production_preparing_factory")
        source = coordinator.production_prepared_session_binding(origin[1])
        require(source is origin[2] and source[4] is origin[3] and source[5] == origin[4] == ROOT
            and source[6] == origin[5] and source[7] == origin[6] and source[4].sha256 == origin[7]
            and type(origin[8]) is int and origin[8] == 1 and source[10] is origin[9]
            and origin[10] == PRODUCTION_PREPARING_PROTOCOL_SHA256 and type(origin[12]) is object,
            "count_production_preparing_changed")
        return origin
    except BaseException:
        _production_preparing_operator_latch(operation); raise


def production_preparing_session_for_operation(operation):
    return production_preparing_operation_binding(operation)[1]


def _production_preparing_operator_registration():
    reject, reject_code, error_class = require, require.__code__, CountTransportRefusal
    operation_class, constructor = ProductionPreparingCountOperation, ProductionPreparingCountOperation.__init__
    constructor_code = constructor.__code__
    names = ("_production_preparing_operator_begin","_production_preparing_operator_issue","_production_preparing_operator_record","_production_preparing_operator_fail",
        "_production_preparing_operator_latch","production_preparing_operation_binding","production_preparing_session_for_operation","bind_production_preparing_operation",
        "_production_preparing_operator_fail_all","production_preparing_policy")
    pinned = tuple((name,globals()[name],globals()[name].__code__) for name in names)
    def check():
        if require is not reject or reject.__code__ is not reject_code:
            raise error_class("REFUSED: count_production_preparing_pending")
        reject(globals().get("production_preparing_registered") is check
            and ProductionPreparingCountOperation is operation_class and operation_class.__init__ is constructor
            and constructor.__code__ is constructor_code and operation_class.__hash__ is object.__hash__ and operation_class.__eq__ is object.__eq__
            and all(globals().get(name) is function and function.__code__ is code for name,function,code in pinned)
            and type(PRODUCTION_PREPARING_PROTOCOL_SHA256) is str and re.fullmatch(r"[0-9a-f]{64}",PRODUCTION_PREPARING_PROTOCOL_SHA256)
            and hash_payload(production_preparing_policy()) == PRODUCTION_PREPARING_PROTOCOL_SHA256,
            "count_production_preparing_pending")
    return check


def _install_production_preparing_operator_checks():
    check = check_code = None; fail_all = _production_preparing_operator_fail_all
    error_class = CountTransportRefusal
    def wrap(function):
        def checked(*args,**kwargs):
            try:
                if check.__code__ is not check_code:
                    raise error_class("REFUSED: count_production_preparing_pending")
                check(); return function(*args,**kwargs)
            except BaseException:
                fail_all(); raise
        checked.__name__ = function.__name__
        return checked
    for name in ("bind_production_preparing_operation","production_preparing_operation_binding","production_preparing_session_for_operation"):
        globals()[name] = wrap(globals()[name])
    check = _production_preparing_operator_registration(); check_code = check.__code__
    return check


_PRODUCTION_PREPARING_BIND_CODE = bind_production_preparing_operation.__code__
_production_preparing_operator_begin,_production_preparing_operator_issue,_production_preparing_operator_record,_production_preparing_operator_fail,_production_preparing_operator_fail_all = _production_preparing_operator_registry()
production_preparing_registered = _install_production_preparing_operator_checks()


SOURCE_PRODUCTION_PREPARING_PROTOCOL_SHA256 = "5f35431f921ab073c0088bd34f3bf576ece37ea880524342382a8bc056139b5a"
_SOURCE_PRODUCTION_PREPARING_CODES = frozenset("count_source_production_preparing_factory count_source_production_preparing_changed count_source_production_preparing_spent count_source_production_preparing_failed count_source_production_preparing_pending".split())
_CODES = _CODES | _SOURCE_PRODUCTION_PREPARING_CODES


def source_production_preparing_policy():
    coordinator = _coordinator()
    return {"schema": "si-count-source-production-preparing-operation-v1", "session_schema": "si-count-production-preparing-session-v1",
        "session_protocol_sha256": coordinator.SOURCE_PRODUCTION_PREPARING_PROTOCOL_SHA256,
        "scope": "separate_exact_no_budget_source_production_preparing_operation_no_LIVE_or_source_lease",
        "origin": "original13_op_session_session14_plan_root_HEAD_remote_planSHA_chunk1_RLock_policy_registration_nonce",
        "birth": "same_original_closed_archive_conservative9_plan_permanent8_START_16MiB_floor",
        "budget": "none_no_tickets_reservations_or_settlement", "activation": "not_implemented_no_stub_flag",
        "maximum_seconds": 3600, "maximum_operations": 1,
        "storage": "separate_source_production_preparing_volume_and_negative_retention_only_no_oldLIVE_capability",
        "authority": coordinator.source_production_preparing_authority()}


class SourceProductionPreparingCountOperation:
    __slots__ = ("_anchor", "_identity")
    def __init__(self): raise CountTransportRefusal("REFUSED: count_source_production_preparing_factory")
    def __repr__(self): return "<SourceProductionPreparingCountOperation no budget or source permission>"


def _source_production_preparing_operator_registry():
    original, sessions, failed = {}, set(), set()
    operation_class = SourceProductionPreparingCountOperation
    def begin(session):
        frame = sys._getframe(1)
        require(frame.f_code is _SOURCE_PRODUCTION_PREPARING_BIND_CODE and frame.f_globals is globals(), "count_source_production_preparing_factory")
        require(type(session) is _coordinator().SourceProductionPreparedCountSession
            and type(session).__hash__ is object.__hash__ and type(session).__eq__ is object.__eq__,"count_source_production_preparing_factory")
        if session in sessions:
            for operation,row in original.items():
                if row[0][1] is session: fail(operation)
        require(session not in sessions and len(sessions) < 1, "count_source_production_preparing_spent")
        sessions.add(session)
    def issue(operation, origin, frame, source_pins):
        require(frame is sys._getframe(1) and frame.f_code is _SOURCE_PRODUCTION_PREPARING_BIND_CODE and frame.f_globals is globals()
            and frame.f_locals.get("operation") is operation and frame.f_locals.get("origin") is origin
            and origin[1] in sessions and operation not in original, "count_source_production_preparing_factory")
        original[operation] = origin, frame, source_pins
    def record(operation):
        require(SourceProductionPreparingCountOperation.__hash__ is object.__hash__ and SourceProductionPreparingCountOperation.__eq__ is object.__eq__, "count_source_production_preparing_changed")
        row = original.get(operation) if type(operation) is SourceProductionPreparingCountOperation else None
        require(type(row) is tuple and len(row) == 3 and type(row[0]) is tuple and len(row[0]) == 13
            and row[0][0] is operation and operation._anchor is operation._identity is row[0], "count_source_production_preparing_changed")
        require(operation not in failed, "count_source_production_preparing_failed")
        return row
    def fail(operation):
        if type(operation) is operation_class:
            failed.add(operation)
            row = original.get(operation)
            if type(row) is tuple:
                try: next(function for name,function,unused in row[2][1] if name=="source_production_prepared_session_latch")(row[0][1])
                except BaseException: pass
    def fail_all():
        for operation in tuple(original): fail(operation)
    return begin,issue,record,fail,fail_all


def bind_source_production_preparing_operation(session):
    """Source-free exact13 birth; never opens/accepts a DurableCountBudget."""
    source_production_preparing_registered(); coordinator = _coordinator()
    try:
        _source_production_preparing_operator_begin(session)
        require(type(session) is coordinator.SourceProductionPreparedCountSession, "count_source_production_preparing_factory")
        source = coordinator.source_production_prepared_session_binding(session)
        require(type(source) is tuple and len(source) == 14 and source[0] is session
            and source[5] == ROOT and type(source[10]) is accounting._RLOCK_TYPE,
            "count_source_production_preparing_changed")
        operation = object.__new__(SourceProductionPreparingCountOperation)
        registration = hash_payload({"schema": "si-count-production-preparing-operation-registration-v1",
            "session_policy": coordinator.SOURCE_PRODUCTION_PREPARING_PROTOCOL_SHA256, "operator_policy": SOURCE_PRODUCTION_PREPARING_PROTOCOL_SHA256,
            "plan_sha256": source[4].sha256, "code_identity_sha256": source[9],
            "runtime_head": source[6], "actual_remote": source[7], "chunk": 1})
        origin = (operation,session,source,source[4],source[5],source[6],source[7],source[4].sha256,
            1,source[10],SOURCE_PRODUCTION_PREPARING_PROTOCOL_SHA256,registration,object())
        operation._anchor = operation._identity = origin
        functions = tuple((name,getattr(coordinator,name),getattr(coordinator,name).__code__) for name in
            ("source_production_prepared_session_binding","source_production_prepared_session_latch","source_production_preparing_registered"))
        _source_production_preparing_operator_issue(operation,origin,sys._getframe(),(coordinator,functions))
        source_production_preparing_operation_binding(operation); return operation
    except BaseException:
        try: coordinator.source_production_prepared_session_latch(session)
        except BaseException: pass
        raise


def _source_production_preparing_operator_latch(operation):
    _source_production_preparing_operator_fail(operation)


def source_production_preparing_operation_binding(operation):
    """Original13 PREPARING facts, never the old LIVE14 operation binding."""
    try:
        source_production_preparing_registered(); row = _source_production_preparing_operator_record(operation); origin,frame,pins = row
        coordinator,functions = pins
        require(coordinator is _coordinator() and all(getattr(coordinator,name) is function and function.__code__ is code
            for name,function,code in functions), "count_source_production_preparing_changed")
        require(type(frame) is type(sys._getframe()) and frame.f_code is _SOURCE_PRODUCTION_PREPARING_BIND_CODE
            and frame.f_globals is globals() and frame.f_locals.get("operation") is operation
            and frame.f_locals.get("origin") is origin and origin[1] is frame.f_locals.get("session"), "count_source_production_preparing_factory")
        source = coordinator.source_production_prepared_session_binding(origin[1])
        require(source is origin[2] and source[4] is origin[3] and source[5] == origin[4] == ROOT
            and source[6] == origin[5] and source[7] == origin[6] and source[4].sha256 == origin[7]
            and type(origin[8]) is int and origin[8] == 1 and source[10] is origin[9]
            and origin[10] == SOURCE_PRODUCTION_PREPARING_PROTOCOL_SHA256 and type(origin[12]) is object,
            "count_source_production_preparing_changed")
        return origin
    except BaseException:
        _source_production_preparing_operator_latch(operation); raise


def source_production_preparing_session_for_operation(operation):
    return source_production_preparing_operation_binding(operation)[1]


def _source_production_preparing_operator_registration():
    reject, reject_code, error_class = require, require.__code__, CountTransportRefusal
    operation_class, constructor = SourceProductionPreparingCountOperation, SourceProductionPreparingCountOperation.__init__
    constructor_code = constructor.__code__
    names = ("_source_production_preparing_operator_begin","_source_production_preparing_operator_issue","_source_production_preparing_operator_record","_source_production_preparing_operator_fail",
        "_source_production_preparing_operator_latch","source_production_preparing_operation_binding","source_production_preparing_session_for_operation","bind_source_production_preparing_operation",
        "_source_production_preparing_operator_fail_all","source_production_preparing_policy")
    pinned = tuple((name,globals()[name],globals()[name].__code__) for name in names)
    def check():
        if require is not reject or reject.__code__ is not reject_code:
            raise error_class("REFUSED: count_source_production_preparing_pending")
        reject(globals().get("source_production_preparing_registered") is check
            and SourceProductionPreparingCountOperation is operation_class and operation_class.__init__ is constructor
            and constructor.__code__ is constructor_code and operation_class.__hash__ is object.__hash__ and operation_class.__eq__ is object.__eq__
            and all(globals().get(name) is function and function.__code__ is code for name,function,code in pinned)
            and type(SOURCE_PRODUCTION_PREPARING_PROTOCOL_SHA256) is str and re.fullmatch(r"[0-9a-f]{64}",SOURCE_PRODUCTION_PREPARING_PROTOCOL_SHA256)
            and hash_payload(source_production_preparing_policy()) == SOURCE_PRODUCTION_PREPARING_PROTOCOL_SHA256,
            "count_source_production_preparing_pending")
    return check


def _install_source_production_preparing_operator_checks():
    check = check_code = None; fail_all = _source_production_preparing_operator_fail_all
    error_class = CountTransportRefusal
    def wrap(function):
        def checked(*args,**kwargs):
            try:
                if check.__code__ is not check_code:
                    raise error_class("REFUSED: count_source_production_preparing_pending")
                check(); return function(*args,**kwargs)
            except BaseException:
                fail_all(); raise
        checked.__name__ = function.__name__
        return checked
    for name in ("bind_source_production_preparing_operation","source_production_preparing_operation_binding","source_production_preparing_session_for_operation"):
        globals()[name] = wrap(globals()[name])
    check = _source_production_preparing_operator_registration(); check_code = check.__code__
    return check


_SOURCE_PRODUCTION_PREPARING_BIND_CODE = bind_source_production_preparing_operation.__code__
_source_production_preparing_operator_begin,_source_production_preparing_operator_issue,_source_production_preparing_operator_record,_source_production_preparing_operator_fail,_source_production_preparing_operator_fail_all = _source_production_preparing_operator_registry()
source_production_preparing_registered = _install_source_production_preparing_operator_checks()


from scripts import short_interest_count_source_authority as _production_source_scope


def _production_spending_guard_factory():
    actual=_production_source_scope.require_production_dispatch_allowed;code=actual.__code__;error=CountTransportRefusal
    def guard():
        if _production_source_scope.require_production_dispatch_allowed is not actual or actual.__code__ is not code:
            raise error("REFUSED: count_operator_source_not_registered")
        actual()
    return guard


_production_spending_guard=_production_spending_guard_factory()


PRODUCTION_SOURCE_OPERATOR_PROTOCOL_SHA256="43df78ed47e8a613880b68da12c6a7ff19ca1b2faed829cc5d94f9819191f239"


def production_source_operator_policy():
    coordinator=_coordinator()
    return {"schema":"si-count-production-source-operator-first-chunk-v1",
        "decision":"SI-DEC-20261108-20","source_policy_sha256":coordinator.source_scope.PRODUCTION_POLICY_SHA256,
        "primitive_transport_policy_sha256":PROTOCOL_SHA256,"chunk":1,"maximum_inflight":8,
        "maximum_response_bytes":2097152,"maximum_seconds":3600,
        "birth":"same_original_SourcePermission_SourceLease16_original_session_lock_plan9_budget_once",
        "activation":"private_BINDING_then_both_original_sameFD_sourceviews_then_LIVE_no_flag",
        "deadline":"original_session_and_live_opening_minimum_never_new_clock",
        "terminal":"original_source_context_exit_not_process_exit_no_next_dispatch",
        "actual_entry":"PENDING_software_only_no_real_SourceBegin_budget_or_provider",
        "authority":authority()}


def production_source_operator_registered():
    require(type(PRODUCTION_SOURCE_OPERATOR_PROTOCOL_SHA256) is str
        and re.fullmatch(r"[0-9a-f]{64}",PRODUCTION_SOURCE_OPERATOR_PROTOCOL_SHA256)
        and hash_payload(production_source_operator_policy())==PRODUCTION_SOURCE_OPERATOR_PROTOCOL_SHA256
        and hash_payload(policy())==PROTOCOL_SHA256,"count_operator_registration_pending")


def _production_operation_registry():
    originals,failed={},set();reject,error=require,CountTransportRefusal
    checker=checker_code=None;configured=False
    def validate():
        if not configured or checker.__code__ is not checker_code:
            raise error("REFUSED: count_operator_source_not_registered")
        checker()
    def issue(operation,origin,permission,permission_origin,lease_live,frame):
        validate()
        reject(frame is sys._getframe(1) and frame.f_code is _PRODUCTION_BIND_CODE and frame.f_globals is globals()
            and frame.f_locals.get("value") is operation and frame.f_locals.get("anchor") is origin
            and type(operation) is CountCaptureOperation and operation not in originals,"count_operator_source_not_registered")
        originals[operation]=(origin,permission,permission_origin,"BINDING",frame,object(),lease_live)
    def record(operation,*,allow_failed=False):
        try:
            validate();row=originals.get(operation) if type(operation) is CountCaptureOperation else None
            reject(type(row) is tuple and row[0] is operation._anchor is operation._identity
                and _OPERATIONS.get(operation,(None,))[0] is row[0] and (allow_failed or operation not in failed and operation not in _FAILED),
                "count_operator_binding_changed")
            return row
        except BaseException:
            if type(operation) is CountCaptureOperation and operation in originals:failed.add(operation)
            raise
    def is_source(operation):return type(operation) is CountCaptureOperation and operation in originals
    def phase(operation,value):
        row=record(operation);caller=sys._getframe(1)
        reject(caller.f_globals is globals() and caller.f_code in (_PRODUCTION_ACTIVATE_CODE,_PRODUCTION_CLOSE_CODE),"count_operator_source_not_registered")
        reject((row[3],value) in (("BINDING","LIVE"),("LIVE","CLOSING"),("CLOSING","CLOSED")),"count_operator_not_live")
        originals[operation]=(*row[:3],value,*row[4:])
    def fail(operation):
        if operation in originals:failed.add(operation);row=originals[operation];originals[operation]=(*row[:3],"FAILED",*row[4:])
    def bind(value):
        nonlocal checker,checker_code,configured
        reject(not configured,"count_operator_source_not_registered")
        checker,checker_code,configured=value,value.__code__,True
    return issue,record,is_source,phase,fail,bind


(_production_operation_issue,_production_operation_record,production_operation_is_original_source,
 _production_operation_phase,_production_operation_fail,_bind_production_operation_registration)=_production_operation_registry()


def production_operation_original_binding(operation):
    """Original14 only; no live callback or authority, including after failure."""
    return _production_operation_record(operation,allow_failed=True)[0]


def production_operation_linking_binding(operation,permission):
    frame=sys._getframe(1)
    require(_volume_module().production_source_volume_link_factory_frame(frame,permission,operation)
        or __import__("scripts.short_interest_count_negative_custody",fromlist=["production_negative_link_factory_frame"]).production_negative_link_factory_frame(frame,permission,operation),
        "count_operator_source_not_registered")
    row=_production_operation_record(operation)
    require(row[1] is permission and row[3]=="BINDING","count_operator_not_live")
    source=_coordinator().source_permission_binding(permission)
    require(source is row[2] and row[0][5]==PRODUCTION_SOURCE_OPERATOR_PROTOCOL_SHA256,"count_operator_binding_changed")
    return row[0]


def bind_production_source_operation(permission,lease):
    _production_spending_guard()
    coordinator=_coordinator();source=coordinator.production_source_lease_linking_binding(lease,permission)
    permission_origin=coordinator.source_permission_binding(permission);budget=source[5]
    require(type(lease) is coordinator.CountSourceLease and type(budget) is accounting.DurableCountBudget
        and budget.plan is source[4] is permission_origin[5][4] and len(source[4]._parts)==9,"count_operator_source_not_registered")
    production_source_operator_registered();value=object.__new__(CountCaptureOperation)
    require(budget.public_summary()["current_chunk"]==1,"count_operator_source_not_registered")
    registration=hash_payload({"permission_source_policy":permission_origin[10],"plan":source[4].sha256,
        "code":source[8],"profile":PRODUCTION_SOURCE_OPERATOR_PROTOCOL_SHA256,"chunk":1})
    anchor=(value,budget,source[4],budget.budget_identity,1,PRODUCTION_SOURCE_OPERATOR_PROTOCOL_SHA256,registration,
        source[1],source[2],source[3],source[4].sha256,source[12],lease,object())
    value._anchor=value._identity=anchor;_OPERATIONS[value]=(anchor,("BINDING",(),(),(),None,None))
    lease_live=coordinator._production_source_lease_live_binding
    _production_operation_issue(value,anchor,permission,permission_origin,
        (coordinator,lease_live,lease_live.__code__),sys._getframe())
    _RESPONSE_CAPS[value],_RECEIVED_CAPS[value],_FINAL_CAPS[value]=(),(),()
    _issue_cap_indexes(value,anchor,(),(),(),());_WINDOWS[value]=(source[14],source[14]);return value


_PRODUCTION_BIND_CODE=bind_production_source_operation.__code__


def activate_production_source_operation(permission,operation,volume,retention):
    row=_production_operation_record(operation);require(row[1] is permission,"count_operator_source_not_registered")
    coordinator=_coordinator();coordinator.production_source_activation_context(permission,operation,volume,retention)
    _VOLUMES[operation]=volume;_production_operation_phase(operation,"LIVE")
    state=_OPERATIONS[operation][1];_OPERATIONS[operation]=(row[0],("LIVE",*state[1:]))
    return operation


_PRODUCTION_ACTIVATE_CODE=activate_production_source_operation.__code__


def close_production_source_operation(operation,*,terminal=False):
    row=_production_operation_record(operation)
    _coordinator().production_source_closing_context(operation,terminal=terminal)
    phase="CLOSED" if terminal else "CLOSING";_production_operation_phase(operation,phase)
    state=_OPERATIONS[operation][1];_OPERATIONS[operation]=(row[0],(phase,*state[1:]))


_PRODUCTION_CLOSE_CODE=close_production_source_operation.__code__


def _production_live_operation_binding(operation):
    try:
        _production_spending_guard()
        anchor = _production_operation_record(operation)[0]
        with anchor[11]:
            row = _production_operation_record(operation)
            require(row[0] is anchor and row[3] == "LIVE" and _OPERATIONS[operation][1][0] == "LIVE",
                "count_operator_not_live")
            coordinator, lease_live, code = row[6]
            require(_coordinator() is coordinator and coordinator._production_source_lease_live_binding is lease_live
                and lease_live.__code__ is code,"count_operator_binding_changed")
            lease_live(anchor[12], operation_permission=(row[1], row[2]))
            _window(operation)
            return anchor
    except BaseException:
        _latch(operation)
        raise


class CountCaptureOperation:
    __slots__ = ("_anchor", "_identity")
    def __init__(self): raise CountTransportRefusal("REFUSED: count_operator_factory_required")
    def __repr__(self): return "<CountCaptureOperation redacted>"

    @_permanent
    def authorize_start_batch(self, tickets):
        """One fresh actual-ref observation for <=8 exact reserved tickets."""
        anchor = active_operation_binding(self)
        with anchor[11]:
            require(type(tickets) is tuple and 1 <= len(tickets) <= 8
                and len({id(ticket) for ticket in tickets}) == len(tickets), "count_operator_remote_batch_refused")
            current = anchor[1].current_tickets()  # The original coordinator thread authorizes before workers.
            state = _OPERATIONS[self][1]; positions = []
            previous = _REMOTE_BATCHES.get(self, ())
            if previous:
                prior_tickets = previous[-1][4]
                require(all(ticket in _START_CONSUMED for ticket in prior_tickets)
                    and not any(any(item is ticket for ticket in prior_tickets) for item in state[2]),
                    "count_operator_remote_batch_refused")
            _window(self)
            for ticket in tickets:
                original = accounting.active_ticket_binding(ticket)
                require(original[1] is anchor[1] and original[2] is anchor[2] and original[3] == anchor[4]
                    and any(ticket is entry for entry in current) and ticket not in _START_PERMISSIONS,
                    "count_operator_remote_batch_refused")
                _check_position_chain(self, ticket, state); positions.append(original[5])
            require(len(positions) == len(set(positions)), "count_operator_remote_batch_refused")
            coordinator = _coordinator()
            evidence = coordinator.source_lease_authorize_start_batch(anchor[12], self, tickets)
            require(type(evidence) is coordinator.SourceStartBatchEvidence, "count_operator_START_permission_changed")
            batch = coordinator.source_start_batch_binding(evidence)
            require(type(batch) is tuple and len(batch) == 8 and batch[0] is evidence and batch[1] is self
                and batch[3] is anchor and batch[4] is tickets,
                "count_operator_START_permission_changed")
            _REMOTE_BATCHES[self] = (*_REMOTE_BATCHES.get(self, ()), batch)
            for index, ticket in enumerate(tickets):
                _START_PERMISSIONS[ticket] = self, ticket, anchor, evidence, batch, index, object()
            for ticket in tickets: start_permission_binding(self, ticket)
            return None

    @_permanent
    def bind_volume(self, volume):
        anchor = active_operation_binding(self)
        with anchor[11]:
            module = _volume_module()
            require(type(volume) is module.CountResponseVolume and self not in _VOLUMES,
                "count_operator_storage_not_registered")
            bound = module.volume_binding(volume, live=True)
            source = _coordinator().source_lease_binding(anchor[12])
            require(type(bound) is tuple and len(bound) == 9 and bound[0] is volume and bound[1] is self
                and bound[2] / "capture" == source[11] and bound[3] == anchor[4] and bound[4] == anchor[10]
                and bound[5] == anchor[5], "count_operator_storage_not_registered")
            _VOLUMES[self] = volume

    @_permanent
    def dispatch(self, ticket, claim, start):
        """Exactly one protected original GET; classification grants no retry."""
        anchor = active_operation_binding(self)
        controls = _controls(); started = controls.start_binding(start); claimed = controls.claim_binding(claim)
        original = accounting.active_ticket_binding(ticket)
        require(len(claimed) == len(started) == 12 and claimed[0] is claim and claimed[1] is self
            and claimed[2] is anchor[1] and claimed[3] is anchor[2] and claimed[4] == anchor[4]
            and claimed[5] == anchor[5] and claimed[7] == anchor[6]
            and started[0] is start and started[1] is self and started[2] is ticket and started[3] is claim
            and started[5] == original[8] and started[6] == anchor[5] and started[7] == claimed[6]
            and original[1] is anchor[1] and original[2] is anchor[2] and original[3] == anchor[4],
            "count_operator_START_changed")
        with anchor[11]:
            _window(self)
            state = _OPERATIONS[self][1]
            require(not any(ticket is previous for previous in state[1]), "count_operator_dispatch_reused")
            require(len(state[2]) < MAXIMUM_INFLIGHT, "count_operator_inflight_cap")
            _check_position_chain(self, ticket, state)
            start_permission_binding(self, ticket)
            require(ticket not in _START_CONSUMED, "count_operator_START_permission_spent")
            _START_CONSUMED.add(ticket)
            _update(self, (state[0], (*state[1], ticket), (*state[2], ticket), state[3], state[4], state[5]))
        raw = media = status = None; invoked = False; detail = None; result = None
        try:
            with anchor[11]:
                require(self not in _FAILED, "count_operator_latched_failure")
                _source_check(anchor[12])
                _capacity_before_dispatch(self, ticket)
            with anchor[11]:
                require(self not in _FAILED, "count_operator_latched_failure")
                secret = read_named_keychain("massive")
                require(type(secret) is KeychainSecret, "count_operator_response_refused")
            query = _query_for_ticket(ticket)
            request = legacy._wire_request(query, secret)
            opener = legacy.transport.build_protected_opener(); legacy.transport._opener(opener)
            with anchor[11]:
                require(self not in _FAILED, "count_operator_latched_failure")
                _window(self); _source_check(anchor[12]); controls.start_binding(start); controls.claim_binding(claim)
                _capacity_before_dispatch(self, ticket)
                invoked = True  # Original outbound-attempt acceptance precedes unlocking.
            result = _wire_result_binding(_bounded_get(opener, request, MAXIMUM_RESPONSE_BYTES), opener, request)
            raw, media, status, detail = result[3:7]
            if result[0] in _WIRE_ERROR_HOLD:
                detail = (*detail, ("preservation_blocker", "native_partial_chain_unproven"))
            if result[8]: _latch(self)
            if result[7]:
                require(type(raw) is bytes and len(raw) <= MAXIMUM_RESPONSE_BYTES and type(media) is str
                    and type(status) is int and status == 200 and legacy._json_media(media), "count_operator_response_refused")
                require(not secret.echoed_in(raw) and not secret.echoed_in(media.encode()), "count_operator_echo_refused")
        except wire.RecoveryTransportFailure as error:
            raw = media = None; status = error.http_status
            detail = tuple(error.diagnostic().items())
        except BaseException as error:
            _latch(self); detail = tuple(failure_summary(error).items())
        finally:
            with anchor[11]:
                state = _OPERATIONS[self][1]
                # Drain bookkeeping against the ORIGINAL record even after a
                # permanent failure; a refused operation cannot suppress cleanup.
                _OPERATIONS[self] = anchor, (state[0], state[1], tuple(item for item in state[2] if item is not ticket), state[3], state[4], state[5])
        received = None
        try:
            received = _clock()
            require(legacy.parallel.clock(started[8]) <= legacy.parallel.clock(received), "count_operator_clock_refused")
        except BaseException as error:
            _latch(self); detail = tuple(failure_summary(error).items())
        with anchor[11]:
            if self not in _FAILED:
                try: _window(self); _source_check(anchor[12]); _window(self)
                except BaseException as error:
                    _latch(self); detail = tuple(failure_summary(error).items())
            qualified = self not in _FAILED
            value = object.__new__(HttpObservation if qualified else UnqualifiedHttpObservation)
            descriptor = {"request_sha256": original[8], "START_sha256": started[4], "protocol_sha256": anchor[5],
                "http_invoked": invoked, "http_status": status, "body_sha256": None if raw is None else hash_bytes(raw),
                "body_bytes": None if raw is None else len(raw), "received_at": received, "diagnostic": detail}
            parts = (value, self, ticket, claim, start, original[8], started[4], anchor[5], invoked,
                status, raw, media, received, detail, hash_payload(descriptor), object())
            value._anchor = value._identity = parts
            if result is not None: _OBS_WIRE[value] = result[0], result
            if qualified:
                _OBSERVATIONS[value] = parts
                _OBS_COMPLETED[value] = _WINDOWS[self][1]
            else: _DRAINED[value] = parts
            state = _OPERATIONS[self][1]
            _OPERATIONS[self] = anchor, (state[0], state[1], state[2], (*state[3], value), state[4], state[5])
            return value

    @_permanent
    def accept_closed_response(self, capability):
        anchor = active_operation_binding(self)
        with anchor[11]:
            indexes = _cap_indexes(self, anchor); module = _responses()
            require(type(capability) is module.CountResponseCustody, "count_operator_observation_changed")
            original = module.response_binding(capability)
            require(type(original) is tuple and len(original) == 13 and original[0] is capability and original[1] is self
                and any(original[3] is item for item in _OPERATIONS[self][1][3])
                and id(original[2]) not in indexes[4]
                and all(capability is not cap for cap in indexes[2]), "count_operator_observation_changed")
            require(_cap_indexes(self, anchor) is indexes, "count_operator_observation_changed")
            roster = (*indexes[2], capability); entries = (*indexes[6], (original[2], capability, original))
            _RESPONSE_CAPS[self] = roster
            _issue_cap_indexes(self, anchor, indexes[1], roster, indexes[5], entries)

    @_permanent
    def accept_received_control(self, capability):
        anchor = active_operation_binding(self)
        with anchor[11]:
            indexes = _cap_indexes(self, anchor); module = _controls()
            require(type(capability) is module.CountReceived, "count_operator_observation_changed")
            original = module.received_binding(capability)
            require(type(original) is tuple and len(original) == 12 and original[0] is capability
                and original[1] is self and any(original[3] is obs for obs in _OPERATIONS[self][1][3])
                and id(original[2]) not in indexes[3] and all(capability is not cap for cap in indexes[1]),
                "count_operator_observation_changed")
            require(_cap_indexes(self, anchor) is indexes, "count_operator_observation_changed")
            roster = (*indexes[1], capability); entries = (*indexes[5], (original[2], capability, original))
            _RECEIVED_CAPS[self] = roster
            _issue_cap_indexes(self, anchor, roster, indexes[2], entries, indexes[6])

    @_permanent
    def freeze_provisional_root(self):
        anchor = active_operation_binding(self)
        with anchor[11]:
            state = _OPERATIONS[self][1]; roster = anchor[1].current_tickets()
            indexes = _cap_indexes(self, anchor)
            require(not state[2] and len(state[3]) == len(roster) == len(_RECEIVED_CAPS[self]) > 0,
                "count_operator_final_incomplete")
            observed_by_ticket, received_by_ticket, response_by_ticket = {}, {}, {}
            for obs in state[3]:
                bound = http_observation_binding(obs); key = id(bound[2])
                require(bound[1] is self and key not in observed_by_ticket, "count_operator_final_incomplete")
                observed_by_ticket[key] = bound
            # ONE full physical/source audit for EACH previously accepted cap.
            # An old mutable seal cannot hide behind the identity index.
            for entries, index, validator in ((indexes[5], received_by_ticket, _controls().received_binding),
                    (indexes[6], response_by_ticket, _responses().response_binding)):
                for ticket, cap, issued in entries:
                    current = validator(cap)
                    require(_same_cap_binding(current, issued) and id(ticket) not in index,
                        "count_operator_observation_changed")
                    index[id(ticket)] = current
            require(_cap_indexes(self, anchor) is indexes and _OPERATIONS[self][1] is state,
                "count_operator_observation_changed")
            keys = {id(ticket) for ticket in roster}
            require(len(keys) == len(roster) and set(observed_by_ticket) == set(received_by_ticket) == keys
                and set(response_by_ticket) <= keys, "count_operator_final_incomplete")
            observations, caps, covered, ticket_shas = [], [], set(), []
            for ticket in roster:
                key = id(ticket); observed, received = observed_by_ticket[key], received_by_ticket[key]
                response = response_by_ticket.get(key); obs = observed[0]
                reserved = accounting.ticket_binding(ticket)
                require(observed[2] is received[2] is ticket and received[3] is obs
                    and received[4] is observed[3] and received[5] is observed[4]
                    and received[10] == anchor[5], "count_operator_observation_changed")
                if type(observed[10]) is bytes and observed[10]:
                    require(response is not None and response[2] is ticket and response[3] is obs,
                        "count_operator_final_incomplete")
                else: require(response is None, "count_operator_observation_changed")
                if observed[9] == 200 and type(observed[10]) is bytes and observed[10]: covered.add(reserved[5])
                observations.append(obs); caps.append((received[0], None if response is None else response[0]))
                ticket_shas.append(reserved[9])
            observations, caps, covered = tuple(observations), tuple(caps), tuple(sorted(covered))
            require(covered == anchor[2].chunk_positions(anchor[4]), "count_operator_final_incomplete")
            metadata = {"registration_sha256": anchor[6], "plan_sha256": anchor[10], "chunk": anchor[4],
                "ticket_sha256s": ticket_shas,
                "observation_sha256s": [observed_by_ticket[id(ticket)][14] for ticket in roster],
                "covered_positions": list(covered), "authority": authority()}
            raw = canonical_json(metadata).encode(); value = object.__new__(ProvisionalRootClosureCandidate)
            original = value, self, anchor, roster, observations, caps, covered, hash_bytes(raw), raw
            value._anchor = value._identity = original; _CANDIDATES[value] = original
            return value

    @_permanent
    def accept_final_control(self, capability):
        anchor = active_operation_binding(self)
        with anchor[11]:
            original = _controls().final_control_binding(capability)
            require(original[0] is capability and original[1] is self
                and original[2] == FINAL_ROLES[len(_FINAL_CAPS[self])], "count_operator_final_role")
            _FINAL_CAPS[self] = (*_FINAL_CAPS[self], capability)

    def bind_closed_storage(self, bundle):
        anchor = active_operation_binding(self)
        with anchor[11]:
            state = _OPERATIONS[self][1]
            require(state[4] is None, "count_operator_terminal_changed")
            # This fixed semantic validator is intentionally unavailable until
            # the actual storage/control policy is separately registered.
            _closed_storage(self, bundle)
            _update(self, (*state[:4], bundle, state[5]))

    def closed_chunk(self):
        anchor = operation_binding(self)
        with anchor[11]:
            state = _OPERATIONS[self][1]
            require(state[0] == "CLOSED" and state[5] is not None, "count_operator_not_closed")
            return state[5]


class ProvisionalRootClosureCandidate:
    __slots__ = ("_anchor", "_identity")
    def __init__(self): raise CountTransportRefusal("REFUSED: count_operator_candidate_required")


def provisional_candidate_binding(candidate):
    original = _CANDIDATES.get(candidate) if type(candidate) is ProvisionalRootClosureCandidate else None
    require(type(original) is tuple and len(original) == 9 and original[0] is candidate
        and candidate._anchor is candidate._identity is original, "count_operator_candidate_changed")
    require(operation_binding(original[1]) is original[2]
        and hash_bytes(original[8]) == original[7], "count_operator_candidate_changed")
    for obs in original[4]: http_observation_binding(obs)
    for received, pair in original[5]:
        _controls().received_binding(received)
        if pair is not None: _responses().response_binding(pair)
    return original


def volume_for_operation(operation):
    operation_binding(operation)
    volume = _VOLUMES.get(operation)
    require(volume is not None and _volume_module().volume_binding(volume)[1] is operation,
        "count_operator_storage_not_registered")
    return volume


def _control_volume_binding(operation, *, live=False):
    if production_operation_is_original_source(operation):
        anchor = operation_binding(operation)
        with anchor[11]:
            volume = _VOLUMES.get(operation)
            require(volume is not None, "count_operator_storage_not_registered")
            # The source volume binding performs the full original audit for
            # either requested phase. Check both exact links on that result.
            bound = _volume_module().volume_binding(volume, live=live)
            require(type(bound) is tuple and len(bound) == 9 and bound[0] is volume
                and bound[1] is operation and _VOLUMES.get(operation) is volume,
                "count_operator_storage_not_registered")
            return bound
    volume = volume_for_operation(operation)
    return _volume_module().volume_binding(volume, live=live)


def _control_directory(operation, role, ticket=None):
    anchor = operation_binding(operation)
    source = _coordinator().source_lease_binding(anchor[12]); base = source[11]
    if role == "claim": return base.parent / "claim"
    if role in {"start", "received"}:
        original = accounting.ticket_binding(ticket)
        require(original[1] is anchor[1] and original[3] == anchor[4], "count_operator_ticket_changed")
        return base / ("starts" if role == "start" else "received") / f"{original[4]:06d}"
    require(type(role) is str and role in FINAL_ROLES, "count_operator_final_role")
    return base / ("final_" + role)


def _final_control_payload(operation, candidate, role):
    anchor = active_operation_binding(operation); original = provisional_candidate_binding(candidate)
    require(type(role) is str and role in FINAL_ROLES, "count_operator_final_role")
    require(original[1] is operation and role == FINAL_ROLES[len(_FINAL_CAPS[operation])], "count_operator_final_role")
    previous = tuple(_controls().final_control_binding(cap) for cap in _FINAL_CAPS[operation])
    payload = (json.loads(original[8]) if role == "inventory" else
        {"previous_control_sha256s": [row[3] for row in previous]})
    if role == "manifest": payload = {"members": _coordinator().final_member_rows(operation, candidate)}
    raw = canonical_json({"schema": "si-count-final-control-v1", "role": role, "chunk": anchor[4],
        "operator_protocol_sha256": anchor[5], "registration_sha256": anchor[6],
        "candidate_sha256": original[7], "payload": payload,
        "source_admitted": False, "budget_release_authority": False}).encode()
    require(len(raw) <= MAXIMUM_RESPONSE_BYTES, "count_operator_final_incomplete")
    return raw


@contextmanager
def open_registered_operation(root, *, budget, runtime_head, actual_remote, complete_code_manifest):
    _registered(root, budget, runtime_head, actual_remote, complete_code_manifest)
    # Main owns the genuine SourceLease and all outer context exits. A generic
    # context/callback supplied through this lower-level API is never adopted.
    raise CountTransportRefusal("REFUSED: count_operator_source_not_registered")
    yield


def _terminal_binding(operation, candidate):
    provisional_candidate_binding(candidate)
    return _coordinator().terminal_chunk_binding(operation, candidate)


def _install_production_source_operator_registration():
    """Original SOURCE checker; no changes to the legacy registration route."""
    policy_check,policy_code=production_source_operator_registered,production_source_operator_registered.__code__
    reject,reject_code,error=require,require.__code__,CountTransportRefusal
    names=("production_source_operator_policy","_production_spending_guard","production_operation_is_original_source",
        "_production_operation_issue","_production_operation_record","_production_operation_phase","_production_operation_fail",
        "production_operation_original_binding","production_operation_linking_binding","bind_production_source_operation",
        "activate_production_source_operation","close_production_source_operation","_production_live_operation_binding",
        "operation_binding","active_operation_binding","_latch","_window","_coordinator","_volume_module",
        "_control_volume_binding","volume_for_operation")
    functions=tuple((name,globals()[name],globals()[name].__code__) for name in names)
    cls=CountCaptureOperation
    methods=tuple((name,value,value.__code__) for name,value in cls.__dict__.items() if hasattr(value,"__code__"))
    original=None;original_code=None
    def check():
        if (require is not reject or reject.__code__ is not reject_code
                or production_source_operator_registered is not original or original.__code__ is not original_code
                or CountCaptureOperation is not cls or cls.__hash__ is not object.__hash__ or cls.__eq__ is not object.__eq__
                or policy_check.__code__ is not policy_code
                or any(globals().get(name) is not function or function.__code__ is not code for name,function,code in functions)
                or any(cls.__dict__.get(name) is not function or function.__code__ is not code for name,function,code in methods)):
            raise error("REFUSED: count_operator_source_not_registered")
        policy_check()
    original,original_code=check,check.__code__
    globals()["production_source_operator_registered"]=check
    _bind_production_operation_registration(check)
    return check


_SOURCE_OPERATOR_GUARD=_install_production_source_operator_registration()


_INDEX_ISSUER_CODES = frozenset((bind_registered_operation.__code__,bind_production_source_operation.__code__,
    CountCaptureOperation.accept_received_control.__wrapped__.__code__,
    CountCaptureOperation.accept_closed_response.__wrapped__.__code__))
