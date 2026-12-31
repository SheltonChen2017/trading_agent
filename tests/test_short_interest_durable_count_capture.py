"""Outer authority tests; original toy archive, explicit code/storage seams.

These tests create no actual image, native flags, credentials or provider
request. Archive tests execute the old real source-held toy producer/closures.
Other tests name their fabricated source/code/control/volume boundaries and
do not establish actual-domain durability or source readiness.
"""
from contextlib import contextmanager
from types import SimpleNamespace
import json
import os
import threading
from concurrent.futures import ThreadPoolExecutor

import pytest

from data.hashing import canonical_json, hash_bytes, hash_payload

# The runtime under test imports POSIX-only stdlib modules at import time, so
# this module cannot even be collected on the supported Windows host; see the
# lane record SI-CR18-001. Portable contract logic stays covered on POSIX.
pytest.importorskip(
    "resource",
    reason=(
        "the protected-capture runtime imports the POSIX-only module "
        "resource at import time; it cannot execute on this host, see the "
        "lane record SI-CR18-001"
    ),
)

from scripts import capture_short_interest_durable_counts as outer
from scripts import short_interest_count_durable_transport as transport
from test_short_interest_count_durable_budget import genuine_plan, isolated_registries_and_no_network
from test_short_interest_count_durable_transport import operation
from test_short_interest_count_epoch_ledger_loader import Harness, forbid_external_or_capture_seams


@pytest.fixture(autouse=True)
def fresh_outer_registries(monkeypatch, tmp_path_factory):
    # Every reached hold writes its durable report here, never into the lane.
    monkeypatch.setattr(outer, "HOLD_REPORT_DIRECTORY", tmp_path_factory.mktemp("hold") / "count_hold_reports")
    for name, value in (("_ARCHIVES", {}), ("_ARCHIVE_PLANS", {}), ("_ARCHIVE_FAILED", set()),
        ("_LEASES", {}), ("_LEASE_FAILED", set()), ("_LEASE_TERMINALS", {}), ("_LEASE_PHASES", {}),
        ("_LEASE_CLOCKS", {}), ("_RUNS", {}), ("_RUN_ORIGINS", {}), ("_TERMINAL_ORIGINS", {}),
        ("_TERMINALS", {}), ("_TERMINAL_FAILED", set()), ("_DIRECTORIES", {}), ("_PRESERVATION_HOLD", {})):
        monkeypatch.setattr(outer, name, value)
    for name, value in (("_PRESERVATION_LEASES", {}), ("_NEGATIVE_STATUS", {}), ("_NEGATIVE_ORIGINS", {}),
        ("_NEGATIVE_ATTEMPTED", set()), ("_BLOCKED_OPERATIONS", set()), ("_RETENTION_ANNOUNCED", set()),
        ("_SOURCE_BATCHES", {}), ("_SOURCE_BATCH_FAILED", set()), ("_NEGATIVE_FINAL_ATTEMPTED", set()),
        ("_PRESERVATION_PROFILES", {}), ("_PRESERVATION_FAILURES", {}), ("_PRESERVATION_FAILURE_ORIGINS", {})):
        monkeypatch.setattr(outer, name, value)
    monkeypatch.setattr(outer, "_SETTLED_CONTRIBUTIONS", {})
    monkeypatch.setattr(outer, "_CONTRIBUTION_ORIGINS", {})
    for name, value in (("_CONSERVATIVE_ARCHIVES", {}), ("_CONSERVATIVE_ATTEMPTED", set()),
        ("_CONSERVATIVE_FAILED", set()), ("_PREFLIGHTS", {}), ("_PREFLIGHT_FAILED", set()),
        ("_PREFLIGHT_ATTEMPTED", set()), ("_PREFLIGHT_ENDED", set()), ("_PREFLIGHT_CLOCKS", {}), ("_PREFLIGHT_PROFILES", {})):
        monkeypatch.setattr(outer, name, value)
    for name, value in (("_PREFLIGHT_TERMINALS", {}), ("_PREFLIGHT_TERMINAL_ISSUERS", {}),
        ("_CLOSED_PREFLIGHTS", {}), ("_CLOSED_PREFLIGHT_BY_CANDIDATE", {}),
        ("_CLOSED_PREFLIGHT_ATTEMPTED", set()), ("_CLOSED_PREFLIGHT_FAILED", set()),
        ("_CLOSED_PREFLIGHT_CANDIDATE_FAILED", set())):
        monkeypatch.setattr(outer, name, value)
    for name, value in (("_CHECKPOINT_FACTS", {}), ("_CHECKPOINT_FACTS_FAILED", set()),
        ("_CHECKPOINT_CAPS", {}), ("_CHECKPOINT_ROUND", {}), ("_WRITTEN_CHECKPOINTS", {})):
        monkeypatch.setattr(outer, name, value)
    for name, value in (("_ATTEMPT_SLOTS", {}), ("_ATTEMPT_BY_TICKET", {}), ("_RESPONSE_SLOTS", {}),
        ("_ATTEMPT_USED", set()), ("_RESPONSE_USED", set()), ("_ATTEMPT_RESULTS", {}), ("_WORKER_RETAINED", {})):
        monkeypatch.setattr(outer, name, value)
    for name, value in (("_CONTRIBUTIONS", {}), ("_PRIVATE_PROOFS", {}), ("_CLOSED_ORIGINS", {}),
        ("_UNIONS", {}), ("_FAILED", set()), ("_UNION_FAILED", set())):
        monkeypatch.setattr(outer.transport_union, name, value)


def test_default_registration_blocks_before_archive_key_claim_native_or_provider(monkeypatch, tmp_path):
    monkeypatch.setattr(outer, "SOURCE_AUTHORITY_SHA256", "PENDING")
    calls = []
    for obj, name in ((outer.archive_loader, "load_registered_count_epoch_ledger"),
        (outer.storage, "prepare_registered_volume"), (outer.transport, "read_named_keychain"),
        (outer.controls, "prepare_owned_count_claim"), (outer.transport.wire, "http")):
        monkeypatch.setattr(obj, name, lambda *a, **k: calls.append("FORBIDDEN"))
    with pytest.raises(outer.DurableCountCaptureRefusal, match="registration_pending"):
        outer.run_registered(tmp_path, runtime_head="a" * 40, actual_remote="b" * 40,
            complete_code_manifest={}, archive_code_manifest={})
    assert calls == [] and outer._ARCHIVES == outer._LEASES == outer._TERMINALS == {}


def test_operational_manifest_explicitly_binds_new_plan_and_historical_antecedents():
    paths = outer.code_paths()
    assert "research/short_interest_etf/native_count_recovery_budget.py" in paths
    assert paths == tuple(sorted(set(paths)))
    assert outer.protocol()["bound_antecedent_not_runtime_imported"] == [
        outer.antecedent.previous.WRAPPER, outer.antecedent.WRAPPER]


def test_cli_refusal_never_formats_exception_payload(monkeypatch, capsys):
    def refused(arguments): raise RuntimeError("PRIVATE TOKEN URL BODY")
    monkeypatch.setattr(outer, "_run_cli", refused)
    assert outer.main(["run_registered", "--runtime-head", "a" * 40, "--actual-remote", "b" * 40]) == 2
    value = __import__("json").loads(capsys.readouterr().out)
    assert value["status"] == "refused" and value["authority"]["ready_for_backtest"] is False
    assert outer.failure_summary(RuntimeError("PRIVATE TOKEN URL BODY"))["category"] == "unknown_local_error"


def test_original_toy_archive_issues_token_only_after_original_all_context_closure(monkeypatch, tmp_path):
    h = Harness(monkeypatch, tmp_path)
    with h.load() as loaded:
        model = loaded._anchor[0]
        assert model.public_summary()["START_debits"] == 50
    monkeypatch.setattr(outer, "BASELINE_LEDGER_SHA256", model.sha256)
    token = outer._token_from_original_closed_archive(loaded)
    saved = outer._archive_binding(token)
    assert saved[1] is loaded and saved[2] is loaded._anchor and saved[3] is model
    assert saved[6] is model._parts[1].query_plan and outer.sourcelease_model(token) is model
    assert saved[5] == hash_bytes(canonical_json(loaded.closed_summary()).encode())
    assert "saved_context_exited" in h.events
    with pytest.raises(outer.DurableCountCaptureRefusal, match="archive_capacity"):
        outer._token_from_original_closed_archive(loaded)


def test_live_or_failed_archive_cannot_issue_closed_token(monkeypatch, tmp_path):
    h = Harness(monkeypatch, tmp_path)
    with pytest.raises(outer.archive_loader._StageFailure):
        with h.load() as loaded:
            outer._token_from_original_closed_archive(loaded)
    assert outer._ARCHIVES == {}


def test_closed_archive_clone_or_matching_payload_is_not_genuine_origin(monkeypatch, tmp_path):
    h = Harness(monkeypatch, tmp_path)
    with h.load() as loaded: pass
    monkeypatch.setattr(outer, "BASELINE_LEDGER_SHA256", loaded._anchor[0].sha256)
    forged = object.__new__(outer.archive_loader.RegisteredCountEpochLedger)
    for name in outer.archive_loader.RegisteredCountEpochLedger.__slots__:
        if name != "__weakref__": object.__setattr__(forged, name, getattr(loaded, name))
    with pytest.raises(outer.archive_loader.CountEpochLoaderRefusal): outer._token_from_original_closed_archive(forged)
    assert outer._ARCHIVES == {}


@pytest.fixture
def fabricated_current_code_lease(monkeypatch, tmp_path):
    """Genuine plan/budget; explicit fake already-closed archive and code IO."""
    h = SimpleNamespace(plan=genuine_plan(monkeypatch), tick=100., events=[], fail_close=False)
    h.budget = outer.accounting.open_durable_count_budget(h.plan)
    monkeypatch.setattr(outer.source_scope, "require_dispatch_allowed", lambda: None)  # Explicit SOFTWARE-ONLY fixture seam.
    # genuine_plan is the eight-part plan; these cases exercise lease mechanics, and the
    # floor itself is tested by test_source_lease_refuses_floorless_plan_before_any_context.
    monkeypatch.setattr(outer, "_require_negative_exposure_floor", lambda plan: None)
    h.token = object.__new__(outer.OriginalClosedArchiveToken)
    model = h.plan._parts[1]; h.archive = (h.token, object(), object(), model, b"{}", "d" * 64,
        model._parts[1].query_plan, object())
    monkeypatch.setattr(outer, "registered", lambda: None)  # Explicit TEST ONLY registration.
    monkeypatch.setattr(outer, "_archive_binding", lambda token: h.archive if token is h.token else pytest.fail("bad archive"))
    outer._ARCHIVE_PLANS[h.token] = h.plan
    monkeypatch.setattr(outer, "ROOT", tmp_path); monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(outer, "code_paths", lambda: ("fabricated-current-code.py",))
    h.manifest = {"fabricated-current-code.py": "a" * 64}
    monkeypatch.setattr(outer, "CURRENT_CONSERVATIVE_PREFLIGHT_SHA256", hash_payload(outer.conservative_preflight_policy(outer.CURRENT_MAIN_V2)))
    monkeypatch.setattr(outer.time, "monotonic", lambda: h.tick)
    monkeypatch.setattr(outer.transport, "_clock", lambda: "2026-10-27T00:00:00Z")
    class Guard:
        def __init__(self, root, *, expected_head, expected_remote): self.root, self.head, self.remote = root, expected_head, expected_remote
        def check(self): h.events.append("current-root-check")
        def refresh(self):
            h.events.append("current-root+matching-remote-check")
            if getattr(h, "remote_advanced", False):
                raise outer.DurableCountCaptureRefusal("REFUSED: durable_capture_START_evidence_changed")
            return outer.lane._evidence({"schema": "si-bounded-batch-lane-evidence-v1", "HEAD": self.head,
                "branch": outer.BRANCH, "actual_remote": self.remote, "actual_ref": outer.lane.REF,
                "status": "clean", "maximum_HTTP_slots": 8})
        def binding(self): return self.root, self.head, self.remote
    monkeypatch.setattr(outer.lane, "LaneGuard", Guard)
    class Held:
        def __init__(self, paths, *, protected, boundary): self.boundary = boundary
        def __enter__(self): h.events.append("current-code-context-open"); return self
        def check(self): h.events.append("current-original-code-check")
        def __exit__(self, *args):
            h.events.append("current-original-code-context-exit")
            if h.fail_close: raise RuntimeError("FABRICATED_CODE_CONTEXT_FAILURE")
    monkeypatch.setattr(outer.archive_loader.count.old.cache, "HeldFiles", Held)
    def audit(root, guard, manifest, held=None):
        assert manifest == tuple(sorted(h.manifest.items()))
        h.events.append("current-held-committed-code-audit" if held is not None else "fresh-postcontext-committed-code-audit")
    monkeypatch.setattr(outer, "_audit_code", audit)
    h.context = lambda: outer._prepare_registered_source_lease(h.token, h.budget, root=tmp_path,
        runtime_head="c" * 40, actual_remote="b" * 40, complete_code_manifest=h.manifest)
    return h


_REAL_NEGATIVE_FLOOR = outer._require_negative_exposure_floor


def test_source_lease_refuses_floorless_plan_before_any_context(fabricated_current_code_lease, monkeypatch):
    # SI-CR27-008: even with the 052 gate replaced, the legacy eight-part plan never
    # reaches a code context, guard refresh, storage, claim or key.
    h = fabricated_current_code_lease
    monkeypatch.setattr(outer, "_require_negative_exposure_floor", _REAL_NEGATIVE_FLOOR)
    assert h.plan.negative_exposure() is None
    with pytest.raises(outer.DurableCountCaptureRefusal, match="durable_capture_plan_changed"):
        with h.context():
            pytest.fail("floorless plan yielded a source lease")
    assert h.events == []


def test_negative_floor_accepts_only_the_nine_part_conservative_plan(conservative_archive, monkeypatch):
    h = conservative_archive
    basis = outer.freeze_conservative_recovery_from_archive(h.token)
    plan = outer._conservative_archive_binding(h.token, basis)[4]
    assert plan.negative_exposure() is not None and plan.budget_profile()["initial_START_upper_bound"] == (
        plan._parts[1].public_summary()["START_debits"] + 8)
    outer._require_negative_exposure_floor(plan)
    for bad in (None, object(), "plan"):
        with pytest.raises(outer.DurableCountCaptureRefusal, match="durable_capture_plan_changed"):
            outer._require_negative_exposure_floor(bad)


def test_new_lease_uses_original_plan_query_lock_and_closed_archive_lineage(fabricated_current_code_lease):
    h = fabricated_current_code_lease
    with h.context() as lease:
        original = outer.source_lease_live_binding(lease)
        assert len(original) == 16 and original[0] is lease and original[4] is h.plan and original[5] is h.budget
        assert original[6] is h.archive[6] and type(original[12]) is outer._RLOCK_TYPE
        assert original[7] == tuple(sorted(h.manifest.items()))
        assert original[11].name == "capture" and original[11].parent.name == "mount"
    terminal = outer.source_lease_terminal_binding(lease)
    assert terminal is original and outer._source_boundary(lease) is original
    assert h.events.index("current-original-code-context-exit") < h.events.index("fresh-postcontext-committed-code-audit")


@pytest.mark.parametrize("failure", ["context-exit", "late-window", "state-replacement", "fresh-code"])
def test_no_source_terminal_witness_after_original_exit_or_postcheck_failure(fabricated_current_code_lease, monkeypatch, failure):
    h = fabricated_current_code_lease; lease = None
    if failure == "context-exit": h.fail_close = True
    if failure == "fresh-code":
        previous = outer._audit_code
        def audit(root, guard, manifest, held=None):
            if held is None: raise RuntimeError("FABRICATED_FRESH_CODE_FAILURE")
            return previous(root, guard, manifest, held)
        monkeypatch.setattr(outer, "_audit_code", audit)
    with pytest.raises((RuntimeError, outer.DurableCountCaptureRefusal)):
        with h.context() as lease:
            if failure == "late-window": h.tick += 3600
            if failure == "state-replacement": lease._anchor = tuple(list(lease._anchor))
    assert lease not in outer._LEASE_TERMINALS
    with pytest.raises(outer.DurableCountCaptureRefusal): outer.source_lease_terminal_binding(lease)


def test_closed_lease_never_reenters_live_or_reissues_after_a_failed_public_access(fabricated_current_code_lease):
    h = fabricated_current_code_lease
    with h.context() as lease: pass
    with pytest.raises(outer.DurableCountCaptureRefusal, match="not_live"): outer.source_lease_live_binding(lease)
    with pytest.raises(outer.DurableCountCaptureRefusal): outer.source_lease_terminal_binding(lease)
    assert lease in outer._LEASE_FAILED


@pytest.mark.parametrize("field", ["phase", "clock"])
def test_current_lease_phase_or_previous_clock_cannot_be_rebased(fabricated_current_code_lease, field):
    h = fabricated_current_code_lease
    with pytest.raises(outer.DurableCountCaptureRefusal):
        with h.context() as lease:
            record = outer._LEASES[lease]
            if field == "phase": record[4][0] = "CLOSED"
            else: record[6][0] -= 1
            outer.source_lease_live_binding(lease)
    assert lease not in outer._LEASE_TERMINALS


def prepare_original_test_operator(h, monkeypatch):
    """Original operator+lease core with explicit fixture Root/code registration."""
    for name, value in (("_OPERATIONS", {}), ("_FAILED", set()), ("_RESPONSE_CAPS", {}), ("_RECEIVED_CAPS", {}),
        ("_FINAL_CAPS", {}), ("_WINDOWS", {}), ("_REMOTE_BATCHES", {}), ("_START_PERMISSIONS", {}), ("_START_CONSUMED", set())):
        monkeypatch.setattr(transport, name, value)
    monkeypatch.setattr(transport, "ROOT", outer.ROOT)
    monkeypatch.setattr(transport, "SOURCE_AUTHORITY_SHA256", "a" * 64)
    monkeypatch.setattr(outer, "SOURCE_AUTHORITY_SHA256", "a" * 64)
    monkeypatch.setattr(transport, "PROTOCOL_SHA256", hash_payload(transport.policy()))
    monkeypatch.setattr(transport, "_registered", lambda *args: None)
    monkeypatch.setattr(transport, "_coordinator", lambda: outer)


def test_original_source_lease_factory_refreshes_exact_ref_and_issues_original_ticket_roster(fabricated_current_code_lease, monkeypatch):
    h = fabricated_current_code_lease; prepare_original_test_operator(h, monkeypatch)
    ticket = h.budget.reserve_start_slot(h.plan.chunk_positions(1)[0])
    with h.context() as lease:
        op = transport.bind_registered_operation(lease, h.budget)
        before = h.events.count("current-root+matching-remote-check")
        op.authorize_start_batch((ticket,))
        assert h.events.count("current-root+matching-remote-check") == before + 1
        permission = transport.start_permission_binding(op, ticket)
        evidence = outer.source_start_batch_binding(permission[3])
        assert evidence is permission[4] and evidence[1] is op and evidence[2] is outer.source_lease_binding(lease)
        assert evidence[4] == (ticket,) and evidence[5].payload()["actual_ref"] == outer.lane.REF
        clone = object.__new__(outer.SourceStartBatchEvidence); clone._anchor = clone._identity = evidence
        with pytest.raises(outer.DurableCountCaptureRefusal): outer.source_start_batch_binding(clone)
    assert lease in outer._LEASE_TERMINALS


def test_original_ref_advance_during_START_authorization_has_no_permission(fabricated_current_code_lease, monkeypatch):
    h = fabricated_current_code_lease; prepare_original_test_operator(h, monkeypatch)
    ticket = h.budget.reserve_start_slot(h.plan.chunk_positions(1)[0])
    with pytest.raises(outer.DurableCountCaptureRefusal, match="START_evidence_changed"):
        with h.context() as lease:
            op = transport.bind_registered_operation(lease, h.budget); h.remote_advanced = True
            op.authorize_start_batch((ticket,))
    assert transport._START_PERMISSIONS == {} and outer._SOURCE_BATCHES == {} and op in transport._FAILED


def test_forged_chain_hashes_cannot_replace_the_frozen_semantic_authority(monkeypatch):
    monkeypatch.setattr(outer, "SOURCE_AUTHORITY_SHA256", "a" * 64)
    monkeypatch.setattr(outer.transport, "SOURCE_AUTHORITY_SHA256", "a" * 64)
    monkeypatch.setattr(outer.transport, "PROTOCOL_SHA256", "b" * 64)
    monkeypatch.setattr(outer, "NEGATIVE_PRESERVATION_POLICY_SHA256", "c" * 64)
    monkeypatch.setattr(outer, "RUN_PROTOCOL_SHA256", hash_payload(outer.protocol()))
    with pytest.raises(outer.DurableCountCaptureRefusal, match="registration_pending"): outer.registered()


@pytest.fixture
def fabricated_member_caps(operation, monkeypatch):
    h = operation; h.controls.CountClaim = type(h.claim)
    monkeypatch.setattr(outer, "controls", h.controls); monkeypatch.setattr(outer, "responses", h.responses)
    monkeypatch.setattr(outer, "source_lease_binding", lambda lease: h.coordinator.source_lease_binding(lease))
    h.responses.BODY_NAME, h.responses.RECEIPT_NAME = "response.raw", "response.receipt.private.json"
    base = h.coordinator.source_lease_binding(h.lease)[11]
    def origin(path, name, raw): return (None, (path,), None, name, raw, hash_bytes(raw), None, None, None, None, None, None, None, None, None)
    def stamp(raw, inode): return (1, inode, os.getuid(), 0o600, 1, len(raw), 7, 8, 2)
    original_received = h.controls.received_binding
    def received(cap):
        saved = original_received(cap)
        if saved[7] is None:
            ordinal = outer.accounting.ticket_binding(saved[2])[4]
            changed = list(saved); changed[7] = origin(base / "received" / f"{ordinal:06d}", "received.private.json", b"RECEIVED")
            changed[6] = hash_bytes(b"RECEIVED"); changed[8] = stamp(b"RECEIVED", 30 + ordinal); h.received[cap] = tuple(changed)
        return original_received(cap)
    original_response = h.responses.response_binding
    def response(cap):
        saved = original_response(cap)
        if saved[9] is None:
            changed = list(saved); changed[9] = stamp(h.raw, 2); changed[10] = stamp(b"RECEIPT", 4)
            h.response_bindings[cap] = tuple(changed)
        return original_response(cap)
    h.controls.received_binding = received; h.responses.response_binding = response
    for ticket in h.tickets:
        ordinal = ticket.public_summary()["reservation_ordinal"]
        start = h.starts[ticket]; old = list(h.start_bindings[start]); old[9] = origin(base / "starts" / f"{ordinal:06d}", "START.spent.json", b"START")
        old[4] = hash_bytes(b"START"); old[10] = stamp(b"START", 20 + ordinal)
        h.start_bindings[start] = tuple(old)
        h.receive(h.op.dispatch(ticket, h.claim, start))
    h.candidate = h.op.freeze_provisional_root(); h.base = base
    return h


def test_FINAL_members_derive_original_typed_origins_and_exclude_claim_and_self(fabricated_member_caps):
    h = fabricated_member_caps; rows = outer.final_member_rows(h.op, h.candidate)
    assert len(rows) == 8 and [row["name"] for row in rows] == sorted(row["name"] for row in rows)
    assert rows[0]["name"] == "received/000001/received.private.json"
    assert all("claim" not in row["name"] and "manifest" not in row["name"] for row in rows)
    assert any(row["name"] == "responses/000001/response.raw" and row["bytes"] == len(h.raw) for row in rows)


def test_FINAL_member_cannot_adopt_same_raw_file_in_another_directory(fabricated_member_caps):
    h = fabricated_member_caps; start = h.starts[h.tickets[0]]
    saved = list(h.start_bindings[start]); origin = list(saved[9]); origin[1] = (h.base / "wrong",)
    saved[9] = tuple(origin); h.start_bindings[start] = tuple(saved)
    with pytest.raises(outer.DurableCountCaptureRefusal, match="member_changed"): outer.final_member_rows(h.op, h.candidate)
    assert h.op in transport._FAILED


def test_terminal_helper_cannot_be_called_by_a_matching_payload_or_complete_flag(fabricated_member_caps):
    h = fabricated_member_caps
    with pytest.raises(outer.DurableCountCaptureRefusal, match="terminal_required"):
        outer._finish_original_chunk(h.op, h.candidate)
    assert outer._TERMINALS == {}


def test_checkpoint_facts_constructor_and_raw_payload_helper_cannot_mint(fabricated_member_caps):
    h = fabricated_member_caps
    with pytest.raises(outer.DurableCountCaptureRefusal, match="checkpoint_required"): outer.CountCheckpointFacts()
    with pytest.raises(outer.DurableCountCaptureRefusal, match="checkpoint_required"):
        outer._issue_checkpoint_facts(h.op, h.candidate, {"complete": True}, (), ())
    assert outer._CHECKPOINT_FACTS == {}


def test_pure_original_checkpoint_facts_do_not_reenter_expired_source_callbacks(monkeypatch):
    """Explicit fabricated original issuer record; tests only pure provenance."""
    cap = object.__new__(outer.CountCheckpointFacts); raw = canonical_json({"phase": "PROVISIONAL_STORAGE_FACTS"}).encode()
    original = (cap, object(), object(), (), (), raw, hash_bytes(raw), (), (), object())
    cap._anchor = cap._identity = original; outer._CHECKPOINT_FACTS[cap] = original
    monkeypatch.setattr(outer, "source_lease_binding", lambda *a: pytest.fail("expired source callback"))
    assert outer.checkpoint_facts_binding(cap) is original
    clone = object.__new__(outer.CountCheckpointFacts); clone._anchor = clone._identity = original
    with pytest.raises(outer.DurableCountCaptureRefusal): outer.checkpoint_facts_binding(clone)


def test_checkpoint_facts_all_full9_origins_are_persisted_not_current_stat_baselines(fabricated_member_caps, monkeypatch):
    """Genuine toy tickets/operator; FAKE closed control/native/storage origins."""
    import json
    h = fabricated_member_caps; source = h.coordinator.source_lease_binding(h.lease)
    monkeypatch.setattr(outer, "source_lease_live_binding", h.coordinator.source_lease_live_binding)
    monkeypatch.setattr(outer, "_audit_membership", lambda *a: None)  # Named fabricated membership IO.
    mount = h.base.parent
    def stamp(raw, ordinal): return (1, ordinal, os.getuid(), 0o600, 1, len(raw), 7, 8, 2)
    def origin(path, name, raw): return (None, (path,), None, name, raw, hash_bytes(raw), None, None, None, None, None, None, None, None, None)
    claim = list(h.claims[h.claim]); claim[8] = origin(mount / "claim", "claim.spent.json", b"CLAIM")
    claim[6], claim[9] = hash_bytes(b"CLAIM"), stamp(b"CLAIM", 10); h.claims[h.claim] = tuple(claim)
    for role in transport.FINAL_ROLES:
        cap = object(); raw = transport._final_control_payload(h.op, h.candidate, role)
        name = {"inventory": "inventory.private.json", "provisional": "provisional.json", "closed": "closed.json", "manifest": "manifest.private.json"}[role]
        h.finals[cap] = (cap, h.op, role, hash_bytes(raw), origin(h.base / ("final_" + role), name, raw), stamp(raw, 40 + len(h.finals)), h.candidate, object())
        h.op.accept_final_control(cap)
    pin = (1, 2, os.getuid(), 0o700)
    state = {"mount_pin": pin, "root_creation_pin": (1, 2, os.getuid(), os.getgid(), 0o700),
        "mount_native": ((1, 2), os.getuid(), 4096, 0, 1, 0, "apfs", str(mount), "/dev/fabricated"),
        "device_node_pin": (1, 2, 3, 4, 5, 6), "backing_pin": (1, 2, os.getuid(), 0o600, 1),
        "directories": ((mount.parent, None, pin),), "namespace": mount.parent, "device": "/dev/fabricated"}
    h.volume = SimpleNamespace(_binding=lambda: state, check=lambda: None)
    volume_original = (h.volume, h.op, mount, 1, h.plan.sha256, source[10], object(), transport.operation_binding(h.op), object())
    monkeypatch.setattr(transport, "volume_for_operation", lambda op: h.volume)
    monkeypatch.setattr(outer.storage, "volume_binding", lambda *a, **k: volume_original)
    monkeypatch.setattr(outer.storage, "volume_system_entries", lambda *a: (), raising=False)
    monkeypatch.setattr(outer, "_lease_record", lambda lease: (source, "fabricated-archive-token"))
    monkeypatch.setattr(outer, "_archive_binding", lambda token: (None, None, None, None, None, "f" * 64))
    outer._DIRECTORIES[h.op] = ((h.base, pin), (mount / "claim", pin))
    facts = outer.checkpoint_facts(h.op, h.candidate); saved = outer.checkpoint_facts_binding(facts)
    payload = json.loads(saved[5])
    assert payload["phase"] == "PROVISIONAL_STORAGE_FACTS" and payload["authority"]["source_admitted"] is False
    assert len(payload["files"]) == 13  # 2 START +2 received +4 response +4 FINAL + external claim.
    assert all(len(row["seal9"]) == 9 for row in payload["files"])
    assert payload["producer"]["code_manifest"] == [list(row) for row in source[7]]
    assert payload["account"]["covered_positions"] == list(h.plan.chunk_positions(1))
    assert outer.checkpoint_facts(h.op, h.candidate) is facts
    # Revalidation reconstructs all original facts; no changed descriptor may
    # inherit the cached cap or install a new seal.
    state["device"] = "/dev/changed"
    with pytest.raises(outer.DurableCountCaptureRefusal): outer.checkpoint_facts(h.op, h.candidate)


