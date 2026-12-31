"""Finite fresh count-chunk observation volume; no source admission.

No existing evidence is copied, mounted, adopted, unlocked or removed.  The
backing image is a mutable container, NOT an immutable evidence inode.  Its
identity/protection are checked independently of every inner-file seal.  A
SPARSE image remains a mutable container, never immutable evidence itself.
Only a genuine registered operation derives the one plan/chunk namespace.
No remount, reattach, old image adoption or budget-release authority is issued.
"""
from contextlib import contextmanager
import ctypes
import errno
import fcntl
import json
import math
import os
from pathlib import Path
import plistlib
import re
import stat
import subprocess
import sys
import threading
import time

from data.hashing import canonical_json, hash_bytes, hash_payload

ROOT = Path("/Users/sheltonchen/Documents/Codex/2026-09-03/f/trading_agent__short_interest")
PARENT = Path("artifacts/short_interest/native_reported_counts")
NAMESPACE_PREFIX = "count-response-20261027-v1"
IMAGE_NAME, MOUNT_NAME = "backing.sparseimage", "mount"
HDIUTIL, LIBRARY = "/usr/bin/hdiutil", "/usr/lib/libSystem.B.dylib"
VIRTUAL_BYTES = 8 * 1024 ** 3
MAXIMUM_SECONDS, SUBPROCESS_SECONDS = 3600, 120
MAXIMUM_PLIST_BYTES, MAXIMUM_IMAGES, MAXIMUM_ENTITIES = 4 * 1024 ** 2, 256, 64
MNT_RDONLY, MNT_LOCAL = 0x00000001, 0x00001000
MNT_DONTBROWSE, MNT_IGNORE_OWNERSHIP = 0x00100000, 0x00200000
_MINTED, _ISSUED, _FAILED = {}, {}, set()
_FROZEN, _CLOCKS, _COMMANDS = {}, {}, {}
_ORIGIN_ISSUED, _STATE_ORIGINS, _ASSOCIATION_ISSUED = {}, {}, {}
_ROOT_ENFORCEMENTS = {}
_LAST_ASSOCIATION = None
_ATTEMPTED = set()
_PLAN = None
_OPERATIONS = {}
_VOLUME_BINDINGS = {}
_PRESERVATION_ORIGINS, _PRESERVATION_PINS = {}, {}
PREPARING_NAMESPACE_PREFIX = "count-preparing-20261107-v1"
PREPARING_VOLUME_POLICY_SHA256 = "153e8f25b39b2d198fd1b7f767721715d8a913a1cd99f957c99439a9d9a8799a"
_PREPARING_MINTED, _PREPARING_STATES, _PREPARING_STATE_PINS = {}, {}, {}
_PREPARING_BINDINGS, _PREPARING_ORIGINS, _PREPARING_ORIGIN_PINS = {}, {}, {}
_PREPARING_ATTEMPTED, _PREPARING_FAILED = set(), set()
_PREPARING_PLAN = None
PRODUCTION_PREPARING_NAMESPACE_PREFIX = "count-production-preparing-20261107-v1"
PRODUCTION_PREPARING_VOLUME_POLICY_SHA256 = "9004c661e2715737ca94c36dbf61b789a7376ea2e2d167f3e2f53abc4d6e7846"
MAXIMUM_PRODUCTION_DESCRIPTOR_BYTES = 16 * 1024
_PRODUCTION_MINTED, _PRODUCTION_STATES, _PRODUCTION_STATE_PINS = {}, {}, {}
_PRODUCTION_BINDINGS, _PRODUCTION_ORIGINS, _PRODUCTION_ORIGIN_PINS = {}, {}, {}
_PRODUCTION_DESCRIPTORS, _PRODUCTION_DESCRIPTOR_PINS = {}, {}
_PRODUCTION_ATTEMPTED, _PRODUCTION_FAILED = set(), set()
_PRODUCTION_PLAN = None
SOURCE_PRODUCTION_NAMESPACE_PREFIX = "count-production-source-20261108-v1"
SOURCE_PRODUCTION_VOLUME_POLICY_SHA256 = "6a613b5d60e18458bea55510c8047af9783063e1c4b324b5ae2fc4295f0fe0e1"
SOURCE_VOLUME_VIEW_POLICY_SHA256 = "f0e50e049c0aa1668d9b2945a7d6bcfa6b26f473c35148ee077da11c7132c2c3"
_SOURCE_MINTED, _SOURCE_STATES, _SOURCE_STATE_PINS = {}, {}, {}
_SOURCE_BINDINGS, _SOURCE_ORIGINS, _SOURCE_ORIGIN_PINS = {}, {}, {}
_SOURCE_DESCRIPTORS, _SOURCE_DESCRIPTOR_PINS = {}, {}
_SOURCE_ATTEMPTED, _SOURCE_FAILED = set(), set()
_SOURCE_PLAN = None
_SOURCE_VIEWS, _SOURCE_VIEW_BY_VOLUME, _SOURCE_VIEW_PHASES, _SOURCE_VIEW_TERMINALS = {}, {}, {}, {}
_SOURCE_VIEW_FAILED = set()
_SOURCE_VIEW_BINDINGS = {}
_SOURCE_VIEW_PRESERVATION_ORIGINS = {}
SYSTEM_ENTRY_NAMES = frozenset((".fseventsd",))
_APPLICATION_ROOT_NAMES = frozenset(("capture", "claim", "checkpoint"))
_SYSTEM_ORIGINS, _SYSTEM_PINS = {}, {}
_RLOCK_TYPE = type(threading.RLock())
_CODES = frozenset("""count_volume_platform_refused count_volume_native_unavailable count_volume_native_result_refused
count_volume_native_string_refused count_volume_root_changed count_volume_policy_changed count_volume_deadline
count_volume_clock_refused count_volume_directory_protection count_volume_directory_changed count_volume_backing_protection
count_volume_backing_changed count_volume_namespace_exists count_volume_namespace_changed count_volume_mount_preexists
count_volume_parent_filesystem_refused count_volume_host_capacity_refused count_volume_command_refused
count_volume_command_failed count_volume_command_timeout count_volume_plist_refused count_volume_image_association_refused
count_volume_attach_association_refused count_volume_mount_association_refused count_volume_mount_filesystem_refused
count_volume_mount_capacity_refused count_volume_factory_required count_volume_capability_changed count_volume_failure_latched
count_volume_not_live count_volume_not_closed count_volume_already_used count_volume_close_failed count_volume_phase_changed
count_volume_mount_not_apfs count_volume_mount_owner_refused
count_volume_mount_not_local count_volume_mount_browse_refused count_volume_mount_ownership_ignored
count_volume_mount_readonly count_volume_mount_name_changed count_volume_mount_device_changed
count_volume_mount_native_identity_changed count_volume_origin_refused count_volume_descriptor_refused
count_volume_device_node_refused count_volume_device_node_changed count_volume_new_root_mode_refused
count_volume_new_root_identity_changed count_volume_new_root_enforcement_repeated
count_volume_preservation_binding_changed count_volume_readonly_required count_volume_ticket_changed
count_volume_host_native_identity_changed count_volume_system_entry_refused
count_volume_system_entry_changed count_volume_root_membership_changed""".split())
_ERRNOS = {getattr(errno, name): name for name in (
    "EACCES", "EPERM", "EEXIST", "ENOENT", "ENOSPC", "EIO", "EBADF", "EINVAL", "ENOTSUP")
    if hasattr(errno, name)}


class CountResponseVolumeRefusal(ValueError):
    def __init__(self, code, number=None):
        code = code if type(code) is str and code in _CODES else "count_volume_capability_changed"
        self._errno_name = _ERRNOS.get(number) if type(number) is int else None
        super().__init__("REFUSED: " + code)


def require(value, code):
    if not value: raise CountResponseVolumeRefusal(code)


def _preparing_entry(function):
    """New entry checks cannot be disabled through the old mutable require."""
    original_require, require_code = require, require.__code__
    error_type, error_init = CountResponseVolumeRefusal, CountResponseVolumeRefusal.__init__
    body, defaults = function.__code__, function.__defaults__
    keywords = None if function.__kwdefaults__ is None else tuple(function.__kwdefaults__.items())
    def check():
        current_keywords = None if function.__kwdefaults__ is None else tuple(function.__kwdefaults__.items())
        if (require is not original_require or original_require.__code__ is not require_code
                or CountResponseVolumeRefusal is not error_type or error_type.__init__ is not error_init
                or function.__code__ is not body or function.__defaults__ is not defaults or current_keywords != keywords):
            error = BaseException.__new__(error_type)
            BaseException.__init__(error, "REFUSED: count_volume_capability_changed")
            raise error
    def guarded(*args, **kwargs):
        result = None
        try:
            check(); result = function(*args, **kwargs); check(); return result
        except BaseException:
            for value in ((*args[:1], result)):
                if type(value) is globals().get("PreparingCountVolume"): _PREPARING_FAILED.add(id(value))
                if type(value) is globals().get("ProductionPreparingCountVolume"): _PRODUCTION_FAILED.add(id(value))
                if type(value) is globals().get("SourceProductionPreparingCountVolume"): _SOURCE_FAILED.add(id(value))
                if type(value) is globals().get("ProductionSourceVolumeView"): _SOURCE_VIEW_FAILED.add(value)
            raise
    guarded.__name__ = function.__name__
    return guarded


def failure_summary(error):
    code, number = None, None
    if type(error) is CountResponseVolumeRefusal:
        args = BaseException.args.__get__(error, BaseException)
        code = next((item for item in _CODES if type(args) is tuple and len(args) == 1
            and type(args[0]) is str and args[0] == "REFUSED: " + item), None)
        try: number = object.__getattribute__(error, "_errno_name")
        except AttributeError: pass
    return {"category": "local_contract_refusal" if type(error) is CountResponseVolumeRefusal else
        "unknown_local_error", "contract_code": code,
        "errno_name": number if type(number) is str and number in _ERRNOS.values() else None}


def authority():
    return {"count_transport_observation_storage_only": True, "same_original_mounted_epoch_only": True,
        "persistent_production_storage_admitted": False,
        "source_admitted": False, "provider_HTTP": 0, "credential_reads": 0,
        "new_source_claims": 0, "source_STARTs": 0, "source_bytes": 0,
        "historical_actor": "UNKNOWN", "historical_repair_established": False,
        "ready_for_backtest": False, "outcome_looks": 0, "qc_attempts": 0, "trading_authority": False}


def policy():
    _system_names()
    require(VIRTUAL_BYTES == 8 * 1024 ** 3 and MAXIMUM_SECONDS == 3600 and SUBPROCESS_SECONDS == 120
        and MAXIMUM_PLIST_BYTES == 4 * 1024 ** 2 and MAXIMUM_IMAGES == 256 and MAXIMUM_ENTITIES == 64
        and HDIUTIL == "/usr/bin/hdiutil" and LIBRARY == "/usr/lib/libSystem.B.dylib"
        and PARENT == Path("artifacts/short_interest/native_reported_counts")
        and NAMESPACE_PREFIX == "count-response-20261027-v1" and IMAGE_NAME == "backing.sparseimage"
        and MOUNT_NAME == "mount"
        and (MNT_RDONLY, MNT_LOCAL, MNT_DONTBROWSE, MNT_IGNORE_OWNERSHIP)
            == (0x00000001, 0x00001000, 0x00100000, 0x00200000), "count_volume_policy_changed")
    return {"schema": "si-count-response-volume-policy-v1", "root": str(ROOT),
        "parent": str(PARENT), "namespace_prefix": NAMESPACE_PREFIX, "image": IMAGE_NAME, "mount": MOUNT_NAME,
        "virtual_bytes": VIRTUAL_BYTES, "filesystem": "APFS", "image_type": "SPARSE",
        "purpose": "finite_registered_chunk_observations_only_not_source_or_input_admission",
        "namespace_derivation": "exact_original_plan_SHA256_and_chunk001_through133",
        "maximum_chunks": 133, "positions_per_chunk": 512, "extra_tickets_per_chunk": 16,
        "payload_output_component": "capture", "external_claim_component": "claim",
        "source_byte_ceiling": 4 * 1024 ** 3, "virtual_image_bytes_are_source_budget": False,
        "shared_guard": "entire_original_volume_checks_and_callbacks_under_original_operation_RLock",
        "terminal_order": "provisional_only_while_LIVE_all_original_contexts_and_postclose_pins_before_ClosedCountChunk",
        "reload": "same_original_still_mounted_epoch_pins_only_no_reattach_or_new_device_mapping",
        "preservation_origin": "LIVE_original_once_readonly_mount_FD_root4_GID4_native9_blocknode6_no_failure_accessor",
        "system_root_entries": {"possible_names": sorted(SYSTEM_ENTRY_NAMES),
            "protection": "nofollow_directory_rootUID0_original_rootGID_0700_same_device",
            "capture": "THIS_fresh_factory_once_before_any_source_inode_original_pin5_never_absent_to_present_adoption",
            "positive_source_root_roles": sorted(_APPLICATION_ROOT_NAMES)},
        "predispatch_capacity": "genuine_active_ticket_original_FDs_native_identity_host9GiB_mount4GiB_before_every_GET",
        "spotlight_index_creation": False,
        "volume_name": "SI_COUNT_RESPONSE_CUSTODY_V1", "failed_v1_namespace_retired_even_if_absent": True,
        "failed_v2_image_and_mount_never_modified_or_adopted": True,
        "failed_v3_flagged_inode_image_mount_never_modified_or_adopted": True,
        "failed_v4_flagged_inode_image_mount_never_modified_or_adopted": True,
        "failed_v5_flagged_inode_image_mount_never_modified_or_adopted": True,
        "successful_tiny_v6_flagged_inode_image_mount_never_modified_or_adopted": True,
        "successful_maximum_body_v2_image_mount_never_modified_or_adopted": True,
        "failed_body_receipt_v1_empty_image_mount_never_modified_or_adopted": True,
        "maximum_seconds": MAXIMUM_SECONDS, "subprocess_seconds": SUBPROCESS_SECONDS,
        "maximum_plist_bytes": MAXIMUM_PLIST_BYTES, "maximum_images": MAXIMUM_IMAGES,
        "plist_limit_kind": "post_capture_acceptance_not_hard_capture_memory_bound",
        "output_origin": "fixed_local_hdiutil_commands_only_no_shell_or_provider_response",
        "maximum_entities": MAXIMUM_ENTITIES, "hdiutil": HDIUTIL,
        "mount_masks": {"readonly": MNT_RDONLY, "local": MNT_LOCAL,
            "dontbrowse": MNT_DONTBROWSE, "ignore_ownership": MNT_IGNORE_OWNERSHIP},
        "native": "SDK_statfs64_size2168_fixed_libSystem_fstatfs64_int_int_pointer",
        "ownership": "fresh_root_UID_native_identity_and_blocknode_before_one_original_FD_fchmod0700_then_original_pin",
        "mount": "fixed_nobrowse_noautoopen_local_APFS_original_device_fsid_and_root_identity",
        "device_node": "nofollow_block_device_original_dev_ino_rdev_mode_uid_gid_rdev_equals_mount_dev_never_open_device",
        "cross_origin_association": "exact_unique_device_mount_join_with_native_APFS_blocknode_witness_not_optional_vendor_text_equality",
        "mounted_content_hints": [None, "Apple_APFS", "Apple_APFS_Volume",
            "41504653-0000-11AA-AA11-00306543ECAC", "7C3457EF-0000-11AA-AA11-00306543ECAC"],
        "hint_GUID_case": "ASCII_hex_case_only", "mounted_volume_kinds": [None, "apfs"],
        "origin_custody": "both_original_full_raw_outputs_and_parsed_tuples_retained_later_selected_info_raw_identity_exact",
        "association_projection": "original_issued_canonical_bytes_hashes_counts_booleans_fixed_field_names_only_false_authority",
        "fresh_root_initial_modes": [0o700, 0o755], "fresh_root_mode_enforcements": 1,
        "backing": "current_uid_0600_singlelink_original_inode_mutable_container_size_times_not_evidence_seal",
        "inner_evidence": "all_original_checks_unchanged_no_adoption_reseal_or_flag_clearing",
        "creation": "new_namespace_and_backing_only_no_overwrite_retry_shadow_copy_or_cleanup",
        "closure": "original_FDs_close_then_readonly_original_pin_audit_factory_issued_witness",
        "authority": authority()}


