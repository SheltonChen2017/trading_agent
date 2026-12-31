"""Permanent negative-only quarantine of ORIGINAL already-received bytes.

Never starts/retries HTTP, reads a key/source, resets a failed guard, refunds a
START/page, or issues any qualified count capability. The original mount FD
and opaque observations stay strongly alive on every blocker. The owner of
the process MUST keep it alive while `requires_process_hold` is true; this
module intentionally offers no release/retry/adoption or success-lane cast.
Production registration binds the explicit finite Main code/policy freeze.
"""
import _thread
import fcntl
import json
import os
from pathlib import Path
import stat
import sys
import time
from types import FunctionType

from data.hashing import canonical_json, hash_bytes, hash_payload
from scripts import short_interest_body_receipt_custody as primitive
from scripts import short_interest_count_durable_budget as accounting
from scripts import short_interest_count_durable_transport as transport
from scripts import short_interest_count_response_volume as storage
from scripts import short_interest_count_control_custody as controls
from scripts import short_interest_count_response_custody as responses

immutable, creator = primitive.immutable, primitive.creator
PRESERVATION_POLICY_SHA256 = "f07d15287b69920503f936189ef44a297420e3f67948f1029ab39519154a2536"
MAXIMUM_ATTEMPTS, MAXIMUM_LEASES = 528, 133
MAXIMUM_BODY_BYTES, MAXIMUM_METADATA_BYTES = 2097152, 1024
ROOT_NAME, PAIR_NAME, METADATA_NAME = "quarantine", "pair", "metadata"
RECEIPT_NAME = "unqualified.receipt.private.json"
CLOSURE_NAME = "closure"
_LEASES, _STATES, _STATE_PINS, _ROOTS, _STORED = {}, {}, {}, {}, {}
_SOURCES, _SOURCE_PINS, _FINAL_ISSUED, _FINAL_PINS, _FINAL_MINTS = {}, {}, {}, {}, {}
_AUTHORITY_PINS = {}
_FINAL_ATTEMPTED = set()
_USED_OPERATIONS, _ATTEMPTED, _CORRUPT, _BLOCKED, _HOLDS = set(), set(), set(), set(), {}
PREPARED_PRESERVATION_POLICY_SHA256 = "5eb0d91bbd89f177487aef6e6446f87d7f3341bcd9a3b6eb8a2102acbc63aba7"
_PREPARED_LEASES, _PREPARED_PINS, _PREPARED_MINTS = {}, {}, {}
_PREPARED_USED, _PREPARED_CORRUPT = set(), set()
PRODUCTION_PREPARED_PRESERVATION_POLICY_SHA256 = "0a9f85d108dabdf002d7098efa6cd6668f9a0b4465619f64710737763b9f9b4c"
_PRODUCTION_PREPARED_LEASES, _PRODUCTION_PREPARED_PINS, _PRODUCTION_PREPARED_MINTS = {}, {}, {}
_PRODUCTION_PREPARED_USED, _PRODUCTION_PREPARED_CORRUPT = set(), set()
SOURCE_PRODUCTION_PREPARED_PRESERVATION_POLICY_SHA256 = "34b5b478cf0b24d9e03fca53acc1aa29c918980c66942b7984dde4fca715d140"
SOURCE_NEGATIVE_VIEW_POLICY_SHA256 = "89c8dfbcf7aca0f29090f762a74e740427dfbbc603fa5f3ab9a446c7ac9e1705"
_SOURCE_PREPARED_LEASES, _SOURCE_PREPARED_PINS, _SOURCE_PREPARED_MINTS = {}, {}, {}
_SOURCE_PREPARED_USED, _SOURCE_PREPARED_CORRUPT = set(), set()
_SOURCE_NEGATIVE_ANCHORS, _SOURCE_NEGATIVE_ORIGINS, _SOURCE_NEGATIVE_BY_OPERATION = {}, {}, {}
_CODES = frozenset("""negative_registration_pending negative_lease_factory_required negative_lease_changed
negative_lease_spent negative_lease_capacity negative_original_volume_changed negative_original_code_changed
negative_failed_operation_required negative_observation_required negative_ticket_changed
negative_attempt_spent negative_attempt_capacity negative_body_limit negative_wire_blocker_pending
negative_wire_partial_unproven negative_owned_directory_changed negative_membership_changed
negative_file_changed negative_metadata_bound negative_process_hold_required
negative_final_spent negative_final_not_drained negative_source_registry_changed
negative_source_member_changed negative_source_catalogue_changed negative_final_manifest_changed""".split())


class NegativePreservationRefusal(ValueError): pass


def require(value, code):
    if not value: raise NegativePreservationRefusal("REFUSED: " + code)


def _prepared_entry(function):
    """Captured original rejection primitives for the new preparation only."""
    original_require, require_code = require, require.__code__
    error_type, error_init = NegativePreservationRefusal, NegativePreservationRefusal.__init__
    body, defaults = function.__code__, function.__defaults__
    keywords = None if function.__kwdefaults__ is None else tuple(function.__kwdefaults__.items())
    def check():
        current_keywords = None if function.__kwdefaults__ is None else tuple(function.__kwdefaults__.items())
        if (require is not original_require or original_require.__code__ is not require_code
                or NegativePreservationRefusal is not error_type or error_type.__init__ is not error_init
                or function.__code__ is not body or function.__defaults__ is not defaults or current_keywords != keywords):
            error = BaseException.__new__(error_type)
            BaseException.__init__(error, "REFUSED: negative_original_code_changed")
            raise error
    def guarded(*args, **kwargs):
        result = None
        try:
            check(); result = function(*args, **kwargs); check(); return result
        except BaseException:
            for value in ((*args[:1], result)):
                if type(value) is globals().get("PreparedPreservationLease"): _PREPARED_CORRUPT.add(value)
                if type(value) is globals().get("ProductionPreparedPreservationLease"): _PRODUCTION_PREPARED_CORRUPT.add(value)
                if type(value) is globals().get("SourceProductionPreparedPreservationLease"): _SOURCE_PREPARED_CORRUPT.add(value)
                if type(value) is globals().get("ProductionNegativeSourceView"): _CORRUPT.add(value)
            raise
    guarded.__name__ = function.__name__
    return guarded


def failure_summary(error):
    if type(error) is not NegativePreservationRefusal:
        for module, name in ((storage, "CountResponseVolumeRefusal"), (transport, "CountTransportRefusal"),
                (accounting, "DurableCountBudgetRefusal")):
            if type(error) is getattr(module, name): return module.failure_summary(error)
        return primitive.failure_summary(error)
    args = BaseException.args.__get__(error, BaseException)
    code = (next((name for name in _CODES if args[0] == "REFUSED: " + name), None)
        if type(args) is tuple and len(args) == 1 and type(args[0]) is str else None)
    return {"category": "local_contract_refusal", "errno_name": None, "contract_code": code}


def authority():
    return {"negative_preservation_only": True, "qualification_reset_authority": False,
        "new_claim_authority": False, "new_START_authority": False, "HTTP_authority": False,
        "credential_authority": False, "retry_authority": False, "budget_release_authority": False,
        "source_admitted": False, "actual_input_execution_admitted": False,
        "ready_for_backtest": False, "outcome_looks": 0, "qc_attempts": 0}


def policy():
    return {"schema": "si-count-negative-custody-v1", "maximum_attempts": MAXIMUM_ATTEMPTS,
        "maximum_leases": MAXIMUM_LEASES, "maximum_body_bytes": MAXIMUM_BODY_BYTES,
        "maximum_metadata_bytes": MAXIMUM_METADATA_BYTES, "root": ROOT_NAME,
        "ordinal_width": 6, "pair_component": PAIR_NAME, "metadata_component": METADATA_NAME,
        "receipt_name": RECEIPT_NAME, "closure_component": CLOSURE_NAME,
        "body_primitive_policy_sha256": hash_payload(primitive.policy()),
        "small_primitive_policy_sha256": hash_payload(immutable.policy()),
        "native_volume_policy_sha256": hash_payload(storage.policy()),
        "operator_policy_sha256": hash_payload(transport.policy()),
        "accounting_policy_sha256": hash_payload(accounting.policy()),
        "control_policy_sha256": hash_payload(controls.policy()),
        "response_policy_sha256": hash_payload(responses.policy()),
        "final_manifest": "one_quarantine_closure_pair_max2MiB_all_reserved_full_pages_original_settlements_no_source_or_process_closure",
        "prior_settlements": "original_account7_retained_privately_compact_counts_sums_ordered_digests_and_original_closureSHA_only",
        "source_catalogue": "fixed_capture_subtree_external_claim_only_metadata_first_unknown_partial_never_read_or_adopted",
        "source_empty_containers": "fixed_capture_starts_received_responses_allowed_before_any_reservation_same_original_directory_checks",
        "source_budget": "all_STARTs_and_full_2MiB_negative_charges_unchanged_no_settlement",
        "operative_budget": "known_B3_fields_unchanged_distinct_original_plan_permanent_negative_allocation_and_global_upper_bounds",
        "issuance": "LIVE_original_op_volume_before_claim_key_independent_dup_RO_mount_FD",
        "failure_validation": "FAILED_original_registries_inmemory_code_native_FD_pins_only_no_source_guard_reset",
        "publication": "fixed_fresh_quarantine_ordinal_once_no_clone_reseal_adoption_namespace_retry",
        "blocker": "strong_original_observation_bytes_and_mount_FD_process_must_stay_alive",
        "authority": authority()}