def test_independent_FD_cleanup_drains_other_descriptor_even_when_first_close_fails(monkeypatch):
    calls = []
    def close(fd):
        calls.append(fd)
        if fd == 2: raise OSError(5, "PRIVATE PATH AND MESSAGE")
    monkeypatch.setattr(outer.os, "close", close)
    fds = [1, 2]
    with pytest.raises(outer.DurableCountCaptureRefusal, match="fd_close_failed"): outer._drain_fds(fds)
    assert calls == [2, 1] and fds == []


def test_fixed_manifest_rejects_missing_extra_or_subclass_input(monkeypatch):
    monkeypatch.setattr(outer, "code_paths", lambda: ("a.py",))
    class D(dict): pass
    for candidate in ({}, {"a.py": "b" * 64, "extra.py": "c" * 64}, D({"a.py": "b" * 64})):
        with pytest.raises(outer.DurableCountCaptureRefusal, match="code_changed"): outer._manifest_shape(candidate)
    assert outer._manifest_shape({"a.py": "b" * 64}) == (("a.py", "b" * 64),)


def test_actual_original_inventory_stream_receives_required_phase_aware_boundary(operation, monkeypatch, tmp_path):
    h = operation; directory = tmp_path / "synthetic-inventory"; directory.mkdir(mode=0o700)
    (directory / "fixed-marker").write_bytes(b"SYNTHETIC")
    checks = []
    monkeypatch.setattr(outer, "_source_boundary", lambda lease: checks.append(lease))
    fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        assert outer._member_names(h.op, fd) == ("fixed-marker",)
        assert outer._member_names(h.op, fd) == ("fixed-marker",)
    finally: os.close(fd)
    assert checks and all(lease is h.lease for lease in checks)


@pytest.mark.parametrize("module,error_class", [(outer, outer.DurableCountCaptureRefusal),
    (transport, transport.CountTransportRefusal), (outer.reader, outer.reader.ClosedCountChunkRefusal)])
def test_safe_own_refusal_projection_never_calls_hostile_argument_comparison_or_formatting(module, error_class):
    calls = []
    class Hostile:
        def __eq__(self, other): calls.append("eq"); raise AssertionError("UNSAFE ARGUMENT EQUALITY")
        def __str__(self): calls.append("str"); raise AssertionError("UNSAFE ARGUMENT STRING")
    error = error_class(Hostile())
    value = module.failure_summary(error)
    assert value["contract_code"] is None and calls == []


@pytest.fixture
def fabricated_outer_run(operation, monkeypatch):
    """Original outer/reader/budget functions; fake source/volume/publish IO.

    This deliberately supplies no source, native or durable-file authority.
    It tests original terminal ordering/provenance, not physical admission.
    """
    h = operation; h.events = []; h.volume_closed, h.source_closed, h.drift = False, False, False
    # This inherited ordering/negative fixture intentionally stays serial.
    # Separate barrier tests below exercise the actual <=8 scheduling path.
    monkeypatch.setattr(outer, "_batch_width", lambda: 1)
    monkeypatch.setattr(outer, "_prepare_attempt_slot", lambda op, ticket, claim: (op, ticket, claim))
    def receive_worker(slot):
        try: return outer._publish_attempt(*slot)
        except BaseException: transport._latch(slot[0]); raise
    monkeypatch.setattr(outer, "_receive_worker", receive_worker)
    monkeypatch.setattr(outer, "_prepare_response_slot", lambda op, slot, observed: (op, slot, observed))
    monkeypatch.setattr(outer, "_response_worker", lambda response: None)  # Fake publish below already registers a fake pair.
    from scripts import short_interest_count_checkpoint as checkpoint
    # Explicit fabricated checkpoint storage seam; the original producer is
    # exercised by its own kernel/FD tests, not these ordering-only fixtures.
    checkpoint_roots = {}
    def checkpoint_publish(op, candidate):
        value = object(); checkpoint_roots[value] = (value, op, candidate, "chunk", None, None,
            "a" * 64, tuple(range(9)), "b" * 64, tuple(range(9)), "checkpoint/chunk", object())
        h.events.append("provisional-checkpoint-publication"); return value
    monkeypatch.setattr(checkpoint, "preflight_checkpoint_resources", lambda *args: h.events.append("checkpoint-preclaim-preflight"))
    monkeypatch.setattr(checkpoint, "publish_provisional_chunk_checkpoint", checkpoint_publish)
    monkeypatch.setattr(checkpoint, "checkpoint_binding", lambda value: checkpoint_roots[value])
    monkeypatch.setattr(checkpoint, "audit_original_checkpoint_roots", lambda: h.events.append("original-checkpoint-postcontext-audit"))
    for ticket in h.tickets: transport._START_PERMISSIONS.pop(ticket, None)
    transport._REMOTE_BATCHES[h.op] = ()  # Explicit fake source fixture begins a fresh outer authorization epoch.
    h.failed_source_checks = 0
    monkeypatch.setattr(outer, "registered", lambda: None)
    monkeypatch.setattr(outer, "RUN_PROTOCOL_SHA256", "a" * 64)
    source = h.coordinator.source_lease_binding(h.lease)
    monkeypatch.setattr(outer, "source_lease_binding", lambda lease: source)
    def live(lease):
        if h.op in transport._FAILED:
            h.failed_source_checks += 1; raise RuntimeError("FABRICATED_QUALIFICATION_FAILURE_MUST_NOT_BE_BYPASSED")
        assert not h.source_closed and lease is h.lease; return source
    def terminal(lease):
        assert h.source_closed and lease is h.lease; return source
    monkeypatch.setattr(outer, "source_lease_live_binding", live)
    monkeypatch.setattr(outer, "source_lease_terminal_binding", terminal)
    monkeypatch.setattr(outer, "SourceStartBatchEvidence", h.coordinator.SourceStartBatchEvidence)
    monkeypatch.setattr(outer, "source_lease_authorize_start_batch", h.coordinator.source_lease_authorize_start_batch)
    monkeypatch.setattr(outer, "source_start_batch_binding", h.coordinator.source_start_batch_binding)
    monkeypatch.setattr(outer, "_source_boundary", lambda lease: terminal(lease) if h.source_closed else live(lease))
    @contextmanager
    def source_context(*args, **kwargs):
        h.events.append("source-code-enter")
        try: yield h.lease
        finally: h.events.append("original-source-code-exits"); h.source_closed = True; h.live = False
    monkeypatch.setattr(outer, "_prepare_registered_source_lease", source_context)
    monkeypatch.setattr(outer.transport, "bind_registered_operation", lambda lease, budget: h.op)
    class Volume:
        mountpoint = source[11].parent
        def check(self): assert not h.volume_closed
        def check_after_close(self):
            assert h.volume_closed
            if h.drift: raise RuntimeError("FABRICATED_ORIGINAL_VOLUME_DRIFT")
        def closed_summary(self): self.check_after_close(); return {"closed": True, "source_admitted": False}
    h.volume = Volume(); op_origin = transport.operation_binding(h.op)
    volume_origin = h.volume, h.op, h.volume.mountpoint, 1, h.plan.sha256, op_origin[5], object(), op_origin, object()
    def volume_binding(value, *, live=False):
        assert value is h.volume
        if live: value.check()
        elif h.volume_closed: value.check_after_close()
        return volume_origin
    @contextmanager
    def volume_context(*args, **kwargs):
        h.events.append("volume-enter")
        try: yield h.volume
        finally: h.events.append("original-volume-exits"); h.volume_closed = True
    storage = SimpleNamespace(CountResponseVolume=Volume, volume_binding=volume_binding,
        prepare_registered_volume=volume_context)
    monkeypatch.setattr(outer, "storage", storage); monkeypatch.setattr(transport, "_volume_module", lambda: storage)
    monkeypatch.setattr(transport, "_coordinator", lambda: outer)
    monkeypatch.setattr(outer, "_lease_record", lambda lease: (None, None, None, object(), None, None, None))
    def fresh_code(*args):
        assert h.source_closed and h.volume_closed; h.events.append("fresh-original-code-audit")
    monkeypatch.setattr(outer, "_audit_code", fresh_code)
    monkeypatch.setattr(outer, "_audit_membership", lambda *a, **k: h.events.append("original-member-audit"))
    monkeypatch.setattr(outer, "_new_directory", lambda *a: a[-1])
    @contextmanager
    def owned(*args):
        yield object(); h.events.append("original-owned-output-exit")
    monkeypatch.setattr(outer, "_owned", owned)
    h.controls.CountClaim = type(h.claim)
    @contextmanager
    def claim(*args, **kwargs): h.events.append("claim-publication"); yield h.claim
    @contextmanager
    def final(owned, operation, candidate, *, role, boundary):
        raw = transport._final_control_payload(operation, candidate, role)
        value = object(); origin = (None, None, None, role, raw, hash_bytes(raw), None, None, None, None, None, None, None, None, None)
        h.finals[value] = value, operation, role, hash_bytes(raw), origin, None, candidate, object()
        yield value
    h.controls.prepare_owned_count_claim, h.controls.prepare_owned_count_final_control = claim, final
    monkeypatch.setattr(outer, "controls", h.controls)
    h.preserved, h.preservation_calls, h.block_negative = [], [], False
    h.final_marker, h.final_calls, h.fail_final = False, [], False
    real_negative_authority = outer.negative.authority
    class PreservationLease:
        def __init__(self): self.fd_open = True
    def prepare_preservation(op, volume):
        assert op is h.op and volume is h.volume and not h.source_closed and not h.volume_closed
        assert op not in transport._FAILED and not h.key_calls and not h.wire_calls
        h.events.append("original-preservation-lease-before-claim-key")
        h.preservation = PreservationLease(); return h.preservation
    def negative_report(lease):
        assert lease is h.preservation
        pending = len(transport._OPERATIONS[h.op][1][1]) - len(h.preserved)
        return {"schema": "si-negative-preservation-observation-v1",
            "status": "blocked_private_bytes_and_FDs_must_remain_alive" if h.block_negative else
                "negative_quarantine_incomplete_process_must_remain_alive" if pending or not h.final_marker else
                "preservation_manifest_sealed_only",
            "requires_process_hold": h.block_negative or pending != 0 or not h.final_marker,
            "final_negative_manifest_issued": h.final_marker,
            "retained_opaque_observations": len(h.preservation_calls), "originally_closed_negative_attempts": len(h.preserved),
            "verified_durable_negative_attempts": 0 if h.block_negative else len(h.preserved),
            "pending_already_started_attempts": pending, "original_mount_FD_retained": lease.fd_open,
            "budget_changes_performed": False, "authority": real_negative_authority()}
    def preserve(lease, observation):
        assert lease is h.preservation and h.op in transport._FAILED
        assert type(observation) is transport.UnqualifiedHttpObservation
        transport.drained_http_observation_binding(observation)
        h.preservation_calls.append(observation); h.events.append("negative-original-observation-publication")
        h.preserved.append(observation); return negative_report(lease)
    def finalize(lease):
        assert lease is h.preservation and h.op in transport._FAILED and not transport._OPERATIONS[h.op][1][2]
        assert len(h.preserved) == len(transport._OPERATIONS[h.op][1][1])
        h.final_calls.append(True); h.events.append("negative-final-preservation-marker-only")
        if h.fail_final: h.block_negative = True
        else: h.final_marker = True
        return negative_report(lease)
    h.negative = SimpleNamespace(OriginalPreservationLease=PreservationLease, authority=real_negative_authority,
        prepare_original_preservation_lease=prepare_preservation, preserve_failed_observation=preserve,
        preservation_binding=negative_report, finalize_failed_chunk=finalize)
    monkeypatch.setattr(outer, "negative", h.negative)
    def publish(operation, ticket, claim):
        observed = operation.dispatch(ticket, claim, h.starts[ticket]); h.receive(observed); return observed
    monkeypatch.setattr(outer, "_publish_attempt", publish)
    tickets = iter(h.tickets)
    monkeypatch.setattr(type(h.budget), "reserve_start_slot", lambda self, position: next(tickets))
    h.member_rows = [{"name": "starts/000001/START.spent.json", "bytes": 1, "sha256": "a" * 64}]
    monkeypatch.setattr(outer, "final_member_rows", lambda *args: h.member_rows)
    h.run = lambda: outer._capture_chunk(object(), h.budget, root=source[1], runtime_head=source[2],
        actual_remote=source[3], complete_code_manifest={"FABRICATED": "d" * 64})
    return h


def test_original_outer_issues_then_settles_only_after_all_original_context_exits(fabricated_outer_run):
    h = fabricated_outer_run; value = h.run()
    assert type(value) is outer.reader.ClosedCountChunk
    assert h.events.index("original-volume-exits") < h.events.index("original-source-code-exits")
    assert h.events.index("original-source-code-exits") < h.events.index("fresh-original-code-audit")
    assert h.events.index("checkpoint-preclaim-preflight") < h.events.index("original-preservation-lease-before-claim-key")
    assert h.events.index("provisional-checkpoint-publication") < h.events.index("original-volume-exits")
    bound = outer.reader.closed_count_chunk_accounting(value)
    assert bound[0] is h.budget.budget_identity and bound[1] is h.plan and bound[3] == h.tickets
    assert h.budget.public_summary()["current_chunk"] == 2
    contributions = outer._original_settled_contributions(h.budget)
    assert len(contributions) == 1
    assert outer.transport_union.contribution_binding(contributions[0])[5] is outer.accounting.settled_chunk_accounting(h.budget)[3][0]
    assert outer.authority()["source_admitted"] is outer.authority()["ready_for_backtest"] is False


def test_original_terminal_pointer_and_late_original_volume_failure_latch(fabricated_outer_run):
    h = fabricated_outer_run; value = h.run(); candidate = outer._TERMINALS[h.op][1]
    original = outer.terminal_chunk_binding(h.op, candidate)
    outer._TERMINALS[h.op] = tuple(list(original))
    with pytest.raises(outer.DurableCountCaptureRefusal): outer.terminal_chunk_binding(h.op, candidate)
    outer._TERMINALS[h.op] = original
    with pytest.raises(transport.CountTransportRefusal): outer.reader.closed_count_chunk_accounting(value)
    assert h.op in outer._TERMINAL_FAILED


def test_late_original_storage_drift_vetoes_already_issued_result(fabricated_outer_run):
    h = fabricated_outer_run; value = h.run(); h.drift = True
    with pytest.raises(RuntimeError, match="FABRICATED_ORIGINAL_VOLUME_DRIFT"):
        outer.reader.closed_count_chunk_accounting(value)
    h.drift = False
    with pytest.raises(outer.reader.ClosedCountChunkRefusal): outer.reader.closed_count_chunk_accounting(value)


def fail_after_first_genuine_observation(h, monkeypatch):
    def publish(operation, ticket, claim):
        operation.dispatch(ticket, claim, h.starts[ticket])
        raise RuntimeError("PRIVATE_EXCEPTION_SENTINEL")
    monkeypatch.setattr(outer, "_publish_attempt", publish)


def test_negative_lease_precedes_claim_key_and_positive_path_does_not_activate_it(fabricated_outer_run):
    h = fabricated_outer_run; h.run()
    assert h.events.index("original-preservation-lease-before-claim-key") < h.events.index("claim-publication")
    assert h.preservation_calls == [] and h.preservation.fd_open and len(h.wire_calls) == len(h.tickets)


def test_failed_publication_quarantines_original_body_inside_volume_without_qualified_guard_reset(fabricated_outer_run, monkeypatch):
    h = fabricated_outer_run; fail_after_first_genuine_observation(h, monkeypatch)
    with pytest.raises(RuntimeError, match="PRIVATE_EXCEPTION_SENTINEL"): h.run()
    assert len(h.preservation_calls) == len(h.preserved) == 1
    opaque = h.preserved[0]
    assert transport.drained_http_observation_binding(opaque)[10] == h.raw
    assert h.events.index("negative-original-observation-publication") < h.events.index("original-volume-exits")
    assert h.events.index("negative-final-preservation-marker-only") < h.events.index("original-volume-exits")
    assert h.op in transport._FAILED and h.failed_source_checks == 0
    assert h.preservation.fd_open and len(h.key_calls) == len(h.wire_calls) == 1
    assert outer._TERMINALS == {} and outer.accounting.settled_chunk_accounting(h.budget)[3] == ()
    assert h.budget._state[0] == 1
    with pytest.raises(outer.accounting.DurableCountBudgetRefusal): h.budget.public_summary()
    assert outer._negative_summaries()[0]["status"] == "negative_preservation_complete"
    assert not outer._requires_process_hold()
    assert h.final_marker and h.final_calls == [True]


class HoldingTestSentinel(BaseException): pass


def test_blocked_private_bytes_and_original_FD_enter_hold_before_context_teardown(fabricated_outer_run, monkeypatch):
    h = fabricated_outer_run; h.block_negative = True; fail_after_first_genuine_observation(h, monkeypatch)
    holds = []
    def hold():
        holds.append((h.volume_closed, h.source_closed, h.preservation.fd_open))
        raise HoldingTestSentinel()
    monkeypatch.setattr(outer, "_retain_failed_process", hold)
    with pytest.raises(HoldingTestSentinel): h.run()
    assert holds[0] == (False, False, True)  # Fake interruption only; production never leaves this hold.
    assert h.preservation.fd_open and h.failed_source_checks == 0 and len(h.wire_calls) == 1
    assert outer._requires_process_hold() and outer._PRESERVATION_HOLD[h.op][4].args == ("PRIVATE_EXCEPTION_SENTINEL",)
    assert len(h.preservation_calls) == 1  # No namespace retry during outer/context cleanup.
    assert outer._TERMINALS == {}


def test_retention_loop_emits_only_fixed_projection_and_has_no_source_or_network_step(fabricated_outer_run, monkeypatch, capsys):
    h = fabricated_outer_run; h.block_negative = True; h.raw = b"PRIVATE_BODY_SENTINEL"
    fail_after_first_genuine_observation(h, monkeypatch)
    original_hold = outer._retain_failed_process
    monkeypatch.setattr(outer, "_retain_failed_process", lambda: (_ for _ in ()).throw(HoldingTestSentinel()))
    with pytest.raises(HoldingTestSentinel): h.run()
    monkeypatch.setattr(outer, "_retain_failed_process", original_hold)
    sleeps = []
    def wait(seconds): sleeps.append(seconds); raise HoldingTestSentinel()
    monkeypatch.setattr(outer.time, "sleep", wait)
    with pytest.raises(HoldingTestSentinel): original_hold()
    output = capsys.readouterr().out
    assert sleeps == [30] and "preservation_blocked" in output
    assert "PRIVATE_BODY_SENTINEL" not in output and "PRIVATE_EXCEPTION_SENTINEL" not in output
    assert len(h.key_calls) == len(h.wire_calls) == 1 and h.preservation.fd_open


def test_retention_announcement_never_claims_complete_private_retention(fabricated_outer_run, monkeypatch, capsys):
    # SI-CR24-006: a hold report must not let an operator infer that every
    # unexported RAM observation survived; only the process itself retains it.
    h = fabricated_outer_run; h.block_negative = True
    fail_after_first_genuine_observation(h, monkeypatch)
    original_hold = outer._retain_failed_process
    monkeypatch.setattr(outer, "_retain_failed_process", lambda: (_ for _ in ()).throw(HoldingTestSentinel()))
    with pytest.raises(HoldingTestSentinel): h.run()
    monkeypatch.setattr(outer, "_retain_failed_process", original_hold)
    monkeypatch.setattr(outer.time, "sleep", lambda seconds: (_ for _ in ()).throw(HoldingTestSentinel()))
    with pytest.raises(HoldingTestSentinel): original_hold()
    lines = [line for line in capsys.readouterr().out.splitlines() if "preservation_blocked" in line]
    assert len(lines) == 1
    summary = json.loads(lines[0])
    assert summary["requires_process_hold"] is True
    assert summary["known_private_observations_are_complete"] is False
    assert all(summary[name] == 0 for name in ("additional_HTTP_from_hold", "new_claims_from_hold",
        "new_STARTs_from_hold", "new_credentials_from_hold"))


def _reach_real_hold(h, monkeypatch):
    h.block_negative = True; h.raw = b"PRIVATE_BODY_SENTINEL"
    fail_after_first_genuine_observation(h, monkeypatch)
    original_hold = outer._retain_failed_process
    monkeypatch.setattr(outer, "_retain_failed_process", lambda: (_ for _ in ()).throw(HoldingTestSentinel()))
    with pytest.raises(HoldingTestSentinel): h.run()
    monkeypatch.setattr(outer, "_retain_failed_process", original_hold)
    monkeypatch.setattr(outer.time, "sleep", lambda seconds: (_ for _ in ()).throw(HoldingTestSentinel()))
    return original_hold


def test_hold_report_is_durable_content_addressed_and_written_before_stdout(fabricated_outer_run, monkeypatch, capsys):
    # SI-CR24-002: exec13448's stdout projection became unavailable after its
    # process disappeared; the accounting copy must already be on disk before stdout.
    hold = _reach_real_hold(fabricated_outer_run, monkeypatch)
    directory, seen, synced = outer.HOLD_REPORT_DIRECTORY, [], []
    def recording_print(*args, **kwargs):
        seen.append(sorted(path.name for path in directory.iterdir()) if directory.exists() else [])
        print(*args, **kwargs)
    monkeypatch.setattr(outer, "print", recording_print, raising=False)
    real_fsync = os.fsync
    def fsync(fd):
        info = os.fstat(fd); synced.append((info.st_dev, info.st_ino))
        return real_fsync(fd)
    monkeypatch.setattr(outer.os, "fsync", fsync)
    with pytest.raises(HoldingTestSentinel): hold()
    files = sorted(directory.iterdir())
    assert len(files) == 1 and seen and seen[0] == [files[0].name]
    # Distinct durable barriers: file bytes, report entry, and newly created directory's parent entry.
    assert synced == [(info.st_dev, info.st_ino) for info in
        (files[0].lstat(), directory.lstat(), directory.parent.lstat())]
    data = files[0].read_bytes()
    assert files[0].name == "hold-" + hash_bytes(data) + ".json"
    assert files[0].lstat().st_mode & 0o777 == 0o400 and directory.lstat().st_mode & 0o777 == 0o700
    assert b"PRIVATE_BODY_SENTINEL" not in data and b"PRIVATE_EXCEPTION_SENTINEL" not in data
    lines = capsys.readouterr().out.splitlines()
    summary = json.loads(next(line for line in lines if "preservation_blocked" in line))
    record = json.loads(data)
    assert record["retention_summary"] == summary and record["release_or_settlement_authority"] is False
    assert record["private_bytes_retained_only_by_holding_process"] is True
    persisted = json.loads(next(line for line in lines if "si-count-hold-report-persistence-v1" in line))
    assert persisted == {"schema": "si-count-hold-report-persistence-v1", "durable_report_written": True,
        "durable_report_sha256": hash_bytes(data)}


@pytest.mark.parametrize("hazard", ["symlink", "group_readable"])
def test_unsafe_hold_report_directory_never_receives_the_report_or_releases_hold(fabricated_outer_run, monkeypatch,
        capsys, tmp_path, hazard):
    hold = _reach_real_hold(fabricated_outer_run, monkeypatch)
    target = tmp_path / "elsewhere"; target.mkdir(mode=0o700)
    if hazard == "symlink":
        outer.HOLD_REPORT_DIRECTORY.parent.mkdir(exist_ok=True)
        outer.HOLD_REPORT_DIRECTORY.symlink_to(target, target_is_directory=True)
    else:
        outer.HOLD_REPORT_DIRECTORY.mkdir(); outer.HOLD_REPORT_DIRECTORY.chmod(0o750)
    with pytest.raises(HoldingTestSentinel): hold()  # Still holds after the refused copy.
    assert list(target.iterdir()) == [] and (hazard == "symlink" or list(outer.HOLD_REPORT_DIRECTORY.iterdir()) == [])
    output = capsys.readouterr().out
    assert "preservation_blocked" in output and '"durable_report_written":false' in output


def test_hold_report_name_is_never_replaced(monkeypatch):
    real = outer.datetime
    class FixedClock:
        @staticmethod
        def now(zone): return real(2026, 10, 28, tzinfo=zone)
    monkeypatch.setattr(outer, "datetime", FixedClock)
    raw = canonical_json({"status": "preservation_blocked"})
    digest = outer._persist_hold_report(raw)
    path = outer.HOLD_REPORT_DIRECTORY / ("hold-" + digest + ".json"); original = path.read_bytes()
    with pytest.raises(FileExistsError): outer._persist_hold_report(raw)
    assert path.read_bytes() == original and len(list(outer.HOLD_REPORT_DIRECTORY.iterdir())) == 1


def test_new_hold_report_directory_link_is_fsynced_before_durable_success(monkeypatch):
    directory = outer.HOLD_REPORT_DIRECTORY
    containing = directory.parent.lstat(); synced = []
    real_fsync = os.fsync
    def fsync(fd):
        info = os.fstat(fd); synced.append((info.st_dev, info.st_ino))
        return real_fsync(fd)
    monkeypatch.setattr(outer.os, "fsync", fsync)
    digest = outer._persist_hold_report(canonical_json({"status": "preservation_blocked"}))
    report = (directory / ("hold-" + digest + ".json")).lstat()
    created = directory.lstat()
    assert (report.st_dev, report.st_ino) in synced
    assert (created.st_dev, created.st_ino) in synced
    assert (containing.st_dev, containing.st_ino) in synced  # Parent owns the newly created directory entry.


def test_hold_report_zero_progress_refuses_without_retrying_or_hanging(monkeypatch):
    real_write = os.write; calls = []
    def write(fd, data):
        calls.append(len(data))
        return 0 if len(calls) == 1 else real_write(fd, data)
    monkeypatch.setattr(outer.os, "write", write)
    with pytest.raises(outer.DurableCountCaptureRefusal, match="hold_report_refused"):
        outer._persist_hold_report(canonical_json({"status": "preservation_blocked"}))
    assert len(calls) == 1