@_preparing_entry
def preparing_policy():
    """Separate finite storage preparation, with no budget or LIVE operation."""
    from scripts import short_interest_count_durable_transport as transport
    require(PREPARING_NAMESPACE_PREFIX == "count-preparing-20261107-v1", "count_volume_policy_changed")
    return {"schema": "si-count-preparing-volume-policy-v1", "physical_policy_sha256": hash_payload(policy()),
        "operation_policy_sha256": hash_payload(transport.preparing_policy()),
        "namespace_prefix": PREPARING_NAMESPACE_PREFIX, "chunk": 1,
        "issuance": "exact_original_PreparedCountSession_and_distinct_PreparingCountOperation_only",
        "volume_type": "distinct_PreparingCountVolume_no_LIVE_accessor_or_activation",
        "root_membership": "only_THIS_fresh_original_system_tuple_no_capture_claim_checkpoint_in_PREPARING",
        "preservation": "same_original_readonly_mount_FD_root_native_device_and_anchor_once",
        "future_linkage": "original_prepared_objects_and_FDs_only_never_replacement_adoption_reopen_or_reseal",
        "source_authority": False, "budget_accepted": False, "new_claims": 0, "new_STARTs": 0,
        "provider_HTTP": 0, "credential_reads": 0, "authority": authority()}


@_preparing_entry
def production_preparing_volume_policy():
    from scripts import short_interest_count_durable_transport as transport
    require(PRODUCTION_PREPARING_NAMESPACE_PREFIX == "count-production-preparing-20261107-v1"
        and MAXIMUM_PRODUCTION_DESCRIPTOR_BYTES == 16384, "count_volume_policy_changed")
    return {"schema": "si-count-production-preparing-volume-policy-v1",
        "physical_policy_sha256": hash_payload(policy()),
        "operation_policy_sha256": hash_payload(transport.production_preparing_policy()),
        "namespace_prefix": PRODUCTION_PREPARING_NAMESPACE_PREFIX, "chunk": 1,
        "type": "distinct_ProductionPreparingCountVolume_original11_no_default_or_LIVE_conversion",
        "root_membership": "strict_empty_except_THIS_original_system_tuple_no_source_or_opening_files",
        "deadline": "minimum_original_session_begin_plus3600_and_original_volume_begin_plus3600_same_clock_no_reset",
        "descriptor": "bounded_original_creator_identity_native_protection_facts_only_not_FD_or_source_capability",
        "maximum_descriptor_bytes": MAXIMUM_PRODUCTION_DESCRIPTOR_BYTES,
        "future_joint_factory": "separately_registered_new_SourcePermission_linked_views_over_SAME_still_open_production_origins_only",
        "StageA_source_permission_issuer": False, "activation_API": False, "source_engine": False,
        "closed_or_default_preparation_conversion": False, "budget_accepted": False,
        "source_authority": False, "new_claims": 0, "new_STARTs": 0, "provider_HTTP": 0,
        "credential_reads": 0, "authority": authority()}


@_preparing_entry
def production_preparing_volume_registered():
    require(PRODUCTION_PREPARING_VOLUME_POLICY_SHA256 == hash_payload(production_preparing_volume_policy()),
        "count_volume_policy_changed")


@_preparing_entry
def source_production_volume_policy():
    from scripts import short_interest_count_durable_transport as transport
    require(SOURCE_PRODUCTION_NAMESPACE_PREFIX == "count-production-source-20261108-v1", "count_volume_policy_changed")
    return {"schema":"si-count-source-production-volume-birth-policy-v1",
        "physical_policy_sha256":hash_payload(policy()),
        "preparing_operation_policy_sha256":hash_payload(transport.source_production_preparing_policy()),
        "namespace_prefix":SOURCE_PRODUCTION_NAMESPACE_PREFIX,"chunk":1,
        "birth":"distinct_SOURCE_first_chunk_original11_zero_source_rights_before_any_physical_creation",
        "membership":"empty_until_NEW_joint_permission_linked_view_then_exact_original_source_roots",
        "FDs":"same_original_mountFD_and_independent_negativeFD_no_reopen_dup_adoption_reseal",
        "deadline":"minimum_original_session_and_volume_begin_plus3600_no_reset",
        "source_permission_issuer":False,"budget_accepted":False,"authority":authority()}


@_preparing_entry
def source_volume_view_policy():
    return {"schema":"si-production-source-volume-view-policy-v1",
        "birth_policy_sha256":hash_payload(source_production_volume_policy()),
        "scope":"one_chunk001_original_SourcePermission_linked_volume9_no_prep_conversion",
        "membership":"original_issued_capture_claim_checkpoint_quarantine_roots_only_no_caller_roster",
        "preservation_origin":"original_link_frame_issues_same_mountFD_origin10_no_dup_or_reopen_LIVE_only",
        "system_entries":"same_original_pre_source_tuple_live_check_or_original_terminal_witness",
        "closure":"original_source_context_exit_then_original_volume_FD_close_readonly_original_checks_terminal_witness",
        "actual_source_runtime_registration":"PENDING_separately_gated_before_permission_budget",
        "authority":authority()}


@_preparing_entry
def source_production_volume_registered():
    require(SOURCE_PRODUCTION_VOLUME_POLICY_SHA256 == hash_payload(source_production_volume_policy())
        and SOURCE_VOLUME_VIEW_POLICY_SHA256 == hash_payload(source_volume_view_policy()),"count_volume_policy_changed")


def _source_preparing_binding_factory():
    from scripts import short_interest_count_durable_transport as original_transport
    original = original_transport.source_production_preparing_operation_binding
    body = original.__code__
    def binding(transport, operation):
        require(transport is original_transport
            and transport.source_production_preparing_operation_binding is original and original.__code__ is body,
            "count_volume_capability_changed")
        return original(operation)
    return binding


_source_preparing_binding = _source_preparing_binding_factory()


@_preparing_entry
def _source_operation_origin(operation,session):
    from scripts import short_interest_count_durable_transport as transport
    from scripts import capture_short_interest_durable_counts as coordinator
    require(type(operation) is transport.SourceProductionPreparingCountOperation
        and type(session) is coordinator.SourceProductionPreparedCountSession,"count_volume_capability_changed")
    # The pinned operation getter has just revalidated its original session.
    origin=_source_preparing_binding(transport,operation)
    require(type(origin) is tuple and len(origin)==13 and origin[0] is operation and origin[1] is session,
        "count_volume_capability_changed")
    source=origin[2]
    require(type(source) is tuple and len(source)==14 and source[0] is session
        and origin[3] is source[4] and origin[4] == ROOT
        and type(origin[4]) is type(ROOT) and origin[5:7] == source[6:8] and type(origin[8]) is int and origin[8]==1
        and type(origin[9]) is _RLOCK_TYPE and origin[9] is source[10]
        and all(type(origin[index]) is str and re.fullmatch(r"[0-9a-f]{64}",origin[index]) for index in (7,10,11)),
        "count_volume_capability_changed")
    return origin


@_preparing_entry
def _source_record_links(state):
    _source_volume_internal_caller()
    original=_SOURCE_STATES.get(id(state))
    require(type(original) is tuple and len(original)==4 and original[0] is state
        and _SOURCE_STATE_PINS.get(id(state)) is original
        and original[3][2] is original[2] and state["operation_origin"] is original[3],"count_volume_capability_changed")
    return original


@_preparing_entry
def _source_record(state):
    _source_volume_internal_caller()
    original=_source_record_links(state)
    require(_source_operation_origin(original[3][0],original[1]) is original[3], "count_volume_capability_changed")
    return original


def _source_namespace(origin):
    return SOURCE_PRODUCTION_NAMESPACE_PREFIX+"-"+origin[7]+"-chunk001"


@_preparing_entry
def _production_operation_origin(operation, session):
    from scripts import short_interest_count_durable_transport as transport
    from scripts import capture_short_interest_durable_counts as coordinator
    require(type(operation) is transport.ProductionPreparingCountOperation
        and type(session) is coordinator.ProductionPreparedCountSession, "count_volume_capability_changed")
    origin = transport.production_preparing_operation_binding(operation)
    source = coordinator.production_prepared_session_binding(session)
    require(type(source) is tuple and len(source) == 14 and source[0] is session
        and type(origin) is tuple and len(origin) == 13 and origin[0] is operation and origin[1] is session
        and origin[2] is source and origin[3] is source[4] and type(origin[4]) is type(ROOT)
        and origin[4] == ROOT and origin[5:7] == source[6:8] and type(origin[8]) is int and origin[8] == 1
        and type(origin[9]) is _RLOCK_TYPE and origin[9] is source[10]
        and all(type(origin[index]) is str and re.fullmatch(r"[0-9a-f]{64}", origin[index]) for index in (7, 10, 11))
        and origin[10] == transport.PRODUCTION_PREPARING_PROTOCOL_SHA256, "count_volume_capability_changed")
    return origin


@_preparing_entry
def _production_record(state):
    original = _PRODUCTION_STATES.get(id(state))
    require(type(original) is tuple and len(original) == 4 and original[0] is state
        and _PRODUCTION_STATE_PINS.get(id(state)) is original
        and _production_operation_origin(original[3][0], original[1]) is original[3]
        and original[3][2] is original[2] and state["operation_origin"] is original[3],
        "count_volume_capability_changed")
    return original


@_preparing_entry
def _preparing_operation_origin(operation, session):
    from scripts import short_interest_count_durable_transport as transport
    from scripts import capture_short_interest_durable_counts as coordinator
    require(type(operation) is transport.PreparingCountOperation, "count_volume_capability_changed")
    origin = transport.preparing_operation_binding(operation)
    source = coordinator.prepared_session_binding(session)
    require(type(origin) is tuple and len(origin) == 13 and origin[0] is operation and origin[1] is session
        and origin[2] is source and origin[3] is source[4] and origin[4] == ROOT
        and type(origin[4]) is type(ROOT) and origin[5:7] == source[6:8]
        and type(origin[8]) is int and origin[8] == 1 and type(origin[9]) is _RLOCK_TYPE
        and origin[9] is source[10] and all(type(origin[index]) is str
            and re.fullmatch(r"[0-9a-f]{64}", origin[index]) for index in (7, 10, 11))
        and origin[10] == transport.PREPARING_PROTOCOL_SHA256, "count_volume_capability_changed")
    return origin


@_preparing_entry
def _preparing_record(state):
    original = _PREPARING_STATES.get(id(state))
    require(type(original) is tuple and len(original) == 4 and original[0] is state
        and _PREPARING_STATE_PINS.get(id(state)) is original
        and _preparing_operation_origin(original[3][0], original[1]) is original[3]
        and original[3][2] is original[2] and state["operation_origin"] is original[3],
        "count_volume_capability_changed")
    return original


class _StatFS64(ctypes.Structure):
    # Installed Darwin SDK sys/mount.h __DARWIN_STRUCT_STATFS64; fsid_t is two int32s.
    _fields_ = [("f_bsize", ctypes.c_uint32), ("f_iosize", ctypes.c_int32),
        ("f_blocks", ctypes.c_uint64), ("f_bfree", ctypes.c_uint64),
        ("f_bavail", ctypes.c_uint64), ("f_files", ctypes.c_uint64),
        ("f_ffree", ctypes.c_uint64), ("f_fsid", ctypes.c_int32 * 2),
        ("f_owner", ctypes.c_uint32), ("f_type", ctypes.c_uint32),
        ("f_flags", ctypes.c_uint32), ("f_fssubtype", ctypes.c_uint32),
        ("f_fstypename", ctypes.c_char * 16), ("f_mntonname", ctypes.c_char * 1024),
        ("f_mntfromname", ctypes.c_char * 1024), ("f_flags_ext", ctypes.c_uint32),
        ("f_reserved", ctypes.c_uint32 * 7)]


def _platform():
    require(sys.platform == "darwin" and os.name == "posix" and ctypes.sizeof(ctypes.c_void_p) == 8
        and ctypes.sizeof(_StatFS64) == 2168 and _StatFS64.f_fsid.offset == 48
        and _StatFS64.f_flags.offset == 64 and _StatFS64.f_fstypename.offset == 72
        and _StatFS64.f_mntonname.offset == 88 and _StatFS64.f_mntfromname.offset == 1112
        and _StatFS64.f_flags_ext.offset == 2136 and os.open in os.supports_dir_fd
        and hasattr(os, "O_NOFOLLOW") and hasattr(os, "O_DIRECTORY"), "count_volume_platform_refused")


def _native_statfs(fd):
    _platform()
    require(type(fd) is int and fd >= 0, "count_volume_native_result_refused")
    try:
        operation = ctypes.CDLL(LIBRARY, use_errno=True).fstatfs64
        operation.argtypes, operation.restype = (ctypes.c_int, ctypes.POINTER(_StatFS64)), ctypes.c_int
        value = _StatFS64(); ctypes.set_errno(0)
        result = operation(fd, ctypes.byref(value)); number = ctypes.get_errno()
    except (AttributeError, OSError):
        raise CountResponseVolumeRefusal("count_volume_native_unavailable") from None
    require(type(result) is int and result in (0, -1), "count_volume_native_result_refused")
    if result != 0: raise CountResponseVolumeRefusal("count_volume_native_result_refused", number)
    def text(raw, maximum):
        try: decoded = raw.decode("utf-8")
        except UnicodeError: raise CountResponseVolumeRefusal("count_volume_native_string_refused") from None
        require(type(raw) is bytes and 0 < len(raw) < maximum and "\0" not in decoded,
            "count_volume_native_string_refused")
        return decoded
    return {"bsize": value.f_bsize, "blocks": value.f_blocks, "bavail": value.f_bavail,
        "fsid": tuple(value.f_fsid), "owner": value.f_owner, "flags": value.f_flags,
        "flags_ext": value.f_flags_ext, "type": value.f_type, "subtype": value.f_fssubtype,
        "fstype": text(value.f_fstypename, 16), "mounted_on": text(value.f_mntonname, 1024),
        "mounted_from": text(value.f_mntfromname, 1024)}