@_prepared_entry
def prepared_preservation_policy():
    return {"schema": "si-prepared-count-negative-retention-v1",
        "volume_policy_sha256": hash_payload(storage.preparing_policy()),
        "operation_policy_sha256": hash_payload(transport.preparing_policy()),
        "maximum_leases": 1, "budget_accepted": False,
        "issuance": "distinct_PreparedPreservationLease_exact_original_PREPARING_session_operation_volume_once",
        "retention": "one_original_readonly_mount_FD_dup_original_name_root_native_device_and_code_pins_no_rebaseline",
        "after_session_failure": "independent_original_FD_checks_only_no_source_callback_or_original_session_reset",
        "future_linkage": "SAME_original_prepared_objects_and_FD_not_adoption_reopen_reseal_or_anchor_replacement",
        "activation": False, "observation_API": False, "finalization_API": False, "authority": authority()}


@_prepared_entry
def production_prepared_preservation_policy():
    return {"schema": "si-production-prepared-count-negative-retention-v1",
        "volume_policy_sha256": hash_payload(storage.production_preparing_volume_policy()),
        "operation_policy_sha256": hash_payload(transport.production_preparing_policy()),
        "type": "distinct_ProductionPreparedPreservationLease_original12",
        "maximum_leases": 1, "budget_accepted": False,
        "retention": "one_original_RO_mount_FD_dup_exact_original_production_session14_op13_volume10_code_and_physical_pins",
        "after_failure": "independent_original_FD_checks_no_expired_source_or_session_callbacks",
        "future_joint_factory": "separately_registered_NEW_linked_views_over_SAME_open_originals_and_FD_only_no_conversion",
        "closed_or_default_preparation_conversion": False, "source_permission_issuer": False,
        "activation_API": False, "observation_API": False, "finalization_API": False, "authority": authority()}


@_prepared_entry
def production_prepared_preservation_registered():
    require(PRODUCTION_PREPARED_PRESERVATION_POLICY_SHA256 == hash_payload(production_prepared_preservation_policy()),
        "negative_registration_pending")


def _registered():
    require(all(type(value) is int for value in (MAXIMUM_ATTEMPTS, MAXIMUM_LEASES, MAXIMUM_BODY_BYTES, MAXIMUM_METADATA_BYTES))
        and (MAXIMUM_ATTEMPTS, MAXIMUM_LEASES, MAXIMUM_BODY_BYTES, MAXIMUM_METADATA_BYTES) == (528, 133, 2097152, 1024)
        and all(type(value) is str for value in (ROOT_NAME, PAIR_NAME, METADATA_NAME, RECEIPT_NAME, CLOSURE_NAME))
        and (ROOT_NAME, PAIR_NAME, METADATA_NAME, RECEIPT_NAME, CLOSURE_NAME)
            == ("quarantine", "pair", "metadata", "unqualified.receipt.private.json", "closure")
        and PRESERVATION_POLICY_SHA256 == hash_payload(policy()), "negative_registration_pending")


def _code_pins():
    """Original in-memory functions/defaults, never a post-failure disk read."""
    pins = []
    modules = (sys.modules[__name__], primitive, immutable, creator, primitive.cache, storage, transport, accounting,
        accounting.research_budget, accounting.research_budget.negative_exposure, controls, responses)
    for module in modules:
        for name, value in tuple(vars(module).items()):
            owners = [(module, name, value)]
            if type(value) is type and value.__module__ == module.__name__:
                pins.append((module, name, value, "CLASS", None, tuple(vars(value).items())))
                owners.extend((value, key, item) for key, item in tuple(vars(value).items()))
            for owner, key, function in owners:
                if type(function) is property: function = function.fget
                elif type(function) in (staticmethod, classmethod): function = function.__func__
                if type(function) is FunctionType:
                    pins.append((owner, key, function, function.__code__, function.__defaults__,
                        None if function.__kwdefaults__ is None else tuple(function.__kwdefaults__.items())))
    for name, function in tuple(vars(primitive._OwnedOutput).items()):
        if type(function) is staticmethod: function = function.__func__
        if type(function) is FunctionType:
            pins.append((primitive._OwnedOutput, name, function, function.__code__, function.__defaults__,
                None if function.__kwdefaults__ is None else tuple(function.__kwdefaults__.items())))
    for owner, names in ((os, ("open", "close", "read", "write", "fstat", "stat", "mkdir", "fsync", "fchmod", "dup", "getuid", "getgid", "listdir", "lseek")),
            (fcntl, ("fcntl",)), (storage.ctypes, ("CDLL",))):
        for name in names: pins.append((owner, name, getattr(owner, name), None, None, None))
    for owner, names in ((storage, ("_StatFS64",)), (storage.ctypes, ("c_int", "c_uint", "c_void_p", "POINTER",
            "byref", "sizeof", "set_errno", "get_errno"))):
        for name in names: pins.append((owner, name, getattr(owner, name), None, None, None))
    return tuple(pins)


def _check_code(pins):
    for owner, name, function, code, defaults, keywords in pins:
        current = vars(owner).get(name)
        if type(code) is str and code == "CLASS":
            actual = tuple(vars(current).items()) if current is function else ()
            require(current is function and len(actual) == len(keywords)
                and all(key is old_key and value is old_value for (key, value), (old_key, old_value)
                    in zip(actual, keywords)), "negative_original_code_changed")
            continue
        if type(current) is property: current = current.fget
        elif type(current) in (staticmethod, classmethod): current = current.__func__
        current_keywords = None if code is None or function.__kwdefaults__ is None else tuple(function.__kwdefaults__.items())
        keyword_match = current_keywords is keywords if keywords is None else (
            type(current_keywords) is tuple and len(current_keywords) == len(keywords)
            and all(key is old_key and value is old_value for (key, value), (old_key, old_value)
                in zip(current_keywords, keywords)))
        require(current is function and (code is None or (function.__code__ is code
            and function.__defaults__ is defaults and keyword_match)), "negative_original_code_changed")


def _directory(info):
    require(stat.S_ISDIR(info.st_mode) and info.st_uid == os.getuid() and stat.S_IMODE(info.st_mode) == 0o700,
        "negative_owned_directory_changed")
    return info.st_dev, info.st_ino, info.st_uid, stat.S_IMODE(info.st_mode)


def _original_anchor(lease):
    if type(lease) is globals().get("ProductionNegativeSourceView"):return _source_negative_anchor(lease)
    require(_identity_class(OriginalPreservationLease), "negative_lease_changed")
    record = _LEASES.get(lease) if type(lease) is OriginalPreservationLease else None
    require(type(record) is tuple and len(record) == 11 and record[0] is lease, "negative_lease_changed")
    return record


def _identity_class(cls):
    return type(cls) is type and cls.__hash__ is object.__hash__ and cls.__eq__ is object.__eq__


def _lease_record(lease):
    record = _original_anchor(lease)
    require(lease._anchor is lease._identity is record and _STATES.get(lease) is _STATE_PINS.get(lease),
        "negative_lease_changed")
    return record


def _update_state(lease, state):
    require(_STATES.get(lease) is _STATE_PINS.get(lease), "negative_lease_changed")
    _STATES[lease] = _STATE_PINS[lease] = state


def _check_lease(lease):
    anchor = _lease_record(lease)
    try:
        require(lease not in _CORRUPT, "negative_lease_changed")
        checker = next(pin for pin in anchor[6] if pin[0] is sys.modules[__name__] and pin[1] == "_check_code")
        require(checker[2].__code__ is checker[3], "negative_original_code_changed")
        checker[2](anchor[6]); expected=(hash_payload(source_negative_view_policy())
            if type(lease) is globals().get("ProductionNegativeSourceView") else hash_payload(policy()))
        require(expected == anchor[7], "negative_original_code_changed")
        origin, fd = anchor[4], anchor[5]
        require(anchor[1]._anchor is anchor[1]._identity is anchor[2]
            and anchor[3]._anchor is anchor[3]._identity is origin[8], "negative_original_volume_changed")
        require(fcntl.fcntl(fd, fcntl.F_GETFL) & os.O_ACCMODE == os.O_RDONLY, "negative_original_volume_changed")
        for info in (os.fstat(fd), origin[2].lstat()):
            require(_directory(info) == origin[4] and (info.st_dev, info.st_ino, info.st_uid, info.st_gid) == origin[5],
                "negative_original_volume_changed")
        native = storage._native_statfs(fd)
        require(storage._mount_identity(native) == origin[6] and storage._node_pin(origin[6][-1], origin[4][0]) == origin[7],
            "negative_original_volume_changed")
        for path, pin in _ROOTS.get(lease, (None, None, ()))[2]:
            require(_directory(path.lstat()) == pin, "negative_owned_directory_changed")
        return anchor
    except BaseException:
        _CORRUPT.add(lease); raise


class OriginalPreservationLease:
    __slots__ = ("_anchor", "_identity")
    def __init__(self): raise NegativePreservationRefusal("REFUSED: negative_lease_factory_required")
    def __repr__(self): return "<OriginalPreservationLease negative-only; private bytes retained>"


class PreparedPreservationLease:
    """Independent original FD retention; no source or publication interface."""
    __slots__ = ("_anchor", "_identity")
    def __init__(self): raise NegativePreservationRefusal("REFUSED: negative_lease_factory_required")
    def __repr__(self): return "<PreparedPreservationLease independent negative-only FD>"


class ProductionPreparedPreservationLease:
    """Production-born independent retention; all source rights remain false."""
    __slots__ = ("_anchor", "_identity")
    def __init__(self): raise NegativePreservationRefusal("REFUSED: negative_lease_factory_required")
    def __repr__(self): return "<ProductionPreparedPreservationLease source-blocked original FD>"


