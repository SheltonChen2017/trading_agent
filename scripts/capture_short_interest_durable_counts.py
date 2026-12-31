"""Finite registered source-only count coordinator; no source admission.

The old archive's finite context closes before any new chunk begins.  Its
original closed model is lineage, not a perpetual assertion about old files.
Only this outer factory may issue terminal accounting after every original
source/code/output/storage context and all original-pin audits have closed.
No caller callback, JSON receipt, complete flag or pair closure is authority.
"""
from contextlib import contextmanager
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import _thread
import argparse
import json
import os
from pathlib import Path
import re
import stat
import sys
import time
from types import FrameType

from data.hashing import canonical_json, hash_bytes, hash_payload
from research.short_interest_etf import native_count_recovery_budget as research_budget
from research.short_interest_etf import native_count_epoch_ledger as epoch_model
from research.short_interest_etf import native_count_conservative_readmission as conservative
from scripts import load_short_interest_count_epoch_ledger as archive_loader
from scripts import short_interest_lane_batch_guard as lane
from scripts import short_interest_count_durable_budget as accounting
from scripts import short_interest_count_durable_transport as transport
from scripts import short_interest_count_control_custody as controls
from scripts import short_interest_count_response_custody as responses
from scripts import short_interest_count_response_volume as storage
from scripts import short_interest_closed_count_chunk as reader
from scripts import short_interest_count_negative_custody as negative
from scripts import short_interest_count_transport_union as transport_union
from scripts import short_interest_count_checkpoint as checkpoints
from scripts import short_interest_count_source_authority as source_scope
from scripts import resolve_short_interest_count_run13448 as resolution_reader
from scripts import diagnose_short_interest_body_receipt_custody as antecedent
from scripts import short_interest_native_main_receipt as native_main

ROOT, BRANCH = transport.ROOT, lane.BRANCH
SOURCE_AUTHORITY_SHA256 = "9d67d93ad79657031befd8849659bc20fc5834173d76a569bccb9307347e3a6c"
RUN_PROTOCOL_SHA256 = "0eb57c3e1b7461df5e111709373215b51e913ebafd617da351d199df0b3c1815"
NEGATIVE_PRESERVATION_POLICY_SHA256 = "f07d15287b69920503f936189ef44a297420e3f67948f1029ab39519154a2536"
BASELINE_LEDGER_SHA256 = research_budget.BASELINE_LEDGER_SHA256
MAXIMUM_CHUNK_SECONDS, MAXIMUM_ARCHIVES = 3600, 1
MAXIMUM_WORKERS = 8
DRIVER = "scripts/capture_short_interest_durable_counts.py"
HOLD_REPORT_DIRECTORY = ROOT / "artifacts/short_interest/count_hold_reports"
_ARCHIVES, _ARCHIVE_PLANS, _ARCHIVE_FAILED = {}, {}, set()
_LEASES, _LEASE_FAILED, _LEASE_TERMINALS, _LEASE_PHASES, _LEASE_CLOCKS = {}, set(), {}, {}, {}
_RUNS, _RUN_ORIGINS, _TERMINALS, _TERMINAL_ORIGINS, _TERMINAL_FAILED = {}, {}, {}, {}, set()
_DIRECTORIES, _PRESERVATION_HOLD = {}, {}
_PRESERVATION_LEASES, _NEGATIVE_STATUS, _NEGATIVE_ATTEMPTED = {}, {}, set()
_PRESERVATION_PROFILES = {}
_NEGATIVE_ORIGINS = {}
_NEGATIVE_FINAL_ATTEMPTED = set()
_BLOCKED_OPERATIONS, _RETENTION_ANNOUNCED = set(), set()
_PRESERVATION_FAILURES, _PRESERVATION_FAILURE_ORIGINS = {}, {}
_HOLD_BASELINE = (13992, 23452681, 84005, 4 * 1024 ** 3, 2097152)
_SOURCE_BATCHES, _SOURCE_BATCH_FAILED = {}, set()
_SETTLED_CONTRIBUTIONS, _CONTRIBUTION_ORIGINS = {}, {}
_CHECKPOINT_FACTS, _CHECKPOINT_FACTS_FAILED = {}, set()
_CHECKPOINT_CAPS, _CHECKPOINT_ROUND = {}, {}
_WRITTEN_CHECKPOINTS = {}
_ATTEMPT_SLOTS, _ATTEMPT_BY_TICKET, _RESPONSE_SLOTS = {}, {}, {}
_ATTEMPT_USED, _RESPONSE_USED, _ATTEMPT_RESULTS = set(), set(), {}
_WORKER_RETAINED = {}
_CONSERVATIVE_ARCHIVES, _CONSERVATIVE_ATTEMPTED, _CONSERVATIVE_FAILED = {}, set(), set()
_PREFLIGHTS, _PREFLIGHT_FAILED, _PREFLIGHT_ATTEMPTED, _PREFLIGHT_ENDED = {}, set(), set(), set()
_PREFLIGHT_CLOCKS, _PREFLIGHT_PROFILES = {}, {}
_PREFLIGHT_TERMINALS, _PREFLIGHT_TERMINAL_ISSUERS = {}, {}
_CLOSED_PREFLIGHTS, _CLOSED_PREFLIGHT_BY_CANDIDATE = {}, {}
_CLOSED_PREFLIGHT_ATTEMPTED, _CLOSED_PREFLIGHT_FAILED = set(), set()
_CLOSED_PREFLIGHT_CANDIDATE_FAILED = set()
CONSERVATIVE_PREFLIGHT_SHA256 = "4edb2b0f6e04c3d2c99d43c84494dbe5c2c9039bd9d522ea8184272f9edf1829"
CLOSED_CONSERVATIVE_PREFLIGHT_SHA256 = "18994544eb253291b7b273a87f421139b4f1cf9af478caba293062ab6b9f8189"
CURRENT_CONSERVATIVE_PREFLIGHT_SHA256 = "d3feeebb6faefb7fd3edb26451465c49ef251e88b3da5453b3ac06a045ff66f8"
CURRENT_CLOSED_CONSERVATIVE_PREFLIGHT_SHA256 = "edd46248e7a1e519aacdd42b02d051c1b8909f2d56689c431d1fdf97198a0c9f"
CURRENT_MAIN_ANCHOR = "research/short_interest_etf/specs/native_main_receipt_anchor_20261107_v2.json"
CURRENT_MAIN_ANCHOR_BYTES = 983
CURRENT_MAIN_ANCHOR_SHA256 = "34d6af542bc7c625e4f98579b1450c778a568b327b9a2d0db5f61dccf8405e54"
CURRENT_MAIN_CREATOR = "a9dd0f27e14c052af444be0d0f88304ddf935994"
CURRENT_MAIN_RECEIPT = "61277ebbf211090c2d25ab1bfe2442e70f317c9026f03f9ee1aca3f93a2868ba"
CURRENT_MAIN_PROJECTION = "498285dfb0f5bb970d8f38233f320356b7bc25307c1cc4e8c8dbff485d82f49e"
MAXIMUM_PREFLIGHT_SECONDS = 300
_PREFLIGHT_MAIN_CLASS = native_main.AuthenticatedDurableMainReceipt
_RLOCK_TYPE = type(_thread.RLock())
_CODES = frozenset("""durable_capture_registration_pending durable_capture_exact_root_required
durable_capture_archive_factory_required durable_capture_archive_not_closed
durable_capture_archive_changed durable_capture_archive_capacity durable_capture_archive_baseline
durable_capture_plan_changed durable_capture_lease_factory_required durable_capture_lease_changed
durable_capture_lease_failed durable_capture_lease_not_live durable_capture_lease_not_closed
durable_capture_clock_refused durable_capture_window_exhausted durable_capture_code_changed
durable_capture_terminal_required durable_capture_terminal_changed durable_capture_terminal_reused
durable_capture_candidate_changed durable_capture_member_changed durable_capture_directory_changed
durable_capture_fd_close_failed durable_capture_negative_preservation_pending
durable_capture_unqualified_result durable_capture_retry_exhausted durable_capture_preservation_changed
durable_capture_retention_required durable_capture_START_evidence_required
durable_capture_START_evidence_changed durable_capture_contribution_changed
durable_capture_checkpoint_changed durable_capture_checkpoint_required
durable_capture_worker_slot_changed durable_capture_worker_stage_failed
durable_capture_CLI_arguments_refused durable_capture_hold_report_refused
durable_preflight_registration_pending durable_preflight_conservative_required
durable_preflight_attempt_spent durable_preflight_binding_changed durable_preflight_factory_required
durable_preflight_not_live durable_preflight_failed durable_preflight_Main_required
durable_preflight_Main_changed durable_preflight_code_changed durable_preflight_clock_refused
durable_closed_preflight_pending durable_closed_preflight_factory_required durable_closed_preflight_changed
durable_closed_preflight_not_closed durable_closed_preflight_failed durable_closed_preflight_spent""".split())
_HOLD_CONTRACT_CODES = frozenset((*_CODES, *transport.diagnostics.LOCAL_CONTRACT_CODES,
    *(name for module in (transport, controls, responses, storage, reader, accounting, negative,
        transport_union, checkpoints, source_scope, negative.primitive, negative.immutable,
        negative.creator) for name in module._CODES)))


class DurableCountCaptureRefusal(ValueError): pass


def require(value, code):
    if not value: raise DurableCountCaptureRefusal("REFUSED: " + code)


def authority():
    return {"source_only": True, "transport_accounting_only": True, "source_admitted": False,
        "denominator_admitted": False, "historical_PIT_admitted": False,
        "actual_input_execution_admitted": False, "ready_for_backtest": False,
        "outcome_looks": 0, "qc_attempts": 0, "trading_authority": False}


def code_paths():
    return tuple(sorted(set((*archive_loader.code_paths(), *antecedent.code_paths(), DRIVER,
        "scripts/short_interest_count_durable_budget.py", "scripts/short_interest_count_durable_transport.py",
        "scripts/short_interest_count_control_custody.py", "scripts/short_interest_count_response_custody.py",
        "scripts/short_interest_count_response_volume.py", "scripts/short_interest_closed_count_chunk.py",
        "scripts/short_interest_count_negative_custody.py",
        "scripts/short_interest_count_transport_union.py",
        "scripts/short_interest_count_checkpoint.py",
        "scripts/short_interest_count_source_authority.py",
        "scripts/resolve_short_interest_count_run13448.py",
        "research/short_interest_etf/native_count_run13448_exposure.py",
        "research/short_interest_etf/native_count_recovery_budget.py"))))


def protocol():
    return {"schema": "si-durable-count-capture-v1", "source_authority_sha256": SOURCE_AUTHORITY_SHA256,
        "operator_protocol_sha256": transport.PROTOCOL_SHA256,
        "negative_preservation_policy_sha256": NEGATIVE_PRESERVATION_POLICY_SHA256,
        "checkpoint_policy_sha256": checkpoints.CHECKPOINT_POLICY_SHA256,
        "archive_baseline_sha256": BASELINE_LEDGER_SHA256, "archive_context": "original_closed_before_new_chunk",
        "maximum_chunk_seconds": MAXIMUM_CHUNK_SECONDS, "maximum_archives": MAXIMUM_ARCHIVES,
        "maximum_inflight": 8, "positions_per_chunk": 512, "extra_STARTs_per_chunk": 16,
        "resolved_plan_accounting": "typed_negative_exposure_floor_never_settled_away_first_chunk8_extras_other_chunks16",
        "worker_batch": MAXIMUM_WORKERS,
        "worker_order": "Main_reserve_remote_roster_START_received_dirs_workers_START_GET_received_Main_conditional_response_dirs_workers_pair_join_before_retry",
        "maximum_cumulative_STARTs": 84005, "maximum_cumulative_bytes": 4 * 1024 ** 3,
        "per_file_creation_seconds": 8, "volume_whole_seconds": 3600,
        "directory_width": 6, "payload": "capture", "external_claim": "claim/claim.spent.json",
        "manifest": "all_capture_files_except_self_pinned_separately_original_typed_controls",
        "closed_control": "terminal_intent_only_until_original_outer_finish",
        "negative_preservation": "LIVE_independent_lease_before_claim_or_key_failed_already_received_only_inside_volume_drain",
        "negative_blocker": "fixed_allowlisted_original_failure_and_authenticated_pure_journal_or_explicit_unknown_before_mandatory_no_network_process_retention",
        "hold_report": "max2MiB_content_addressed_owner_only_exclusive_original_parent_directory_and_file_anchors_positive_write_progress_file_directory_parent_fsync_original_inode_exact_readback_terminal_full_stamp_before_stdout_failure_never_releases_retention",
        "negative_final": "once_issued_preservation_manifest_after_wire_drain_all_reserved_debits_unknowns_not_process_closure",
        "remote_START_evidence": "fresh_exact_origin_ref_original_SourceLease_at_most8_exact_ticket_roster_before_START_creator",
        "contribution": "original_reader_snapshot_immediately_after_chunkclosure_before_irreversible_settle_then_original_account7_only",
        "transport_union": "all_original_ordered_contributions_and_pure_original_settlement_journal_no_expired_reader_clock",
        "checkpoint": "provisional_full_original_file_seals_and_same_mounted_epoch_roots_Main_independent_known_EXIT0_required",
        "same_original_mounted_epoch_only": True, "reattach_or_resume": False,
        "bound_antecedent_not_runtime_imported": [antecedent.previous.WRAPPER, antecedent.WRAPPER],
        "code_paths": list(code_paths()), "authority": authority()}


def failure_summary(error):
    if type(error) is DurableCountCaptureRefusal:
        args = BaseException.args.__get__(error, BaseException)
        code = (next((name for name in _CODES if args[0] == "REFUSED: " + name), None)
            if type(args) is tuple and len(args) == 1 and type(args[0]) is str else None)
        return {"category": "local_contract_refusal", "contract_code": code, "errno_name": None}
    for module, name in ((transport, "CountTransportRefusal"), (controls, "CountControlRefusal"),
        (responses, "CountResponseRefusal"), (storage, "CountResponseVolumeRefusal"),
        (reader, "ClosedCountChunkRefusal"), (accounting, "DurableCountBudgetRefusal"),
        (negative, "NegativePreservationRefusal"), (transport_union, "CountTransportUnionRefusal"),
        (checkpoints, "CountCheckpointRefusal"), (source_scope, "CountSourceAuthorityRefusal")):
        if type(error) is getattr(module, name, None):
            detail = module.failure_summary(error)
            if module is source_scope and detail["contract_code"] is None:
                return source_scope.production_failure_summary(error)
            return detail
    for module, name in ((native_main, "NativeMainReceiptRefusal"), (native_main.p, "SupervisionRefusal")):
        if type(error) is getattr(module, name, None):
            args = BaseException.args.__get__(error, BaseException)
            code = (next((item for item in module._CODES if args[0] == "REFUSED: " + item), None)
                if type(args) is tuple and len(args) == 1 and type(args[0]) is str else None)
            return {"category": "local_contract_refusal" if code else "unknown_local_error",
                "contract_code": code, "errno_name": None}
    return transport.failure_summary(error)


def _digest(value): return type(value) is str and re.fullmatch(r"[0-9a-f]{64}", value) is not None


def registered():
    require(all(_digest(value) for value in (SOURCE_AUTHORITY_SHA256, RUN_PROTOCOL_SHA256,
        NEGATIVE_PRESERVATION_POLICY_SHA256, transport.PROTOCOL_SHA256))
        and SOURCE_AUTHORITY_SHA256 == transport.SOURCE_AUTHORITY_SHA256 == source_scope.registered_sha256()
        and hash_payload(transport.policy()) == transport.PROTOCOL_SHA256
        and hash_payload(protocol()) == RUN_PROTOCOL_SHA256
        and NEGATIVE_PRESERVATION_POLICY_SHA256 == negative.PRESERVATION_POLICY_SHA256
        and BASELINE_LEDGER_SHA256 == research_budget.BASELINE_LEDGER_SHA256
        and type(MAXIMUM_CHUNK_SECONDS) is int and MAXIMUM_CHUNK_SECONDS == 3600
        and type(MAXIMUM_ARCHIVES) is int and MAXIMUM_ARCHIVES == 1
        and type(MAXIMUM_WORKERS) is int and MAXIMUM_WORKERS == 8,
        "durable_capture_registration_pending")
    # Check registrations before old replay, new images, claims, keys or HTTP.
    negative._registered(); checkpoints._registered()


def _require_lane_root(root):
    require(type(root) is type(ROOT) and root == ROOT and root.resolve() == root
        and Path.cwd().resolve() == root, "durable_capture_exact_root_required")


class OriginalClosedArchiveToken:
    __slots__ = ("_anchor", "_identity")
    def __init__(self): raise DurableCountCaptureRefusal("REFUSED: durable_capture_archive_factory_required")
    def __repr__(self): return "<OriginalClosedArchiveToken source-only; redacted>"


def _archive_binding(token):
    try:
        saved = _ARCHIVES.get(token) if type(token) is OriginalClosedArchiveToken else None
        require(type(saved) is tuple and len(saved) == 8 and saved[0] is token
            and token._anchor is token._identity is saved and token not in _ARCHIVE_FAILED,
            "durable_capture_archive_changed")
        wrapper, original, model = saved[1:4]
        require(type(wrapper) is archive_loader.RegisteredCountEpochLedger and wrapper._anchor is original
            and type(model) is epoch_model.CountEpochLedger and original[0] is model,
            "durable_capture_archive_changed")
        summary = wrapper.closed_summary(); raw = canonical_json(summary).encode()
        model_parts = model._guard()
        require(raw == saved[4] and hash_bytes(raw) == saved[5]
            and summary["status"] == "closed_offline_source_only_slice"
            and summary["model_ledger_sha256"] == model_parts[4] == BASELINE_LEDGER_SHA256
            and model_parts[1].query_plan is saved[6], "durable_capture_archive_baseline")
        return saved
    except BaseException:
        if type(token) is OriginalClosedArchiveToken: _ARCHIVE_FAILED.add(token)
        raise


def _token_from_original_closed_archive(wrapper):
    require(type(wrapper) is archive_loader.RegisteredCountEpochLedger,
        "durable_capture_archive_factory_required")
    summary = wrapper.closed_summary()  # Genuine producer rejects LIVE/provisional/failed contexts.
    original = wrapper._anchor; model = original[0]
    require(type(model) is epoch_model.CountEpochLedger and summary["model_ledger_sha256"]
        == model.sha256 == BASELINE_LEDGER_SHA256, "durable_capture_archive_baseline")
    require(len(_ARCHIVES) < MAXIMUM_ARCHIVES and not any(row[1] is wrapper for row in _ARCHIVES.values()),
        "durable_capture_archive_capacity")
    value = object.__new__(OriginalClosedArchiveToken); raw = canonical_json(summary).encode()
    anchor = value, wrapper, original, model, raw, hash_bytes(raw), model._parts[1].query_plan, object()
    value._anchor = value._identity = anchor; _ARCHIVES[value] = anchor
    _archive_binding(value); return value


def sourcelease_model(token):
    """Exact closed pure archive model; never a row, input or readiness loader."""
    return _archive_binding(token)[3]


def freeze_recovery_from_archive(token):
    require(not (type(token) is OriginalClosedArchiveToken and token in _CONSERVATIVE_FAILED),
        "durable_capture_plan_changed")
    original = _archive_binding(token)
    require(token not in _ARCHIVE_PLANS and token not in _CONSERVATIVE_ATTEMPTED,
        "durable_capture_plan_changed")
    plan = research_budget.freeze_count_recovery_plan(original[3])
    _ARCHIVE_PLANS[token] = plan; return plan


class _PreflightMainProfile:
    __slots__ = ()
    def __init__(self): raise DurableCountCaptureRefusal("REFUSED: durable_preflight_factory_required")


ORIGINAL_MAIN_V1, CURRENT_MAIN_V2 = (object.__new__(_PreflightMainProfile) for unused in range(2))


def _preflight_profile(profile=None):
    profile = ORIGINAL_MAIN_V1 if profile is None else profile
    require(profile is ORIGINAL_MAIN_V1 or profile is CURRENT_MAIN_V2, "durable_preflight_binding_changed")
    return profile


def _preflight_main_token(profile):
    return native_main.p.LOCAL_MAIN_V1 if _preflight_profile(profile) is ORIGINAL_MAIN_V1 else native_main.p.LOCAL_MAIN_CURRENT_V2


def _preflight_policy_sha(profile, *, closed=False):
    if _preflight_profile(profile) is ORIGINAL_MAIN_V1:
        return CLOSED_CONSERVATIVE_PREFLIGHT_SHA256 if closed else CONSERVATIVE_PREFLIGHT_SHA256
    return CURRENT_CLOSED_CONSERVATIVE_PREFLIGHT_SHA256 if closed else CURRENT_CONSERVATIVE_PREFLIGHT_SHA256


def _preflight_tag(value, profile):
    return value if _preflight_profile(profile) is ORIGINAL_MAIN_V1 else {**value,
        "Main_profile": "current-main-v2", "Main_creator_head": CURRENT_MAIN_CREATOR,
        "Main_anchor_sha256": CURRENT_MAIN_ANCHOR_SHA256}


def _current_main_binding():
    return {"profile": "local-main-current-v2", "anchor": CURRENT_MAIN_ANCHOR,
        "anchor_bytes": CURRENT_MAIN_ANCHOR_BYTES, "anchor_sha256": CURRENT_MAIN_ANCHOR_SHA256,
        "creator_head": CURRENT_MAIN_CREATOR, "receipt_sha256": CURRENT_MAIN_RECEIPT,
        "projection_sha256": CURRENT_MAIN_PROJECTION}



def conservative_preflight_code_paths():
    """The complete existing source closure plus the two custody-only inputs."""
    return tuple(sorted(set((*code_paths(), *native_main.code_paths(),
        "research/short_interest_etf/native_count_conservative_readmission.py"))))


def conservative_preflight_authority():
    return {"source_free_preflight_only": True, "pending_USB_qualification": True,
        "dispatch_authority": False, "credential_authority": False, "claim_authority": False,
        "storage_creation_authority": False, "budget_reservation_authority": False,
        "source_admitted": False, "denominator_admitted": False, "ready_for_backtest": False,
        "provider_HTTP": 0, "credential_reads": 0, "new_claims": 0, "new_STARTs": 0,
        "new_charged_bytes": 0, "outcome_looks": 0, "qc_attempts": 0, "QC_or_Safari": False}


def conservative_preflight_policy(main_profile=None):
    main_profile = _preflight_profile(main_profile)
    value = {"schema": "si-conservative-count-preflight-policy-v1",
        "basis_policy_sha256": conservative.POLICY_SHA256,
        "Main_protocol_sha256": native_main.PROTOCOL_SHA256,
        "Main_native_policy_sha256": native_main.p._policy_sha(native_main._profile()),
        "code_paths": list(conservative_preflight_code_paths()),
        "archive": "original_closed_before_Main_open_never_old_process_or_mounted_epoch_resolution",
        "basis": "one_attempt_original9_reuses_original_plan4_never_second_exposure_or_plan_mint",
        "lifetime_tries": "unchanged_original_exposure_and_plan_algorithms_no_inferred_HTTP_or_coverage",
        "Main": "new_genuine_live_held_receipt_only_no_JSON_no_closed_receipt_reconstruction",
        "code": "full_current_equals_committed_original_held_context_before_Main_through_final_exits",
        "candidate": "original_generator_frame_LIVE_only_permanent_release_and_failure_latches",
        "maximum_seconds_after_Main_open": MAXIMUM_PREFLIGHT_SECONDS,
        "maximum_process_preflights": 1, "authority": conservative_preflight_authority()}
    if main_profile is ORIGINAL_MAIN_V1: return value
    return {**value, "schema": "si-conservative-count-preflight-policy-v2",
        "Main_protocol_sha256": native_main.CURRENT_PROTOCOL_SHA256,
        "Main_native_policy_sha256": native_main.p._policy_sha(_preflight_main_token(main_profile)),
        "Main_binding": _current_main_binding()}


def closed_conservative_preflight_authority():
    return {"finite_source_free_observation_only": True, "pending_USB_qualification": True,
        "source_dispatch_authority": False, "credential_authority": False, "claim_authority": False,
        "storage_creation_authority": False, "budget_reservation_authority": False,
        "budget_release_authority": False, "future_filesystem_custody_claimed": False,
        "actual_future_process_EXIT0_attested": False, "old_process_recreated": False,
        "source_admitted": False, "denominator_admitted": False, "ready_for_backtest": False,
        "provider_HTTP": 0, "credential_reads": 0, "new_claims": 0, "new_STARTs": 0,
        "new_charged_bytes": 0, "outcome_looks": 0, "qc_attempts": 0, "QC_or_Safari": False}


def closed_conservative_preflight_policy(main_profile=None):
    main_profile = _preflight_profile(main_profile)
    value = {"schema": "si-closed-conservative-count-preflight-policy-v1",
        "live_preflight_policy_sha256": CONSERVATIVE_PREFLIGHT_SHA256,
        "basis_policy_sha256": conservative.POLICY_SHA256,
        "Main_protocol_sha256": native_main.PROTOCOL_SHA256,
        "code_paths": list(conservative_preflight_code_paths()),
        "issuer": "exact_original_preflight_generator_after_Main_and_code_context_exits_fresh_final_code_and_original300s_checks",
        "factory": "original_completed_candidate_and_independent_original_terminal_witness_only_no_caller_facts_or_JSON",
        "lineage": "original_basis9_plan_Main_report_current_code_manifest_runtime_and_scope_nonce_immutable_snapshot",
        "later_access": "pure_original_issued_lineage_only_no_expired_Main_code_guard_clock_or_filesystem_callbacks",
        "live_candidate": "unchanged_ends_permanently_on_context_release_never_reopened_or_extended",
        "scope": "finite_past_observation_not_perpetual_filesystem_custody_or_future_process_exit_or_source_permission",
        "maximum_seconds": MAXIMUM_PREFLIGHT_SECONDS, "maximum_process_observations": 1,
        "authority": closed_conservative_preflight_authority()}
    if main_profile is ORIGINAL_MAIN_V1: return value
    return {**value, "schema": "si-closed-conservative-count-preflight-policy-v2",
        "live_preflight_policy_sha256": _preflight_policy_sha(main_profile),
        "Main_protocol_sha256": native_main.CURRENT_PROTOCOL_SHA256,
        "Main_binding": _current_main_binding()}


def _closed_preflight_registered(main_profile=None):
    main_profile = _preflight_profile(main_profile); _preflight_registered(main_profile)
    expected = _preflight_policy_sha(main_profile, closed=True)
    require(_digest(expected)
        and hash_payload(closed_conservative_preflight_policy(main_profile)) == expected,
        "durable_closed_preflight_pending")
    require(ClosedConservativeCountObservation is _CLOSED_PREFLIGHT_CLASS
        and _ConservativePreflightTerminal is _PREFLIGHT_TERMINAL_CLASS
        and ConservativeCountPreflight is _PREFLIGHT_CANDIDATE_CLASS,
        "durable_closed_preflight_factory_required")
    require(vars(_CLOSED_PREFLIGHT_CLASS).get("public_summary") is _CLOSED_PREFLIGHT_SUMMARY_FUNCTION
        and _CLOSED_PREFLIGHT_SUMMARY_FUNCTION.__code__ is _CLOSED_PREFLIGHT_SUMMARY_CODE
        and vars(_PREFLIGHT_CANDIDATE_CLASS).get("public_summary") is _PREFLIGHT_CANDIDATE_SUMMARY_FUNCTION
        and _PREFLIGHT_CANDIDATE_SUMMARY_FUNCTION.__code__ is _PREFLIGHT_CANDIDATE_SUMMARY_CODE,
        "durable_closed_preflight_factory_required")
    require(_issue_preflight_terminal is _PREFLIGHT_TERMINAL_ISSUER_FUNCTION
        and _issue_preflight_terminal.__code__ is _PREFLIGHT_TERMINAL_ISSUER_CODE
        and freeze_closed_conservative_count_observation is _CLOSED_PREFLIGHT_FACTORY_FUNCTION
        and freeze_closed_conservative_count_observation.__code__ is _CLOSED_PREFLIGHT_FACTORY_CODE,
        "durable_closed_preflight_factory_required")


def _preflight_producers():
    return (conservative.freeze_conservative_count_basis, conservative.conservative_basis_binding,
        native_main.load_registered, native_main.load_registered.__wrapped__,
        native_main.AuthenticatedDurableMainReceipt.validate,
        native_main.AuthenticatedDurableMainReceipt.public_summary, _preflight_birth, _bind_preflight_birth, _preflight_profile)