def test_named_hold_directory_replacement_cannot_announce_durable_success(fabricated_outer_run, monkeypatch, capsys):
    hold = _reach_real_hold(fabricated_outer_run, monkeypatch)
    directory = outer.HOLD_REPORT_DIRECTORY; directory.mkdir(mode=0o700)
    original = directory.lstat(); moved = directory.with_name("original-moved")
    real_open = os.open; changed = []
    def open_with_replacement(*args, **kwargs):
        fd = real_open(*args, **kwargs); info = os.fstat(fd)
        if not changed and (info.st_dev, info.st_ino) == (original.st_dev, original.st_ino):
            directory.rename(moved); directory.mkdir(mode=0o700); changed.append(True)
        return fd
    monkeypatch.setattr(outer.os, "open", open_with_replacement)
    with pytest.raises(HoldingTestSentinel): hold()
    assert changed == [True] and list(directory.iterdir()) == []
    output = capsys.readouterr().out
    assert '"durable_report_written":false' in output
    assert '"durable_report_written":true' not in output
    assert outer._requires_process_hold() and fabricated_outer_run.preservation.fd_open


@pytest.mark.parametrize("mutation_barrier", [1, 3])
def test_hold_report_same_size_original_inode_mutation_refuses_instead_of_wrong_digest(monkeypatch, mutation_barrier):
    real_fsync = os.fsync; changed, barriers, original_writer = [], [], []
    def fsync(fd):
        real_fsync(fd); info = os.fstat(fd)
        barriers.append(fd)
        if outer.stat.S_ISREG(info.st_mode): original_writer.append(fd)
        if len(barriers) == mutation_barrier:
            assert os.pwrite(original_writer[0], b"X", 0) == 1
            changed.append(True)
    monkeypatch.setattr(outer.os, "fsync", fsync)
    with pytest.raises(outer.DurableCountCaptureRefusal, match="hold_report_refused"):
        outer._persist_hold_report(canonical_json({"status": "preservation_blocked"}))
    assert changed == [True]


@pytest.mark.parametrize("amount", [False, -1, None, 3 * 1024 ** 2])
def test_hold_report_invalid_write_progress_refuses_immediately(monkeypatch, amount):
    calls = []
    def write(fd, data): calls.append(len(data)); return amount
    monkeypatch.setattr(outer.os, "write", write)
    with pytest.raises(outer.DurableCountCaptureRefusal, match="hold_report_refused"):
        outer._persist_hold_report(canonical_json({"status": "preservation_blocked"}))
    assert len(calls) == 1


def test_hold_report_short_writes_preserve_exact_original_copy(monkeypatch):
    real_write = os.write; calls = []
    def write(fd, data):
        calls.append(len(data)); return real_write(fd, data[:7])
    monkeypatch.setattr(outer.os, "write", write)
    digest = outer._persist_hold_report(canonical_json({"status": "preservation_blocked"}))
    saved = (outer.HOLD_REPORT_DIRECTORY / ("hold-" + digest + ".json")).read_bytes()
    assert hash_bytes(saved) == digest and len(calls) > 1


def test_hold_report_exact_original_inode_readback_is_required(monkeypatch):
    calls = []
    def wrong_read(fd, size): calls.append(size); return b"X" * size
    monkeypatch.setattr(outer.os, "read", wrong_read)
    with pytest.raises(outer.DurableCountCaptureRefusal, match="hold_report_refused"):
        outer._persist_hold_report(canonical_json({"status": "preservation_blocked"}))
    assert calls and all(0 < amount <= 65536 for amount in calls)


@pytest.mark.parametrize("failed_barrier", [1, 2, 3])
def test_hold_report_fsync_failure_keeps_original_private_hold(fabricated_outer_run, monkeypatch, capsys, failed_barrier):
    hold = _reach_real_hold(fabricated_outer_run, monkeypatch)
    real_fsync = os.fsync; calls = []
    def fsync(fd):
        calls.append(fd)
        if len(calls) == failed_barrier: raise OSError("PRIVATE_FSYNC_DIAGNOSTIC_SENTINEL")
        return real_fsync(fd)
    monkeypatch.setattr(outer.os, "fsync", fsync)
    with pytest.raises(HoldingTestSentinel): hold()
    output = capsys.readouterr().out
    assert len(calls) == failed_barrier and '"durable_report_written":false' in output
    assert "PRIVATE_FSYNC_DIAGNOSTIC_SENTINEL" not in output
    assert outer._requires_process_hold() and fabricated_outer_run.preservation.fd_open
    assert list(outer.HOLD_REPORT_DIRECTORY.iterdir())  # Preserve original partial/unconfirmed evidence.


def test_hold_report_refuses_symlinked_ancestor_before_creating_copy(monkeypatch, tmp_path):
    target = tmp_path / "physical"; target.mkdir(mode=0o700)
    alias = tmp_path / "alias"; alias.symlink_to(target, target_is_directory=True)
    monkeypatch.setattr(outer, "HOLD_REPORT_DIRECTORY", alias / "count_hold_reports")
    with pytest.raises(outer.DurableCountCaptureRefusal, match="hold_report_refused"):
        outer._persist_hold_report(canonical_json({"status": "preservation_blocked"}))
    assert list(target.iterdir()) == []


@pytest.mark.parametrize("hazard", ["directory_mode", "file_mode", "extra_file_link"])
def test_hold_report_protection_drift_at_final_barrier_refuses(monkeypatch, hazard):
    real_fsync = os.fsync; calls = []
    def fsync(fd):
        real_fsync(fd); calls.append(fd)
        if len(calls) == 3:
            directory = outer.HOLD_REPORT_DIRECTORY
            saved = next(directory.iterdir())
            if hazard == "directory_mode": directory.chmod(0o750)
            elif hazard == "file_mode": saved.chmod(0o440)
            else: os.link(saved, directory / "extra-link")
    monkeypatch.setattr(outer.os, "fsync", fsync)
    with pytest.raises(outer.DurableCountCaptureRefusal, match="hold_report_refused"):
        outer._persist_hold_report(canonical_json({"status": "preservation_blocked"}))
    assert len(calls) == 3


def test_hold_report_final_named_directory_audit_runs_after_all_descriptors_close(monkeypatch):
    directory = outer.HOLD_REPORT_DIRECTORY
    containing = directory.parent.lstat(); real_close = os.close; changed = []
    def close(fd):
        info = os.fstat(fd); real_close(fd)
        if not changed and (info.st_dev, info.st_ino) == (containing.st_dev, containing.st_ino):
            directory.rename(directory.with_name("original-after-close")); directory.mkdir(mode=0o700)
            changed.append(True)
    monkeypatch.setattr(outer.os, "close", close)
    with pytest.raises(outer.DurableCountCaptureRefusal, match="hold_report_refused"):
        outer._persist_hold_report(canonical_json({"status": "preservation_blocked"}))
    assert changed == [True] and list(directory.iterdir()) == []


def test_hold_report_bound_refuses_before_any_new_directory(monkeypatch):
    raw = canonical_json({"status": "X" * (2 * 1024 ** 2)})
    with pytest.raises(outer.DurableCountCaptureRefusal, match="hold_report_refused"):
        outer._persist_hold_report(raw)
    assert not outer.HOLD_REPORT_DIRECTORY.exists()


def test_CLI_returns_two_only_after_all_negative_attempts_are_preserved(fabricated_outer_run, monkeypatch, capsys):
    h = fabricated_outer_run; fail_after_first_genuine_observation(h, monkeypatch)
    monkeypatch.setattr(outer, "_run_cli", lambda arguments: h.run())
    result = outer.main(["run_registered", "--runtime-head", "c" * 40, "--actual-remote", "b" * 40])
    output = capsys.readouterr().out
    assert result == 2 and "negative_preservation_complete" in output and "PRIVATE_EXCEPTION_SENTINEL" not in output
    assert not outer._requires_process_hold() and h.preservation.fd_open


def test_CLI_cannot_exit_two_while_original_private_preservation_requires_hold(fabricated_outer_run, monkeypatch):
    h = fabricated_outer_run; h.block_negative = True; fail_after_first_genuine_observation(h, monkeypatch)
    monkeypatch.setattr(outer, "_run_cli", lambda arguments: h.run())
    holds = []
    def hold(): holds.append(True); raise HoldingTestSentinel()
    monkeypatch.setattr(outer, "_retain_failed_process", hold)
    with pytest.raises(HoldingTestSentinel):
        outer.main(["run_registered", "--runtime-head", "c" * 40, "--actual-remote", "b" * 40])
    assert holds and outer._requires_process_hold() and h.preservation.fd_open


def test_drain_waits_for_all_original_inflight_results_then_preserves_each_once(fabricated_outer_run, monkeypatch):
    h = fabricated_outer_run
    h.preservation = h.negative.prepare_original_preservation_lease(h.op, h.volume)
    outer._PRESERVATION_LEASES[h.op] = h.preservation, transport.operation_binding(h.op), h.volume, object()
    outer._PRESERVATION_PROFILES[h.op] = tuple(h.negative.authority().items())
    h.op.authorize_start_batch(h.tickets)
    entered, release = threading.Barrier(3), threading.Event()
    def opened(*args, **kwargs):
        entered.wait(timeout=5); assert release.wait(timeout=5); return h.response(h.raw)
    monkeypatch.setattr(h.opener, "open", opened)
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(h.op.dispatch, ticket, h.claim, h.starts[ticket]) for ticket in h.tickets]
        entered.wait(timeout=5)
        timer = threading.Timer(.05, release.set); timer.start()
        try: report = outer._preserve_failed_chunk(h.op, h.volume, RuntimeError("PRIVATE_EXCEPTION_SENTINEL"))
        finally: release.set(); timer.join(timeout=5)
        returned = tuple(future.result(timeout=5) for future in futures)
    assert all(type(item) is transport.UnqualifiedHttpObservation for item in returned)
    assert len(h.preservation_calls) == len(h.preserved) == 2 and report["requires_process_hold"] is False
    assert h.failed_source_checks == 0 and h.preservation.fd_open and outer._TERMINALS == {}
    assert not transport._OPERATIONS[h.op][1][2] and h.op in transport._FAILED


def test_one_quarantine_error_keeps_all_bodies_and_attempts_other_original_results(fabricated_outer_run, monkeypatch):
    h = fabricated_outer_run
    h.preservation = h.negative.prepare_original_preservation_lease(h.op, h.volume)
    outer._PRESERVATION_LEASES[h.op] = h.preservation, transport.operation_binding(h.op), h.volume, object()
    outer._PRESERVATION_PROFILES[h.op] = tuple(h.negative.authority().items())
    h.op.authorize_start_batch(h.tickets)
    for ticket in h.tickets: h.op.dispatch(ticket, h.claim, h.starts[ticket])
    original = h.negative.preserve_failed_observation
    failures = []
    def preserve(lease, observation):
        if not failures: failures.append(observation); raise OSError(5, "PRIVATE_ERROR_SENTINEL")
        return original(lease, observation)
    h.negative.preserve_failed_observation = preserve
    report = outer._preserve_failed_chunk(h.op, h.volume, RuntimeError("PRIVATE_EXCEPTION_SENTINEL"))
    assert report["requires_process_hold"] is True and len(failures) == len(h.preserved) == 1
    assert len(outer._PRESERVATION_HOLD[h.op][3]) == 2 and h.preservation.fd_open
    # A second exception boundary audits; it never retries an old namespace.
    outer._preserve_failed_chunk(h.op, h.volume, RuntimeError("LATER_EXCEPTION"))
    assert len(failures) == len(h.preserved) == 1


def test_contribution_snapshots_immediately_before_settlement_and_is_retained_only_after_append(fabricated_outer_run, monkeypatch):
    h = fabricated_outer_run; order = []
    original_snapshot = outer.transport_union.freeze_closed_count_transport_contribution
    original_settle = type(h.budget).settle_closed_chunk
    def snapshot(closed):
        assert outer.accounting.settled_chunk_accounting(h.budget)[3] == ()
        assert h.budget not in outer._SETTLED_CONTRIBUTIONS
        order.append("original_snapshot_before_settle")
        return original_snapshot(closed)
    def settle(budget, closed):
        assert order == ["original_snapshot_before_settle"]
        assert h.budget not in outer._SETTLED_CONTRIBUTIONS
        result = original_settle(budget, closed); order.append("original_irreversible_append"); return result
    monkeypatch.setattr(outer.transport_union, "freeze_closed_count_transport_contribution", snapshot)
    monkeypatch.setattr(type(h.budget), "settle_closed_chunk", settle)
    h.run()
    assert order == ["original_snapshot_before_settle", "original_irreversible_append"]
    assert len(outer._original_settled_contributions(h.budget)) == 1


def test_failed_settlement_never_enters_outer_union_registry(fabricated_outer_run, monkeypatch):
    h = fabricated_outer_run
    def refuse(budget, closed): raise RuntimeError("FABRICATED_ORIGINAL_SETTLEMENT_FAILURE")
    monkeypatch.setattr(type(h.budget), "settle_closed_chunk", refuse)
    with pytest.raises(RuntimeError, match="FABRICATED_ORIGINAL_SETTLEMENT_FAILURE"): h.run()
    assert h.budget not in outer._SETTLED_CONTRIBUTIONS
    assert outer.accounting.settled_chunk_accounting(h.budget)[3] == ()


@pytest.fixture
def conservative_archive(monkeypatch):
    """Genuine pure/token factories with explicit synthetic archive closure.

    Source/clock closure facts are a named unit seam, not actual archive I/O.
    The original wrapper, witness, token and all pure allocation factories run.
    """
    import test_short_interest_conservative_readmission as support
    b = outer.conservative
    for owner, pairs in ((b, (("_MINTS", {}), ("_SCOPES", {}), ("_KEYS", {}),
            ("_ATTEMPTED", set()), ("_FAILED", set()), ("_CURRENT_SCOPE", None))),
        (b.exposure, (("_MINTS", {}), ("_KEYS", set()), ("_FAILED", set()))),
        (b.plans, (("_PLAN_MINTS", {}), ("_PLAN_KEYS", set())))):
        for name, value in pairs: monkeypatch.setattr(owner, name, value)
    model = support._toy_ledger(monkeypatch); loader = outer.archive_loader
    registration = {"started_at": "2026-10-25T00:00:00Z", "head": "c" * 40,
        "remote": "b" * 40, "code_identity_sha256": "d" * 64, "code_manifest_sha256": "e" * 64}
    loaded = loader._bind_ledger(model, registration, lambda: None)
    report = {**model.public_summary(), "schema": "si-count-epoch-ledger-context-closed-v1",
        "status": "closed_offline_source_only_slice", "closed_at": "2026-10-25T00:00:01Z",
        "started_at": registration["started_at"], "loader_protocol_sha256": loader.PROTOCOL_SHA256,
        "head": registration["head"], "remote": registration["remote"],
        "code_identity_sha256": registration["code_identity_sha256"],
        "code_manifest_sha256": registration["code_manifest_sha256"],
        "model_ledger_sha256": model.sha256, "provisional_ledger_sha256": loaded._anchor[3],
        "authority": loader.authority()}
    witness = loader._ClosureWitness(loaded._anchor, canonical_json(report).encode(), seal=loader._SEAL)
    state = loaded._state_identity; state["phase"] = "CLOSED"
    loaded._closure = loaded._closure_identity = witness
    loader._LEDGER_MINTS[loaded] = loaded._anchor, state, witness
    monkeypatch.setattr(outer, "BASELINE_LEDGER_SHA256", model.sha256)
    monkeypatch.setattr(outer, "CONSERVATIVE_PREFLIGHT_SHA256", hash_payload(outer.conservative_preflight_policy()))
    token = outer._token_from_original_closed_archive(loaded)
    return SimpleNamespace(token=token, model=model, wrapper=loaded, events=["archive_closed"])


def test_conservative_preflight_registration_preserves_old_protocol_and_source_gate():
    outer._preflight_registered()
    assert hash_payload(outer.protocol()) == outer.RUN_PROTOCOL_SHA256
    paths = outer.conservative_preflight_code_paths()
    assert paths == tuple(sorted(set(paths))) and set(outer.code_paths()) <= set(paths)
    assert set(outer.native_main.code_paths()) <= set(paths)
    with pytest.raises(outer.source_scope.CountSourceAuthorityRefusal, match="prior_run_unresolved"):
        outer.source_scope.require_dispatch_allowed()
    a = outer.conservative_preflight_authority()
    assert a["pending_USB_qualification"] is a["source_free_preflight_only"] is True
    assert all(value is False or type(value) is int and value == 0 for name, value in a.items()
        if name not in {"pending_USB_qualification", "source_free_preflight_only"})


def test_conservative_archive_retains_original9_without_second_upstream_mint(conservative_archive):
    h = conservative_archive; before = h.model.private_payload()
    basis = outer.freeze_conservative_recovery_from_archive(h.token)
    record = outer._conservative_archive_binding(h.token, basis)
    original = outer.conservative.conservative_basis_binding(basis)
    assert record[1] is outer._ARCHIVES[h.token] and record[2] is basis and record[3] is original
    assert original[2] is h.model and record[4] is original[4] is outer._ARCHIVE_PLANS[h.token]
    assert len(original) == len(record[4]._parts) == 9 and record[4]._parts[8] is original[3]
    assert len(outer.conservative.exposure._MINTS) == len(outer.research_budget._PLAN_MINTS) == 1
    assert h.model.private_payload() == before
    assert record[4]._parts[4][0] == tuple(original[3].lifetime_try_upper_bound(n) for n in range(1, 39))
    assert basis.public_summary()["historical_actual_counts"]["provider_GET_requests"] is None


@pytest.mark.parametrize("supplied", [None, {}, True, "closed"])
def test_conservative_archive_wrong_token_cannot_allocate(conservative_archive, supplied):
    with pytest.raises(outer.DurableCountCaptureRefusal): outer.freeze_conservative_recovery_from_archive(supplied)
    assert not outer.conservative.exposure._MINTS and not outer._ARCHIVE_PLANS


def test_conservative_archive_token_clone_cannot_allocate(conservative_archive):
    h = conservative_archive; clone = object.__new__(outer.OriginalClosedArchiveToken)
    clone._anchor = clone._identity = h.token._anchor
    with pytest.raises(outer.DurableCountCaptureRefusal): outer.freeze_conservative_recovery_from_archive(clone)
    assert not outer.conservative.exposure._MINTS


def test_conservative_archive_second_mint_latches_without_refunding(conservative_archive):
    h = conservative_archive; basis = outer.freeze_conservative_recovery_from_archive(h.token)
    with pytest.raises(outer.DurableCountCaptureRefusal, match="attempt_spent"):
        outer.freeze_conservative_recovery_from_archive(h.token)
    with pytest.raises(outer.DurableCountCaptureRefusal, match="preflight_failed"):
        outer._conservative_archive_binding(h.token, basis)
    assert len(outer.conservative.exposure._MINTS) == 1
    assert basis.public_summary()["permanent_unknown_START_upper_debits"] == 8


def test_conservative_archive_partial_failure_blocks_retry_and_legacy8(conservative_archive, monkeypatch):
    h = conservative_archive
    monkeypatch.setattr(outer.research_budget, "_PLAN_MINTS",
        {n: object() for n in range(outer.research_budget.MAXIMUM_PLANS)})
    with pytest.raises(outer.research_budget.CountRecoveryBudgetRefusal, match="capacity_exhausted"):
        outer.freeze_conservative_recovery_from_archive(h.token)
    assert h.token in outer._CONSERVATIVE_ATTEMPTED and not outer._ARCHIVE_PLANS
    assert len(outer.conservative.exposure._MINTS) == 1
    monkeypatch.setattr(outer.research_budget, "_PLAN_MINTS", {})
    with pytest.raises(outer.DurableCountCaptureRefusal): outer.freeze_conservative_recovery_from_archive(h.token)
    with pytest.raises(outer.DurableCountCaptureRefusal, match="plan_changed"):
        outer.freeze_recovery_from_archive(h.token)
    assert len(outer.conservative.exposure._MINTS) == 1 and not outer._ARCHIVE_PLANS


@pytest.mark.parametrize("route", ["conservative", "legacy"])
def test_conservative_archive_failed_registration_permanently_precedes_all_mints(conservative_archive, monkeypatch, route):
    h = conservative_archive; policy = outer.CONSERVATIVE_PREFLIGHT_SHA256
    monkeypatch.setattr(outer, "CONSERVATIVE_PREFLIGHT_SHA256", "0" * 64)
    with pytest.raises(outer.DurableCountCaptureRefusal, match="registration_pending"):
        outer.freeze_conservative_recovery_from_archive(h.token)
    assert h.token in outer._CONSERVATIVE_FAILED and not outer._CONSERVATIVE_ATTEMPTED
    monkeypatch.setattr(outer, "CONSERVATIVE_PREFLIGHT_SHA256", policy)
    method = outer.freeze_conservative_recovery_from_archive if route == "conservative" else outer.freeze_recovery_from_archive
    with pytest.raises(outer.DurableCountCaptureRefusal): method(h.token)
    assert not outer.conservative.exposure._MINTS and not outer.research_budget._PLAN_MINTS
    assert not outer._ARCHIVE_PLANS


@pytest.fixture
def conservative_preflight(conservative_archive, monkeypatch, tmp_path, request):
    """Genuine held Main factory/type, real code inode, explicit I/O seams.

    Main anchor/native readers and lane Git facts are fabricated. No actual
    private archive, native operation, namespace, key, budget or source is used.
    """
    h = conservative_archive; h.main_profile = getattr(request, "param", outer.ORIGINAL_MAIN_V1)
    h.tick = 100.; h.expired = h.fail_main_close = False
    h.root = tmp_path.resolve(); monkeypatch.chdir(h.root); monkeypatch.setattr(outer, "ROOT", h.root)
    name = "fabricated-preflight-code.py"; h.code_path = h.root / name
    h.code_raw = b"# explicit fabricated committed preflight code\n"; h.code_path.write_bytes(h.code_raw)
    h.manifest = {name: hash_bytes(h.code_raw)}
    monkeypatch.setattr(outer, "conservative_preflight_code_paths", lambda: (name,))
    monkeypatch.setattr(outer, "CONSERVATIVE_PREFLIGHT_SHA256", hash_payload(outer.conservative_preflight_policy()))
    monkeypatch.setattr(outer, "CURRENT_CONSERVATIVE_PREFLIGHT_SHA256", hash_payload(outer.conservative_preflight_policy(outer.CURRENT_MAIN_V2)))
    monkeypatch.setattr(outer.time, "monotonic", lambda: h.tick)
    class Guard:
        def __init__(self, root, *, expected_head, expected_remote):
            assert root == h.root; self.root, self.head, self.remote = root, expected_head, expected_remote
        def refresh(self): h.events.append("source_ref_refresh"); self.check()
        def check(self):
            h.events.append("source_code_guard")
            if getattr(h, "code_guard_failed", False): raise outer.DurableCountCaptureRefusal("REFUSED: durable_preflight_code_changed")
        def binding(self): return self.root, self.head, self.remote
    monkeypatch.setattr(outer.lane, "LaneGuard", Guard)
    def git(root, args, guard):
        guard.check(); assert root == h.root and args == ["show", "c" * 40 + ":" + name]
        h.events.append("source_committed_code_audit"); return h.code_raw
    monkeypatch.setattr(outer.archive_loader.count.old.cache, "_git", git)
    m = outer.native_main
    for key, value in (("_AUTHENTICATED", {}), ("_AUTHENTICATED_FAILED", set())): monkeypatch.setattr(m, key, value)
    class Anchor:
        def close(self): h.events.append("Main_anchor_close")
    def anchor(head, *, profile=None):
        assert head == "c" * 40; h.events.append("Main_open")
        if h.main_profile is outer.ORIGINAL_MAIN_V1:
            assert profile is None
            return {"runtime_head": head, "receipt_sha256": "a" * 64, "projection_sha256": "b" * 64}, Anchor()
        assert profile is m.p.LOCAL_MAIN_CURRENT_V2
        # Public committed antecedent bytes only; current native/receipt I/O is a named fabricated boundary.
        value = Anchor(); value.raw = (m.ROOT / m.CURRENT_ANCHOR).read_bytes()
        assert len(value.raw) == outer.CURRENT_MAIN_ANCHOR_BYTES
        assert hash_bytes(value.raw) == outer.CURRENT_MAIN_ANCHOR_SHA256
        report = json.loads(value.raw)
        if getattr(h, "Main_mutation", None) == "anchor_raw": value.raw += b"\n"
        elif getattr(h, "Main_mutation", None) is not None:
            report[{"creator": "runtime_head", "receipt": "receipt_sha256", "projection": "projection_sha256"}[h.Main_mutation]] = "e" * (40 if h.Main_mutation == "creator" else 64)
        return report, value
    monkeypatch.setattr(m, "_anchor", anchor)
    class Code:
        def __init__(self, *args): pass
        def close(self): h.events.append("Main_code_close")
    monkeypatch.setattr(m.p, "_Code7", Code)
    monkeypatch.setattr(m.p, "_guard", lambda *args: h.events.append("Main_code_guard"))
    monkeypatch.setattr(m.p, "_require_immutable_platform", lambda: None)
    class Loaded(m._Latched):
        def __init__(self, head, remote, clock, *args):
            super().__init__(); self.closed = False; self.clock = clock; h.loaded = self
            self.anchor_holder = args[-1]; m.p._bind_profile(self, m._of(clock))
        def validate(self):
            def action():
                m.require(not self.closed and not h.expired, "main_closed"); self.clock.check(); return True
            return self._run(action)
        def close(self):
            self.closed = True; h.events.append("Main_close")
            if h.fail_main_close: raise m.NativeMainReceiptRefusal("REFUSED: main_original")
    monkeypatch.setattr(m, "_Loaded", Loaded)
    h.forbidden = []
    def denied(*args, **kwargs): h.forbidden.append(True); raise AssertionError("preflight cannot spend or create storage")
    for module, attribute in ((outer.accounting, "open_durable_count_budget"),
        (outer.storage, "prepare_registered_volume"), (outer.transport, "read_named_keychain"),
        (outer.controls, "prepare_owned_count_claim"), (outer.transport.wire, "http"),
        (outer.resolution_reader, "resolve_registered"), (outer.source_scope, "require_dispatch_allowed")):
        monkeypatch.setattr(module, attribute, denied)
    h.basis = outer.freeze_conservative_recovery_from_archive(h.token)
    h.context = lambda **kw: outer.prepare_conservative_count_preflight(h.token, h.basis,
        root=h.root, runtime_head="c" * 40, actual_remote="b" * 40,
        complete_code_manifest=kw.pop("manifest", h.manifest), main_profile=kw.pop("main_profile", h.main_profile), **kw)
    return h


@pytest.mark.parametrize("conservative_preflight", [outer.ORIGINAL_MAIN_V1, outer.CURRENT_MAIN_V2], indirect=True)
def test_conservative_preflight_original_live_Main_code_and_archive_are_bound(conservative_preflight):
    h = conservative_preflight
    with h.context() as value:
        row = outer.conservative_count_preflight_binding(value)
        assert row is value._anchor is value._identity and row[1] is h.token and row[3] is h.basis
        assert row[4] is outer.conservative.conservative_basis_binding(h.basis)
        assert type(row[5]) is outer._PREFLIGHT_MAIN_CLASS and row[5]._anchor is row[6]
        assert row[11] == canonical_json(value.public_summary()).encode()
        assert value.public_summary()["authority"] == outer.conservative_preflight_authority()
        assert h.events.index("archive_closed") < h.events.index("Main_open")
        assert h.events.index("source_committed_code_audit") < h.events.index("Main_open")
        assert not h.forbidden and not outer._LEASES and not outer.accounting._BUDGETS
    with pytest.raises(outer.DurableCountCaptureRefusal, match="not_live"): value.public_summary()


def test_conservative_preflight_substituted_Main_class_refuses_before_open(conservative_preflight, monkeypatch):
    h = conservative_preflight; original = outer.native_main.AuthenticatedDurableMainReceipt
    class Replacement(original): pass
    monkeypatch.setattr(outer.native_main, "AuthenticatedDurableMainReceipt", Replacement)
    with pytest.raises(outer.DurableCountCaptureRefusal, match="Main_changed"):
        with h.context(): pytest.fail("wrong Main class accepted")
    assert "Main_open" not in h.events and not h.forbidden