def _directory(info):
    require(stat.S_ISDIR(info.st_mode) and info.st_uid == os.getuid()
        and stat.S_IMODE(info.st_mode) == 0o700, "count_volume_directory_protection")
    return info.st_dev, info.st_ino, info.st_uid, stat.S_IMODE(info.st_mode)


def _backing(info):
    require(stat.S_ISREG(info.st_mode) and info.st_uid == os.getuid()
        and stat.S_IMODE(info.st_mode) == 0o600 and info.st_nlink == 1
        and type(info.st_size) is int and 0 < info.st_size <= VIRTUAL_BYTES + 64 * 1024 ** 2,
        "count_volume_backing_protection")
    # Growth/size/mtime/ctime are not an inner evidence seal. Identity is immutable.
    return info.st_dev, info.st_ino, info.st_uid, stat.S_IMODE(info.st_mode), info.st_nlink


def _mount_identity(native):
    return tuple(native[key] for key in ("fsid", "owner", "flags", "flags_ext", "type", "subtype",
        "fstype", "mounted_on", "mounted_from"))


def _operation_origin(operation, *, active=False):
    from scripts import short_interest_count_durable_transport as transport
    require(type(operation) is transport.CountCaptureOperation, "count_volume_capability_changed")
    origin = (transport.active_operation_binding(operation) if active
        else transport.operation_binding(operation))
    require(type(origin) is tuple and len(origin) == 14 and origin[0] is operation
        and type(origin[4]) is int and 1 <= origin[4] <= 133
        and all(type(origin[index]) is str and re.fullmatch(r"[0-9a-f]{64}", origin[index])
            for index in (5, 6, 10)) and type(origin[11]) is _RLOCK_TYPE
        and type(origin[7]) is type(ROOT) and origin[7] == ROOT,
        "count_volume_capability_changed")
    return origin


def _namespace(origin):
    return NAMESPACE_PREFIX + "-" + origin[10] + "-chunk" + format(origin[4], "03d")


def _source_lock(state):
    original = _OPERATIONS.get(id(state))
    require(type(original) is tuple and len(original) == 3 and original[0] is state
        and original[1] is state["operation_origin"] and original[2] is state["boundary"],
        "count_volume_capability_changed")
    if id(state) in _SOURCE_STATES:
        # Only obtain the original lock here. Both callers fully authenticate
        # the source record immediately inside this lock.
        lock = _source_record_links(state)[3][9]
        require(type(lock) is _RLOCK_TYPE, "count_volume_capability_changed")
        return lock
    if id(state) in _PRODUCTION_STATES: return _production_record(state)[3][9]
    return (_preparing_record(state)[3][9] if id(state) in _PREPARING_STATES else original[1][11])


def _check_operation(state):
    origin = state["operation_origin"]
    if id(state) in _SOURCE_STATES:
        original=_source_record(state)
        require(origin is original[3] and state["namespace_name"] == _source_namespace(origin)
            and state["chunk"] == origin[8] and state["plan_sha256"] == origin[7]
            and state["operator_protocol_sha256"] == origin[10],"count_volume_capability_changed")
        return original
    if id(state) in _PRODUCTION_STATES:
        original = _production_record(state)
        require(origin is original[3] and state["namespace_name"] == _production_namespace(origin)
            and state["chunk"] == origin[8] and state["plan_sha256"] == origin[7]
            and state["operator_protocol_sha256"] == origin[10], "count_volume_capability_changed")
        return
    if id(state) in _PREPARING_STATES:
        original = _preparing_record(state)
        require(origin is original[3] and state["namespace_name"] == _preparing_namespace(origin)
            and state["chunk"] == origin[8] and state["plan_sha256"] == origin[7]
            and state["operator_protocol_sha256"] == origin[10], "count_volume_capability_changed")
        return
    require(_operation_origin(origin[0]) is origin and state["namespace_name"] == _namespace(origin)
        and state["chunk"] == origin[4] and state["plan_sha256"] == origin[10]
        and state["operator_protocol_sha256"] == origin[5], "count_volume_capability_changed")


def _preparing_namespace(origin):
    return PREPARING_NAMESPACE_PREFIX + "-" + origin[7] + "-chunk001"


def _production_namespace(origin):
    return PRODUCTION_PREPARING_NAMESPACE_PREFIX + "-" + origin[7] + "-chunk001"


def _fixed_state(state, *, source_origin=None):
    result = {"policy": state["policy"], "image": str(state["image"]), "mount": str(state["mount"]),
        "namespace": state["namespace_name"], "chunk": state["chunk"], "plan_sha256": state["plan_sha256"],
        "operator_protocol_sha256": state["operator_protocol_sha256"],
        "directories": [(str(path), fd, pin) for path, fd, pin in state["directories"]],
        "namespace_fd": state["namespace_fd"], "host_device": state["host_device"],
        "host_native": state["host_native"],
        "backing_fd": state["backing_fd"], "backing_pin": state["backing_pin"],
        "under_mount_fd": state["under_mount_fd"], "under_mount_pin": state["under_mount_pin"],
        "device": state["device"], "attach_entities": state["attach_entities"],
        "mount_fd": state["mount_fd"], "mount_pin": state["mount_pin"],
        "mount_native": state["mount_native"], "info_entities": state["info_entities"],
        "device_node_pin": state["device_node_pin"], "root_creation_pin": state["root_creation_pin"],
        "root_mode_enforced": state["root_mode_enforced"],
        "root_enforcement_record": _root_enforcement_record(state),
        "attach_origin": _origin_pin(state, state["attach_origin"], "attach"),
        "info_origin": _origin_pin(state, state["info_origin"], "info"),
        "selected_info_identity": state["selected_info_identity"],
        "original_system_entries": _system_record(state)[1]}
    if id(state) in _PREPARING_STATES:
        original = _preparing_record(state)
        result["preparing_policy_sha256"] = state["preparing_policy_sha256"]
        result["preparing_registration_sha256"] = original[3][11]
    if id(state) in _PRODUCTION_STATES:
        original = _production_record(state)
        result["production_preparing_policy_sha256"] = state["production_preparing_policy_sha256"]
        result["production_registration_sha256"] = original[3][11]
        result["production_deadline"] = state["production_deadline"]
    if id(state) in _SOURCE_STATES:
        original=_source_record(state) if source_origin is None else source_origin
        result["source_birth_policy_sha256"]=state["source_birth_policy_sha256"]
        result["source_registration_sha256"]=original[3][11]
        result["source_deadline"]=state["production_deadline"]
    return result


def _system_names():
    require(type(SYSTEM_ENTRY_NAMES) is frozenset and all(type(name) is str for name in SYSTEM_ENTRY_NAMES)
        and SYSTEM_ENTRY_NAMES == frozenset((".fseventsd",))
        and type(_APPLICATION_ROOT_NAMES) is frozenset and all(type(name) is str for name in _APPLICATION_ROOT_NAMES)
        and _APPLICATION_ROOT_NAMES == frozenset(("capture", "claim", "checkpoint")),
        "count_volume_system_entry_refused")


def _system_pin(state, info):
    require(stat.S_ISDIR(info.st_mode) and info.st_dev == state["mount_pin"][0]
        and info.st_uid == 0 and info.st_gid == state["root_creation_pin"][3]
        and stat.S_IMODE(info.st_mode) == 0o700, "count_volume_system_entry_refused")
    return info.st_dev, info.st_ino, info.st_uid, info.st_gid, info.st_mode


def _capture_system_entries(state, fd):
    """Fresh original metadata only; never open/read root-owned contents."""
    _system_names()
    require(state["phase"] == "CREATING" and id(state) not in _SYSTEM_ORIGINS
        and fd == state["mount_fd"] and fcntl.fcntl(fd, fcntl.F_GETFL) & os.O_ACCMODE == os.O_RDONLY,
        "count_volume_system_entry_refused")
    names = tuple(sorted(os.listdir(fd)))
    require(set(names) <= SYSTEM_ENTRY_NAMES, "count_volume_root_membership_changed")
    entries = tuple((name, _system_pin(state, os.stat(name, dir_fd=fd, follow_symlinks=False))) for name in names)
    require(tuple(sorted(os.listdir(fd))) == names, "count_volume_root_membership_changed")
    state["system_entries"] = entries
    original = state, entries, object()
    _SYSTEM_ORIGINS[id(state)] = _SYSTEM_PINS[id(state)] = original
    _check_system_entries(state, fd)


def _system_record(state):
    original = _SYSTEM_ORIGINS.get(id(state))
    require(type(original) is tuple and len(original) == 3 and original is _SYSTEM_PINS.get(id(state))
        and original[0] is state and original[1] is state["system_entries"] and type(original[2]) is object,
        "count_volume_system_entry_changed")
    return original


def _check_system_entries(state, fd):
    _system_names(); original = _system_record(state); expected = dict(original[1])
    require(fcntl.fcntl(fd, fcntl.F_GETFL) & os.O_ACCMODE == os.O_RDONLY
        and _directory(os.fstat(fd)) == state["mount_pin"], "count_volume_system_entry_changed")
    names = tuple(sorted(os.listdir(fd)))
    require(set(names) - _APPLICATION_ROOT_NAMES == set(expected), "count_volume_root_membership_changed")
    for name in names:
        info = os.stat(name, dir_fd=fd, follow_symlinks=False)
        if name in expected:
            require(_system_pin(state, info) == expected[name], "count_volume_system_entry_changed")
        else:
            require(stat.S_ISDIR(info.st_mode) and info.st_dev == state["mount_pin"][0]
                and info.st_uid == os.getuid() and info.st_gid == state["root_creation_pin"][3]
                and stat.S_IMODE(info.st_mode) == 0o700, "count_volume_root_membership_changed")
    require(tuple(sorted(os.listdir(fd))) == names, "count_volume_root_membership_changed")


def _original_state(state):
    if state["phase"] == "CLOSED" and id(state) in _SOURCE_STATES:
        _source_terminal_boundary(state)
        return
    source = _check_operation(state)
    original = _FROZEN.get(id(state))
    require(type(original) is tuple and len(original) == 2 and original[0] is state
        and original[1] == hash_payload(_fixed_state(state, source_origin=source)), "count_volume_capability_changed")


def _tick(state):
    original = _CLOCKS.get(id(state))
    require(type(original) is tuple and len(original) == 5 and original[0] is state
        and original[1] == state["begin"] and original[2] == state["last"]
        and original[3] is state["monotonic"] and original[4] is state["boundary"], "count_volume_clock_refused")
    current = original[3]()
    require(type(current) in (int, float) and not isinstance(current, bool) and math.isfinite(current)
        and state["begin"] <= state["last"] <= current, "count_volume_clock_refused")
    require(current - state["begin"] < MAXIMUM_SECONDS, "count_volume_deadline")
    if id(state) in _PRODUCTION_STATES or id(state) in _SOURCE_STATES:
        require(current < state["production_deadline"], "count_volume_deadline")
    state["last"] = current
    _CLOCKS[id(state)] = state, original[1], current, original[3], original[4]
    return current


def _boundary(state):
    if state["phase"] == "CLOSED" and id(state) in _SOURCE_STATES:
        _source_terminal_boundary(state)
        return
    with _source_lock(state):
        _check_operation(state)
        _tick(state); state["boundary"](); _tick(state)
        require(state["policy"] == hash_payload(policy()), "count_volume_policy_changed")
        if id(state) in _PREPARING_STATES:
            from scripts import capture_short_interest_durable_counts as coordinator
            require(state["preparing_policy_sha256"] == PREPARING_VOLUME_POLICY_SHA256
                == hash_payload(preparing_policy()), "count_volume_policy_changed")
            coordinator.prepared_session_boundary(_preparing_record(state)[1]); _tick(state)
        if id(state) in _SOURCE_STATES:
            require(state["source_birth_policy_sha256"] == SOURCE_PRODUCTION_VOLUME_POLICY_SHA256
                == hash_payload(source_production_volume_policy()),"count_volume_policy_changed")
            # Recheck the same original source session after the external boundary.
            _source_record(state);_tick(state)
        if id(state) in _PRODUCTION_STATES:
            from scripts import capture_short_interest_durable_counts as coordinator
            require(state["production_preparing_policy_sha256"] == PRODUCTION_PREPARING_VOLUME_POLICY_SHA256
                == hash_payload(production_preparing_volume_policy()), "count_volume_policy_changed")
            coordinator.production_prepared_session_boundary(_production_record(state)[1]); _tick(state)


def _arguments(state, verb):
    image, mount = str(state["image"]), str(state["mount"])
    if verb == "create":
        return [HDIUTIL, "create", "-type", "SPARSE", "-size", "8g", "-fs", "APFS",
            "-uid", str(os.getuid()), "-gid", str(os.getgid()), "-mode", "0700",
            "-volname", "SI_COUNT_RESPONSE_CUSTODY_V1", "-nospotlight", "-plist", image]
    if verb == "attach":
        return [HDIUTIL, "attach", "-mountpoint", mount, "-mount", "required", "-nobrowse",
            "-owners", "on", "-noautoopen", "-noautoopenro", "-noautoopenrw", "-plist", image]
    require(verb == "info", "count_volume_command_refused")
    return [HDIUTIL, "info", "-plist"]