def _preflight_registered(main_profile=None):
    main_profile = _preflight_profile(main_profile); conservative._registered()
    expected = _preflight_policy_sha(main_profile)
    require(_digest(expected)
        and hash_payload(conservative_preflight_policy(main_profile)) == expected
        and type(MAXIMUM_PREFLIGHT_SECONDS) is int and MAXIMUM_PREFLIGHT_SECONDS == 300,
        "durable_preflight_registration_pending")
    require(native_main.AuthenticatedDurableMainReceipt is _PREFLIGHT_MAIN_CLASS,
        "durable_preflight_Main_changed")
    require(len(_preflight_producers()) == len(_PREFLIGHT_PRODUCERS) and all(value is original and value.__code__ is code for value, (original, code)
        in zip(_preflight_producers(), _PREFLIGHT_PRODUCERS)), "durable_preflight_binding_changed")


def freeze_conservative_recovery_from_archive(token):
    """One pure allocation after original archive closure; no source permission."""
    try:
        require(type(token) is OriginalClosedArchiveToken and token not in _CONSERVATIVE_FAILED,
            "durable_preflight_failed")
        _preflight_registered(); archive = _archive_binding(token)
        require(token not in _CONSERVATIVE_ATTEMPTED and token not in _ARCHIVE_PLANS,
            "durable_preflight_attempt_spent")
        _CONSERVATIVE_ATTEMPTED.add(token)  # Before either genuine upstream mint.
        basis = conservative.freeze_conservative_count_basis(archive[3])
        bound = conservative.conservative_basis_binding(basis)
        require(len(bound) == 9 and bound[2] is archive[3] and len(bound[4]._parts) == 9
            and bound[4]._parts[1] is archive[3] and bound[4]._parts[8] is bound[3],
            "durable_preflight_conservative_required")
        plan = bound[4]  # The pure basis ALREADY minted this exact plan once.
        record = token, archive, basis, bound, plan, sys._getframe(), object()
        _CONSERVATIVE_ARCHIVES[token] = record; _ARCHIVE_PLANS[token] = plan
        _conservative_archive_binding(token, basis); return basis
    except BaseException:
        if type(token) is OriginalClosedArchiveToken: _CONSERVATIVE_FAILED.add(token)
        raise


def _conservative_archive_binding(token, basis):
    try:
        require(type(token) is OriginalClosedArchiveToken and token not in _CONSERVATIVE_FAILED,
            "durable_preflight_failed")
        record = _CONSERVATIVE_ARCHIVES.get(token)
        require(type(record) is tuple and len(record) == 7 and record[0] is token
            and token in _CONSERVATIVE_ATTEMPTED and _archive_binding(token) is record[1]
            and type(basis) is conservative.ConservativeCountRecoveryBasis and record[2] is basis
            and conservative.conservative_basis_binding(basis) is record[3]
            and record[3][2] is record[1][3] and record[3][4] is record[4]
            and _ARCHIVE_PLANS.get(token) is record[4], "durable_preflight_binding_changed")
        frame = record[5]
        require(type(frame) is FrameType and frame.f_code is freeze_conservative_recovery_from_archive.__code__
            and frame.f_globals is globals() and frame.f_locals.get("token") is token
            and frame.f_locals.get("archive") is record[1] and frame.f_locals.get("basis") is basis
            and frame.f_locals.get("bound") is record[3] and frame.f_locals.get("record") is record,
            "durable_preflight_factory_required")
        return record
    except BaseException:
        if type(token) is OriginalClosedArchiveToken: _CONSERVATIVE_FAILED.add(token)
        raise


class ConservativeCountPreflight:
    """A LIVE custody-only candidate; no lease, budget or filesystem authority."""
    __slots__ = ("_anchor", "_identity")
    def __init__(self): raise DurableCountCaptureRefusal("REFUSED: durable_preflight_factory_required")
    def public_summary(self): return json.loads(conservative_count_preflight_binding(self)[11])


_PREFLIGHT_CANDIDATE_CLASS = ConservativeCountPreflight
_PREFLIGHT_CANDIDATE_SUMMARY_FUNCTION = ConservativeCountPreflight.public_summary
_PREFLIGHT_CANDIDATE_SUMMARY_CODE = ConservativeCountPreflight.public_summary.__code__


class _ConservativePreflightTerminal:
    __slots__ = ()
    def __init__(self): raise DurableCountCaptureRefusal("REFUSED: durable_closed_preflight_factory_required")


_PREFLIGHT_TERMINAL_CLASS = _ConservativePreflightTerminal


def _preflight_birth(record):
    """Original immutable selector lineage; no source/expired Main callbacks."""
    require(type(record) is tuple and len(record) == 16, "durable_preflight_binding_changed")
    birth = _PREFLIGHT_PROFILES.get(record[14]); frame = record[15]
    require(type(birth) is tuple and len(birth) == 5 and birth[0] is record[14]
        and birth[1] is record and birth[3] is frame and type(birth[4]) is object
        and type(frame) is FrameType and frame.f_code is _CONSERVATIVE_PREFLIGHT_CODE
        and frame.f_globals is globals() and frame.f_locals.get("record") is record
        and frame.f_locals.get("scope") is record[14]
        and frame.f_locals.get("main_profile") is birth[2], "durable_preflight_binding_changed")
    profile = _preflight_profile(birth[2]); main = record[5]
    require(type(main) is _PREFLIGHT_MAIN_CLASS and main._anchor is record[6]
        and native_main.p._profile_of(main) is _preflight_main_token(profile), "durable_preflight_Main_changed")
    if profile is CURRENT_MAIN_V2:
        report = json.loads(record[12]); anchor = record[6]
        require(type(anchor) is tuple and len(anchor) == 4 and anchor[0] is main,
            "durable_preflight_Main_changed")
        loaded = anchor[2]
        require(type(loaded) is native_main._Loaded and type(loaded.anchor_holder.raw) is bytes
            and len(loaded.anchor_holder.raw) == CURRENT_MAIN_ANCHOR_BYTES
            and hash_bytes(loaded.anchor_holder.raw) == CURRENT_MAIN_ANCHOR_SHA256
            and report.get("storage_profile") == "local-main-current-v2"
            and report.get("runtime_head") == CURRENT_MAIN_CREATOR
            and report.get("receipt_sha256") == CURRENT_MAIN_RECEIPT
            and report.get("projection_sha256") == CURRENT_MAIN_PROJECTION,
            "durable_preflight_Main_changed")
    return profile


def _bind_preflight_birth(record, main_profile):
    frame = sys._getframe(1)
    require(frame is record[15] and frame.f_code is _CONSERVATIVE_PREFLIGHT_CODE and frame.f_globals is globals()
        and frame.f_locals.get("main_profile") is main_profile
        and _PREFLIGHTS.get(id(record[0])) is record and record[14] not in _PREFLIGHT_PROFILES,
        "durable_preflight_factory_required")
    _PREFLIGHT_PROFILES[record[14]] = record[14], record, _preflight_profile(main_profile), frame, object()
    _preflight_birth(record)



_PREFLIGHT_PRODUCERS = tuple((value, value.__code__) for value in _preflight_producers())


def _preflight_finite_lineage(record):
    """Pure original facts; never consult the ended Main or source callbacks."""
    archive = _conservative_archive_binding(record[1], record[3])
    require(archive is record[2] and archive[3] is record[4]
        and record[4][4] is _ARCHIVE_PLANS.get(record[1]), "durable_closed_preflight_changed")
    profile = _preflight_birth(record)
    live, main = json.loads(record[11]), json.loads(record[12])
    manifest = record[9]
    require(type(record[11]) is bytes and canonical_json(live).encode() == record[11]
        and type(record[12]) is bytes and canonical_json(main).encode() == record[12]
        and type(manifest) is tuple and manifest == tuple(sorted(manifest))
        and tuple(name for name, unused in manifest) == conservative_preflight_code_paths()
        and live["basis_sha256"] == record[3].sha256
        and live["plan_sha256"] == record[4][4].sha256
        and live["Main_receipt_sha256"] == main["receipt_sha256"]
        and live["runtime_head"] == record[10]
        and live["code_identity_sha256"] == _code_identity(record[10], manifest)
        and live["policy_sha256"] == _preflight_policy_sha(profile),
        "durable_closed_preflight_changed")
    return (archive, record[4], record[4][4], manifest, record[10], live["actual_remote"], record[11], record[12])


def _issue_preflight_terminal(record, finite_lineage, main_exit_witness, code_exit_witness):
    """Only the original successful generator tail can issue this witness."""
    frame = sys._getframe(1); local = frame.f_locals
    require(type(frame) is FrameType and frame.f_code is _CONSERVATIVE_PREFLIGHT_CODE
        and frame.f_globals is globals() and local.get("record") is record
        and local.get("candidate") is record[0] and local.get("scope") is record[14]
        and local.get("finite_lineage") is finite_lineage
        and local.get("main_exit_witness") is main_exit_witness
        and local.get("code_exit_witness") is code_exit_witness
        and type(main_exit_witness) is object and type(code_exit_witness) is object
        and main_exit_witness is not code_exit_witness,
        "durable_closed_preflight_factory_required")
    require(_PREFLIGHTS.get(id(record[0])) is record and record[0]._anchor is record[0]._identity is record
        and record[14] in _PREFLIGHT_ENDED and id(record[0]) not in _PREFLIGHT_FAILED
        and id(record[0]) not in _PREFLIGHT_TERMINALS, "durable_closed_preflight_not_closed")
    current = _preflight_finite_lineage(record)
    require(all(a is b for a, b in zip(current[:4], finite_lineage[:4]))
        and current[4:] == finite_lineage[4:], "durable_closed_preflight_changed")
    _preflight_window(record)  # Original 300s check follows every final snapshot operation.
    witness = object.__new__(_PREFLIGHT_TERMINAL_CLASS)
    terminal = (witness, record, frame, finite_lineage, tuple(record[13]),
        main_exit_witness, code_exit_witness, object(), sys._getframe())
    _PREFLIGHT_TERMINAL_ISSUERS[id(witness)] = terminal
    _PREFLIGHT_TERMINALS[id(record[0])] = terminal
    return witness


_PREFLIGHT_TERMINAL_ISSUER_FUNCTION = _issue_preflight_terminal
_PREFLIGHT_TERMINAL_ISSUER_CODE = _issue_preflight_terminal.__code__


def _preflight_terminal_binding(candidate):
    require(type(candidate) is _PREFLIGHT_CANDIDATE_CLASS, "durable_closed_preflight_factory_required")
    record = _PREFLIGHTS.get(id(candidate)); terminal = _PREFLIGHT_TERMINALS.get(id(candidate))
    require(type(record) is tuple and len(record) == 16 and record[0] is candidate
        and candidate._anchor is candidate._identity is record
        and type(terminal) is tuple and len(terminal) == 9 and terminal[1] is record,
        "durable_closed_preflight_not_closed")
    witness, unused_record, frame, finite_lineage, ticks, main_exit, code_exit, nonce, issuer = terminal
    require(type(witness) is _PREFLIGHT_TERMINAL_CLASS
        and _PREFLIGHT_TERMINAL_ISSUERS.get(id(witness)) is terminal
        and type(frame) is FrameType and frame is record[15]
        and frame.f_code is _CONSERVATIVE_PREFLIGHT_CODE and frame.f_globals is globals(),
        "durable_closed_preflight_factory_required")
    require(type(issuer) is FrameType and issuer.f_code is _PREFLIGHT_TERMINAL_ISSUER_CODE
        and issuer.f_globals is globals() and issuer.f_locals.get("terminal") is terminal
        and issuer.f_locals.get("witness") is witness and issuer.f_locals.get("record") is record
        and issuer.f_locals.get("frame") is frame and issuer.f_locals.get("finite_lineage") is finite_lineage
        and issuer.f_locals.get("main_exit_witness") is main_exit
        and issuer.f_locals.get("code_exit_witness") is code_exit,
        "durable_closed_preflight_factory_required")
    local = frame.f_locals
    require(local.get("candidate") is candidate and local.get("record") is record
        and local.get("terminal_witness") is witness and local.get("finite_lineage") is finite_lineage
        and local.get("main_exit_witness") is main_exit and local.get("code_exit_witness") is code_exit
        and local.get("scope") is record[14] and record[14] in _PREFLIGHT_ENDED
        and type(main_exit) is object and type(code_exit) is object and main_exit is not code_exit
        and type(nonce) is object and type(ticks) is tuple and len(ticks) == 2
        and all(type(tick) in (int, float) for tick in ticks)
        and 0 <= ticks[0] <= ticks[1] <= 2 ** 53 and ticks[1] - ticks[0] <= MAXIMUM_PREFLIGHT_SECONDS
        and tuple(record[13]) == ticks, "durable_closed_preflight_changed")
    current = _preflight_finite_lineage(record)
    require(all(a is b for a, b in zip(current[:4], finite_lineage[:4]))
        and current[4:] == finite_lineage[4:], "durable_closed_preflight_changed")
    return terminal


class ClosedConservativeCountObservation:
    """Finite completed lineage, never a live Main getter or source authority."""
    __slots__ = ("_anchor", "_identity")
    def __init__(self): raise DurableCountCaptureRefusal("REFUSED: durable_closed_preflight_factory_required")
    def public_summary(self): return json.loads(closed_conservative_count_observation_binding(self)[4])


_CLOSED_PREFLIGHT_CLASS = ClosedConservativeCountObservation
_CLOSED_PREFLIGHT_SUMMARY_FUNCTION = ClosedConservativeCountObservation.public_summary
_CLOSED_PREFLIGHT_SUMMARY_CODE = ClosedConservativeCountObservation.public_summary.__code__


def _closed_preflight_summary(terminal):
    lineage = terminal[3]; live, main = json.loads(lineage[6]), json.loads(lineage[7])
    profile = _preflight_birth(terminal[1])
    return _preflight_tag({"schema": "si-closed-conservative-count-preflight-observation-v1" if profile is ORIGINAL_MAIN_V1 else "si-closed-conservative-count-preflight-observation-v2",
        "status": "closed_finite_source_free_observation", "context_closure": "Main_and_code_contexts_closed",
        "policy_sha256": _preflight_policy_sha(profile, closed=True),
        "live_preflight_policy_sha256": _preflight_policy_sha(profile),
        "basis_sha256": live["basis_sha256"], "plan_sha256": live["plan_sha256"],
        "Main_receipt_sha256": main["receipt_sha256"], "Main_projection_sha256": main["projection_sha256"],
        "Main_report_sha256": hash_bytes(lineage[7]), "code_identity_sha256": live["code_identity_sha256"],
        "code_manifest_sha256": hash_payload(lineage[3]), "runtime_head": lineage[4], "actual_remote": lineage[5],
        "authority": closed_conservative_preflight_authority()}, profile)


def closed_conservative_count_observation_binding(value):
    try:
        require(type(value) is _CLOSED_PREFLIGHT_CLASS, "durable_closed_preflight_factory_required")
        row = _CLOSED_PREFLIGHTS.get(id(value))
        require(type(row) is tuple and len(row) == 8 and row[0] is value
            and value._anchor is value._identity is row, "durable_closed_preflight_changed")
        _closed_preflight_registered(_preflight_birth(row[2][1]))
        require(id(value) not in _CLOSED_PREFLIGHT_FAILED
            and id(row[1]) not in _CLOSED_PREFLIGHT_CANDIDATE_FAILED, "durable_closed_preflight_failed")
        require(_CLOSED_PREFLIGHT_BY_CANDIDATE.get(id(row[1])) is row
            and id(row[1]) in _CLOSED_PREFLIGHT_ATTEMPTED
            and _preflight_terminal_binding(row[1]) is row[2]
            and row[3] is row[2][3], "durable_closed_preflight_changed")
        frame = row[7]
        require(type(frame) is FrameType and frame.f_code is _CLOSED_PREFLIGHT_FACTORY_CODE
            and frame.f_globals is globals() and frame.f_locals.get("value") is value
            and frame.f_locals.get("row") is row and frame.f_locals.get("candidate") is row[1]
            and frame.f_locals.get("terminal") is row[2], "durable_closed_preflight_factory_required")
        raw = canonical_json(_closed_preflight_summary(row[2])).encode()
        require(type(row[4]) is bytes and row[4] == raw and hash_bytes(raw) == row[5],
            "durable_closed_preflight_changed")
        return row
    except BaseException:
        original = _CLOSED_PREFLIGHTS.get(id(value))
        if type(original) is tuple and len(original) == 8 and original[0] is value:
            _CLOSED_PREFLIGHT_FAILED.add(id(value))
        raise


def freeze_closed_conservative_count_observation(candidate):
    """Consume only an original completed candidate; no caller closure facts."""
    try:
        require(type(candidate) is _PREFLIGHT_CANDIDATE_CLASS, "durable_closed_preflight_factory_required")
        require(id(candidate) not in _CLOSED_PREFLIGHT_CANDIDATE_FAILED, "durable_closed_preflight_failed")
        terminal = _preflight_terminal_binding(candidate)
        _closed_preflight_registered(_preflight_birth(terminal[1]))
        require(id(candidate) not in _CLOSED_PREFLIGHT_ATTEMPTED and not _CLOSED_PREFLIGHTS,
            "durable_closed_preflight_spent")
        _CLOSED_PREFLIGHT_ATTEMPTED.add(id(candidate))
        raw = canonical_json(_closed_preflight_summary(terminal)).encode()
        value = object.__new__(_CLOSED_PREFLIGHT_CLASS)
        row = value, candidate, terminal, terminal[3], raw, hash_bytes(raw), object(), sys._getframe()
        value._anchor = value._identity = row
        _CLOSED_PREFLIGHTS[id(value)] = row; _CLOSED_PREFLIGHT_BY_CANDIDATE[id(candidate)] = row
        closed_conservative_count_observation_binding(value); return value
    except BaseException:
        original = _PREFLIGHTS.get(id(candidate))
        if type(original) is tuple and len(original) == 16 and original[0] is candidate:
            _CLOSED_PREFLIGHT_CANDIDATE_FAILED.add(id(candidate))
        raise


_CLOSED_PREFLIGHT_FACTORY_FUNCTION = freeze_closed_conservative_count_observation
_CLOSED_PREFLIGHT_FACTORY_CODE = freeze_closed_conservative_count_observation.__code__


def _preflight_window(record):
    clock = record[13]
    original = _PREFLIGHT_CLOCKS.get(record[14])
    frame = record[15]
    require(type(frame) is FrameType and frame.f_code is _CONSERVATIVE_PREFLIGHT_CODE
        and frame.f_globals is globals() and frame.f_locals.get("record") is record
        and frame.f_locals.get("scope") is record[14], "durable_preflight_clock_refused")
    origin = frame.f_locals.get("clock_origin")
    require(type(origin) is tuple and len(origin) == 5 and origin[0] is clock
        and frame.f_locals.get("clock") is clock and frame.f_locals.get("began") == origin[1],
        "durable_preflight_clock_refused")
    require(type(original) is tuple and len(original) == 5 and original[0] is clock
        and type(clock) is list and len(clock) == 2 and clock[0] == original[1]
        and clock[1] == original[2] and time.monotonic is original[3]
        and original[1] == origin[1] and original[3] is origin[2] and original[4] is origin[3]
        and getattr(time.monotonic, "__code__", None) is original[4], "durable_preflight_clock_refused")
    now = original[3]()
    require(type(now) in (int, float)
        and 0 <= clock[0] <= clock[1] <= now <= 2 ** 53
        and now - clock[0] <= MAXIMUM_PREFLIGHT_SECONDS, "durable_preflight_clock_refused")
    clock[1] = now
    _PREFLIGHT_CLOCKS[record[14]] = clock, original[1], now, original[3], original[4]


def conservative_count_preflight_binding(value):
    try:
        require(type(value) is ConservativeCountPreflight, "durable_preflight_factory_required")
        record = _PREFLIGHTS.get(id(value))
        require(type(record) is tuple and len(record) == 16 and record[0] is value
            and value._anchor is value._identity is record, "durable_preflight_binding_changed")
        require(id(value) not in _PREFLIGHT_FAILED, "durable_preflight_failed")
        require(record[14] not in _PREFLIGHT_ENDED, "durable_preflight_not_live")
        frame = record[15]
        require(type(frame) is FrameType and frame.f_code is _CONSERVATIVE_PREFLIGHT_CODE and frame.f_globals is globals()
            and frame.f_locals.get("candidate") is value and frame.f_locals.get("record") is record
            and frame.f_locals.get("main") is record[5] and frame.f_locals.get("code") is record[7],
            "durable_preflight_factory_required")
        profile = _preflight_birth(record); _preflight_registered(profile); _preflight_window(record)
        require(_conservative_archive_binding(record[1], record[3]) is record[2]
            and record[2][3] is record[4], "durable_preflight_binding_changed")
        require(type(record[5]) is _PREFLIGHT_MAIN_CLASS
            and record[5]._anchor is record[6], "durable_preflight_Main_required")
        record[5].validate()
        require(canonical_json(record[5].public_summary()).encode() == record[12],
            "durable_preflight_Main_changed")
        record[8].check(); record[7].check()
        require(type(record[9]) is tuple and tuple(sorted(record[9])) == record[9]
            and tuple(name for name, unused in record[9]) == conservative_preflight_code_paths()
            and _code_identity(record[10], record[9]) == json.loads(record[11])["code_identity_sha256"],
            "durable_preflight_code_changed")
        _preflight_window(record); return record
    except BaseException:
        if type(value) is ConservativeCountPreflight and id(value) in _PREFLIGHTS:
            _PREFLIGHT_FAILED.add(id(value))
        raise


@contextmanager
def prepare_conservative_count_preflight(token, basis, *, root, runtime_head, actual_remote,
        complete_code_manifest, main_profile=None):
    """The original archive must already be closed before Main is opened.

    No budget is opened, ticket reserved, namespace created or source lease
    issued. Releasing either held context permanently ends this candidate.
    """
    main_profile = _preflight_profile(main_profile)
    _preflight_registered(main_profile); _require_lane_root(root)
    archive = _conservative_archive_binding(token, basis)
    require(token not in _PREFLIGHT_ATTEMPTED and not _PREFLIGHTS,
        "durable_preflight_attempt_spent")
    require(type(complete_code_manifest) is dict
        and all(type(name) is str for name in complete_code_manifest)
        and tuple(sorted(complete_code_manifest))
        == conservative_preflight_code_paths() and all(_digest(item) for item in complete_code_manifest.values()),
        "durable_preflight_code_changed")
    manifest = tuple(sorted(complete_code_manifest.items()))
    guard = lane.LaneGuard(root, expected_head=runtime_head, expected_remote=actual_remote)
    _PREFLIGHT_ATTEMPTED.add(token); candidate = None; scope = object()
    try:
        guard.refresh()
        with archive_loader.count.old.cache.HeldFiles(tuple(root / name for name, unused in manifest),
                protected=False, boundary=guard.check) as code:
            _audit_code(root, guard, manifest, code)
            began = time.monotonic(); clock = [began, began]
            require(type(began) in (int, float) and 0 <= began <= 2 ** 53,
                "durable_preflight_clock_refused")
            clock_origin = clock, began, time.monotonic, getattr(time.monotonic, "__code__", None), object()
            _PREFLIGHT_CLOCKS[scope] = clock, began, began, clock_origin[2], clock_origin[3]
            main_context = (native_main.load_registered(runtime_head, actual_remote) if main_profile is ORIGINAL_MAIN_V1
                else native_main.load_registered(runtime_head, actual_remote, profile=_preflight_main_token(main_profile)))
            with main_context as main:
                require(type(main) is _PREFLIGHT_MAIN_CLASS,
                    "durable_preflight_Main_required")
                main.validate(); raw_main = canonical_json(main.public_summary()).encode()
                report = _preflight_tag({"schema": "si-conservative-count-preflight-v1" if main_profile is ORIGINAL_MAIN_V1 else "si-conservative-count-preflight-v2", "status": "LIVE_source_free_candidate",
                    "basis_sha256": basis.sha256, "plan_sha256": archive[4].sha256,
                    "Main_receipt_sha256": json.loads(raw_main)["receipt_sha256"],
                    "code_identity_sha256": _code_identity(runtime_head, manifest),
                    "runtime_head": runtime_head, "actual_remote": actual_remote,
                    "policy_sha256": _preflight_policy_sha(main_profile),
                    "authority": conservative_preflight_authority()}, main_profile)
                candidate = object.__new__(ConservativeCountPreflight)
                record = (candidate, token, archive, basis, archive[3], main, main._anchor, code, guard,
                    manifest, runtime_head, canonical_json(report).encode(), raw_main, clock, scope, sys._getframe())
                candidate._anchor = candidate._identity = record; _PREFLIGHTS[id(candidate)] = record
                _bind_preflight_birth(record, main_profile)
                conservative_count_preflight_binding(candidate)
                try:
                    yield candidate
                    conservative_count_preflight_binding(candidate)
                    finite_lineage = _preflight_finite_lineage(record)
                finally:
                    _PREFLIGHT_ENDED.add(scope)
                code.check(); guard.refresh(); _preflight_window(record)
            main_exit_witness = object()
            code.check(); guard.refresh(); _preflight_window(record)
        code_exit_witness = object()
        _audit_code(root, guard, manifest); _preflight_window(record)
        terminal_witness = _issue_preflight_terminal(record, finite_lineage, main_exit_witness, code_exit_witness)
    except BaseException:
        _PREFLIGHT_ENDED.add(scope)
        if candidate is not None: _PREFLIGHT_FAILED.add(id(candidate))
        raise


_CONSERVATIVE_PREFLIGHT_CODE = prepare_conservative_count_preflight.__wrapped__.__code__


def load_registered_closed_archive(root, *, runtime_head, actual_remote, complete_code_manifest):
    registered()  # Before old archive replay, new namespace, key or claim.
    with archive_loader.load_registered_count_epoch_ledger(root, runtime_head=runtime_head,
            actual_remote=actual_remote, complete_code_manifest=complete_code_manifest) as loaded:
        require(type(loaded) is archive_loader.RegisteredCountEpochLedger,
            "durable_capture_archive_factory_required")
    return _token_from_original_closed_archive(loaded)


def _drain_fds(fds):
    failed = False
    while fds:
        try: os.close(fds.pop())
        except BaseException: failed = True
    require(not failed, "durable_capture_fd_close_failed")


def _manifest_shape(manifest):
    require(type(manifest) is dict and tuple(sorted(manifest)) == code_paths()
        and all(type(key) is str and _digest(value) for key, value in manifest.items()),
        "durable_capture_code_changed")
    return tuple(sorted(manifest.items()))


def _code_identity(head, manifest):
    return hash_payload({"git_commit": head,
        "files": [{"path": name, "sha256": digest} for name, digest in manifest]})


def _audit_code(root, guard, manifest, held=None):
    guard.refresh(); stamps = []
    for name, digest in manifest:
        path = root / name
        if held is None:
            with archive_loader.count.old.cache.HeldFiles((path,), protected=False, boundary=guard.check) as file:
                raw = file.read(path, 8 * 1024 ** 2)
                committed = archive_loader.count.old.cache._git(root, ["show", guard.binding()[1] + ":" + name], guard)
                require(hash_bytes(raw) == hash_bytes(committed) == digest, "durable_capture_code_changed")
                file.check(); stamps.append((path, archive_loader.snapshot._file_stamp(path.lstat())))
        else:
            raw = held.read(path, 8 * 1024 ** 2)
            committed = archive_loader.count.old.cache._git(root, ["show", guard.binding()[1] + ":" + name], guard)
            require(hash_bytes(raw) == hash_bytes(committed) == digest, "durable_capture_code_changed")
            stamps.append((path, archive_loader.snapshot._file_stamp(path.lstat())))
    if held is not None: held.check()
    guard.refresh()
    for path, original in stamps:
        guard.check()
        require(archive_loader.snapshot._file_stamp(path.lstat()) == original, "durable_capture_code_changed")


# Separate source-free preparation.  The legacy source policy/052 entry and
# every existing Main proof retain their original meanings and hashes.
PREPARING_PROTOCOL_SHA256 = "84446e96f66199da1eb57267e14079b67a70307d2e16b32cc656b7f16a5a4278"
MAXIMUM_PREPARING_SESSIONS = 1
_PREPARING_CODES = frozenset("durable_preparing_factory durable_preparing_changed durable_preparing_phase durable_preparing_failed durable_preparing_spent durable_preparing_floor durable_preparing_pending".split())
_CODES = _CODES | _PREPARING_CODES


def preparing_authority():
    return {"source_free_preparation_only": True, "source_dispatch_authority": False,
        "budget_reservation_authority": False, "source_claim_authority": False,
        "credential_authority": False, "START_authority": False, "HTTP_authority": False,
        "source_admitted": False, "ready_for_backtest": False, "production_lifecycle_issued": False,
        "new_STARTs": 0, "new_claims": 0, "provider_HTTP": 0, "credential_reads": 0,
        "new_charged_bytes": 0, "qc_attempts": 0}