def _prepared_code_pins():
    from scripts import capture_short_interest_durable_counts as coordinator
    pins = list(_code_pins())
    for name in ("PreparedCountSession", "prepared_session_binding", "prepared_session_boundary", "prepared_session_latch"):
        value = getattr(coordinator, name)
        if type(value) is type:
            pins.append((coordinator, name, value, "CLASS", None, tuple(vars(value).items())))
        else:
            pins.append((coordinator, name, value, value.__code__, value.__defaults__,
                None if value.__kwdefaults__ is None else tuple(value.__kwdefaults__.items())))
    return tuple(pins)


def _production_prepared_code_pins():
    from scripts import capture_short_interest_durable_counts as coordinator
    pins = list(_code_pins())
    for name in ("ProductionPreparedCountSession", "production_prepared_session_binding",
            "production_prepared_session_boundary", "production_prepared_session_latch"):
        value = getattr(coordinator, name)
        if type(value) is type:
            pins.append((coordinator, name, value, "CLASS", None, tuple(vars(value).items())))
        else:
            pins.append((coordinator, name, value, value.__code__, value.__defaults__,
                None if value.__kwdefaults__ is None else tuple(value.__kwdefaults__.items())))
    return tuple(pins)


@_prepared_entry
def production_prepared_preservation_binding(lease, session, operation, volume):
    """Original production12; independent retention even after session failure."""
    anchor = _PRODUCTION_PREPARED_LEASES.get(lease) if type(lease) is ProductionPreparedPreservationLease else None
    try:
        require(_identity_class(ProductionPreparedPreservationLease) and type(anchor) is tuple and len(anchor) == 12
            and anchor[0] is lease and lease._anchor is lease._identity is anchor
            and _PRODUCTION_PREPARED_PINS.get(lease) is anchor and _PRODUCTION_PREPARED_MINTS.get(anchor[11]) is anchor
            and lease not in _PRODUCTION_PREPARED_CORRUPT, "negative_lease_changed")
        require(anchor[1] is session and anchor[3] is operation and anchor[5] is volume
            and session._anchor is session._identity is anchor[2]
            and operation._anchor is operation._identity is anchor[4]
            and volume._anchor is volume._identity is anchor[6][8], "negative_original_volume_changed")
        checker = next(pin for pin in anchor[8] if pin[0] is sys.modules[__name__] and pin[1] == "_check_code")
        require(checker[2].__code__ is checker[3], "negative_original_code_changed"); checker[2](anchor[8])
        require(hash_payload(production_prepared_preservation_policy()) == anchor[9]
            and tuple(authority().items()) == anchor[10], "negative_original_code_changed")
        origin, descriptor = anchor[6], anchor[7]; fd, access, flags = descriptor
        require(type(fd) is int and fcntl.fcntl(fd, fcntl.F_GETFL) == access and access & os.O_ACCMODE == os.O_RDONLY
            and fcntl.fcntl(fd, fcntl.F_GETFD) == flags, "negative_original_volume_changed")
        for info in (os.fstat(fd), origin[2].lstat()):
            require(_directory(info) == origin[4]
                and (info.st_dev, info.st_ino, info.st_uid, info.st_gid) == origin[5], "negative_original_volume_changed")
        native = storage._native_statfs(fd)
        require(storage._mount_identity(native) == origin[6]
            and storage._node_pin(origin[6][-1], origin[4][0]) == origin[7], "negative_original_volume_changed")
        return anchor
    except BaseException:
        if type(lease) is ProductionPreparedPreservationLease: _PRODUCTION_PREPARED_CORRUPT.add(lease)
        raise


@_prepared_entry
def prepare_production_prepared_preservation_lease(session, operation, volume):
    """One genuine production-born independent FD, no budget/source API."""
    from scripts import capture_short_interest_durable_counts as coordinator
    require(PRODUCTION_PREPARED_PRESERVATION_POLICY_SHA256 == hash_payload(production_prepared_preservation_policy()),
        "negative_registration_pending")
    source = coordinator.production_prepared_session_binding(session)
    op = transport.production_preparing_operation_binding(operation)
    require(type(session) is coordinator.ProductionPreparedCountSession and type(operation) is transport.ProductionPreparingCountOperation
        and type(op) is tuple and len(op) == 13 and op[1] is session and op[2] is source
        and type(volume) is storage.ProductionPreparingCountVolume and operation not in _PRODUCTION_PREPARED_USED
        and not _PRODUCTION_PREPARED_LEASES, "negative_lease_spent")
    with op[9]:
        origin = storage.production_prepared_preservation_volume_origin(volume, operation, session)
        require(type(origin) is tuple and len(origin) == 10 and origin[0] is volume and origin[1] is operation,
            "negative_original_volume_changed")
        _PRODUCTION_PREPARED_USED.add(operation); fd = os.dup(origin[3])
        try:
            lease = object.__new__(ProductionPreparedPreservationLease)
            descriptor = fd, fcntl.fcntl(fd, fcntl.F_GETFL), fcntl.fcntl(fd, fcntl.F_GETFD)
            anchor = (lease, session, source, operation, op, volume, origin, descriptor,
                _production_prepared_code_pins(), hash_payload(production_prepared_preservation_policy()), tuple(authority().items()), object())
            lease._anchor = lease._identity = anchor
            _PRODUCTION_PREPARED_LEASES[lease] = _PRODUCTION_PREPARED_PINS[lease] = anchor
            _PRODUCTION_PREPARED_MINTS[anchor[11]] = anchor
            require(storage.production_prepared_preservation_volume_origin(volume, operation, session) is origin,
                "negative_original_volume_changed")
            production_prepared_preservation_binding(lease, session, operation, volume); return lease
        except BaseException:
            if "lease" in locals(): _PRODUCTION_PREPARED_CORRUPT.add(lease)
            try: os.close(fd)
            except OSError: pass
            raise


@_prepared_entry
def prepared_preservation_binding(lease, session, operation, volume):
    """Original12 retention anchor, even after the source-facing session fails.

    No session/operation/volume accessor or expired boundary is called here.
    This validates ONLY the already-issued independent FD and original pins.
    """
    anchor = _PREPARED_LEASES.get(lease) if type(lease) is PreparedPreservationLease else None
    try:
        require(_identity_class(PreparedPreservationLease) and type(anchor) is tuple and len(anchor) == 12
            and anchor[0] is lease and lease._anchor is lease._identity is anchor
            and _PREPARED_PINS.get(lease) is anchor and _PREPARED_MINTS.get(anchor[11]) is anchor
            and lease not in _PREPARED_CORRUPT, "negative_lease_changed")
        require(anchor[1] is session and anchor[3] is operation and anchor[5] is volume
            and session._anchor is session._identity is anchor[2]
            and operation._anchor is operation._identity is anchor[4]
            and volume._anchor is volume._identity is anchor[6][8], "negative_original_volume_changed")
        checker = next(pin for pin in anchor[8] if pin[0] is sys.modules[__name__] and pin[1] == "_check_code")
        require(checker[2].__code__ is checker[3], "negative_original_code_changed")
        checker[2](anchor[8])
        require(hash_payload(prepared_preservation_policy()) == anchor[9]
            and tuple(authority().items()) == anchor[10], "negative_original_code_changed")
        origin, descriptor = anchor[6], anchor[7]
        fd, access, flags = descriptor
        require(type(fd) is int and fcntl.fcntl(fd, fcntl.F_GETFL) == access
            and access & os.O_ACCMODE == os.O_RDONLY and fcntl.fcntl(fd, fcntl.F_GETFD) == flags,
            "negative_original_volume_changed")
        for info in (os.fstat(fd), origin[2].lstat()):
            require(_directory(info) == origin[4]
                and (info.st_dev, info.st_ino, info.st_uid, info.st_gid) == origin[5],
                "negative_original_volume_changed")
        native = storage._native_statfs(fd)
        require(storage._mount_identity(native) == origin[6]
            and storage._node_pin(origin[6][-1], origin[4][0]) == origin[7], "negative_original_volume_changed")
        return anchor
    except BaseException:
        if type(lease) is PreparedPreservationLease: _PREPARED_CORRUPT.add(lease)
        raise


@_prepared_entry
def prepare_prepared_preservation_lease(session, operation, volume):
    """Duplicate one original RO FD before any budget/source capability exists."""
    from scripts import capture_short_interest_durable_counts as coordinator
    require(PREPARED_PRESERVATION_POLICY_SHA256 == hash_payload(prepared_preservation_policy()),
        "negative_registration_pending")
    source = coordinator.prepared_session_binding(session)
    op = transport.preparing_operation_binding(operation)
    require(type(op) is tuple and len(op) == 13 and op[1] is session and op[2] is source
        and type(volume) is storage.PreparingCountVolume and operation not in _PREPARED_USED
        and not _PREPARED_LEASES, "negative_lease_spent")
    with op[9]:
        origin = storage.prepared_preservation_volume_origin(volume, operation, session)
        require(type(origin) is tuple and len(origin) == 10 and origin[0] is volume and origin[1] is operation,
            "negative_original_volume_changed")
        _PREPARED_USED.add(operation)
        fd = os.dup(origin[3])
        try:
            lease = object.__new__(PreparedPreservationLease)
            descriptor = fd, fcntl.fcntl(fd, fcntl.F_GETFL), fcntl.fcntl(fd, fcntl.F_GETFD)
            anchor = (lease, session, source, operation, op, volume, origin, descriptor,
                _prepared_code_pins(), hash_payload(prepared_preservation_policy()), tuple(authority().items()), object())
            lease._anchor = lease._identity = anchor
            _PREPARED_LEASES[lease] = _PREPARED_PINS[lease] = anchor; _PREPARED_MINTS[anchor[11]] = anchor
            require(storage.prepared_preservation_volume_origin(volume, operation, session) is origin,
                "negative_original_volume_changed")
            prepared_preservation_binding(lease, session, operation, volume)
            return lease
        except BaseException:
            if "lease" in locals(): _PREPARED_CORRUPT.add(lease)
            try: os.close(fd)
            except OSError: pass  # Preserve the original preparation failure.
            raise