def test_conservative_preflight_registration_pins_Main_class_even_with_original_methods(monkeypatch):
    original = outer._PREFLIGHT_MAIN_CLASS
    class Replacement(original): pass
    assert Replacement.validate is original.validate and Replacement.public_summary is original.public_summary
    monkeypatch.setattr(outer.native_main, "AuthenticatedDurableMainReceipt", Replacement)
    with pytest.raises(outer.DurableCountCaptureRefusal, match="Main_changed"): outer._preflight_registered()


def test_conservative_preflight_substituted_Main_validator_is_not_a_live_witness(conservative_preflight, monkeypatch):
    h = conservative_preflight
    monkeypatch.setattr(outer._PREFLIGHT_MAIN_CLASS, "validate", lambda self: True)
    with pytest.raises(outer.DurableCountCaptureRefusal, match="binding_changed"):
        with h.context(): pytest.fail("substituted Main validator accepted")
    assert "Main_open" not in h.events


def test_conservative_preflight_expired_Main_never_issues_candidate(conservative_preflight):
    h = conservative_preflight; h.expired = True
    with pytest.raises(outer.native_main.NativeMainReceiptRefusal):
        with h.context(): pytest.fail("expired Main accepted")
    assert not outer._PREFLIGHTS and not outer._LEASES and not h.forbidden


@pytest.mark.parametrize("mutation", ["candidate", "Main", "code", "clock"])
def test_conservative_preflight_mutation_restore_never_revives(conservative_preflight, mutation):
    h = conservative_preflight; reached = []
    with pytest.raises(Exception):
        with h.context() as value:
            reached.append(True); row = value._anchor; clock = list(row[13])
            if mutation == "candidate": value._anchor = tuple(list(row))
            elif mutation == "Main": h.expired = True
            elif mutation == "code": h.code_path.write_bytes(b"# changed\n")
            else: row[13][0] += 1
            with pytest.raises(Exception): value.public_summary()
            value._anchor = row; h.expired = False; row[13][:] = clock
            if mutation == "code": h.code_path.write_bytes(h.code_raw)
            with pytest.raises(outer.DurableCountCaptureRefusal, match="preflight_failed"): value.public_summary()
    assert reached == [True] and not outer._LEASES and not h.forbidden


def test_conservative_preflight_copied_generator_frame_cannot_mint(conservative_preflight):
    h = conservative_preflight
    with h.context() as original:
        clone = object.__new__(outer.ConservativeCountPreflight)
        row = (clone, *original._anchor[1:]); clone._anchor = clone._identity = row
        outer._PREFLIGHTS[id(clone)] = row
        with pytest.raises(outer.DurableCountCaptureRefusal, match="factory_required"): clone.public_summary()
        assert original.public_summary()["authority"]["dispatch_authority"] is False


@pytest.mark.parametrize("barrier", ["Main_close", "fresh_code"])
@pytest.mark.parametrize("conservative_preflight", [outer.ORIGINAL_MAIN_V1, outer.CURRENT_MAIN_V2], indirect=True)
def test_conservative_preflight_final_failures_veto_released_candidate(conservative_preflight, monkeypatch, barrier):
    h = conservative_preflight
    if barrier == "Main_close": h.fail_main_close = True
    else:
        audit = outer._audit_code
        def failed(root, guard, manifest, held=None):
            if held is None: raise outer.DurableCountCaptureRefusal("REFUSED: durable_preflight_code_changed")
            return audit(root, guard, manifest, held)
        monkeypatch.setattr(outer, "_audit_code", failed)
    value = None
    with pytest.raises(Exception):
        with h.context() as value: assert value.public_summary()["authority"]["new_STARTs"] == 0
    with pytest.raises(outer.DurableCountCaptureRefusal, match="preflight_failed"): value.public_summary()
    assert not h.forbidden and not outer._LEASES


def test_conservative_preflight_missing_code_refuses_before_Main(conservative_preflight):
    h = conservative_preflight
    with pytest.raises(outer.DurableCountCaptureRefusal, match="code_changed"):
        with h.context(manifest={}): pytest.fail("missing source closure accepted")
    assert "Main_open" not in h.events


def test_conservative_preflight_wrong_basis_refuses_before_Main(conservative_preflight):
    h = conservative_preflight
    clone = object.__new__(outer.conservative.ConservativeCountRecoveryBasis)
    object.__setattr__(clone, "_anchor", h.basis._anchor)
    object.__setattr__(clone, "_identity", h.basis._identity)
    with pytest.raises((outer.DurableCountCaptureRefusal, outer.conservative.ConservativeReadmissionRefusal)):
        with outer.prepare_conservative_count_preflight(h.token, clone, root=h.root,
                runtime_head="c" * 40, actual_remote="b" * 40, complete_code_manifest=h.manifest):
            pytest.fail("copied basis accepted")
    assert "Main_open" not in h.events


def test_conservative_preflight_second_context_never_reopens_Main(conservative_preflight):
    h = conservative_preflight
    with h.context(): pass
    openings = h.events.count("Main_open")
    with pytest.raises(outer.DurableCountCaptureRefusal, match="attempt_spent"):
        with h.context(): pytest.fail("second preflight opened")
    assert h.events.count("Main_open") == openings


def test_conservative_preflight_replaced_clock_is_refused_before_invocation(conservative_preflight, monkeypatch):
    h = conservative_preflight; calls = []
    with pytest.raises(outer.DurableCountCaptureRefusal):
        with h.context() as value:
            def hostile(): calls.append(True); return h.tick
            monkeypatch.setattr(outer.time, "monotonic", hostile)
            with pytest.raises(outer.DurableCountCaptureRefusal, match="clock_refused"):
                value.public_summary()
    assert calls == []


def test_conservative_preflight_returned_report_cannot_release_source(conservative_preflight):
    h = conservative_preflight
    with h.context() as value:
        report = value.public_summary()
        report["authority"]["dispatch_authority"] = report["authority"]["claim_authority"] = True
        report["authority"]["pending_USB_qualification"] = False
        assert value.public_summary()["authority"] == outer.conservative_preflight_authority()
        assert not h.forbidden and not outer._LEASES


@pytest.mark.parametrize("conservative_preflight", [outer.ORIGINAL_MAIN_V1, outer.CURRENT_MAIN_V2], indirect=True)
def test_conservative_preflight_original_code_context_exit_failure_is_terminal(conservative_preflight, monkeypatch):
    h = conservative_preflight; old = outer.archive_loader.count.old.cache.HeldFiles.__exit__
    def close(self, *args):
        result = old(self, *args)
        if "Main_close" in h.events:
            raise outer.DurableCountCaptureRefusal("REFUSED: durable_preflight_code_changed")
        return result
    monkeypatch.setattr(outer.archive_loader.count.old.cache.HeldFiles, "__exit__", close)
    value = None
    with pytest.raises(outer.DurableCountCaptureRefusal, match="code_changed"):
        with h.context() as value: assert value.public_summary()["authority"]["dispatch_authority"] is False
    assert value is not None
    with pytest.raises(outer.DurableCountCaptureRefusal, match="preflight_failed"): value.public_summary()


@pytest.mark.parametrize("conservative_preflight", [outer.ORIGINAL_MAIN_V1, outer.CURRENT_MAIN_V2], indirect=True)
def test_conservative_preflight_postMain_clock_and_registry_reset_cannot_extend_window(conservative_preflight, monkeypatch):
    h = conservative_preflight; candidate = None
    with pytest.raises(outer.DurableCountCaptureRefusal, match="clock_refused"):
        with h.context() as candidate:
            close = h.loaded.close
            def rebase_after_close():
                close(); h.tick += 301
                row = candidate._anchor; original = outer._PREFLIGHT_CLOCKS[row[14]]
                row[13][:] = [h.tick, h.tick]
                outer._PREFLIGHT_CLOCKS[row[14]] = row[13], h.tick, h.tick, original[3], original[4]
            monkeypatch.setattr(h.loaded, "close", rebase_after_close)
    assert candidate is not None and "Main_close" in h.events


def test_conservative_preflight_nonexact_manifest_key_refuses_before_code_open(conservative_preflight):
    h = conservative_preflight
    class Alias(str): pass
    bad = {Alias(name): digest for name, digest in h.manifest.items()}
    with pytest.raises(outer.DurableCountCaptureRefusal, match="code_changed"):
        with h.context(manifest=bad): pytest.fail("nonexact code path key accepted")
    assert "Main_open" not in h.events and "source_committed_code_audit" not in h.events


@pytest.fixture
def closed_conservative_preflight(conservative_preflight, monkeypatch):
    """Only the same explicit toy/code/native seams; genuine closure issuer."""
    h = conservative_preflight
    monkeypatch.setattr(outer, "CLOSED_CONSERVATIVE_PREFLIGHT_SHA256",
        hash_payload(outer.closed_conservative_preflight_policy()))
    monkeypatch.setattr(outer, "CURRENT_CLOSED_CONSERVATIVE_PREFLIGHT_SHA256",
        hash_payload(outer.closed_conservative_preflight_policy(outer.CURRENT_MAIN_V2)))
    return h


def test_closed_preflight_has_distinct_policy_and_no_operational_authority():
    outer._closed_preflight_registered()
    assert outer.CONSERVATIVE_PREFLIGHT_SHA256 == "4edb2b0f6e04c3d2c99d43c84494dbe5c2c9039bd9d522ea8184272f9edf1829"
    assert outer.RUN_PROTOCOL_SHA256 == "0eb57c3e1b7461df5e111709373215b51e913ebafd617da351d199df0b3c1815"
    policy = outer.closed_conservative_preflight_policy()
    assert hash_payload(policy) == outer.CLOSED_CONSERVATIVE_PREFLIGHT_SHA256
    assert policy["maximum_seconds"] == 300 and policy["maximum_process_observations"] == 1
    authority = policy["authority"]
    assert authority["finite_source_free_observation_only"] is authority["pending_USB_qualification"] is True
    assert all(value is False or type(value) is int and value == 0 for name, value in authority.items()
        if name not in {"finite_source_free_observation_only", "pending_USB_qualification"})
    with pytest.raises(outer.source_scope.CountSourceAuthorityRefusal): outer.source_scope.require_dispatch_allowed()


@pytest.mark.parametrize("conservative_preflight", [outer.ORIGINAL_MAIN_V1, outer.CURRENT_MAIN_V2], indirect=True)
def test_closed_preflight_retains_original_finite_lineage_after_Main_expiry(closed_conservative_preflight):
    h = closed_conservative_preflight
    with h.context() as candidate:
        live = candidate._anchor
        assert not outer._PREFLIGHT_TERMINALS
    terminal = outer._PREFLIGHT_TERMINALS[id(candidate)]
    assert terminal[1] is live and terminal[2] is live[15]
    assert terminal[2].f_locals["terminal_witness"] is terminal[0]
    observation = outer.freeze_closed_conservative_count_observation(candidate)
    bound = outer.closed_conservative_count_observation_binding(observation)
    assert bound[0] is observation and bound[1] is candidate and bound[2] is terminal and bound[3] is terminal[3]
    assert bound[3][1] is outer.conservative.conservative_basis_binding(h.basis)
    assert bound[3][2] is outer.conservative.conservative_basis_binding(h.basis)[4]
    assert len(bound[3][2]._parts) == 9
    h.tick += 3601; h.expired = True
    with pytest.raises(outer.DurableCountCaptureRefusal, match="not_live"): candidate.public_summary()
    # Every old live Main validation would now fail and latch. The finite
    # observation only reads retained original lineage, never those getters.
    before = list(h.events)
    report = observation.public_summary()
    assert report["status"] == "closed_finite_source_free_observation"
    assert report["context_closure"] == "Main_and_code_contexts_closed"
    assert report["basis_sha256"] == h.basis.sha256 and report["plan_sha256"] == bound[3][2].sha256
    expected_receipt, expected_projection = (("a" * 64, "b" * 64) if h.main_profile is outer.ORIGINAL_MAIN_V1
        else (outer.CURRENT_MAIN_RECEIPT, outer.CURRENT_MAIN_PROJECTION))
    assert report["Main_receipt_sha256"] == expected_receipt and report["Main_projection_sha256"] == expected_projection
    assert report["runtime_head"] == "c" * 40 and report["actual_remote"] == "b" * 40
    assert report["authority"] == outer.closed_conservative_preflight_authority()
    assert h.events == before and not outer.native_main._AUTHENTICATED_FAILED
    assert h.loaded.closed and not h.forbidden and not outer._LEASES


def test_closed_preflight_before_context_end_refuses_and_latches_only_closed_namespace(closed_conservative_preflight):
    h = closed_conservative_preflight
    with h.context() as candidate:
        with pytest.raises(outer.DurableCountCaptureRefusal, match="not_closed"):
            outer.freeze_closed_conservative_count_observation(candidate)
        assert candidate.public_summary()["authority"]["dispatch_authority"] is False
    with pytest.raises(outer.DurableCountCaptureRefusal, match="closed_preflight_failed"):
        outer.freeze_closed_conservative_count_observation(candidate)
    assert not outer._CLOSED_PREFLIGHTS


@pytest.mark.parametrize("barrier", ["yield", "Main_close", "code_close", "fresh_code", "final_clock"])
@pytest.mark.parametrize("conservative_preflight", [outer.ORIGINAL_MAIN_V1, outer.CURRENT_MAIN_V2], indirect=True)
def test_closed_preflight_all_original_exit_and_final_barriers_veto_terminal(closed_conservative_preflight, monkeypatch, barrier):
    h = closed_conservative_preflight; candidate = None
    if barrier == "Main_close": h.fail_main_close = True
    if barrier == "code_close":
        old = outer.archive_loader.count.old.cache.HeldFiles.__exit__
        def failing_exit(self, *args):
            result = old(self, *args)
            if "Main_close" in h.events: raise RuntimeError("FABRICATED_CODE_CLOSE")
            return result
        monkeypatch.setattr(outer.archive_loader.count.old.cache.HeldFiles, "__exit__", failing_exit)
    if barrier in {"fresh_code", "final_clock"}:
        audit = outer._audit_code
        def final_audit(root, guard, manifest, held=None):
            answer = audit(root, guard, manifest, held)
            if held is None:
                if barrier == "fresh_code": raise RuntimeError("FABRICATED_FINAL_CODE")
                h.tick += 301
            return answer
        monkeypatch.setattr(outer, "_audit_code", final_audit)
    with pytest.raises(Exception):
        with h.context() as candidate:
            if barrier == "yield": raise RuntimeError("FABRICATED_YIELD_FAILURE")
    assert candidate is not None and id(candidate) not in outer._PREFLIGHT_TERMINALS
    with pytest.raises(outer.DurableCountCaptureRefusal): outer.freeze_closed_conservative_count_observation(candidate)
    assert not outer._CLOSED_PREFLIGHTS and not h.forbidden and not outer._LEASES


def test_closed_preflight_terminal_snapshot_is_inside_final_300_seconds(closed_conservative_preflight, monkeypatch):
    import sys
    h = closed_conservative_preflight; original = outer._preflight_finite_lineage
    def slow_final_snapshot(record):
        result = original(record)
        if sys._getframe(1).f_code is outer._issue_preflight_terminal.__code__: h.tick += 301
        return result
    monkeypatch.setattr(outer, "_preflight_finite_lineage", slow_final_snapshot)
    candidate = None
    with pytest.raises(outer.DurableCountCaptureRefusal, match="clock_refused"):
        with h.context() as candidate: pass
    assert id(candidate) not in outer._PREFLIGHT_TERMINALS and not outer._CLOSED_PREFLIGHTS


def test_closed_preflight_exact_300_boundary_can_close_without_extending_Main(closed_conservative_preflight, monkeypatch):
    h = closed_conservative_preflight
    with h.context() as candidate:
        close = h.loaded.close
        def exact_boundary(): close(); h.tick += 300
        monkeypatch.setattr(h.loaded, "close", exact_boundary)
    assert outer._PREFLIGHT_TERMINALS[id(candidate)][4] == (100., 400.)
    h.tick += 5000
    value = outer.freeze_closed_conservative_count_observation(candidate)
    assert value.public_summary()["authority"]["actual_future_process_EXIT0_attested"] is False


@pytest.mark.parametrize("cls", [outer.ClosedConservativeCountObservation, outer._ConservativePreflightTerminal])
def test_closed_preflight_observation_and_witness_have_no_public_constructor(cls):
    with pytest.raises(outer.DurableCountCaptureRefusal, match="factory_required"): cls()


@pytest.mark.parametrize("conservative_preflight", [outer.ORIGINAL_MAIN_V1, outer.CURRENT_MAIN_V2], indirect=True)
def test_closed_preflight_matching_payload_and_copied_candidate_cannot_replace_issuer(closed_conservative_preflight):
    h = closed_conservative_preflight
    with h.context() as candidate: pass
    for supplied in ({"closed": True}, candidate._anchor, True, None):
        with pytest.raises(outer.DurableCountCaptureRefusal): outer.freeze_closed_conservative_count_observation(supplied)
    clone = object.__new__(outer.ConservativeCountPreflight)
    clone._anchor = clone._identity = candidate._anchor
    with pytest.raises(outer.DurableCountCaptureRefusal): outer.freeze_closed_conservative_count_observation(clone)
    with pytest.raises(TypeError): outer.freeze_closed_conservative_count_observation(candidate, closed=True)
    assert not outer._CLOSED_PREFLIGHTS


@pytest.mark.parametrize("forgery", ["copied_terminal", "reflected_witness", "caller_flags"])
def test_closed_preflight_forged_terminal_or_flags_cannot_mint(closed_conservative_preflight, forgery):
    h = closed_conservative_preflight
    with h.context() as candidate: pass
    original = outer._PREFLIGHT_TERMINALS[id(candidate)]
    if forgery == "copied_terminal":
        outer._PREFLIGHT_TERMINALS[id(candidate)] = tuple(list(original))
    elif forgery == "reflected_witness":
        copy = object.__new__(outer._ConservativePreflightTerminal)
        reflected = (copy, *original[1:])
        outer._PREFLIGHT_TERMINALS[id(candidate)] = reflected
        outer._PREFLIGHT_TERMINAL_ISSUERS[id(copy)] = reflected
    else:
        outer._PREFLIGHT_TERMINALS[id(candidate)] = (True, candidate._anchor, True, {}, (), True, True, True)
    with pytest.raises(outer.DurableCountCaptureRefusal): outer.freeze_closed_conservative_count_observation(candidate)
    outer._PREFLIGHT_TERMINALS[id(candidate)] = original
    with pytest.raises(outer.DurableCountCaptureRefusal, match="closed_preflight_failed"):
        outer.freeze_closed_conservative_count_observation(candidate)
    assert not outer._CLOSED_PREFLIGHTS


def test_closed_preflight_private_issuer_cannot_be_called_outside_original_tail(closed_conservative_preflight):
    h = closed_conservative_preflight
    with h.context() as candidate: pass
    terminal = outer._PREFLIGHT_TERMINALS[id(candidate)]
    with pytest.raises(outer.DurableCountCaptureRefusal, match="factory_required"):
        outer._issue_preflight_terminal(candidate._anchor, terminal[3], object(), object())


def test_closed_preflight_copied_observation_and_mutation_restore_never_revive(closed_conservative_preflight):
    h = closed_conservative_preflight
    with h.context() as candidate: pass
    value = outer.freeze_closed_conservative_count_observation(candidate); row = value._anchor
    clone = object.__new__(outer.ClosedConservativeCountObservation)
    clone._anchor = clone._identity = row
    with pytest.raises(outer.DurableCountCaptureRefusal): outer.closed_conservative_count_observation_binding(clone)
    value._anchor = value._identity = tuple(list(row))
    with pytest.raises(outer.DurableCountCaptureRefusal): value.public_summary()
    value._anchor = value._identity = row
    with pytest.raises(outer.DurableCountCaptureRefusal, match="closed_preflight_failed"): value.public_summary()


def test_closed_preflight_wrong_basis_cannot_replace_completed_candidate(closed_conservative_preflight):
    h = closed_conservative_preflight
    with h.context() as candidate: pass
    original = candidate._anchor
    clone = object.__new__(outer.conservative.ConservativeCountRecoveryBasis)
    object.__setattr__(clone, "_anchor", h.basis._anchor); object.__setattr__(clone, "_identity", h.basis._identity)
    changed = (*original[:3], clone, *original[4:]); candidate._anchor = candidate._identity = changed
    with pytest.raises(outer.DurableCountCaptureRefusal): outer.freeze_closed_conservative_count_observation(candidate)
    candidate._anchor = candidate._identity = original
    with pytest.raises(outer.DurableCountCaptureRefusal, match="closed_preflight_failed"):
        outer.freeze_closed_conservative_count_observation(candidate)


@pytest.mark.parametrize("field", ["CLOSED_CONSERVATIVE_PREFLIGHT_SHA256", "CONSERVATIVE_PREFLIGHT_SHA256"])
def test_closed_preflight_policy_namespace_change_latches_after_restoration(closed_conservative_preflight, monkeypatch, field):
    h = closed_conservative_preflight
    with h.context() as candidate: pass
    value = outer.freeze_closed_conservative_count_observation(candidate); original = getattr(outer, field)
    monkeypatch.setattr(outer, field, "0" * 64)
    with pytest.raises(outer.DurableCountCaptureRefusal): value.public_summary()
    monkeypatch.setattr(outer, field, original)
    with pytest.raises(outer.DurableCountCaptureRefusal, match="closed_preflight_failed"): value.public_summary()


def test_closed_preflight_duplicate_factory_refuses_without_second_value_or_reopening(closed_conservative_preflight):
    h = closed_conservative_preflight
    with h.context() as candidate: pass
    value = outer.freeze_closed_conservative_count_observation(candidate); before = list(h.events)
    with pytest.raises(outer.DurableCountCaptureRefusal, match="spent"):
        outer.freeze_closed_conservative_count_observation(candidate)
    with pytest.raises(outer.DurableCountCaptureRefusal, match="closed_preflight_failed"): value.public_summary()
    assert len(outer._CLOSED_PREFLIGHTS) == 1 and h.events == before and not h.forbidden


def test_closed_preflight_returned_report_cannot_assert_future_custody_or_exit(closed_conservative_preflight):
    h = closed_conservative_preflight
    with h.context() as candidate: pass
    value = outer.freeze_closed_conservative_count_observation(candidate); public = value.public_summary()
    public["authority"]["source_dispatch_authority"] = True
    public["authority"]["actual_future_process_EXIT0_attested"] = True
    public["authority"]["future_filesystem_custody_claimed"] = True
    assert value.public_summary()["authority"] == outer.closed_conservative_preflight_authority()
    assert not outer._LEASES and not h.forbidden


def test_closed_preflight_reflected_value_and_private_tables_cannot_replace_factory_frame(closed_conservative_preflight):
    h = closed_conservative_preflight
    with h.context() as candidate: pass
    original = outer.freeze_closed_conservative_count_observation(candidate)
    row = original._anchor
    clone = object.__new__(outer.ClosedConservativeCountObservation)
    reflected = (clone, *row[1:])
    clone._anchor = clone._identity = reflected
    outer._CLOSED_PREFLIGHTS[id(clone)] = reflected
    outer._CLOSED_PREFLIGHT_BY_CANDIDATE[id(candidate)] = reflected
    with pytest.raises(outer.DurableCountCaptureRefusal, match="factory_required"):
        outer.closed_conservative_count_observation_binding(clone)


def test_closed_preflight_reflected_terminal_tables_cannot_replace_original_issuer_row(closed_conservative_preflight):
    h = closed_conservative_preflight
    with h.context() as candidate: pass
    original = outer._PREFLIGHT_TERMINALS[id(candidate)]
    reflected = tuple(list(original))
    outer._PREFLIGHT_TERMINALS[id(candidate)] = reflected
    outer._PREFLIGHT_TERMINAL_ISSUERS[id(original[0])] = reflected
    with pytest.raises(outer.DurableCountCaptureRefusal, match="factory_required"):
        outer.freeze_closed_conservative_count_observation(candidate)


@pytest.mark.parametrize("name", ["ClosedConservativeCountObservation", "_ConservativePreflightTerminal", "ConservativeCountPreflight"])
def test_closed_preflight_substituted_class_factory_failure_latches_original_candidate(closed_conservative_preflight, monkeypatch, name):
    h = closed_conservative_preflight
    with h.context() as candidate: pass
    original = getattr(outer, name)
    replacement = type("FabricatedReplacement", (original,), {})
    monkeypatch.setattr(outer, name, replacement)
    with pytest.raises(outer.DurableCountCaptureRefusal, match="factory_required"):
        outer.freeze_closed_conservative_count_observation(candidate)
    monkeypatch.setattr(outer, name, original)
    with pytest.raises(outer.DurableCountCaptureRefusal, match="closed_preflight_failed"):
        outer.freeze_closed_conservative_count_observation(candidate)
    assert not outer._CLOSED_PREFLIGHTS and not h.forbidden


@pytest.mark.parametrize("name", ["ClosedConservativeCountObservation", "_ConservativePreflightTerminal", "ConservativeCountPreflight"])
def test_closed_preflight_substituted_class_getter_failure_never_revives_original(closed_conservative_preflight, monkeypatch, name):
    h = closed_conservative_preflight
    with h.context() as candidate: pass
    value = outer.freeze_closed_conservative_count_observation(candidate)
    original = getattr(outer, name)
    replacement = type("FabricatedReplacement", (original,), {})
    monkeypatch.setattr(outer, name, replacement)
    with pytest.raises(outer.DurableCountCaptureRefusal, match="factory_required"):
        outer.closed_conservative_count_observation_binding(value)
    monkeypatch.setattr(outer, name, original)
    with pytest.raises(outer.DurableCountCaptureRefusal, match="closed_preflight_failed"): value.public_summary()


@pytest.mark.parametrize("target", ["closed_callable", "closed_code", "closed_descriptor", "candidate_callable"])
def test_closed_preflight_substituted_public_getter_contract_latches_binding_consumer(closed_conservative_preflight, monkeypatch, target):
    h = closed_conservative_preflight
    with h.context() as candidate: pass
    value = outer.freeze_closed_conservative_count_observation(candidate)
    cls = outer.ConservativeCountPreflight if target == "candidate_callable" else outer.ClosedConservativeCountObservation
    original = cls.public_summary
    def replacement(self): return {"fabricated": True}
    if target == "closed_code":
        original_code = original.__code__
        monkeypatch.setattr(original, "__code__", replacement.__code__)
    elif target == "closed_descriptor": monkeypatch.setattr(cls, "public_summary", staticmethod(original))
    else: monkeypatch.setattr(cls, "public_summary", replacement)
    # The canonical binding consumer must validate the method contract even
    # when the substituted method itself would bypass that consumer entirely.
    with pytest.raises(outer.DurableCountCaptureRefusal, match="factory_required"):
        outer.closed_conservative_count_observation_binding(value)
    if target == "closed_code": monkeypatch.setattr(original, "__code__", original_code)
    else: monkeypatch.setattr(cls, "public_summary", original)
    with pytest.raises(outer.DurableCountCaptureRefusal, match="closed_preflight_failed"): value.public_summary()


def test_all_frozen_registration_hashes_match_without_source_IO(monkeypatch):
    calls = []
    for obj, name in ((outer.archive_loader, "load_registered_count_epoch_ledger"),
            (outer.storage, "prepare_registered_volume"), (outer.transport, "read_named_keychain")):
        monkeypatch.setattr(obj, name, lambda *a, **k: calls.append("FORBIDDEN"))
    assert outer.registered() is None and calls == []


@pytest.mark.parametrize("module,field,error", [
    (outer.negative, "PRESERVATION_POLICY_SHA256", outer.negative.NegativePreservationRefusal),
    (outer.checkpoints, "CHECKPOINT_POLICY_SHA256", outer.checkpoints.CountCheckpointRefusal)])