def preparing_policy():
    return {"schema": "si-count-source-free-preparing-session-v1", "root": str(ROOT), "branch": BRANCH,
        "decision": "SI-DEC-20261107-18", "authority_id": "SI-AUTH-20261107-01",
        "conservative_policy_sha256": conservative.POLICY_SHA256,
        "legacy_operator_protocol_sha256": transport.PROTOCOL_SHA256,
        "code_paths": list(conservative_preflight_code_paths()), "maximum_seconds": 3600,
        "maximum_sessions": MAXIMUM_PREPARING_SESSIONS,
        "original_basis": "same_closed_archive_genuine_basis9_original_plan9_no_second_mint",
        "permanent_unknown_STARTs": 8, "permanent_unknown_bytes": 16 * 1024 ** 2,
        "initial_START_upper_bound": 14000, "initial_byte_upper_bound": 40229897,
        "remaining_START_upper_bound": 70005, "remaining_byte_upper_bound": 4254737399,
        "maximum_cumulative_STARTs": 84005, "maximum_cumulative_bytes": 4 * 1024 ** 3,
        "chunk_extra_limits": "first8_later16", "budget": "not_opened_or_exposed",
        "operation": "separate_PreparingCountOperation_no_CountSourceLease_or_LIVE_operation",
        "state": "original_private_birth_PREPARING_only_then_CLOSED_or_permanent_FAILED_no_activation",
        "storage": "separate_original_prepared_volume_and_readonly_negative_FD_no_source_files",
        "old_gate": "052_and_legacy8_entry_unchanged_source_permission_requires_later_genuine_conjunction",
        "authority": preparing_authority()}


class PreparedCountSession:
    __slots__ = ("_anchor", "_identity")
    def __init__(self): raise DurableCountCaptureRefusal("REFUSED: durable_preparing_factory")
    def __repr__(self): return "<PreparedCountSession source-free; no budget or source permission>"


def _preparing_registry():
    originals, attempted, failed = {}, set(), set()
    session_class = PreparedCountSession
    def begin(token, basis):
        frame = sys._getframe(1)
        require(frame.f_code is _PREPARING_CONTEXT_CODE and frame.f_globals is globals(), "durable_preparing_factory")
        require(type(token) is OriginalClosedArchiveToken and type(basis) is conservative.ConservativeCountRecoveryBasis
            and OriginalClosedArchiveToken.__hash__ is object.__hash__ and OriginalClosedArchiveToken.__eq__ is object.__eq__
            and conservative.ConservativeCountRecoveryBasis.__hash__ is object.__hash__
            and conservative.ConservativeCountRecoveryBasis.__eq__ is object.__eq__,
            "durable_preparing_factory")
        key = token, basis
        if key in attempted:
            for session, row in originals.items():
                if row[0][1] is token and row[0][2] is basis: fail(session)
        require(key not in attempted and len(attempted) < MAXIMUM_PREPARING_SESSIONS, "durable_preparing_spent")
        attempted.add(key)
    def issue(session, origin, code, guard, phase, previous, frame, clock):
        caller = sys._getframe(1)
        require(caller is frame and frame.f_code is _PREPARING_CONTEXT_CODE and frame.f_globals is globals()
            and frame.f_locals.get("session") is session and frame.f_locals.get("origin") is origin
            and frame.f_locals.get("basis") is origin[2] and (origin[1], origin[2]) in attempted
            and session not in originals, "durable_preparing_factory")
        originals[session] = origin, code, guard, phase, previous, frame, clock, getattr(clock,"__code__",None)
    def record(session):
        require(PreparedCountSession.__hash__ is object.__hash__ and PreparedCountSession.__eq__ is object.__eq__, "durable_preparing_changed")
        row = originals.get(session) if type(session) is PreparedCountSession else None
        require(type(row) is tuple and len(row) == 8 and type(row[0]) is tuple and len(row[0]) == 14
            and row[0][0] is session and session._anchor is session._identity is row[0], "durable_preparing_changed")
        require(session not in failed, "durable_preparing_failed")
        return row
    def fail(session):
        if type(session) is session_class:
            failed.add(session)
            row = originals.get(session)
            if type(row) is tuple: row[3][0] = "FAILED"
    def fail_all():
        for session in tuple(originals): fail(session)
    return begin, issue, record, fail, fail_all


def _preparing_floor(plan):
    require(type(plan) is research_budget.CountRecoveryPlan and len(plan._parts) == 9,
        "durable_preparing_floor")
    profile = plan.budget_profile()
    exposed = research_budget.negative_exposure.exposure_binding(plan._parts[8]); extras = exposed[5]
    require(all(type(profile.get(key)) is int and profile[key] == expected for key, expected in (
        ("initial_START_upper_bound", 14000), ("initial_byte_upper_bound", 40229897),
        ("permanent_unknown_START_upper_debits", 8), ("permanent_unknown_byte_debits", 16777216)))
        and exposed is plan._parts[8]._parts and exposed[1] is plan._parts[1]
        and type(extras) is tuple and extras == (8,)+(16,)*132
        and all(type(value) is int for value in extras) and len(plan._parts[3]) == 133,
        "durable_preparing_floor")


def prepared_session_latch(session):
    _preparing_fail(session)


def prepared_session_binding(session):
    """Original14 preparation facts; never a source lease or budget."""
    try:
        preparing_registered(); row = _preparing_record(session); origin, code, guard, phase, previous, frame, clock, clock_code = row
        require(type(frame) is FrameType and frame.f_code is _PREPARING_CONTEXT_CODE and frame.f_globals is globals()
            and frame.f_locals.get("session") is session and frame.f_locals.get("origin") is origin
            and frame.f_locals.get("code") is code and phase == ["PREPARING"], "durable_preparing_phase")
        archive = _conservative_archive_binding(origin[1], origin[2])
        require(archive[3] is origin[3] and archive[4] is origin[4]
            and type(origin[10]) is _RLOCK_TYPE and origin[5] == ROOT, "durable_preparing_changed")
        with origin[10]:
            require(time.monotonic is clock and getattr(clock,"__code__",None) is clock_code,"durable_capture_clock_refused")
            now = clock()
            require(type(now) in (int,float) and 0 <= origin[12] <= previous[0] <= now <= 2 ** 53
                and now - origin[12] < 3600, "durable_capture_clock_refused")
            previous[0] = now; _preparing_floor(origin[4]); guard.check(); code.check()
            require(_code_identity(origin[6], origin[8]) == origin[9], "durable_preparing_changed")
        return origin
    except BaseException:
        prepared_session_latch(session); raise


def prepared_session_boundary(session):
    prepared_session_binding(session)


def _preparing_context_factory():
    # The real generator closes over this one-time original validator.  The
    # factory wrapper and exposed __wrapped__ cannot bypass lazy entry/resume.
    check = check_code = fail_all = None; configured = False
    error_class = DurableCountCaptureRefusal
    def validate():
        if not configured or check.__code__ is not check_code:
            if fail_all is not None: fail_all()
            raise error_class("REFUSED: durable_preparing_pending")
        try: check()
        except BaseException: fail_all(); raise
    @contextmanager
    def prepare_conservative_count_session(token, basis, *, root, runtime_head, actual_remote, complete_code_manifest):
        """Hold original code/lane/basis for source-free PREPARING; no source engine."""
        validate(); _preparing_begin(token,basis)
        require(root == ROOT and root.resolve() == root and Path.cwd().resolve() == root,
            "durable_capture_exact_root_required")
        archive = _conservative_archive_binding(token,basis); bound = archive[3]; plan = archive[4]
        _preparing_floor(plan)
        manifest = _manifest_shape_for_preparation(complete_code_manifest)
        guard = lane.LaneGuard(root, expected_head=runtime_head, expected_remote=actual_remote)
        clock = time.monotonic; began = clock(); started = transport._clock(); previous = [began]; phase = ["PREPARING"]
        require(type(began) in (int,float) and 0 <= began <= 2 ** 53, "durable_capture_clock_refused")
        guard.refresh(); session = None
        def boundary():
            validate(); guard.check()
            require(time.monotonic is clock,"durable_capture_clock_refused")
            now = clock()
            require(type(now) in (int,float) and began <= previous[0] <= now <= 2 ** 53 and now-began < 3600,
                "durable_capture_clock_refused")
            previous[0] = now
        try:
            with archive_loader.count.old.cache.HeldFiles(tuple(root/name for name, unused in manifest),
                    protected=False, boundary=boundary) as code:
                _audit_code(root,guard,manifest,code)
                session = object.__new__(PreparedCountSession)
                origin = (session,token,basis,bound,plan,root,runtime_head,actual_remote,manifest,
                    _code_identity(runtime_head,manifest),_thread.RLock(),started,began,object())
                session._anchor = session._identity = origin
                _preparing_issue(session,origin,code,guard,phase,previous,sys._getframe(),clock)
                prepared_session_binding(session)
                try: yield session
                finally: validate()
                prepared_session_binding(session)
                phase[0] = "CLOSING"; code.check(); guard.refresh(); boundary()
            validate(); _audit_code(root,guard,manifest); guard.refresh(); boundary(); phase[0] = "CLOSED"
        except BaseException:
            if session is not None: prepared_session_latch(session)
            raise
    def bind(checker, failure):
        nonlocal check, check_code, fail_all, configured
        if configured: raise error_class("REFUSED: durable_preparing_spent")
        check, check_code, fail_all, configured = checker, checker.__code__, failure, True
    return prepare_conservative_count_session, bind


prepare_conservative_count_session, _bind_preparing_context_check = _preparing_context_factory()


def _manifest_shape_for_preparation(manifest):
    require(type(manifest) is dict and set(manifest) == set(conservative_preflight_code_paths())
        and all(type(name) is str and _digest(digest) for name,digest in manifest.items()),
        "durable_capture_code_changed")
    return tuple(sorted(manifest.items()))


def _preparing_registration():
    reject, reject_code, error_class = require, require.__code__, DurableCountCaptureRefusal
    session_class, constructor = PreparedCountSession, PreparedCountSession.__init__
    constructor_code = constructor.__code__
    names = ("_preparing_begin","_preparing_issue","_preparing_record","_preparing_fail",
        "prepared_session_binding","prepared_session_boundary","prepared_session_latch","_preparing_floor",
        "_manifest_shape_for_preparation","_preparing_fail_all","preparing_policy","preparing_authority")
    pinned = tuple((name,globals()[name],globals()[name].__code__) for name in names)
    context = prepare_conservative_count_session, prepare_conservative_count_session.__wrapped__.__code__
    def check():
        if require is not reject or reject.__code__ is not reject_code:
            raise error_class("REFUSED: durable_preparing_pending")
        reject(globals().get("preparing_registered") is check
            and PreparedCountSession is session_class and session_class.__init__ is constructor
            and constructor.__code__ is constructor_code and session_class.__hash__ is object.__hash__ and session_class.__eq__ is object.__eq__
            and all(globals().get(name) is function and function.__code__ is code for name,function,code in pinned)
            and prepare_conservative_count_session is context[0]
            and prepare_conservative_count_session.__wrapped__.__code__ is context[1]
            and _digest(PREPARING_PROTOCOL_SHA256) and hash_payload(preparing_policy()) == PREPARING_PROTOCOL_SHA256,
            "durable_preparing_pending")
    return check


def _install_preparing_entry_checks():
    # Independent original checker/code and private irreversible failure path;
    # replacing the public registration alias cannot disable this wrapper.
    check = check_code = None; fail_all = _preparing_fail_all
    error_class = DurableCountCaptureRefusal
    def wrap(function):
        def checked(*args,**kwargs):
            try:
                if check.__code__ is not check_code:
                    raise error_class("REFUSED: durable_preparing_pending")
                check(); return function(*args,**kwargs)
            except BaseException:
                fail_all(); raise
        checked.__name__ = function.__name__
        if hasattr(function,"__wrapped__"): checked.__wrapped__ = function.__wrapped__
        return checked
    for name in ("prepare_conservative_count_session","prepared_session_binding","prepared_session_boundary"):
        globals()[name] = wrap(globals()[name])
    check = _preparing_registration(); check_code = check.__code__
    _bind_preparing_context_check(check,fail_all)
    return check


_PREPARING_CONTEXT_CODE = prepare_conservative_count_session.__wrapped__.__code__
_preparing_begin,_preparing_issue,_preparing_record,_preparing_fail,_preparing_fail_all = _preparing_registry()
preparing_registered = _install_preparing_entry_checks()


def production_stage_a_code_paths():
    """One explicit joint closure; leaf policies do not call the joint policy."""
    # scripts is a namespace package: its real search directory/loader are
    # separately bound, never represented by an invented initializer file.
    return conservative_preflight_code_paths()


# Production-born StageA preparation.  These caps always grant zero source
# rights; a future separate original issuer may link still-open originals.
PRODUCTION_PREPARING_PROTOCOL_SHA256 = "206cff69b9c887b2035620c19b436487a75144a532dcb59208cade1d0b5e29f4"
MAXIMUM_PRODUCTION_PREPARING_SESSIONS = 1
_PRODUCTION_PREPARING_CODES = frozenset("durable_production_preparing_factory durable_production_preparing_changed durable_production_preparing_phase durable_production_preparing_failed durable_production_preparing_spent durable_production_preparing_floor durable_production_preparing_pending".split())
_CODES = _CODES | _PRODUCTION_PREPARING_CODES


def production_preparing_authority():
    return {"source_free_preparation_only": True, "source_dispatch_authority": False,
        "budget_reservation_authority": False, "source_claim_authority": False,
        "credential_authority": False, "START_authority": False, "HTTP_authority": False,
        "source_admitted": False, "ready_for_backtest": False, "production_lifecycle_issued": False,
        "new_STARTs": 0, "new_claims": 0, "provider_HTTP": 0, "credential_reads": 0,
        "new_charged_bytes": 0, "qc_attempts": 0}


def production_preparing_policy():
    return {"schema": "si-count-production-preparing-session-v1", "root": str(ROOT), "branch": BRANCH,
        "decision": "SI-DEC-20261107-19", "authority_id": "SI-AUTH-20261107-01",
        "conservative_policy_sha256": conservative.POLICY_SHA256,
        "legacy_operator_protocol_sha256": transport.PROTOCOL_SHA256,
        "code_paths": list(production_stage_a_code_paths()),
        "scripts_namespace": {"directory": str(ROOT/"scripts"), "loader": "NamespaceLoader", "origin": None, "file": None},
        "maximum_seconds": 3600,
        "maximum_sessions": MAXIMUM_PRODUCTION_PREPARING_SESSIONS,
        "original_basis": "same_closed_archive_genuine_basis9_original_plan9_no_second_mint",
        "permanent_unknown_STARTs": 8, "permanent_unknown_bytes": 16 * 1024 ** 2,
        "initial_START_upper_bound": 14000, "initial_byte_upper_bound": 40229897,
        "remaining_START_upper_bound": 70005, "remaining_byte_upper_bound": 4254737399,
        "maximum_cumulative_STARTs": 84005, "maximum_cumulative_bytes": 4 * 1024 ** 3,
        "chunk_extra_limits": "first8_later16", "budget": "not_opened_or_exposed",
        "operation": "separate_ProductionPreparingCountOperation_no_CountSourceLease_or_LIVE_operation",
        "state": "original_private_production_birth_PREPARING_only_then_CLOSED_or_permanent_FAILED_no_activation",
        "future_link_contract": "separate_registered_genuine_issuer_may_create_NEW_sourceviews_over_same_still_open_originals_no_conversion_or_reset",
        "stage_A": "fixed_source_BLOCKED_worker_opening_ACK_and_drain_only_no_engine_or_link_issuer",
        "storage": "separate_original_prepared_volume_and_readonly_negative_FD_no_source_files",
        "old_gate": "052_and_legacy8_entry_unchanged_source_permission_requires_later_genuine_conjunction",
        "authority": production_preparing_authority()}


class ProductionPreparedCountSession:
    __slots__ = ("_anchor", "_identity")
    def __init__(self): raise DurableCountCaptureRefusal("REFUSED: durable_production_preparing_factory")
    def __repr__(self): return "<ProductionPreparedCountSession source-free; no budget or source permission>"


def _production_preparing_registry():
    originals, attempted, failed = {}, set(), set()
    session_class = ProductionPreparedCountSession
    def begin(token, basis):
        frame = sys._getframe(1)
        require(frame.f_code is _PRODUCTION_PREPARING_CONTEXT_CODE and frame.f_globals is globals(), "durable_production_preparing_factory")
        require(type(token) is OriginalClosedArchiveToken and type(basis) is conservative.ConservativeCountRecoveryBasis
            and OriginalClosedArchiveToken.__hash__ is object.__hash__ and OriginalClosedArchiveToken.__eq__ is object.__eq__
            and conservative.ConservativeCountRecoveryBasis.__hash__ is object.__hash__
            and conservative.ConservativeCountRecoveryBasis.__eq__ is object.__eq__,
            "durable_production_preparing_factory")
        key = token, basis
        if key in attempted:
            for session, row in originals.items():
                if row[0][1] is token and row[0][2] is basis: fail(session)
        require(key not in attempted and len(attempted) < MAXIMUM_PRODUCTION_PREPARING_SESSIONS, "durable_production_preparing_spent")
        attempted.add(key)
    def issue(session, origin, code, guard, phase, previous, frame, clock):
        caller = sys._getframe(1)
        require(caller is frame and frame.f_code is _PRODUCTION_PREPARING_CONTEXT_CODE and frame.f_globals is globals()
            and frame.f_locals.get("session") is session and frame.f_locals.get("origin") is origin
            and frame.f_locals.get("basis") is origin[2] and (origin[1], origin[2]) in attempted
            and session not in originals, "durable_production_preparing_factory")
        originals[session] = origin, code, guard, phase, previous, frame, clock, getattr(clock,"__code__",None)
    def record(session):
        require(ProductionPreparedCountSession.__hash__ is object.__hash__ and ProductionPreparedCountSession.__eq__ is object.__eq__, "durable_production_preparing_changed")
        row = originals.get(session) if type(session) is ProductionPreparedCountSession else None
        require(type(row) is tuple and len(row) == 8 and type(row[0]) is tuple and len(row[0]) == 14
            and row[0][0] is session and session._anchor is session._identity is row[0], "durable_production_preparing_changed")
        require(session not in failed, "durable_production_preparing_failed")
        return row
    def fail(session):
        if type(session) is session_class:
            failed.add(session)
            row = originals.get(session)
            if type(row) is tuple: row[3][0] = "FAILED"
    def fail_all():
        for session in tuple(originals): fail(session)
    return begin, issue, record, fail, fail_all


def _production_preparing_floor(plan):
    require(type(plan) is research_budget.CountRecoveryPlan and len(plan._parts) == 9,
        "durable_production_preparing_floor")
    profile = plan.budget_profile()
    exposed = research_budget.negative_exposure.exposure_binding(plan._parts[8]); extras = exposed[5]
    require(all(type(profile.get(key)) is int and profile[key] == expected for key, expected in (
        ("initial_START_upper_bound", 14000), ("initial_byte_upper_bound", 40229897),
        ("permanent_unknown_START_upper_debits", 8), ("permanent_unknown_byte_debits", 16777216)))
        and exposed is plan._parts[8]._parts and exposed[1] is plan._parts[1]
        and type(extras) is tuple and extras == (8,)+(16,)*132
        and all(type(value) is int for value in extras) and len(plan._parts[3]) == 133,
        "durable_production_preparing_floor")


def production_prepared_session_latch(session):
    _production_preparing_fail(session)


def production_prepared_session_binding(session):
    """Original14 preparation facts; never a source lease or budget."""
    try:
        production_preparing_registered(); row = _production_preparing_record(session); origin, code, guard, phase, previous, frame, clock, clock_code = row
        require(type(frame) is FrameType and frame.f_code is _PRODUCTION_PREPARING_CONTEXT_CODE and frame.f_globals is globals()
            and frame.f_locals.get("session") is session and frame.f_locals.get("origin") is origin
            and frame.f_locals.get("code") is code and phase == ["PREPARING"], "durable_production_preparing_phase")
        archive = _conservative_archive_binding(origin[1], origin[2])
        require(archive[3] is origin[3] and archive[4] is origin[4]
            and type(origin[10]) is _RLOCK_TYPE and origin[5] == ROOT, "durable_production_preparing_changed")
        with origin[10]:
            require(time.monotonic is clock and getattr(clock,"__code__",None) is clock_code,"durable_capture_clock_refused")
            now = clock()
            require(type(now) in (int,float) and 0 <= origin[12] <= previous[0] <= now <= 2 ** 53
                and now - origin[12] < 3600, "durable_capture_clock_refused")
            previous[0] = now; _production_preparing_floor(origin[4]); guard.check(); code.check()
            require(_code_identity(origin[6], origin[8]) == origin[9], "durable_production_preparing_changed")
        return origin
    except BaseException:
        production_prepared_session_latch(session); raise


def production_prepared_session_boundary(session):
    production_prepared_session_binding(session)


def _production_preparing_context_factory():
    # The real generator closes over this one-time original validator.  The
    # factory wrapper and exposed __wrapped__ cannot bypass lazy entry/resume.
    check = check_code = fail_all = None; configured = False
    error_class = DurableCountCaptureRefusal
    def validate():
        if not configured or check.__code__ is not check_code:
            if fail_all is not None: fail_all()
            raise error_class("REFUSED: durable_production_preparing_pending")
        try: check()
        except BaseException: fail_all(); raise
    @contextmanager
    def prepare_production_count_session(token, basis, *, root, runtime_head, actual_remote, complete_code_manifest):
        """Hold original code/lane/basis for source-free PREPARING; no source engine."""
        validate(); _production_preparing_begin(token,basis)
        require(root == ROOT and root.resolve() == root and Path.cwd().resolve() == root,
            "durable_capture_exact_root_required")
        archive = _conservative_archive_binding(token,basis); bound = archive[3]; plan = archive[4]
        _production_preparing_floor(plan)
        manifest = _manifest_shape_for_production_preparation(complete_code_manifest)
        guard = lane.LaneGuard(root, expected_head=runtime_head, expected_remote=actual_remote)
        clock = time.monotonic; began = clock(); started = transport._clock(); previous = [began]; phase = ["PREPARING"]
        require(type(began) in (int,float) and 0 <= began <= 2 ** 53, "durable_capture_clock_refused")
        guard.refresh(); session = None
        def boundary():
            validate(); guard.check()
            require(time.monotonic is clock,"durable_capture_clock_refused")
            now = clock()
            require(type(now) in (int,float) and began <= previous[0] <= now <= 2 ** 53 and now-began < 3600,
                "durable_capture_clock_refused")
            previous[0] = now
        try:
            with archive_loader.count.old.cache.HeldFiles(tuple(root/name for name, unused in manifest),
                    protected=False, boundary=boundary) as code:
                _audit_code(root,guard,manifest,code)
                session = object.__new__(ProductionPreparedCountSession)
                origin = (session,token,basis,bound,plan,root,runtime_head,actual_remote,manifest,
                    _code_identity(runtime_head,manifest),_thread.RLock(),started,began,object())
                session._anchor = session._identity = origin
                _production_preparing_issue(session,origin,code,guard,phase,previous,sys._getframe(),clock)
                production_prepared_session_binding(session)
                try: yield session
                finally: validate()
                production_prepared_session_binding(session)
                phase[0] = "CLOSING"; code.check(); guard.refresh(); boundary()
            validate(); _audit_code(root,guard,manifest); guard.refresh(); boundary(); phase[0] = "CLOSED"
        except BaseException:
            if session is not None: production_prepared_session_latch(session)
            raise
    def bind(checker, failure):
        nonlocal check, check_code, fail_all, configured
        if configured: raise error_class("REFUSED: durable_production_preparing_spent")
        check, check_code, fail_all, configured = checker, checker.__code__, failure, True
    return prepare_production_count_session, bind


prepare_production_count_session, _bind_production_preparing_context_check = _production_preparing_context_factory()


def _manifest_shape_for_production_preparation(manifest):
    require(type(manifest) is dict and set(manifest) == set(production_stage_a_code_paths())
        and all(type(name) is str and _digest(digest) for name,digest in manifest.items()),
        "durable_capture_code_changed")
    return tuple(sorted(manifest.items()))


def _production_preparing_registration():
    reject, reject_code, error_class = require, require.__code__, DurableCountCaptureRefusal
    session_class, constructor = ProductionPreparedCountSession, ProductionPreparedCountSession.__init__
    constructor_code = constructor.__code__
    names = ("_production_preparing_begin","_production_preparing_issue","_production_preparing_record","_production_preparing_fail",
        "production_prepared_session_binding","production_prepared_session_boundary","production_prepared_session_latch","_production_preparing_floor",
        "_manifest_shape_for_production_preparation","_production_preparing_fail_all","production_preparing_policy","production_preparing_authority")
    pinned = tuple((name,globals()[name],globals()[name].__code__) for name in names)
    context = prepare_production_count_session, prepare_production_count_session.__wrapped__.__code__
    def check():
        if require is not reject or reject.__code__ is not reject_code:
            raise error_class("REFUSED: durable_production_preparing_pending")
        reject(globals().get("production_preparing_registered") is check
            and ProductionPreparedCountSession is session_class and session_class.__init__ is constructor
            and constructor.__code__ is constructor_code and session_class.__hash__ is object.__hash__ and session_class.__eq__ is object.__eq__
            and all(globals().get(name) is function and function.__code__ is code for name,function,code in pinned)
            and prepare_production_count_session is context[0]
            and prepare_production_count_session.__wrapped__.__code__ is context[1]
            and _digest(PRODUCTION_PREPARING_PROTOCOL_SHA256) and hash_payload(production_preparing_policy()) == PRODUCTION_PREPARING_PROTOCOL_SHA256,
            "durable_production_preparing_pending")
    return check


def _install_production_preparing_entry_checks():
    # Independent original checker/code and private irreversible failure path;
    # replacing the public registration alias cannot disable this wrapper.
    check = check_code = None; fail_all = _production_preparing_fail_all
    error_class = DurableCountCaptureRefusal
    def wrap(function):
        def checked(*args,**kwargs):
            try:
                if check.__code__ is not check_code:
                    raise error_class("REFUSED: durable_production_preparing_pending")
                check(); return function(*args,**kwargs)
            except BaseException:
                fail_all(); raise
        checked.__name__ = function.__name__
        if hasattr(function,"__wrapped__"): checked.__wrapped__ = function.__wrapped__
        return checked
    for name in ("prepare_production_count_session","production_prepared_session_binding","production_prepared_session_boundary"):
        globals()[name] = wrap(globals()[name])
    check = _production_preparing_registration(); check_code = check.__code__
    _bind_production_preparing_context_check(check,fail_all)
    return check


_PRODUCTION_PREPARING_CONTEXT_CODE = prepare_production_count_session.__wrapped__.__code__
_production_preparing_begin,_production_preparing_issue,_production_preparing_record,_production_preparing_fail,_production_preparing_fail_all = _production_preparing_registry()
production_preparing_registered = _install_production_preparing_entry_checks()


PRODUCTION_STAGE_A_POLICY_SHA256 = "e3377679bdae8ade6c499c75efff67b916e553be35992f2cd57247c69931ed33"


def production_stage_a_authority():
    return {"source_blocked_production_stage_a_only": True, "source_dispatch_authority": False,
        "SourcePermission_issued": False, "budget_opened": False, "provider_HTTP": 0,
        "credential_reads": 0, "new_source_claims": 0, "new_STARTs": 0, "new_charged_bytes": 0,
        "ready_for_backtest": False, "qc_attempts": 0}


def production_stage_a_policy():
    return {"schema":"si-count-production-stage-a-joint-v1", "decision":"SI-DEC-20261107-19",
        "authority_id":"SI-AUTH-20261107-01", "root":str(ROOT), "branch":BRANCH,
        "session_policy_sha256":PRODUCTION_PREPARING_PROTOCOL_SHA256,
        "operator_policy_sha256":transport.PRODUCTION_PREPARING_PROTOCOL_SHA256,
        "volume_policy_sha256":storage.PRODUCTION_PREPARING_VOLUME_POLICY_SHA256,
        "negative_policy_sha256":negative.PRODUCTION_PREPARED_PRESERVATION_POLICY_SHA256,
        "native_lifecycle_policy_sha256":native_main.p.COUNT_PRODUCTION_POLICY_SHA256,
        "Main_policy_sha256":native_main.COUNT_PRODUCTION_MAIN_POLICY_SHA256,
        "code_files":list(production_stage_a_code_paths()), "chunk":1,
        "maximum_seconds":3600,"line_bytes":65536,"pipe_bytes":1024*1024,
        "owners":["Main_owns_Root_Popen","Root_owns_GUI_kernel","GUI_producer_owns_sourceworker_Popen","worker_owns_original_preparation"],
        "sequence":["production_opening","main_open_ack","production_acknowledged","main_drain",
            "worker_source_blocked_closed","producer_source_blocked_closed","root_source_blocked_closed"],
        "source_worker":"fixed_original_preparation_open_ACK_drain_close_no_callback_or_engine",
        "deadline":"minimum_original_Main_Root_worker_session_volume_beginnings_never_reset",
        "legacy_gate":"052_and_legacy8_run_registered_held_default300_and_sourcefreeprep_unchanged",
        "future":"separate_original_SourcePermission_conjunction_and_actual_retained_USB_sequencing_required",
        "authority":production_stage_a_authority()}