def _run(state, verb):
    _boundary(state)
    remaining = MAXIMUM_SECONDS - (_tick(state) - state["begin"])
    require(remaining > 0, "count_volume_deadline")
    try:
        result = subprocess.run(_arguments(state, verb), cwd=ROOT, stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, check=False,
            timeout=min(SUBPROCESS_SECONDS, remaining), env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"})
    except subprocess.TimeoutExpired:
        raise CountResponseVolumeRefusal("count_volume_command_timeout") from None
    except OSError as error:
        raise CountResponseVolumeRefusal("count_volume_command_failed", error.errno) from None
    _boundary(state)
    require(type(result.returncode) is int and result.returncode == 0, "count_volume_command_failed")
    require(type(result.stdout) is bytes and 0 < len(result.stdout) <= MAXIMUM_PLIST_BYTES,
        "count_volume_plist_refused")
    try: payload = plistlib.loads(result.stdout)
    except (ValueError, TypeError, OverflowError, plistlib.InvalidFileException):
        raise CountResponseVolumeRefusal("count_volume_plist_refused") from None
    original = _COMMANDS.get(id(state))
    require(type(original) is tuple and len(original) == 2 and original[0] is state
        and tuple(state["commands"]) == original[1], "count_volume_capability_changed")
    state["commands"].append(verb)
    _COMMANDS[id(state)] = state, (*original[1], verb)
    token = object()
    _ORIGIN_ISSUED[token] = state, verb, result.stdout, hash_payload(_arguments(state, verb))
    existing = _STATE_ORIGINS.get(id(state), (state, ()))
    require(existing[0] is state, "count_volume_origin_refused")
    _STATE_ORIGINS[id(state)] = state, (*existing[1], token)
    state["last_origin"] = token
    return payload


def _origin_data(state, token, verb):
    row, original = _ORIGIN_ISSUED.get(token), _STATE_ORIGINS.get(id(state))
    require(type(row) is tuple and len(row) == 4 and row[0] is state and row[1] == verb
        and type(row[2]) is bytes and 0 < len(row[2]) <= MAXIMUM_PLIST_BYTES
        and type(original) is tuple and original[0] is state and token in original[1], "count_volume_origin_refused")
    return row


def _origin_pin(state, token, verb):
    row = _origin_data(state, token, verb)
    return row[1], hash_bytes(row[2]), row[3]


def association_diagnostic():
    """Copy of an ORIGINAL privately issued observation, never caller payload."""
    if _LAST_ASSOCIATION is None:
        return {"schema": "si-isolated-association-diagnostic-v1", "status": "not_observed",
            "authority": authority()}
    row = _ASSOCIATION_ISSUED.get(_LAST_ASSOCIATION)
    require(type(row) is tuple and len(row) == 2 and row[0] is _LAST_ASSOCIATION
        and type(row[1]) is bytes, "count_volume_origin_refused")
    return json.loads(row[1])


def _issue_association(state, info_origin=None):
    """Project the actual original two command outputs BEFORE any join refusal."""
    global _LAST_ASSOCIATION
    attach_raw = _origin_data(state, state["attach_origin"], "attach")[2]
    attach_payload = plistlib.loads(attach_raw)
    info_raw = None if info_origin is None else _origin_data(state, info_origin, "info")[2]
    info_payload = None if info_raw is None else plistlib.loads(info_raw)
    mismatch, attach, selected, matching = set(), None, None, []
    try: attach = _entities(attach_payload)
    except CountResponseVolumeRefusal: mismatch.add("system-entities")
    valid_images = (type(info_payload) is dict and type(info_payload.get("images")) is list
        and len(info_payload["images"]) <= MAXIMUM_IMAGES)
    if valid_images:
        matching = [item for item in info_payload["images"] if type(item) is dict
            and item.get("image-path") == str(state["image"])]
        if len(matching) == 1:
            try: selected = _entities(matching[0])
            except CountResponseVolumeRefusal: mismatch.add("system-entities")
            if any(key in matching[0] for key in ("shadow-path", "shadow-file")): mismatch.add("shadow")
        else: mismatch.add("image-path")
    elif info_origin is not None: mismatch.add("images")
    attached_mounts = () if attach is None else tuple(row for row in attach if row[3] is not None)
    info_mounts = () if selected is None else tuple(row for row in selected if row[3] is not None)
    one_each = len(attached_mounts) == len(info_mounts) == 1
    if one_each:
        for index, name in enumerate(("dev-entry", "content-hint", "volume-kind", "mount-point")):
            if attached_mounts[0][index] != info_mounts[0][index]: mismatch.add(name)
    report = {"schema": "si-isolated-association-diagnostic-v1", "status": "original_origins_observed",
        "attach_raw_sha256": hash_bytes(attach_raw),
        "info_raw_sha256": None if info_raw is None else hash_bytes(info_raw),
        "attach_parsed_sha256": None if attach is None else hash_payload(attach),
        "info_parsed_sha256": None if selected is None else hash_payload(selected),
        "attach_entity_count": None if attach is None else len(attach),
        "info_entity_count": None if selected is None else len(selected),
        "matching_image_count": len(matching) if valid_images else None,
        "original_shapes_valid": attach is not None and selected is not None,
        "attach_devices_subset": attach is not None and selected is not None
            and {row[0] for row in attach} <= {row[0] for row in selected},
        "unique_mounted_origins": one_each,
        "mounted_devices_equal": one_each and attached_mounts[0][0] == info_mounts[0][0],
        "mount_points_equal": one_each and attached_mounts[0][3] == info_mounts[0][3],
        "fixed_mount_matches": one_each and attached_mounts[0][3] == info_mounts[0][3] == str(state["mount"]),
        "vendor_text_equal": one_each and attached_mounts[0][1:3] == info_mounts[0][1:3],
        "mismatching_field_names": sorted(mismatch), "authority": authority()}
    token = object(); _ASSOCIATION_ISSUED[token] = token, canonical_json(report).encode()
    _LAST_ASSOCIATION = token


def _entities(value):
    require(type(value) is dict and type(value.get("system-entities")) is list
        and 1 <= len(value["system-entities"]) <= MAXIMUM_ENTITIES, "count_volume_attach_association_refused")
    result = []
    for item in value["system-entities"]:
        require(type(item) is dict and type(item.get("dev-entry")) is str
            and re.fullmatch(r"/dev/disk[0-9]+(?:s[0-9]+)*", item["dev-entry"]),
            "count_volume_attach_association_refused")
        row = tuple(item.get(key) for key in ("dev-entry", "content-hint", "volume-kind", "mount-point"))
        require(all(part is None or (type(part) is str and 0 < len(part) <= 1024 and "\0" not in part)
            for part in row), "count_volume_attach_association_refused")
        result.append(row)
    require(len({row[0] for row in result}) == len(result), "count_volume_attach_association_refused")
    return tuple(sorted(result, key=lambda row: row[0]))


def _selected_image(state, *, absent=False):
    payload = _run(state, "info")
    if "attach_origin" in state and "info_origin" not in state:
        _issue_association(state, state["last_origin"])
    require(type(payload) is dict and type(payload.get("images")) is list
        and len(payload["images"]) <= MAXIMUM_IMAGES, "count_volume_image_association_refused")
    matching = []
    for image in payload["images"]:
        require(type(image) is dict and type(image.get("image-path")) is str
            and 0 < len(image["image-path"]) <= 4096 and "\0" not in image["image-path"],
            "count_volume_image_association_refused")
        if image["image-path"] == str(state["image"]): matching.append(image)
    require(len(matching) == (0 if absent else 1), "count_volume_image_association_refused")
    if absent: return None
    image = matching[0]
    # Any alternate writable overlay would invalidate backing-image attribution.
    require(not any(key in image for key in ("shadow-path", "shadow-file")), "count_volume_image_association_refused")
    identity = hash_bytes(plistlib.dumps(image, fmt=plistlib.FMT_BINARY, sort_keys=True))
    if "selected_info_identity" in state:
        require(identity == state["selected_info_identity"], "count_volume_image_association_refused")
    state["last_selected_info_identity"] = identity
    return _entities(image)


def _mounted_descriptor(row):
    hint, kind = row[1:3]
    known = hint is None or hint in {"Apple_APFS", "Apple_APFS_Volume"}
    if type(hint) is str and re.fullmatch(r"[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}", hint):
        known = hint.upper() in {"41504653-0000-11AA-AA11-00306543ECAC", "7C3457EF-0000-11AA-AA11-00306543ECAC"}
    require(known and kind in (None, "apfs"), "count_volume_descriptor_refused")


def _device_node_stat(device):
    """Metadata only. NEVER open or read a block device."""
    require(type(device) is str and re.fullmatch(r"/dev/disk[0-9]+(?:s[0-9]+)*", device),
        "count_volume_device_node_refused")
    return Path(device).lstat()


def _node_pin(device, mount_device):
    info = _device_node_stat(device)
    values = info.st_dev, info.st_ino, info.st_rdev, info.st_mode, info.st_uid, info.st_gid
    require(stat.S_ISBLK(info.st_mode) and all(type(value) is int and value >= 0 for value in values)
        and info.st_rdev == mount_device, "count_volume_device_node_refused")
    return values


def _native_contract(state, native):
    require(native["fstype"] == "apfs", "count_volume_mount_not_apfs")
    require(native["owner"] == os.getuid(), "count_volume_mount_owner_refused")
    require(native["flags"] & MNT_LOCAL, "count_volume_mount_not_local")
    require(native["flags"] & MNT_DONTBROWSE, "count_volume_mount_browse_refused")
    require(not native["flags"] & MNT_IGNORE_OWNERSHIP, "count_volume_mount_ownership_ignored")
    require(not native["flags"] & MNT_RDONLY, "count_volume_mount_readonly")
    require(native["mounted_on"] == str(state["mount"]), "count_volume_mount_name_changed")
    require(native["mounted_from"] == state["device"], "count_volume_mount_device_changed")
    require(_mount_identity(native) == state["mount_native"], "count_volume_mount_native_identity_changed")


def _fresh_root_identity(info):
    require(stat.S_ISDIR(info.st_mode) and info.st_uid == os.getuid()
        and stat.S_IMODE(info.st_mode) in (0o700, 0o755), "count_volume_new_root_mode_refused")
    return info.st_dev, info.st_ino, info.st_uid, info.st_gid


def _root_enforcement_record(state):
    row = _ROOT_ENFORCEMENTS.get(id(state))
    require(type(row) is tuple and len(row) == 3 and row[0] is state
        and row[1] == state["mount_fd"] and row[2] == state["root_creation_pin"][:4],
        "count_volume_new_root_identity_changed")
    return row[1], row[2]


def _enforce_new_root(state, fd):
    # This is construction of THIS invocation's fresh mounted root, never a
    # permission correction of an old image, failed proof, source or claim.
    require(id(state) not in _ROOT_ENFORCEMENTS, "count_volume_new_root_enforcement_repeated")
    before, named = os.fstat(fd), state["mount"].lstat()
    original = _fresh_root_identity(before)
    require(_fresh_root_identity(named) == original and before.st_dev != state["host_device"]
        and state["mount"].resolve() == state["mount"], "count_volume_new_root_identity_changed")
    native = _native_statfs(fd); _native_contract(state, native)
    node = _node_pin(state["device"], before.st_dev)
    _check_parents(state)
    require(_selected_image(state) == state["info_entities"], "count_volume_image_association_refused")
    require(_fresh_root_identity(os.fstat(fd)) == _fresh_root_identity(state["mount"].lstat()) == original,
        "count_volume_new_root_identity_changed")
    _native_contract(state, _native_statfs(fd))
    require(_node_pin(state["device"], before.st_dev) == node, "count_volume_device_node_changed")
    # Exactly ONE real original-FD mode operation, before the caller receives
    # a capability or can create even the synthetic probe on the mounted FS.
    _ROOT_ENFORCEMENTS[id(state)] = state, fd, original
    os.fchmod(fd, 0o700); os.fsync(fd)
    require(_directory(os.fstat(fd)) == _directory(state["mount"].lstat())
        and _fresh_root_identity(os.fstat(fd)) == original, "count_volume_new_root_identity_changed")
    require(_mount_identity(_native_statfs(fd)) == _mount_identity(native),
        "count_volume_mount_native_identity_changed")
    require(_node_pin(state["device"], before.st_dev) == node, "count_volume_device_node_changed")
    state.update(device_node_pin=node, root_creation_pin=(*original, stat.S_IMODE(before.st_mode)),
        root_mode_enforced=True, mount_pin=_directory(os.fstat(fd)))


def _check_parents(state):
    _boundary(state)
    require(Path.cwd().resolve() == ROOT and ROOT.resolve() == ROOT, "count_volume_root_changed")
    for path, fd, pin in state["directories"]:
        require(path.resolve() == path and _directory(path.lstat()) == _directory(os.fstat(fd)) == pin,
            "count_volume_directory_changed")
    require(tuple(sorted(os.listdir(state["namespace_fd"]))) == (IMAGE_NAME, MOUNT_NAME),
        "count_volume_namespace_changed")
    named = os.stat(IMAGE_NAME, dir_fd=state["namespace_fd"], follow_symlinks=False)
    require(_backing(named) == _backing(os.fstat(state["backing_fd"])) == state["backing_pin"],
        "count_volume_backing_changed")
    require(_directory(os.fstat(state["under_mount_fd"])) == state["under_mount_pin"],
        "count_volume_directory_changed")


def _check_mount(state, fd, *, info=False):
    native = _native_statfs(fd)
    named = state["mount"].lstat()
    require(state["mount"].resolve() == state["mount"] and _directory(named)
        == _directory(os.fstat(fd)) == state["mount_pin"]
        and named.st_dev != state["host_device"], "count_volume_mount_association_refused")
    require(_fresh_root_identity(os.fstat(fd)) == _fresh_root_identity(named)
        == state["root_creation_pin"][:4], "count_volume_new_root_identity_changed")
    _native_contract(state, native)
    require(_node_pin(state["device"], named.st_dev) == state["device_node_pin"], "count_volume_device_node_changed")
    if info:
        require(_selected_image(state) == state["info_entities"], "count_volume_image_association_refused")
    _boundary(state)


def _readonly_original_check(state):
    """Reopen only against original pins, never install a new baseline."""
    _original_state(state)
    descriptors = []
    try:
        for path, unused, pin in state["directories"]:
            require(path.resolve() == path and _directory(path.lstat()) == pin, "count_volume_directory_changed")
            fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW); descriptors.append(fd)
            require(_directory(os.fstat(fd)) == pin, "count_volume_directory_changed")
        namespace_fd = descriptors[-1]
        require(tuple(sorted(os.listdir(namespace_fd))) == (IMAGE_NAME, MOUNT_NAME), "count_volume_namespace_changed")
        fd = os.open(IMAGE_NAME, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=namespace_fd)
        descriptors.append(fd)
        require(_backing(os.fstat(fd)) == _backing(os.stat(IMAGE_NAME, dir_fd=namespace_fd,
            follow_symlinks=False)) == state["backing_pin"], "count_volume_backing_changed")
        mount_fd = os.open(MOUNT_NAME, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=namespace_fd)
        descriptors.append(mount_fd); _check_mount(state, mount_fd, info=True)
        if id(state) in _SOURCE_STATES:_source_root_membership(state,mount_fd)
        else:_check_system_entries(state, mount_fd)
        for path, unused, pin in state["directories"]:
            require(_directory(path.lstat()) == pin, "count_volume_directory_changed")
        require(_backing(os.stat(IMAGE_NAME, dir_fd=namespace_fd, follow_symlinks=False))
            == state["backing_pin"], "count_volume_backing_changed")
        _boundary(state)
    finally:
        for descriptor in reversed(descriptors): os.close(descriptor)