def _prepare_original_preservation_lease(operation, volume, *, monotonic, sleep):
    _registered()
    require(type(getattr(transport, "unqualified_preservation_blocker", None)) is FunctionType,
        "negative_wire_blocker_pending")
    op = transport.active_operation_binding(operation)
    require(type(volume) is storage.CountResponseVolume and operation not in _USED_OPERATIONS,
        "negative_lease_spent")
    require(len(_LEASES) < MAXIMUM_LEASES, "negative_lease_capacity")
    with op[11]:
        origin = storage.preservation_volume_origin(volume, operation)
        require(type(origin) is tuple and len(origin) == 10 and origin[0] is volume and origin[1] is operation
            and type(origin[9]) is object, "negative_original_volume_changed")
        _USED_OPERATIONS.add(operation)
        fd = os.dup(origin[3])
        try:
            lease = object.__new__(OriginalPreservationLease)
            anchor = lease, operation, op, volume, origin, fd, _code_pins(), hash_payload(policy()), monotonic, sleep, _thread.RLock()
            lease._anchor = lease._identity = anchor; _LEASES[lease] = anchor
            _AUTHORITY_PINS[lease] = tuple(authority().items())
            _STATES[lease] = _STATE_PINS[lease] = (), (), ()  # original observations, durable records, blockers
            # This original dictionary is populated by Main's OWN directory
            # factory later. No failed SourceLease/Git callback is needed.
            from scripts import capture_short_interest_durable_counts as coordinator
            source = (anchor, coordinator, coordinator._DIRECTORIES, accounting._BUDGETS,
                accounting._TICKETS, controls._CAPS, controls._ISSUED, controls._CHOICES,
                responses._PAIRS, responses._PAIR_ISSUED, responses._FILE_ISSUED,
                responses._CHOICES, responses._BINDINGS, operation._anchor[1]._anchor)
            _SOURCES[lease] = _SOURCE_PINS[lease] = source
            require(storage.preservation_volume_origin(volume, operation) is origin, "negative_original_volume_changed")
            _check_lease(lease)
            return lease
        except BaseException:
            # No claims/keys/observations exist at this LIVE setup boundary.
            # Every returned lease instead retains its original FD permanently.
            os.close(fd); raise


def prepare_original_preservation_lease(operation, volume):
    return _prepare_original_preservation_lease(operation, volume, monotonic=time.monotonic, sleep=time.sleep)


def _failed_observation(lease, observation):
    anchor = _lease_record(lease); operation, op = anchor[1:3]
    record = transport._OPERATIONS.get(operation)
    require(type(record) is tuple and len(record) == 2 and record[0] is op
        and operation._anchor is operation._identity is op and operation in transport._FAILED,
        "negative_failed_operation_required")
    observed = transport.drained_http_observation_binding(observation)
    require(type(observed) is tuple and len(observed) == 16 and observed[1] is operation,
        "negative_observation_required")
    ticket = observed[2]; original = accounting._TICKETS.get(ticket) if type(ticket) is accounting.CountAttemptTicket else None
    require(type(original) is tuple and len(original) == 14 and original[0] is ticket
        and ticket._anchor is ticket._identity is original and original[1] is op[1] and original[2] is op[2]
        and original[3] == op[4] and original[12] is op[3] and original[11] == MAXIMUM_BODY_BYTES
        and type(original[4]) is int and 1 <= original[4] <= 70013
        and any(item is ticket for item in record[1][1]) and observed[5] == original[8], "negative_ticket_changed")
    return observed, original


def _new_directory(lease, parent_fd, parent, name):
    anchor = _check_lease(lease)
    expected = anchor[4][4] if parent == anchor[4][2] else dict(_ROOTS.get(lease, (None, None, ()))[2]).get(parent)
    require(expected is not None and fcntl.fcntl(parent_fd, fcntl.F_GETFL) & os.O_ACCMODE == os.O_RDONLY
        and _directory(os.fstat(parent_fd)) == _directory(parent.lstat()) == expected,
        "negative_owned_directory_changed")
    os.mkdir(name, mode=0o700, dir_fd=parent_fd)
    fd = os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent_fd)
    try:
        os.fchmod(fd, 0o700); pin = _directory(os.fstat(fd)); path = parent / name
        require(_directory(path.lstat()) == pin and _directory(os.fstat(parent_fd)) == expected,
            "negative_owned_directory_changed")
        return fd, path, pin
    except BaseException: os.close(fd); raise


def _publication_directory(lease, ordinal, has_body):
    anchor = _check_lease(lease); mount = anchor[4][2]
    if lease not in _ROOTS:
        fd, path, pin = _new_directory(lease, anchor[5], mount, ROOT_NAME)
        _ROOTS[lease] = fd, path, ((path, pin),)
    qfd, root, pins = _ROOTS[lease]
    parent_fd, parent, pin = _new_directory(lease, qfd, root, f"{ordinal:06d}")
    _ROOTS[lease] = qfd, root, (*pins, (parent, pin))
    try:
        fd, path, child_pin = _new_directory(lease, parent_fd, parent, PAIR_NAME if has_body else METADATA_NAME)
        os.close(fd)
        _ROOTS[lease] = qfd, root, (*pins, (parent, pin), (path, child_pin))
        return path
    finally: os.close(parent_fd)


def _no_body_receipt(observed, original):
    raw = observed[10]
    encoded = canonical_json({"schema": "si-negative-count-receipt-v1", "observation_sha256": observed[14],
        "request_sha256": observed[5], "START_sha256": observed[6], "reservation_sha256": original[9],
        "operator_protocol_sha256": observed[7], "ordinal": original[4], "http_status": observed[9],
        "body_state": "unobserved" if raw is None else "observed_empty", "negative_full_page_charge_unchanged": MAXIMUM_BODY_BYTES,
        "source_admitted": False, "budget_release_authority": False}).encode()
    require(0 < len(encoded) <= MAXIMUM_METADATA_BYTES, "negative_metadata_bound")
    return encoded


def _audit_files(lease, files):
    _check_lease(lease)
    for path, expected, raw in files:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        try:
            require(fcntl.fcntl(fd, fcntl.F_GETFL) & os.O_ACCMODE == os.O_RDONLY
                and immutable._stamp(os.fstat(fd)) == immutable._stamp(path.lstat()) == expected,
                "negative_file_changed")
            # The original SMALL metadata reader is permanently capped1024.
            # This fixed private-file reader separately audits up to2MiB.
            require(type(raw) is bytes and 0 < len(raw) <= MAXIMUM_BODY_BYTES, "negative_file_changed")
            os.lseek(fd, 0, os.SEEK_SET); offset = 0
            while offset < len(raw):
                require(immutable._stamp(os.fstat(fd)) == immutable._stamp(path.lstat()) == expected,
                    "negative_file_changed")
                part = os.read(fd, min(65536, len(raw) - offset))
                require(type(part) is bytes and bool(part) and part == raw[offset:offset + len(part)], "negative_file_changed")
                offset += len(part)
            require(offset == len(raw) and os.read(fd, 1) == b"", "negative_file_changed")
            require(immutable._stamp(os.fstat(fd)) == immutable._stamp(path.lstat()) == expected,
                "negative_file_changed")
        finally: os.close(fd)
        require(immutable._stamp(path.lstat()) == expected, "negative_file_changed")
    require(tuple(sorted(os.listdir(files[0][0].parent))) == tuple(sorted(path.name for path, unused, raw in files)),
        "negative_membership_changed")
    _check_lease(lease)


def preserve_failed_observation(lease, observation):
    """One quarantine attempt. Every failure returns a non-exiting blocker.

    The caller MUST inspect requires_process_hold. The global strong hold is
    deliberate; neither raw/opaque references nor the lease FD are released.
    """
    anchor = _original_anchor(lease)
    with anchor[10]:
        retained = _HOLDS.get(lease, ())
        opaque = transport._DRAINED.get(observation) if type(observation) is transport.UnqualifiedHttpObservation else None
        if type(opaque) is tuple and len(opaque) == 16 and opaque[0] is observation and opaque[1] is anchor[1]:
            if not any(item is observation for item in retained) and len(retained) < MAXIMUM_ATTEMPTS:
                _HOLDS[lease] = (*retained, observation)
        try:
            _check_lease(lease)  # Authenticate frozen functions BEFORE invoking any negative issuer callback.
            observed, original = _failed_observation(lease, observation)
            key = lease, original[0]
            require(key not in _ATTEMPTED, "negative_attempt_spent")
            require(sum(item[0] is lease for item in _ATTEMPTED) < MAXIMUM_ATTEMPTS, "negative_attempt_capacity")
            _ATTEMPTED.add(key)
            blocker = getattr(transport, "unqualified_preservation_blocker", None)
            require(type(blocker) is FunctionType, "negative_wire_blocker_pending")
            require(blocker(observation) is None, "negative_wire_partial_unproven")
            _check_lease(lease); raw = observed[10]
            require(raw is None or (type(raw) is bytes and len(raw) <= MAXIMUM_BODY_BYTES), "negative_body_limit")
            path = _publication_directory(lease, original[4], bool(raw)); files = []
            with primitive._OwnedOutput(path, lambda: _check_lease(lease)) as owned:
                if raw:
                    binding = primitive.freeze_body_receipt_binding(request_sha256=observed[5], attempt_sha256=observed[14],
                        reservation_sha256=original[9], protocol_sha256=anchor[7])
                    with primitive.prepare_owned_body_receipt(owned, raw, binding=binding, boundary=lambda: _check_lease(lease),
                            monotonic=anchor[8], sleep=anchor[9]) as cap: cap.check()
                    cap.closed_summary()
                    for file_cap in cap._anchor[3]:
                        origin = primitive._file_anchor(file_cap)
                        files.append((path / origin[3], primitive._CHOICES[file_cap], origin[4]))
                else:
                    metadata = _no_body_receipt(observed, original)
                    with immutable.prepare_owned_immutable_metadata(owned, RECEIPT_NAME, metadata, parent=False,
                            boundary=lambda: _check_lease(lease), monotonic=anchor[8], sleep=anchor[9]) as cap:
                        cap.seal_once(); cap.check()
                    issued = immutable._ISSUED[id(cap)]
                    require(issued[0] is cap and issued[1] is cap._anchor, "negative_file_changed")
                    files.append((path / RECEIPT_NAME, issued[3], metadata))
            _audit_files(lease, tuple(files))
            record = observation, original[0], cap, tuple(files)
            _STORED[key] = record
            old = _STATES[lease]; _update_state(lease, (_HOLDS.get(lease, ()), (*old[1], record), old[2]))
            return preservation_binding(lease)
        except BaseException as error:
            _BLOCKED.add(lease)
            old = _STATE_PINS[lease]
            failure = failure_summary(error)
            blockers = old[2] if failure in old[2] else (*old[2], failure)
            _STATES[lease] = _STATE_PINS[lease] = _HOLDS.get(lease, ()), old[1], blockers
            return _report(lease)