def production_stage_a_registered():
    require(_digest(PRODUCTION_STAGE_A_POLICY_SHA256)
        and hash_payload(production_stage_a_policy())==PRODUCTION_STAGE_A_POLICY_SHA256,
        "durable_preparing_pending")
    production_preparing_registered();transport.production_preparing_registered()
    storage.production_preparing_volume_registered();negative.production_prepared_preservation_registered()
    native_main.p.count_production_registered();native_main.count_production_main_registered()


def _production_worker_context_factory():
    original=production_stage_a_registered;original_code=original.__code__
    reject,reject_code,error=require,require.__code__,DurableCountCaptureRefusal
    names=("production_stage_a_policy","production_stage_a_authority","production_stage_a_code_paths")
    functions=tuple((name,globals()[name],globals()[name].__code__) for name in names)
    subordinate=tuple((module,name,getattr(module,name),getattr(module,name).__code__) for module,name in (
        (transport,"production_preparing_registered"),(storage,"production_preparing_volume_registered"),
        (negative,"production_prepared_preservation_registered"),(native_main.p,"count_production_registered"),
        (native_main,"count_production_main_registered")))
    def validate():
        if (require is not reject or reject.__code__ is not reject_code
                or production_stage_a_registered is not original or original.__code__ is not original_code
                or any(globals().get(name) is not function or function.__code__ is not code for name,function,code in functions)
                or any(getattr(module,name) is not function or function.__code__ is not code for module,name,function,code in subordinate)):
            raise error("REFUSED: durable_production_preparing_pending")
        original()
    @contextmanager
    def prepare_production_source_blocked_worker(role):
        """One fixed genuine source-BLOCKED body; no caller operation or callback."""
        validate(); production_stage_a_registered()
        facts_raw=native_main.production_source_worker_role_binding(role)
        facts=json.loads(facts_raw);code,clock=native_main.production_source_worker_context_binding(role)
        require(type(facts_raw) is bytes and canonical_json(facts).encode()==facts_raw
            and set(code.manifest)==set(production_stage_a_code_paths()),"durable_production_preparing_changed")
        head,remote=facts["head"],facts["remote"];code.audit();clock.check()
        archive_manifest={name:code.manifest[name] for name in archive_loader.code_paths()}
        token=load_registered_closed_archive(ROOT,runtime_head=head,actual_remote=remote,complete_code_manifest=archive_manifest)
        basis=freeze_conservative_recovery_from_archive(token)
        code.audit();clock.check()
        with prepare_production_count_session(token,basis,root=ROOT,runtime_head=head,actual_remote=remote,
                complete_code_manifest=dict(code.manifest)) as session:
            operation=transport.bind_production_preparing_operation(session)
            with storage.prepare_production_volume_for_prepared_session(ROOT,session=session,operation=operation,
                    boundary=lambda:production_prepared_session_boundary(session)) as volume:
                preservation=negative.prepare_production_prepared_preservation_lease(session,operation,volume)
                source=production_prepared_session_binding(session)
                original=storage.production_prepared_volume_binding(volume,operation,session)
                require(type(original) is tuple and len(original)==11,"durable_production_preparing_changed")
                clock.tighten(min(clock.deadline,source[12]+3600,original[9]));clock.check()
                negative.production_prepared_preservation_binding(preservation,session,operation,volume)
                try: yield session,operation,volume,preservation
                finally: validate()
                # This is deliberately not a source-engine hook. Only the original
                # fixed worker may publish ACKed/drain frames while these are held.
                native_main.production_source_worker_role_binding(role);clock.check()
                negative.production_prepared_preservation_binding(preservation,session,operation,volume)
                storage.production_prepared_volume_binding(volume,operation,session)
                production_prepared_session_binding(session)
            code.audit();clock.check()
        # No expired producer callback is reentered after its context has closed.
        code.audit();clock.check()
    return prepare_production_source_blocked_worker


prepare_production_source_blocked_worker=_production_worker_context_factory()

def production_source_code_paths():
    """Same REAL92 files; namespace metadata is bound by the native profile."""
    return production_stage_a_code_paths()


SOURCE_PRODUCTION_PREPARING_PROTOCOL_SHA256 = "f5b98d3a4f6b5065bf7d680a4ac1019ad319ddf4aacea2acfb4e9f1aa8611d4a"
MAXIMUM_SOURCE_PRODUCTION_PREPARING_SESSIONS = 1
_SOURCE_PRODUCTION_PREPARING_CODES = frozenset("durable_source_production_preparing_factory durable_source_production_preparing_changed durable_source_production_preparing_phase durable_source_production_preparing_failed durable_source_production_preparing_spent durable_source_production_preparing_floor durable_source_production_preparing_pending".split())
_CODES = _CODES | _SOURCE_PRODUCTION_PREPARING_CODES


def source_production_preparing_authority():
    return {"source_free_preparation_only": True, "source_dispatch_authority": False,
        "budget_reservation_authority": False, "source_claim_authority": False,
        "credential_authority": False, "START_authority": False, "HTTP_authority": False,
        "source_admitted": False, "ready_for_backtest": False, "production_lifecycle_issued": False,
        "new_STARTs": 0, "new_claims": 0, "provider_HTTP": 0, "credential_reads": 0,
        "new_charged_bytes": 0, "qc_attempts": 0}


def source_production_preparing_policy():
    return {"schema": "si-count-source-production-preparing-session-v1", "root": str(ROOT), "branch": BRANCH,
        "decision": "SI-DEC-20261108-20", "authority_id": "SI-AUTH-20261107-01",
        "conservative_policy_sha256": conservative.POLICY_SHA256,
        "production_source_policy_sha256": source_scope.PRODUCTION_POLICY_SHA256,
        "legacy_operator_protocol_sha256": transport.PROTOCOL_SHA256,
        "code_paths": list(production_source_code_paths()),
        "scripts_namespace": {"directory": str(ROOT/"scripts"), "loader": "NamespaceLoader", "origin": None, "file": None},
        "maximum_seconds": 3600,
        "maximum_sessions": MAXIMUM_SOURCE_PRODUCTION_PREPARING_SESSIONS,
        "original_basis": "same_closed_archive_genuine_basis9_original_plan9_no_second_mint",
        "permanent_unknown_STARTs": 8, "permanent_unknown_bytes": 16 * 1024 ** 2,
        "initial_START_upper_bound": 14000, "initial_byte_upper_bound": 40229897,
        "remaining_START_upper_bound": 70005, "remaining_byte_upper_bound": 4254737399,
        "maximum_cumulative_STARTs": 84005, "maximum_cumulative_bytes": 4 * 1024 ** 3,
        "chunk_extra_limits": "first8_later16", "budget": "not_opened_or_exposed",
        "operation": "separate_SourceProductionPreparingCountOperation_no_CountSourceLease_or_LIVE_operation",
        "state": "original_private_production_birth_PREPARING_only_then_CLOSED_or_permanent_FAILED_no_activation",
        "future_link_contract": "separate_registered_genuine_issuer_may_create_NEW_sourceviews_over_same_still_open_originals_no_conversion_or_reset",
        "source_preparation": "zero_rights_original_birth_separate_permission_and_linked_views_only_after_Main_SourceBegin",
        "storage": "separate_original_prepared_volume_and_readonly_negative_FD_no_source_files",
        "old_gate": "052_and_legacy8_entry_unchanged_source_permission_requires_later_genuine_conjunction",
        "authority": source_production_preparing_authority()}


class SourceProductionPreparedCountSession:
    __slots__ = ("_anchor", "_identity")
    def __init__(self): raise DurableCountCaptureRefusal("REFUSED: durable_source_production_preparing_factory")
    def __repr__(self): return "<SourceProductionPreparedCountSession source-free; no budget or source permission>"


def _source_production_preparing_registry():
    originals, attempted, failed = {}, set(), set()
    session_class = SourceProductionPreparedCountSession
    def begin(token, basis):
        frame = sys._getframe(1)
        require(frame.f_code is _SOURCE_PRODUCTION_PREPARING_CONTEXT_CODE and frame.f_globals is globals(), "durable_source_production_preparing_factory")
        require(type(token) is OriginalClosedArchiveToken and type(basis) is conservative.ConservativeCountRecoveryBasis
            and OriginalClosedArchiveToken.__hash__ is object.__hash__ and OriginalClosedArchiveToken.__eq__ is object.__eq__
            and conservative.ConservativeCountRecoveryBasis.__hash__ is object.__hash__
            and conservative.ConservativeCountRecoveryBasis.__eq__ is object.__eq__,
            "durable_source_production_preparing_factory")
        key = token, basis
        if key in attempted:
            for session, row in originals.items():
                if row[0][1] is token and row[0][2] is basis: fail(session)
        require(key not in attempted and len(attempted) < MAXIMUM_SOURCE_PRODUCTION_PREPARING_SESSIONS, "durable_source_production_preparing_spent")
        attempted.add(key)
    def issue(session, origin, code, guard, phase, previous, frame, clock):
        caller = sys._getframe(1)
        require(caller is frame and frame.f_code is _SOURCE_PRODUCTION_PREPARING_CONTEXT_CODE and frame.f_globals is globals()
            and frame.f_locals.get("session") is session and frame.f_locals.get("origin") is origin
            and frame.f_locals.get("basis") is origin[2] and (origin[1], origin[2]) in attempted
            and session not in originals, "durable_source_production_preparing_factory")
        originals[session] = origin, code, guard, phase, previous, frame, clock, getattr(clock,"__code__",None)
    def record(session):
        require(SourceProductionPreparedCountSession.__hash__ is object.__hash__ and SourceProductionPreparedCountSession.__eq__ is object.__eq__, "durable_source_production_preparing_changed")
        row = originals.get(session) if type(session) is SourceProductionPreparedCountSession else None
        require(type(row) is tuple and len(row) == 8 and type(row[0]) is tuple and len(row[0]) == 14
            and row[0][0] is session and session._anchor is session._identity is row[0], "durable_source_production_preparing_changed")
        require(session not in failed, "durable_source_production_preparing_failed")
        return row
    def fail(session):
        if type(session) is session_class:
            failed.add(session)
            row = originals.get(session)
            if type(row) is tuple: row[3][0] = "FAILED"
    def fail_all():
        for session in tuple(originals): fail(session)
    return begin, issue, record, fail, fail_all


def _source_production_preparing_floor(plan):
    require(type(plan) is research_budget.CountRecoveryPlan and len(plan._parts) == 9,
        "durable_source_production_preparing_floor")
    parts, exposed = plan._guard()
    profile = research_budget._budget_profile(parts, exposed)
    extras = exposed[5]
    require(all(type(profile.get(key)) is int and profile[key] == expected for key, expected in (
        ("initial_START_upper_bound", 14000), ("initial_byte_upper_bound", 40229897),
        ("permanent_unknown_START_upper_debits", 8), ("permanent_unknown_byte_debits", 16777216)))
        and parts is plan._parts and exposed is parts[8]._parts and exposed[1] is parts[1]
        and type(extras) is tuple and extras == (8,)+(16,)*132
        and all(type(value) is int for value in extras) and len(parts[3]) == 133,
        "durable_source_production_preparing_floor")


def source_production_prepared_session_latch(session):
    _source_production_preparing_fail(session)


def source_production_prepared_session_binding(session):
    """Original14 preparation facts; never a source lease or budget."""
    try:
        source_production_preparing_registered(); row = _source_production_preparing_record(session); origin, code, guard, phase, previous, frame, clock, clock_code = row
        require(type(frame) is FrameType and frame.f_code is _SOURCE_PRODUCTION_PREPARING_CONTEXT_CODE and frame.f_globals is globals()
            and frame.f_locals.get("session") is session and frame.f_locals.get("origin") is origin
            and frame.f_locals.get("code") is code and phase == ["PREPARING"], "durable_source_production_preparing_phase")
        archive = _conservative_archive_binding(origin[1], origin[2])
        require(archive[3] is origin[3] and archive[4] is origin[4]
            and type(origin[10]) is _RLOCK_TYPE and origin[5] == ROOT, "durable_source_production_preparing_changed")
        with origin[10]:
            require(time.monotonic is clock and getattr(clock,"__code__",None) is clock_code,"durable_capture_clock_refused")
            now = clock()
            require(type(now) in (int,float) and 0 <= origin[12] <= previous[0] <= now <= 2 ** 53
                and now - origin[12] < 3600, "durable_capture_clock_refused")
            previous[0] = now; _source_production_preparing_floor(origin[4]); guard.check(); code.check()
            require(_code_identity(origin[6], origin[8]) == origin[9], "durable_source_production_preparing_changed")
        return origin
    except BaseException:
        source_production_prepared_session_latch(session); raise


def source_production_prepared_session_boundary(session):
    source_production_prepared_session_binding(session)


def _source_production_preparing_context_factory():
    # The real generator closes over this one-time original validator.  The
    # factory wrapper and exposed __wrapped__ cannot bypass lazy entry/resume.
    check = check_code = fail_all = None; configured = False
    error_class = DurableCountCaptureRefusal
    def validate():
        if not configured or check.__code__ is not check_code:
            if fail_all is not None: fail_all()
            raise error_class("REFUSED: durable_source_production_preparing_pending")
        try: check()
        except BaseException: fail_all(); raise
    @contextmanager
    def prepare_source_production_count_session(token, basis, *, root, runtime_head, actual_remote, complete_code_manifest):
        """Hold original code/lane/basis for source-free PREPARING; no source engine."""
        validate(); _source_production_preparing_begin(token,basis)
        require(root == ROOT and root.resolve() == root and Path.cwd().resolve() == root,
            "durable_capture_exact_root_required")
        archive = _conservative_archive_binding(token,basis); bound = archive[3]; plan = archive[4]
        _source_production_preparing_floor(plan)
        manifest = _manifest_shape_for_source_production_preparation(complete_code_manifest)
        guard = lane.LaneGuard(root, expected_head=runtime_head, expected_remote=actual_remote)
        clock = time.monotonic; began = clock(); started = transport._clock(); previous = [began]; phase = ["PREPARING"]
        require(type(began) in (int,float) and 0 <= began <= 2 ** 53, "durable_capture_clock_refused")
        guard.refresh(); session = None
        def boundary():
            validate(); guard.check()
            require(time.monotonic is clock,"durable_capture_clock_refused")
            now = clock()
            require(type(now) in (int,float) and began <= previous[0] <= now <= 2 ** 53 and now-began < 3600,
                "durable_capture_clock_refused")
            previous[0] = now
        try:
            with archive_loader.count.old.cache.HeldFiles(tuple(root/name for name, unused in manifest),
                    protected=False, boundary=boundary) as code:
                _audit_code(root,guard,manifest,code)
                session = object.__new__(SourceProductionPreparedCountSession)
                origin = (session,token,basis,bound,plan,root,runtime_head,actual_remote,manifest,
                    _code_identity(runtime_head,manifest),_thread.RLock(),started,began,object())
                session._anchor = session._identity = origin
                _source_production_preparing_issue(session,origin,code,guard,phase,previous,sys._getframe(),clock)
                source_production_prepared_session_binding(session)
                try: yield session
                finally: validate()
                source_production_prepared_session_binding(session)
                phase[0] = "CLOSING"; code.check(); guard.refresh(); boundary()
            validate(); _audit_code(root,guard,manifest); guard.refresh(); boundary(); phase[0] = "CLOSED"
        except BaseException:
            if session is not None: source_production_prepared_session_latch(session)
            raise
    def bind(checker, failure):
        nonlocal check, check_code, fail_all, configured
        if configured: raise error_class("REFUSED: durable_source_production_preparing_spent")
        check, check_code, fail_all, configured = checker, checker.__code__, failure, True
    return prepare_source_production_count_session, bind


prepare_source_production_count_session, _bind_source_production_preparing_context_check = _source_production_preparing_context_factory()


def _manifest_shape_for_source_production_preparation(manifest):
    require(type(manifest) is dict and set(manifest) == set(production_source_code_paths())
        and all(type(name) is str and _digest(digest) for name,digest in manifest.items()),
        "durable_capture_code_changed")
    return tuple(sorted(manifest.items()))


def _source_production_preparing_registration():
    reject, reject_code, error_class = require, require.__code__, DurableCountCaptureRefusal
    session_class, constructor = SourceProductionPreparedCountSession, SourceProductionPreparedCountSession.__init__
    constructor_code = constructor.__code__
    names = ("_source_production_preparing_begin","_source_production_preparing_issue","_source_production_preparing_record","_source_production_preparing_fail",
        "source_production_prepared_session_binding","source_production_prepared_session_boundary","source_production_prepared_session_latch","_source_production_preparing_floor",
        "_manifest_shape_for_source_production_preparation","_source_production_preparing_fail_all","source_production_preparing_policy","source_production_preparing_authority")
    pinned = tuple((name,globals()[name],globals()[name].__code__) for name in names)
    context = prepare_source_production_count_session, prepare_source_production_count_session.__wrapped__.__code__
    def check():
        if require is not reject or reject.__code__ is not reject_code:
            raise error_class("REFUSED: durable_source_production_preparing_pending")
        reject(globals().get("source_production_preparing_registered") is check
            and SourceProductionPreparedCountSession is session_class and session_class.__init__ is constructor
            and constructor.__code__ is constructor_code and session_class.__hash__ is object.__hash__ and session_class.__eq__ is object.__eq__
            and all(globals().get(name) is function and function.__code__ is code for name,function,code in pinned)
            and prepare_source_production_count_session is context[0]
            and prepare_source_production_count_session.__wrapped__.__code__ is context[1]
            and _digest(SOURCE_PRODUCTION_PREPARING_PROTOCOL_SHA256) and hash_payload(source_production_preparing_policy()) == SOURCE_PRODUCTION_PREPARING_PROTOCOL_SHA256,
            "durable_source_production_preparing_pending")
    return check


def _install_source_production_preparing_entry_checks():
    # Independent original checker/code and private irreversible failure path;
    # replacing the public registration alias cannot disable this wrapper.
    check = check_code = None; fail_all = _source_production_preparing_fail_all
    error_class = DurableCountCaptureRefusal
    def wrap(function):
        def checked(*args,**kwargs):
            try:
                if check.__code__ is not check_code:
                    raise error_class("REFUSED: durable_source_production_preparing_pending")
                check(); return function(*args,**kwargs)
            except BaseException:
                fail_all(); raise
        checked.__name__ = function.__name__
        if hasattr(function,"__wrapped__"): checked.__wrapped__ = function.__wrapped__
        return checked
    for name in ("prepare_source_production_count_session","source_production_prepared_session_binding","source_production_prepared_session_boundary"):
        globals()[name] = wrap(globals()[name])
    check = _source_production_preparing_registration(); check_code = check.__code__
    _bind_source_production_preparing_context_check(check,fail_all)
    return check


_SOURCE_PRODUCTION_PREPARING_CONTEXT_CODE = prepare_source_production_count_session.__wrapped__.__code__
_source_production_preparing_begin,_source_production_preparing_issue,_source_production_preparing_record,_source_production_preparing_fail,_source_production_preparing_fail_all = _source_production_preparing_registry()
source_production_preparing_registered = _install_source_production_preparing_entry_checks()


PRODUCTION_SOURCE_RUN_PROTOCOL_SHA256="b534e3b08367db92b266fee7fecf4a154f31885f99c1018619eb5d7dcf9fd409"
_SOURCE_CODES=frozenset("durable_source_factory durable_source_pending durable_source_changed durable_source_spent durable_source_not_live durable_source_not_closed durable_source_budget_changed durable_source_terminal_changed".split())
_CODES=_CODES|_SOURCE_CODES
# The hold report publishes only catalogued codes. Without the codes added since
# its first definition, the primary cause of a newer-profile hold is dropped.
_HOLD_CONTRACT_CODES=_HOLD_CONTRACT_CODES|_CODES|source_scope._PRODUCTION_CODES|native_main._CODES|native_main.p._CODES


def production_source_failure_summary(error):
    detail=source_scope.production_failure_summary(error)
    if detail["contract_code"] is not None:return detail
    return failure_summary(error)


def production_source_protocol():
    from scripts import short_interest_count_checkpoint as checkpoints
    return {"schema":"si-production-count-source-first-chunk-software-v1","decision":"SI-DEC-20261108-20",
        "source_scope_sha256":source_scope.PRODUCTION_POLICY_SHA256,
        "session_sha256":SOURCE_PRODUCTION_PREPARING_PROTOCOL_SHA256,
        "preparing_operator_sha256":transport.SOURCE_PRODUCTION_PREPARING_PROTOCOL_SHA256,
        "operator_sha256":getattr(transport,"PRODUCTION_SOURCE_OPERATOR_PROTOCOL_SHA256","PENDING"),
        "volume_sha256":getattr(storage,"SOURCE_PRODUCTION_VOLUME_POLICY_SHA256","PENDING"),
        "negative_sha256":getattr(negative,"SOURCE_PRODUCTION_PREPARED_PRESERVATION_POLICY_SHA256","PENDING"),
        "source_volume_sha256":getattr(storage,"SOURCE_VOLUME_VIEW_POLICY_SHA256","PENDING"),
        "source_negative_sha256":getattr(negative,"SOURCE_NEGATIVE_VIEW_POLICY_SHA256","PENDING"),
        "native_sha256":native_main.p.COUNT_PRODUCTION_SOURCE_POLICY_SHA256,
        "Main_sha256":getattr(native_main,"COUNT_PRODUCTION_SOURCE_MAIN_POLICY_SHA256","PENDING"),
        "checkpoint_sha256":checkpoints.PRODUCTION_SOURCE_CHECKPOINT_POLICY_SHA256,
        "code_files":list(production_source_code_paths()),"chunk":1,"maximum_seconds":3600,
        "budget":"same_original_plan9_once_14000_40229897_floor8_16777216_no_reset",
        "permission":"original_worker_live_opening10_SourceBegin7_same_session14_op13_volume11_negative12",
        "views":"new_typed_source_views_over_same_open_original_FDs_never_convert_or_reopen",
        "closure":"original_context_terminal_then_local_accounting_then_parent_wait_EOF_kernel_Main",
        "actual_entry":"PENDING_no_enabled_actual_CLI","full_round_or_reload_admitted":False}


def production_source_registered():
    source_scope.production_registered_sha256();source_production_preparing_registered();transport.source_production_preparing_registered()
    transport.production_source_operator_registered();storage.source_production_volume_registered()
    negative.source_production_prepared_preservation_registered()
    native_main.p.count_production_source_registered();native_main.count_production_source_main_registered()
    require(_digest(PRODUCTION_SOURCE_RUN_PROTOCOL_SHA256)
        and hash_payload(production_source_protocol())==PRODUCTION_SOURCE_RUN_PROTOCOL_SHA256,"durable_source_pending")


def _source_actual_entry_factory():
    actual=source_scope.require_production_dispatch_allowed;code=actual.__code__;error=DurableCountCaptureRefusal
    def check():
        if source_scope.require_production_dispatch_allowed is not actual or actual.__code__ is not code:
            raise error("REFUSED: durable_source_changed")
        actual()
    return check


_source_actual_entry=_source_actual_entry_factory()


class ProductionCountSourcePermission:
    __slots__=("_anchor",)
    def __init__(self):raise DurableCountCaptureRefusal("REFUSED: durable_source_factory")


class ProductionCountSourceRuntime:
    __slots__=("_anchor",)
    def __init__(self):raise DurableCountCaptureRefusal("REFUSED: durable_source_factory")


class ProductionLocalCountSettlement:
    __slots__=("_anchor",)
    def __init__(self):raise DurableCountCaptureRefusal("REFUSED: durable_source_factory")


def _source_permission_factory():
    issued={};failed=set();used=set();attempted=False
    reject,error=require,DurableCountCaptureRefusal
    actual=source_scope.require_production_dispatch_allowed;actual_code=actual.__code__
    scope_sha=source_scope.PRODUCTION_POLICY_SHA256
    live_get=getattr(native_main,"production_source_live_opening_binding",None)
    begin_get=getattr(native_main,"production_source_begin_binding",None)
    live_code=getattr(live_get,"__code__",None);begin_code=getattr(begin_get,"__code__",None)
    def check():
        reject(source_scope.require_production_dispatch_allowed is actual and actual.__code__ is actual_code
            and source_scope.PRODUCTION_POLICY_SHA256==scope_sha
            and native_main.production_source_live_opening_binding is live_get and getattr(live_get,"__code__",None) is live_code
            and native_main.production_source_begin_binding is begin_get and getattr(begin_get,"__code__",None) is begin_code,"durable_source_changed")
    def issue(live,command):
        nonlocal attempted
        try:
            check();actual();production_source_registered()
            reject(not attempted,"durable_source_spent");attempted=True
            opening=live_get(live);begin=begin_get(command);frame=sys._getframe(1)
            reject(type(opening) is tuple and len(opening)==10 and type(begin) is tuple and len(begin)==7
                and opening[0] is live and begin[0] is command and begin[1] is live and begin[2] is opening
                and opening[8].f_back is frame and frame.f_globals is native_main.__dict__
                and frame.f_locals.get("live") is live and frame.f_locals.get("command") is command,"durable_source_factory")
            objects=opening[3];reject(type(objects) is tuple and len(objects)==4,"durable_source_factory")
            session,operation,volume,kept=objects
            origins=(source_production_prepared_session_binding(session),transport.source_production_preparing_operation_binding(operation),
                storage.source_production_prepared_volume_binding(volume,operation,session),
                negative.source_production_prepared_preservation_binding(kept,session,operation,volume))
            reject(all(new is old for new,old in zip(origins,opening[4])),"durable_source_changed")
            source,op,original,retained=origins;basis=source[3]
            reject(len(basis)==9 and basis[4] is source[4] is op[3] and len(source[4]._parts)==9
                and op[1] is session and op[2] is source and original[7] is op and retained[2] is source,"durable_source_changed")
            role_code,clock=native_main.production_first_chunk_worker_context_binding(opening[1]);clock.check()
            deadline=min(clock.deadline,source[12]+3600,original[9]);clock.tighten(deadline)
            cap=object.__new__(ProductionCountSourcePermission)
            anchor=(cap,live,opening,command,begin,source,op,original,retained,basis,scope_sha,deadline,source[10],object())
            cap._anchor=anchor;issued[cap]=(anchor,frame,clock,role_code,object());return cap
        except BaseException:
            _source_production_preparing_fail_all()
            raise
    def binding(cap):
        try:
            check();row=issued.get(cap) if type(cap) is ProductionCountSourcePermission else None
            reject(type(row) is tuple and row[0] is cap._anchor and cap not in failed,"durable_source_changed")
            anchor = row[0]
            with anchor[12]:
                reject(cap._anchor is anchor and cap not in failed, "durable_source_changed")
                # The original Begin getter rechecks the complete original
                # live opening, then checks its own original source EOF.
                begin = begin_get(anchor[3])
                reject(begin is anchor[4] and begin[1] is anchor[1] and begin[2] is anchor[2],
                    "durable_source_not_live")
                row[2].check()
                reject(row[2].deadline <= anchor[11], "durable_source_changed")
                return anchor
        except BaseException:
            if type(cap) is ProductionCountSourcePermission:failed.add(cap)
            raise
    def original(cap):
        row=issued.get(cap) if type(cap) is ProductionCountSourcePermission else None
        reject(type(row) is tuple and row[0] is cap._anchor,"durable_source_changed");return row
    def consume(cap):
        row=original(cap);caller=sys._getframe(1)
        reject(caller.f_code is _SOURCE_OPERATION_CONTEXT_CODE and caller.f_globals is globals()
            and caller.f_locals.get("permission") is cap and cap not in used,"durable_source_spent")
        used.add(cap);return row
    return issue,binding,original,consume


issue_registered_source_permission,source_permission_binding,_source_permission_original,_source_permission_consume=_source_permission_factory()


_SOURCE_PREPARATION_TERMINALS={}