def test_forged_outer_hash_cannot_skip_independent_preservation_registration(monkeypatch, module, field, error):
    monkeypatch.setattr(module, field, "0" * 64)
    if module is outer.negative: monkeypatch.setattr(outer, "NEGATIVE_PRESERVATION_POLICY_SHA256", "0" * 64)
    monkeypatch.setattr(outer, "RUN_PROTOCOL_SHA256", hash_payload(outer.protocol()))
    with pytest.raises(error, match="registration_pending"): outer.registered()


def test_registered_wrong_root_still_refuses_before_archive_or_claim(monkeypatch, tmp_path):
    calls = []
    monkeypatch.setattr(outer.archive_loader, "load_registered_count_epoch_ledger", lambda *a, **k: calls.append(1))
    with pytest.raises(outer.DurableCountCaptureRefusal, match="exact_root_required"):
        outer.run_registered(tmp_path, runtime_head="a" * 40, actual_remote="b" * 40,
            complete_code_manifest={}, archive_code_manifest={})
    assert calls == []


@pytest.mark.parametrize("head,remote", [("bad", "b" * 40), ("a" * 40, "bad"), (True, "b" * 40)])
def test_CLI_hash_shape_refuses_before_repository_or_source_factory(monkeypatch, head, remote):
    monkeypatch.setattr(outer, "_require_lane_root", lambda root: None)  # Explicit fake physical-root seam.
    monkeypatch.setattr(outer.lane, "LaneGuard", lambda *a, **k: pytest.fail("repository reached"))
    args = outer.argparse.Namespace(command="run_registered", runtime_head=head, actual_remote=remote)
    with pytest.raises(outer.DurableCountCaptureRefusal, match="CLI_arguments_refused"): outer._run_cli(args)


def test_CLI_passes_only_fixed_committed_catalogues_to_canonical_factory(monkeypatch, capsys):
    from types import SimpleNamespace
    calls = []
    monkeypatch.setattr(outer.source_scope, "require_dispatch_allowed", lambda: None)  # Explicit SOFTWARE-ONLY fixture seam.
    manifest = {name: "d" * 64 for name in outer.code_paths()}
    monkeypatch.setattr(outer, "_require_lane_root", lambda root: calls.append(("physical", root)))
    monkeypatch.setattr(outer.lane, "LaneGuard", lambda root, **kw: SimpleNamespace(refresh=lambda: calls.append("fresh-ref")))
    monkeypatch.setattr(outer, "_committed_CLI_manifest", lambda guard, head: manifest)
    def run(root, **kwargs): calls.append(("canonical", root, kwargs)); return {"source_admitted": False}
    monkeypatch.setattr(outer, "run_registered", run)
    args = outer.argparse.Namespace(command="run_registered", runtime_head="a" * 40, actual_remote="b" * 40)
    assert outer._run_cli(args) == {"source_admitted": False}
    selected = calls[-1][2]
    assert selected["complete_code_manifest"] is manifest
    assert selected["archive_code_manifest"] == {name: manifest[name] for name in outer.archive_loader.code_paths()}
    value = __import__("json").loads(capsys.readouterr().out)
    assert value["stage"] == "before_original_archive_replay" and value["new_HTTP_started"] is False


def test_module_entrypoint_delegates_to_canonical_registry_without_source(monkeypatch):
    import runpy
    calls = []
    monkeypatch.setattr(outer, "main", lambda: calls.append(outer.CountSourceLease) or 17)
    with pytest.raises(SystemExit) as result: runpy.run_path(outer.__file__, run_name="__main__")
    assert result.value.code == 17 and calls == [outer.CountSourceLease]


@pytest.mark.parametrize("failure", [BrokenPipeError, OSError, ValueError, RuntimeError])
def test_announcement_failure_keeps_required_private_hold(monkeypatch, failure):
    class StopFabricatedHold(BaseException): pass
    calls = []
    monkeypatch.setattr(outer, "_requires_process_hold", lambda: True)
    monkeypatch.setattr(outer, "_retention_summary", lambda: {"status": "preservation_blocked"})
    def failed_print(*args, **kwargs): raise failure("FABRICATED_PRIVATE_NOTIFICATION_ERROR")
    monkeypatch.setattr(outer, "print", failed_print, raising=False)
    def sleep(seconds): calls.append(seconds); raise StopFabricatedHold
    monkeypatch.setattr(outer.time, "sleep", sleep)
    with pytest.raises(StopFabricatedHold): outer._retain_failed_process()
    assert calls == [30] and outer._RETENTION_ANNOUNCED == {"announced"}


def test_summary_failure_keeps_required_private_hold(monkeypatch):
    class StopFabricatedHold(BaseException): pass
    calls = []
    monkeypatch.setattr(outer, "_requires_process_hold", lambda: True)
    def failed_summary(): raise RuntimeError("FABRICATED_PRIVATE_SUMMARY_ERROR")
    monkeypatch.setattr(outer, "_retention_summary", failed_summary)
    def sleep(seconds): calls.append(seconds); raise StopFabricatedHold
    monkeypatch.setattr(outer.time, "sleep", sleep)
    with pytest.raises(StopFabricatedHold): outer._retain_failed_process()
    assert calls == [30] and outer._RETENTION_ANNOUNCED == {"announced"}


@pytest.mark.parametrize("route", ["CLI", "round", "lease"])
def test_unresolved_prior_run_gate_precedes_every_source_dispatch_route(monkeypatch, tmp_path, route):
    monkeypatch.setattr(outer, "registered", lambda: None)  # SOFTWARE-ONLY registration and physical-root seams.
    monkeypatch.setattr(outer, "_require_lane_root", lambda root: None)
    monkeypatch.setattr(outer, "ROOT", tmp_path); monkeypatch.chdir(tmp_path)
    calls = []
    for module, name in ((outer.lane, "LaneGuard"), (outer, "_archive_binding"),
            (outer, "load_registered_closed_archive"), (outer.storage, "prepare_registered_volume"),
            (outer.controls, "prepare_owned_count_claim"), (outer.transport, "read_named_keychain")):
        monkeypatch.setattr(module, name, lambda *a, **k: calls.append("FORBIDDEN_SOURCE_OR_IO"))
    with pytest.raises(outer.source_scope.CountSourceAuthorityRefusal, match="count_source_prior_run_unresolved"):
        if route == "CLI":
            outer._run_cli(outer.argparse.Namespace(command="run_registered", runtime_head="c" * 40,
                actual_remote="b" * 40))
        elif route == "round":
            outer.run_registered(tmp_path, runtime_head="c" * 40, actual_remote="b" * 40,
                complete_code_manifest={}, archive_code_manifest={})
        else:
            with outer._prepare_registered_source_lease(object(), object(), root=tmp_path,
                    runtime_head="c" * 40, actual_remote="b" * 40, complete_code_manifest={}):
                pytest.fail("unresolved prior operation yielded source lease")
    assert calls == []


def _fabricated_blocked_hold(h, monkeypatch):
    h.block_negative = True
    fail_after_first_genuine_observation(h, monkeypatch)
    monkeypatch.setattr(outer, "_retain_failed_process", lambda: (_ for _ in ()).throw(HoldingTestSentinel()))
    with pytest.raises(HoldingTestSentinel): h.run()
    return outer._PRESERVATION_HOLD[h.op]


def test_prehold_diagnostics_classify_original_without_private_text_or_failed_guard(fabricated_outer_run, monkeypatch):
    h = fabricated_outer_run
    held = _fabricated_blocked_hold(h, monkeypatch)
    # A later cleanup error cannot replace the very first capture error.
    outer._preserve_failed_chunk(h.op, h.volume, ValueError("LATER_PRIVATE_ERROR"))
    detail = outer._hold_diagnostics(h.op)
    assert outer._PRESERVATION_HOLD[h.op][4] is held[4]
    assert detail["original_failure"] == {"availability": "available", "fixed_diagnostic": {
        "category": "unknown_local_error", "errno_name": None, "contract_code": None}}
    assert detail["accounting"]["availability"] == "unavailable"  # Toy policy is not the actual frozen baseline.
    assert all(value is None for name, value in detail["accounting"].items()
        if name not in {"availability", "actual_START_or_HTTP_observation"})
    text = canonical_json(detail)
    assert "PRIVATE_EXCEPTION_SENTINEL" not in text and "LATER_PRIVATE_ERROR" not in text
    assert h.failed_source_checks == 0 and len(h.key_calls) == len(h.wire_calls) == 1
    assert h.op in transport._FAILED and outer._requires_process_hold()


def test_prehold_pure_accounting_authenticates_full_original_reservations(fabricated_outer_run, monkeypatch):
    h = fabricated_outer_run; _fabricated_blocked_hold(h, monkeypatch)
    # Explicit TOY-profile seam: genuine pure budget/journal/ticket identities remain required.
    profile = tuple(getattr(outer.research_budget, name) for name in ("PRIOR_STARTS", "PRIOR_CHARGED_BYTES",
        "MAXIMUM_CUMULATIVE_STARTS", "MAXIMUM_CUMULATIVE_BYTES", "MAXIMUM_RESPONSE_BYTES"))
    monkeypatch.setattr(outer, "_HOLD_BASELINE", profile)
    before = h.budget._state
    detail = outer._hold_accounting(h.op)
    assert detail["availability"] == "authenticated_original_pure_journal"
    assert detail["new_START_reservations"] == len(before[1]) == 2
    assert detail["cumulative_START_reservations_upper_bound"] == profile[0] + 2
    assert detail["outstanding_full_page_bytes"] == 2 * profile[4]
    assert detail["cumulative_charged_plus_reserved_bytes"] == profile[1] + 2 * profile[4]
    assert detail["actual_START_or_HTTP_observation"] is False
    assert h.budget._state is before and h.failed_source_checks == 0
    assert outer.accounting.settled_chunk_accounting(h.budget)[3] == ()
    assert outer._requires_process_hold() and outer._TERMINALS == {}
    ticket = before[1][0]; original = outer.accounting._TICKETS[ticket]
    outer.accounting._TICKETS[ticket] = tuple(list(original))
    corrupted = outer._hold_accounting(h.op)
    assert corrupted["availability"] == "unavailable" and corrupted["new_START_reservations"] is None
    assert corrupted["outstanding_full_page_bytes"] is None


def test_prehold_projection_retains_distinct_permanent_negative_floor(monkeypatch):
    from test_short_interest_count_durable_budget import support
    ledger, exposed, plan = support.genuine_exposure_plan(monkeypatch)
    monkeypatch.setattr(outer.accounting, "_EXPECTED_SOURCE_PROFILE", outer.accounting._source_profile())
    budget = outer.accounting.open_durable_count_budget(plan)
    budget.reserve_start_slot(plan.chunk_positions(1)[0])
    # Explicit operation-authentication seam only: the plan, original budget,
    # ticket and append-issued journal are genuine pure fabricated factories.
    operation = object(); op = [None] * 14
    op[0], op[1], op[2], op[3], op[4] = operation, budget, plan, budget._anchor[3], 1
    monkeypatch.setattr(outer, "_failed_original_state", lambda value: (tuple(op), None))
    profile = plan.budget_profile()
    monkeypatch.setattr(outer, "_HOLD_BASELINE", (profile["known_baseline_START_debits"],
        profile["known_baseline_charged_bytes"], profile["maximum_cumulative_STARTs"],
        profile["maximum_cumulative_bytes"], profile["maximum_response_bytes"]))
    before = budget._state
    outer.accounting._FAILED.add(budget)
    report = outer._hold_accounting(operation)
    assert report["availability"] == "authenticated_original_pure_journal"
    assert report["permanent_unknown_START_upper_debits"] == 8
    assert report["permanent_unknown_byte_debits"] == 16777216
    assert report["cumulative_START_reservations_upper_bound"] == profile["initial_START_upper_bound"] + 1
    assert report["cumulative_charged_plus_reserved_bytes"] == profile["initial_byte_upper_bound"] + 2097152
    assert report["actual_START_or_HTTP_observation"] is False and budget._state is before


def test_prehold_negative_codes_require_original_registry_identity_and_literal_catalogue(fabricated_outer_run, monkeypatch):
    h = fabricated_outer_run; _fabricated_blocked_hold(h, monkeypatch)
    from scripts import short_interest_count_negative_custody as real_negative
    monkeypatch.setattr(outer, "negative", real_negative)
    # Explicit fabricated private-registry issuer seam; no native/file/source callback is invoked.
    lease = object.__new__(real_negative.OriginalPreservationLease)
    op = transport._OPERATIONS[h.op][0]
    anchor = (lease, h.op, op, h.volume, None, None, None, None, None, None, outer._thread.RLock())
    lease._anchor = lease._identity = anchor
    fixed = {"category": "local_contract_refusal", "contract_code": "negative_source_catalogue_changed", "errno_name": None}
    state = (), (), (fixed,)
    monkeypatch.setattr(real_negative, "_LEASES", {lease: anchor})
    monkeypatch.setattr(real_negative, "_STATES", {lease: state})
    monkeypatch.setattr(real_negative, "_STATE_PINS", {lease: state})
    outer._PRESERVATION_LEASES[h.op] = lease, op, h.volume, object()
    detail = outer._hold_diagnostics(h.op)["preservation_failures"]
    assert detail["availability"] == "available" and detail["negative_registry_authenticated"] is True
    assert detail["fixed_diagnostics"] == [fixed]
    real_negative._STATES[lease] = tuple(list(state))
    detail = outer._hold_diagnostics(h.op)["preservation_failures"]
    assert detail["availability"] == "available_partial" and detail["negative_registry_authenticated"] is False
    assert detail["fixed_diagnostics"] == []
    real_negative._STATES[lease] = state
    state[2][0]["contract_code"] = "PRIVATE_UNREGISTERED_PATH_TOKEN"
    detail = outer._hold_diagnostics(h.op)
    assert detail["preservation_failures"]["negative_registry_authenticated"] is False
    assert "PRIVATE_UNREGISTERED_PATH_TOKEN" not in canonical_json(detail)


@pytest.mark.parametrize("value", [
    {"category": "PRIVATE", "errno_name": None, "contract_code": None},
    {"category": "local_os_error", "errno_name": "PRIVATE", "contract_code": None},
    {"category": "local_contract_refusal", "errno_name": None, "contract_code": "PRIVATE"},
    {"category": "unknown_local_error", "errno_name": None, "contract_code": None, "private": "PRIVATE"},
])
def test_hold_projection_refuses_dynamic_fields_instead_of_serializing_them(value):
    with pytest.raises(outer.DurableCountCaptureRefusal): outer._fixed_hold_diagnostic(value)


def test_preservation_failure_diagnostics_are_bounded_and_original_failures_are_recorded(fabricated_outer_run, monkeypatch):
    h = fabricated_outer_run
    h.fail_final = True
    original = h.negative.finalize_failed_chunk
    def failed_final(lease):
        original(lease)
        raise outer.DurableCountCaptureRefusal("REFUSED: durable_capture_preservation_changed")
    h.negative.finalize_failed_chunk = failed_final
    fail_after_first_genuine_observation(h, monkeypatch)
    monkeypatch.setattr(outer, "_retain_failed_process", lambda: (_ for _ in ()).throw(HoldingTestSentinel()))
    with pytest.raises(HoldingTestSentinel): h.run()
    observed = outer._PRESERVATION_FAILURES[h.op]
    assert len(observed) == 1 and dict(observed[0])["contract_code"] == "durable_capture_preservation_changed"
    for code in sorted(outer._CODES):
        outer._remember_preservation_failure(h.op, outer.DurableCountCaptureRefusal("REFUSED: " + code))
    assert len(outer._PRESERVATION_FAILURES[h.op]) == 16
    assert outer._PRESERVATION_FAILURES[h.op] is outer._PRESERVATION_FAILURE_ORIGINS[h.op]
    assert h.op in transport._FAILED and outer._requires_process_hold() and h.final_calls == [True]


def test_pure_contribution_history_never_reopens_expired_reader_and_partial_plan_cannot_form_union(fabricated_outer_run, monkeypatch):
    h = fabricated_outer_run; h.run(); h.tick += 4000
    def expired(*args): raise AssertionError("EXPIRED_SOURCE_READER_MUST_NOT_BE_CALLED")
    monkeypatch.setattr(outer.reader, "closed_count_chunk_accounting", expired)
    monkeypatch.setattr(outer, "terminal_chunk_binding", expired)
    contributions = outer._original_settled_contributions(h.budget)
    assert len(contributions) == 1 < len(h.plan._parts[3])
    report = contributions[0].public_summary()
    assert report["authority"]["ready_for_backtest"] is False and report["authority"]["source_admitted"] is False
    with pytest.raises(outer.transport_union.CountTransportUnionRefusal, match="transport_union_incomplete"):
        outer.transport_union.seal_count_transport_union(h.plan._parts[1], h.plan, contributions, h.budget)


def test_operator_failure_preserves_prior_original_contribution_and_pure_journal(fabricated_outer_run, monkeypatch):
    h = fabricated_outer_run; h.run()
    before = outer.accounting.settled_chunk_accounting(h.budget)
    original = outer._original_settled_contributions(h.budget)
    transport._latch(h.op)
    with pytest.raises(outer.accounting.DurableCountBudgetRefusal): h.budget.public_summary()
    assert outer.accounting.settled_chunk_accounting(h.budget) is before
    assert outer._original_settled_contributions(h.budget) is original
    assert original[0].public_summary()["authority"]["source_admitted"] is False


@pytest.mark.parametrize("stage", ["claim", "START"])
def test_zero_observation_failure_requires_original_final_negative_marker_before_exit(fabricated_outer_run, monkeypatch, stage):
    h = fabricated_outer_run
    if stage == "claim":
        @contextmanager
        def refuse(*args, **kwargs):
            raise RuntimeError("FABRICATED_CLAIM_PARTIAL_PUBLICATION")
            yield
        h.controls.prepare_owned_count_claim = refuse
    else:
        def refuse(*args): raise RuntimeError("FABRICATED_START_PARTIAL_PUBLICATION")
        monkeypatch.setattr(outer, "_publish_attempt", refuse)
    with pytest.raises(RuntimeError): h.run()
    assert h.wire_calls == h.key_calls == [] and h.preservation_calls == []
    assert h.final_marker and h.final_calls == [True]
    assert h.events.index("negative-final-preservation-marker-only") < h.events.index("original-volume-exits")
    report = outer._negative_summaries()[0]
    assert report["final_negative_manifest_issued"] is True and report["source_or_process_closure_claimed"] is False
    assert not outer._requires_process_hold()


def test_failed_final_negative_marker_can_never_be_retried_or_allow_exit_two(fabricated_outer_run, monkeypatch):
    h = fabricated_outer_run; h.fail_final = True; fail_after_first_genuine_observation(h, monkeypatch)
    holds = []
    def hold(): holds.append((h.volume_closed, h.source_closed)); raise HoldingTestSentinel()
    monkeypatch.setattr(outer, "_retain_failed_process", hold)
    with pytest.raises(HoldingTestSentinel): h.run()
    assert holds[0] == (False, False) and h.final_calls == [True] and not h.final_marker
    assert outer._requires_process_hold() and h.preservation.fd_open and outer._TERMINALS == {}


def test_negative_report_uses_original_live_profile_after_authority_function_changes(fabricated_outer_run, monkeypatch):
    h = fabricated_outer_run
    original_publish = outer._publish_attempt
    def publish(*args):
        observed = original_publish(*args)
        h.negative.authority = lambda: (_ for _ in ()).throw(AssertionError("CHANGED_AUTHORITY_MUST_NOT_RUN"))
        raise RuntimeError("FABRICATED_LATE_QUALIFICATION_FAILURE")
    monkeypatch.setattr(outer, "_publish_attempt", publish)
    with pytest.raises(RuntimeError, match="FABRICATED_LATE_QUALIFICATION_FAILURE"): h.run()
    assert h.final_marker and not outer._requires_process_hold()
    assert outer._negative_summaries()[0]["authority"]["source_admitted"] is False


def test_drain_revisits_original_result_after_inflight_pop_before_observation_mint(fabricated_outer_run, monkeypatch):
    h = fabricated_outer_run
    h.preservation = h.negative.prepare_original_preservation_lease(h.op, h.volume)
    outer._PRESERVATION_LEASES[h.op] = h.preservation, transport.operation_binding(h.op), h.volume, object()
    outer._PRESERVATION_PROFILES[h.op] = tuple(h.negative.authority().items())
    ticket = h.tickets[0]; h.op.authorize_start_batch((ticket,))
    gap, release = threading.Event(), threading.Event(); original_clock = transport._clock
    def delayed_clock():
        gap.set(); assert release.wait(timeout=5); return original_clock()
    monkeypatch.setattr(transport, "_clock", delayed_clock)
    with ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(h.op.dispatch, ticket, h.claim, h.starts[ticket]); assert gap.wait(timeout=5)
        assert not transport._OPERATIONS[h.op][1][2] and transport._OPERATIONS[h.op][1][3] == ()
        timer = threading.Timer(.1, release.set); timer.start()
        try: report = outer._preserve_failed_chunk(h.op, h.volume, RuntimeError("FABRICATED_LOCAL_FAILURE_DURING_MINT_GAP"))
        finally: release.set(); timer.join(timeout=5)
        returned = future.result(timeout=5)
    assert type(returned) is transport.UnqualifiedHttpObservation
    assert report["pending_already_started_attempts"] == 0 and report["requires_process_hold"] is False
    assert h.preserved == [returned] and h.final_calls == [True] and h.preservation.fd_open


@pytest.fixture
def batched_filesystem_io(operation, monkeypatch):
    """Real fresh dirs/OwnedOutput FDs and original operator/ticket factories.

    Main/source/native/control sealing/wire are explicitly fabricated. No
    provider, source artifact, image or native flag operation is exercised.
    """
    h = operation; h.owner = threading.get_ident(); h.events, h.created = [], []; h.refresh_calls.clear()
    h.base = h.coordinator.source_lease_binding(h.lease)[11]
    h.base.mkdir(parents=True, mode=0o700)
    for name in ("starts", "received", "responses"): (h.base / name).mkdir(mode=0o700)
    outer._DIRECTORIES[h.op] = tuple((path, outer._directory_stamp(path.lstat()))
        for path in (h.base, h.base / "starts", h.base / "received", h.base / "responses"))
    monkeypatch.setattr(outer, "source_lease_binding", h.coordinator.source_lease_binding)
    monkeypatch.setattr(outer, "_source_boundary", lambda lease: h.coordinator.source_lease_live_binding(lease))
    monkeypatch.setattr(transport, "_control_volume_binding", lambda *a, **k: None)  # Explicit fake live volume.
    for ticket in h.tickets: transport._START_PERMISSIONS.pop(ticket, None)
    transport._REMOTE_BATCHES[h.op] = ()
    original_reserve = type(h.budget).reserve_start_slot
    preissued = {outer.accounting.ticket_binding(ticket)[5]: ticket for ticket in h.tickets}
    def reserve(self, position):
        assert threading.get_ident() == h.owner
        h.events.append(("reserve", position, threading.get_ident()))
        if position in preissued: return preissued.pop(position)
        return original_reserve(self, position)
    monkeypatch.setattr(type(h.budget), "reserve_start_slot", reserve)
    def new_directory(operation, path):
        assert operation is h.op and threading.get_ident() == h.owner
        h.events.append(("mkdir", path, threading.get_ident())); h.created.append(path)
        path.mkdir(mode=0o700)
        outer._DIRECTORIES[h.op] = (*outer._DIRECTORIES[h.op], (path, outer._directory_stamp(path.lstat())))
        return path
    monkeypatch.setattr(outer, "_new_directory", new_directory)
    @contextmanager
    def start(owned, operation, ticket, claim, *, boundary):
        assert operation is h.op and claim is h.claim and threading.get_ident() != h.owner
        boundary(); h.events.append(("START", ticket, threading.get_ident()))
        if ticket not in h.starts:
            bound = outer.accounting.ticket_binding(ticket); cap = type(next(iter(h.starts.values())))()
            h.start_bindings[cap] = (cap, h.op, ticket, h.claim, hash_payload([bound[9], "START"]),
                bound[8], transport.operation_binding(h.op)[5], h.claims[h.claim][6],
                "2026-10-27T00:00:00Z", None, None, object())
            h.starts[ticket] = cap
        yield h.starts[ticket]
    @contextmanager
    def received(owned, operation, observed, *, boundary):
        boundary(); bound = transport.http_observation_binding(observed)
        h.events.append(("received", bound[2], threading.get_ident()))
        cap = h.controls.CountReceived()
        h.received[cap] = cap, h.op, bound[2], observed, h.claim, bound[4], hash_payload([bound[14], "received"]), None, None, bound[12], bound[7], object()
        yield cap
    @contextmanager
    def response(owned, *, ticket, observation, boundary):
        boundary(); observed = transport.http_observation_binding(observation)
        h.events.append(("pair", ticket, threading.get_ident()))
        cap = h.responses.CountResponseCustody()
        h.response_bindings[cap] = (cap, h.op, ticket, observation, h.claim, observed[4],
            hash_bytes(observed[10]), len(observed[10]), "9" * 64, None, None, object(), object())
        yield cap
    h.controls.prepare_owned_count_start = start; h.controls.prepare_owned_count_received = received
    h.responses.prepare_owned_count_response = response
    monkeypatch.setattr(outer, "controls", h.controls); monkeypatch.setattr(outer, "responses", h.responses)
    h.schedule = lambda: outer._schedule_chunk_attempts(h.op, h.budget, h.claim)
    return h


def test_exact_remote_roster_precedes_original_worker_STARTs_and_Main_owns_budget_dirs(batched_filesystem_io, monkeypatch):
    h = batched_filesystem_io; entered = threading.Barrier(len(h.tickets)); original_open = h.opener.open
    def open_wire(*args, **kwargs):
        h.events.append(("wire-enter", threading.get_ident())); entered.wait(timeout=5)
        return original_open(*args, **kwargs)
    monkeypatch.setattr(h.opener, "open", open_wire)
    h.schedule()
    assert h.refresh_calls == [h.tickets]
    assert len(h.response_bindings) == len(h.received) == len(h.tickets)
    assert all(row[-1] == h.owner for row in h.events if row[0] in ("reserve", "mkdir"))
    assert all(row[-1] != h.owner for row in h.events if row[0] in ("START", "received", "pair"))
    first_START = next(index for index, row in enumerate(h.events) if row[0] == "START")
    assert sum(row[0] == "reserve" for row in h.events[:first_START]) == len(h.tickets)
    assert sum(row[0] == "mkdir" for row in h.events[:first_START]) == 2 * len(h.tickets)
    first_pair = next(index for index, row in enumerate(h.events) if row[0] == "pair")
    assert sum(row[0] == "received" for row in h.events[:first_pair]) == len(h.tickets)
    assert not outer._WORKER_RETAINED


def test_concurrent_original_OwnedOutput_directories_have_private_worker_FDs(batched_filesystem_io, monkeypatch):
    h = batched_filesystem_io; barrier = threading.Barrier(len(h.tickets)); live = []
    original_start = h.controls.prepare_owned_count_start
    @contextmanager
    def start(owned, *args, **kwargs):
        with original_start(owned, *args, **kwargs) as cap:
            fd = owned._anchor[2]; info = os.fstat(fd)
            live.append((fd, info.st_dev, info.st_ino)); barrier.wait(timeout=5)
            yield cap
    monkeypatch.setattr(h.controls, "prepare_owned_count_start", start)
    h.schedule()
    assert len(live) == len({row[0] for row in live}) == len({row[1:] for row in live}) == len(h.tickets)


def test_missing_original_remote_permission_has_no_worker_inode_or_wire(batched_filesystem_io):
    h = batched_filesystem_io
    with pytest.raises(transport.CountTransportRefusal, match="START_permission_required"):
        outer._prepare_attempt_slot(h.op, h.tickets[0], h.claim)
    assert h.created == [] and h.key_calls == h.wire_calls == []