def preservation_binding(lease):
    anchor = _original_anchor(lease)
    with anchor[10]:
        try:
            _check_lease(lease)
            for record in _STATES[lease][1]: _audit_files(lease, record[3])
            if lease in _FINAL_ISSUED: _audit_final(lease)
        except BaseException as error:
            _BLOCKED.add(lease); old = _STATE_PINS[lease]
            failure = failure_summary(error)
            blockers = old[2] if failure in old[2] else (*old[2], failure)
            _STATES[lease] = _STATE_PINS[lease] = old[0], old[1], blockers
        return _report(lease)


def _source_record(lease):
    anchor = _check_lease(lease); source = _SOURCES.get(lease)
    require(type(source) is tuple and len(source) == 14 and source is _SOURCE_PINS.get(lease)
        and source[0] is anchor and source[2] is source[1]._DIRECTORIES
        and source[3] is accounting._BUDGETS and source[4] is accounting._TICKETS
        and source[5] is controls._CAPS and source[6] is controls._ISSUED and source[7] is controls._CHOICES
        and source[8] is responses._PAIRS and source[9] is responses._PAIR_ISSUED
        and source[10] is responses._FILE_ISSUED and source[11] is responses._CHOICES
        and source[12] is responses._BINDINGS, "negative_source_registry_changed")
    operation, op = anchor[1:3]; current = transport._OPERATIONS.get(operation)
    require(type(current) is tuple and len(current) == 2 and current[0] is op
        and operation._anchor is operation._identity is op and operation in transport._FAILED
        and type(current[1]) is tuple and len(current[1]) == 6, "negative_failed_operation_required")
    return anchor, source, current[1]


def _negative_accounting(lease):
    anchor, source, state = _source_record(lease); op = anchor[2]; budget = op[1]
    # This pure original journal survives FAILED and expired chunk readers.
    with source[13][4]:
        settled = accounting.settled_chunk_accounting(budget)
        original = source[3].get(budget)
        require(type(original) is tuple and len(original) == 3 and original[0] is budget
            and original[1] is source[13] is budget._anchor is budget._identity
            and original[2] is budget._state and settled[0] is budget and settled[1] is op[3]
            and settled[2] is op[2], "negative_source_registry_changed")
        budget_state = original[2]; tickets = budget_state[2]
        profile = op[2].budget_profile()
        exposed = (accounting.research_budget.negative_exposure.exposure_binding(op[2]._parts[8])
            if len(op[2]._parts) == 9 else None)
        slots = len(exposed[3]) if exposed is not None else 0
        require(profile["permanent_unknown_START_upper_debits"] == slots
            and profile["permanent_unknown_byte_debits"] == slots * MAXIMUM_BODY_BYTES
            and profile["negative_exposure_sha256"] == (exposed[8] if exposed is not None else None),
            "negative_ticket_changed")
        require(type(tickets) is tuple and len(tickets) <= min(MAXIMUM_ATTEMPTS,
            len(op[2].chunk_positions(op[4])) + op[2].chunk_extra_limit(op[4]))
            and type(budget_state[0]) is int and budget_state[0] == op[4], "negative_ticket_changed")
        parts = []
        for ticket in tickets:
            value = source[4].get(ticket) if type(ticket) is accounting.CountAttemptTicket else None
            require(type(value) is tuple and len(value) == 14 and value[0] is ticket
                and ticket._anchor is ticket._identity is value and value[1] is budget
                and value[2] is op[2] and value[3] == op[4] and value[12] is op[3]
                and type(value[4]) is int and 1 <= value[4] <= profile["maximum_new_STARTs"]
                and value[11] == MAXIMUM_BODY_BYTES, "negative_ticket_changed")
            parts.append(value)
        require(len({value[4] for value in parts}) == len(parts), "negative_ticket_changed")
        require(profile["initial_START_upper_bound"] + len(budget_state[1]) <= profile["maximum_cumulative_STARTs"]
            and profile["initial_byte_upper_bound"] + budget_state[4] + len(tickets) * MAXIMUM_BODY_BYTES
                <= profile["maximum_cumulative_bytes"], "negative_ticket_changed")
        return settled, budget_state, tuple(parts)


def _catalogue(parts):
    """Build the finite admissible set BEFORE examining any source file."""
    files = {"claim/claim.spent.json"}
    for role, name in (("inventory", "inventory.private.json"), ("provisional", "provisional.json"),
            ("closed", "closed.json"), ("manifest", "manifest.private.json")):
        files.add("capture/final_" + role + "/" + name)
    for value in parts:
        ordinal = format(value[4], "06d")
        files.update((f"capture/starts/{ordinal}/START.spent.json",
            f"capture/received/{ordinal}/received.private.json",
            f"capture/responses/{ordinal}/response.raw",
            f"capture/responses/{ordinal}/response.receipt.private.json"))
    # Main creates these three containers before the claim or any reservation.
    # Their admissibility cannot depend on a per-ticket filename; all original
    # directory pins, protection and exact-membership audits still apply.
    directories = {"capture", "claim", "capture/starts", "capture/received", "capture/responses"}
    for name in files:
        parent = Path(name).parent
        while parent != Path("."):
            directories.add(parent.as_posix()); parent = parent.parent
    return tuple(sorted(files)), frozenset(directories)


def _scan_source(lease, parts):
    anchor, source, unused = _source_record(lease); mount = anchor[4][2]
    files, directories = _catalogue(parts); allowed = frozenset(files)
    original_pins = source[2].get(anchor[1], ())
    require(type(original_pins) is tuple, "negative_source_registry_changed")
    pins = {}
    for row in original_pins:
        require(type(row) is tuple and len(row) == 2 and type(row[0]) is type(mount), "negative_source_registry_changed")
        relative = row[0].relative_to(mount).as_posix()
        require(relative in directories and relative not in pins, "negative_source_catalogue_changed")
        pins[relative] = row[1]
    found_files, found_dirs = {}, {}
    def walk(parent_fd, name, relative):
        info = os.stat(name, dir_fd=parent_fd, follow_symlinks=False)
        require(relative in directories, "negative_source_catalogue_changed")
        pin = _directory(info)
        require(relative not in pins or pin == pins[relative], "negative_source_member_changed")
        fd = os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent_fd)
        try:
            require(_directory(os.fstat(fd)) == pin, "negative_source_member_changed")
            names = tuple(sorted(os.listdir(fd)))
            found_dirs[relative] = pin, "ORIGINAL_DIRECTORY_PIN" if relative in pins else "UNKNOWN_PARTIAL_DIRECTORY"
            for child in names:
                rel = relative + "/" + child
                # No raw read occurs in this pass, including known filenames.
                require(rel in allowed or rel in directories, "negative_source_catalogue_changed")
                item = os.stat(child, dir_fd=fd, follow_symlinks=False)
                if rel in directories:
                    walk(fd, child, rel)
                else:
                    require(stat.S_ISREG(item.st_mode) and item.st_uid == os.getuid()
                        and stat.S_IMODE(item.st_mode) == 0o600 and item.st_nlink == 1,
                        "negative_source_member_changed")
                    found_files[rel] = immutable._stamp(item)
            require(tuple(sorted(os.listdir(fd))) == names and _directory(os.fstat(fd)) == pin
                and _directory(os.stat(name, dir_fd=parent_fd, follow_symlinks=False)) == pin,
                "negative_source_member_changed")
        finally: os.close(fd)
    for name in ("capture", "claim"):
        try: os.stat(name, dir_fd=anchor[5], follow_symlinks=False)
        except FileNotFoundError: continue
        walk(anchor[5], name, name)
    return files, tuple(sorted(found_files.items())), tuple(sorted(found_dirs.items()))