def _make_prepare_production_source_worker():
    entry,entry_code=_source_actual_entry,_source_actual_entry.__code__
    original_binding,binding_code=source_permission_binding,source_permission_binding.__code__
    error=DurableCountCaptureRefusal
    def validate():
        if entry.__code__ is not entry_code or source_permission_binding is not original_binding or original_binding.__code__ is not binding_code:
            raise error("REFUSED: durable_source_changed")
        entry()
    @contextmanager
    def prepare_production_source_worker(role):
        """Fixed SOURCE birth; prep itself grants no spending or source rights."""
        validate();production_source_registered()
        raw=native_main.production_first_chunk_worker_role_binding(role);facts=json.loads(raw)
        code,clock=native_main.production_first_chunk_worker_context_binding(role);code.audit();clock.check()
        token=load_registered_closed_archive(ROOT,runtime_head=facts["head"],actual_remote=facts["remote"],
            complete_code_manifest={name:code.manifest[name] for name in archive_loader.code_paths()})
        basis=freeze_conservative_recovery_from_archive(token)
        with prepare_source_production_count_session(token,basis,root=ROOT,runtime_head=facts["head"],actual_remote=facts["remote"],
                complete_code_manifest=dict(code.manifest)) as session:
            operation=transport.bind_source_production_preparing_operation(session)
            with storage.prepare_source_production_volume_for_prepared_session(ROOT,session=session,operation=operation,
                    boundary=lambda:source_production_prepared_session_boundary(session)) as volume:
                kept=negative.prepare_source_production_prepared_preservation_lease(session,operation,volume)
                objects=(session,operation,volume,kept);source=source_production_prepared_session_binding(session)
                origin=storage.source_production_prepared_volume_binding(volume,operation,session)
                clock.tighten(min(clock.deadline,source[12]+3600,origin[9]));clock.check()
                try:yield objects
                finally:validate()
                source_production_prepared_session_binding(session);clock.check()
            code.audit();clock.check()
        code.audit();clock.check()
        _SOURCE_PREPARATION_TERMINALS[session]=(objects,source,origin,code,clock,sys._getframe(),object())
    return prepare_production_source_worker


prepare_production_source_worker=_make_prepare_production_source_worker()

class CountSourceLease:
    __slots__ = ("_anchor", "_identity")
    def __init__(self): raise DurableCountCaptureRefusal("REFUSED: durable_capture_lease_factory_required")
    def __repr__(self): return "<CountSourceLease redacted>"


def _lease_latch(lease):
    if type(lease) is CountSourceLease: _LEASE_FAILED.add(lease)


def _lease_record(lease):
    if _production_source_lease_is(lease):return _production_source_lease_compat(lease)
    record = _LEASES.get(lease) if type(lease) is CountSourceLease else None
    require(type(record) is tuple and len(record) == 7 and lease._anchor is lease._identity is record[0]
        and type(record[0]) is tuple and len(record[0]) == 16 and record[0][0] is lease
        and lease not in _LEASE_FAILED and type(record[4]) is list and len(record[4]) == 1
        and record[4][0] is _LEASE_PHASES.get(lease) and type(record[6]) is list and len(record[6]) == 1
        and record[6][0] == _LEASE_CLOCKS.get(lease), "durable_capture_lease_changed")
    return record


def _lease_window(record):
    anchor, token, code, guard, state, policy_sha, previous = record
    now = time.monotonic()
    require(type(now) in (int, float) and 0 <= anchor[14] <= previous[0] <= now <= 2 ** 53,
        "durable_capture_clock_refused")
    require(now - anchor[14] < MAXIMUM_CHUNK_SECONDS, "durable_capture_window_exhausted")
    previous[0] = now
    _LEASE_CLOCKS[anchor[0]] = now


def source_lease_binding(lease):
    """Original16; structural lineage only, not perpetual old-file custody."""
    if _production_source_lease_is(lease):return _production_source_lease_binding(lease)
    try:
        record = _lease_record(lease); anchor = record[0]
        with anchor[12]:
            require(type(anchor[12]) is _RLOCK_TYPE and record[5] == hash_payload(protocol())
                and anchor[9] == SOURCE_AUTHORITY_SHA256 and anchor[10] == transport.PROTOCOL_SHA256,
                "durable_capture_lease_changed")
            archive = _archive_binding(record[1]); plan = _ARCHIVE_PLANS.get(record[1])
            with accounting._lock(anchor[5]):
                actual_plan, unused = anchor[5]._guard(owner=False)
            require(actual_plan is plan is anchor[4] and plan._parts[1] is archive[3]
                and anchor[6] is archive[6] and tuple(anchor[7]) == anchor[7]
                and _code_identity(anchor[2], anchor[7]) == anchor[8], "durable_capture_plan_changed")
            return anchor
    except BaseException: _lease_latch(lease); raise


def source_lease_live_binding(lease):
    if _production_source_lease_is(lease):return _production_source_lease_live_binding(lease)
    try:
        anchor = source_lease_binding(lease); record = _lease_record(lease)
        with anchor[12]:
            require(record[4][0] == "LIVE" and lease not in _LEASE_TERMINALS,
                "durable_capture_lease_not_live")
            _lease_window(record); record[3].check(); record[2].check(); _lease_window(record)
            return anchor
    except BaseException: _lease_latch(lease); raise


def source_lease_terminal_binding(lease):
    if _production_source_lease_is(lease):return _production_source_lease_terminal_binding(lease)
    try:
        anchor = source_lease_binding(lease); record = _lease_record(lease)
        with anchor[12]:
            witness = _LEASE_TERMINALS.get(lease)
            require(record[4][0] == "CLOSED" and type(witness) is tuple and len(witness) == 5
                and witness[0] is anchor and witness[1] is record and type(witness[3]) is object,
                "durable_capture_lease_not_closed")
            _lease_window(record); record[3].check()
            require(transport.legacy.parallel.clock(anchor[13]) <= transport.legacy.parallel.clock(witness[4])
                <= transport.legacy.parallel.clock(transport._clock()), "durable_capture_clock_refused")
            _lease_window(record)
            return anchor
    except BaseException: _lease_latch(lease); raise


def _source_boundary(lease):
    """Original callback routes by issued context phase, never a caller flag."""
    record = _lease_record(lease)
    if record[4][0] == "LIVE": return source_lease_live_binding(lease)
    return source_lease_terminal_binding(lease)


class SourceStartBatchEvidence:
    __slots__ = ("_anchor", "_identity")
    def __init__(self): raise DurableCountCaptureRefusal("REFUSED: durable_capture_START_evidence_required")
    def __repr__(self): return "<SourceStartBatchEvidence exact opaque roster; redacted>"


def source_lease_authorize_start_batch(lease, operation, tickets):
    """Fresh actual-ref evidence before the unchanged START creation window."""
    source = source_lease_live_binding(lease); op = transport.active_operation_binding(operation)
    require(op[12] is lease and type(tickets) is tuple and 1 <= len(tickets) <= 8
        and len({id(ticket) for ticket in tickets}) == len(tickets)
        and len(_SOURCE_BATCHES) < 70013, "durable_capture_START_evidence_required")
    with source[12]:
        for ticket in tickets:
            bound = accounting.active_ticket_binding(ticket)
            require(bound[1] is source[5] and bound[2] is source[4] and bound[3] == op[4],
                "durable_capture_START_evidence_required")
        record = _lease_record(lease)
        evidence = record[3].refresh()
        source_lease_live_binding(lease)
        require(type(evidence) is lane.LaneEvidence, "durable_capture_START_evidence_changed")
        payload = evidence.payload()
        require(type(payload) is dict and payload.get("schema") == "si-bounded-batch-lane-evidence-v1"
            and payload.get("HEAD") == source[2] and payload.get("branch") == BRANCH
            and payload.get("actual_remote") == source[3] and payload.get("actual_ref") == lane.REF
            and payload.get("status") == "clean" and type(payload.get("maximum_HTTP_slots")) is int
            and payload["maximum_HTTP_slots"] == 8, "durable_capture_START_evidence_changed")
        value = object.__new__(SourceStartBatchEvidence)
        anchor = value, operation, source, op, tickets, evidence, hash_payload(payload), object()
        value._anchor = value._identity = anchor; _SOURCE_BATCHES[value] = anchor
        return value


def source_start_batch_binding(value):
    try:
        original = _SOURCE_BATCHES.get(value) if type(value) is SourceStartBatchEvidence else None
        require(type(original) is tuple and len(original) == 8 and original[0] is value
            and value._anchor is value._identity is original and value not in _SOURCE_BATCH_FAILED
            and source_lease_binding(original[2][0]) is original[2]
            and transport.operation_binding(original[1]) is original[3]
            and hash_payload(original[5].payload()) == original[6], "durable_capture_START_evidence_changed")
        for ticket in original[4]:
            bound = accounting.ticket_binding(ticket)
            require(bound[1] is original[3][1] and bound[2] is original[3][2] and bound[3] == original[3][4],
                "durable_capture_START_evidence_changed")
        return original
    except BaseException:
        if type(value) is SourceStartBatchEvidence: _SOURCE_BATCH_FAILED.add(value)
        raise


def _expected_output(root, plan, chunk):
    return root / storage.PARENT / (storage.NAMESPACE_PREFIX + "-" + plan.sha256 + f"-chunk{chunk:03d}") / storage.MOUNT_NAME / "capture"


def _require_negative_exposure_floor(plan):
    """A source lease needs the registered permanent negative floor (SI-CR27-008).

    The registered protocol and the checkpoint loader both expect the nine-part
    plan. The legacy eight-part plan budgets from 13,992 with no 16 MiB floor and
    +16 first-chunk extras, so with the eight unknown exec13448 STARTs it could
    pass 84,005 if the 052 gate were replaced without the newly frozen operational
    protocol that record section 141.2 requires. Refuse it before any code
    context, storage, claim or key. This grants nothing: the gate still refuses first.
    """
    require(type(plan) is research_budget.CountRecoveryPlan and plan.negative_exposure() is not None,
        "durable_capture_plan_changed")


@contextmanager
def _prepare_registered_source_lease(token, budget, *, root, runtime_head, actual_remote, complete_code_manifest):
    registered()
    require(root == ROOT and root.resolve() == root and Path.cwd().resolve() == root,
        "durable_capture_exact_root_required")
    source_scope.require_dispatch_allowed()
    archive = _archive_binding(token); plan = _ARCHIVE_PLANS.get(token)
    require(type(budget) is accounting.DurableCountBudget and type(plan) is research_budget.CountRecoveryPlan
        and budget.plan is plan and plan._parts[1] is archive[3], "durable_capture_plan_changed")
    _require_negative_exposure_floor(plan)
    manifest = _manifest_shape(complete_code_manifest); guard = lane.LaneGuard(root,
        expected_head=runtime_head, expected_remote=actual_remote)
    lock = _thread.RLock(); began = time.monotonic(); started = transport._clock()
    require(type(began) in (int, float) and 0 <= began <= 2 ** 53, "durable_capture_clock_refused")
    guard.refresh(); lease = None
    def boundary():
        with lock:
            guard.check()
            if lease is not None: _lease_window(_lease_record(lease))
    try:
        with archive_loader.count.old.cache.HeldFiles(tuple(root / name for name, unused in manifest),
                protected=False, boundary=boundary) as code:
            _audit_code(root, guard, manifest, code)
            lease = object.__new__(CountSourceLease)
            anchor = (lease, root, runtime_head, actual_remote, plan, budget, archive[6], manifest,
                _code_identity(runtime_head, manifest), SOURCE_AUTHORITY_SHA256, transport.PROTOCOL_SHA256,
                _expected_output(root, plan, budget.public_summary()["current_chunk"]), lock, started, began, object())
            lease._anchor = lease._identity = anchor
            state, previous = ["LIVE"], [began]
            record = anchor, token, code, guard, state, hash_payload(protocol()), previous
            _LEASES[lease] = record; _LEASE_PHASES[lease] = state[0]; _LEASE_CLOCKS[lease] = began
            source_lease_live_binding(lease)
            yield lease
            source_lease_live_binding(lease); state[0] = _LEASE_PHASES[lease] = "CLOSING"
            code.check(); guard.refresh(); _lease_window(record)
        # Original held-code context has now closed successfully.  A fresh
        # committed-byte audit follows, never a newly adopted source seal.
        with lock:
            _audit_code(root, guard, manifest); _lease_window(record)
            closed_at = transport._clock()
            require(transport.legacy.parallel.clock(started) <= transport.legacy.parallel.clock(closed_at),
                "durable_capture_clock_refused")
            _lease_window(record)
            _LEASE_TERMINALS[lease] = anchor, record, hash_payload({"code_identity": anchor[8],
                "archive_closure": archive[5]}), object(), closed_at
            state[0] = _LEASE_PHASES[lease] = "CLOSED"
    except BaseException:
        _lease_latch(lease); raise


def _capture_snapshot(operation, candidate):
    op = transport.operation_binding(operation); original = transport.provisional_candidate_binding(candidate)
    require(original[1] is operation and original[2] is op, "durable_capture_candidate_changed")
    claim = None; starts = []
    for ticket, obs in zip(original[3], original[4]):
        observed = transport.http_observation_binding(obs)
        require(observed[1] is operation and observed[2] is ticket, "durable_capture_candidate_changed")
        if claim is None: claim = observed[3]
        require(observed[3] is claim, "durable_capture_candidate_changed")
        starts.append(observed[4])
    finals = tuple(transport._FINAL_CAPS[operation])
    return op, original, claim, tuple(starts), finals


class CountCheckpointFacts:
    """Original provisional storage facts, never a terminal or source cap."""
    __slots__ = ("_anchor", "_identity")
    def __init__(self): raise DurableCountCaptureRefusal("REFUSED: durable_capture_checkpoint_required")
    def __repr__(self): return "<CountCheckpointFacts provisional; redacted>"


def checkpoint_facts_binding(value):
    """Pure original10; does not resurrect an expired source or volume clock."""
    try:
        require(type(value) is CountCheckpointFacts and CountCheckpointFacts.__hash__ is object.__hash__
            and CountCheckpointFacts.__eq__ is object.__eq__, "durable_capture_checkpoint_changed")
        saved = _CHECKPOINT_FACTS.get(value) if type(value) is CountCheckpointFacts else None
        require(type(saved) is tuple and len(saved) == 10 and saved[0] is value
            and value._anchor is value._identity is saved and id(value) not in _CHECKPOINT_FACTS_FAILED
            and type(saved[5]) is bytes and hash_bytes(saved[5]) == saved[6]
            and type(saved[7]) is tuple and type(saved[8]) is tuple and type(saved[9]) is object,
            "durable_capture_checkpoint_changed")
        return saved
    except BaseException:
        if type(value) is CountCheckpointFacts: _CHECKPOINT_FACTS_FAILED.add(id(value))
        raise


def _issue_checkpoint_facts(operation, candidate, payload, directory_pins, volume_pins):
    caller=sys._getframe(1)
    source_profile=transport.production_operation_is_original_source(operation)
    require((caller.f_code is production_source_checkpoint_facts.__code__ and caller.f_globals is globals()) if source_profile
        else caller.f_code in (checkpoint_facts.__code__,checkpoint_round_facts.__code__),"durable_capture_checkpoint_required")
    require(CountCheckpointFacts.__hash__ is object.__hash__ and CountCheckpointFacts.__eq__ is object.__eq__,
        "durable_capture_checkpoint_changed")
    op = transport.operation_binding(operation); original = transport.provisional_candidate_binding(candidate)
    raw = canonical_json(payload).encode()
    require(0 < len(raw) <= 2 * 1024 ** 2, "durable_capture_checkpoint_changed")
    cap = object.__new__(CountCheckpointFacts)
    saved = (cap, operation, candidate, op, original, raw, hash_bytes(raw), directory_pins, volume_pins, object())
    cap._anchor = cap._identity = saved; _CHECKPOINT_FACTS[cap] = saved
    checkpoint_facts_binding(cap); return cap


def checkpoint_facts(operation, candidate):
    """Mint only from original LIVE fully published FINAL/control/file origins.

    The descriptor describes observed storage, not the future context exits.
    All original full9 stamps come from creator choices, never current stats.
    """
    op = transport.active_operation_binding(operation)
    with op[11]:
        source = source_lease_live_binding(op[12])
        op, original, claim, starts, finals = _capture_snapshot(operation, candidate)
        require(len(finals) == 4, "durable_capture_checkpoint_changed")
        _audit_membership(operation, candidate)
        volume = transport.volume_for_operation(operation)
        volume_origin = storage.volume_binding(volume, live=True)
        require(callable(getattr(storage, "volume_system_entries", None)), "durable_capture_checkpoint_required")
        system_entries = storage.volume_system_entries(volume, operation)
        require(type(system_entries) is tuple, "durable_capture_checkpoint_changed")
        state = volume._binding(); mount = volume_origin[2]; base = source[11]
        require(base == mount / "capture", "durable_capture_checkpoint_changed")
        rows = []
        def file_row(origin, seal, digest):
            require(type(origin) is tuple and len(origin) == 15 and type(seal) is tuple and len(seal) == 9
                and all(type(item) is int for item in seal) and seal[5] == len(origin[4])
                and hash_bytes(origin[4]) == digest, "durable_capture_checkpoint_changed")
            path = (origin[1][0] / origin[3]).relative_to(mount).as_posix()
            rows.append({"path": path, "bytes": len(origin[4]), "sha256": digest, "seal9": list(seal)})
            return path
        claimed = controls.claim_binding(claim)
        claim_path = file_row(claimed[8], claimed[9], claimed[6])
        attempts, charges = [], []
        for ticket, obs, evidence, start in zip(original[3], original[4], original[5], starts):
            reserved = accounting.ticket_binding(ticket); observed = transport.http_observation_binding(obs)
            started = controls.start_binding(start); received = controls.received_binding(evidence[0])
            start_path = file_row(started[9], started[10], started[4])
            received_path = file_row(received[7], received[8], received[6])
            body_path = receipt_path = None
            if evidence[1] is not None:
                pair = responses.response_binding(evidence[1]); ordinal = reserved[4]
                require(pair[1] is operation and pair[2] is ticket and pair[3] is obs,
                    "durable_capture_checkpoint_changed")
                body_path = f"capture/responses/{ordinal:06d}/{responses.BODY_NAME}"
                receipt_path = f"capture/responses/{ordinal:06d}/{responses.RECEIPT_NAME}"
                for name, seal, digest in ((body_path, pair[9], pair[6]), (receipt_path, pair[10], pair[8])):
                    require(type(seal) is tuple and len(seal) == 9 and all(type(item) is int for item in seal),
                        "durable_capture_checkpoint_changed")
                    rows.append({"path": name, "bytes": seal[5], "sha256": digest, "seal9": list(seal)})
                charge = pair[7]
            else: charge = 2 * 1024 ** 2
            charges.append(charge)
            attempts.append({"reservation": json.loads(reserved[13]), "reservation_sha256": reserved[9],
                "observation_sha256": observed[14], "http_invoked": observed[8], "http_status": observed[9],
                "received_at": observed[12], "fixed_diagnostic": None if observed[13] is None else dict(observed[13]),
                "START_path": start_path, "received_path": received_path, "body_path": body_path,
                "receipt_path": receipt_path, "charged_bytes": charge})
        for cap in finals:
            final = controls.final_control_binding(cap); file_row(final[4], final[5], final[3])
        require(len(rows) == len({row["path"] for row in rows}), "durable_capture_checkpoint_changed")
        directory_pins = tuple(_DIRECTORIES.get(operation, ()))
        directories = [{"path": ".", "pin4": list(state["mount_pin"])}]
        directories.extend({"path": path.relative_to(mount).as_posix(), "pin4": list(pin)}
            for path, pin in directory_pins)
        archive = _archive_binding(_lease_record(op[12])[1])
        volume_pins = (volume_origin, state["mount_pin"], state["root_creation_pin"], state["mount_native"],
            state["device_node_pin"], state["backing_pin"], tuple(state["directories"]), system_entries)
        descriptor = {"schema": "si-count-checkpoint-descriptor-v1", "phase": "PROVISIONAL_STORAGE_FACTS",
            "producer": {"head": source[2], "remote": source[3], "code_manifest": [list(row) for row in source[7]],
                "code_identity_sha256": source[8], "source_authority_sha256": source[9],
                "operator_protocol_sha256": source[10], "run_protocol_sha256": RUN_PROTOCOL_SHA256,
                "negative_policy_sha256": NEGATIVE_PRESERVATION_POLICY_SHA256, "registration_sha256": op[6]},
            "archive": {"baseline_sha256": BASELINE_LEDGER_SHA256, "closed_summary_sha256": archive[5]},
            "plan": {"sha256": op[10], "chunk": op[4], "positions": list(original[6]),
                "total_chunks": len(op[2]._parts[3])}, "payload_base": "capture",
            "files": sorted(rows, key=lambda row: row["path"]),
            "directories": sorted(directories, key=lambda row: row["path"]),
            "volume": {"mount": str(mount), "namespace": str(state["namespace"]),
                "backing_pin": list(state["backing_pin"]), "root_pin": list(state["mount_pin"]),
                "root_identity": list(state["root_creation_pin"][:4]),
                "native_identity": state["mount_native"], "device": state["device"],
                "block_node_pin": list(state["device_node_pin"]),
                "system_entries": [{"name": name, "pin5": list(pin)} for name, pin in system_entries],
                "parent_directories": [{"path": str(path), "pin4": list(pin)} for path, unused, pin in state["directories"]]},
            "attempts": attempts, "external_claim_path": claim_path,
            "final_manifest_sha256": controls.final_control_binding(finals[-1])[3],
            "account": {"chunk": op[4], "reservation_sha256s": [accounting.ticket_binding(item)[9] for item in original[3]],
                "charges": charges, "covered_positions": list(original[6]),
                "manifest_sha256": controls.final_control_binding(finals[-1])[3]},
            "authority": authority()}
        if candidate in _CHECKPOINT_CAPS:
            cap = _CHECKPOINT_CAPS[candidate]; saved = checkpoint_facts_binding(cap)
            require(saved[1] is operation and saved[2] is candidate and saved[3] is op and saved[4] is original
                and saved[5] == canonical_json(descriptor).encode() and saved[7] == directory_pins,
                "durable_capture_checkpoint_changed")
        else:
            cap = _issue_checkpoint_facts(operation, candidate, descriptor, directory_pins, volume_pins)
            _CHECKPOINT_CAPS[candidate] = cap
        source_lease_live_binding(op[12]); volume.check(); return cap


def production_source_checkpoint_facts(operation, candidate):
    """Mint only from original LIVE fully published FINAL/control/file origins.

    The descriptor describes observed storage, not the future context exits.
    All original full9 stamps come from creator choices, never current stats.
    """
    from scripts import short_interest_count_checkpoint as checkpoints
    op = transport.active_operation_binding(operation)
    with op[11]:
        source = source_lease_live_binding(op[12])
        op, original, claim, starts, finals = _capture_snapshot(operation, candidate)
        require(len(finals) == 4, "durable_capture_checkpoint_changed")
        _audit_membership(operation, candidate)
        volume = transport.volume_for_operation(operation)
        volume_origin = storage.volume_binding(volume, live=True)
        require(callable(getattr(storage, "volume_system_entries", None)), "durable_capture_checkpoint_required")
        system_entries = storage.volume_system_entries(volume, operation)
        require(type(system_entries) is tuple, "durable_capture_checkpoint_changed")
        facts=storage.production_source_checkpoint_volume_facts(volume)
        require(type(facts) is tuple and len(facts)==10 and facts[0] is volume_origin,"durable_capture_checkpoint_changed")
        state={"mount_pin":facts[1],"root_creation_pin":facts[2],"mount_native":facts[3],"device_node_pin":facts[4],
            "backing_pin":facts[5],"directories":facts[6],"namespace":facts[8],"device":facts[9]}
        mount=volume_origin[2];base=source[11]
        require(base == mount / "capture", "durable_capture_checkpoint_changed")
        rows = []
        def file_row(origin, seal, digest):
            require(type(origin) is tuple and len(origin) == 15 and type(seal) is tuple and len(seal) == 9
                and all(type(item) is int for item in seal) and seal[5] == len(origin[4])
                and hash_bytes(origin[4]) == digest, "durable_capture_checkpoint_changed")
            path = (origin[1][0] / origin[3]).relative_to(mount).as_posix()
            rows.append({"path": path, "bytes": len(origin[4]), "sha256": digest, "seal9": list(seal)})
            return path
        claimed = controls.claim_binding(claim)
        claim_path = file_row(claimed[8], claimed[9], claimed[6])
        attempts, charges = [], []
        for ticket, obs, evidence, start in zip(original[3], original[4], original[5], starts):
            reserved = accounting.ticket_binding(ticket); observed = transport.http_observation_binding(obs)
            started = controls.start_binding(start); received = controls.received_binding(evidence[0])
            start_path = file_row(started[9], started[10], started[4])
            received_path = file_row(received[7], received[8], received[6])
            body_path = receipt_path = None
            if evidence[1] is not None:
                pair = responses.response_binding(evidence[1]); ordinal = reserved[4]
                require(pair[1] is operation and pair[2] is ticket and pair[3] is obs,
                    "durable_capture_checkpoint_changed")
                body_path = f"capture/responses/{ordinal:06d}/{responses.BODY_NAME}"
                receipt_path = f"capture/responses/{ordinal:06d}/{responses.RECEIPT_NAME}"
                for name, seal, digest in ((body_path, pair[9], pair[6]), (receipt_path, pair[10], pair[8])):
                    require(type(seal) is tuple and len(seal) == 9 and all(type(item) is int for item in seal),
                        "durable_capture_checkpoint_changed")
                    rows.append({"path": name, "bytes": seal[5], "sha256": digest, "seal9": list(seal)})
                charge = pair[7]
            else: charge = 2 * 1024 ** 2
            charges.append(charge)
            attempts.append({"reservation": json.loads(reserved[13]), "reservation_sha256": reserved[9],
                "observation_sha256": observed[14], "http_invoked": observed[8], "http_status": observed[9],
                "received_at": observed[12], "fixed_diagnostic": None if observed[13] is None else dict(observed[13]),
                "START_path": start_path, "received_path": received_path, "body_path": body_path,
                "receipt_path": receipt_path, "charged_bytes": charge})
        for cap in finals:
            final = controls.final_control_binding(cap); file_row(final[4], final[5], final[3])
        require(len(rows) == len({row["path"] for row in rows}), "durable_capture_checkpoint_changed")
        directory_pins = production_source_directory_pins(operation)
        directories = [{"path": ".", "pin4": list(state["mount_pin"])}]
        directories.extend({"path": path.relative_to(mount).as_posix(), "pin4": list(pin)}
            for path, pin in directory_pins)
        archive = _archive_binding(_lease_record(op[12])[1])
        volume_pins = (volume_origin, state["mount_pin"], state["root_creation_pin"], state["mount_native"],
            state["device_node_pin"], state["backing_pin"], tuple(state["directories"]), system_entries)
        descriptor = {"schema": "si-count-checkpoint-descriptor-v1", "phase": "PROVISIONAL_STORAGE_FACTS",
            "producer": {"head": source[2], "remote": source[3], "code_manifest": [list(row) for row in source[7]],
                "code_identity_sha256": source[8], "source_authority_sha256": source[9],
                "operator_protocol_sha256": source[10], "run_protocol_sha256": PRODUCTION_SOURCE_RUN_PROTOCOL_SHA256,
                "checkpoint_policy_sha256":checkpoints.PRODUCTION_SOURCE_CHECKPOINT_POLICY_SHA256,
                "negative_policy_sha256": hash_payload(negative.source_negative_view_policy()), "registration_sha256": op[6]},
            "archive": {"baseline_sha256": BASELINE_LEDGER_SHA256, "closed_summary_sha256": archive[5]},
            "plan": {"sha256": op[10], "chunk": op[4], "positions": list(original[6]),
                "total_chunks": len(op[2]._parts[3])}, "payload_base": "capture",
            "files": sorted(rows, key=lambda row: row["path"]),
            "directories": sorted(directories, key=lambda row: row["path"]),
            "volume": {"mount": str(mount), "namespace": str(state["namespace"]),
                "backing_pin": list(state["backing_pin"]), "root_pin": list(state["mount_pin"]),
                "root_identity": list(state["root_creation_pin"][:4]),
                "native_identity": state["mount_native"], "device": state["device"],
                "block_node_pin": list(state["device_node_pin"]),
                "system_entries": [{"name": name, "pin5": list(pin)} for name, pin in system_entries],
                "parent_directories": [{"path": str(path), "pin4": list(pin)} for path, unused, pin in state["directories"]]},
            "attempts": attempts, "external_claim_path": claim_path,
            "final_manifest_sha256": controls.final_control_binding(finals[-1])[3],
            "account": {"chunk": op[4], "reservation_sha256s": [accounting.ticket_binding(item)[9] for item in original[3]],
                "charges": charges, "covered_positions": list(original[6]),
                "manifest_sha256": controls.final_control_binding(finals[-1])[3]},
            "authority": authority()}
        if candidate in _CHECKPOINT_CAPS:
            cap = _CHECKPOINT_CAPS[candidate]; saved = checkpoint_facts_binding(cap)
            require(saved[1] is operation and saved[2] is candidate and saved[3] is op and saved[4] is original
                and saved[5] == canonical_json(descriptor).encode() and saved[7] == directory_pins,
                "durable_capture_checkpoint_changed")
        else:
            cap = _issue_checkpoint_facts(operation, candidate, descriptor, directory_pins, volume_pins)
            _CHECKPOINT_CAPS[candidate] = cap
        source_lease_live_binding(op[12]); volume.check(); return cap