class CountResponseVolume:
    __slots__ = ("_anchor", "_identity")

    def __init__(self): raise CountResponseVolumeRefusal("count_volume_factory_required")
    def __repr__(self): return "<CountResponseVolume redacted>"

    def _binding(self):
        entry = _MINTED.get(id(self)) if type(self) is CountResponseVolume else None
        try: anchor, identity = self._anchor, self._identity
        except AttributeError: anchor, identity = None, None
        require(type(entry) is tuple and len(entry) == 3 and entry[0] is self
            and entry[1] is anchor is identity and type(anchor) is tuple and len(anchor) == 1,
            "count_volume_capability_changed")
        require(id(self) not in _FAILED, "count_volume_failure_latched")
        _original_state(entry[2])
        return entry[2]

    def _guarded(self, action):
        try:
            entry = _MINTED.get(id(self)) if type(self) is CountResponseVolume else None
            require(type(entry) is tuple and len(entry) == 3 and entry[0] is self,
                "count_volume_capability_changed")
            with _source_lock(entry[2]):
                state = self._binding()
                if state["phase"] == "LIVE": _check_system_entries(state, state["mount_fd"])
                result = action(state)
                if state["phase"] == "LIVE": _check_system_entries(state, state["mount_fd"])
                return result
        except BaseException:
            if _MINTED.get(id(self), (None,))[0] is self: _FAILED.add(id(self))
            raise

    @property
    def mountpoint(self):
        self.check(); return self._binding()["mount"]

    def check(self):
        def check(state):
            require(state["phase"] == "LIVE", "count_volume_not_live")
            _check_parents(state); _check_mount(state, state["mount_fd"])
        return self._guarded(check)

    def check_capacity_before_dispatch(self, ticket):
        """Fresh physical headroom on the original live epoch, never allocation."""
        def check(state):
            from scripts import short_interest_count_durable_budget as budget
            require(state["phase"] == "LIVE", "count_volume_not_live")
            op = _operation_origin(state["operation_origin"][0], active=True)
            original = budget.active_ticket_binding(ticket)
            require(op is state["operation_origin"] and type(original) is tuple and len(original) == 14
                and original[0] is ticket and original[1] is op[1] and original[2] is op[2]
                and type(original[3]) is int and original[3] == op[4], "count_volume_ticket_changed")
            # These are the same ORIGINAL FD/name/native predicates used by
            # the factory. A capacity failure never installs a new baseline.
            self.check()
            host = _native_statfs(state["directories"][0][1])
            require(_mount_identity(host) == state["host_native"], "count_volume_host_native_identity_changed")
            require(type(host["bsize"]) is int and host["bsize"] > 0
                and type(host["bavail"]) is int and host["bavail"] >= 0
                and host["bavail"] * host["bsize"] >= VIRTUAL_BYTES + 1024 ** 3,
                "count_volume_host_capacity_refused")
            mounted = _native_statfs(state["mount_fd"]); _native_contract(state, mounted)
            require(type(mounted["bsize"]) is int and mounted["bsize"] > 0
                and type(mounted["bavail"]) is int and mounted["bavail"] >= 0
                and mounted["bavail"] * mounted["bsize"] >= 4 * 1024 ** 3,
                "count_volume_mount_capacity_refused")
            self.check()
        return self._guarded(check)

    def observation(self):
        def report(state):
            require(state["phase"] == "LIVE", "count_volume_not_live"); self.check()
            return _summary(state, "live_provisional_count_chunk_volume")
        return self._guarded(report)

    def check_after_close(self):
        def check(state):
            require(state["phase"] == "CLOSED" and id(self) in _ISSUED, "count_volume_not_closed")
            _readonly_original_check(state)
        return self._guarded(check)

    def closed_summary(self):
        def report(state):
            issued = _ISSUED.get(id(self))
            require(state["phase"] == "CLOSED" and type(issued) is tuple and len(issued) == 3
                and issued[0] is self and issued[1] is self._anchor, "count_volume_not_closed")
            self.check_after_close(); return json.loads(issued[2])
        return self._guarded(report)


class PreparingCountVolume:
    """One fresh physical volume, with no budget or source/LIVE methods."""
    __slots__ = ("_anchor", "_identity")
    def __init__(self): raise CountResponseVolumeRefusal("count_volume_factory_required")
    def __repr__(self): return "<PreparingCountVolume storage preparation only>"
    @_preparing_entry
    def _guarded(self, action):
        entry = _PREPARING_MINTED.get(id(self)) if type(self) is PreparingCountVolume else None
        try:
            require(type(entry) is tuple and len(entry) == 3 and entry[0] is self
                and self._anchor is self._identity is entry[1] and type(entry[1]) is tuple and len(entry[1]) == 1,
                "count_volume_capability_changed")
            require(id(self) not in _PREPARING_FAILED, "count_volume_failure_latched")
            with _source_lock(entry[2]):
                state = entry[2]; _original_state(state)
                require(state["phase"] == "PREPARING", "count_volume_phase_changed")
                _check_preparing_root(state)
                result = action(state)
                _check_preparing_root(state)
                return result
        except BaseException:
            if type(entry) is tuple and entry[0] is self: _PREPARING_FAILED.add(id(self))
            raise


class ProductionPreparingCountVolume:
    """Production-born storage preparation; still no source or activation API."""
    __slots__ = ("_anchor", "_identity")
    def __init__(self): raise CountResponseVolumeRefusal("count_volume_factory_required")
    def __repr__(self): return "<ProductionPreparingCountVolume source-blocked original epoch>"
    @_preparing_entry
    def _guarded(self, action):
        entry = _PRODUCTION_MINTED.get(id(self)) if type(self) is ProductionPreparingCountVolume else None
        try:
            require(type(entry) is tuple and len(entry) == 3 and entry[0] is self
                and self._anchor is self._identity is entry[1] and type(entry[1]) is tuple and len(entry[1]) == 1,
                "count_volume_capability_changed")
            require(id(self) not in _PRODUCTION_FAILED, "count_volume_failure_latched")
            with _source_lock(entry[2]):
                state = entry[2]; _original_state(state)
                require(state["phase"] == "PREPARING", "count_volume_phase_changed")
                _check_preparing_root(state); result = action(state); _check_preparing_root(state)
                return result
        except BaseException:
            if type(entry) is tuple and entry[0] is self: _PRODUCTION_FAILED.add(id(self))
            raise


@_preparing_entry
def production_prepared_volume_binding(volume, operation, session):
    """Original11, including immutable creator beginnings, never a LIVE token."""
    require(type(volume) is ProductionPreparingCountVolume, "count_volume_capability_changed")
    def authenticate(state):
        prepared = _production_record(state); original = _PRODUCTION_BINDINGS.get(id(volume))
        require(prepared[1] is session and prepared[3][0] is operation
            and type(original) is tuple and len(original) == 11 and original[0] is volume and original[1] is operation
            and original[2] is state["mount"] and original[3:6] ==
                (state["chunk"], state["plan_sha256"], state["operator_protocol_sha256"])
            and original[6] is volume._anchor and original[7] is prepared[3]
            and original[8] == state["begin"] and original[9] == state["production_deadline"]
            and original[9] == min(original[8] + MAXIMUM_SECONDS, prepared[2][12] + 3600),
            "count_volume_capability_changed")
        _check_parents(state); _check_mount(state, state["mount_fd"])
        return original
    return volume._guarded(authenticate)


@_preparing_entry
def production_prepared_preservation_volume_origin(volume, operation, session):
    """Same original production10 for exactly one independent RO FD duplicate."""
    require(type(volume) is ProductionPreparingCountVolume, "count_volume_preservation_binding_changed")
    def original(state):
        production_prepared_volume_binding(volume, operation, session)
        require(fcntl.fcntl(state["mount_fd"], fcntl.F_GETFL) & os.O_ACCMODE == os.O_RDONLY,
            "count_volume_readonly_required")
        origin = _PRODUCTION_ORIGINS.get(volume)
        if origin is None:
            origin = (volume, operation, state["mount"], state["mount_fd"], state["mount_pin"],
                state["root_creation_pin"][:4], state["mount_native"], state["device_node_pin"], volume._anchor, object())
            _PRODUCTION_ORIGINS[volume] = origin
            _PRODUCTION_ORIGIN_PINS[volume] = origin, volume._anchor, state["operation_origin"], session
        pin = _PRODUCTION_ORIGIN_PINS.get(volume)
        require(type(origin) is tuple and len(origin) == 10 and type(pin) is tuple and len(pin) == 4
            and pin[0] is origin and pin[1] is volume._anchor and pin[2] is state["operation_origin"] and pin[3] is session
            and origin[0] is volume and origin[1] is operation and origin[2] is state["mount"]
            and origin[3] == state["mount_fd"] and origin[4] is state["mount_pin"]
            and origin[5] == state["root_creation_pin"][:4] and origin[6] is state["mount_native"]
            and origin[7] is state["device_node_pin"] and origin[8] is volume._anchor,
            "count_volume_preservation_binding_changed")
        return origin
    return volume._guarded(original)


@_preparing_entry
def _production_descriptor_payload(state):
    prepared = _production_record(state); source = prepared[2]
    return {"schema": "si-count-production-preparing-volume-descriptor-v1",
        "policy_sha256": state["production_preparing_policy_sha256"],
        "operator_registration_sha256": prepared[3][11], "session_code_identity_sha256": source[9],
        "session_code_manifest_sha256": hash_payload(dict(source[8])),
        "namespace": state["namespace_name"], "mount": str(state["mount"]), "chunk": state["chunk"],
        "plan_sha256": state["plan_sha256"], "root_protection4": state["mount_pin"],
        "root_identity4": state["root_creation_pin"][:4], "native_identity9": state["mount_native"],
        "device_node6": state["device_node_pin"], "backing_identity5": state["backing_pin"],
        "parents": tuple((str(path), pin) for path, fd, pin in state["directories"]),
        "original_system_entries": _system_record(state)[1], "original_begin": state["begin"],
        "original_deadline": state["production_deadline"], "mutable_container_not_file_evidence_seal": True,
        "source_or_FD_capability": False, "authority": authority()}


@_preparing_entry
def production_prepared_volume_descriptor(volume, operation, session):
    """Original bounded metadata bytes; never a newly sampled seal/capability."""
    require(type(volume) is ProductionPreparingCountVolume, "count_volume_capability_changed")
    def original(state):
        production_prepared_volume_binding(volume, operation, session)
        issued = _PRODUCTION_DESCRIPTORS.get(id(volume))
        require(type(issued) is tuple and len(issued) == 5 and issued[0] is volume
            and issued[1] is volume._anchor and _PRODUCTION_DESCRIPTOR_PINS.get(id(volume)) is issued
            and type(issued[2]) is bytes and 0 < len(issued[2]) <= MAXIMUM_PRODUCTION_DESCRIPTOR_BYTES
            and hash_bytes(issued[2]) == issued[3]
            and canonical_json(_production_descriptor_payload(state)).encode() == issued[2],
            "count_volume_capability_changed")
        return issued[2]
    return volume._guarded(original)


@_preparing_entry
def _check_preparing_root(state):
    _check_system_entries(state, state["mount_fd"])
    require(tuple(sorted(os.listdir(state["mount_fd"]))) == tuple(name for name, pin in _system_record(state)[1]),
        "count_volume_root_membership_changed")


@_preparing_entry
def prepared_volume_binding(volume, operation, session):
    """Original9 for this still-PREPARING session, never an old LIVE token."""
    require(type(volume) is PreparingCountVolume, "count_volume_capability_changed")
    def authenticate(state):
        prepared = _preparing_record(state)
        original = _PREPARING_BINDINGS.get(id(volume))
        require(prepared[1] is session and prepared[3][0] is operation
            and type(original) is tuple and len(original) == 9 and original[0] is volume
            and original[1] is operation and original[2] is state["mount"]
            and original[3:6] == (state["chunk"], state["plan_sha256"], state["operator_protocol_sha256"])
            and original[6] is volume._anchor and original[7] is prepared[3], "count_volume_capability_changed")
        _check_parents(state); _check_mount(state, state["mount_fd"])
        return original
    return volume._guarded(authenticate)


@_preparing_entry
def prepared_preservation_volume_origin(volume, operation, session):
    """One original10, kept for an independent negative-only readonly FD."""
    require(type(volume) is PreparingCountVolume, "count_volume_preservation_binding_changed")
    def original(state):
        prepared_volume_binding(volume, operation, session)
        require(fcntl.fcntl(state["mount_fd"], fcntl.F_GETFL) & os.O_ACCMODE == os.O_RDONLY,
            "count_volume_readonly_required")
        origin = _PREPARING_ORIGINS.get(volume)
        if origin is None:
            origin = (volume, operation, state["mount"], state["mount_fd"], state["mount_pin"],
                state["root_creation_pin"][:4], state["mount_native"], state["device_node_pin"], volume._anchor, object())
            _PREPARING_ORIGINS[volume] = origin
            _PREPARING_ORIGIN_PINS[volume] = origin, volume._anchor, state["operation_origin"], session
        pin = _PREPARING_ORIGIN_PINS.get(volume)
        require(type(origin) is tuple and len(origin) == 10 and type(pin) is tuple and len(pin) == 4
            and pin[0] is origin and pin[1] is volume._anchor and pin[2] is state["operation_origin"] and pin[3] is session
            and origin[0] is volume and origin[1] is operation and origin[2] is state["mount"]
            and type(origin[3]) is int and origin[3] == state["mount_fd"] and origin[4] is state["mount_pin"]
            and origin[5] == state["root_creation_pin"][:4] and origin[6] is state["mount_native"]
            and origin[7] is state["device_node_pin"] and origin[8] is volume._anchor,
            "count_volume_preservation_binding_changed")
        return origin
    return volume._guarded(original)


def volume_binding(volume, *, live=False):
    """Original same-epoch storage identity; never a source or settlement token."""
    if type(volume) is globals().get("ProductionSourceVolumeView"):
        return production_source_volume_binding(volume,live=live)
    require(type(volume) is CountResponseVolume and type(live) is bool, "count_volume_capability_changed")
    def authenticate(state):
        original = _VOLUME_BINDINGS.get(id(volume))
        require(type(original) is tuple and len(original) == 9 and original[0] is volume
            and original[1] is state["operation_origin"][0] and original[2] == state["mount"]
            and original[3:6] == (state["chunk"], state["plan_sha256"], state["operator_protocol_sha256"])
            and original[6] is volume._anchor and original[7] is state["operation_origin"],
            "count_volume_capability_changed")
        if live:
            volume.check()
        elif state["phase"] == "CLOSED":
            volume.check_after_close()
        else:
            require(state["phase"] == "LIVE", "count_volume_not_live")
            volume.check()
        return original
    return volume._guarded(authenticate)


def preservation_volume_origin(volume, operation):
    """LIVE original10 for a separately typed negative-only retained lease.

    This accessor never works around a failed volume/operation and never
    duplicates/reopens an FD. The lease must duplicate the genuine readonly
    FD while LIVE and keep its own exact original pins through any failure.
    """
    if type(volume) is globals().get("ProductionSourceVolumeView"):
        return production_source_volume_preservation_origin(volume,operation)
    require(type(volume) is CountResponseVolume, "count_volume_preservation_binding_changed")
    def issue(state):
        require(state["phase"] == "LIVE" and operation is state["operation_origin"][0]
            and _operation_origin(operation, active=True) is state["operation_origin"],
            "count_volume_preservation_binding_changed")
        volume.check()
        require(fcntl.fcntl(state["mount_fd"], fcntl.F_GETFL) & os.O_ACCMODE == os.O_RDONLY,
            "count_volume_readonly_required")
        original = _PRESERVATION_ORIGINS.get(volume)
        if original is None:
            original = (volume, operation, state["mount"], state["mount_fd"], state["mount_pin"],
                state["root_creation_pin"][:4], state["mount_native"], state["device_node_pin"],
                volume._anchor, object())
            _PRESERVATION_ORIGINS[volume] = original
            _PRESERVATION_PINS[volume] = original, volume._anchor, state["operation_origin"]
        issued = _PRESERVATION_PINS.get(volume)
        require(type(original) is tuple and len(original) == 10 and type(issued) is tuple
            and len(issued) == 3 and issued[0] is original and issued[1] is volume._anchor
            and issued[2] is state["operation_origin"] and original[0] is volume and original[1] is operation
            and original[2] is state["mount"] and type(original[3]) is int and original[3] == state["mount_fd"]
            and original[4] is state["mount_pin"] and original[5] == state["root_creation_pin"][:4]
            and original[6] is state["mount_native"] and original[7] is state["device_node_pin"]
            and original[8] is volume._anchor, "count_volume_preservation_binding_changed")
        return original
    return volume._guarded(issue)