def _closed_source_files(lease, parts):
    """Only original CLOSED issuer records, never failed public callbacks."""
    anchor, source, unused = _source_record(lease); operation = anchor[1]; mount = anchor[4][2]
    catalogue = frozenset(_catalogue(parts)[0]); known = {}
    def add(origin, seal):
        require(type(origin) is tuple and len(origin) == 15 and type(seal) is tuple and len(seal) == 9
            and origin[0]._anchor is origin[1] and type(origin[4]) is bytes
            and 0 < len(origin[4]) <= MAXIMUM_BODY_BYTES and hash_bytes(origin[4]) == origin[5]
            and all(type(value) is int for value in seal) and seal[:5] == origin[8][:5]
            and seal[2:6] == (os.getuid(), 0o600, 1, len(origin[4]))
            and seal[8] == origin[10] and seal[8] in (2, 66),
            "negative_source_member_changed")
        path = origin[1][0] / origin[3]; relative = path.relative_to(mount).as_posix()
        require(relative in catalogue and relative not in known, "negative_source_catalogue_changed")
        known[relative] = path, seal, origin[4]
    for cap, original in tuple(source[5].items()):
        if type(original) is not tuple or len(original) != 9 or original[1] is not operation: continue
        require(type(cap) in (controls.CountClaim, controls.CountStart, controls.CountReceived, controls.CountFinalControl)
            and cap._anchor is cap._identity is original[0], "negative_source_registry_changed")
        if source[6].get(cap) is original:
            add(original[0], source[7].get(cap))
    for cap, saved in tuple(source[8].items()):
        if type(saved) is not tuple or len(saved) != 2: continue
        origin = saved[0]
        if type(origin) is not tuple or len(origin) != 8: continue
        binding = source[12].get(origin[2])
        if type(binding) is not tuple or len(binding) != 9 or binding[3] is not anchor[2]: continue
        require(type(cap) is responses.CountResponseCustody and cap._anchor is cap._identity is origin
            and origin[2]._parts is origin[2]._identity is binding, "negative_source_registry_changed")
        issued = source[9].get(cap)
        if issued is None: continue
        require(type(issued) is tuple and issued[0] is origin and type(origin[3]) is tuple and len(origin[3]) == 2,
            "negative_source_registry_changed")
        for file_cap in origin[3]:
            file_issued = source[10].get(file_cap)
            require(type(file_cap) is responses.CountResponseFileCustody and type(file_issued) is tuple
                and len(file_issued) == 2 and file_issued[0] is file_cap._anchor is file_cap._identity
                and file_issued[1] is source[11].get(file_cap), "negative_source_registry_changed")
            add(file_issued[0], file_issued[1])
    return known


def _source_snapshot(lease, parts):
    before = _scan_source(lease, parts); known = _closed_source_files(lease, parts)
    observed = dict(before[1]); rows = []
    for relative in before[0]:
        if relative in known:
            path, seal, raw = known[relative]
            require(observed.get(relative) == seal, "negative_source_member_changed")
            # The catalogue pass completed before ANY file bytes are read.
            siblings = tuple(value for name, value in known.items() if value[0].parent == path.parent)
            _audit_files(lease, siblings)
            rows.append({"name": relative, "state": "ORIGINAL_CLOSED_SEAL_AUDITED",
                "bytes": len(raw), "sha256": hash_bytes(raw)})
        elif relative in observed:
            rows.append({"name": relative, "state": "UNKNOWN_UNSEALED_OR_PARTIAL",
                "observed_bytes": observed[relative][5], "charge_release_authority": False})
        else: rows.append({"name": relative, "state": "ABSENT_NOT_A_START_REFUND"})
    require(_scan_source(lease, parts) == before, "negative_source_member_changed")
    return before, tuple(rows)


def _final_directory(lease):
    anchor = _check_lease(lease)
    if lease not in _ROOTS:
        fd, path, pin = _new_directory(lease, anchor[5], anchor[4][2], ROOT_NAME)
        _ROOTS[lease] = fd, path, ((path, pin),)
    qfd, root, pins = _ROOTS[lease]
    fd, path, pin = _new_directory(lease, qfd, root, CLOSURE_NAME)
    _ROOTS[lease] = qfd, root, (*pins, (path, pin))
    os.close(fd); return path


def _quarantine_membership(lease):
    if lease not in _ROOTS: return
    unused_fd, root, pins = _ROOTS[lease]; paths = {path for path, unused in pins}
    for path in paths:
        expected_dirs = {child.name for child in paths if child.parent == path}
        expected_files = set()
        for record in _STATES[lease][1]:
            expected_files.update(item[0].name for item in record[3] if item[0].parent == path)
        if path == root / CLOSURE_NAME and lease in _FINAL_ISSUED:
            expected_files.update(item[0].name for item in _FINAL_ISSUED[lease][6])
        require(set(os.listdir(path)) == expected_dirs | expected_files, "negative_membership_changed")


def _audit_final(lease):
    anchor = _check_lease(lease); issued = _FINAL_ISSUED.get(lease)
    require(type(issued) is tuple and len(issued) == 8 and issued is _FINAL_PINS.get(lease)
        and issued[0] is anchor and lease in _FINAL_ATTEMPTED, "negative_final_manifest_changed")
    require(type(issued[7]) is object and _FINAL_MINTS.get(issued[7]) is issued,
        "negative_final_manifest_changed")
    pair = issued[4]; pair_origin = primitive._PAIRS.get(pair)
    pair_issue = primitive._PAIR_ISSUED.get(pair)
    require(type(pair) is primitive.BodyReceiptCustody and type(pair_origin) is tuple
        and type(pair_issue) is tuple and pair_issue[0] is pair_origin[0]
        is pair._anchor is pair._identity and pair._anchor[3][0]._anchor[4] is issued[5],
        "negative_final_manifest_changed")
    settled, state, parts = _negative_accounting(lease)
    require(settled is issued[1] and state is issued[2] and _source_snapshot(lease, parts) == issued[3],
        "negative_final_manifest_changed")
    _audit_files(lease, issued[6]); _quarantine_membership(lease)


def _settlement_rows(settled):
    """Bounded private projection; these hashes can grant no accounting.

    The full ORIGINAL account7 tuple remains in the issued marker's private
    witness. Re-authentication must reconstruct the original per-chunk roots;
    this compact JSON is never a replacement witness or a release grant.
    """
    return [{"chunk": account[2], "START_reservations": len(account[3]),
        "charged_bytes": sum(account[4]), "terminal_transport_covered_count": len(account[5]),
        "ordered_reservation_roster_sha256": hash_payload(tuple(accounting._TICKETS[ticket][9] for ticket in account[3])),
        "ordered_charges_sha256": hash_payload(account[4]), "covered_positions_sha256": hash_payload(account[5]),
        "original_closure_sha256": account[6]} for account in settled[3]]


def finalize_failed_chunk(lease):
    """Seal ONE dominating negative manifest; this closes no source/process.

    A not-yet-drained wire roster is a transient hold, not a spent namespace.
    Every publication/contract failure is permanent and retains original RAM
    and independent FDs. Only the original issued fact permits exit2.
    """
    anchor = _original_anchor(lease)
    with anchor[10], anchor[2][11]:
        try:
            _check_lease(lease); unused, unused_source, operation_state = _source_record(lease)
            if _report(lease)["pending_already_started_attempts"] or operation_state[2]: return _report(lease)
            require(lease not in _BLOCKED, "negative_process_hold_required")
            require(lease not in _FINAL_ATTEMPTED, "negative_final_spent")
            _FINAL_ATTEMPTED.add(lease)
            settled, state, parts = _negative_accounting(lease)
            source_snapshot = _source_snapshot(lease, parts)
            for record in _STATES[lease][1]: _audit_files(lease, record[3])
            _quarantine_membership(lease)
            op = anchor[2]
            journal = _settlement_rows(settled)
            profile = op[2].budget_profile()
            payload = {"schema": "si-failed-count-chunk-preservation-manifest-v1",
                "status": "preservation_manifest_sealed_only", "source_contexts_closed": False,
                "process_closed": False, "chunk": op[4], "operator_protocol_sha256": op[5],
                "registration_sha256": op[6], "runtime_HEAD": op[8], "matching_remote": op[9],
                "plan_sha256": op[10], "preservation_policy_sha256": anchor[7],
                "historical_START_debits": accounting.research_budget.PRIOR_STARTS,
                "historical_charged_bytes": accounting.research_budget.PRIOR_CHARGED_BYTES,
                "permanent_unknown_START_upper_debits": profile["permanent_unknown_START_upper_debits"],
                "permanent_unknown_byte_debits": profile["permanent_unknown_byte_debits"],
                "negative_exposure_sha256": profile["negative_exposure_sha256"],
                "operative_initial_START_upper_bound": profile["initial_START_upper_bound"],
                "operative_initial_byte_upper_bound": profile["initial_byte_upper_bound"],
                "operative_cumulative_START_upper_bound": profile["initial_START_upper_bound"] + len(state[1]),
                "operative_cumulative_byte_upper_bound": profile["initial_byte_upper_bound"] + state[4]
                    + len(parts) * MAXIMUM_BODY_BYTES,
                "original_irreversible_settlements": journal,
                "all_current_reserved_tickets": [{"ordinal": value[4], "position": value[5],
                    "lifetime_try": value[7], "request_sha256": value[8], "reservation_sha256": value[9],
                    "negative_full_page_charge_unchanged": MAXIMUM_BODY_BYTES} for value in parts],
                "current_full_page_reservations": len(parts) * MAXIMUM_BODY_BYTES,
                "source_members": list(source_snapshot[1]),
                "negative_observation_sha256s": [transport._DRAINED[record[0]][14] for record in _STATES[lease][1]],
                "positive_intent_has_no_authority": True, "authority": authority()}
            raw = canonical_json(payload).encode()
            require(0 < len(raw) <= MAXIMUM_BODY_BYTES, "negative_metadata_bound")
            path = _final_directory(lease)
            binding = primitive.freeze_body_receipt_binding(request_sha256=hash_payload({"negative_chunk": op[4], "plan": op[10]}),
                attempt_sha256=hash_payload(payload), reservation_sha256=hash_payload({"full_page_bytes": len(parts) * MAXIMUM_BODY_BYTES}),
                protocol_sha256=anchor[7])
            with primitive._OwnedOutput(path, lambda: _check_lease(lease)) as owned:
                with primitive.prepare_owned_body_receipt(owned, raw, binding=binding, boundary=lambda: _check_lease(lease),
                        monotonic=anchor[8], sleep=anchor[9]) as cap: cap.check()
                cap.closed_summary()
                files = tuple((path / primitive._file_anchor(file_cap)[3], primitive._CHOICES[file_cap],
                    primitive._file_anchor(file_cap)[4]) for file_cap in cap._anchor[3])
            _audit_files(lease, files)
            final_account = _negative_accounting(lease)
            require(final_account[0] is settled and final_account[1] is state
                and _source_snapshot(lease, parts) == source_snapshot, "negative_final_manifest_changed")
            # Independent original issued identity, never a caller completion
            # flag/raw payload or a mutable lease phase.
            issued = anchor, settled, state, source_snapshot, cap, raw, files, object()
            _FINAL_ISSUED[lease] = _FINAL_PINS[lease] = issued
            _FINAL_MINTS[issued[7]] = issued
            _audit_final(lease)
            return _report(lease)
        except BaseException as error:
            _BLOCKED.add(lease); old = _STATE_PINS[lease]; failure = failure_summary(error)
            blockers = old[2] if failure in old[2] else (*old[2], failure)
            _STATES[lease] = _STATE_PINS[lease] = old[0], old[1], blockers
            return _report(lease)