def test_original_worker_slot_cannot_be_cloned_or_replayed(batched_filesystem_io):
    h = batched_filesystem_io; h.op.authorize_start_batch((h.tickets[0],))
    slot = outer._prepare_attempt_slot(h.op, h.tickets[0], h.claim)
    with pytest.raises(outer.DurableCountCaptureRefusal): outer._attempt_slot(tuple(list(slot)))
    observed, = outer._run_worker_stage(h.op, (slot,), outer._receive_worker)
    assert type(observed) is transport.HttpObservation
    with pytest.raises(outer.DurableCountCaptureRefusal): outer._receive_worker(slot)
    assert len(h.wire_calls) == len(h.key_calls) == 1


def test_worker_control_failure_joins_all_accepted_wire_and_retains_original_bytes(batched_filesystem_io, monkeypatch):
    h = batched_filesystem_io; entered = threading.Barrier(len(h.tickets)); original_open = h.opener.open
    def open_wire(*args, **kwargs): entered.wait(timeout=5); return original_open(*args, **kwargs)
    monkeypatch.setattr(h.opener, "open", open_wire)
    original_received = h.controls.prepare_owned_count_received
    @contextmanager
    def received(owned, operation, observed, **kwargs):
        if transport.http_observation_binding(observed)[2] is h.tickets[0]:
            raise RuntimeError("FABRICATED_RECEIPT_FAILURE")
        with original_received(owned, operation, observed, **kwargs) as cap: yield cap
    monkeypatch.setattr(h.controls, "prepare_owned_count_received", received)
    with pytest.raises((RuntimeError, transport.CountTransportRefusal)): h.schedule()
    assert h.op in transport._FAILED and len(transport._OPERATIONS[h.op][1][1]) == 2
    for original in tuple(transport._OBSERVATIONS.values()):
        if original[1] is h.op: transport.downgrade_http_observation_for_preservation(original[0])
    rows = [transport.drained_http_observation_binding(cap) for cap in transport._DRAINED
        if transport._DRAINED[cap][1] is h.op]
    assert {id(row[2]) for row in rows} == {id(ticket) for ticket in h.tickets}
    assert all(row[10] == h.raw for row in rows)
    assert all(future.done() for future in outer._WORKER_RETAINED[h.op][1])
    assert not any(path.parent == h.base / "responses" for path in h.created)
    assert len(h.key_calls) == len(h.wire_calls) == 2 and not outer._TERMINALS


def test_OPEN_retry_waits_original_backoff_and_never_creates_empty_response_dir(batched_filesystem_io, monkeypatch):
    h = batched_filesystem_io; original_open = h.opener.open; lock = threading.Lock(); count = [0]; sleeps = []
    def open_wire(*args, **kwargs):
        with lock: count[0] += 1; number = count[0]
        if number == 1:
            raise transport.wire.RecoveryTransportFailure("network_failure", phase="open", failure_class="timeout", retryable=True)
        return original_open(*args, **kwargs)
    def wait(seconds): sleeps.append(seconds); h.tick += seconds
    monkeypatch.setattr(h.opener, "open", open_wire); monkeypatch.setattr(outer.time, "sleep", wait)
    h.schedule()
    original = transport._OPERATIONS[h.op][1]
    observed = [transport.http_observation_binding(obs) for obs in original[3]]
    negative = next(row for row in observed if row[9] is None)
    failed_ordinal = outer.accounting.ticket_binding(negative[2])[4]
    assert h.base / "responses" / f"{failed_ordinal:06d}" not in h.created
    assert len([path for path in h.created if path.parent == h.base / "responses"]) == len(h.tickets)
    assert len(h.refresh_calls) == 2 and h.refresh_calls[0] == h.tickets and len(h.refresh_calls[1]) == 1
    assert sleeps == [2] and len(original[1]) == len(observed) == 3
    assert h.budget.public_summary()["new_START_reservations"] == 3


def test_stage_runs_eight_independent_workers_and_rejects_ninth_before_submit(operation, monkeypatch):
    h = operation; entered = threading.Barrier(8); finished = []
    def worker(slot): entered.wait(timeout=5); finished.append(slot); return slot
    monkeypatch.setattr(outer, "_receive_worker", worker)
    assert outer._run_worker_stage(h.op, tuple(range(8)), worker) == tuple(range(8))
    assert sorted(finished) == list(range(8))
    with pytest.raises(outer.DurableCountCaptureRefusal): outer._run_worker_stage(h.op, tuple(range(9)), worker)
    assert len(finished) == 8


def test_stage_joins_other_accepted_worker_after_first_error_and_blocks_followup(operation, monkeypatch):
    h = operation; entered, release = threading.Barrier(3), threading.Event(); exited = []
    def worker(slot):
        entered.wait(timeout=5)
        if slot == 0:
            transport._latch(h.op); release.set(); raise RuntimeError("FABRICATED_STAGE_FAILURE")
        assert release.wait(timeout=5); exited.append(slot); return slot
    monkeypatch.setattr(outer, "_receive_worker", worker)
    with ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(outer._run_worker_stage, h.op, (0, 1), worker)
        entered.wait(timeout=5)
        with pytest.raises(RuntimeError, match="FABRICATED_STAGE_FAILURE"): future.result(timeout=5)
    assert exited == [1] and h.op in transport._FAILED
    assert all(item.done() for item in outer._WORKER_RETAINED[h.op][1])
    with pytest.raises(outer.accounting.DurableCountBudgetRefusal): h.budget.reserve_start_slot(h.plan.chunk_positions(1)[0])


def test_outer_batched_failure_drains_both_wire_outcomes_before_negative_marker_and_teardown(fabricated_outer_run, monkeypatch):
    h = fabricated_outer_run; monkeypatch.setattr(outer, "_batch_width", lambda: 2)
    entered, release = threading.Barrier(2), threading.Event(); local = threading.local()
    original_open = h.opener.open
    def opened(*args, **kwargs):
        entered.wait(timeout=5)
        if local.ticket is h.tickets[1]: assert release.wait(timeout=5)
        return original_open(*args, **kwargs)
    monkeypatch.setattr(h.opener, "open", opened)
    def publish(operation, ticket, claim):
        local.ticket = ticket
        observed = operation.dispatch(ticket, claim, h.starts[ticket])
        h.events.append("accepted-wire-outcome-" + str(h.tickets.index(ticket)))
        if ticket is h.tickets[0]: raise RuntimeError("FABRICATED_BATCHED_LOCAL_FAILURE")
        return observed  # Original dispatcher returns a distinct unqualified opaque result after the latch.
    monkeypatch.setattr(outer, "_publish_attempt", publish)
    def release_after_latch():
        for unused in range(500):
            if h.op in transport._FAILED: release.set(); return
            release.wait(.01)
        release.set()
    releaser = threading.Thread(target=release_after_latch); releaser.start()
    try:
        with pytest.raises(RuntimeError, match="FABRICATED_BATCHED_LOCAL_FAILURE"): h.run()
    finally: release.set(); releaser.join(timeout=5)
    assert len(h.preserved) == len(h.wire_calls) == len(h.key_calls) == 2
    assert all(transport.drained_http_observation_binding(value)[10] == h.raw for value in h.preserved)
    marker = h.events.index("negative-final-preservation-marker-only")
    assert all(h.events.index("accepted-wire-outcome-" + str(number)) < marker for number in range(2))
    assert marker < h.events.index("original-volume-exits") < h.events.index("original-source-code-exits")
    assert h.final_marker and h.preservation.fd_open and not outer._requires_process_hold()
    assert h.failed_source_checks == 0 and outer._TERMINALS == {}
    assert outer.accounting.settled_chunk_accounting(h.budget)[3] == ()



def test_current_Main_preflight_new_bindings_preserve_every_legacy_policy_and_dispatch_hold():
    assert hash_payload(outer.conservative_preflight_policy()) == "4edb2b0f6e04c3d2c99d43c84494dbe5c2c9039bd9d522ea8184272f9edf1829"
    assert hash_payload(outer.closed_conservative_preflight_policy()) == "18994544eb253291b7b273a87f421139b4f1cf9af478caba293062ab6b9f8189"
    assert hash_payload(outer.protocol()) == "0eb57c3e1b7461df5e111709373215b51e913ebafd617da351d199df0b3c1815"
    profile = outer.CURRENT_MAIN_V2
    outer._closed_preflight_registered(profile)
    assert outer.conservative_preflight_policy(profile)["Main_binding"]["creator_head"] == outer.CURRENT_MAIN_CREATOR
    assert outer.closed_conservative_preflight_policy(profile)["maximum_seconds"] == 300
    assert hash_payload(outer.conservative_preflight_policy(profile)) == outer.CURRENT_CONSERVATIVE_PREFLIGHT_SHA256
    assert hash_payload(outer.closed_conservative_preflight_policy(profile)) == outer.CURRENT_CLOSED_CONSERVATIVE_PREFLIGHT_SHA256
    with pytest.raises(outer.source_scope.CountSourceAuthorityRefusal, match="prior_run_unresolved"):
        outer.source_scope.require_dispatch_allowed()


@pytest.mark.parametrize("conservative_preflight", [outer.CURRENT_MAIN_V2], indirect=True)
def test_current_Main_preflight_exact_birth_original_nine_basis_and_closed_finite_lineage(closed_conservative_preflight):
    h = closed_conservative_preflight
    with h.context() as candidate:
        record = outer.conservative_count_preflight_binding(candidate)
        assert outer._preflight_birth(record) is outer.CURRENT_MAIN_V2
        assert outer.native_main.p._profile_of(record[5]) is outer.native_main.p.LOCAL_MAIN_CURRENT_V2
        assert len(record) == 16 and len(record[4]) == len(record[4][4]._parts) == 9
        live = candidate.public_summary()
        assert live["Main_profile"] == "current-main-v2" and live["Main_creator_head"] == outer.CURRENT_MAIN_CREATOR
        assert live["Main_anchor_sha256"] == outer.CURRENT_MAIN_ANCHOR_SHA256
    observation = outer.freeze_closed_conservative_count_observation(candidate)
    report = observation.public_summary(); h.tick += 3601; h.expired = True
    assert observation.public_summary() == report
    assert report["Main_receipt_sha256"] == outer.CURRENT_MAIN_RECEIPT
    assert report["Main_projection_sha256"] == outer.CURRENT_MAIN_PROJECTION
    assert report["schema"] == "si-closed-conservative-count-preflight-observation-v2"
    assert report["authority"] == outer.closed_conservative_preflight_authority()
    assert not h.forbidden and not outer._LEASES


@pytest.mark.parametrize("conservative_preflight", [outer.CURRENT_MAIN_V2], indirect=True)
@pytest.mark.parametrize("mutation", ["creator", "receipt", "projection", "anchor_raw"])
def test_current_Main_preflight_rejects_wrong_actual_public_lineage_before_yield(conservative_preflight, mutation):
    h = conservative_preflight; h.Main_mutation = mutation
    with pytest.raises(outer.DurableCountCaptureRefusal, match="Main_changed"):
        with h.context(): pytest.fail("wrong Main epoch lineage admitted")
    assert not outer._PREFLIGHT_TERMINALS and not outer._CLOSED_PREFLIGHTS and not h.forbidden
    with pytest.raises(outer.DurableCountCaptureRefusal, match="attempt_spent"):
        with h.context(): pytest.fail("failed epoch was retried")


@pytest.mark.parametrize("conservative_preflight", [outer.CURRENT_MAIN_V2], indirect=True)
def test_current_Main_preflight_selector_cannot_be_relabelled_or_restored(conservative_preflight):
    h = conservative_preflight
    with pytest.raises(outer.DurableCountCaptureRefusal):
        with h.context() as candidate:
            record = candidate._anchor; original = outer._PREFLIGHT_PROFILES[record[14]]
            outer._PREFLIGHT_PROFILES[record[14]] = (*original[:2], outer.ORIGINAL_MAIN_V1, *original[3:])
            with pytest.raises(outer.DurableCountCaptureRefusal, match="binding_changed"): candidate.public_summary()
            outer._PREFLIGHT_PROFILES[record[14]] = original
            with pytest.raises(outer.DurableCountCaptureRefusal, match="preflight_failed"): candidate.public_summary()
    assert not outer._PREFLIGHT_TERMINALS and not outer._LEASES


@pytest.mark.parametrize("supplied", [True, {}, "current-main-v2", object.__new__(outer._PreflightMainProfile)])
def test_current_Main_selector_is_opaque_and_not_a_permission_flag(conservative_preflight, supplied):
    h = conservative_preflight
    with pytest.raises(outer.DurableCountCaptureRefusal, match="binding_changed"):
        with h.context(main_profile=supplied): pytest.fail("caller label selected a source epoch")
    assert "Main_open" not in h.events and not h.forbidden


_PREPARING_TOY_BIRTHS = 0


def make_preparing_context(monkeypatch, *, production=False, worker_joint_seam=False, defer_basis=False, source=False):
    """Fresh RAM module births and genuine toy basis; explicit code/Git seam.

    No actual source, HeldFiles, Git, namespace or provider operation is run.
    Toy negative-floor validation is substituted BEFORE registration birth;
    a separate unmodified production-floor test rejects this small domain.
    """
    import importlib.util
    from pathlib import Path
    import sys
    global _PREPARING_TOY_BIRTHS
    _PREPARING_TOY_BIRTHS += 1; suffix = str(_PREPARING_TOY_BIRTHS)
    root = Path(__file__).resolve().parents[1]
    def load(name,relative,before=None):
        spec = importlib.util.spec_from_file_location(name,root/relative); module=importlib.util.module_from_spec(spec)
        monkeypatch.setitem(sys.modules,name,module); body=(root/relative).read_text()
        if before is not None: body=before(body,module)
        exec(compile(body,str(root/relative),"exec"),module.__dict__);return module
    t=load("_preparing_transport_toy_"+suffix,"scripts/short_interest_count_durable_transport.py")
    def before(body,module):
        def toy_floor(plan):
            assert type(plan) is outer.research_budget.CountRecoveryPlan and len(plan._parts)==9
            assert plan.negative_exposure() is plan._parts[8]
            assert plan.budget_profile()["permanent_unknown_START_upper_debits"]==8
            assert plan.budget_profile()["permanent_unknown_byte_debits"]==16777216
            assert plan.chunk_extra_limit(1)==8
        module._TOY_PREPARATION_FLOOR=toy_floor
        body=body.replace("_PREPARING_CONTEXT_CODE = prepare_conservative_count_session.__wrapped__.__code__",
            "_preparing_floor = _TOY_PREPARATION_FLOOR\n_PREPARING_CONTEXT_CODE = prepare_conservative_count_session.__wrapped__.__code__")
        if production:body=body.replace("_PRODUCTION_PREPARING_CONTEXT_CODE = prepare_production_count_session.__wrapped__.__code__",
            "_production_preparing_floor = _TOY_PREPARATION_FLOOR\n_PRODUCTION_PREPARING_CONTEXT_CODE = prepare_production_count_session.__wrapped__.__code__")
        if source:
            body=body.replace("_SOURCE_PRODUCTION_PREPARING_CONTEXT_CODE = prepare_source_production_count_session.__wrapped__.__code__",
                "_source_production_preparing_floor = _TOY_PREPARATION_FLOOR\n_SOURCE_PRODUCTION_PREPARING_CONTEXT_CODE = prepare_source_production_count_session.__wrapped__.__code__")
        if production:
            module._TOY_PRODUCTION_PATHS=lambda:("fictional-preparing-code.py",)
            body=body.replace('def _production_worker_context_factory():','production_stage_a_code_paths=_TOY_PRODUCTION_PATHS\n\ndef _production_worker_context_factory():')
        if worker_joint_seam:
            module._TOY_JOINT_CHECK=lambda:None
            body=body.replace('def _production_worker_context_factory():','production_stage_a_registered=_TOY_JOINT_CHECK\n\ndef _production_worker_context_factory():')
        return body
    q=load("_preparing_outer_toy_"+suffix,"scripts/capture_short_interest_durable_counts.py",before)
    monkeypatch.setattr(q,"transport",t);monkeypatch.setattr(t,"_coordinator",lambda:q)
    monkeypatch.setattr(sys.modules[__name__],"outer",q)
    h=conservative_archive.__wrapped__(monkeypatch);h.outer=q;h.transport=t;h.tick=100.;h.fail_guard=h.fail_code_exit=h.fail_audit=False
    h.root=q.ROOT;h.basis=None if defer_basis else q.freeze_conservative_recovery_from_archive(h.token)
    h.plan=None if defer_basis else q._conservative_archive_binding(h.token,h.basis)[4];h.events=[];h.forbidden=[]
    name="fictional-preparing-code.py";h.raw=b"# fictional committed code boundary\n";h.manifest={name:hash_bytes(h.raw)}
    monkeypatch.setattr(q,"conservative_preflight_code_paths",lambda:(name,))

    class Guard:
        def __init__(self,root,*,expected_head,expected_remote):
            assert root==h.root;self.root,self.head,self.remote=root,expected_head,expected_remote
        def check(self):
            h.events.append("guard")
            if h.fail_guard:raise q.DurableCountCaptureRefusal("REFUSED: durable_capture_code_changed")
        def refresh(self):self.check()
        def binding(self):return self.root,self.head,self.remote
    class Held:
        def __init__(self,paths,*,protected,boundary):
            assert paths==(h.root/name,) and protected is False;self.boundary=boundary;self.closed=False
        def __enter__(self):self.boundary();h.events.append("code_enter");return self
        def check(self):
            assert not self.closed;self.boundary()
        def read(self,path,limit):self.check();assert path==h.root/name;return h.raw
        def __exit__(self,*unused):
            self.check();self.closed=True;h.events.append("code_exit")
            if h.fail_code_exit:raise RuntimeError("FICTIONAL_LATE_CODE_CLOSE")
    def audit(root,guard,manifest,held=None):
        assert root==h.root and manifest==tuple(sorted(h.manifest.items()));guard.refresh();h.events.append("code_audit")
        if h.fail_audit:raise q.DurableCountCaptureRefusal("REFUSED: durable_capture_code_changed")
        if held is not None:assert hash_bytes(held.read(h.root/name,1024))==h.manifest[name]
    monkeypatch.setattr(q.lane,"LaneGuard",Guard);monkeypatch.setattr(q.archive_loader.count.old.cache,"HeldFiles",Held)
    monkeypatch.setattr(q,"_audit_code",audit);monkeypatch.setattr(q.time,"monotonic",lambda:h.tick)
    q.PREPARING_PROTOCOL_SHA256=hash_payload(q.preparing_policy());t.PREPARING_PROTOCOL_SHA256=hash_payload(t.preparing_policy())
    def forbidden(*args,**kwargs):h.forbidden.append(True);raise AssertionError("PREPARING cannot spend")
    for module,attribute in ((q.accounting,"open_durable_count_budget"),(t,"read_named_keychain"),
            (t.wire,"http"),(q.controls,"prepare_owned_count_claim"),(q.controls,"prepare_owned_count_start"),
            (q.source_scope,"require_dispatch_allowed"),(q.storage,"prepare_registered_volume")):
        monkeypatch.setattr(module,attribute,forbidden)
    if source:
        q.SOURCE_PRODUCTION_PREPARING_PROTOCOL_SHA256=hash_payload(q.source_production_preparing_policy())
        t.SOURCE_PRODUCTION_PREPARING_PROTOCOL_SHA256=hash_payload(t.source_production_preparing_policy())
    if production:
        q.PRODUCTION_PREPARING_PROTOCOL_SHA256=hash_payload(q.production_preparing_policy())
        t.PRODUCTION_PREPARING_PROTOCOL_SHA256=hash_payload(t.production_preparing_policy())
    h.context=lambda **kwargs:(q.prepare_source_production_count_session if source else q.prepare_production_count_session if production else q.prepare_conservative_count_session)(kwargs.pop("token",h.token),kwargs.pop("basis",h.basis),
        root=h.root,runtime_head="c"*40,actual_remote="b"*40,complete_code_manifest=kwargs.pop("manifest",h.manifest),**kwargs)
    return h


def test_preparing_registration_preserves_legacy_and_exact_finite_scope():
    outer.preparing_registered();transport.preparing_registered()
    assert hash_payload(outer.protocol())==outer.RUN_PROTOCOL_SHA256
    assert hash_payload(transport.policy())==transport.PROTOCOL_SHA256
    scope=outer.preparing_policy()
    assert scope["maximum_sessions"]==1 and scope["initial_START_upper_bound"]==14000
    assert scope["initial_byte_upper_bound"]==40229897 and scope["remaining_START_upper_bound"]==70005
    assert scope["remaining_byte_upper_bound"]==4254737399 and scope["budget"]=="not_opened_or_exposed"
    with pytest.raises(outer.source_scope.CountSourceAuthorityRefusal,match="prior_run_unresolved"):
        outer.source_scope.require_dispatch_allowed()


def test_preparing_context_original_genuine9_plan_no_budget_or_live_lease(monkeypatch):
    h=make_preparing_context(monkeypatch);q=h.outer;t=h.transport
    plans=len(q.research_budget._PLAN_MINTS)
    with h.context() as session:
        original=q.prepared_session_binding(session)
        assert original is session._anchor is session._identity and len(original)==14
        assert original[1] is h.token and original[2] is h.basis and original[3][4] is original[4] is h.plan
        assert original[3] is q.conservative.conservative_basis_binding(h.basis)
        op=t.bind_preparing_operation(session);binding=t.preparing_operation_binding(op)
        assert type(op) is t.PreparingCountOperation and len(binding)==13 and binding is op._anchor is op._identity
        assert binding[1] is session and binding[2] is original and binding[3] is h.plan and binding[8]==1
        assert t.preparing_session_for_operation(op) is session
        assert q._LEASES=={} and t._OPERATIONS=={} and h.forbidden==[]
        assert not any(type(item) is q.accounting.DurableCountBudget for item in original+binding)
        assert len(q.research_budget._PLAN_MINTS)==plans
    assert h.events.count("code_enter")==h.events.count("code_exit")==1
    with pytest.raises(q.DurableCountCaptureRefusal):q.prepared_session_binding(session)


@pytest.mark.parametrize("wrong",[None,{},True,"savedMain300receipt"])
def test_preparing_wrong_input_types_refuse_before_hashing_or_code(monkeypatch,wrong):
    h=make_preparing_context(monkeypatch)
    with pytest.raises(h.outer.DurableCountCaptureRefusal,match="factory"):
        with h.context(token=wrong):pytest.fail("caller payload accepted")
    assert h.events==[] and h.forbidden==[]


@pytest.mark.parametrize("failure",["guard","late_code_close","clock","clock_callable","body"])
def test_preparing_original_failures_permanently_latch_without_budget(monkeypatch,failure):
    h=make_preparing_context(monkeypatch);q=h.outer
    with pytest.raises((q.DurableCountCaptureRefusal,RuntimeError)):
        with h.context() as session:
            if failure=="guard":h.fail_guard=True
            elif failure=="late_code_close":h.fail_code_exit=True
            elif failure=="clock":h.tick=3700.
            elif failure=="clock_callable":monkeypatch.setattr(q.time,"monotonic",lambda:100.)
            else:raise RuntimeError("FICTIONAL_PREPARATION_BODY_FAILURE")
    with pytest.raises(q.DurableCountCaptureRefusal):q.prepared_session_binding(session)
    assert h.forbidden==[] and q._LEASES=={}


def test_preparing_retry_or_copied_session_never_reissues_original(monkeypatch):
    h=make_preparing_context(monkeypatch);q=h.outer
    with pytest.raises(q.DurableCountCaptureRefusal):
        with h.context() as session:
            copied=object.__new__(q.PreparedCountSession);copied._anchor=copied._identity=session._anchor
            with pytest.raises(q.DurableCountCaptureRefusal):q.prepared_session_binding(copied)
            with h.context():pytest.fail("preparation replay accepted")
    with pytest.raises(q.DurableCountCaptureRefusal):q.prepared_session_binding(session)
    assert h.forbidden==[]


def test_preparing_manifest_missing_or_wrong_scope_refuses_before_code(monkeypatch):
    h=make_preparing_context(monkeypatch)
    with pytest.raises(h.outer.DurableCountCaptureRefusal,match="code_changed"):
        with h.context(manifest={}):pytest.fail("caller missing manifest accepted")
    assert h.events==[] and h.forbidden==[]


def test_preparing_production_floor_does_not_accept_small_toy_baseline(monkeypatch):
    original_floor=outer._preparing_floor; original_error=outer.DurableCountCaptureRefusal
    h=make_preparing_context(monkeypatch)
    with pytest.raises(original_error,match="floor"):
        original_floor(h.plan)


@pytest.mark.parametrize("component",["session","operation"])
def test_preparing_registration_rejects_rebound_rejection_primitive(monkeypatch,component):
    h=make_preparing_context(monkeypatch);q=h.outer;t=h.transport
    with pytest.raises(q.DurableCountCaptureRefusal):
        with h.context() as session:
            op=t.bind_preparing_operation(session)
            target=q if component=="session" else t
            error=target.DurableCountCaptureRefusal if component=="session" else target.CountTransportRefusal
            monkeypatch.setattr(target,"require",lambda *args:None)
            with pytest.raises(error):
                if component=="session":q.prepared_session_binding(session)
                else:t.preparing_operation_binding(op)


@pytest.mark.parametrize("component",["session","operation"])
@pytest.mark.parametrize("mutation",["alias","code"])
def test_preparing_original_registration_cannot_be_bypassed(monkeypatch,component,mutation):
    h=make_preparing_context(monkeypatch);q=h.outer;t=h.transport
    with pytest.raises(q.DurableCountCaptureRefusal):
        with h.context() as session:
            op=t.bind_preparing_operation(session);target=q if component=="session" else t
            error=q.DurableCountCaptureRefusal if component=="session" else t.CountTransportRefusal
            checker=target.preparing_registered;original_code=checker.__code__
            if mutation=="alias":monkeypatch.setattr(target,"preparing_registered",lambda:None)
            else:
                names=checker.__code__.co_freevars
                body="def factory():\n"+"".join("    "+name+"=None\n" for name in names)
                body+="    def changed():\n        unused=("+",".join(names)+",)\n        return None\n    return changed\n"
                namespace={};exec(compile(body,"<fictional-checker-code>","exec"),namespace)
                code=namespace["factory"]().__code__;assert len(code.co_freevars)==len(names)
                monkeypatch.setattr(checker,"__code__",code)
            with pytest.raises(error):
                if component=="session":q.prepared_session_binding(session)
                else:t.preparing_operation_binding(op)
            if mutation=="alias":monkeypatch.setattr(target,"preparing_registered",checker)
            else:monkeypatch.setattr(checker,"__code__",original_code)
            with pytest.raises(error):
                if component=="session":q.prepared_session_binding(session)
                else:t.preparing_operation_binding(op)


@pytest.mark.parametrize("entry",["context","raw_generator"])
def test_preparing_lazy_entry_checks_original_before_code_acquisition(monkeypatch,entry):
    h=make_preparing_context(monkeypatch);q=h.outer
    if entry=="context":cm=h.context()
    else:
        cm=q.prepare_conservative_count_session.__wrapped__(h.token,h.basis,root=h.root,
            runtime_head="c"*40,actual_remote="b"*40,complete_code_manifest=h.manifest)
    monkeypatch.setattr(q,"preparing_registered",lambda:None)
    with pytest.raises(q.DurableCountCaptureRefusal):
        if entry=="context":cm.__enter__()
        else:next(cm)
    assert h.events==[] and h.forbidden==[] and q._LEASES=={}


@pytest.mark.parametrize("resume",["normal","throw","close"])
def test_preparing_actual_generator_resume_rechecks_before_code_audit(monkeypatch,resume):
    h=make_preparing_context(monkeypatch);q=h.outer;cm=h.context();session=cm.__enter__();h.events.clear()
    checker=q.preparing_registered;monkeypatch.setattr(q,"preparing_registered",lambda:None)
    with pytest.raises(q.DurableCountCaptureRefusal):
        if resume=="normal":cm.__exit__(None,None,None)
        elif resume=="throw":cm.__exit__(RuntimeError,RuntimeError("FICTIONAL_BODY_THROW"),None)
        else:cm.gen.close()
    assert h.events==[] and h.forbidden==[]
    monkeypatch.setattr(q,"preparing_registered",checker)
    with pytest.raises(q.DurableCountCaptureRefusal):q.prepared_session_binding(session)