def volume_system_entries(volume, operation):
    """SAME original pre-source tuple; only a genuine LIVE volume may issue."""
    if type(volume) is globals().get("ProductionSourceVolumeView"):
        return production_source_volume_system_entries(volume,operation)
    require(type(volume) is CountResponseVolume, "count_volume_system_entry_changed")
    def original(state):
        require(state["phase"] == "LIVE" and state["operation_origin"][0] is operation,
            "count_volume_system_entry_changed")
        _check_system_entries(state, state["mount_fd"])
        return _system_record(state)[1]
    return volume._guarded(original)

def _summary(state, status):
    _original_state(state)
    original = _COMMANDS.get(id(state))
    require(type(original) is tuple and len(original) == 2 and original[0] is state
        and tuple(state["commands"]) == original[1], "count_volume_capability_changed")
    return {"schema": "si-count-response-volume-observation-v1", "status": status,
        "policy_sha256": state["policy"], "virtual_bytes": VIRTUAL_BYTES,
        "chunk": state["chunk"], "plan_sha256": state["plan_sha256"],
        "operator_protocol_sha256": state["operator_protocol_sha256"],
        "filesystem_APFS": True, "owners_honored": True, "local_filesystem": True,
        "nobrowse": True, "separate_host_device": True, "root_protection_verified": True,
        "backing_identity_sha256": hash_payload(state["backing_pin"]),
        "mount_identity_sha256": hash_payload(state["mount_pin"]),
        "filesystem_identity_sha256": hash_payload(state["mount_native"]),
        "attach_entities_sha256": hash_payload(state["attach_entities"]),
        "info_entities_sha256": hash_payload(state["info_entities"]),
        "attach_original_raw_sha256": _origin_pin(state, state["attach_origin"], "attach")[1],
        "info_original_raw_sha256": _origin_pin(state, state["info_origin"], "info")[1],
        "selected_info_original_identity_sha256": state["selected_info_identity"],
        "device_node_original_identity_sha256": hash_payload(state["device_node_pin"]),
        "root_creation_identity_sha256": hash_payload(state["root_creation_pin"]),
        "root_mode_enforced_before_probe": state["root_mode_enforced"],
        "commands": list(state["commands"]), "container_is_immutable_evidence": False,
        "authority": authority()}


@contextmanager
def prepare_registered_volume(root, *, operation, boundary, monotonic=time.monotonic):
    """Create/attach once; preserve all artifacts and mount on every outcome.

    The caller nests all code and inner-file contexts inside this context.
    Neither context exit nor any failure detaches, clears flags or removes data.
    """
    origin = _operation_origin(operation, active=True)
    with _prepare_fresh_volume(root, operation, origin, boundary, monotonic, None) as capability:
        yield capability


@contextmanager
@_preparing_entry
def prepare_volume_for_prepared_session(root, *, session, operation, boundary, monotonic=time.monotonic):
    """Create once for the genuine PREPARING session; never opens a budget."""
    require(PREPARING_VOLUME_POLICY_SHA256 == hash_payload(preparing_policy()), "count_volume_policy_changed")
    origin = _preparing_operation_origin(operation, session)
    with _prepare_fresh_volume(root, operation, origin, boundary, monotonic, session) as capability:
        yield capability


@contextmanager
@_preparing_entry
def prepare_production_volume_for_prepared_session(root, *, session, operation, boundary, monotonic=time.monotonic):
    """New immutable production birth profile, with every source right false."""
    require(PRODUCTION_PREPARING_VOLUME_POLICY_SHA256 == hash_payload(production_preparing_volume_policy())
        and monotonic is time.monotonic, "count_volume_policy_changed")
    origin = _production_operation_origin(operation, session)
    with _prepare_fresh_volume(root, operation, origin, boundary, monotonic, session) as capability:
        yield capability


@contextmanager
@_preparing_entry
def prepare_source_production_volume_for_prepared_session(root,*,session,operation,boundary,monotonic=time.monotonic):
    source_production_volume_registered()
    require(monotonic is time.monotonic,"count_volume_policy_changed")
    origin=_source_operation_origin(operation,session)
    with _prepare_fresh_volume(root,operation,origin,boundary,monotonic,session) as capability:
        yield capability


@contextmanager
def _prepare_fresh_volume(root, operation, origin, boundary, monotonic, session):
    """Shared original physical creation; distinct typed issuers select phases."""
    global _PLAN, _PREPARING_PLAN, _PRODUCTION_PLAN, _SOURCE_PLAN, _LAST_ASSOCIATION
    preparing = session is not None
    production = source_production = False
    if preparing:
        from scripts import short_interest_count_durable_transport as transport
        source_production = type(operation) is getattr(transport,"SourceProductionPreparingCountOperation",None)
        production = source_production or type(operation) is getattr(transport, "ProductionPreparingCountOperation", None)
    if source_production:
        require(_source_operation_origin(operation,session) is origin,"count_volume_capability_changed")
        plan,plan_sha,chunk,protocol,lock=origin[3],origin[7],origin[8],origin[10],origin[9]
        attempted,previous=_SOURCE_ATTEMPTED,_SOURCE_PLAN
    elif production:
        require(_production_operation_origin(operation, session) is origin, "count_volume_capability_changed")
        plan, plan_sha, chunk, protocol, lock = origin[3], origin[7], origin[8], origin[10], origin[9]
        attempted, previous = _PRODUCTION_ATTEMPTED, _PRODUCTION_PLAN
    elif preparing:
        require(_preparing_operation_origin(operation, session) is origin, "count_volume_capability_changed")
        plan, plan_sha, chunk, protocol, lock = origin[3], origin[7], origin[8], origin[10], origin[9]
        attempted, previous = _PREPARING_ATTEMPTED, _PREPARING_PLAN
    else:
        require(_operation_origin(operation, active=True) is origin, "count_volume_capability_changed")
        plan, plan_sha, chunk, protocol, lock = origin[2], origin[10], origin[4], origin[5], origin[11]
        attempted, previous = _ATTEMPTED, _PLAN
    with lock:
        require(previous is None or (previous[0] is plan and previous[1] == plan_sha),
            "count_volume_capability_changed")
        require((plan_sha, chunk) not in attempted and len(attempted) < (1 if preparing else 133),
            "count_volume_already_used")
        if source_production: _SOURCE_PLAN = plan,plan_sha
        elif production: _PRODUCTION_PLAN = plan, plan_sha
        elif preparing: _PREPARING_PLAN = plan, plan_sha
        else: _PLAN = plan, plan_sha
        attempted.add((plan_sha, chunk))
    _platform(); require(type(root) is type(ROOT) and root == ROOT and root.is_absolute()
        and root.resolve() == root and Path.cwd().resolve() == root, "count_volume_root_changed")
    require(callable(boundary) and callable(monotonic), "count_volume_capability_changed")
    _LAST_ASSOCIATION = None
    begin = monotonic()
    require(type(begin) in (int, float) and not isinstance(begin, bool) and math.isfinite(begin),
        "count_volume_clock_refused")
    namespace_name = (_source_namespace(origin) if source_production else _production_namespace(origin)) if production else (_preparing_namespace(origin) if preparing else _namespace(origin))
    parent, namespace = root / PARENT, root / PARENT / namespace_name
    state = {"begin": begin, "last": begin, "monotonic": monotonic, "boundary": boundary,
        "operation_origin": origin, "namespace_name": namespace_name, "chunk": chunk,
        "plan_sha256": plan_sha, "operator_protocol_sha256": protocol,
        "policy": hash_payload(policy()), "image": namespace / IMAGE_NAME, "mount": namespace / MOUNT_NAME,
        "commands": [], "directories": [], "phase": "CREATING"}
    _CLOCKS[id(state)] = state, begin, begin, monotonic, boundary
    _COMMANDS[id(state)] = state, ()
    _OPERATIONS[id(state)] = state, origin, boundary
    if production:
        require(type(origin[2][12]) in (int, float) and not isinstance(origin[2][12], bool)
            and math.isfinite(origin[2][12]) and 0 <= origin[2][12] <= begin, "count_volume_clock_refused")
        state["production_deadline"] = min(begin + MAXIMUM_SECONDS, origin[2][12] + 3600)
        issued = state, session, origin[2], origin
        if source_production:
            state["source_birth_policy_sha256"]=SOURCE_PRODUCTION_VOLUME_POLICY_SHA256
            _SOURCE_STATES[id(state)]=_SOURCE_STATE_PINS[id(state)]=issued
        else:
            state["production_preparing_policy_sha256"] = PRODUCTION_PREPARING_VOLUME_POLICY_SHA256
            _PRODUCTION_STATES[id(state)] = _PRODUCTION_STATE_PINS[id(state)] = issued
    elif preparing:
        state["preparing_policy_sha256"] = PREPARING_VOLUME_POLICY_SHA256
        issued = state, session, origin[2], origin
        _PREPARING_STATES[id(state)] = _PREPARING_STATE_PINS[id(state)] = issued
    descriptors, capability, primary_failed = [], None, False
    try:
        _boundary(state)
        require(parent.resolve() == parent, "count_volume_root_changed")
        parent_pin = _directory(parent.lstat())
        parent_fd = os.open(parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW); descriptors.append(parent_fd)
        require(_directory(os.fstat(parent_fd)) == parent_pin, "count_volume_directory_changed")
        host = _native_statfs(parent_fd)
        require(host["flags"] & MNT_LOCAL and not host["flags"] & MNT_IGNORE_OWNERSHIP,
            "count_volume_parent_filesystem_refused")
        require(type(host["bsize"]) is int and host["bsize"] > 0 and type(host["bavail"]) is int
            and host["bavail"] * host["bsize"] >= VIRTUAL_BYTES + 1024 ** 3,
            "count_volume_host_capacity_refused")
        try: os.stat(namespace_name, dir_fd=parent_fd, follow_symlinks=False)
        except FileNotFoundError: pass
        else: raise CountResponseVolumeRefusal("count_volume_namespace_exists")
        os.mkdir(namespace_name, 0o700, dir_fd=parent_fd)
        namespace_fd = os.open(namespace_name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent_fd)
        descriptors.append(namespace_fd); os.fchmod(namespace_fd, 0o700)
        namespace_pin = _directory(os.fstat(namespace_fd))
        require(_directory(namespace.lstat()) == namespace_pin and not os.listdir(namespace_fd),
            "count_volume_namespace_changed")
        state.update(namespace_fd=namespace_fd, host_device=parent_pin[0], host_native=_mount_identity(host),
            directories=[(parent, parent_fd, parent_pin), (namespace, namespace_fd, namespace_pin)])
        _selected_image(state, absent=True)
        _run(state, "create")
        require(tuple(os.listdir(namespace_fd)) == (IMAGE_NAME,), "count_volume_namespace_changed")
        backing_fd = os.open(IMAGE_NAME, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=namespace_fd)
        descriptors.append(backing_fd)
        original_backing = os.fstat(backing_fd)
        require(stat.S_ISREG(original_backing.st_mode) and original_backing.st_uid == os.getuid()
            and original_backing.st_nlink == 1, "count_volume_backing_protection")
        # Permission correction belongs only to this successful fresh creation.
        os.fchmod(backing_fd, 0o600)
        state.update(backing_fd=backing_fd, backing_pin=_backing(os.fstat(backing_fd)))
        require(_backing(os.stat(IMAGE_NAME, dir_fd=namespace_fd, follow_symlinks=False))
            == state["backing_pin"], "count_volume_backing_changed")
        os.mkdir(MOUNT_NAME, 0o700, dir_fd=namespace_fd)
        under_fd = os.open(MOUNT_NAME, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=namespace_fd)
        descriptors.append(under_fd); os.fchmod(under_fd, 0o700)
        state.update(under_mount_fd=under_fd, under_mount_pin=_directory(os.fstat(under_fd)))
        require(not os.listdir(under_fd), "count_volume_mount_preexists")
        _check_parents(state); _selected_image(state, absent=True)
        attached_payload = _run(state, "attach")
        state["attach_origin"] = state["last_origin"]
        _issue_association(state)
        attached = _entities(attached_payload)
        mounted = tuple(row for row in attached if row[3] is not None)
        require(len(mounted) == 1 and mounted[0][3] == str(state["mount"]),
            "count_volume_attach_association_refused")
        state.update(device=mounted[0][0], attach_entities=attached)
        info_entities = _selected_image(state)
        state.update(info_origin=state["last_origin"], selected_info_identity=state["last_selected_info_identity"])
        info_mounted = tuple(row for row in info_entities if row[3] is not None)
        require({row[0] for row in attached} <= {row[0] for row in info_entities}
            and len(info_mounted) == 1 and info_mounted[0][0] == mounted[0][0]
            and info_mounted[0][3] == mounted[0][3],
            "count_volume_image_association_refused")
        _mounted_descriptor(mounted[0]); _mounted_descriptor(info_mounted[0])
        require(_entities(plistlib.loads(_origin_data(state, state["attach_origin"], "attach")[2])) == attached,
            "count_volume_origin_refused")
        mount_fd = os.open(MOUNT_NAME, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=namespace_fd)
        descriptors.append(mount_fd)
        native = _native_statfs(mount_fd)
        require(type(native["bsize"]) is int and native["bsize"] > 0 and type(native["blocks"]) is int
            and 4 * 1024 ** 3 <= native["blocks"] * native["bsize"] <= VIRTUAL_BYTES
            and type(native["bavail"]) is int and native["bavail"] * native["bsize"] >= 4 * 1024 ** 3,
            "count_volume_mount_capacity_refused")
        state.update(mount_fd=mount_fd, mount_native=_mount_identity(native), info_entities=info_entities)
        _enforce_new_root(state, mount_fd)
        _check_parents(state); _check_mount(state, mount_fd)
        _capture_system_entries(state, mount_fd)  # Before capability/source/claim/START creation.
        _FROZEN[id(state)] = state, hash_payload(_fixed_state(state))
        capability = object.__new__((SourceProductionPreparingCountVolume if source_production else ProductionPreparingCountVolume) if production else
            (PreparingCountVolume if preparing else CountResponseVolume)); anchor = (object(),)
        capability._anchor = capability._identity = anchor
        minted = (_SOURCE_MINTED if source_production else _PRODUCTION_MINTED) if production else (_PREPARING_MINTED if preparing else _MINTED)
        bindings = (_SOURCE_BINDINGS if source_production else _PRODUCTION_BINDINGS) if production else (_PREPARING_BINDINGS if preparing else _VOLUME_BINDINGS)
        minted[id(capability)] = capability, anchor, state
        if production:
            bindings[id(capability)] = (capability, operation, state["mount"], chunk, plan_sha, protocol, anchor,
                origin, begin, state["production_deadline"], object())
            raw = canonical_json(_source_descriptor_payload(state) if source_production else _production_descriptor_payload(state)).encode()
            require(0 < len(raw) <= MAXIMUM_PRODUCTION_DESCRIPTOR_BYTES, "count_volume_capability_changed")
            descriptor = capability, anchor, raw, hash_bytes(raw), object()
            if source_production:_SOURCE_DESCRIPTORS[id(capability)]=_SOURCE_DESCRIPTOR_PINS[id(capability)]=descriptor
            else:_PRODUCTION_DESCRIPTORS[id(capability)] = _PRODUCTION_DESCRIPTOR_PINS[id(capability)] = descriptor
        else:
            bindings[id(capability)] = (capability, operation, state["mount"], chunk, plan_sha, protocol, anchor, origin, object())
        state["phase"] = "PREPARING" if preparing else "LIVE"
        if source_production: source_production_prepared_volume_binding(capability,operation,session)
        elif production: production_prepared_volume_binding(capability, operation, session)
        elif preparing: prepared_volume_binding(capability, operation, session)
        else: capability.check()
        yield capability
        if source_production:_source_volume_before_close(capability,operation,session)
        elif production: production_prepared_volume_binding(capability, operation, session)
        elif preparing: prepared_volume_binding(capability, operation, session)
        else: capability.check()
        _check_mount(state, mount_fd, info=True)
        state["phase"] = "CLOSING"
        closing = list(reversed(descriptors)); descriptors.clear()
        close_failed = False
        for fd in closing:
            try: os.close(fd)
            except OSError: close_failed = True
        require(not close_failed, "count_volume_close_failed")
        _readonly_original_check(state)
        failed = (_SOURCE_FAILED if source_production else _PRODUCTION_FAILED) if production else (_PREPARING_FAILED if preparing else _FAILED)
        require(id(capability) not in failed and state["phase"] == "CLOSING", "count_volume_phase_changed")
        state["phase"] = "CLOSED"
        if source_production:_source_volume_after_close(capability,state)
        if not preparing:
            raw = canonical_json(_summary(state, "closed_count_chunk_storage_only")).encode()
            _ISSUED[id(capability)] = capability, anchor, raw
    except BaseException:
        primary_failed = True
        state["phase"] = "REFUSED"
        if capability is not None:
            ((_SOURCE_FAILED if source_production else _PRODUCTION_FAILED) if production else (_PREPARING_FAILED if preparing else _FAILED)).add(id(capability))
            if not preparing: _ISSUED.pop(id(capability), None)
        raise
    finally:
        close_failed = False
        for descriptor in reversed(descriptors):
            try: os.close(descriptor)
            except OSError: close_failed = True
        if close_failed:
            if capability is not None:
                ((_SOURCE_FAILED if source_production else _PRODUCTION_FAILED) if production else (_PREPARING_FAILED if preparing else _FAILED)).add(id(capability))
                if not preparing: _ISSUED.pop(id(capability), None)
            if not preparing or not primary_failed:
                raise CountResponseVolumeRefusal("count_volume_close_failed")