def _report(lease):
    state = _STATE_PINS[lease]; blocked = lease in _BLOCKED
    anchor = _original_anchor(lease)
    operation_identity = _identity_class(transport.CountCaptureOperation)
    operation = transport._OPERATIONS.get(anchor[1]) if operation_identity else None
    good_operation = (type(operation) is tuple and len(operation) == 2 and operation[0] is anchor[2]
        and type(operation[1]) is tuple and len(operation[1]) == 6 and type(operation[1][1]) is tuple)
    # Inflight bookkeeping can drain before its final observation is appended.
    # The ORIGINAL accepted-dispatch roster never removes that ticket, so it
    # remains pending until its exact negative bytes/metadata are persisted.
    dispatched = operation[1][1] if good_operation else ()
    stored_tickets = tuple(record[1] for record in state[1])
    pending = sum(not any(ticket is stored for stored in stored_tickets) for ticket in dispatched)
    if not good_operation:
        _BLOCKED.add(lease); blocked = True
    original_fstat = next(function for owner, name, function, unused_code, unused_defaults, unused_kw in anchor[6]
        if owner is os and name == "fstat")
    try:
        info = original_fstat(anchor[5])
        fd_open = (info.st_dev, info.st_ino, info.st_uid, stat.S_IMODE(info.st_mode)) == anchor[4][4]
    except OSError: fd_open = False
    final = lease in _FINAL_ISSUED and _FINAL_ISSUED.get(lease) is _FINAL_PINS.get(lease) and not blocked
    return {"schema": "si-negative-preservation-observation-v1",
        "status": "blocked_private_bytes_and_FDs_must_remain_alive" if blocked else
            "negative_quarantine_incomplete_process_must_remain_alive" if pending or not final else "preservation_manifest_sealed_only",
        "requires_process_hold": blocked or bool(pending) or not final, "pending_already_started_attempts": pending,
        "final_negative_manifest_issued": final,
        "retained_opaque_observations": len(_HOLDS.get(lease, ())),
        "originally_closed_negative_attempts": len(state[1]), "verified_durable_negative_attempts": 0 if blocked else len(state[1]),
        "blockers": [dict(item) for item in state[2]],
        "original_mount_FD_retained": fd_open, "original_operation_failed": operation_identity and anchor[1] in transport._FAILED,
        # Even a detected authority-function substitution cannot make a
        # BLOCKED public report echo changed authority flags.
        "budget_changes_performed": False, "authority": dict(_AUTHORITY_PINS[lease])}



class SourceProductionPreparedPreservationLease:
    """SOURCE-born zero-rights retention of ONE original independent RO FD."""
    __slots__=("_anchor","_identity")
    def __init__(self):raise NegativePreservationRefusal("REFUSED: negative_lease_factory_required")


class ProductionNegativeSourceView:
    """NEW publication/retention view over the SAME original independent FD."""
    __slots__=("_anchor","_identity")
    def __init__(self):raise NegativePreservationRefusal("REFUSED: negative_lease_factory_required")


@_prepared_entry
def source_production_prepared_preservation_policy():
    return {"schema":"si-source-production-prepared-negative-policy-v1",
        "volume_birth_policy_sha256":hash_payload(storage.source_production_volume_policy()),
        "preparing_operation_policy_sha256":hash_payload(transport.source_production_preparing_policy()),
        "type":"distinct_SourceProductionPreparedPreservationLease_original12_zero_rights",
        "maximum_leases":1,"FD":"one_original_independent_ROdup_at_birth_only_never_replaced",
        "after_failure":"independent_original_physical_code_name_protection_checks_no_live_callback",
        "source_permission_issuer":False,"budget_accepted":False,"authority":authority()}


@_prepared_entry
def source_negative_view_policy():
    return {"schema":"si-production-negative-source-view-policy-v1",
        "birth_policy_sha256":hash_payload(source_production_prepared_preservation_policy()),
        "original_preservation_algorithm_sha256":hash_payload(policy()),
        "scope":"one_original_chunk001_new_SourcePermission_operation_budget_ticket_lineage",
        "FD":"borrow_exact_original_prepared_negativeFD_no_dup_reopen_adoption_reseal",
        "negative":"original_fullpage_debits_privatebytes_immutable_flags_and_original_final_manifest_unchanged",
        "terminal":"independent_retention_survives_failed_live_source_no_new_dispatch_or_budget_credit",
        "authority":authority()}


@_prepared_entry
def source_production_prepared_preservation_registered():
    require(SOURCE_PRODUCTION_PREPARED_PRESERVATION_POLICY_SHA256 == hash_payload(source_production_prepared_preservation_policy())
        and SOURCE_NEGATIVE_VIEW_POLICY_SHA256 == hash_payload(source_negative_view_policy()),"negative_registration_pending")


def _source_prepared_code_pins():
    from scripts import capture_short_interest_durable_counts as coordinator
    pins=list(_code_pins())
    for name in ("SourceProductionPreparedCountSession","source_production_prepared_session_binding",
            "source_production_prepared_session_boundary","source_production_prepared_session_latch"):
        value=getattr(coordinator,name)
        if type(value) is type:pins.append((coordinator,name,value,"CLASS",None,tuple(vars(value).items())))
        else:pins.append((coordinator,name,value,value.__code__,value.__defaults__,
            None if value.__kwdefaults__ is None else tuple(value.__kwdefaults__.items())))
    return tuple(pins)


@_prepared_entry
def source_production_prepared_preservation_binding(lease,session,operation,volume):
    anchor=_SOURCE_PREPARED_LEASES.get(lease) if type(lease) is SourceProductionPreparedPreservationLease else None
    try:
        require(type(anchor) is tuple and len(anchor)==12 and anchor[0] is lease
            and lease._anchor is lease._identity is anchor and _SOURCE_PREPARED_PINS.get(lease) is anchor
            and _SOURCE_PREPARED_MINTS.get(anchor[11]) is anchor and lease not in _SOURCE_PREPARED_CORRUPT,
            "negative_lease_changed")
        require(anchor[1] is session and anchor[3] is operation and anchor[5] is volume
            and session._anchor is session._identity is anchor[2] and operation._anchor is operation._identity is anchor[4]
            and volume._anchor is volume._identity is anchor[6][8],"negative_original_volume_changed")
        checker=next(pin for pin in anchor[8] if pin[0] is sys.modules[__name__] and pin[1]=="_check_code")
        require(checker[2].__code__ is checker[3],"negative_original_code_changed");checker[2](anchor[8])
        require(anchor[9]==hash_payload(source_production_prepared_preservation_policy())
            and anchor[10]==tuple(authority().items()),"negative_original_code_changed")
        origin,descriptor=anchor[6:8];fd,access,flags=descriptor
        require(fcntl.fcntl(fd,fcntl.F_GETFL)==access and access&os.O_ACCMODE==os.O_RDONLY
            and fcntl.fcntl(fd,fcntl.F_GETFD)==flags,"negative_original_volume_changed")
        for info in (os.fstat(fd),origin[2].lstat()):
            require(_directory(info)==origin[4] and (info.st_dev,info.st_ino,info.st_uid,info.st_gid)==origin[5],
                "negative_original_volume_changed")
        require(storage._mount_identity(storage._native_statfs(fd))==origin[6]
            and storage._node_pin(origin[6][-1],origin[4][0])==origin[7],"negative_original_volume_changed")
        return anchor
    except BaseException:
        if type(lease) is SourceProductionPreparedPreservationLease:_SOURCE_PREPARED_CORRUPT.add(lease)
        raise