def test_production_preparing_registration_keeps_all_default_policies_and_052_hold():
    outer.preparing_registered();transport.preparing_registered()
    outer.production_preparing_registered();transport.production_preparing_registered()
    assert hash_payload(outer.preparing_policy())==outer.PREPARING_PROTOCOL_SHA256
    assert hash_payload(transport.preparing_policy())==transport.PREPARING_PROTOCOL_SHA256
    assert hash_payload(outer.protocol())==outer.RUN_PROTOCOL_SHA256
    assert hash_payload(transport.policy())==transport.PROTOCOL_SHA256
    assert len(outer.production_stage_a_code_paths())==92
    policy=outer.production_preparing_policy()
    assert policy['maximum_sessions']==1 and policy['initial_START_upper_bound']==14000
    assert policy['initial_byte_upper_bound']==40229897 and policy['remaining_START_upper_bound']==70005
    assert policy['remaining_byte_upper_bound']==4254737399 and policy['permanent_unknown_STARTs']==8
    assert policy['budget']=='not_opened_or_exposed' and policy['authority']['source_dispatch_authority'] is False
    with pytest.raises(outer.source_scope.CountSourceAuthorityRefusal,match='prior_run_unresolved'):
        outer.source_scope.require_dispatch_allowed()


def test_production_preparing_original9_once_no_budget_or_legacy_capability(monkeypatch):
    h=make_preparing_context(monkeypatch,production=True);q=h.outer;t=h.transport
    mints=len(q.research_budget._PLAN_MINTS)
    with h.context() as session:
        origin=q.production_prepared_session_binding(session)
        op=t.bind_production_preparing_operation(session);binding=t.production_preparing_operation_binding(op)
        assert type(session) is q.ProductionPreparedCountSession and type(op) is t.ProductionPreparingCountOperation
        assert len(origin)==14 and len(binding)==13 and binding[1] is session and binding[2] is origin
        assert origin[3][4] is origin[4] is binding[3] is h.plan and len(h.plan._parts)==9
        assert t.production_preparing_session_for_operation(op) is session
        assert q._LEASES=={} and t._OPERATIONS=={} and not h.forbidden
        assert len(q.research_budget._PLAN_MINTS)==mints and not hasattr(op,'dispatch')
        with pytest.raises(q.DurableCountCaptureRefusal):q.prepared_session_binding(session)
    with pytest.raises(q.DurableCountCaptureRefusal):q.production_prepared_session_binding(session)


@pytest.mark.parametrize('mutation',['clock','guard','code_exit','body','registration_alias','require'])
def test_production_preparing_failure_is_permanent_and_spends_no_source_budget(monkeypatch,mutation):
    h=make_preparing_context(monkeypatch,production=True);q=h.outer
    with pytest.raises((q.DurableCountCaptureRefusal,RuntimeError)):
        with h.context() as session:
            if mutation=='clock':h.tick=3700.;q.production_prepared_session_boundary(session)
            elif mutation=='guard':h.fail_guard=True;q.production_prepared_session_boundary(session)
            elif mutation=='code_exit':h.fail_code_exit=True
            elif mutation=='body':raise RuntimeError('NAMED_TOY_BODY_FAILURE')
            elif mutation=='require':monkeypatch.setattr(q,'require',lambda *args:None);q.production_prepared_session_binding(session)
            else:monkeypatch.setattr(q,'production_preparing_registered',lambda:None);q.production_prepared_session_binding(session)
    assert h.forbidden==[] and q._LEASES=={}
    with pytest.raises(q.DurableCountCaptureRefusal):q.production_prepared_session_binding(session)


@pytest.mark.parametrize('entry',['context','raw_generator'])
def test_production_preparing_lazy_entry_alias_change_cannot_acquire_code(monkeypatch,entry):
    h=make_preparing_context(monkeypatch,production=True);q=h.outer
    cm=h.context() if entry=='context' else q.prepare_production_count_session.__wrapped__(h.token,h.basis,
        root=h.root,runtime_head='c'*40,actual_remote='b'*40,complete_code_manifest=h.manifest)
    monkeypatch.setattr(q,'production_preparing_registered',lambda:None)
    with pytest.raises(q.DurableCountCaptureRefusal,match='pending'):
        cm.__enter__() if entry=='context' else next(cm)
    assert h.events==[] and not h.forbidden


def test_production_preparing_copied_or_closed_session_never_reissues(monkeypatch):
    h=make_preparing_context(monkeypatch,production=True);q=h.outer;t=h.transport
    with pytest.raises(q.DurableCountCaptureRefusal):
        with h.context() as session:
            op=t.bind_production_preparing_operation(session);original=op._anchor
            clone=object.__new__(t.ProductionPreparingCountOperation);clone._anchor=clone._identity=original
            with pytest.raises(t.CountTransportRefusal):t.production_preparing_operation_binding(clone)
            with pytest.raises(t.CountTransportRefusal):t.production_preparing_operation_binding(op)
            assert op._anchor is original
    assert not h.forbidden


def test_production_preparing_small_fixture_is_not_a_registered_actual_floor(monkeypatch):
    original=outer._production_preparing_floor;error=outer.DurableCountCaptureRefusal
    h=make_preparing_context(monkeypatch,production=True)
    with pytest.raises(error,match='floor'):original(h.plan)


@pytest.mark.parametrize('entry',['context','raw_generator'])
def test_production_fixed_worker_original_joint_guard_checks_actual_lazy_entry(monkeypatch,entry):
    h=make_preparing_context(monkeypatch,production=True);q=h.outer
    cm=q.prepare_production_source_blocked_worker(object()) if entry=='context' else q.prepare_production_source_blocked_worker.__wrapped__(object())
    monkeypatch.setattr(q,'production_stage_a_registered',lambda:None)
    with pytest.raises(q.DurableCountCaptureRefusal,match='pending'):
        cm.__enter__() if entry=='context' else next(cm)
    assert h.events==[] and not h.forbidden


@pytest.mark.parametrize('late_failure',[False,True])
def test_production_fixed_worker_drains_same_originals_and_min_deadline_no_engine(monkeypatch,late_failure):
    # Explicit toy joint-code/role/archive/storage seams; genuine9-plan/session/op.
    h=make_preparing_context(monkeypatch,production=True,worker_joint_seam=True,defer_basis=True);q=h.outer;t=h.transport
    role=object();facts={'head':'c'*40,'remote':'b'*40}
    class Code:
        manifest=h.manifest
        def audit(self):h.events.append('role_code_audit')
    class Clock:
        deadline=3700.
        def check(self):assert h.tick<=self.deadline;h.events.append('role_clock')
        def tighten(self,value):assert value<=self.deadline;self.deadline=value
    clock=Clock();code=Code();volume=object();retained=object();calls=[];mints=len(q.research_budget._PLAN_MINTS)
    monkeypatch.setattr(q.native_main,'production_source_worker_role_binding',lambda value:canonical_json(facts).encode() if value is role else b'{}')
    monkeypatch.setattr(q.native_main,'production_source_worker_context_binding',lambda value:(code,clock))
    monkeypatch.setattr(q,'load_registered_closed_archive',lambda *args,**kwargs:(calls.append('archive') or h.token))
    monkeypatch.setattr(q.archive_loader,'code_paths',lambda:tuple(h.manifest))
    # Named toy-code profile binding, before the ORIGINAL basis factory birth.
    q.CONSERVATIVE_PREFLIGHT_SHA256=hash_payload(q.conservative_preflight_policy())
    @contextmanager
    def prepare(root,*,session,operation,boundary):
        assert root==h.root and t.production_preparing_operation_binding(operation)[1] is session
        h.session,h.op=session,operation;boundary();calls.append('volume_enter')
        try:yield volume
        finally:boundary();calls.append('volume_exit')
    monkeypatch.setattr(q.storage,'prepare_production_volume_for_prepared_session',prepare)
    monkeypatch.setattr(q.storage,'production_prepared_volume_binding',lambda v,o,s:(v,o,None,1,None,None,None,None,100.,110.,object()))
    monkeypatch.setattr(q.negative,'prepare_production_prepared_preservation_lease',lambda s,o,v:(calls.append('retention_once') or retained))
    def retention(value,session,op,vol):
        assert value is retained and vol is volume and session is h.session and op is h.op
        q.production_prepared_session_binding(session);calls.append('retention_original')
    monkeypatch.setattr(q.negative,'production_prepared_preservation_binding',retention)
    def consume():
        with q.prepare_production_source_blocked_worker(role) as originals:
            assert originals==(h.session,h.op,volume,retained) and clock.deadline==110.
            assert not h.forbidden and q._LEASES=={} and t._OPERATIONS=={}
            if late_failure:monkeypatch.setattr(q,'production_stage_a_registered',lambda:None)
    if late_failure:
        with pytest.raises(q.DurableCountCaptureRefusal,match='pending'):consume()
        with pytest.raises(q.DurableCountCaptureRefusal):q.production_prepared_session_binding(h.session)
    else:consume()
    assert len(q.research_budget._PLAN_MINTS)==mints+1 and calls.count('retention_once')==1
    assert calls.index('retention_once')<calls.index('volume_exit')
    assert not h.forbidden and h.events.count('code_exit')==1


def test_production_real_code_catalogue_has_only_existing_declared_python_files():
    import ast
    paths=outer.production_stage_a_code_paths();declared=set(paths)
    assert paths==outer.conservative_preflight_code_paths() and len(paths)==92
    assert 'scripts/__init__.py' not in declared and not (outer.ROOT/'scripts/__init__.py').exists()
    assert {'data/__init__.py','ml/__init__.py','research/__init__.py','research/short_interest_etf/__init__.py'}<=declared
    for name in paths:
        path=outer.ROOT/name
        assert path.is_file() and not path.is_symlink() and path.resolve()==path
        raw=path.read_bytes();compile(raw,str(path),'exec');tree=ast.parse(raw)
        for node in ast.walk(tree):
            modules=[]
            if type(node) is ast.Import:modules=[item.name for item in node.names]
            elif type(node) is ast.ImportFrom and node.level==0 and node.module:
                modules=[node.module]
                if node.module in ('scripts','data','ml','research','research.short_interest_etf'):
                    modules.extend(node.module+'.'+item.name for item in node.names if item.name!='*')
            for module in modules:
                if module.split('.')[0] not in ('scripts','data','ml','research'):continue
                relative=module.replace('.','/')
                for candidate in (relative+'.py',relative+'/__init__.py'):
                    if (outer.ROOT/candidate).is_file():assert candidate in declared,(name,candidate)


def test_source_actual_pending_before_permission_budget_claim_or_key(monkeypatch):
    effects=[]
    def forbidden(*args,**kwargs):effects.append(True);pytest.fail('actual SOURCE effect')
    for module,name in ((outer.accounting,'open_durable_count_budget'),(outer.controls,'prepare_owned_count_claim'),
            (outer.controls,'prepare_owned_count_start'),(outer.transport,'read_named_keychain')):
        monkeypatch.setattr(module,name,forbidden)
    with pytest.raises(outer.source_scope.CountSourceAuthorityRefusal) as caught:
        outer.issue_registered_source_permission(None,None)
    assert outer.production_source_failure_summary(caught.value)['contract_code']=='count_source_production_actual_pending'
    assert not effects


def test_source_permission_actual_guard_rebinding_never_releases_default(monkeypatch):
    monkeypatch.setattr(outer.source_scope,'require_production_dispatch_allowed',lambda:None)
    with pytest.raises(outer.DurableCountCaptureRefusal,match='source_changed'):
        outer.issue_registered_source_permission(None,None)


@pytest.mark.parametrize('entry',['context','raw_generator'])
def test_source_operation_pending_at_actual_lazy_enter_before_budget(monkeypatch,entry):
    calls=[]
    monkeypatch.setattr(outer.accounting,'open_durable_count_budget',lambda *args:calls.append(True))
    cm=outer.open_production_source_operation(None) if entry=='context' else outer.open_production_source_operation.__wrapped__(None)
    with pytest.raises(outer.source_scope.CountSourceAuthorityRefusal):
        cm.__enter__() if entry=='context' else next(cm)
    assert not calls


def test_source_preparation_keeps_original_zero_rights14_13_and_permanent_floor(monkeypatch):
    h=make_preparing_context(monkeypatch,source=True);q=h.outer;t=h.transport
    with h.context() as session:
        original=q.source_production_prepared_session_binding(session)
        operation=t.bind_source_production_preparing_operation(session)
        op=t.source_production_preparing_operation_binding(operation)
        assert type(session) is q.SourceProductionPreparedCountSession and len(original)==14
        assert type(operation) is t.SourceProductionPreparingCountOperation and len(op)==13
        assert op[1] is session and op[2] is original and op[3] is h.plan and len(h.plan._parts)==9
        assert q._LEASES=={} and t._OPERATIONS=={} and not h.forbidden
    with pytest.raises(q.DurableCountCaptureRefusal):q.source_production_prepared_session_binding(session)


def test_source_preparing_floor_audits_exposure_once_and_still_refuses_toy_plan(monkeypatch):
    import sys

    floor = outer._source_production_preparing_floor
    refusal = outer.DurableCountCaptureRefusal
    model = make_preparing_context(monkeypatch, source=True)
    exposure_guard = model.outer.research_budget.negative_exposure.Run13448Exposure._guard.__code__
    calls = []

    def profile(frame, event, unused_arg):
        if event == "call" and frame.f_code is exposure_guard:
            calls.append(frame.f_code)

    previous = sys.getprofile()
    sys.setprofile(profile)
    try:
        with pytest.raises(refusal, match="floor"):
            floor(model.plan)
    finally:
        sys.setprofile(previous)

    assert calls == [exposure_guard]


@pytest.fixture
def source_joint_original_worker(tmp_path, monkeypatch):
    """Original SOURCE worker/issuers/publishers over explicitly fictional IO.

    Fresh canonical modules are installed BEFORE any operational object or
    SOURCE entry seal is born.  The named seams are: toy38 archive/floor,
    committed-code/Git/root observations, fd0/stdio transport, fake hdiutil/APFS
    device metadata, immutable-flag syscall, key value and provider response.
    c/r/checkpoint per-file clocks/sleeps are PRE-BIRTH thread-local virtual
    clocks; source/session clock100 is separate. Original8s/sample/quiet tests
    execute, but a semantic green does not prove real-wall feasibility. The
    preceding real-clock experiment refused at its unchanged8s bound.
    Real tmp inodes/readonly FDs, all original creator/seal/claim/START/HTTP
    decoder/response/checkpoint/reader/accounting bodies and worker threads
    remain in the conjunction.  This is no actual storage/domain qualification.
    """
    import ast
    import inspect
    import stat
    import sys
    import textwrap
    import time
    from http.client import HTTPMessage
    from pathlib import Path
    from types import MethodType, ModuleType
    import scripts
    import test_short_interest_body_receipt_volume as physical
    import test_short_interest_body_receipt_custody as flag_support

    repo=Path(__file__).resolve().parents[1]
    names=('short_interest_count_durable_transport','short_interest_native_main_receipt',
        'short_interest_count_control_custody','short_interest_count_response_custody',
        'short_interest_count_response_volume','short_interest_count_negative_custody',
        'short_interest_closed_count_chunk','short_interest_count_checkpoint','short_interest_count_transport_union',
        'capture_short_interest_durable_counts')
    modules={}
    for name in names:
        value=ModuleType('scripts.'+name);value.__file__=str(repo/'scripts'/f'{name}.py')
        modules[name]=value
        monkeypatch.setitem(sys.modules,value.__name__,value);monkeypatch.setattr(scripts,name,value)
    t,m,c,r,v,n,reader,checkpoint,union,q=(modules[name] for name in names)
    h=SimpleNamespace(events=[],wire_calls=[],packets=[],fd0=bytearray(),tick=100.,virtual_file_sleeps=[],
        boundary_failed=False,role_codes=[],role_clocks=[],objects=None,runtime=None)
    toy_time=SimpleNamespace(monotonic=lambda:h.tick,sleep=time.sleep)
    file_ticks=threading.local()
    def file_now():return getattr(file_ticks,'value',100.)
    def file_sleep(seconds):
        assert type(seconds) in (int,float) and 0<seconds<=1
        h.virtual_file_sleeps.append((threading.get_ident(),seconds));file_ticks.value=file_now()+seconds
    file_time=SimpleNamespace(monotonic=file_now,sleep=file_sleep)
    def toy_floor(plan):
        assert len(plan._parts)==9 and plan._parts[8] is plan.negative_exposure()
        assert plan.budget_profile()['permanent_unknown_START_upper_debits']==8
        assert plan.budget_profile()['permanent_unknown_byte_debits']==16777216
        assert plan.chunk_extra_limit(1)==8
    # Module shells exist for canonical cycles; no object/registry from an
    # earlier module epoch is borrowed as an operational capability.
    def execute(module, *, defer=(), replacements=()):
        raw=Path(module.__file__).read_text()
        for old,new in replacements:
            assert old in raw,old;raw=raw.replace(old,new,1)
        tree=ast.parse(raw);kept=[]
        for node in tree.body:
            assigned={item.id for target in getattr(node,'targets',()) for item in ast.walk(target) if isinstance(item,ast.Name)}
            if assigned.intersection(defer):continue
            kept.append(node)
        tree.body=kept;exec(compile(tree,module.__file__,'exec'),module.__dict__)
    scope=SimpleNamespace(**vars(outer.source_scope));scope.require_production_dispatch_allowed=lambda:None
    t._TOY_SCOPE=scope
    execute(t,defer=('_SOURCE_OPERATOR_GUARD',),replacements=(
        ('from scripts import short_interest_count_source_authority as _production_source_scope','_production_source_scope=_TOY_SCOPE'),))
    execute(m,defer=('_COUNT_SOURCE_BODY_CODES','_COUNT_BODY_CODES'))
    c._TOY_FILE_TIME=r._TOY_FILE_TIME=checkpoint._TOY_FILE_TIME=file_time
    execute(c,replacements=(('import time','time=_TOY_FILE_TIME'),))
    execute(r,replacements=(('import time','time=_TOY_FILE_TIME'),))
    v._TOY_TIME=toy_time
    execute(v,defer=('_source_volume_internal_caller',),replacements=(('import time','time=_TOY_TIME'),))
    execute(n,defer=('source_negative_entries_registered',))
    execute(reader);execute(checkpoint,replacements=(('import time','time=_TOY_FILE_TIME'),));execute(union)

    # Reuse the established fake physical engine, not its fake op issuer.
    monkeypatch.setattr(physical,'volume',v)
    v.NAMESPACE='unused-physical-fixture-prefix'
    device=physical.Harness(tmp_path,monkeypatch)
    runner_source=textwrap.dedent(inspect.getsource(physical.Harness.runner)).replace(
        'SI_BODY_RECEIPT_CUSTODY_V2','SI_COUNT_RESPONSE_CUSTODY_V1')
    function={};exec(compile(runner_source,'<named_fake_SOURCE_hdiutil>','exec'),{**physical.__dict__,'volume':v},function)
    device.runner=MethodType(function['runner'],device)
    monkeypatch.setattr(v.subprocess,'run',device.runner)
    v.sys=SimpleNamespace(**{**vars(sys),'platform':'darwin'})
    v.time=toy_time
    # All members of the fictional mounted tree share its fabricated device;
    # preserve actual inode/mode/flags/size/time observations independently.
    actual_stat,actual_fstat=os.stat,os.fstat
    def mounted(info):
        fields={name:getattr(info,name) for name in dir(info) if name.startswith('st_')}
        fields['st_dev']=device.host_device+101;return SimpleNamespace(**fields)
    def member_stat(path,*args,**kwargs):
        info=actual_stat(path,*args,**kwargs)
        if isinstance(path,(str,bytes,os.PathLike)):
            candidate=Path(os.fsdecode(path))
            if not candidate.is_absolute() and kwargs.get('dir_fd') is not None:
                raw=fcntl.fcntl(kwargs['dir_fd'],50,bytes(1024)).split(b'\0',1)[0]
                candidate=Path(os.fsdecode(raw))/candidate
            if device.mount_inode is not None and (candidate==device.mount or device.mount in candidate.parents):return mounted(info)
        return info
    import fcntl
    def member_fstat(fd):
        info=actual_fstat(fd)
        try:raw=fcntl.fcntl(fd,50,bytes(1024)).split(b'\0',1)[0];candidate=Path(os.fsdecode(raw))
        except OSError:return info
        if device.mount_inode is not None and (candidate==device.mount or device.mount in candidate.parents):
            named=physical.REAL_STAT(candidate,follow_symlinks=False)
            if named.st_ino==info.st_ino:return mounted(info)
        return info
    monkeypatch.setattr(os,'stat',member_stat);monkeypatch.setattr(os,'fstat',member_fstat)
    flag_support.kernel.__wrapped__(monkeypatch)

    class Clock:
        def __init__(self,profile=None):self.begin=100.;self.deadline=3700.;h.role_clocks.append(self)
        def check(self):
            if h.boundary_failed:raise m.NativeMainReceiptRefusal('REFUSED: main_deadline')
            assert h.tick<=self.deadline;return self.deadline-h.tick
        def tighten(self,value):self.deadline=min(self.deadline,value);self.check()
    code_raw=b'# named fictional committed code/Git boundary\n';code_name='fictional-SOURCE-code.py'
    class Code:
        def __init__(self,head,remote,clock):
            self.clock=clock;self.manifest={code_name:hash_bytes(code_raw)}
            self.rows={code_name:(None,tuple(range(9)),code_raw)};h.role_codes.append(self)
        def audit(self):self.clock.check();h.events.append('role_code')
        def close(self):self.audit();h.events.append('role_code_closed')
        def named(self):self.audit()
    fakep=SimpleNamespace(**vars(m.p));fakep._CountProductionClock=Clock;fakep._Code7=Code
    fakep._guard=lambda *args:None;fakep.count_production_source_registered=lambda:None
    fakep.count_production_registered=lambda:None
    m.p=fakep;m.ROOT=device.root;m._source_actual_guard=lambda:None
    real_read=os.read;real_select=m.select.select
    fake_os=SimpleNamespace(**vars(os))
    def fd0_read(fd,maximum):
        if fd!=0:return real_read(fd,maximum)
        raw=bytes(h.fd0[:maximum]);del h.fd0[:maximum];return raw
    fake_os.read=fd0_read;m.os=fake_os
    m.select=SimpleNamespace(select=lambda rs,ws,xs,seconds:([0],[],[]) if rs==[0] else real_select(rs,ws,xs,seconds))
    m._count_stdio_pin=lambda fd:(fd,stat.S_IFIFO|0o600,1,fd+100,os.getuid(),os.getgid(),0,0)
    def channel_write(fd,value):
        assert fd==1;h.packets.append(value)
        if value['event']=='production_opening':
            h.fd0.extend((canonical_json(m._source_ack(value,'a'*64))+'\n'+canonical_json(m._source_begin(value))+'\n').encode())
    m._count_write=channel_write
    m.COUNT_PRODUCTION_SOURCE_MAIN_POLICY_SHA256=hash_payload(m.count_production_source_main_policy())
    m.count_production_source_main_registered,m._COUNT_SOURCE_BODY_CODES=m._install_source_main_entries()
    m.count_production_main_registered,m._COUNT_BODY_CODES=m._install_count_production_entry_checks()

    # A named toy actual guard is captured by original permission factories;
    # the real installed actual-policy module stays hard-PENDING and unchanged.
    q._TOY_SCOPE=scope;q._TOY_PREPARATION_FLOOR=toy_floor;q._TOY_ROOT=device.root
    q._TOY_SOURCE_CODE_PATHS=lambda:(code_name,)
    q._TOY_JOINT_REGISTRATION=lambda:None
    execute(q,replacements=(
        ('from scripts import short_interest_count_source_authority as source_scope','source_scope=_TOY_SCOPE'),
        ('ROOT, BRANCH = transport.ROOT, lane.BRANCH','ROOT, BRANCH = _TOY_ROOT, lane.BRANCH'),
        ('_SOURCE_PRODUCTION_PREPARING_CONTEXT_CODE = prepare_source_production_count_session.__wrapped__.__code__',
         'production_source_code_paths=_TOY_SOURCE_CODE_PATHS\n_source_production_preparing_floor=_TOY_PREPARATION_FLOOR\n_SOURCE_PRODUCTION_PREPARING_CONTEXT_CODE = prepare_source_production_count_session.__wrapped__.__code__'),
        ('def _source_actual_entry_factory():','production_source_registered=_TOY_JOINT_REGISTRATION\n\ndef _source_actual_entry_factory():'),))
    q.time=toy_time;t.time=toy_time;t.ROOT=device.root
    t.PROTOCOL_SHA256=hash_payload(t.policy())
    monkeypatch.setattr(sys.modules[__name__],'outer',q)
    archive=conservative_archive.__wrapped__(monkeypatch);h.token=archive.token;h.model=archive.model
    # Only the SOURCE-held *code* lease is fictional. Do not replace the
    # shared original HeldFiles class used by physical file creators/readers.
    q.archive_loader=SimpleNamespace(**vars(q.archive_loader))
    q.archive_loader.code_paths=lambda:(code_name,)
    monkeypatch.setattr(q,'load_registered_closed_archive',lambda *args,**kwargs:h.token)
    q.CONSERVATIVE_PREFLIGHT_SHA256=hash_payload(q.conservative_preflight_policy())
    monkeypatch.setattr(q.accounting,'_EXPECTED_SOURCE_PROFILE',q.accounting._source_profile())
    class Guard:
        def __init__(self,root,*,expected_head,expected_remote):self.root,self.head,self.remote=root,expected_head,expected_remote
        def check(self):
            if h.boundary_failed:raise q.DurableCountCaptureRefusal('REFUSED: durable_capture_code_changed')
        def refresh(self):
            self.check()
            return q.lane._evidence({'schema':'si-bounded-batch-lane-evidence-v1','HEAD':self.head,
                'branch':q.BRANCH,'actual_remote':self.remote,'actual_ref':q.lane.REF,
                'status':'clean','maximum_HTTP_slots':8})
        def binding(self):return self.root,self.head,self.remote
    class Held:
        def __init__(self,paths,*,protected,boundary):self.paths,self.boundary=paths,boundary
        def __enter__(self):self.boundary();return self
        def check(self):self.boundary()
        def read(self,path,limit):self.check();assert path==device.root/code_name;return code_raw
        def __exit__(self,*unused):self.check();h.events.append('source_code_closed')
    monkeypatch.setattr(q.lane,'LaneGuard',Guard)
    q.archive_loader.count=SimpleNamespace(**vars(q.archive_loader.count))
    q.archive_loader.count.old=SimpleNamespace(**vars(q.archive_loader.count.old))
    q.archive_loader.count.old.cache=SimpleNamespace(**vars(q.archive_loader.count.old.cache))
    q.archive_loader.count.old.cache.HeldFiles=Held
    def audit(root,guard,manifest,held=None):
        guard.refresh();assert manifest==((code_name,hash_bytes(code_raw)),)
        if held is not None:assert held.read(root/code_name,1024)==code_raw
    q._audit_code=audit
    # No real credential or provider: original outbound issuer/decoder still
    # accepts the bounded response and establishes its own HttpObservation.
    secret=t.KeychainSecret('FICTIONAL_KEY_NOT_A_CREDENTIAL')
    monkeypatch.setattr(t,'read_named_keychain',lambda name:secret)
    class Response:
        def __init__(self):
            self.status=200;self.offset=0;self.raw=b'{"status":"OK","results":[]}'
            self.headers=HTTPMessage();self.headers['Content-Type']='application/json';self.headers['Content-Length']=str(len(self.raw))
        def read(self,maximum):
            part=self.raw[self.offset:self.offset+maximum];self.offset+=len(part);return part
        def close(self):pass
    class Opener:
        def open(self,request,*,timeout):
            assert timeout==30 and request.get_method()=='GET';h.wire_calls.append(threading.get_ident());return Response()
    opener=Opener()
    monkeypatch.setattr(t.legacy.transport,'build_protected_opener',lambda:opener)
    monkeypatch.setattr(t.legacy.transport,'_opener',lambda value:None if value is opener else pytest.fail('wrong toy opener'))
    # Freeze all new source guards only after the graph and physical seams.
    q.SOURCE_PRODUCTION_PREPARING_PROTOCOL_SHA256=hash_payload(q.source_production_preparing_policy())
    t.SOURCE_PRODUCTION_PREPARING_PROTOCOL_SHA256=hash_payload(t.source_production_preparing_policy())
    v.SOURCE_PRODUCTION_VOLUME_POLICY_SHA256=hash_payload(v.source_production_volume_policy())
    v.SOURCE_VOLUME_VIEW_POLICY_SHA256=hash_payload(v.source_volume_view_policy())
    n.SOURCE_PRODUCTION_PREPARED_PRESERVATION_POLICY_SHA256=hash_payload(n.source_production_prepared_preservation_policy())
    n.SOURCE_NEGATIVE_VIEW_POLICY_SHA256=hash_payload(n.source_negative_view_policy())
    t.PRODUCTION_SOURCE_OPERATOR_PROTOCOL_SHA256=hash_payload(t.production_source_operator_policy())
    # Toy ROOT/domain change the registered policy identities too; establish
    # their dependent hashes before births, never overwrite an issued anchor.
    checkpoint.CHECKPOINT_POLICY_SHA256=hash_payload(checkpoint.policy())
    checkpoint.PRODUCTION_SOURCE_CHECKPOINT_POLICY_SHA256=hash_payload(checkpoint.production_source_checkpoint_policy())
    q.PRODUCTION_SOURCE_RUN_PROTOCOL_SHA256=hash_payload(q.production_source_protocol())
    v.source_volume_entries_registered,v._source_volume_internal_caller,v.production_source_volume_link_factory_frame=v._install_source_volume_entries()
    n.source_negative_entries_registered,n.production_negative_link_factory_frame=n._install_source_negative_entries()
    if hasattr(t,'_install_production_source_operator_registration'):
        t._SOURCE_OPERATOR_GUARD=t._install_production_source_operator_registration()
    # The original namespace is derived only after the genuine plan is born.
    old_runner=device.runner
    def runner(arguments,**kwargs):
        if arguments[1]=='create':
            device.namespace=Path(arguments[-1]).parent;device.image=Path(arguments[-1]);device.mount=device.namespace/v.MOUNT_NAME
            device.current_entities[-1]['mount-point']=str(device.mount)
        return old_runner(arguments,**kwargs)
    monkeypatch.setattr(v.subprocess,'run',runner)
    class FictionalRetentionHeld(BaseException):pass
    def retain_originals():
        h.retained=(q._PRESERVATION_HOLD,q._WORKER_RETAINED,q._PRESERVATION_LEASES)
        raise FictionalRetentionHeld('unit endpoint retains original fictional bytes/FD references')
    q._retain_failed_process=retain_originals
    h.q,h.t,h.m,h.v,h.n,h.device,h.reader,h.checkpoint=q,t,m,v,n,device,reader,checkpoint
    # Read-only call attribution; only public code labels/counts/inclusive
    # elapsed are retained. Never inspect frame locals/arguments/data/heap.
    selected=frozenset(('_guard','canonical_json','hash_payload','_archive_binding','_conservative_archive_binding',
        'conservative_basis_binding','source_production_prepared_session_binding',
        'production_source_live_opening_binding','_source_role_row','_check_mount','_check_parents','_source_root_membership'))
    public_files=frozenset(('capture_short_interest_durable_counts.py','short_interest_native_main_receipt.py',
        'short_interest_count_response_volume.py','native_count_conservative_readmission.py',
        'native_count_run13448_exposure.py','native_count_recovery_budget.py','native_count_epoch_ledger.py','hashing.py'))
    def run():
        def execute_worker():
            return m.count_production_source_worker_first_chunk(
                'c'*40, 'b'*40, 'a'*32, os.getpid(), 3211, os.getppid(), 100., 3700.)

        if os.environ.get('SI_FIRST_CHUNK_PROFILE') != '1':
            return execute_worker()
        starts={};counts={};elapsed={};began=time.perf_counter();last_emit=began
        def profile(frame,event,arg):
            nonlocal last_emit
            code=frame.f_code
            if code.co_name not in selected:return
            filename=code.co_filename.rsplit('/',1)[-1]
            if filename not in public_files:return
            key=threading.get_ident(),id(frame);label=filename+':'+code.co_qualname
            if event=='call':starts[key]=time.perf_counter();counts[label]=counts.get(label,0)+1
            elif event=='return' and key in starts:elapsed[label]=elapsed.get(label,0.)+time.perf_counter()-starts.pop(key)
            now=time.perf_counter()
            if now-last_emit>=30:
                last_emit=now
                print(canonical_json({'profile_progress_elapsed':round(now-began,3),
                    'calls':[[name,counts[name],round(elapsed.get(name,0.),4)] for name in sorted(counts)]}),flush=True)
        old,threads=sys.getprofile(),threading.getprofile()
        sys.setprofile(profile);threading.setprofile(profile)
        try: return execute_worker()
        finally:
            sys.setprofile(old);threading.setprofile(threads)
            h.metrics={'profile':'toy38_firstchunk8_virtual_file_clocks_source_clock100','elapsed':time.perf_counter()-began,
                'calls':[[label,counts[label],round(elapsed.get(label,0.),4)] for label in sorted(counts)]}
            print(canonical_json(h.metrics))
    h.run=run
    return h