class SourceProductionPreparingCountVolume:
    """SOURCE-born zero-rights preparation; never converted into a LIVE cap."""
    __slots__=("_anchor","_identity")
    def __init__(self):raise CountResponseVolumeRefusal("count_volume_factory_required")
    @_preparing_entry
    def _guarded(self,action):
        _source_volume_internal_caller()
        entry=_SOURCE_MINTED.get(id(self)) if type(self) is SourceProductionPreparingCountVolume else None
        try:
            require(type(entry) is tuple and len(entry)==3 and entry[0] is self
                and self._anchor is self._identity is entry[1] and id(self) not in _SOURCE_FAILED,
                "count_volume_capability_changed")
            with _source_lock(entry[2]):
                state=entry[2];_original_state(state)
                require(state["phase"]=="PREPARING","count_volume_phase_changed")
                # This SOURCE-birth profile delegates all postlink membership
                # to the NEW source view. Its zero-rights original getter keeps
                # physical lineage without recursive live permission callbacks.
                if self not in _SOURCE_VIEW_BY_VOLUME:_check_preparing_root(state)
                value=action(state)
                if self not in _SOURCE_VIEW_BY_VOLUME:_check_preparing_root(state)
                return value
        except BaseException:
            if type(entry) is tuple and entry[0] is self:_SOURCE_FAILED.add(id(self))
            raise


@_preparing_entry
def source_production_prepared_volume_binding(volume,operation,session):
    require(type(volume) is SourceProductionPreparingCountVolume,"count_volume_capability_changed")
    def check(state):
        source=_source_record(state);original=_SOURCE_BINDINGS.get(id(volume))
        require(type(original) is tuple and len(original)==11 and original[0] is volume and original[1] is operation
            and original[2] is state["mount"] and original[3:6] == (1,state["plan_sha256"],state["operator_protocol_sha256"])
            and original[6] is volume._anchor and original[7] is source[3] and source[1] is session
            and original[8] == state["begin"] and original[9] == state["production_deadline"]
            == min(original[8]+3600,source[2][12]+3600),"count_volume_capability_changed")
        _check_parents(state);_check_mount(state,state["mount_fd"]);return original
    return volume._guarded(check)


@_preparing_entry
def source_production_preservation_volume_origin(volume,operation,session):
    def issue(state):
        source_production_prepared_volume_binding(volume,operation,session)
        original=_SOURCE_ORIGINS.get(volume)
        if original is None:
            original=(volume,operation,state["mount"],state["mount_fd"],state["mount_pin"],
                state["root_creation_pin"][:4],state["mount_native"],state["device_node_pin"],volume._anchor,object())
            _SOURCE_ORIGINS[volume]=original
            _SOURCE_ORIGIN_PINS[volume]=(original,volume._anchor,state["operation_origin"],session)
        pins=_SOURCE_ORIGIN_PINS.get(volume)
        require(type(pins) is tuple and pins[0] is original and pins[1] is volume._anchor
            and pins[2] is state["operation_origin"] and pins[3] is session
            and original[3] == state["mount_fd"] and original[4] is state["mount_pin"]
            and original[6] is state["mount_native"] and original[7] is state["device_node_pin"]
            and fcntl.fcntl(original[3],fcntl.F_GETFL)&os.O_ACCMODE == os.O_RDONLY,
            "count_volume_preservation_binding_changed")
        return original
    require(type(volume) is SourceProductionPreparingCountVolume,"count_volume_preservation_binding_changed")
    return volume._guarded(issue)


@_preparing_entry
def _source_descriptor_payload(state):
    prepared=_source_record(state);source=prepared[2]
    return {"schema":"si-count-source-production-preparing-volume-descriptor-v1",
        "policy_sha256":state["source_birth_policy_sha256"],"operator_registration_sha256":prepared[3][11],
        "session_code_identity_sha256":source[9],"session_code_manifest_sha256":hash_payload(dict(source[8])),
        "namespace":state["namespace_name"],"mount":str(state["mount"]),"chunk":state["chunk"],
        "plan_sha256":state["plan_sha256"],"root_protection4":state["mount_pin"],
        "root_identity4":state["root_creation_pin"][:4],"native_identity9":state["mount_native"],
        "device_node6":state["device_node_pin"],"backing_identity5":state["backing_pin"],
        "parents":tuple((str(path),pin) for path,fd,pin in state["directories"]),
        "original_system_entries":_system_record(state)[1],"original_begin":state["begin"],
        "original_deadline":state["production_deadline"],
        "mutable_container_not_file_evidence_seal":True,"source_or_FD_capability":False,"authority":authority()}


@_preparing_entry
def source_production_prepared_volume_descriptor(volume,operation,session):
    def check(state):
        source_production_prepared_volume_binding(volume,operation,session)
        original=_SOURCE_DESCRIPTORS.get(id(volume))
        require(type(original) is tuple and len(original)==5 and original[0] is volume
            and original[1] is volume._anchor and _SOURCE_DESCRIPTOR_PINS.get(id(volume)) is original
            and canonical_json(_source_descriptor_payload(state)).encode()==original[2]
            and hash_bytes(original[2])==original[3],"count_volume_capability_changed")
        return original[2]
    require(type(volume) is SourceProductionPreparingCountVolume,"count_volume_capability_changed")
    return volume._guarded(check)


class ProductionSourceVolumeView:
    """NEW source-facing view; original zero-rights preparation is unchanged."""
    __slots__=("_anchor","_identity")
    def __init__(self):raise CountResponseVolumeRefusal("count_volume_factory_required")
    def _run(self,action,*,live=True):
        _source_volume_internal_caller()
        record=_source_view_record(self)
        try:
            with record[5][12]:
                require(self not in _SOURCE_VIEW_FAILED,"count_volume_failure_latched")
                if live:
                    from scripts import capture_short_interest_durable_counts as coordinator
                    from scripts import short_interest_count_durable_transport as transport
                    require(coordinator.source_permission_binding(record[4]) is record[5]
                        and transport.production_operation_original_binding(record[6]) is record[7],"count_volume_not_live")
                return action(record)
        except BaseException:_SOURCE_VIEW_FAILED.add(self);raise
    @property
    def mountpoint(self):
        self.check();return _source_view_record(self)[3][2]
    def check(self):
        def check(record):
            state=record[8];require(state["phase"]=="PREPARING","count_volume_not_live")
            _original_state(state);_check_parents(state);_check_mount(state,state["mount_fd"])
            _source_root_membership(state,state["mount_fd"])
        return self._run(check)
    def check_capacity_before_dispatch(self,ticket):
        def check(record):
            from scripts import short_interest_count_durable_budget as budget
            original=budget.active_ticket_binding(ticket);op=record[7];state=record[8]
            require(type(original) is tuple and len(original)==14 and original[0] is ticket
                and original[1] is op[1] and original[2] is op[2] and original[3]==1,"count_volume_ticket_changed")
            self.check()
            host=_native_statfs(state["directories"][0][1])
            require(_mount_identity(host)==state["host_native"],"count_volume_host_native_identity_changed")
            require(type(host["bsize"]) is int and host["bsize"]>0
                and type(host["bavail"]) is int and host["bavail"]>=0 and host["bavail"]*host["bsize"]>=VIRTUAL_BYTES+1024**3,
                "count_volume_host_capacity_refused")
            mounted=_native_statfs(state["mount_fd"]);_native_contract(state,mounted)
            require(type(mounted["bsize"]) is int and mounted["bsize"]>0 and type(mounted["bavail"]) is int
                and mounted["bavail"]*mounted["bsize"]>=4*1024**3,"count_volume_mount_capacity_refused")
            self.check()
        return self._run(check)
    def check_after_close(self):
        def audit(record):
            production_source_volume_terminal_binding(self)
            _readonly_original_check(record[8])
        self._run(audit, live=False)

    def closed_summary(self):
        self.check_after_close()
        terminal=production_source_volume_terminal_binding(self)
        return json.loads(terminal[2])


@_preparing_entry
def _source_view_record(view):
    _source_volume_internal_caller()
    original=_SOURCE_VIEWS.get(view) if type(view) is ProductionSourceVolumeView else None
    require(type(original) is tuple and len(original)==10 and original[0] is view
        and view._anchor is view._identity is original[1] and original[2]._anchor is original[3][6]
        and original[3][0] is original[2] and original[3][7] is original[5][6]
        and original[6]._anchor is original[7] and original[3][2] is original[8]["mount"]
        and _SOURCE_VIEW_BY_VOLUME.get(original[2]) is view,"count_volume_capability_changed")
    return original


@_preparing_entry
def link_production_source_volume(permission,operation):
    from scripts import capture_short_interest_durable_counts as coordinator
    from scripts import short_interest_count_durable_transport as transport
    bound=coordinator.source_permission_binding(permission)
    op=transport.production_operation_linking_binding(operation,permission)
    require(type(bound) is tuple and len(bound)==14 and type(op) is tuple and len(op)==14
        and type(bound[7]) is tuple and len(bound[7])==11,"count_volume_capability_changed")
    origin=bound[7];volume=origin[0];entry=_SOURCE_MINTED.get(id(volume))
    require(type(volume) is SourceProductionPreparingCountVolume and type(entry) is tuple and entry[0] is volume
        and _SOURCE_BINDINGS.get(id(volume)) is origin and volume not in _SOURCE_VIEW_BY_VOLUME
        and id(volume) not in _SOURCE_FAILED and op[2] is bound[5][4] and op[4]==1
        and op[11] is bound[12],"count_volume_capability_changed")
    state=entry[2];source_production_prepared_volume_binding(volume,origin[1],bound[5][0])
    view=object.__new__(ProductionSourceVolumeView);anchor=(object(),)
    view._anchor=view._identity=anchor
    original=(view,anchor,volume,origin,permission,bound,operation,op,state,object())
    _SOURCE_VIEWS[view]=original;_SOURCE_VIEW_BY_VOLUME[volume]=view;_SOURCE_VIEW_PHASES[view]="LINKED"
    _SOURCE_VIEW_BINDINGS[view]=(view,operation,origin[2],1,origin[4],op[5],anchor,op,original[9])
    preservation=(view,operation,state["mount"],state["mount_fd"],state["mount_pin"],
        state["root_creation_pin"][:4],state["mount_native"],state["device_node_pin"],anchor,object())
    _SOURCE_VIEW_PRESERVATION_ORIGINS[view]=(original,preservation,sys._getframe())
    return view


@_preparing_entry
def production_source_volume_binding(view,*,live=False):
    require(type(live) is bool,"count_volume_capability_changed")
    original=_source_view_record(view)
    if view in _SOURCE_VIEW_TERMINALS:
        require(not live,"count_volume_not_live");production_source_volume_terminal_binding(view)
    else:view.check()
    binding=_SOURCE_VIEW_BINDINGS.get(view)
    require(type(binding) is tuple and len(binding)==9 and binding[0] is view and binding[1] is original[6]
        and binding[2] is original[3][2] and binding[6] is original[1] and binding[7] is original[7]
        and binding[8] is original[9],"count_volume_capability_changed")
    return binding


@_preparing_entry
def production_source_volume_preservation_origin(view,operation):
    """Original SOURCE origin10, issued by the SAME original link frame."""
    def check(record):
        require(record[6] is operation,"count_volume_preservation_binding_changed")
        view.check();state=record[8];issued=_SOURCE_VIEW_PRESERVATION_ORIGINS.get(view)
        require(type(issued) is tuple and len(issued)==3 and issued[0] is record,
            "count_volume_preservation_binding_changed")
        original,frame=issued[1:]
        require(production_source_volume_link_factory_frame(frame,record[4],operation)
            and frame.f_locals.get("preservation") is original and frame.f_locals.get("original") is record
            and type(original) is tuple and len(original)==10 and original[0] is view
            and original[1] is operation and original[2] is state["mount"]
            and type(original[3]) is int and original[3]==state["mount_fd"]
            and original[4] is state["mount_pin"] and original[5]==state["root_creation_pin"][:4]
            and original[6] is state["mount_native"] and original[7] is state["device_node_pin"]
            and original[8] is record[1],"count_volume_preservation_binding_changed")
        require(fcntl.fcntl(original[3],fcntl.F_GETFL)&os.O_ACCMODE==os.O_RDONLY,"count_volume_readonly_required")
        return original
    require(type(view) is ProductionSourceVolumeView,"count_volume_preservation_binding_changed")
    return view._run(check)