def checkpoint_round_facts(operation, candidate, original_checkpoint_caps):
    """Original ordered stored roots; final current account is still provisional."""
    from scripts import short_interest_count_checkpoint as checkpoints
    op = transport.active_operation_binding(operation)
    with op[11]:
        source_lease_live_binding(op[12]); original = transport.provisional_candidate_binding(candidate)
        require(op[4] == len(op[2]._parts[3])
            and type(original_checkpoint_caps) is tuple and len(original_checkpoint_caps) == op[4],
            "durable_capture_checkpoint_changed")
        prior = accounting.settled_chunk_accounting(op[1])[3]
        require(len(prior) == op[4] - 1, "durable_capture_checkpoint_changed")
        roots, accounts, all_positions = [], [], []
        for number, cap in enumerate(original_checkpoint_caps, 1):
            bound = checkpoints.checkpoint_binding(cap); facts = checkpoint_facts_binding(bound[4][0])
            descriptor = json.loads(facts[5]); account = descriptor["account"]
            require(bound[3] == "chunk" and facts is bound[4] and facts[3][1] is op[1]
                and facts[3][2] is op[2] and facts[3][4] == number
                and descriptor["plan"]["chunk"] == number, "durable_capture_checkpoint_changed")
            if number < op[4]:
                settled = prior[number - 1]
                require(account == {"chunk": number,
                    "reservation_sha256s": [accounting.ticket_binding(ticket)[9] for ticket in settled[3]],
                    "charges": list(settled[4]), "covered_positions": list(settled[5]), "manifest_sha256": settled[6]},
                    "durable_capture_checkpoint_changed")
            else: require(facts[2] is candidate and facts[4] is original, "durable_capture_checkpoint_changed")
            roots.append({"chunk": number, "mount": descriptor["volume"]["mount"], "relative_root": bound[10],
                "body_sha256": bound[6], "body_seal9": list(bound[7]),
                "receipt_sha256": bound[8], "receipt_seal9": list(bound[9]), "descriptor_sha256": facts[6],
                "directory_pins": [{"path": path.relative_to(Path(descriptor["volume"]["mount"])).as_posix(),
                    "pin5": list(pin)} for path, pin in checkpoints.checkpoint_directory_pins(cap)]})
            accounts.append(_checkpoint_account_root(account)); all_positions.extend(account["covered_positions"])
        require(all_positions == sorted(set(all_positions)), "durable_capture_checkpoint_changed")
        expected = {"baseline_sha256": BASELINE_LEDGER_SHA256, "plan_sha256": op[10], "accounts": accounts}
        payload = {"schema": "si-count-checkpoint-round-v1", "phase": "PROVISIONAL_STORAGE_FACTS",
            "baseline_sha256": BASELINE_LEDGER_SHA256, "plan_sha256": op[10],
            "chunks": roots, "expected_union_binding_sha256": hash_payload(expected),
            "expected_accounting": expected, "authority": authority()}
        if operation in _CHECKPOINT_ROUND:
            facts = _CHECKPOINT_ROUND[operation]; saved = checkpoint_facts_binding(facts)
            require(saved[1] is operation and saved[2] is candidate and saved[3] is op and saved[4] is original
                and saved[5] == canonical_json(payload).encode(), "durable_capture_checkpoint_changed")
        else:
            facts = _issue_checkpoint_facts(operation, candidate, payload, (), ())
            _CHECKPOINT_ROUND[operation] = facts
        return facts


def _checkpoint_account_root(account):
    """Compact root; every full per-ticket account remains in its descriptor."""
    return {"chunk": account["chunk"], "STARTs": len(account["charges"]),
        "charged_bytes": sum(account["charges"]), "reservation_roster_sha256": hash_payload(account["reservation_sha256s"]),
        "charges_sha256": hash_payload(account["charges"]), "covered_positions": len(account["covered_positions"]),
        "covered_positions_sha256": hash_payload(account["covered_positions"]), "manifest_sha256": account["manifest_sha256"]}


def final_member_rows(operation, candidate):
    """Fixed typed-cap reconstruction; no caller member rows or raw bodies."""
    try:
        op, original, claim, starts, finals = _capture_snapshot(operation, candidate)
        base = source_lease_binding(op[12])[11]; rows = []
        def control(cap, role, expected_directory, expected_name):
            bound = (controls.start_binding(cap) if role == "start" else controls.received_binding(cap)
                if role == "received" else controls.final_control_binding(cap))
            origin = bound[9] if role == "start" else bound[7] if role == "received" else bound[4]
            require(bound[1] is operation and type(origin) is tuple and len(origin) == 15
                and origin[1][0] == expected_directory and origin[3] == expected_name and type(origin[4]) is bytes,
                "durable_capture_member_changed")
            name = (expected_directory / expected_name).relative_to(base).as_posix()
            rows.append({"name": name, "bytes": len(origin[4]), "sha256": hash_bytes(origin[4])})
        for ticket, start, evidence in zip(original[3], starts, original[5]):
            ordinal = accounting.ticket_binding(ticket)[4]
            control(start, "start", base / "starts" / f"{ordinal:06d}", "START.spent.json")
            control(evidence[0], "received", base / "received" / f"{ordinal:06d}", "received.private.json")
            if evidence[1] is not None:
                pair = responses.response_binding(evidence[1]); path = base / "responses" / f"{ordinal:06d}"
                require(pair[1] is operation and pair[2] is ticket, "durable_capture_member_changed")
                for name, seal, digest in ((responses.BODY_NAME, pair[9], pair[6]),
                        (responses.RECEIPT_NAME, pair[10], pair[8])):
                    require(type(seal) is tuple and len(seal) == 9 and type(seal[5]) is int and _digest(digest),
                        "durable_capture_member_changed")
                    rows.append({"name": (path / name).relative_to(base).as_posix(), "bytes": seal[5], "sha256": digest})
        for cap, role in zip(finals, transport.FINAL_ROLES):
            if role != "manifest": control(cap, role, base / ("final_" + role),
                {"inventory": "inventory.private.json", "provisional": "provisional.json", "closed": "closed.json"}[role])
        require(type(claim) is controls.CountClaim and len(rows) == len({row["name"] for row in rows}),
            "durable_capture_member_changed")
        return sorted(rows, key=lambda row: row["name"])
    except BaseException: transport._latch(operation); raise


def _directory_stamp(info):
    require(stat.S_ISDIR(info.st_mode) and info.st_uid == os.getuid() and stat.S_IMODE(info.st_mode) == 0o700,
        "durable_capture_directory_changed")
    return info.st_dev, info.st_ino, info.st_uid, stat.S_IMODE(info.st_mode)


def _new_directory(operation, path):
    """Single fresh dir relative to the original current-volume parent."""
    op = transport.active_operation_binding(operation)
    with op[11]:
        transport._control_volume_binding(operation, live=True); base = source_lease_binding(op[12])[11]
        fixed = {base, base.parent / "claim", *(base / role for role in ("starts", "received", "responses")),
            *(base / ("final_" + role) for role in transport.FINAL_ROLES)}
        for ticket in op[1].current_tickets():
            ordinal = accounting.ticket_binding(ticket)[4]
            fixed.update(base / role / f"{ordinal:06d}" for role in ("starts", "received", "responses"))
        require(path in fixed,
            "durable_capture_directory_changed")
        fds = []; parent = path.parent
        try:
            pins = dict(_DIRECTORIES.get(operation, ()))
            expected_parent = pins.get(parent)
            require(expected_parent is not None or parent == base.parent, "durable_capture_directory_changed")
            parent_pin = _directory_stamp(parent.lstat())
            require(expected_parent is None or parent_pin == expected_parent, "durable_capture_directory_changed")
            fd = os.open(parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW); fds.append(fd)
            require(_directory_stamp(os.fstat(fd)) == _directory_stamp(parent.lstat()) == parent_pin,
                "durable_capture_directory_changed")
            os.mkdir(path.name, mode=0o700, dir_fd=fd)
            made = os.open(path.name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd); fds.append(made)
            os.fchmod(made, 0o700)
            pin = _directory_stamp(os.fstat(made))
            require(_directory_stamp(path.lstat()) == pin and path.resolve() == path,
                "durable_capture_directory_changed")
            require(_directory_stamp(os.fstat(fd)) == _directory_stamp(parent.lstat()) == parent_pin,
                "durable_capture_directory_changed")
            _DIRECTORIES[operation] = (*_DIRECTORIES.get(operation, ()), (path, pin))
            if transport.production_operation_is_original_source(operation):_production_directory_issue(operation,path,pin,sys._getframe())
            transport._control_volume_binding(operation, live=True)
        finally: _drain_fds(fds)
        return path


@contextmanager
def _owned(operation, path):
    op = transport.active_operation_binding(operation)
    path = _new_directory(operation, path)
    def boundary():
        with op[11]: _source_boundary(op[12]); transport._control_volume_binding(operation, live=True)
    with archive_loader.prior._OwnedOutput(path, boundary) as owned:
        yield owned


def _audit_membership(operation, candidate, *, final=True):
    op = transport.operation_binding(operation); base = source_lease_binding(op[12])[11]
    rows = final_member_rows(operation, candidate)
    expected_files = {row["name"] for row in rows}
    if final: expected_files.add("final_manifest/manifest.private.json")
    expected_dirs = {"."}
    for name in expected_files:
        path = Path(name).parent
        while path != Path("."):
            expected_dirs.add(path.as_posix()); path = path.parent
    # Only original factory-created directory pins are accepted, never fresh
    # stamps substituted at the final sweep.
    pins = dict(_DIRECTORIES.get(operation, ()))
    require(base in pins, "durable_capture_directory_changed")
    observed_files, observed_dirs = set(), set()
    def walk(path):
        rel = "." if path == base else path.relative_to(base).as_posix()
        require(path in pins and _directory_stamp(path.lstat()) == pins[path], "durable_capture_directory_changed")
        fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            require(_directory_stamp(os.fstat(fd)) == pins[path], "durable_capture_directory_changed")
            observed_dirs.add(rel)
            for name in _member_names(operation, fd):
                info = os.stat(name, dir_fd=fd, follow_symlinks=False); child = path / name
                if stat.S_ISDIR(info.st_mode): walk(child)
                else:
                    require(stat.S_ISREG(info.st_mode) and info.st_uid == os.getuid()
                        and stat.S_IMODE(info.st_mode) == 0o600 and info.st_nlink == 1,
                        "durable_capture_member_changed")
                    observed_files.add(child.relative_to(base).as_posix())
            require(_directory_stamp(os.fstat(fd)) == _directory_stamp(path.lstat()) == pins[path],
                "durable_capture_directory_changed")
        finally: os.close(fd)
    walk(base)
    require(observed_files == expected_files and observed_dirs == expected_dirs, "durable_capture_member_changed")
    claimed = controls.claim_binding(_capture_snapshot(operation, candidate)[2])
    require(claimed[8][1][0] == base.parent / "claim"
        and set(os.listdir(base.parent / "claim")) == {"claim.spent.json"}, "durable_capture_member_changed")


def _member_names(operation, fd):
    op = transport.operation_binding(operation)
    with op[11]:
        return archive_loader.count.old.cache._inventory_names(fd,
            boundary=lambda: _source_boundary(op[12]))


def _original_postchecks(operation, candidate):
    op = transport.operation_binding(operation)
    source_lease_terminal_binding(op[12])
    record = _RUNS.get(operation)
    require(type(record) is tuple and len(record) == 5 and _RUN_ORIGINS.get(operation) is record
        and record[0] is op and record[1] is candidate,
        "durable_capture_terminal_required")
    volume = record[2]; volume.check_after_close(); volume_origin = storage.volume_binding(volume)
    require(transport.volume_for_operation(operation) is volume and volume_origin[1] is operation
        and volume_origin[2] / "capture" == source_lease_binding(op[12])[11],
        "durable_capture_terminal_changed")
    _audit_code(op[7], _lease_record(op[12])[3], source_lease_binding(op[12])[7])
    _audit_membership(operation, candidate)
    from scripts import short_interest_count_checkpoint as checkpoints
    require(operation in _WRITTEN_CHECKPOINTS, "durable_capture_checkpoint_required")
    checkpoints.audit_original_checkpoint_roots()
    volume.check_after_close(); source_lease_terminal_binding(op[12])
    previous = _TERMINALS.get(operation)
    if previous is not None:
        witnessed = previous[3]
        require(type(witnessed) is tuple and len(witnessed) == 5 and witnessed[0] is volume
            and witnessed[1] is volume_origin and type(witnessed[2]) is bytes
            and hash_bytes(witnessed[2]) == witnessed[3]
            and canonical_json(volume.closed_summary()).encode() == witnessed[2]
            and type(witnessed[4]) is object, "durable_capture_terminal_changed")
        require(transport.legacy.parallel.clock(previous[11]) <= transport.legacy.parallel.clock(transport._clock()),
            "durable_capture_clock_refused")
        source_lease_terminal_binding(op[12])


def _finish_original_chunk(operation, candidate):
    # The original outer function, after its successful context exits, is the
    # only terminal issuer. Merely invoking this private helper is insufficient.
    require(sys._getframe(1).f_code is _capture_chunk.__code__, "durable_capture_terminal_required")
    require(operation not in _TERMINALS, "durable_capture_terminal_reused")
    _original_postchecks(operation, candidate)
    op, original, claim, starts, finals = _capture_snapshot(operation, candidate)
    require(len(finals) == 4, "durable_capture_terminal_required")
    manifest = controls.final_control_binding(finals[-1])[4][4]
    source = source_lease_terminal_binding(op[12]); volume = _RUNS[operation][2]
    volume_raw = canonical_json(volume.closed_summary()).encode()
    volume_witness = volume, storage.volume_binding(volume), volume_raw, hash_bytes(volume_raw), object()
    at = transport._clock()
    require(transport.legacy.parallel.clock(source[13]) <= transport.legacy.parallel.clock(at),
        "durable_capture_clock_refused")
    require(all(transport.legacy.parallel.clock(transport.http_observation_binding(obs)[12])
        <= transport.legacy.parallel.clock(at) for obs in original[4]), "durable_capture_clock_refused")
    terminal = (operation, candidate, source, volume_witness, claim, starts, original[4], original[5],
        finals, manifest, hash_bytes(manifest), at, object(), RUN_PROTOCOL_SHA256)
    _TERMINALS[operation] = terminal
    _TERMINAL_ORIGINS[operation] = _RUNS[operation], terminal, original
    # Hashing/terminal preparation may itself take time: the last check follows.
    _original_postchecks(operation, candidate)
    return reader._issue_original_closed_chunk(operation, candidate)


def terminal_chunk_binding(operation, candidate):
    if transport.production_operation_is_original_source(operation):return _production_terminal_chunk_binding(operation,candidate)
    try:
        record = _TERMINALS.get(operation)
        issued = _TERMINAL_ORIGINS.get(operation)
        require(type(record) is tuple and len(record) == 14 and record[0] is operation and record[1] is candidate
            and operation not in _TERMINAL_FAILED and type(record[12]) is object
            and record[13] == RUN_PROTOCOL_SHA256 and type(issued) is tuple and len(issued) == 3
            and issued[0] is _RUNS.get(operation) is _RUN_ORIGINS.get(operation) and issued[1] is record
            and issued[2] is transport.provisional_candidate_binding(candidate), "durable_capture_terminal_changed")
        _original_postchecks(operation, candidate)
        require(_TERMINALS.get(operation) is record, "durable_capture_terminal_changed")
        return record
    except BaseException:
        _TERMINAL_FAILED.add(operation); transport._latch(operation); raise


def _publish_attempt(operation, ticket, claim):
    slot = _attempt_for_ticket(operation, ticket)
    require(slot[2] is claim, "durable_capture_worker_slot_changed")
    with _prepared_owned(slot, "start") as owned:
        with controls.prepare_owned_count_start(owned, operation, ticket, claim,
                boundary=lambda: _source_boundary(transport.operation_binding(operation)[12])) as start: pass
    observed = operation.dispatch(ticket, claim, start)
    require(type(observed) is transport.HttpObservation, "durable_capture_unqualified_result")
    with _prepared_owned(slot, "received") as owned:
        with controls.prepare_owned_count_received(owned, operation, observed,
                boundary=lambda: _source_boundary(transport.operation_binding(operation)[12])) as received: pass
    operation.accept_received_control(received)
    return observed


def _batch_width():
    require(type(MAXIMUM_WORKERS) is int and 1 <= MAXIMUM_WORKERS <= 8, "durable_capture_worker_slot_changed")
    return MAXIMUM_WORKERS


def _prepare_attempt_slot(operation, ticket, claim):
    """Main alone creates the exact fresh directories, before creator timers."""
    op = transport.active_operation_binding(operation)
    with op[11]:
        require(any(ticket is value for value in op[1].current_tickets()), "durable_capture_worker_slot_changed")
        permission = transport.start_permission_binding(operation, ticket)
        require(id(ticket) not in _ATTEMPT_BY_TICKET, "durable_capture_worker_slot_changed")
        paths = []
        for role in ("start", "received"):
            path = transport._control_directory(operation, role, ticket)
            _new_directory(operation, path)
            pin = dict(_DIRECTORIES[operation]).get(path)
            require(type(pin) is tuple and len(pin) == 4, "durable_capture_worker_slot_changed")
            paths.append((role, path, pin))
        slot = (operation, ticket, claim, op, tuple(paths), permission, object())
        _ATTEMPT_SLOTS[slot[6]] = slot; _ATTEMPT_BY_TICKET[id(ticket)] = slot
        return slot


def _attempt_slot(slot):
    require(type(slot) is tuple and len(slot) == 7 and type(slot[6]) is object
        and _ATTEMPT_SLOTS.get(slot[6]) is slot, "durable_capture_worker_slot_changed")
    operation, ticket, unused_claim, op = slot[:4]
    require(transport.active_operation_binding(operation) is op and _ATTEMPT_BY_TICKET.get(id(ticket)) is slot
        and accounting.active_ticket_binding(ticket)[1] is op[1]
        and transport.start_permission_binding(operation, ticket) is slot[5], "durable_capture_worker_slot_changed")
    return slot


def _attempt_for_ticket(operation, ticket):
    accounting.active_ticket_binding(ticket)
    slot = _ATTEMPT_BY_TICKET.get(id(ticket))
    require(type(slot) is tuple and slot[0] is operation and slot[1] is ticket, "durable_capture_worker_slot_changed")
    return _attempt_slot(slot)


def _prepare_response_slot(operation, slot, observed):
    op = transport.active_operation_binding(operation)
    with op[11]:
        _attempt_slot(slot); op[1].current_tickets()  # Original owner-thread guard.
        result = _ATTEMPT_RESULTS.get(slot[6])
        require(type(result) is tuple and len(result) == 2 and result[0] is slot and result[1] is observed,
            "durable_capture_worker_slot_changed")
        bound = transport.http_observation_binding(observed)
        require(bound[1] is operation and bound[2] is slot[1] and type(bound[10]) is bytes and bound[10],
            "durable_capture_worker_slot_changed")
        path = source_lease_binding(op[12])[11] / "responses" / f"{accounting.ticket_binding(slot[1])[4]:06d}"
        _new_directory(operation, path); pin = dict(_DIRECTORIES[operation]).get(path)
        require(type(pin) is tuple and len(pin) == 4, "durable_capture_worker_slot_changed")
        response = slot, observed, path, pin, object()
        _RESPONSE_SLOTS[response[4]] = response; return response


@contextmanager
def _prepared_owned(slot, role, response=None):
    slot = _attempt_slot(slot); operation, unused_ticket, unused_claim, op = slot[:4]
    with op[11]:
        if role == "response":
            require(type(response) is tuple and len(response) == 5 and type(response[4]) is object
                and _RESPONSE_SLOTS.get(response[4]) is response and response[0] is slot,
                "durable_capture_worker_slot_changed")
            path, pin = response[2:4]
        else:
            require(role in ("start", "received"), "durable_capture_worker_slot_changed")
            unused, path, pin = next(value for value in slot[4] if value[0] == role)
        require(dict(_DIRECTORIES.get(operation, ())).get(path) is pin
            and _directory_stamp(path.lstat()) == pin, "durable_capture_directory_changed")
    def boundary():
        with op[11]:
            _attempt_slot(slot); _source_boundary(op[12]); transport._control_volume_binding(operation, live=True)
            require(_directory_stamp(path.lstat()) == pin, "durable_capture_directory_changed")
    # The directory is this exact original Main-issued slot, not adoption of a
    # caller-selected existing output. The original OwnedOutput still opens
    # and checks every original FD/name/protection boundary itself.
    with archive_loader.prior._OwnedOutput(path, boundary) as owned:
        yield owned


def _receive_worker(slot):
    try:
        slot = _attempt_slot(slot); operation, ticket, claim, op = slot[:4]
        with op[11]:
            require(slot[6] not in _ATTEMPT_USED, "durable_capture_worker_slot_changed")
            _ATTEMPT_USED.add(slot[6])
        observed = _publish_attempt(operation, ticket, claim)
        with op[11]:
            _attempt_slot(slot)
            require(type(observed) is transport.HttpObservation, "durable_capture_unqualified_result")
            _ATTEMPT_RESULTS[slot[6]] = slot, observed
        return observed
    except BaseException:
        if type(slot) is tuple and len(slot) == 7: transport._latch(slot[0])
        raise


def _response_worker(response):
    slot = response[0] if type(response) is tuple and len(response) == 5 else None
    try:
        slot = _attempt_slot(slot); operation, ticket, unused_claim, op = slot[:4]
        with op[11]:
            require(type(response[4]) is object and _RESPONSE_SLOTS.get(response[4]) is response and response[4] not in _RESPONSE_USED,
                "durable_capture_worker_slot_changed")
            _RESPONSE_USED.add(response[4]); observed = response[1]
            result = _ATTEMPT_RESULTS.get(slot[6])
            require(type(result) is tuple and len(result) == 2 and result[0] is slot and result[1] is observed,
                "durable_capture_worker_slot_changed")
        with _prepared_owned(slot, "response", response) as owned:
            with responses.prepare_owned_count_response(owned, ticket=ticket, observation=observed,
                    boundary=lambda: _source_boundary(op[12])) as pair: pass
        operation.accept_closed_response(pair); return pair
    except BaseException:
        if type(slot) is tuple and len(slot) == 7: transport._latch(slot[0])
        raise


def _run_worker_stage(operation, slots, worker):
    """Join EVERY accepted task; a failure never starts a new batch/stage."""
    require(type(slots) is tuple and 1 <= len(slots) <= _batch_width()
        and (worker is _receive_worker or worker is _response_worker), "durable_capture_worker_slot_changed")
    futures, results, errors, executor = [], [], [], None
    worker_failures = []
    failure_lock = _thread.allocate_lock()

    def run(slot):
        try:
            return worker(slot)
        except BaseException as error:
            # Record the worker's failure before its Future can be reported
            # done. A callback attached after completion may run out of order.
            with failure_lock:
                worker_failures.append(error)
            raise

    try:
        executor = ThreadPoolExecutor(max_workers=len(slots), thread_name_prefix="si-count")
        for slot in slots:
            try:
                futures.append(executor.submit(run, slot))
            except BaseException as error:
                transport._latch(operation); errors.append(error); break
        for future in futures:
            try: results.append(future.result())
            except BaseException as error:
                transport._latch(operation); errors.append(error)
    except BaseException as error:
        transport._latch(operation); errors.append(error)
    finally:
        if executor is not None:
            try: executor.shutdown(wait=True, cancel_futures=False)
            except BaseException as error:
                transport._latch(operation); errors.append(error)
        if errors:
            _WORKER_RETAINED[operation] = executor, tuple(futures), tuple(results), tuple(errors)
            if any(not future.done() for future in futures): _BLOCKED_OPERATIONS.add(operation)
    if errors:
        # Prefer the first observed worker failure when joining produced the
        # primary error. Keep submission and coordinator errors primary.
        with failure_lock:
            primary = worker_failures[0] if any(errors[0] is error for error in worker_failures) else errors[0]
        raise primary
    require(len(results) == len(slots), "durable_capture_worker_stage_failed")
    return tuple(results)


def _schedule_chunk_attempts(operation, budget, claim):
    """Main is the only reservation/retry/directory owner; workers do no such work."""
    chunk = budget.public_summary()["current_chunk"]
    fresh = list(budget.plan.chunk_positions(chunk)); retries, tries = {}, {}
    while fresh or retries:
        op = transport.active_operation_binding(operation); _source_boundary(op[12])
        width = _batch_width(); now = time.monotonic()
        positions = fresh[:width]; del fresh[:len(positions)]
        ready = sorted(position for position, deadline in retries.items() if deadline <= now)
        for position in ready[:width - len(positions)]: positions.append(position); del retries[position]
        if not positions:
            time.sleep(max(0, min(retries.values()) - time.monotonic())); continue
        tickets = tuple(budget.reserve_start_slot(position) for position in positions)
        operation.authorize_start_batch(tickets)
        slots = tuple(_prepare_attempt_slot(operation, ticket, claim) for ticket in tickets)
        observations = _run_worker_stage(operation, slots, _receive_worker)
        response_slots = []
        for slot, observed in zip(slots, observations):
            bound = transport.http_observation_binding(observed)
            if type(bound[10]) is bytes and bound[10]: response_slots.append(_prepare_response_slot(operation, slot, observed))
        if response_slots: _run_worker_stage(operation, tuple(response_slots), _response_worker)
        for position, observed in zip(positions, observations):
            bound = transport.http_observation_binding(observed); tries[position] = tries.get(position, 0) + 1
            if type(bound[9]) is int and bound[9] == 200 and type(bound[10]) is bytes and bound[10]: continue
            detail = dict(bound[13] or ())
            require(detail.get("retryable") is True and bound[9] is None, "durable_capture_retry_exhausted")
            with op[11]:
                completed = transport._OBS_COMPLETED.get(observed)
                require(type(completed) in (int, float) and 0 <= completed <= time.monotonic(),
                    "durable_capture_clock_refused")
                retries[position] = completed + (2 if tries[position] == 1 else 10)


def _failed_original_state(operation):
    """Negative-only original RAM state; never invoke a failed source guard."""
    record = transport._OPERATIONS.get(operation)
    prepared = _PRESERVATION_LEASES.get(operation)
    expected = prepared[1] if prepared is not None else (record[0] if type(record) is tuple and record else None)
    require(type(operation) is transport.CountCaptureOperation and type(expected) is tuple and len(expected) == 14
        and expected[0] is operation and operation._anchor is operation._identity is expected
        and type(record) is tuple and len(record) == 2 and record[0] is expected
        and operation in transport._FAILED, "durable_capture_preservation_changed")
    with expected[11]:
        state = transport._OPERATIONS[operation][1]
        require(type(state) is tuple and len(state) == 6 and all(type(state[index]) is tuple for index in (1, 2, 3))
            and len(state[1]) <= 528 and len(state[2]) <= 8 and len(state[3]) <= 528,
            "durable_capture_preservation_changed")
        return expected, state


def _checked_negative_report(operation, lease):
    registered_lease = _PRESERVATION_LEASES.get(operation)
    source_profile=transport.production_operation_is_original_source(operation)
    require(type(registered_lease) is tuple and len(registered_lease) == 4 and registered_lease[0] is lease
        and type(lease) is (negative.ProductionNegativeSourceView if source_profile else negative.OriginalPreservationLease),
        "durable_capture_preservation_changed")
    if source_profile:
        require(registered_lease[1] is transport.production_operation_original_binding(operation),
            "durable_capture_preservation_changed")
    # Read the report first. It stays truthful about retained private bodies
    # after the lease is blocked; the live binding below refuses there, and that
    # refusal would replace the real counts with zeros.
    report = negative.preservation_binding(lease)
    if source_profile and (type(report) is not dict
            or report.get("status") != "blocked_private_bytes_and_FDs_must_remain_alive"):
        negative.production_negative_retention_binding(lease)
    count_names = ("retained_opaque_observations", "originally_closed_negative_attempts",
        "verified_durable_negative_attempts", "pending_already_started_attempts")
    require(type(report) is dict and report.get("schema") == "si-negative-preservation-observation-v1"
        and type(report.get("requires_process_hold")) is bool and type(report.get("original_mount_FD_retained")) is bool
        and type(report.get("final_negative_manifest_issued")) is bool
        and type(report.get("status")) is str and report["status"] in {"blocked_private_bytes_and_FDs_must_remain_alive",
            "negative_quarantine_incomplete_process_must_remain_alive", "negative_quarantine_only",
            "preservation_manifest_sealed_only"}
        and report.get("budget_changes_performed") is False
        and all(type(report.get(name)) is int and 0 <= report[name] <= 528 for name in count_names)
        and type(report.get("authority")) is dict and all(type(name) is str for name in report["authority"]),
        "durable_capture_preservation_changed")
    profile = _PRESERVATION_PROFILES.get(operation)
    require(type(profile) is tuple and bool(profile), "durable_capture_preservation_changed")
    wanted = dict(profile)
    require(set(report["authority"]) == set(wanted) and all(type(report["authority"][name]) is type(value)
        and report["authority"][name] == value for name, value in wanted.items())
        and report["verified_durable_negative_attempts"] <= report["originally_closed_negative_attempts"],
        "durable_capture_preservation_changed")
    blocked = (report["requires_process_hold"] or report["pending_already_started_attempts"] != 0
        or not report["final_negative_manifest_issued"] or not report["original_mount_FD_retained"]
        or operation in _BLOCKED_OPERATIONS)
    if report["status"] == "blocked_private_bytes_and_FDs_must_remain_alive" or not report["original_mount_FD_retained"]:
        _BLOCKED_OPERATIONS.add(operation)
    permanent = operation in _BLOCKED_OPERATIONS
    summary = {"schema": "si-count-negative-capture-state-v1",
        "status": "preservation_blocked" if permanent else "preservation_incomplete" if blocked else "negative_preservation_complete",
        "requires_process_hold": blocked, "original_mount_FD_retained": report["original_mount_FD_retained"],
        "final_negative_manifest_issued": report["final_negative_manifest_issued"],
        "source_or_process_closure_claimed": False,
        **{name: report[name] for name in count_names}, "budget_changes_performed": False,
        "additional_HTTP_from_preservation": 0, "authority": authority()}
    raw = canonical_json(summary).encode()
    _NEGATIVE_STATUS[operation] = registered_lease, raw, hash_bytes(raw)
    _NEGATIVE_ORIGINS[operation] = _NEGATIVE_STATUS[operation]
    return summary