def test_source_joint_original_worker_sameFD_publishers_reader_accounting(source_joint_original_worker):
    h=source_joint_original_worker
    h.run()
    assert [packet['event'] for packet in h.packets]==['production_opening','production_acknowledged','worker_source_first_chunk_closed']
    assert len(h.q._SOURCE_LOCAL_SETTLEMENTS)==1 and h.wire_calls
    assert h.virtual_file_sleeps and h.tick==100.
    assert all(ident!=threading.get_ident() for ident in h.wire_calls)
    local=next(iter(h.q._SOURCE_LOCAL_SETTLEMENTS))
    row=h.q.production_local_settlement_binding(local);runtime=row[1]
    anchor=h.q.production_source_runtime_binding(runtime)
    permission=anchor[2];root=permission[8][6]
    assert anchor[3].plan.chunk_positions(1)==tuple(range(5,13)) and len(anchor[3].plan._parts)==9
    assert anchor[3].plan.budget_profile()['permanent_unknown_START_upper_debits']==8
    retained=h.n.production_negative_retention_binding(anchor[7])
    assert retained[5]==permission[8][7][0] and retained[4][2:8]==root[2:8]
    assert h.v.production_source_volume_terminal_binding(anchor[6])
    assert len(h.q.accounting.settled_chunk_accounting(anchor[3])[3])==1
    assert not h.checkpoint._ROUND and len(h.reader._ISSUED)==1
    assert h.packets[-1]['local_settlement_sha256']==h.q.production_local_settlement_metadata(local)['local_settlement_sha256']


@pytest.mark.parametrize("operation_mode", [False, True])
def test_source_live_lease_serializes_direct_clock_and_code_checks(monkeypatch, operation_mode):
    import _thread

    lock = _thread.RLock()
    lease, permit, issued = object(), object(), object()
    source = (None,) * 12 + (lock,)
    calls = []

    def checked(label):
        assert lock._is_owned(), label
        calls.append(label)

    def tick(value):
        assert value is lease
        checked("tick")
        return row

    def permission(value):
        assert value is permit
        checked("permission")
        return issued

    row = (
        source, permit, issued, SimpleNamespace(check=lambda: checked("code")),
        SimpleNamespace(check=lambda: checked("lane")), None, "LIVE",
    )
    # Explicit test seam supplies existing source/permission origins, allowing
    # the public live lease boundary to be exercised off the coordinator thread.
    monkeypatch.setattr(outer, "_production_source_lease_is", lambda value: value is lease)
    monkeypatch.setattr(outer, "_production_source_lease_record", lambda value: row)
    monkeypatch.setattr(outer, "_production_source_lease_tick", tick)
    monkeypatch.setattr(outer, "_production_source_lease_binding", lambda value: source)
    monkeypatch.setattr(outer, "source_permission_binding", permission)
    def checked_lease():
        if operation_mode:
            return outer._production_source_lease_live_binding(lease, operation_permission=(permit, issued))
        return outer.source_lease_live_binding(lease)
    with ThreadPoolExecutor(max_workers=1) as pool:
        assert pool.submit(checked_lease).result() is source
    assert calls == ["tick", "permission", "code", "lane", "tick"]


@pytest.mark.parametrize("changed", (0, 1))
def test_source_live_lease_refuses_mismatched_operation_permission_and_latches(monkeypatch, changed):
    lease, permit, issued = object(), object(), object()
    source = (None,) * 12 + (threading.RLock(),)
    row = (source, permit, issued, None, None, None, "LIVE")
    attempts = []
    monkeypatch.setattr(outer, "_production_source_lease_record", lambda value: row)
    monkeypatch.setattr(outer, "_production_source_lease_tick", lambda value: row)
    monkeypatch.setattr(outer, "_production_source_lease_binding", lambda value: source)
    monkeypatch.setattr(outer, "source_permission_binding", lambda value: pytest.fail("foreign permission was audited"))
    monkeypatch.setattr(outer, "_production_runtime_fail", attempts.append)
    bound = [permit, issued]
    bound[changed] = object()
    with pytest.raises(outer.DurableCountCaptureRefusal, match="durable_source_changed"):
        outer._production_source_lease_live_binding(lease, operation_permission=tuple(bound))
    assert attempts == [lease]


def test_prehold_accounting_keeps_original_settlement_after_late_failure(fabricated_outer_run, monkeypatch):
    h = fabricated_outer_run
    h.run()
    profile = h.plan.budget_profile()
    monkeypatch.setattr(outer, "_HOLD_BASELINE", (
        profile["known_baseline_START_debits"], profile["known_baseline_charged_bytes"],
        profile["maximum_cumulative_STARTs"], profile["maximum_cumulative_bytes"],
        profile["maximum_response_bytes"],
    ))
    before = h.budget._state
    (settlement,) = outer.accounting.settled_chunk_accounting(h.budget)[3]
    assert before[0] == 2 and settlement[3] == h.tickets
    transport._latch(h.op)
    detail = outer._hold_accounting(h.op)
    assert detail["availability"] == "authenticated_original_pure_journal"
    assert detail["closed_chunks"] == 1 and detail["new_START_reservations"] == len(h.tickets)
    assert detail["outstanding_full_page_bytes"] == 0
    assert detail["closed_charged_bytes"] == sum(settlement[4])
    assert detail["cumulative_charged_plus_reserved_bytes"] == profile["initial_byte_upper_bound"] + sum(settlement[4])
    assert h.budget._state is before and outer.accounting.settled_chunk_accounting(h.budget)[3][0] is settlement


def test_source_direct_terminal_binding_failure_cannot_be_restored(monkeypatch):
    import sys
    from types import FunctionType

    # Fabricate only the saved issuer frame and storage postchecks. The actual
    # source terminal dispatcher must latch even when called outside the reader.
    operation, candidate, anchor = object(), object(), object()
    terminal = (operation, candidate) + (None,) * 11 + (outer.PRODUCTION_SOURCE_RUN_PROTOCOL_SHA256,)

    def make_frame(operation, candidate, terminal, anchor):
        return sys._getframe()

    # Supply an issuer with original module globals and explicit test inputs.
    issuer = FunctionType(make_frame.__code__, vars(outer), closure=make_frame.__closure__)
    frame = issuer(operation, candidate, terminal, anchor)
    monkeypatch.setattr(outer, "_finish_production_original_chunk", issuer)
    monkeypatch.setattr(outer, "_SOURCE_CHUNK_TERMINALS", {operation: (terminal, anchor, frame, object())})
    monkeypatch.setattr(transport, "production_operation_is_original_source", lambda value: value is operation)
    failed = set()

    def fail(value):
        assert value is operation
        failed.add(value)

    monkeypatch.setattr(transport, "_latch", fail)
    checks = []
    monkeypatch.setattr(outer, "_production_source_postchecks", lambda *args: checks.append(args))
    assert outer.terminal_chunk_binding(operation, candidate) is terminal
    with pytest.raises(outer.DurableCountCaptureRefusal):
        outer.terminal_chunk_binding(operation, object())
    assert operation in failed
    with pytest.raises(outer.DurableCountCaptureRefusal):
        outer.terminal_chunk_binding(operation, candidate)
    assert checks == [(operation, candidate)]


def test_source_terminal_postchecks_require_original_checkpoint_after_closure(monkeypatch, tmp_path):
    from scripts import short_interest_count_checkpoint as checkpoints

    operation, candidate, lease = object(), object(), object()
    op = (operation,) + (None,) * 11 + (lease,)
    source = (lease,) + (None,) * 6 + ((), None, None, None, tmp_path / "capture")
    volume = SimpleNamespace(check_after_close=lambda: None)
    row = op, candidate, volume
    monkeypatch.setattr(outer, "_RUNS", {operation: row})
    monkeypatch.setattr(outer, "_RUN_ORIGINS", {operation: row})
    monkeypatch.setattr(outer, "_SOURCE_CHUNK_TERMINALS", {})
    monkeypatch.setattr(outer, "_production_source_lease_record", lambda value: (None,) * 5)
    monkeypatch.setattr(outer, "source_lease_terminal_binding", lambda value: source)
    monkeypatch.setattr(outer, "production_source_directory_pins", lambda value: ())
    monkeypatch.setattr(outer, "_audit_code", lambda *args: None)
    monkeypatch.setattr(outer, "_audit_membership", lambda *args: None)
    monkeypatch.setattr(transport, "operation_binding", lambda value: op)
    monkeypatch.setattr(transport, "volume_for_operation", lambda value: volume)
    monkeypatch.setattr(outer.storage, "volume_binding", lambda value: (volume, operation, tmp_path))
    audited = []
    monkeypatch.setattr(checkpoints, "audit_original_checkpoint_roots", lambda: audited.append(True))
    with pytest.raises(outer.DurableCountCaptureRefusal, match="durable_capture_checkpoint_required"):
        outer._production_source_postchecks(operation, candidate)
    assert not audited


def test_source_worker_late_failure_latches_local_success_before_preservation(monkeypatch):
    # Scope the fixture to the worker's already issued runtime and negative
    # preservation entry. This exercises their original outer ordering.
    role, runtime, operation, volume = object(), object(), object(), object()
    origin = (runtime,) + (None,) * 4 + (operation, volume)
    error = RuntimeError("fixture worker role-exit failure")
    events = []
    monkeypatch.setattr(outer, "_production_runtime_preservation_origin", lambda owner, frame: origin)
    monkeypatch.setattr(outer, "_production_runtime_fail", lambda value: events.append(("failed", value)))

    def preserve(op, mounted, primary):
        events.append(("preserved", op, mounted, primary))
        return {"requires_process_hold": False}

    monkeypatch.setattr(outer, "_preserve_failed_chunk", preserve)
    assert outer.preserve_production_source_worker_failure(role, error) == {"requires_process_hold": False}
    assert events == [("failed", runtime), ("preserved", operation, volume, error)]


@pytest.mark.parametrize("failure", ["copied_anchor", "failed_operator"])
def test_source_settlement_metadata_refusal_latches_original_runtime(monkeypatch, failure):
    import sys
    from types import FunctionType

    runtime, operation, lease = object(), object(), object()
    operator = (operation,) + (None,) * 11 + (lease,)
    anchor = (runtime, None, None, None, lease, operation)
    closed = object.__new__(outer.reader.ClosedCountChunk)
    closed_origin = (closed, object(), operation, (operation,), object(), object())
    closed._anchor = closed._identity = closed_origin

    def make_cap(cap):
        frame = sys._getframe()
        original = (cap, runtime, anchor, closed, None, None, b'{}', frame, object())
        return original

    issuer = FunctionType(make_cap.__code__, vars(outer), closure=make_cap.__closure__)
    cap = object.__new__(outer.ProductionLocalCountSettlement)
    original = issuer(cap)
    cap._anchor = original
    monkeypatch.setattr(outer, "_SOURCE_FINISH_CODE", issuer.__code__)
    monkeypatch.setattr(outer, "_SOURCE_LOCAL_SETTLEMENTS", {cap: original})
    monkeypatch.setattr(outer.reader, "_ISSUED", {closed: closed_origin})
    operator_failed = False

    def operation_binding(value):
        assert value is operation
        if operator_failed:
            raise transport.CountTransportRefusal("REFUSED: count_operator_binding_changed")
        return operator

    monkeypatch.setattr(transport, "operation_binding", operation_binding)
    failed = set()

    def runtime_record(value):
        assert value is runtime
        if value in failed:
            raise outer.DurableCountCaptureRefusal("REFUSED: durable_source_changed")
        return anchor, None, "SETTLED", None, closed

    monkeypatch.setattr(outer, "_production_runtime_record", runtime_record)
    monkeypatch.setattr(outer, "_production_runtime_fail", failed.add)
    assert outer.production_local_settlement_metadata(cap) == {}
    if failure == "copied_anchor":
        cap._anchor = tuple(list(original))
    else:
        operator_failed = True
    with pytest.raises((outer.DurableCountCaptureRefusal, transport.CountTransportRefusal)):
        outer.production_local_settlement_metadata(cap)
    cap._anchor = original
    operator_failed = False
    with pytest.raises(outer.DurableCountCaptureRefusal):
        outer.production_local_settlement_metadata(cap)


@pytest.mark.parametrize("blocked", [True, False])
def test_source_negative_report_keeps_the_real_counts_of_a_blocked_lease(monkeypatch, blocked):
    class View: pass
    class Lease: pass
    operation, lease, original, calls = object(), View(), object(), []
    report = {"schema": "si-negative-preservation-observation-v1", "requires_process_hold": True,
        "status": "blocked_private_bytes_and_FDs_must_remain_alive" if blocked else "negative_quarantine_only",
        "original_mount_FD_retained": True, "final_negative_manifest_issued": False, "budget_changes_performed": False,
        "retained_opaque_observations": 2, "originally_closed_negative_attempts": 0,
        "verified_durable_negative_attempts": 0, "pending_already_started_attempts": 2, "authority": {"fixed": False}}
    def live(value):
        calls.append(value)
        if blocked: raise RuntimeError("the live binding refuses a corrupt lease")
    monkeypatch.setattr(outer, "negative", SimpleNamespace(ProductionNegativeSourceView=View, OriginalPreservationLease=Lease,
        production_negative_retention_binding=live, preservation_binding=lambda value: report))
    monkeypatch.setattr(outer.transport, "production_operation_is_original_source", lambda value: True)
    monkeypatch.setattr(outer.transport, "production_operation_original_binding", lambda value: original)
    monkeypatch.setitem(outer._PRESERVATION_LEASES, operation, (lease, original, object(), object()))
    monkeypatch.setitem(outer._PRESERVATION_PROFILES, operation, (("fixed", False),))
    for name in ("_NEGATIVE_STATUS", "_NEGATIVE_ORIGINS"): monkeypatch.setattr(outer, name, {})
    monkeypatch.setattr(outer, "_BLOCKED_OPERATIONS", set())
    summary = outer._checked_negative_report(operation, lease)
    assert summary["retained_opaque_observations"] == summary["pending_already_started_attempts"] == 2
    assert summary["requires_process_hold"] is True and calls == ([] if blocked else [lease])


def test_hold_diagnostics_authenticate_a_source_view_registry(fabricated_outer_run, monkeypatch):
    h = fabricated_outer_run; _fabricated_blocked_hold(h, monkeypatch)
    from scripts import short_interest_count_negative_custody as real_negative
    monkeypatch.setattr(outer, "negative", real_negative)
    view = object.__new__(real_negative.ProductionNegativeSourceView); op = transport._OPERATIONS[h.op][0]
    anchor = (view, h.op, op, h.volume, None, None, None, None, None, None, outer._thread.RLock())
    view._anchor = view._identity = anchor
    fixed = {"category": "local_contract_refusal", "contract_code": "negative_owned_directory_changed", "errno_name": None}
    state = (), (), (fixed,)
    monkeypatch.setattr(real_negative, "_original_anchor", lambda value: anchor)
    monkeypatch.setattr(real_negative, "_STATES", {view: state}); monkeypatch.setattr(real_negative, "_STATE_PINS", {view: state})
    outer._PRESERVATION_LEASES[h.op] = view, op, h.volume, object()
    detail = outer._hold_diagnostics(h.op)["preservation_failures"]
    assert detail["negative_registry_authenticated"] is True and fixed in detail["fixed_diagnostics"]


def _named_refusals():
    main = outer.native_main
    return [(outer.DurableCountCaptureRefusal, "durable_source_not_live"),
        (outer.source_scope.CountSourceAuthorityRefusal, "count_source_production_actual_pending"),
        (main.NativeMainReceiptRefusal, "main_deadline"), (main.p.SupervisionRefusal, "supervision_kernel")]


def test_hold_catalogue_covers_every_code_this_module_can_report():
    assert outer._CODES <= outer._HOLD_CONTRACT_CODES
    for kind, code in _named_refusals():
        detail = outer._fixed_hold_diagnostic(outer.failure_summary(kind("REFUSED: " + code)))
        assert detail == {"category": "local_contract_refusal", "errno_name": None, "contract_code": code}
        unknown = outer._fixed_hold_diagnostic(outer.failure_summary(kind("PRIVATE_TEXT")))
        assert unknown["contract_code"] is None and "PRIVATE_TEXT" not in canonical_json(unknown)


@pytest.mark.parametrize("index", range(4))
def test_hold_report_names_a_newer_profile_primary_cause(fabricated_outer_run, monkeypatch, index):
    kind, code = _named_refusals()[index]; h = fabricated_outer_run; _fabricated_blocked_hold(h, monkeypatch)
    held = outer._PRESERVATION_HOLD[h.op]
    outer._PRESERVATION_HOLD[h.op] = (*held[:4], kind("REFUSED: " + code), held[5])
    outer._remember_preservation_failure(h.op, kind("REFUSED: " + code))
    detail = outer._hold_diagnostics(h.op)
    assert detail["original_failure"]["fixed_diagnostic"]["contract_code"] == code
    assert code in [item["contract_code"] for item in detail["preservation_failures"]["fixed_diagnostics"]]


def test_stage_raises_the_first_failure_not_its_lowest_slot_consequence(operation, monkeypatch):
    h = operation; entered, first = threading.Barrier(2), threading.Event()
    def worker(slot):
        entered.wait(timeout=5)
        if slot == 1:
            transport._latch(h.op); raise OSError(28, "original cause")
        while not first.is_set(): first.wait(.01)
        raise RuntimeError("consequence of the latch")
    monkeypatch.setattr(outer, "_receive_worker", worker)
    class Pool(ThreadPoolExecutor):
        def submit(self, function, slot):
            future = super().submit(function, slot)
            if slot == 1: future.add_done_callback(lambda unused: threading.Timer(.05, first.set).start())
            return future
    monkeypatch.setattr(outer, "ThreadPoolExecutor", Pool)
    with pytest.raises(OSError, match="original cause"): outer._run_worker_stage(h.op, (0, 1), worker)
    assert len(outer._WORKER_RETAINED[h.op][3]) == 2


def test_stage_keeps_first_observed_failure_when_submit_returns_after_both_workers(operation, monkeypatch):
    h = operation
    release, callback_finished = threading.Event(), threading.Event()
    original = OSError(28, "original cause")
    consequence = RuntimeError("consequence of the latch")

    def worker(slot):
        if slot == 1:
            transport._latch(h.op)
            raise original
        assert release.wait(timeout=5)
        raise consequence

    class Pool(ThreadPoolExecutor):
        def submit(self, function, slot):
            future = super().submit(function, slot)
            if slot == 0:
                self.first_future = future
            else:
                self.first_future.add_done_callback(lambda unused: callback_finished.set())
                try:
                    assert future.exception(timeout=5) is original
                finally:
                    release.set()
                assert callback_finished.wait(timeout=5)
                assert self.first_future.exception() is consequence
            return future

    monkeypatch.setattr(outer, "_receive_worker", worker)
    monkeypatch.setattr(outer, "ThreadPoolExecutor", Pool)
    with pytest.raises(OSError) as caught:
        outer._run_worker_stage(h.op, (0, 1), worker)
    assert caught.value is original
    assert h.op in transport._FAILED
    assert outer._WORKER_RETAINED[h.op][3] == (consequence, original)


def test_source_worker_preparation_refuses_at_the_actual_gate_before_any_work(monkeypatch):
    touched = []
    for owner, name in ((outer.native_main, "production_first_chunk_worker_role_binding"),
            (outer, "load_registered_closed_archive"), (outer, "production_source_registered")):
        monkeypatch.setattr(owner, name, lambda *args, **kwargs: touched.append(True))
    for start in (lambda: outer.prepare_production_source_worker(object()).__enter__(),
            lambda: next(outer.prepare_production_source_worker.__wrapped__(object()))):
        with pytest.raises(outer.source_scope.CountSourceAuthorityRefusal) as caught: start()
        assert outer.failure_summary(caught.value)["contract_code"] == "count_source_production_actual_pending"
    assert touched == []


def test_source_permission_is_consumed_once(monkeypatch):
    # Named toy issuance only: the registry cell stands in for the gated issuer.
    unused_issue, unused_binding, original, consume = outer._source_permission_factory()
    issued = dict(zip(original.__code__.co_freevars, original.__closure__))["issued"].cell_contents
    permission = object.__new__(outer.ProductionCountSourcePermission); anchor = (permission,)
    permission._anchor = anchor; issued[permission] = (anchor, None, None, None, object())
    monkeypatch.setitem(outer.__dict__, "_toy_context", None)
    exec("def _toy_context(consume, permission):\n return consume(permission)\n", outer.__dict__)
    toy = outer._toy_context
    with pytest.raises(outer.DurableCountCaptureRefusal): toy(consume, permission)
    monkeypatch.setattr(outer, "_SOURCE_OPERATION_CONTEXT_CODE", toy.__code__)
    assert toy(consume, permission) is issued[permission]
    with pytest.raises(outer.DurableCountCaptureRefusal, match="durable_source_spent"): toy(consume, permission)


def test_source_permission_reuses_only_the_original_begin_live_validation(monkeypatch):
    # This is a narrow fabricated getter/issuance seam, never a source grant.
    # The original joint case separately exercises the actual getters.
    live, command, opening = object(), object(), object()
    clock = SimpleNamespace(deadline=3600, check=lambda: None)
    lookup = []
    expected_begin = (command, live, opening)
    result = [expected_begin]

    def get_live(value):
        assert value is live
        lookup.append("live")
        return opening

    def get_begin(value):
        assert value is command
        assert get_live(live) is opening
        lookup.append("begin")
        return result[0]

    monkeypatch.setattr(outer.native_main, "production_source_live_opening_binding", get_live)
    monkeypatch.setattr(outer.native_main, "production_source_begin_binding", get_begin)
    unused_issue, binding, original, unused_consume = outer._source_permission_factory()
    issued = dict(zip(original.__code__.co_freevars, original.__closure__))["issued"].cell_contents
    permission = object.__new__(outer.ProductionCountSourcePermission)
    anchor = (permission, live, opening, command, expected_begin, *(None,) * 6, 3600, threading.RLock())
    permission._anchor = anchor
    issued[permission] = (anchor, None, clock)
    assert binding(permission) is anchor
    assert lookup == ["live", "begin"]

    result[0] = tuple(list(expected_begin))
    with pytest.raises(outer.DurableCountCaptureRefusal, match="durable_source_not_live"):
        binding(permission)
    result[0] = expected_begin
    with pytest.raises(outer.DurableCountCaptureRefusal, match="durable_source_changed"):
        binding(permission)