@_prepared_entry
def prepare_source_production_prepared_preservation_lease(session,operation,volume):
    from scripts import capture_short_interest_durable_counts as coordinator
    source_production_prepared_preservation_registered()
    source=coordinator.source_production_prepared_session_binding(session)
    op=transport.source_production_preparing_operation_binding(operation)
    require(type(session) is coordinator.SourceProductionPreparedCountSession
        and type(operation) is transport.SourceProductionPreparingCountOperation
        and type(volume) is storage.SourceProductionPreparingCountVolume and op[1] is session and op[2] is source
        and operation not in _SOURCE_PREPARED_USED and not _SOURCE_PREPARED_LEASES,"negative_lease_spent")
    with op[9]:
        origin=storage.source_production_preservation_volume_origin(volume,operation,session)
        require(type(origin) is tuple and len(origin)==10 and origin[0] is volume and origin[1] is operation,
            "negative_original_volume_changed")
        _SOURCE_PREPARED_USED.add(operation);fd=os.dup(origin[3])
        try:
            lease=object.__new__(SourceProductionPreparedPreservationLease)
            descriptor=(fd,fcntl.fcntl(fd,fcntl.F_GETFL),fcntl.fcntl(fd,fcntl.F_GETFD))
            anchor=(lease,session,source,operation,op,volume,origin,descriptor,_source_prepared_code_pins(),
                hash_payload(source_production_prepared_preservation_policy()),tuple(authority().items()),object())
            lease._anchor=lease._identity=anchor
            _SOURCE_PREPARED_LEASES[lease]=_SOURCE_PREPARED_PINS[lease]=anchor;_SOURCE_PREPARED_MINTS[anchor[11]]=anchor
            require(storage.source_production_preservation_volume_origin(volume,operation,session) is origin,
                "negative_original_volume_changed")
            source_production_prepared_preservation_binding(lease,session,operation,volume);return lease
        except BaseException:
            if "lease" in locals():_SOURCE_PREPARED_CORRUPT.add(lease)
            try:os.close(fd)
            except OSError:pass
            raise


@_prepared_entry
def _source_negative_anchor(view):
    record=_SOURCE_NEGATIVE_ORIGINS.get(view) if type(view) is ProductionNegativeSourceView else None
    anchor=_SOURCE_NEGATIVE_ANCHORS.get(view)
    require(type(record) is tuple and len(record)==5 and record[0] is view and record[1] is anchor
        and type(anchor) is tuple and len(anchor)==11 and anchor[0] is view
        and view._anchor is view._identity is anchor and anchor[5]==record[2][7][0]
        and _SOURCE_NEGATIVE_BY_OPERATION.get(anchor[1]) is view,"negative_lease_changed")
    return anchor


@_prepared_entry
def link_production_negative_view(permission,operation):
    from scripts import capture_short_interest_durable_counts as coordinator
    bound=coordinator.source_permission_binding(permission)
    op=transport.production_operation_linking_binding(operation,permission)
    require(type(bound) is tuple and len(bound)==14 and type(op) is tuple and len(op)==14
        and op[2] is bound[5][4] and op[4]==1 and op[11] is bound[12]
        and operation not in _SOURCE_NEGATIVE_BY_OPERATION,"negative_lease_spent")
    original=bound[8];prepared=original[0]
    require(type(prepared) is SourceProductionPreparedPreservationLease
        and _SOURCE_PREPARED_PINS.get(prepared) is original and _SOURCE_PREPARED_LEASES.get(prepared) is original,
        "negative_lease_changed")
    source_production_prepared_preservation_binding(prepared,original[1],original[3],original[5])
    volume=storage.production_source_volume_for_linking(permission,operation)
    vb=storage.production_source_volume_linking_binding(volume,permission,operation)
    prior=original[6]
    origin=(volume,operation,prior[2],prior[3],prior[4],prior[5],prior[6],prior[7],vb[6],object())
    view=object.__new__(ProductionNegativeSourceView)
    # SAME original independent FD; linking never calls dup/open/reseal.
    anchor=(view,operation,op,volume,origin,original[7][0],_code_pins(),hash_payload(source_negative_view_policy()),
        time.monotonic,time.sleep,op[11])
    view._anchor=view._identity=anchor
    _SOURCE_NEGATIVE_ANCHORS[view]=anchor
    _SOURCE_NEGATIVE_ORIGINS[view]=(view,anchor,original,bound,sys._getframe())
    _SOURCE_NEGATIVE_BY_OPERATION[operation]=view
    _AUTHORITY_PINS[view]=tuple(authority().items());_STATES[view]=_STATE_PINS[view]=((),(),())
    source=(anchor,coordinator,coordinator._DIRECTORIES,accounting._BUDGETS,accounting._TICKETS,
        controls._CAPS,controls._ISSUED,controls._CHOICES,responses._PAIRS,responses._PAIR_ISSUED,
        responses._FILE_ISSUED,responses._CHOICES,responses._BINDINGS,op[1]._anchor)
    _SOURCES[view]=_SOURCE_PINS[view]=source
    _check_lease(view);return view


@_prepared_entry
def production_negative_retention_binding(view):
    anchor=_check_lease(view);record=_SOURCE_NEGATIVE_ORIGINS[view];original=record[2]
    source_production_prepared_preservation_binding(original[0],original[1],original[3],original[5])
    return anchor


@_prepared_entry
def production_negative_root_member(view):
    anchor=_source_negative_anchor(view);entry=_ROOTS.get(view)
    if entry is None:return None
    roots=entry[2];path=anchor[4][2]/ROOT_NAME
    matches=tuple((name,pin) for name,pin in roots if name==path)
    require(len(matches)<=1,"negative_membership_changed")
    return None if not matches else (ROOT_NAME,path,matches[0][1])


def preserve_production_failed_observation(view,observation):
    _source_negative_anchor(view)
    return preserve_failed_observation(view,observation)


def finalize_production_failed_chunk(view):
    _source_negative_anchor(view)
    return finalize_failed_chunk(view)


def production_negative_view_for_operation(operation):
    view=_SOURCE_NEGATIVE_BY_OPERATION.get(operation)
    require(type(view) is ProductionNegativeSourceView,"negative_lease_changed");_source_negative_anchor(view)
    return view



def _install_source_negative_entries():
    reject,reject_code,error_type=require,require.__code__,NegativePreservationRefusal
    names=tuple(name for name,value in globals().items() if
        (name.startswith("source_production_") or name.startswith("production_negative_")
            or name in ("link_production_negative_view","preserve_production_failed_observation",
                "finalize_production_failed_chunk","_source_negative_anchor"))
        and callable(value) and hasattr(value,"__code__"))
    originals=tuple((globals()[name],globals()[name].__code__) for name in names)
    static=tuple((name,globals()[name]) for name in
        ("SOURCE_PRODUCTION_PREPARED_PRESERVATION_POLICY_SHA256","SOURCE_NEGATIVE_VIEW_POLICY_SHA256"))
    def body(function,seen=None):
        seen=set() if seen is None else seen
        if id(function) in seen:return None
        seen.add(id(function))
        if hasattr(function,"__code__") and function.__code__.co_name=="link_production_negative_view":return function
        for cell in getattr(function,"__closure__",None) or ():
            value=cell.cell_contents
            if callable(value) and hasattr(value,"__code__"):
                found=body(value,seen)
                if found is not None:return found
        return None
    factory=body(link_production_negative_view);factory_code=factory.__code__
    def recognize(frame,permission,operation):
        return (type(frame) is type(sys._getframe()) and frame.f_globals is globals() and frame.f_code is factory_code
            and factory.__code__ is factory_code and frame.f_locals.get("permission") is permission
            and frame.f_locals.get("operation") is operation)
    recognize_code=recognize.__code__
    failed=set();check=check_code=None
    def poison(value):
        if type(value) is SourceProductionPreparedPreservationLease:_SOURCE_PREPARED_CORRUPT.add(value);failed.add(value)
        elif type(value) is ProductionNegativeSourceView:_CORRUPT.add(value);failed.add(value)
    def wrap(function):
        # The stored anchor stays readable after a refusal: a hold must keep the
        # failed observation, and its report must say so. It grants nothing;
        # _check_lease still refuses every corrupt view.
        readable=function.__name__=="_source_negative_anchor"
        def guarded(*args,**kwargs):
            value=args[0] if args else None
            try:
                if check.__code__ is not check_code:raise error_type("REFUSED: negative_original_code_changed")
                check()
                reject(readable or value not in failed if type(value) in (SourceProductionPreparedPreservationLease,ProductionNegativeSourceView)
                    else True,"negative_lease_changed")
                return function(*args,**kwargs)
            except BaseException:poison(value);raise
        guarded.__name__=function.__name__;return guarded
    for name in names:globals()[name]=wrap(globals()[name])
    functions=tuple((name,value,value.__code__) for name,value in tuple(globals().items()) if
        (name.startswith("source_") or name.startswith("_source_") or name.startswith("production_negative_")
            or name in ("link_production_negative_view","preserve_production_failed_observation","finalize_production_failed_chunk"))
        and callable(value) and hasattr(value,"__code__"))
    classes=(SourceProductionPreparedPreservationLease,ProductionNegativeSourceView)
    methods=tuple((cls,name,value,value.__code__) for cls in classes for name,value in vars(cls).items()
        if hasattr(value,"__code__"))
    registries=tuple((name,value) for name,value in globals().items() if name.startswith("_SOURCE_")
        and type(value) in (dict,set))
    def registered():
        if require is not reject or reject.__code__ is not reject_code or NegativePreservationRefusal is not error_type:
            raise error_type("REFUSED: negative_original_code_changed")
        reject(globals().get("production_negative_link_factory_frame") is recognize and recognize.__code__ is recognize_code
            and all(globals().get(name) is value for name,value in static)
            and all(globals().get(name) is function and function.__code__ is code for name,function,code in functions)
            and all(function.__code__ is code for function,code in originals)
            and all(vars(cls).get(name) is function and function.__code__ is code for cls,name,function,code in methods)
            and all(globals().get(name) is value for name,value in registries),"negative_original_code_changed")
    check=registered;check_code=registered.__code__;return registered,recognize


source_negative_entries_registered,production_negative_link_factory_frame=_install_source_negative_entries()