@_preparing_entry
def production_source_volume_system_entries(view,operation):
    record=_source_view_record(view)
    require(record[6] is operation,"count_volume_system_entry_changed")
    if view in _SOURCE_VIEW_TERMINALS:production_source_volume_terminal_binding(view)
    else:view.check()
    return _system_record(record[8])[1]


def _source_root_membership(state,fd):
    original=_system_record(state);expected=dict(original[1])
    view=next((cap for volume,cap in _SOURCE_VIEW_BY_VOLUME.items()
        if _SOURCE_MINTED[id(volume)][2] is state),None)
    if view is None:
        require(tuple(sorted(os.listdir(fd)))==tuple(expected),"count_volume_root_membership_changed")
        return
    from scripts import capture_short_interest_durable_counts as coordinator
    record=_source_view_record(view)
    members=coordinator.production_source_root_members(record[6])
    require(type(members) is tuple,"count_volume_root_membership_changed")
    allowed={}
    for role,path,pin in members:
        require(type(role) is str and role in ("capture","claim","checkpoint","quarantine")
            and type(path) is type(ROOT) and path == state["mount"]/role and role not in allowed
            and type(pin) is tuple and len(pin)==4,"count_volume_root_membership_changed")
        allowed[role]=pin
    names=tuple(sorted(os.listdir(fd)))
    require(set(names)==set(expected)|set(allowed),"count_volume_root_membership_changed")
    for name in names:
        info=os.stat(name,dir_fd=fd,follow_symlinks=False)
        if name in expected:require(_system_pin(state,info)==expected[name],"count_volume_system_entry_changed")
        else:require(_directory(info)==allowed[name] and info.st_gid==state["root_creation_pin"][3]
            and info.st_dev==state["mount_pin"][0],"count_volume_root_membership_changed")
    require(tuple(sorted(os.listdir(fd)))==names,"count_volume_root_membership_changed")


def _source_volume_before_close(volume,operation,session):
    view=_SOURCE_VIEW_BY_VOLUME.get(volume)
    if view is None:source_production_prepared_volume_binding(volume,operation,session);return
    original=_source_view_record(view);state=original[8]
    require(view not in _SOURCE_VIEW_FAILED,"count_volume_failure_latched")
    # No active permission callback: source/operation scopes may have exited.
    _original_state(state);_check_parents(state);_check_mount(state,state["mount_fd"])
    _source_root_membership(state,state["mount_fd"]);_SOURCE_VIEW_PHASES[view]="CLOSING"


def _source_volume_after_close(volume,state):
    caller=sys._getframe(1)
    require(caller.f_code is _prepare_fresh_volume.__wrapped__.__code__ and caller.f_globals is globals()
        and caller.f_locals.get("state") is state and caller.f_locals.get("capability") is volume
        and caller.f_locals.get("descriptors")==[] and caller.f_locals.get("close_failed") is False,
        "count_volume_factory_required")
    view=_SOURCE_VIEW_BY_VOLUME.get(volume)
    if view is None:return
    original=_source_view_record(view)
    require(original[8] is state and state["phase"]=="CLOSED" and _SOURCE_VIEW_PHASES.get(view)=="CLOSING"
        and view not in _SOURCE_VIEW_FAILED and view not in _SOURCE_VIEW_TERMINALS,"count_volume_not_closed")
    raw=canonical_json({"status":"closed_production_source_volume_only","chunk":1,
        "plan_sha256":state["plan_sha256"],"authority":authority()}).encode()
    # This actual original factory frame is the terminal issuer, not a caller flag.
    _SOURCE_VIEW_TERMINALS[view]=(original,state,raw,sys._getframe(),object())
    _SOURCE_VIEW_PHASES[view]="CLOSED"


def _source_terminal_boundary(state):
    """Check the frozen physical state after the original session has exited."""
    original = _SOURCE_STATES.get(id(state))
    view = next((view for volume, view in _SOURCE_VIEW_BY_VOLUME.items()
        if _SOURCE_MINTED[id(volume)][2] is state), None)
    require(type(original) is tuple and original is _SOURCE_STATE_PINS.get(id(state))
        and original[0] is state and state["operation_origin"] is original[3],
        "count_volume_capability_changed")
    terminal = production_source_volume_terminal_binding(view)
    frozen = _FROZEN.get(id(state))
    operation = _OPERATIONS.get(id(state))
    require(terminal[1] is state and type(frozen) is tuple and frozen[0] is state
        and frozen[1] == hash_payload(_fixed_state(state, source_origin=original))
        and type(operation) is tuple and operation[0] is state
        and operation[1] is original[3] and operation[2] is state["boundary"]
        and state["policy"] == hash_payload(policy())
        and state["source_birth_policy_sha256"] == SOURCE_PRODUCTION_VOLUME_POLICY_SHA256
        == hash_payload(source_production_volume_policy())
        and ROOT.resolve() == ROOT and Path.cwd().resolve() == ROOT,
        "count_volume_capability_changed")
    _tick(state)


@_preparing_entry
def production_source_volume_terminal_binding(view):
    original=_source_view_record(view);terminal=_SOURCE_VIEW_TERMINALS.get(view)
    require(type(terminal) is tuple and len(terminal)==5 and terminal[0] is original
        and terminal[1] is original[8] and terminal[1]["phase"]=="CLOSED"
        and _SOURCE_VIEW_PHASES.get(view)=="CLOSED" and view not in _SOURCE_VIEW_FAILED,
        "count_volume_not_closed")
    frame=terminal[3]
    require(frame.f_code is _source_volume_after_close.__code__ and frame.f_globals is globals()
        and frame.f_locals.get("view") is view and frame.f_locals.get("original") is original
        and frame.f_locals.get("state") is terminal[1],"count_volume_not_closed")
    return terminal



@_preparing_entry
def production_source_volume_for_linking(permission,operation):
    from scripts import capture_short_interest_durable_counts as coordinator
    bound=coordinator.source_permission_binding(permission)
    volume=bound[7][0];view=_SOURCE_VIEW_BY_VOLUME.get(volume)
    record=_source_view_record(view)
    require(record[4] is permission and record[5] is bound and record[6] is operation,
        "count_volume_capability_changed")
    return view


@_preparing_entry
def production_source_volume_linking_binding(view,permission,operation):
    record=_source_view_record(view)
    require(record[4] is permission and record[6] is operation and _SOURCE_VIEW_PHASES.get(view)=="LINKED",
        "count_volume_not_live")
    binding=_SOURCE_VIEW_BINDINGS.get(view)
    require(type(binding) is tuple and binding[0] is view and binding[7] is record[7],"count_volume_capability_changed")
    return binding



@_preparing_entry
def production_source_checkpoint_volume_facts(view):
    view.check();record=_source_view_record(view);state=record[8]
    return (production_source_volume_binding(view,live=True),state["mount_pin"],state["root_creation_pin"],
        state["mount_native"],state["device_node_pin"],state["backing_pin"],
        tuple(state["directories"]),_system_record(state)[1],state["image"].parent,state["device"])


def _install_source_volume_entries():
    reject,reject_code,error_type=require,require.__code__,CountResponseVolumeRefusal
    names=tuple(name for name,value in globals().items() if
        (name.startswith("source_production_") or name.startswith("production_source_volume_")
         or name in ("link_production_source_volume","_source_view_record","_source_record","_source_record_links",
            "production_source_checkpoint_volume_facts")) and callable(value) and hasattr(value,"__code__"))
    originals=tuple((globals()[name],globals()[name].__code__) for name in names)
    static=tuple((name,globals()[name]) for name in ("ROOT","SOURCE_PRODUCTION_NAMESPACE_PREFIX",
        "SOURCE_PRODUCTION_VOLUME_POLICY_SHA256","SOURCE_VOLUME_VIEW_POLICY_SHA256"))
    def body(function,name,seen=None):
        seen=set() if seen is None else seen
        if id(function) in seen:return None
        seen.add(id(function))
        if hasattr(function,"__code__") and function.__code__.co_name==name:return function
        for cell in getattr(function,"__closure__",None) or ():
            value=cell.cell_contents
            if callable(value) and hasattr(value,"__code__"):
                found=body(value,name,seen)
                if found is not None:return found
        return None
    factories=tuple((body(globals()[name],name),name) for name in
        ("link_production_source_volume","production_source_volume_linking_binding"))
    factory_pins=tuple((function,function.__code__) for function,name in factories)
    def recognize(frame,permission,operation):
        return (type(frame) is type(sys._getframe()) and frame.f_globals is globals()
            and all(function.__code__ is code for function,code in factory_pins)
            and any(frame.f_code is code for function,code in factory_pins)
            and frame.f_locals.get("permission") is permission and frame.f_locals.get("operation") is operation)
    recognize_code=recognize.__code__
    failed=set();check=check_code=None
    def poison(value):
        if type(value) is SourceProductionPreparingCountVolume:_SOURCE_FAILED.add(id(value));failed.add(value)
        elif type(value) is ProductionSourceVolumeView:_SOURCE_VIEW_FAILED.add(value);failed.add(value)
        elif type(value) is dict:
            for cap,anchor,state in tuple(_SOURCE_MINTED.values()):
                if state is value:_SOURCE_FAILED.add(id(cap));failed.add(cap)
    original_methods=tuple((method,method.__code__) for cls in (SourceProductionPreparingCountVolume,ProductionSourceVolumeView)
        for method in vars(cls).values() if hasattr(method,"__code__"))
    def wrap(function):
        def guarded(*args,**kwargs):
            value=args[0] if args else None
            try:
                if check.__code__ is not check_code:raise error_type("count_volume_capability_changed")
                check()
                reject(value not in failed if type(value) in (SourceProductionPreparingCountVolume,ProductionSourceVolumeView)
                    else True,"count_volume_failure_latched")
                return function(*args,**kwargs)
            except BaseException:poison(value);raise
        guarded.__name__=function.__name__;return guarded
    for name in names:globals()[name]=wrap(globals()[name])
    for cls,name in ((SourceProductionPreparingCountVolume,"_guarded"),(ProductionSourceVolumeView,"_run")):
        setattr(cls,name,wrap(getattr(cls,name)))
    functions=tuple((name,value,value.__code__) for name,value in tuple(globals().items())
        if (name.startswith("_source_") or name.startswith("source_") or name.startswith("production_source_volume_")
            or name in ("link_production_source_volume","production_source_checkpoint_volume_facts")) and callable(value) and hasattr(value,"__code__"))
    classes=(SourceProductionPreparingCountVolume,ProductionSourceVolumeView)
    methods=tuple((cls,name,value,value.__code__) for cls in classes for name,value in vars(cls).items()
        if hasattr(value,"__code__"))
    properties=tuple((cls,name,value,value.fget.__code__) for cls in classes for name,value in vars(cls).items()
        if isinstance(value,property))
    registries=tuple((name,value) for name,value in globals().items() if name.startswith("_SOURCE_")
        and type(value) in (dict,set))
    # Original wrappers are skipped only to reach the immediate real caller.
    wrapper_codes=set()
    for function,unused in originals:
        wrapper_codes.add(function.__code__)
    wrapper_codes.add(next(item for item in _preparing_entry.__code__.co_consts
        if isinstance(item,type(require.__code__)) and item.co_name=="guarded"))
    wrapper_codes.add(wrap(lambda:None).__code__)
    allowed=set()
    for name,value in tuple(globals().items()):
        if (name.startswith("_source_") or name.startswith("source_") or name.startswith("production_source_volume_")
                or name in ("link_production_source_volume","production_source_checkpoint_volume_facts") or name in ("_source_lock","_check_operation","_fixed_state","_boundary","_original_state")):
            if hasattr(value,"__code__"):allowed.add(value.__code__)
    for function,code in originals:
        for cell in function.__closure__ or ():
            value=cell.cell_contents
            if callable(value) and hasattr(value,"__code__"):allowed.add(value.__code__)
    for cls in classes:
        for value in vars(cls).values():
            if isinstance(value,property):value=value.fget
            if hasattr(value,"__code__"):
                allowed.add(value.__code__)
                for cell in value.__closure__ or ():
                    inner=cell.cell_contents
                    if callable(inner) and hasattr(inner,"__code__"):allowed.add(inner.__code__)
    visited=set()
    def add_original(function):
        if not hasattr(function,"__code__") or function.__globals__ is not globals() or id(function) in visited:return
        visited.add(id(function));allowed.add(function.__code__)
        for cell in function.__closure__ or ():
            inner=cell.cell_contents
            if callable(inner) and hasattr(inner,"__code__"):add_original(inner)
    for name,value in tuple(globals().items()):
        if (name.startswith("_source_") or name.startswith("source_") or name.startswith("production_source_")
                or name=="link_production_source_volume"):add_original(value)
    for cls in classes:
        for value in vars(cls).values():
            add_original(value.fget if isinstance(value,property) else value)
    allowed.add(_prepare_fresh_volume.__wrapped__.__code__)
    queue=list(allowed)
    while queue:
        code=queue.pop()
        for inner in code.co_consts:
            if isinstance(inner,type(require.__code__)) and inner not in allowed:allowed.add(inner);queue.append(inner)
    def caller():
        frame=sys._getframe(2)
        while frame is not None and frame.f_globals is globals() and frame.f_code in wrapper_codes:frame=frame.f_back
        reject(frame is not None and frame.f_globals is globals() and frame.f_code in allowed,
            "count_volume_factory_required")
    caller_code=caller.__code__
    def registered():
        if require is not reject or reject.__code__ is not reject_code or CountResponseVolumeRefusal is not error_type:
            raise error_type("count_volume_capability_changed")
        reject(globals().get("_source_volume_internal_caller") is caller and caller.__code__ is caller_code
            and globals().get("production_source_volume_link_factory_frame") is recognize and recognize.__code__ is recognize_code
            and all(globals().get(name) is value for name,value in static)
            and all(globals().get(name) is function and function.__code__ is code for name,function,code in functions)
            and all(function.__code__ is code for function,code in originals)
            and all(function.__code__ is code for function,code in original_methods)
            and all(vars(cls).get(name) is method and method.__code__ is code for cls,name,method,code in methods)
            and all(vars(cls).get(name) is prop and prop.fget.__code__ is code for cls,name,prop,code in properties)
            and all(globals().get(name) is value for name,value in registries),"count_volume_capability_changed")
    check=registered;check_code=registered.__code__;return registered,caller,recognize


source_volume_entries_registered,_source_volume_internal_caller,production_source_volume_link_factory_frame=_install_source_volume_entries()