def _blocked_negative_summary(operation):
    _BLOCKED_OPERATIONS.add(operation)
    summary = {"schema": "si-count-negative-capture-state-v1", "status": "preservation_blocked",
        "requires_process_hold": True, "original_mount_FD_retained": False,
        "final_negative_manifest_issued": False, "source_or_process_closure_claimed": False,
        "retained_opaque_observations": 0, "originally_closed_negative_attempts": 0,
        "verified_durable_negative_attempts": 0, "pending_already_started_attempts": 0,
        "budget_changes_performed": False, "additional_HTTP_from_preservation": 0, "authority": authority()}
    raw = canonical_json(summary).encode()
    _NEGATIVE_STATUS[operation] = _PRESERVATION_LEASES.get(operation), raw, hash_bytes(raw)
    _NEGATIVE_ORIGINS[operation] = _NEGATIVE_STATUS[operation]
    return summary


def _preserve_failed_chunk(operation, volume, error):
    """Drain accepted work and quarantine only opaque already-received data.

    Called inside original volume/source contexts for every body failure.
    Late context-exit failures use the same independently retained original
    mount capability; no qualified source/root guard is bypassed or cleared.
    """
    transport._latch(operation)
    prepared = _PRESERVATION_LEASES.get(operation)
    previous = _PRESERVATION_HOLD.get(operation)
    original_error = previous[4] if type(previous) is tuple and len(previous) == 6 else error
    _PRESERVATION_HOLD[operation] = volume, prepared, None, (), original_error, object()
    try:
        anchor, state = _failed_original_state(operation)
        if prepared is None:
            # Mint failure precedes claim/key. Any accepted attempt here is an
            # unexpected preservation gap and must hold the process alive.
            if state[1] or state[2] or state[3]: return _blocked_negative_summary(operation)
            return None
        lease = prepared[0]
        while True:
            anchor, state = _failed_original_state(operation); retained = []
            _PRESERVATION_HOLD[operation] = volume, prepared, state, (), original_error, anchor
            for observation in state[3]:
                try:
                    if type(observation) is transport.HttpObservation:
                        observation = transport.downgrade_http_observation_for_preservation(observation)
                    require(type(observation) is transport.UnqualifiedHttpObservation,
                        "durable_capture_preservation_changed")
                    transport.drained_http_observation_binding(observation); retained.append(observation)
                    _PRESERVATION_HOLD[operation] = volume, prepared, state, tuple(retained), original_error, anchor
                    key = operation, observation
                    if key not in _NEGATIVE_ATTEMPTED:
                        _NEGATIVE_ATTEMPTED.add(key)  # Never retry a failed quarantine publication.
                        negative.preserve_failed_observation(lease, observation)
                except BaseException as preservation_error:
                    _remember_preservation_failure(operation, preservation_error)
                    _BLOCKED_OPERATIONS.add(operation)
                    if not any(item is observation for item in retained): retained.append(observation)
                    _PRESERVATION_HOLD[operation] = volume, prepared, state, tuple(retained), original_error, anchor
            try:
                report = _checked_negative_report(operation, lease)
                unused, drained = _failed_original_state(operation)
                if (not drained[2] and report["pending_already_started_attempts"] == 0
                        and not report["final_negative_manifest_issued"] and operation not in _BLOCKED_OPERATIONS
                        and operation not in _NEGATIVE_FINAL_ATTEMPTED):
                    _NEGATIVE_FINAL_ATTEMPTED.add(operation)
                    negative.finalize_failed_chunk(lease)
                    report = _checked_negative_report(operation, lease)
            except BaseException as preservation_error:
                _remember_preservation_failure(operation, preservation_error)
                report = _blocked_negative_summary(operation)
            unused, current = _failed_original_state(operation)
            if operation in _BLOCKED_OPERATIONS: return report
            if not current[2] and report["pending_already_started_attempts"] == 0: return report
            # Existing protected wire calls drain into opaque originals. No
            # lock is held while waiting, including the original short gap
            # after inflight-pop but before observation issuance. Never
            # reserve/retry/read a key/start a GET or reset qualification.
            time.sleep(0.05)
    except BaseException as preservation_error:
        _remember_preservation_failure(operation, preservation_error)
        return _blocked_negative_summary(operation)


def _negative_summaries():
    summaries = []
    for operation, record in tuple(_NEGATIVE_STATUS.items()):
        try:
            require(type(record) is tuple and len(record) == 3 and _NEGATIVE_ORIGINS.get(operation) is record
                and type(record[1]) is bytes and hash_bytes(record[1]) == record[2], "durable_capture_preservation_changed")
            summary = json.loads(record[1])
            require(type(summary) is dict and type(summary.get("requires_process_hold")) is bool,
                "durable_capture_preservation_changed")
            summaries.append(summary)
        except BaseException: _BLOCKED_OPERATIONS.add(operation)
    return summaries


def _fixed_hold_diagnostic(value):
    """Recheck exact fixed fields; never serialize an exception or its text."""
    categories = frozenset(("local_contract_refusal", "unknown_local_error", "local_os_error",
        "lane_guard_refusal", "platform_refusal", "keychain_refusal", "local_type_error",
        "local_name_error", "local_memory_error", "local_timeout"))
    errnos = frozenset(("EACCES", "EPERM", "EMFILE", "ENFILE", "ENOSPC", "ENOMEM", "ENOENT",
        "EIO", "ETIMEDOUT", "EEXIST", "EBADF", "EINVAL", "ENOTSUP"))
    require(type(value) is dict and len(value) == 3 and all(type(key) is str for key in value)
        and set(value) == {"category", "errno_name", "contract_code"}, "durable_capture_preservation_changed")
    category, number, code = value["category"], value["errno_name"], value["contract_code"]
    require(type(category) is str and category in categories
        and (number is None or type(number) is str and number in errnos)
        and (code is None or type(code) is str and len(code) <= 256 and code in _HOLD_CONTRACT_CODES),
        "durable_capture_preservation_changed")
    return {"category": category, "errno_name": number, "contract_code": code}


def _remember_preservation_failure(operation, error):
    """Best-effort bounded RAM-only observations; cannot release a hold."""
    try:
        detail = _fixed_hold_diagnostic(failure_summary(error))
        previous = _PRESERVATION_FAILURES.get(operation, ())
        require(type(previous) is tuple and (not previous
            or _PRESERVATION_FAILURE_ORIGINS.get(operation) is previous), "durable_capture_preservation_changed")
        item = tuple(detail.items())
        if item not in previous and len(previous) < 16:
            updated = (*previous, item)
            _PRESERVATION_FAILURES[operation] = _PRESERVATION_FAILURE_ORIGINS[operation] = updated
    except BaseException:
        pass  # Diagnostic failure cannot alter mandatory private retention.


def _hold_accounting(operation):
    """Authenticate original pure journals after FAILED; never a public guard."""
    names = ("closed_chunks", "new_START_reservations", "cumulative_START_reservations_upper_bound",
        "closed_charged_bytes", "outstanding_full_page_bytes", "cumulative_charged_plus_reserved_bytes",
        "permanent_unknown_START_upper_debits", "permanent_unknown_byte_debits")
    unknown = {"availability": "unavailable", **{name: None for name in names},
        "actual_START_or_HTTP_observation": False}
    try:
        op, operation_state = _failed_original_state(operation); budget = op[1]
        require(type(budget) is accounting.DurableCountBudget, "durable_capture_preservation_changed")
        with accounting._lock(budget):
            journal = accounting.settled_chunk_accounting(budget)
            profile = tuple(getattr(research_budget, name) for name in ("PRIOR_STARTS", "PRIOR_CHARGED_BYTES",
                "MAXIMUM_CUMULATIVE_STARTS", "MAXIMUM_CUMULATIVE_BYTES", "MAXIMUM_RESPONSE_BYTES"))
            require(type(_HOLD_BASELINE) is tuple and len(_HOLD_BASELINE) == 5
                and all(type(actual) is int and type(wanted) is int and actual == wanted
                    for actual, wanted in zip(profile, _HOLD_BASELINE)), "durable_capture_preservation_changed")
            prior, historical_bytes, maximum_starts, maximum_bytes, page_bytes = profile
            original = accounting._BUDGETS.get(budget)
            require(type(original) is tuple and len(original) == 3 and original[0] is budget
                and original[1] is budget._anchor is budget._identity
                and original[2] is budget._state and journal[0] is budget
                and journal[1] is original[1][3] is op[3] and journal[2] is op[2],
                "durable_capture_preservation_changed")
            operative = op[2].budget_profile()
            require(operative["known_baseline_START_debits"] == prior
                and operative["known_baseline_charged_bytes"] == historical_bytes
                and operative["maximum_cumulative_STARTs"] == maximum_starts
                and operative["maximum_cumulative_bytes"] == maximum_bytes
                and operative["maximum_response_bytes"] == page_bytes,
                "durable_capture_preservation_changed")
            initial_starts, initial_bytes = operative["initial_START_upper_bound"], operative["initial_byte_upper_bound"]
            state = original[2]
            require(type(state) is tuple and len(state) == 5 and type(state[1]) is tuple
                and type(state[2]) is tuple and len(state[1]) <= maximum_starts - initial_starts and len(state[2]) <= 528
                and type(state[0]) is int and type(op[4]) is int and op[4] > 0
                and type(state[4]) is int and 0 <= state[4] <= maximum_bytes,
                "durable_capture_preservation_changed")
            if state[0] != op[4]:
                # A late failure can occur after the irreversible append and
                # before the worker's outer closure. Show the genuine journal
                # only if that append belongs to this exact operation roster.
                require(state[0] == op[4] + 1 and not state[2] and journal[3]
                    and journal[3][-1][2] == op[4] and type(operation_state) is tuple
                    and not operation_state[2], "durable_capture_preservation_changed")
                settled_tickets = journal[3][-1][3]
                started_tickets = operation_state[1]
                require(len(settled_tickets) == len(started_tickets)
                    and {id(ticket) for ticket in settled_tickets} == {id(ticket) for ticket in started_tickets},
                    "durable_capture_preservation_changed")
            for ordinal, ticket in enumerate(state[1], 1):
                part = accounting._TICKETS.get(ticket) if type(ticket) is accounting.CountAttemptTicket else None
                require(type(part) is tuple and len(part) == 14 and part[0] is ticket
                    and ticket._anchor is ticket._identity is part and part[1] is budget and part[2] is op[2]
                    and part[12] is op[3] and type(part[4]) is int and part[4] == ordinal
                    and type(part[11]) is int and part[11] == page_bytes,
                    "durable_capture_preservation_changed")
            require(all(accounting._TICKETS[ticket][3] == state[0] for ticket in state[2]),
                "durable_capture_preservation_changed")
            starts, outstanding = len(state[1]), len(state[2]) * page_bytes
            total = initial_bytes + state[4] + outstanding
            require(initial_starts + starts <= maximum_starts and total <= maximum_bytes,
                "durable_capture_preservation_changed")
            return {"availability": "authenticated_original_pure_journal", "closed_chunks": len(journal[3]),
                "new_START_reservations": starts, "cumulative_START_reservations_upper_bound": initial_starts + starts,
                "closed_charged_bytes": state[4], "outstanding_full_page_bytes": outstanding,
                "permanent_unknown_START_upper_debits": operative["permanent_unknown_START_upper_debits"],
                "permanent_unknown_byte_debits": operative["permanent_unknown_byte_debits"],
                "cumulative_charged_plus_reserved_bytes": total, "actual_START_or_HTTP_observation": False}
    except BaseException:
        return unknown


def _hold_diagnostics(operation):
    result = {"original_failure": {"availability": "unavailable", "fixed_diagnostic": None},
        "preservation_failures": {"availability": "unavailable", "fixed_diagnostics": None,
            "maximum_reported": 16, "negative_registry_authenticated": False}, "accounting": _hold_accounting(operation)}
    try:
        op, unused = _failed_original_state(operation)
        held = _PRESERVATION_HOLD.get(operation)
        require(type(held) is tuple and len(held) == 6 and held[5] is op,
            "durable_capture_preservation_changed")
        result["original_failure"] = {"availability": "available",
            "fixed_diagnostic": _fixed_hold_diagnostic(failure_summary(held[4]))}
    except BaseException:
        pass
    try:
        failures = _PRESERVATION_FAILURES.get(operation, ())
        require(type(failures) is tuple and (not failures
            or failures is _PRESERVATION_FAILURE_ORIGINS.get(operation)) and len(failures) <= 16,
            "durable_capture_preservation_changed")
        details = [_fixed_hold_diagnostic(dict(item)) for item in failures]
        result["preservation_failures"] = {"availability": "available_partial", "fixed_diagnostics": details,
            "maximum_reported": 16, "negative_registry_authenticated": False}
        prepared = _PRESERVATION_LEASES.get(operation)
        require(type(prepared) is tuple and len(prepared) == 4
            and type(prepared[0]) in (negative.OriginalPreservationLease, negative.ProductionNegativeSourceView),
            "durable_capture_preservation_changed")
        lease = prepared[0]; anchor = negative._original_anchor(lease)
        require(lease._anchor is lease._identity is anchor and anchor[1] is operation
            and anchor[2] is prepared[1] and anchor[3] is prepared[2], "durable_capture_preservation_changed")
        with anchor[10]:
            state = negative._STATES.get(lease)
            require(type(state) is tuple and len(state) == 3 and state is negative._STATE_PINS.get(lease)
                and type(state[2]) is tuple and len(state[2]) <= 528, "durable_capture_preservation_changed")
            for value in state[2]:
                detail = _fixed_hold_diagnostic(value)
                if detail not in details and len(details) < 16: details.append(detail)
        result["preservation_failures"] = {"availability": "available", "fixed_diagnostics": details,
            "maximum_reported": 16, "negative_registry_authenticated": True}
    except BaseException:
        pass
    return result


def _retention_summary():
    summaries = _negative_summaries()
    operations = tuple(_PRESERVATION_HOLD)
    require(len(operations) <= 133, "durable_capture_preservation_changed")
    return {"schema": "si-count-private-retention-hold-v1", "status": "preservation_blocked",
        "requires_process_hold": True, "blocked_operations": len(_BLOCKED_OPERATIONS) or len(summaries),
        "known_private_observations_retained": sum(item["retained_opaque_observations"] for item in summaries),
        "known_private_observations_are_complete": False,
        "operation_diagnostics": [_hold_diagnostics(operation) for operation in operations],
        "additional_HTTP_from_hold": 0, "new_claims_from_hold": 0, "new_STARTs_from_hold": 0,
        "new_credentials_from_hold": 0, "authority": authority()}


def _requires_process_hold():
    summaries = _negative_summaries()
    return bool(_BLOCKED_OPERATIONS) or any(summary["requires_process_hold"] for summary in summaries)


def _persist_hold_report(raw):
    """Durable owner-only copy of the fixed hold projection; never a release.

    Only this process retains unexported RAM bytes. A launcher's lifetime is
    a prospective risk; exec13448's disappearance cause is UNKNOWN. The copy
    lets the projection's accounting outlive
    stdout and the process. Its name is the SHA-256 of its exact bytes, so a
    truncated or edited copy is self-evidently invalid; no file is replaced.
    """
    require(type(raw) is str and bool(raw), "durable_capture_hold_report_refused")
    record = {"schema": "si-count-hold-report-v1",
        "written_at_utc": datetime.now(timezone.utc).isoformat(timespec="microseconds"),
        "process_id": os.getpid(), "retention_summary": json.loads(raw),
        "private_bytes_retained_only_by_holding_process": True, "release_or_settlement_authority": False}
    data = canonical_json(record).encode()
    require(0 < len(data) <= 2 * 1024 ** 2, "durable_capture_hold_report_refused")
    digest = hash_bytes(data); directory = HOLD_REPORT_DIRECTORY
    require(type(directory) is type(ROOT) and directory.is_absolute()
        and directory.resolve() == directory, "durable_capture_hold_report_refused")
    containing = directory.parent
    def directory_pin(info, *, report=False):
        mode = stat.S_IMODE(info.st_mode)
        require(stat.S_ISDIR(info.st_mode) and info.st_uid == os.getuid()
            and (mode == 0o700 if report else not mode & 0o022), "durable_capture_hold_report_refused")
        return info.st_dev, info.st_ino, info.st_uid, info.st_gid, mode
    def file_pin(info, size):
        require(stat.S_ISREG(info.st_mode) and info.st_uid == os.getuid()
            and stat.S_IMODE(info.st_mode) == 0o400 and info.st_nlink == 1 and info.st_size == size,
            "durable_capture_hold_report_refused")
        return info.st_dev, info.st_ino, info.st_uid, info.st_gid, stat.S_IMODE(info.st_mode), info.st_nlink
    parent_pin = directory_pin(containing.lstat())
    parent = os.open(containing, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    name = "hold-" + digest + ".json"
    try:
        def check_parent():
            require(containing.resolve() == containing
                and directory_pin(os.fstat(parent)) == parent_pin
                and directory_pin(containing.lstat()) == parent_pin, "durable_capture_hold_report_refused")
        check_parent()
        try: os.mkdir(directory.name, mode=0o700, dir_fd=parent)
        except FileExistsError: pass
        named = os.stat(directory.name, dir_fd=parent, follow_symlinks=False)
        report_pin = directory_pin(named, report=True)
        report = os.open(directory.name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent)
        try:
            def check_directory():
                check_parent()
                require(directory.resolve() == directory
                    and directory_pin(os.fstat(report), report=True) == report_pin
                    and directory_pin(os.stat(directory.name, dir_fd=parent, follow_symlinks=False), report=True) == report_pin
                    and directory_pin(directory.lstat(), report=True) == report_pin,
                    "durable_capture_hold_report_refused")
            check_directory()
            fd = os.open(name, os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o400, dir_fd=report)
            try:
                os.fchmod(fd, 0o400)  # Exact owner-only mode even under a restrictive umask; fresh inode only.
                created = file_pin(os.fstat(fd), 0)
                def check_file(size):
                    check_directory()
                    require(file_pin(os.fstat(fd), size) == created
                        and file_pin(os.stat(name, dir_fd=report, follow_symlinks=False), size) == created,
                        "durable_capture_hold_report_refused")
                offset = 0
                while offset < len(data):
                    check_file(offset)
                    amount = os.write(fd, memoryview(data)[offset:])
                    require(type(amount) is int and 0 < amount <= len(data) - offset,
                        "durable_capture_hold_report_refused")
                    offset += amount
                def full_file_stamp(info):
                    return (*file_pin(info, len(data)), info.st_size, info.st_mtime_ns, info.st_ctime_ns,
                        getattr(info, "st_flags", None))
                sealed = full_file_stamp(os.fstat(fd))
                def check_sealed():
                    check_file(len(data))
                    require(full_file_stamp(os.fstat(fd)) == sealed
                        and full_file_stamp(os.stat(name, dir_fd=report, follow_symlinks=False)) == sealed,
                        "durable_capture_hold_report_refused")
                check_sealed(); os.fsync(fd); check_sealed()
                os.fsync(report); check_sealed()
                # This existing directory owns the newly created report-directory link.
                os.fsync(parent); check_sealed()
                # Read only this invocation's original O_EXCL inode. No named file is reopened or adopted.
                os.lseek(fd, 0, os.SEEK_SET); remaining, blocks = len(data), []
                while remaining:
                    check_sealed(); amount = min(65536, remaining)
                    block = os.read(fd, amount)
                    require(type(block) is bytes and 0 < len(block) <= amount,
                        "durable_capture_hold_report_refused")
                    blocks.append(block); remaining -= len(block); check_sealed()
                require(b"".join(blocks) == data, "durable_capture_hold_report_refused")
                check_sealed()
            finally: os.close(fd)
            check_directory()
            require(full_file_stamp(os.stat(name, dir_fd=report, follow_symlinks=False)) == sealed,
                "durable_capture_hold_report_refused")
        finally: os.close(report)
        check_parent()
        require(directory_pin(os.stat(directory.name, dir_fd=parent, follow_symlinks=False), report=True) == report_pin,
            "durable_capture_hold_report_refused")
    finally: os.close(parent)
    # Successful descriptor cleanup cannot hide a last named-entry change.
    require(containing.resolve() == containing and directory.resolve() == directory
        and directory_pin(containing.lstat()) == parent_pin
        and directory_pin(directory.lstat(), report=True) == report_pin
        and full_file_stamp((directory / name).lstat()) == sealed, "durable_capture_hold_report_refused")
    return digest


def _retain_failed_process():
    """Keep independent ROFDs/private bytes alive; no network or cleanup API."""
    require(_requires_process_hold(), "durable_capture_retention_required")
    if "announced" not in _RETENTION_ANNOUNCED:
        raw = durable = None
        try: raw = canonical_json(_retention_summary())
        except BaseException: pass  # No summary failure authorizes losing private RAM/FDs.
        if raw is not None:
            # Durable copy first: an unread stdout pipe can block, and its
            # reader can vanish with the launching session.
            try: durable = _persist_hold_report(raw)
            except BaseException: pass  # A failed copy never releases the hold.
            try:
                print(raw, flush=True)
                print(canonical_json({"schema": "si-count-hold-report-persistence-v1",
                    "durable_report_written": durable is not None, "durable_report_sha256": durable}), flush=True)
            except BaseException:
                pass  # No notification failure authorizes losing private RAM/FDs.
        _RETENTION_ANNOUNCED.add("announced")
    while True: time.sleep(30)


def _fill_live_chunk(operation, volume, lease, budget):
    base = source_lease_binding(lease)[11]
    for path in (base, base / "starts", base / "received", base / "responses"):
        _new_directory(operation, path)
    with _owned(operation, transport._control_directory(operation, "claim")) as owned:
        with controls.prepare_owned_count_claim(owned, operation,
                boundary=lambda: _source_boundary(lease)) as claim: pass
    chunk = budget.public_summary()["current_chunk"]
    _schedule_chunk_attempts(operation, budget, claim)
    candidate = operation.freeze_provisional_root()
    for role in transport.FINAL_ROLES:
        with _owned(operation, transport._control_directory(operation, role)) as owned:
            with controls.prepare_owned_count_final_control(owned, operation, candidate, role=role,
                    boundary=lambda: _source_boundary(lease)) as final: pass
        operation.accept_final_control(final)
    _RUNS[operation] = transport.operation_binding(operation), candidate, volume, claim, object()
    _RUN_ORIGINS[operation] = _RUNS[operation]
    _audit_membership(operation, candidate); volume.check()
    from scripts import short_interest_count_checkpoint as checkpoints
    checkpoint = checkpoints.publish_provisional_chunk_checkpoint(operation, candidate)
    bound = checkpoints.checkpoint_binding(checkpoint)
    require(type(bound) is tuple and len(bound) == 12 and bound[1] is operation
        and bound[2] is candidate and bound[3] == "chunk", "durable_capture_checkpoint_changed")
    _WRITTEN_CHECKPOINTS[operation] = checkpoint, bound
    if not transport.production_operation_is_original_source(operation) and chunk == len(budget.plan._parts[3]):
        round_cap = checkpoints.publish_provisional_round_checkpoint(operation, candidate)
        round_bound = checkpoints.checkpoint_binding(round_cap)
        require(round_bound[1] is operation and round_bound[2] is candidate and round_bound[3] == "round",
            "durable_capture_checkpoint_changed")
    return candidate


def _retain_settled_contribution(budget, contribution):
    """Only an irreversible original account7 append admits the snapshot."""
    require(type(contribution) is transport_union.ClosedCountTransportContribution,
        "durable_capture_contribution_changed")
    original = transport_union.contribution_binding(contribution)
    journal = accounting.settled_chunk_accounting(budget)
    existing = _SETTLED_CONTRIBUTIONS.get(budget, ())
    require(type(existing) is tuple and (not existing or _CONTRIBUTION_ORIGINS.get(budget) is existing)
        and type(journal) is tuple and len(journal) == 4 and journal[0] is budget
        and type(journal[3]) is tuple and len(journal[3]) == len(existing) + 1
        and original[3] is budget and original[4] is journal[1] and original[2] is journal[2]
        and original[5] is journal[3][-1] and original[5][2] == len(existing) + 1,
        "durable_capture_contribution_changed")
    retained = (*existing, contribution)
    _SETTLED_CONTRIBUTIONS[budget] = _CONTRIBUTION_ORIGINS[budget] = retained


def _original_settled_contributions(budget):
    retained = _SETTLED_CONTRIBUTIONS.get(budget)
    journal = accounting.settled_chunk_accounting(budget)
    require(type(retained) is tuple and _CONTRIBUTION_ORIGINS.get(budget) is retained
        and len(retained) == len(journal[3]), "durable_capture_contribution_changed")
    for contribution, account in zip(retained, journal[3]):
        original = transport_union.contribution_binding(contribution)
        require(original[3] is budget and original[4] is journal[1] and original[2] is journal[2]
            and original[5] is account, "durable_capture_contribution_changed")
    return retained


def _capture_chunk(token, budget, *, root, runtime_head, actual_remote, complete_code_manifest):
    registered(); operation = volume = None
    try:
        with _prepare_registered_source_lease(token, budget, root=root, runtime_head=runtime_head,
                actual_remote=actual_remote, complete_code_manifest=complete_code_manifest) as lease:
            operation = transport.bind_registered_operation(lease, budget)
            with storage.prepare_registered_volume(root, operation=operation,
                    boundary=lambda: _source_boundary(lease)) as volume:
                operation.bind_volume(volume)
                from scripts import short_interest_count_checkpoint as checkpoints
                checkpoints.preflight_checkpoint_resources(operation, volume)
                preservation = negative.prepare_original_preservation_lease(operation, volume)
                require(type(preservation) is negative.OriginalPreservationLease,
                    "durable_capture_preservation_changed")
                _PRESERVATION_LEASES[operation] = preservation, transport.operation_binding(operation), volume, object()
                profile = negative.authority()
                require(type(profile) is dict and all(type(name) is str and type(value) in (bool, int)
                    for name, value in profile.items()) and profile.get("source_admitted") is False
                    and profile.get("budget_release_authority") is False and profile.get("HTTP_authority") is False
                    and profile.get("retry_authority") is False and profile.get("ready_for_backtest") is False,
                    "durable_capture_preservation_changed")
                _PRESERVATION_PROFILES[operation] = tuple(profile.items())
                try:
                    candidate = _fill_live_chunk(operation, volume, lease, budget)
                except BaseException as error:
                    report = _preserve_failed_chunk(operation, volume, error)
                    if report is not None and report["requires_process_hold"]: _retain_failed_process()
                    raise
            # Volume's original contexts/FDs have closed, source/code still held.
            volume.check_after_close(); source_lease_live_binding(lease)
        # Now source/code contexts and their fresh committed-code audits closed.
        result = _finish_original_chunk(operation, candidate)
        contribution = transport_union.freeze_closed_count_transport_contribution(result)
        budget.settle_closed_chunk(result)
        _retain_settled_contribution(budget, contribution)
        return result
    except BaseException as error:
        if operation is not None:
            report = _preserve_failed_chunk(operation, volume, error)
            if report is not None and report["requires_process_hold"]: _retain_failed_process()
        raise


def run_registered(root, *, runtime_head, actual_remote, complete_code_manifest, archive_code_manifest):
    registered(); _require_lane_root(root)
    source_scope.require_dispatch_allowed()
    token = load_registered_closed_archive(root, runtime_head=runtime_head, actual_remote=actual_remote,
        complete_code_manifest=archive_code_manifest)
    plan = freeze_recovery_from_archive(token); budget = accounting.open_durable_count_budget(plan)
    closed = []
    for unused in range(1, len(plan._parts[3]) + 1):
        closed.append(_capture_chunk(token, budget, root=root, runtime_head=runtime_head,
            actual_remote=actual_remote, complete_code_manifest=complete_code_manifest))
        progress = budget.public_summary()
        try:
            print(canonical_json({"schema": "si-count-registered-capture-progress-v1", "stage": "original_chunk_closed",
                "closed_chunks": progress["closed_chunks"], "planned_chunks": len(plan._parts[3]),
                "cumulative_START_reservations_upper_bound": progress["cumulative_START_debits_upper_bound"],
                "cumulative_charged_plus_reserved_bytes": progress["cumulative_charged_plus_reserved_bytes"],
                "source_qualified": False, "qc_attempts": 0}), flush=True)
        except OSError:
            pass  # Optional progress transport cannot discard settled data.
    union = transport_union.seal_count_transport_union(sourcelease_model(token), plan,
        _original_settled_contributions(budget), budget)
    from scripts import short_interest_count_checkpoint as checkpoints
    roots = checkpoints.final_checkpoint_roots()
    result = {"schema": "si-durable-count-transport-round-v1", "status": "transport_union_only_source_unqualified",
        "closed_chunks": len(closed), "transport_union": union.public_summary(), "transport_union_sha256": union.sha256,
        "checkpoint_roots": roots, "authority": authority()}
    # No saved pre-exit file is relabelled process closure. Only a separately
    # Main-observed actual exit0 plus independent roots can authorize rereading.
    canonical_json(result); checkpoints.audit_original_checkpoint_roots()
    return result


def _production_runtime_store():
    leases,runtimes,failed={}, {}, set();reject=require
    def issue_lease(lease,anchor,permission,frame):
        reject(frame is sys._getframe(1) and frame.f_code is _SOURCE_OPERATION_CONTEXT_CODE
            and frame.f_globals is globals() and frame.f_locals.get("lease") is lease
            and frame.f_locals.get("source") is anchor,"durable_source_factory")
        bound=source_permission_binding(permission);prepared=_source_production_preparing_record(bound[5][0])
        clock=_source_permission_original(permission)[2]
        leases[lease]=(anchor,permission,bound,prepared[1],prepared[2],clock,"BINDING",frame,anchor[14],None)
    def is_source(lease):return type(lease) is CountSourceLease and lease in leases
    def lease_row(lease,*,failed_ok=False):
        try:
            row=leases.get(lease) if type(lease) is CountSourceLease else None
            reject(type(row) is tuple and lease._anchor is lease._identity is row[0]
                and (failed_ok or lease not in failed),"durable_source_changed");return row
        except BaseException:
            if type(lease) is CountSourceLease and lease in leases:failed.add(lease)
            raise
    def lease_phase(lease,phase,witness=None):
        row=lease_row(lease);caller=sys._getframe(1)
        reject(caller.f_globals is globals() and caller.f_code in (_SOURCE_OPERATION_CONTEXT_CODE,_SOURCE_FINISH_CODE),"durable_source_factory")
        reject((row[6],phase) in (("BINDING","LIVE"),("LIVE","CLOSING"),("CLOSING","CLOSED")),"durable_source_not_live")
        leases[lease]=(*row[:6],phase,row[7],row[8],witness)
    def tick(lease):
        row=lease_row(lease);row[5].check();now=time.monotonic()
        reject(type(now) in (int,float) and row[0][14]<=row[8]<=now<=row[2][11],"durable_capture_clock_refused")
        leases[lease]=(*row[:8],now,row[9]);return leases[lease]
    def issue_runtime(runtime,anchor,frame):
        reject(frame is sys._getframe(1) and frame.f_code is _SOURCE_OPERATION_CONTEXT_CODE and frame.f_globals is globals()
            and frame.f_locals.get("runtime") is runtime and frame.f_locals.get("anchor") is anchor
            and runtime not in runtimes,"durable_source_factory")
        runtimes[runtime]=(anchor,frame,"LIVE",None,None)
    def runtime_row(runtime):
        try:
            row=runtimes.get(runtime) if type(runtime) is ProductionCountSourceRuntime else None
            reject(type(row) is tuple and runtime._anchor is row[0] and runtime not in failed,"durable_source_changed");return row
        except BaseException:
            if type(runtime) is ProductionCountSourceRuntime and runtime in runtimes:failed.add(runtime)
            raise
    def runtime_update(runtime,phase,candidate=None,closed=None):
        row=runtime_row(runtime);caller=sys._getframe(1)
        reject(caller.f_globals is globals() and caller.f_code in (_SOURCE_OPERATION_CONTEXT_CODE,_SOURCE_EXECUTE_CODE,_SOURCE_FINISH_CODE),"durable_source_factory")
        reject((row[2],phase) in (("LIVE","FILLED"),("FILLED","CLOSING"),("CLOSING","SETTLED")),"durable_source_changed")
        runtimes[runtime]=(row[0],row[1],phase,candidate if candidate is not None else row[3],closed)
    def fail(value):
        failed.add(value)
        if type(value) is ProductionCountSourceRuntime and value in runtimes:
            lease=runtimes[value][0][4];failed.add(lease)
    def preservation_origin(role,frame):
        matches=tuple(row[0] for row in runtimes.values() if row[0][2][2][1] is role)
        reject(len(matches)<=1,"durable_capture_preservation_changed")
        if not matches:return None  # No original runtime means no dispatch could begin.
        origin=matches[0]
        reject(frame is origin[2][2][8].f_back and frame.f_globals is native_main.__dict__
            and frame.f_locals.get("role") is role,"durable_capture_preservation_changed")
        return origin
    return issue_lease,is_source,lease_row,lease_phase,tick,issue_runtime,runtime_row,runtime_update,fail,preservation_origin


(_production_source_lease_issue,_production_source_lease_is,_production_source_lease_record,
 _production_source_lease_phase,_production_source_lease_tick,_production_runtime_issue,
 _production_runtime_record,_production_runtime_update,_production_runtime_fail,
 _production_runtime_preservation_origin)=_production_runtime_store()


def preserve_production_source_worker_failure(role,error):
    """Negative-only outer worker boundary, including late original exits.

    The original worker frame derives its once-issued runtime. Failed/closed
    live callbacks are never reentered to recover the independent negative FD.
    This cannot issue a source capability, ticket, retry or positive closure.
    """
    origin = _production_runtime_preservation_origin(role, sys._getframe(1))
    if origin is None:
        return None
    _production_runtime_fail(origin[0])
    operation, volume = origin[5], origin[6]
    try:report=_preserve_failed_chunk(operation,volume,error)
    except BaseException as preservation_error:
        _remember_preservation_failure(operation,preservation_error)
        report=_blocked_negative_summary(operation)
    if report is not None and report["requires_process_hold"]:_retain_failed_process()
    return report


def _production_source_lease_binding(lease):
    try:
        row=_production_source_lease_record(lease);source=row[0];production_source_registered()
        with accounting._lock(source[5]):
            original_plan,unused=source[5]._guard(owner=False)
        require(source[4] is row[2][5][4] and original_plan is source[4] and len(source[4]._parts)==9
            and source[9]==source_scope.PRODUCTION_POLICY_SHA256 and source[10]==transport.PRODUCTION_SOURCE_OPERATOR_PROTOCOL_SHA256
            and source[12] is row[2][12] and source[14]==row[2][5][12],"durable_source_changed")
        return source
    except BaseException:_production_runtime_fail(lease);raise


def production_source_lease_linking_binding(lease,permission):
    row=_production_source_lease_record(lease);source=_production_source_lease_binding(lease)
    require(row[1] is permission and row[6]=="BINDING" and source_permission_binding(permission) is row[2],"durable_source_not_live")
    return source


def _production_source_lease_live_binding(lease, *, operation_permission=None):
    try:
        source = _production_source_lease_record(lease)[0]
        with source[12]:
            row = _production_source_lease_tick(lease)
            require(row[0] is source is _production_source_lease_binding(lease) and row[6] == "LIVE",
                "durable_source_not_live")
            if operation_permission is not None:
                require(operation_permission[0] is row[1] and operation_permission[1] is row[2],
                    "durable_source_changed")
            require(source_permission_binding(row[1]) is row[2], "durable_source_not_live")
            row[3].check()
            row[4].check()
            _production_source_lease_tick(lease)
            return source
    except BaseException:
        _production_runtime_fail(lease)
        raise


def _production_source_lease_terminal_binding(lease):
    try:
        row=_production_source_lease_record(lease);source=_production_source_lease_binding(lease)
        require(row[6]=="CLOSED" and type(row[9]) is tuple and row[9][0] is row[2]
            and row[9][1] is _SOURCE_PREPARATION_TERMINALS.get(row[2][5][0]),"durable_source_not_closed")
        row[5].check();return source
    except BaseException:_production_runtime_fail(lease);raise


def _production_source_lease_compat(lease):
    row=_production_source_lease_record(lease)
    return row[0],row[2][5][1],row[3],row[4],[row[6]],PRODUCTION_SOURCE_RUN_PROTOCOL_SHA256,[row[8]]


def production_source_activation_context(permission,operation,volume,retention):
    frame=sys._getframe(1).f_back
    require(frame is not None and frame.f_code is _SOURCE_OPERATION_CONTEXT_CODE and frame.f_globals is globals()
        and frame.f_locals.get("permission") is permission and frame.f_locals.get("operation") is operation
        and frame.f_locals.get("volume_view") is volume and frame.f_locals.get("negative_view") is retention,"durable_source_factory")
    source_permission_binding(permission)
    storage.production_source_volume_linking_binding(volume,permission,operation)
    negative.production_negative_retention_binding(retention)


def production_source_closing_context(operation,*,terminal=False):
    caller=sys._getframe(1).f_back
    require(caller is not None and caller.f_globals is globals() and caller.f_code in (_SOURCE_OPERATION_CONTEXT_CODE,_SOURCE_FINISH_CODE)
        and caller.f_locals.get("operation") is operation,"durable_source_factory")
    require(type(terminal) is bool and (terminal is (caller.f_code is _SOURCE_FINISH_CODE)),"durable_source_changed")


def _make_open_production_source_operation():
    entry,entry_code=_source_actual_entry,_source_actual_entry.__code__
    original_binding,binding_code=source_permission_binding,source_permission_binding.__code__
    lease_live,lease_live_code=_production_source_lease_live_binding,_production_source_lease_live_binding.__code__
    error=DurableCountCaptureRefusal
    def validate():
        if (entry.__code__ is not entry_code or source_permission_binding is not original_binding
                or original_binding.__code__ is not binding_code
                or _production_source_lease_live_binding is not lease_live or lease_live.__code__ is not lease_live_code):
            raise error("REFUSED: durable_source_changed")
        entry()
    @contextmanager
    def open_production_source_operation(permission):
        """One original joint binding; no supplied engine, manifest or operation."""
        validate();bound=original_binding(permission);production_source_registered()
        lease=operation=runtime=None
        try:
            with bound[12]:
                _source_permission_consume(permission)
                budget=accounting.open_durable_count_budget(bound[5][4])
                require(budget.plan is bound[5][4] and budget.public_summary()["current_chunk"]==1,"durable_source_budget_changed")
                source=(None,ROOT,bound[5][6],bound[5][7],bound[5][4],budget,
                    _conservative_archive_binding(bound[5][1],bound[5][2])[1][6],bound[5][8],bound[5][9],
                    source_scope.PRODUCTION_POLICY_SHA256,transport.PRODUCTION_SOURCE_OPERATOR_PROTOCOL_SHA256,
                    bound[7][2]/"capture",bound[12],bound[5][11],bound[5][12],object())
                lease=object.__new__(CountSourceLease);source=(lease,*source[1:]);lease._anchor=lease._identity=source
                _production_source_lease_issue(lease,source,permission,sys._getframe())
                operation=transport.bind_production_source_operation(permission,lease)
                volume_view=storage.link_production_source_volume(permission,operation)
                negative_view=negative.link_production_negative_view(permission,operation)
                transport.activate_production_source_operation(permission,operation,volume_view,negative_view)
                _production_source_lease_phase(lease,"LIVE")
                from scripts import short_interest_count_checkpoint as checkpoints
                checkpoints.preflight_checkpoint_resources(operation,volume_view)
                runtime=object.__new__(ProductionCountSourceRuntime)
                anchor=(runtime,permission,bound,budget,lease,operation,volume_view,negative_view,sys._getframe(),PRODUCTION_SOURCE_RUN_PROTOCOL_SHA256,object())
                runtime._anchor=anchor;_production_runtime_issue(runtime,anchor,sys._getframe())
                _PRESERVATION_LEASES[operation]=(negative_view,transport.operation_binding(operation),volume_view,object())
            _PRESERVATION_PROFILES[operation]=tuple(negative.authority().items())
            try:yield runtime
            finally:validate()
            row=_production_runtime_record(runtime);require(row[2]=="FILLED","durable_source_changed")
            transport.close_production_source_operation(operation);_production_source_lease_phase(lease,"CLOSING")
            _production_runtime_update(runtime,"CLOSING")
        except BaseException:
            if runtime is not None:_production_runtime_fail(runtime)
            if lease is not None:_production_runtime_fail(lease)
            if operation is not None:transport._latch(operation)
            raise
    return open_production_source_operation


open_production_source_operation=_make_open_production_source_operation()

_SOURCE_OPERATION_CONTEXT_CODE=open_production_source_operation.__wrapped__.__code__


def execute_production_source_chunk(runtime):
    try:
        row=_production_runtime_record(runtime);anchor=row[0];operation=anchor[5]
        require(row[2]=="LIVE" and sys._getframe(1) is anchor[2][2][8].f_back,"durable_source_factory")
        _production_source_lease_live_binding(anchor[4])
        try:candidate=_fill_live_chunk(operation,anchor[6],anchor[4],anchor[3])
        except BaseException as error:
            report=_preserve_failed_chunk(operation,anchor[6],error)
            if report is not None and report["requires_process_hold"]:_retain_failed_process()
            raise
        _production_runtime_update(runtime,"FILLED",candidate)
        return None
    except BaseException:_production_runtime_fail(runtime);raise


_SOURCE_EXECUTE_CODE=execute_production_source_chunk.__code__


_SOURCE_LOCAL_SETTLEMENTS={}


def finish_production_source_chunk(runtime):
    try:
        row=_production_runtime_record(runtime);anchor=row[0];operation=anchor[5];permission=anchor[2]
        require(row[2]=="CLOSING" and sys._getframe(1) is permission[2][8].f_back,"durable_source_factory")
        terminal=_SOURCE_PREPARATION_TERMINALS.get(permission[5][0])
        require(type(terminal) is tuple and terminal[0] is permission[2][3] and terminal[1] is permission[5]
            and terminal[2] is permission[7] and terminal[5].f_code is prepare_production_source_worker.__wrapped__.__code__,"durable_source_not_closed")
        storage.production_source_volume_terminal_binding(anchor[6]);terminal[3].audit();terminal[4].check()
        witness=(permission,terminal,storage.production_source_volume_terminal_binding(anchor[6]),sys._getframe(),object())
        _production_source_lease_phase(anchor[4],"CLOSED",witness)
        transport.close_production_source_operation(operation,terminal=True)
        closed=_finish_production_original_chunk(operation,row[3],runtime)
        contribution=transport_union.freeze_closed_count_transport_contribution(closed)
        anchor[3].settle_closed_chunk(closed);_retain_settled_contribution(anchor[3],contribution)
        roots=production_source_root_members(operation)
        metadata={"schema":"si-production-first-chunk-local-settlement-v1","chunk":1,
            "source_root_members":[[role,list(pin)] for role,path,pin in roots],
            "accounting_sha256":hash_payload({"plan":anchor[3].plan.sha256,"settled_chunks":1,
                "budget":anchor[3].public_summary()}),"authority":authority()}
        raw=canonical_json(metadata).encode();metadata["local_settlement_sha256"]=hash_bytes(raw)
        cap=object.__new__(ProductionLocalCountSettlement)
        original=(cap,runtime,anchor,closed,contribution,roots,canonical_json(metadata).encode(),sys._getframe(),object())
        cap._anchor=original;_SOURCE_LOCAL_SETTLEMENTS[cap]=original
        _production_runtime_update(runtime,"SETTLED",closed=closed)
        return cap
    except BaseException:_production_runtime_fail(runtime);raise


_SOURCE_FINISH_CODE=finish_production_source_chunk.__code__


def production_local_settlement_binding(cap):
    row = _SOURCE_LOCAL_SETTLEMENTS.get(cap) if type(cap) is ProductionLocalCountSettlement else None
    try:
        require(type(row) is tuple and len(row) == 9 and row[0] is cap and cap._anchor is row
            and row[7].f_code is _SOURCE_FINISH_CODE and row[7].f_globals is globals()
            and row[7].f_locals.get("cap") is cap and row[7].f_locals.get("original") is row,
            "durable_source_terminal_changed")
        runtime = _production_runtime_record(row[1])
        require(runtime[0] is row[2] and runtime[2] == "SETTLED" and runtime[4] is row[3],
            "durable_source_terminal_changed")
        operation = row[2][5]
        closed = row[3]
        original = reader._ISSUED.get(closed) if type(closed) is reader.ClosedCountChunk else None
        op = transport.operation_binding(operation)
        require(type(original) is tuple and len(original) == 6 and original[0] is closed
            and closed._anchor is closed._identity is original and closed not in reader._FAILED
            and original[2] is operation and original[3][0] is operation
            and op[0] is operation and op[12] is row[2][4], "durable_source_terminal_changed")
        return row
    except BaseException:
        if type(row) is tuple and len(row) == 9 and row[0] is cap:
            _production_runtime_fail(row[1])
        raise


def production_local_settlement_metadata(cap):
    row = production_local_settlement_binding(cap)
    try:
        return json.loads(row[6])
    except BaseException:
        _production_runtime_fail(row[1])
        raise


def production_source_runtime_binding(runtime):
    try:
        row=_production_runtime_record(runtime);anchor=row[0];frame=row[1]
        require(frame.f_code is _SOURCE_OPERATION_CONTEXT_CODE and frame.f_globals is globals()
            and frame.f_locals.get("runtime") is runtime and frame.f_locals.get("anchor") is anchor
            and anchor[0] is runtime and anchor[2] is _source_permission_original(anchor[1])[0],"durable_source_changed")
        return anchor
    except BaseException:_production_runtime_fail(runtime);raise


def _production_directory_registry():
    rows={};reject=require;code=_new_directory.__code__
    def issue(operation,path,pin,frame):
        reject(frame is sys._getframe(1) and frame.f_code is code and frame.f_globals is globals()
            and frame.f_locals.get("operation") is operation and frame.f_locals.get("path") is path
            and frame.f_locals.get("pin") is pin and transport.production_operation_is_original_source(operation),"durable_source_factory")
        prior=rows.get(operation,());reject(not any(row[0]==path for row in prior),"durable_capture_directory_changed")
        rows[operation]=(*prior,(path,pin,frame,object()))
    def get(operation):
        original=transport.production_operation_original_binding(operation);stored=rows.get(operation,())
        for path,pin,frame,nonce in stored:
            reject(frame.f_code is code and frame.f_globals is globals() and frame.f_locals.get("operation") is operation
                and frame.f_locals.get("path") is path and frame.f_locals.get("pin") is pin,"durable_capture_directory_changed")
        result=tuple((path,pin) for path,pin,frame,nonce in stored)
        reject(tuple(_DIRECTORIES.get(operation,()))==result,"durable_capture_directory_changed")
        return result
    return issue,get


_production_directory_issue,production_source_directory_pins=_production_directory_registry()


def production_source_root_members(operation):
    op=transport.production_operation_original_binding(operation)
    source=_production_source_lease_record(op[12],failed_ok=True)[0];mount=source[11].parent
    rows=[]
    for path,pin in production_source_directory_pins(operation):
        if path.parent==mount:
            require(path.name in ("capture","claim"),"durable_capture_member_changed");rows.append((path.name,path,pin))
    from scripts import short_interest_count_checkpoint as checkpoints
    item=checkpoints.original_source_root_member(operation)
    if item is not None:rows.append(item)
    retained=_PRESERVATION_LEASES.get(operation)
    if retained is not None:
        require(type(retained) is tuple and retained[1] is op,"durable_capture_preservation_changed")
        item=negative.production_negative_root_member(retained[0])
        if item is not None:rows.append(item)
    require(len({row[0] for row in rows})==len(rows) and all(row[0] in ("capture","claim","checkpoint","quarantine")
        and row[1].parent==mount and type(row[2]) is tuple and len(row[2])==4 for row in rows),"durable_capture_member_changed")
    return tuple(sorted(rows,key=lambda row:row[0]))


_SOURCE_CHUNK_TERMINALS={}


def _production_source_postchecks(operation, candidate):
    op = transport.operation_binding(operation)
    source = source_lease_terminal_binding(op[12])
    row = _RUNS.get(operation)
    require(type(row) is tuple and row is _RUN_ORIGINS.get(operation)
        and row[0] is op and row[1] is candidate, "durable_source_terminal_changed")
    volume = row[2]
    volume.check_after_close()
    volume_origin = storage.volume_binding(volume)
    require(transport.volume_for_operation(operation) is volume and volume_origin[1] is operation
        and volume_origin[2] / "capture" == source[11], "durable_source_terminal_changed")
    require(production_source_directory_pins(operation) == tuple(_DIRECTORIES.get(operation, ())),
        "durable_capture_directory_changed")
    _audit_code(op[7], _production_source_lease_record(op[12])[4], source[7])
    _audit_membership(operation, candidate)

    from scripts import short_interest_count_checkpoint as checkpoints
    checkpoint = _WRITTEN_CHECKPOINTS.get(operation)
    require(type(checkpoint) is tuple and len(checkpoint) == 2, "durable_capture_checkpoint_required")
    original = checkpoints.checkpoint_binding(checkpoint[0])
    require(type(original) is tuple and len(original) == 12 and original is checkpoint[1]
        and original[1] is operation and original[2] is candidate and original[3] == "chunk",
        "durable_capture_checkpoint_changed")
    audit = checkpoints.audit_original_checkpoint_roots()
    require(type(audit) is dict and audit.get("audit_context_closed") is True
        and type(audit.get("original_roots_checked")) is int and audit["original_roots_checked"] == 1
        and checkpoints.checkpoint_binding(checkpoint[0]) is original,
        "durable_capture_checkpoint_changed")
    volume.check_after_close()
    previous = _SOURCE_CHUNK_TERMINALS.get(operation)
    if previous is not None:
        witnessed = previous[0][3]
        require(type(witnessed) is tuple and len(witnessed) == 5 and witnessed[0] is volume
            and witnessed[1] is volume_origin and type(witnessed[2]) is bytes
            and hash_bytes(witnessed[2]) == witnessed[3]
            and canonical_json(volume.closed_summary()).encode() == witnessed[2]
            and type(witnessed[4]) is object, "durable_source_terminal_changed")
        require(transport.legacy.parallel.clock(previous[0][11]) <= transport.legacy.parallel.clock(transport._clock()),
            "durable_capture_clock_refused")
    source_lease_terminal_binding(op[12])


def _finish_production_original_chunk(operation,candidate,runtime):
    caller=sys._getframe(1);anchor=production_source_runtime_binding(runtime)
    require(caller.f_code is _SOURCE_FINISH_CODE and caller.f_globals is globals()
        and caller.f_locals.get("runtime") is runtime and anchor[5] is operation
        and operation not in _SOURCE_CHUNK_TERMINALS,"durable_source_factory")
    _production_source_postchecks(operation,candidate)
    op,original,claim,starts,finals=_capture_snapshot(operation,candidate);source=source_lease_terminal_binding(op[12])
    require(len(finals)==4,"durable_source_terminal_changed")
    manifest=controls.final_control_binding(finals[-1])[4][4];volume=anchor[6]
    raw=canonical_json(volume.closed_summary()).encode();vw=(volume,storage.volume_binding(volume),raw,hash_bytes(raw),object())
    at = transport._clock()
    closed_at = transport.legacy.parallel.clock(at)
    began_at = transport.legacy.parallel.clock(source[13])
    require(began_at <= closed_at and all(began_at <= transport.legacy.parallel.clock(
        transport.http_observation_binding(observation)[12]) <= closed_at for observation in original[4]),
        "durable_capture_clock_refused")
    terminal=(operation,candidate,source,vw,claim,starts,original[4],original[5],finals,manifest,
        hash_bytes(manifest),at,object(),PRODUCTION_SOURCE_RUN_PROTOCOL_SHA256)
    _SOURCE_CHUNK_TERMINALS[operation]=(terminal,anchor,sys._getframe(),object())
    _production_source_postchecks(operation,candidate)
    return reader.issue_original_production_closed_chunk(operation,candidate,runtime)


def _production_terminal_chunk_binding(operation, candidate):
    try:
        row = _SOURCE_CHUNK_TERMINALS.get(operation)
        require(type(row) is tuple and len(row) == 4 and operation not in _TERMINAL_FAILED,
            "durable_source_terminal_changed")
        terminal, anchor, frame, nonce = row
        require(type(terminal) is tuple and len(terminal) == 14
            and terminal[0] is operation and terminal[1] is candidate
            and terminal[13] == PRODUCTION_SOURCE_RUN_PROTOCOL_SHA256 and type(nonce) is object,
            "durable_source_terminal_changed")
        require(type(frame) is FrameType and frame.f_code is _finish_production_original_chunk.__code__
            and frame.f_globals is globals() and frame.f_locals.get("terminal") is terminal
            and frame.f_locals.get("operation") is operation and frame.f_locals.get("candidate") is candidate
            and frame.f_locals.get("anchor") is anchor, "durable_source_terminal_changed")
        _production_source_postchecks(operation, candidate)
        require(_SOURCE_CHUNK_TERMINALS.get(operation) is row, "durable_source_terminal_changed")
        return terminal
    except BaseException:
        _TERMINAL_FAILED.add(operation)
        transport._latch(operation)
        raise


def _committed_CLI_manifest(guard, head):
    paths = code_paths(); manifest = {}
    guard.refresh()
    with archive_loader.count.old.cache.HeldFiles(tuple(ROOT / name for name in paths),
            protected=False, boundary=guard.check) as code:
        for name in paths:
            raw = code.read(ROOT / name, 8 * 1024 ** 2)
            committed = archive_loader.count.old.cache._git(ROOT, ["show", head + ":" + name], guard)
            require(hash_bytes(raw) == hash_bytes(committed), "durable_capture_code_changed")
            manifest[name] = hash_bytes(raw)
        code.check()
    guard.refresh(); _manifest_shape(manifest)
    return manifest


def _run_cli(arguments):
    registered(); _require_lane_root(ROOT)
    require(type(arguments) is argparse.Namespace and arguments.command == "run_registered"
        and all(type(value) is str and re.fullmatch(r"[0-9a-f]{40}", value)
            for value in (arguments.runtime_head, arguments.actual_remote)), "durable_capture_CLI_arguments_refused")
    source_scope.require_dispatch_allowed()
    guard = lane.LaneGuard(ROOT, expected_head=arguments.runtime_head, expected_remote=arguments.actual_remote)
    manifest = _committed_CLI_manifest(guard, arguments.runtime_head)
    archive_manifest = {name: manifest[name] for name in archive_loader.code_paths()}
    guard.refresh()
    print(canonical_json({"schema": "si-count-registered-capture-start-v1", "stage": "before_original_archive_replay",
        "runtime_HEAD": arguments.runtime_head, "actual_remote": arguments.actual_remote,
        "source_authority_sha256": SOURCE_AUTHORITY_SHA256, "run_protocol_sha256": RUN_PROTOCOL_SHA256,
        "new_HTTP_started": False, "authority": authority()}), flush=True)
    return run_registered(ROOT, runtime_head=arguments.runtime_head, actual_remote=arguments.actual_remote,
        complete_code_manifest=manifest, archive_code_manifest=archive_manifest)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Registered finite source-only count recovery")
    parser.add_argument("command", choices=("run_registered",))
    parser.add_argument("--runtime-head", required=True); parser.add_argument("--actual-remote", required=True)
    arguments = parser.parse_args(argv)
    try:
        result = _run_cli(arguments)
        print(canonical_json(result)); return 0
    except BaseException as error:
        if _requires_process_hold(): _retain_failed_process()
        print(canonical_json({"status": "refused", "fixed_diagnostic": failure_summary(error),
            "negative_preservation": _negative_summaries(), "authority": authority()}))
        return 2


if __name__ == "__main__":
    # Transport resolves this canonical module; never split its type/registry
    # identity by minting a second __main__.CountSourceLease.
    from scripts.capture_short_interest_durable_counts import main as canonical_main
    raise SystemExit(canonical_main())
