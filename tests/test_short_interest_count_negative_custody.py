"""Explicit fake LIVE issuers/native filesystem; genuine private-file kernels.

Never creates an image, calls a source/key/provider or uses real kernel flags.
No fake observation in this module is actual wire/capture evidence.
"""
import _thread
import errno
import json
import os
from pathlib import Path
import socket
import stat
from types import SimpleNamespace

import pytest
pytest.importorskip("resource")
fcntl = pytest.importorskip("fcntl")

from data.hashing import canonical_json, hash_bytes, hash_payload
from scripts import short_interest_count_negative_custody as negative
from scripts import capture_short_interest_durable_counts as coordinator
import test_short_interest_count_durable_budget as budget_support
from test_short_interest_body_receipt_custody import kernel
from test_short_interest_new_metadata_custody import Clock


@pytest.fixture(autouse=True)
def isolated(monkeypatch):
    for name in ("_LEASES", "_STATES", "_STATE_PINS", "_ROOTS", "_STORED", "_HOLDS",
            "_SOURCES", "_SOURCE_PINS", "_FINAL_ISSUED", "_FINAL_PINS", "_FINAL_MINTS", "_AUTHORITY_PINS"):
        monkeypatch.setattr(negative, name, {})
    for name in ("_USED_OPERATIONS", "_ATTEMPTED", "_CORRUPT", "_BLOCKED", "_FINAL_ATTEMPTED"):
        monkeypatch.setattr(negative, name, set())
    for name in ("_PREPARED_LEASES", "_PREPARED_PINS", "_PREPARED_MINTS"): monkeypatch.setattr(negative, name, {})
    for name in ("_PREPARED_USED", "_PREPARED_CORRUPT"): monkeypatch.setattr(negative, name, set())
    for name in ("_PRODUCTION_PREPARED_LEASES","_PRODUCTION_PREPARED_PINS","_PRODUCTION_PREPARED_MINTS"):
        monkeypatch.setattr(negative,name,{})
    for name in ("_PRODUCTION_PREPARED_USED","_PRODUCTION_PREPARED_CORRUPT"):monkeypatch.setattr(negative,name,set())
    for name, value in (("_BUDGETS", {}), ("_TICKETS", {}), ("_LOCKS", {}), ("_FAILED", set()), ("_CONSUMED", set())):
        monkeypatch.setattr(negative.accounting, name, value)
    for name in ("_OPERATIONS", "_DRAINED", "_OBSERVATIONS", "_DRAIN_ORIGINS", "_DOWNGRADES"):
        monkeypatch.setattr(negative.transport, name, {})
    monkeypatch.setattr(negative.transport, "_FAILED", set())
    monkeypatch.setattr(coordinator, "_DIRECTORIES", {})
    def denied(*args, **kwargs): raise AssertionError("real network/kernel/source forbidden")
    monkeypatch.setattr(socket.socket, "connect", denied)
    monkeypatch.setattr(socket.socket, "connect_ex", denied)
    monkeypatch.setattr(negative.immutable.ctypes, "CDLL", denied)


@pytest.fixture
def prepared(monkeypatch, tmp_path):
    """Named PRE-BIRTH preparing issuers/native metadata, no budget is opened."""
    mount = tmp_path / "fictional-original-preparing-mount"; mount.mkdir(mode=0o700)
    fd = os.open(mount, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW); original_close = os.close
    info = os.fstat(fd); lock = _thread.RLock(); plan = object()
    session = object.__new__(coordinator.PreparedCountSession)
    source = (session, object(), object(), tuple(object() for unused in range(9)), plan, tmp_path,
        "c" * 40, "d" * 40, (), "e" * 64, lock, "2026-11-07T12:00:00Z", 0.0, object())
    session._anchor = session._identity = source
    operation = object.__new__(negative.transport.PreparingCountOperation)
    op = (operation, session, source, plan, tmp_path, "c" * 40, "d" * 40, "a" * 64,
        1, lock, negative.transport.PREPARING_PROTOCOL_SHA256, "b" * 64, object())
    operation._anchor = operation._identity = op
    volume = object.__new__(negative.storage.PreparingCountVolume); volume._anchor = volume._identity = (object(),)
    native = {"fsid": (123, 456), "owner": os.getuid(), "flags": 0x101000, "flags_ext": 0,
        "type": 24, "subtype": 0, "fstype": "apfs", "mounted_on": str(mount), "mounted_from": "/dev/disk77"}
    device_pin = (1, 2, info.st_dev, stat.S_IFBLK | 0o600, os.getuid(), os.getgid())
    origin = (volume, operation, mount, fd, negative._directory(info),
        (info.st_dev, info.st_ino, info.st_uid, info.st_gid), negative.storage._mount_identity(native),
        device_pin, volume._anchor, object())
    failed, calls, dup_calls = [False], [], []
    def source_binding(value):
        calls.append("session"); assert value is session
        if failed[0]: raise RuntimeError("fictional_preparing_failure")
        return source
    def operation_binding(value):
        calls.append("operation"); assert value is operation
        source_binding(session); return op
    def volume_origin(value, supplied_operation, supplied_session):
        calls.append("volume"); assert value is volume and supplied_operation is operation and supplied_session is session
        source_binding(session); return origin
    def native_read(supplied_fd):
        assert os.fstat(supplied_fd).st_ino == info.st_ino
        return dict(native)
    def node(device, mounted_device):
        assert device == "/dev/disk77" and mounted_device == info.st_dev
        return node_current[0]
    original_dup = os.dup
    def duplicate(value):
        assert value == fd; result = original_dup(value); dup_calls.append(result); return result
    def forbidden(*args, **kwargs): pytest.fail("PREPARING reached a budget/source/old LIVE API")
    node_current = [device_pin]
    monkeypatch.setattr(coordinator, "prepared_session_binding", source_binding)
    monkeypatch.setattr(coordinator, "prepared_session_boundary", lambda value: source_binding(value))
    monkeypatch.setattr(negative.transport, "preparing_operation_binding", operation_binding)
    monkeypatch.setattr(negative.storage, "prepared_preservation_volume_origin", volume_origin)
    monkeypatch.setattr(negative.storage, "_native_statfs", native_read)
    monkeypatch.setattr(negative.storage, "_node_pin", node)
    monkeypatch.setattr(os, "dup", duplicate)
    monkeypatch.setattr(negative.transport, "active_operation_binding", forbidden)
    monkeypatch.setattr(negative.accounting, "open_durable_count_budget", forbidden)
    monkeypatch.setattr(negative.accounting.DurableCountBudget, "reserve_start_slot", forbidden)
    monkeypatch.setattr(negative, "PREPARED_PRESERVATION_POLICY_SHA256", hash_payload(negative.prepared_preservation_policy()))
    value = SimpleNamespace(session=session, source=source, operation=operation, op=op, volume=volume,
        origin=origin, fd=fd, mount=mount, native=native, node=node_current, failed=failed, calls=calls, dup_calls=dup_calls)
    value.prepare = lambda: negative.prepare_prepared_preservation_lease(session, operation, volume)
    value.binding = lambda lease: negative.prepared_preservation_binding(lease, session, operation, volume)
    yield value
    for descriptor in (*dup_calls, fd):
        try: original_close(descriptor)
        except OSError: pass  # Fabricated fixtures may intentionally close one.


@pytest.fixture
def production(monkeypatch,tmp_path):
    """Named production issuers/native metadata; genuine tmp RO FD, no budget/Main."""
    mount=tmp_path/"fictional-original-production-mount";mount.mkdir(mode=0o700)
    fd=os.open(mount,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW);original_close=os.close
    info=os.fstat(fd);lock=_thread.RLock();plan=object()
    session=object.__new__(coordinator.ProductionPreparedCountSession)
    source=(session,object(),object(),tuple(object() for unused in range(9)),plan,tmp_path,
        "c"*40,"d"*40,(),"e"*64,lock,"2026-11-07T12:00:00Z",10.0,object())
    session._anchor=session._identity=source
    operation=object.__new__(negative.transport.ProductionPreparingCountOperation)
    op=(operation,session,source,plan,tmp_path,"c"*40,"d"*40,"a"*64,1,lock,
        negative.transport.PRODUCTION_PREPARING_PROTOCOL_SHA256,"b"*64,object())
    operation._anchor=operation._identity=op
    volume=object.__new__(negative.storage.ProductionPreparingCountVolume);volume._anchor=volume._identity=(object(),)
    native={"fsid":(123,456),"owner":os.getuid(),"flags":0x101000,"flags_ext":0,
        "type":24,"subtype":0,"fstype":"apfs","mounted_on":str(mount),"mounted_from":"/dev/disk77"}
    device=(1,2,info.st_dev,stat.S_IFBLK|0o600,os.getuid(),os.getgid());node_current=[device]
    origin=(volume,operation,mount,fd,negative._directory(info),(info.st_dev,info.st_ino,info.st_uid,info.st_gid),
        negative.storage._mount_identity(native),device,volume._anchor,object())
    failed,calls,dup_calls=[False],[],[]
    def source_binding(value):
        calls.append("session");assert value is session
        if failed[0]:raise RuntimeError("fictional_production_source_failure")
        return source
    def operation_binding(value):
        calls.append("operation");assert value is operation;source_binding(session);return op
    def volume_origin(value,supplied_operation,supplied_session):
        calls.append("volume");assert value is volume and supplied_operation is operation and supplied_session is session
        source_binding(session);return origin
    def native_read(supplied_fd):
        assert os.fstat(supplied_fd).st_ino==info.st_ino;return dict(native)
    def node(value,mounted_device):
        assert value=="/dev/disk77" and mounted_device==info.st_dev;return node_current[0]
    original_dup=os.dup
    def duplicate(value):
        assert value==fd;result=original_dup(value);dup_calls.append(result);return result
    def forbidden(*args,**kwargs):pytest.fail("production preparation reached default/LIVE/budget/source API")
    monkeypatch.setattr(coordinator,"production_prepared_session_binding",source_binding)
    monkeypatch.setattr(coordinator,"production_prepared_session_boundary",lambda value:source_binding(value))
    monkeypatch.setattr(negative.transport,"production_preparing_operation_binding",operation_binding)
    monkeypatch.setattr(negative.storage,"production_prepared_preservation_volume_origin",volume_origin)
    monkeypatch.setattr(negative.storage,"_native_statfs",native_read);monkeypatch.setattr(negative.storage,"_node_pin",node)
    monkeypatch.setattr(os,"dup",duplicate)
    for name in ("active_operation_binding","preparing_operation_binding"):monkeypatch.setattr(negative.transport,name,forbidden)
    monkeypatch.setattr(negative.accounting,"open_durable_count_budget",forbidden)
    monkeypatch.setattr(negative.accounting.DurableCountBudget,"reserve_start_slot",forbidden)
    monkeypatch.setattr(negative,"PRODUCTION_PREPARED_PRESERVATION_POLICY_SHA256",hash_payload(negative.production_prepared_preservation_policy()))
    value=SimpleNamespace(session=session,source=source,operation=operation,op=op,volume=volume,origin=origin,
        fd=fd,mount=mount,native=native,node=node_current,failed=failed,calls=calls,dup_calls=dup_calls)
    value.prepare=lambda:negative.prepare_production_prepared_preservation_lease(session,operation,volume)
    value.binding=lambda lease:negative.production_prepared_preservation_binding(lease,session,operation,volume)
    yield value
    for descriptor in (*dup_calls,fd):
        try:original_close(descriptor)
        except OSError:pass


def test_production_negative_original12_is_distinct_and_has_zero_source_or_conversion_rights(production):
    h=production;lease=h.prepare();anchor=h.binding(lease)
    assert type(lease) is negative.ProductionPreparedPreservationLease and len(anchor)==12
    assert anchor[1] is h.session and anchor[2] is h.source and anchor[3] is h.operation and anchor[4] is h.op
    assert anchor[5] is h.volume and anchor[6] is h.origin and anchor[7][0]==h.dup_calls[0] and len(h.dup_calls)==1
    assert anchor is h.binding(lease) and not list(h.mount.iterdir())
    for action in (lambda:negative.preservation_binding(lease),lambda:negative.finalize_failed_chunk(lease),
            lambda:negative.preserve_failed_observation(lease,object())):
        with pytest.raises(negative.NegativePreservationRefusal):action()
    assert not negative._LEASES and not negative._PREPARED_LEASES and not negative._FINAL_ISSUED
    with pytest.raises(negative.NegativePreservationRefusal):h.prepare()
    assert len(h.dup_calls)==1


def test_production_negative_own_ROFD_survives_failed_closed_source_without_expired_callbacks(production):
    h=production;lease=h.prepare();anchor=h.binding(lease)
    h.failed[0]=True;os.close(h.fd)
    with pytest.raises(RuntimeError):negative.transport.production_preparing_operation_binding(h.operation)
    before=tuple(h.calls)
    assert h.binding(lease) is anchor and tuple(h.calls)==before
    assert h.failed[0] is True and anchor[7][0]!=h.fd and os.fstat(anchor[7][0]).st_ino==h.mount.stat().st_ino


@pytest.mark.parametrize("change",("checker","require"))
def test_production_negative_original_rejection_functions_cannot_be_rebound(production,monkeypatch,change):
    h=production;lease=h.prepare();name="_check_code" if change=="checker" else "require";original=getattr(negative,name)
    monkeypatch.setattr(negative,name,lambda *args:None)
    with pytest.raises(negative.NegativePreservationRefusal):h.binding(lease)
    monkeypatch.setattr(negative,name,original)
    with pytest.raises(negative.NegativePreservationRefusal):h.binding(lease)
    assert lease in negative._PRODUCTION_PREPARED_CORRUPT


@pytest.mark.parametrize("change",("anchor","issuer_clone","default","mode","descriptor","name_inode","native_flags","device"))
def test_production_negative_originals_never_adopt_or_clear_a_failure(production,change):
    h=production;lease=h.prepare();anchor=h.binding(lease);fd=anchor[7][0]
    if change=="anchor":lease._anchor=lease._identity=tuple(list(anchor))
    elif change=="issuer_clone":negative._PRODUCTION_PREPARED_LEASES[lease]=tuple(list(anchor))
    elif change=="default":
        with pytest.raises(negative.NegativePreservationRefusal):negative.prepared_preservation_binding(lease,h.session,h.operation,h.volume)
    elif change=="mode":h.mount.chmod(0o755)
    elif change=="descriptor":fcntl.fcntl(fd,fcntl.F_SETFD,anchor[7][2]^fcntl.FD_CLOEXEC)
    elif change=="name_inode":h.mount.rename(h.mount.with_name("retained-original"));h.mount.mkdir(mode=0o700)
    elif change=="native_flags":h.native["flags"]|=negative.storage.MNT_RDONLY
    else:h.node[0]=(999,*h.node[0][1:])
    with pytest.raises(negative.NegativePreservationRefusal):h.binding(lease)
    lease._anchor=lease._identity=anchor;negative._PRODUCTION_PREPARED_LEASES[lease]=anchor
    with pytest.raises(negative.NegativePreservationRefusal):h.binding(lease)


def test_prepared_negative_retains_one_original_independent_ROFD_without_budget_or_publication(prepared):
    h = prepared; legacy = hash_payload(negative.policy()); lease = h.prepare(); anchor = h.binding(lease)
    assert type(lease) is negative.PreparedPreservationLease and len(anchor) == 12
    assert anchor[1] is h.session and anchor[2] is h.source and anchor[3] is h.operation and anchor[4] is h.op
    assert anchor[5] is h.volume and anchor[6] is h.origin and len(h.dup_calls) == 1
    assert anchor[7][0] != h.fd and os.fstat(anchor[7][0]).st_ino == os.fstat(h.fd).st_ino
    assert h.binding(lease) is anchor and hash_payload(negative.policy()) == legacy
    assert not negative._LEASES and not negative._STORED and not negative._FINAL_ISSUED
    assert not list(h.mount.iterdir())
    with pytest.raises(negative.NegativePreservationRefusal): negative.prepare_prepared_preservation_lease(h.session,h.operation,h.volume)
    assert len(h.dup_calls) == 1


def test_prepared_negative_retention_survives_source_session_failure_without_callbacks_or_reset(prepared):
    h = prepared; lease = h.prepare(); anchor = h.binding(lease)
    h.failed[0] = True
    with pytest.raises(RuntimeError, match="fictional_preparing_failure"):
        negative.transport.preparing_operation_binding(h.operation)
    before = tuple(h.calls)
    assert h.binding(lease) is anchor and tuple(h.calls) == before
    assert h.failed[0] is True and lease not in negative._PREPARED_CORRUPT
    assert anchor[6] is h.origin and anchor[7][0] == h.dup_calls[0]


def test_prepared_negative_old_observation_and_finalization_APIs_categorically_refuse(prepared):
    h = prepared; lease = h.prepare()
    for call in (lambda: negative.preservation_binding(lease), lambda: negative.finalize_failed_chunk(lease),
            lambda: negative.preserve_failed_observation(lease,object())):
        with pytest.raises(negative.NegativePreservationRefusal): call()
    assert not negative._STORED and not negative._FINAL_ISSUED and not list(h.mount.iterdir())


def test_prepared_original_checker_rebinding_refuses_and_permanently_latches(prepared,monkeypatch):
    h = prepared; lease = h.prepare(); checker = negative._check_code
    monkeypatch.setattr(negative,"_check_code",lambda pins:None)
    with pytest.raises(negative.NegativePreservationRefusal,match="negative_original_code_changed"): h.binding(lease)
    monkeypatch.setattr(negative,"_check_code",checker)
    with pytest.raises(negative.NegativePreservationRefusal): h.binding(lease)
    assert lease in negative._PREPARED_CORRUPT


def test_prepared_negative_require_rebinding_refuses_and_permanently_latches(prepared,monkeypatch):
    h=prepared;lease=h.prepare();original=negative.require
    monkeypatch.setattr(negative,"require",lambda *args:None)
    with pytest.raises(negative.NegativePreservationRefusal):h.binding(lease)
    monkeypatch.setattr(negative,"require",original)
    with pytest.raises(negative.NegativePreservationRefusal):h.binding(lease)
    assert lease in negative._PREPARED_CORRUPT


@pytest.mark.parametrize("change",("session","operation","volume","lease_anchor","origin_anchor","issuer_clone"))
def test_prepared_negative_original_anchors_cannot_be_rebound_or_copied(prepared,change):
    h=prepared;lease=h.prepare();anchor=h.binding(lease)
    if change=="session":h.session._anchor=h.session._identity=tuple(list(h.source))
    elif change=="operation":h.operation._anchor=h.operation._identity=tuple(list(h.op))
    elif change=="volume":h.volume._anchor=h.volume._identity=(object(),)
    elif change=="lease_anchor":lease._anchor=lease._identity=tuple(list(anchor))
    elif change=="origin_anchor":lease._anchor=lease._identity=anchor[:6]+(tuple(list(h.origin)),)+anchor[7:]
    else:negative._PREPARED_LEASES[lease]=tuple(list(anchor))
    with pytest.raises(negative.NegativePreservationRefusal):h.binding(lease)
    lease._anchor=lease._identity=anchor;h.session._anchor=h.session._identity=h.source
    h.operation._anchor=h.operation._identity=h.op;h.volume._anchor=h.volume._identity=h.origin[8]
    negative._PREPARED_LEASES[lease]=anchor
    with pytest.raises(negative.NegativePreservationRefusal):h.binding(lease)


@pytest.mark.parametrize("change",("closed_FD","status","descriptor","mode","name_inode","native_flags","device"))
def test_prepared_negative_physical_drift_latches_without_rebaseline(prepared,change):
    h=prepared;lease=h.prepare();anchor=h.binding(lease);fd=anchor[7][0]
    if change=="closed_FD":os.close(fd)
    elif change=="status":fcntl.fcntl(fd,fcntl.F_SETFL,anchor[7][1]^os.O_NONBLOCK)
    elif change=="descriptor":fcntl.fcntl(fd,fcntl.F_SETFD,anchor[7][2]^fcntl.FD_CLOEXEC)
    elif change=="mode":h.mount.chmod(0o755)
    elif change=="name_inode":h.mount.rename(h.mount.with_name("retained-original"));h.mount.mkdir(mode=0o700)
    elif change=="native_flags":h.native["flags"]|=negative.storage.MNT_RDONLY
    else:h.node[0]=(999,*h.node[0][1:])
    with pytest.raises((negative.NegativePreservationRefusal,OSError)):h.binding(lease)
    assert lease in negative._PREPARED_CORRUPT and lease._anchor is anchor
    with pytest.raises(negative.NegativePreservationRefusal):h.binding(lease)


@pytest.fixture
def h(monkeypatch, tmp_path, request):
    if getattr(request, "param", None) == "negative8":
        unused, unused2, plan = budget_support.support.genuine_exposure_plan(monkeypatch)
        monkeypatch.setattr(negative.accounting, "_EXPECTED_SOURCE_PROFILE", negative.accounting._source_profile())
    else: plan = budget_support.genuine_plan(monkeypatch)
    budget = negative.accounting.open_durable_count_budget(plan)
    mount = tmp_path / "original-mount"; mount.mkdir(mode=0o700)
    fd = os.open(mount, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    info = os.fstat(fd); root_pin = info.st_dev, info.st_ino, info.st_uid, stat.S_IMODE(info.st_mode)
    root_identity = info.st_dev, info.st_ino, info.st_uid, info.st_gid
    native = {"fsid": (123, 456), "owner": os.getuid(), "flags": 0x101000, "flags_ext": 0,
        "type": 24, "subtype": 0, "fstype": "apfs", "mounted_on": str(mount), "mounted_from": "/dev/disk77"}
    device_pin = 1, 2, info.st_dev, stat.S_IFBLK | 0o600, os.getuid(), os.getgid()
    op = object.__new__(negative.transport.CountCaptureOperation)
    op_anchor = op, budget, plan, budget.budget_identity, 1, "a" * 64, "b" * 64, tmp_path, "c" * 40, "d" * 40, plan.sha256, _thread.RLock(), object(), object()
    op._anchor = op._identity = op_anchor
    negative.transport._OPERATIONS[op] = op_anchor, ("LIVE", (), (), (), None, None)
    volume = object.__new__(negative.storage.CountResponseVolume)
    volume._anchor = volume._identity = (object(),)
    origin = volume, op, mount, fd, root_pin, root_identity, negative.storage._mount_identity(native), device_pin, volume._anchor, object()
    active_calls, accessor_calls, failed, wire_block = [], [], [False], [None]
    def active(value):
        active_calls.append(value)
        assert not failed[0], "normal source/operation guard used after failure"
        assert value is op
        return op_anchor
    def accessor(supplied, operation):
        accessor_calls.append(supplied)
        assert not failed[0], "normal LIVE volume accessor used after failure"
        assert supplied is volume and operation is op
        return origin
    def native_read(supplied_fd):
        assert os.fstat(supplied_fd).st_ino == info.st_ino
        return dict(native)
    def node(device, mount_device):
        assert device == "/dev/disk77" and mount_device == info.st_dev
        return device_pin
    monkeypatch.setattr(negative.transport, "active_operation_binding", active)
    monkeypatch.setattr(negative.storage, "preservation_volume_origin", accessor)
    monkeypatch.setattr(negative.storage, "_native_statfs", native_read)
    monkeypatch.setattr(negative.storage, "_node_pin", node)
    monkeypatch.setattr(negative.transport, "unqualified_preservation_blocker", lambda obs: wire_block[0], raising=False)
    monkeypatch.setattr(negative, "PRESERVATION_POLICY_SHA256", hash_payload(negative.policy()))
    clock = Clock()
    def lease(): return negative._prepare_original_preservation_lease(op, volume, monotonic=clock, sleep=clock.sleep)
    def emit(raw=b"SYNTHETIC_PRIVATE_PREFIX", *, position=5, qualified=False, status=200):
        ticket = budget.reserve_start_slot(position)
        ticket_origin = negative.accounting.ticket_binding(ticket)
        cls = negative.transport.HttpObservation if qualified else negative.transport.UnqualifiedHttpObservation
        obs = object.__new__(cls)
        observed = obs, op, ticket, object(), object(), ticket_origin[8], "e" * 64, op_anchor[5], True, status, raw, "application/json", "2026-10-27T12:00:00Z", None, "f" * 64, object()
        obs._anchor = obs._identity = observed
        (negative.transport._OBSERVATIONS if qualified else negative.transport._DRAINED)[obs] = observed
        state = negative.transport._OPERATIONS[op][1]
        negative.transport._OPERATIONS[op] = op_anchor, (state[0], (*state[1], ticket), (), (*state[3], obs), None, None)
        return obs
    def fail(): failed[0] = True; negative.transport._FAILED.add(op)
    value = SimpleNamespace(op=op, anchor=op_anchor, budget=budget, volume=volume, origin=origin, mount=mount,
        original_fd=fd, lease=lease, emit=emit, fail=fail, failed=failed, clock=clock,
        native=native, active_calls=active_calls, accessor_calls=accessor_calls, wire_block=wire_block)
    real_close = os.close
    try: yield value
    finally:
        # Test-only lifetime release. Production deliberately exposes no close.
        descriptors = {fd, *(row[5] for row in negative._LEASES.values()),
            *(row[0] for row in negative._ROOTS.values())}
        for descriptor in descriptors:
            try: real_close(descriptor)
            except OSError: pass


def test_frozen_policy_has_false_authority_and_rejects_missing_registration(monkeypatch):
    value = negative.policy()
    assert value["maximum_attempts"] == 528 and value["maximum_body_bytes"] == 2097152
    assert value["maximum_metadata_bytes"] == 1024 and value["maximum_leases"] == 133
    assert negative.PRESERVATION_POLICY_SHA256 == hash_payload(value)
    negative._registered()
    monkeypatch.setattr(negative, "PRESERVATION_POLICY_SHA256", "PENDING")
    with pytest.raises(negative.NegativePreservationRefusal, match="registration_pending"): negative._registered()
    for name in ("HTTP_authority", "retry_authority", "budget_release_authority", "source_admitted", "ready_for_backtest"):
        assert value["authority"][name] is False


def test_live_lease_duplicates_original_mount_before_claim_and_survives_original_teardown(h, kernel):
    lease = h.lease(); owned_fd = lease._anchor[5]
    assert owned_fd != h.original_fd and os.fstat(owned_fd).st_ino == h.origin[4][1]
    assert fcntl.fcntl(owned_fd, fcntl.F_GETFL) & os.O_ACCMODE == os.O_RDONLY
    assert len(h.accessor_calls) == 2 and not hasattr(lease, "close")
    obs = h.emit(); state = h.budget._state
    os.close(h.original_fd); h.original_fd = -1
    h.fail(); calls = len(h.active_calls), len(h.accessor_calls)
    report = negative.preserve_failed_observation(lease, obs)
    assert report["status"] == "negative_quarantine_incomplete_process_must_remain_alive" and report["requires_process_hold"]
    assert not report["final_negative_manifest_issued"]
    assert report["verified_durable_negative_attempts"] == 1 and report["original_mount_FD_retained"]
    assert (len(h.active_calls), len(h.accessor_calls)) == calls and h.budget._state is state
    files = sorted((h.mount / "quarantine" / "000001" / "pair").iterdir())
    assert len(files) == 2 and any(path.read_bytes() == b"SYNTHETIC_PRIVATE_PREFIX" for path in files)
    assert len(kernel.calls) == 2


def test_maximum_body_full_postclose_audit_does_not_use_old_1024_reader(h, kernel):
    lease = h.lease(); raw = b"S" * 2097152; obs = h.emit(raw); h.fail()
    report = negative.preserve_failed_observation(lease, obs)
    assert report["verified_durable_negative_attempts"] == 1 and report["requires_process_hold"]
    assert (h.mount / "quarantine/000001/pair" / negative.primitive.BODY_NAME).read_bytes() == raw
    assert negative.preservation_binding(lease)["requires_process_hold"]
    assert negative.creator.MAXIMUM_BYTES == 1024


def test_all_dispatched_tickets_must_persist_before_process_hold_can_end(h, kernel):
    lease = h.lease(); first = h.emit(); second = h.emit(position=6); h.fail()
    report = negative.preserve_failed_observation(lease, first)
    assert report["requires_process_hold"] and report["pending_already_started_attempts"] == 1
    assert report["verified_durable_negative_attempts"] == 1 and not report["blockers"]
    report = negative.preserve_failed_observation(lease, second)
    assert report["requires_process_hold"] and report["pending_already_started_attempts"] == 0
    assert not report["final_negative_manifest_issued"]
    assert report["verified_durable_negative_attempts"] == 2 and len(kernel.calls) == 4


def test_dispatch_drain_gap_before_observation_append_still_requires_live_process(h, kernel):
    lease = h.lease(); ticket = h.budget.reserve_start_slot(5)
    state = negative.transport._OPERATIONS[h.op][1]
    negative.transport._OPERATIONS[h.op] = h.anchor, (state[0], (ticket,), (), (), None, None)
    h.fail(); report = negative.preservation_binding(lease)
    assert report["requires_process_hold"] and report["pending_already_started_attempts"] == 1
    assert not kernel.calls and report["original_mount_FD_retained"]


@pytest.mark.parametrize("raw", [None, b""])
def test_no_body_has_only_small_metadata_full_page_unreleased_and_no_empty_pair(h, kernel, raw):
    lease = h.lease(); obs = h.emit(raw, status=None); before = h.budget._state; h.fail()
    report = negative.preserve_failed_observation(lease, obs)
    assert report["requires_process_hold"] and h.budget._state is before and not negative.accounting._CONSUMED
    files = tuple((h.mount / "quarantine/000001/metadata").iterdir())
    assert len(files) == 1 and 0 < files[0].stat().st_size <= 1024
    assert not (h.mount / "quarantine/000001/pair").exists() and len(kernel.calls) == 1


def test_failed_budget_and_source_guards_are_not_reset_or_reentered(h, kernel):
    lease = h.lease(); obs = h.emit(); h.fail(); negative.accounting._FAILED.add(h.budget)
    report = negative.preserve_failed_observation(lease, obs)
    assert report["requires_process_hold"] and h.op in negative.transport._FAILED
    assert h.budget in negative.accounting._FAILED and not negative.accounting._CONSUMED


def test_prior_qualified_result_must_be_original_downgrade_not_a_cast(h, kernel):
    lease = h.lease(); original = h.emit(qualified=True); h.fail()
    downgraded = negative.transport.downgrade_http_observation_for_preservation(original)
    result = negative.preserve_failed_observation(lease, downgraded)
    assert result["requires_process_hold"] and negative._HOLDS[lease][0] is downgraded
    assert negative.transport.drained_http_observation_binding(downgraded)[10] is original._anchor[10]


@pytest.mark.parametrize("value", [True, {}, b"secret", "complete"])
def test_caller_payload_bool_bytes_or_status_can_never_publish(h, kernel, value):
    lease = h.lease(); h.fail()
    report = negative.preserve_failed_observation(lease, value)
    assert report["requires_process_hold"] and report["verified_durable_negative_attempts"] == 0
    assert not negative._HOLDS.get(lease) and not kernel.calls and not (h.mount / "quarantine").exists()


def test_reflected_unqualified_observation_without_original_registry_cannot_publish(h, kernel):
    lease = h.lease(); original = h.emit(); h.fail()
    forged = object.__new__(negative.transport.UnqualifiedHttpObservation)
    forged._anchor = forged._identity = original._anchor
    result = negative.preserve_failed_observation(lease, forged)
    assert result["requires_process_hold"] and not negative._HOLDS.get(lease) and not kernel.calls


def test_unknown_native_partial_chain_is_a_blocker_not_lossless_prefix_claim(h, kernel):
    lease = h.lease(); obs = h.emit(); h.fail(); h.wire_block[0] = "native_partial_chain_unproven"
    result = negative.preserve_failed_observation(lease, obs)
    assert result["requires_process_hold"] and result["verified_durable_negative_attempts"] == 0
    assert negative._HOLDS[lease] == (obs,) and not kernel.calls
    assert os.fstat(lease._anchor[5]).st_ino == h.origin[4][1]


def test_no_failed_operation_no_negative_activation(h, kernel):
    lease = h.lease(); obs = h.emit()
    result = negative.preserve_failed_observation(lease, obs)
    assert result["requires_process_hold"] and result["blockers"][0]["contract_code"] == "negative_failed_operation_required"
    assert not kernel.calls


def test_each_original_ticket_is_once_only_and_duplicate_hold_is_bounded(h, kernel):
    lease = h.lease(); obs = h.emit(); h.fail()
    assert negative.preserve_failed_observation(lease, obs)["verified_durable_negative_attempts"] == 1
    for unused in range(10): result = negative.preserve_failed_observation(lease, obs)
    assert result["requires_process_hold"] and result["originally_closed_negative_attempts"] == 1
    assert len(negative._HOLDS[lease]) == 1 and len(negative._STATE_PINS[lease][2]) == 1 and len(kernel.calls) == 2


@pytest.mark.parametrize("change", ["native", "volume_anchor", "fd", "mask"])
def test_changed_native_root_or_runtime_policy_refuses_before_new_inode(h, kernel, monkeypatch, change):
    lease = h.lease(); obs = h.emit(); h.fail()
    if change == "native": h.native["flags"] = 0
    elif change == "volume_anchor": h.volume._anchor = (object(),)
    elif change == "fd": os.close(lease._anchor[5])
    else: monkeypatch.setattr(negative.storage, "MNT_DONTBROWSE", 0)
    result = negative.preserve_failed_observation(lease, obs)
    assert result["requires_process_hold"] and not kernel.calls and not (h.mount / "quarantine").exists()
    assert negative._HOLDS[lease] == (obs,)


def test_own_inmemory_code_change_is_not_adopted_and_keeps_original_FD_raw(h, kernel, monkeypatch):
    lease = h.lease(); obs = h.emit(); h.fail()
    monkeypatch.setattr(negative, "_audit_files", lambda *args: None)
    result = negative.preserve_failed_observation(lease, obs)
    assert result["requires_process_hold"] and not kernel.calls and negative._HOLDS[lease] == (obs,)
    assert result["blockers"][0]["contract_code"] == "negative_original_code_changed"


def test_replacing_code_checker_itself_cannot_skip_original_frozen_check(h, kernel, monkeypatch):
    lease = h.lease(); obs = h.emit(); h.fail()
    monkeypatch.setattr(negative, "_check_code", lambda *args: None)
    result = negative.preserve_failed_observation(lease, obs)
    assert result["requires_process_hold"] and not kernel.calls
    assert result["blockers"][0]["contract_code"] == "negative_original_code_changed"


def test_changed_wire_blocker_is_refused_before_invoking_the_replacement(h, kernel, monkeypatch):
    lease = h.lease(); obs = h.emit(); h.fail(); invoked = []
    def replacement(value): invoked.append(value); return None
    monkeypatch.setattr(negative.transport, "unqualified_preservation_blocker", replacement)
    result = negative.preserve_failed_observation(lease, obs)
    assert result["requires_process_hold"] and not invoked and not kernel.calls
    assert negative._HOLDS[lease] == (obs,)


def test_missing_fixed_wire_blocker_prevents_lease_before_claim_key_or_dup(h, kernel, monkeypatch):
    monkeypatch.setattr(negative.transport, "unqualified_preservation_blocker", None)
    with pytest.raises(negative.NegativePreservationRefusal, match="wire_blocker_pending"): h.lease()
    assert not negative._LEASES and not h.accessor_calls and not kernel.calls


def test_equal_reconstructed_volume_origin_is_not_an_original_live_issuer(h, kernel, monkeypatch):
    monkeypatch.setattr(negative.storage, "preservation_volume_origin", lambda volume, op: tuple(list(h.origin)))
    with pytest.raises(negative.NegativePreservationRefusal, match="original_volume_changed"): h.lease()
    assert not kernel.calls
    for anchor in negative._LEASES.values():
        with pytest.raises(OSError): os.fstat(anchor[5])


def test_oversized_opaque_prefix_is_retained_without_truncating_or_extra_namespace(h, kernel):
    lease = h.lease(); raw = b"x" * (2097152 + 1); obs = h.emit(raw); h.fail()
    result = negative.preserve_failed_observation(lease, obs)
    assert result["requires_process_hold"] and negative._HOLDS[lease][0]._anchor[10] is raw
    assert not kernel.calls and not (h.mount / "quarantine").exists()


def test_caller_state_reset_cannot_clear_blocker_or_original_observation(h, kernel):
    lease = h.lease(); obs = h.emit(); h.fail(); h.wire_block[0] = "native_partial_chain_unproven"
    negative.preserve_failed_observation(lease, obs)
    negative._STATES[lease] = (), (), ()
    h.wire_block[0] = None
    report = negative.preservation_binding(lease)
    assert report["requires_process_hold"] and negative._HOLDS[lease] == (obs,)
    assert not kernel.calls and os.fstat(lease._anchor[5]).st_ino == h.origin[4][1]


def test_existing_quarantine_or_failed_inode_is_never_adopted_or_retried(h, kernel):
    lease = h.lease(); obs = h.emit(); h.fail()
    directory = h.mount / "quarantine"; directory.mkdir(mode=0o700)
    (directory / "preserve-me").write_bytes(b"OLD_UNQUALIFIED")
    report = negative.preserve_failed_observation(lease, obs)
    assert report["requires_process_hold"] and (directory / "preserve-me").read_bytes() == b"OLD_UNQUALIFIED"
    assert not kernel.calls and len(negative._ATTEMPTED) == 1


def test_substituted_quarantine_FD_cannot_create_an_inode_outside_original_volume(h, kernel):
    lease = h.lease(); first, second = h.emit(), h.emit(position=6); h.fail()
    negative.preserve_failed_observation(lease, first)
    foreign = h.mount.parent / "foreign-directory"; foreign.mkdir(mode=0o700)
    foreign_fd = os.open(foreign, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try: os.dup2(foreign_fd, negative._ROOTS[lease][0])
    finally: os.close(foreign_fd)
    report = negative.preserve_failed_observation(lease, second)
    assert report["requires_process_hold"] and not tuple(foreign.iterdir())
    assert report["original_mount_FD_retained"] and negative._HOLDS[lease] == (first, second)


def test_pre_registration_code_pin_failure_closes_only_unreturned_duplicate(h, kernel, monkeypatch):
    real_dup = os.dup; copies = []
    def duplicate(fd):
        copied = real_dup(fd); copies.append(copied); return copied
    def refused(): raise OSError(errno.EMFILE, "PRIVATE_SECRET")
    monkeypatch.setattr(negative.os, "dup", duplicate)
    monkeypatch.setattr(negative, "_code_pins", refused)
    with pytest.raises(OSError): h.lease()
    assert len(copies) == 1 and not negative._LEASES
    with pytest.raises(OSError): os.fstat(copies[0])
    assert os.fstat(h.original_fd).st_ino == h.origin[4][1]


def test_failed_small_metadata_inode_is_spent_preserved_and_cannot_be_retried(h, kernel, monkeypatch):
    real_sync = os.fsync; fault = [False]
    def sync(fd):
        if fault[0]: raise OSError(errno.EIO, "PRIVATE_SECRET")
        return real_sync(fd)
    monkeypatch.setattr(negative.os, "fsync", sync)
    lease = h.lease(); obs = h.emit(None, status=None); h.fail(); fault[0] = True
    result = negative.preserve_failed_observation(lease, obs)
    path = h.mount / "quarantine/000001/metadata" / negative.RECEIPT_NAME
    original = path.read_bytes()
    assert result["requires_process_hold"] and result["blockers"][0]["errno_name"] == "EIO"
    fault[0] = False
    again = negative.preserve_failed_observation(lease, obs)
    assert again["requires_process_hold"] and path.read_bytes() == original and not kernel.calls


def test_blocked_errno_retains_original_bytes_and_fd_without_a_release_API(h, kernel, monkeypatch):
    # Fault exists before the lease code freeze; only its trigger changes.
    real_write = os.write; fault = [False]
    def write(fd, raw):
        if fault[0]: raise OSError(errno.ENOSPC, "PRIVATE_PATH_SECRET")
        return real_write(fd, raw)
    monkeypatch.setattr(negative.os, "write", write)
    lease = h.lease(); obs = h.emit(); h.fail(); fault[0] = True
    result = negative.preserve_failed_observation(lease, obs)
    assert result["requires_process_hold"] and result["blockers"][0]["errno_name"] == "ENOSPC"
    assert "SECRET" not in str(result) and negative._HOLDS[lease][0]._anchor[10] == b"SYNTHETIC_PRIVATE_PREFIX"
    assert result["original_mount_FD_retained"] and not hasattr(lease, "close")


def test_fixed_blocker_projection_never_formats_hostile_exception_values():
    class Hostile:
        def __str__(self): pytest.fail("secret formatting")
        def __repr__(self): pytest.fail("secret repr")
        def __eq__(self, unused): pytest.fail("secret comparison")
    class Error(Exception):
        def __getattribute__(self, unused): pytest.fail("secret property")
    for error in (Error(), negative.NegativePreservationRefusal(Hostile()), negative.NegativePreservationRefusal("SECRET")):
        assert negative.failure_summary(error)["contract_code"] is None


def source_file(h, relative, raw=b"SYNTHETIC_PARTIAL", *, original_directories=True):
    """Explicit fabricated source partial; never creates a semantic cap."""
    path = h.mount / relative
    for parent in reversed(path.parents):
        if parent == h.mount or h.mount not in parent.parents: continue
        if not parent.exists(): parent.mkdir(mode=0o700)
        if original_directories:
            rows = coordinator._DIRECTORIES.get(h.op, ())
            if not any(item[0] == parent for item in rows):
                coordinator._DIRECTORIES[h.op] = (*rows, (parent, negative._directory(parent.lstat())))
    fd = os.open(path, os.O_WRONLY | os.O_EXCL | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    try: os.write(fd, raw); os.fsync(fd)
    finally: os.close(fd)
    return path


def manifest(h):
    return json.loads((h.mount / "quarantine/closure" / negative.primitive.BODY_NAME).read_bytes())


@pytest.mark.parametrize("h", ["negative8"], indirect=True)
def test_negative_manifest_carries_original_permanent_exposure_without_changing_known_B3(h, kernel):
    plan = h.budget.plan; profile = plan.budget_profile(); baseline = plan._parts[1].public_summary()
    lease = h.lease(); h.fail(); before = h.budget._state
    report = negative.finalize_failed_chunk(lease)
    assert report["final_negative_manifest_issued"] and not report["requires_process_hold"]
    result = manifest(h)
    assert result["historical_START_debits"] == baseline["START_debits"]
    assert result["historical_charged_bytes"] == baseline["charged_response_bytes"]
    assert result["permanent_unknown_START_upper_debits"] == 8
    assert result["permanent_unknown_byte_debits"] == 8 * 2097152
    assert result["negative_exposure_sha256"] == plan.negative_exposure().sha256
    assert result["operative_initial_START_upper_bound"] == baseline["START_debits"] + 8
    assert result["operative_cumulative_byte_upper_bound"] == profile["initial_byte_upper_bound"]
    assert result["current_full_page_reservations"] == 0 and h.budget._state is before
    assert result["source_contexts_closed"] is result["process_closed"] is False


@pytest.mark.parametrize("h", ["negative8"], indirect=True)
def test_failed_negative_path_keeps_new_full_pages_and_the_permanent_floor(h, kernel):
    profile = h.budget.plan.budget_profile(); lease = h.lease(); observed = h.emit(); before = h.budget._state
    h.fail(); negative.preserve_failed_observation(lease, observed)
    report = negative.finalize_failed_chunk(lease)
    assert report["final_negative_manifest_issued"] and not report["requires_process_hold"]
    result = manifest(h)
    assert result["current_full_page_reservations"] == 2097152
    assert result["operative_cumulative_byte_upper_bound"] == profile["initial_byte_upper_bound"] + 2097152
    assert result["permanent_unknown_byte_debits"] == 8 * 2097152 and h.budget._state is before


@pytest.mark.parametrize("h", ["negative8"], indirect=True)
def test_original_plan_profile_method_is_pinned_before_failure(h, monkeypatch):
    lease = h.lease(); h.fail()
    monkeypatch.setattr(negative.accounting.research_budget.CountRecoveryPlan, "budget_profile", lambda self: {})
    report = negative.finalize_failed_chunk(lease)
    assert report["requires_process_hold"] and not report["final_negative_manifest_issued"]
    assert report["blockers"][0]["contract_code"] == "negative_original_code_changed"


def original_empty_source_containers(h, monkeypatch):
    """Actual coordinator mkdir/pins with explicit fabricated source guards."""
    base = h.mount / "capture"
    def volume_binding(operation, *, live):
        assert operation is h.op and live is True
    monkeypatch.setattr(negative.transport, "_control_volume_binding", volume_binding)
    monkeypatch.setattr(coordinator, "source_lease_binding", lambda lease: (None,) * 11 + (base,))
    for path in (base, base / "starts", base / "received", base / "responses", h.mount / "claim"):
        coordinator._new_directory(h.op, path)


def test_zero_tickets_with_original_preclaim_containers_closes_only_negative_manifest(h, kernel, monkeypatch):
    original_empty_source_containers(h, monkeypatch)
    pins = coordinator._DIRECTORIES[h.op]
    assert {path.relative_to(h.mount).as_posix() for path, pin in pins} == {
        "capture", "capture/starts", "capture/received", "capture/responses", "claim"}
    assert h.budget.current_tickets() == ()
    lease = h.lease(); before = h.budget._state; h.fail()
    result = negative.finalize_failed_chunk(lease)
    assert result["final_negative_manifest_issued"] and not result["requires_process_hold"]
    assert result["status"] == "preservation_manifest_sealed_only"
    assert h.budget._state is before and coordinator._DIRECTORIES[h.op] is pins
    payload = manifest(h)
    assert payload["all_current_reserved_tickets"] == [] and payload["current_full_page_reservations"] == 0
    assert payload["source_contexts_closed"] is False and payload["process_closed"] is False
    assert all(row["state"] == "ABSENT_NOT_A_START_REFUND" for row in payload["source_members"])
    assert len(kernel.calls) == 2 and not payload["authority"]["budget_release_authority"]
    assert negative.preservation_binding(lease)["final_negative_manifest_issued"]


@pytest.mark.parametrize("extra", ["capture/foreign", "capture/starts/000001", "capture/received/000001", "capture/responses/000001"])
def test_zero_tickets_fixed_containers_do_not_admit_unknown_children(h, kernel, monkeypatch, extra):
    original_empty_source_containers(h, monkeypatch)
    lease = h.lease(); path = h.mount / extra; path.mkdir(mode=0o700)
    h.fail(); report = negative.finalize_failed_chunk(lease)
    assert report["requires_process_hold"] and not report["final_negative_manifest_issued"]
    assert report["blockers"][0]["contract_code"] == "negative_source_catalogue_changed"
    assert not kernel.calls and not (h.mount / "quarantine").exists() and path.is_dir()
    assert report["original_mount_FD_retained"] and h.budget._state[1:3] == ((), ())


@pytest.mark.parametrize("change", ["mode", "inode", "symlink"])
def test_zero_tickets_fixed_containers_retain_original_directory_checks(h, kernel, monkeypatch, change):
    original_empty_source_containers(h, monkeypatch)
    lease = h.lease(); path = h.mount / "capture/starts"
    if change == "mode": path.chmod(0o755)
    else:
        original = h.mount / "original-starts-outside-capture"
        path.rename(original)
        if change == "inode": path.mkdir(mode=0o700)
        else: path.symlink_to(original, target_is_directory=True)
    h.fail(); report = negative.finalize_failed_chunk(lease)
    assert report["requires_process_hold"] and not report["final_negative_manifest_issued"]
    expected = "negative_source_member_changed" if change == "inode" else "negative_owned_directory_changed"
    assert report["blockers"][0]["contract_code"] == expected
    assert not kernel.calls and not (h.mount / "quarantine").exists()
    assert report["original_mount_FD_retained"] and h.budget._state[1:3] == ((), ())


def test_zero_observations_requires_original_global_negative_before_exit(h, kernel):
    lease = h.lease(); h.fail()
    missing = negative.preservation_binding(lease)
    assert missing["requires_process_hold"] and not missing["final_negative_manifest_issued"]
    result = negative.finalize_failed_chunk(lease)
    assert not result["requires_process_hold"] and result["final_negative_manifest_issued"]
    assert result["status"] == "preservation_manifest_sealed_only"
    payload = manifest(h)
    assert payload["source_contexts_closed"] is False and payload["process_closed"] is False
    assert payload["all_current_reserved_tickets"] == [] and payload["current_full_page_reservations"] == 0
    assert payload["historical_START_debits"] == negative.accounting.research_budget.PRIOR_STARTS
    assert payload["historical_charged_bytes"] == negative.accounting.research_budget.PRIOR_CHARGED_BYTES
    assert len(kernel.calls) == 2 and all(value is False for key, value in payload["authority"].items()
        if key.endswith("authority") or key in ("source_admitted", "ready_for_backtest"))
    assert negative.preservation_binding(lease)["final_negative_manifest_issued"]


def test_partial_START_claim_and_undispatched_reservation_remain_unknown_full_debit(h, kernel):
    lease = h.lease(); ticket = h.budget.reserve_start_slot(5); before = h.budget._state
    original = source_file(h, "claim/claim.spent.json")
    started = source_file(h, "capture/starts/000001/START.spent.json", original_directories=False)
    h.fail(); result = negative.finalize_failed_chunk(lease)
    assert result["final_negative_manifest_issued"] and not result["requires_process_hold"]
    assert h.budget._state is before and h.budget._state[2] == (ticket,)
    payload = manifest(h); rows = {row["name"]: row for row in payload["source_members"]}
    for name in ("claim/claim.spent.json", "capture/starts/000001/START.spent.json"):
        assert rows[name]["state"] == "UNKNOWN_UNSEALED_OR_PARTIAL" and "sha256" not in rows[name]
    assert payload["current_full_page_reservations"] == 2097152
    assert payload["all_current_reserved_tickets"][0]["negative_full_page_charge_unchanged"] == 2097152
    assert original.read_bytes() == started.read_bytes() == b"SYNTHETIC_PARTIAL"


def test_every_received_attempt_needs_quarantine_and_final_marker(h, kernel):
    lease = h.lease(); obs = h.emit(); h.fail()
    pending = negative.finalize_failed_chunk(lease)
    assert pending["requires_process_hold"] and lease not in negative._FINAL_ATTEMPTED
    assert not pending["blockers"] and not (h.mount / "quarantine").exists()
    preserved = negative.preserve_failed_observation(lease, obs)
    assert preserved["requires_process_hold"] and not preserved["final_negative_manifest_issued"]
    result = negative.finalize_failed_chunk(lease)
    assert result["final_negative_manifest_issued"] and not result["requires_process_hold"]
    assert len(kernel.calls) == 4 and manifest(h)["current_full_page_reservations"] == 2097152


def test_global_final_marker_does_not_spend_namespace_while_inflight(h, kernel):
    lease = h.lease(); h.fail(); state = negative.transport._OPERATIONS[h.op][1]
    negative.transport._OPERATIONS[h.op] = h.anchor, (state[0], (), (object(),), (), None, None)
    result = negative.finalize_failed_chunk(lease)
    assert result["requires_process_hold"] and not result["blockers"]
    assert lease not in negative._FINAL_ATTEMPTED and not kernel.calls


def test_foreign_source_extra_is_rejected_before_reading_even_known_partial_bytes(h, kernel, monkeypatch):
    real_read = os.read; source_reads = []; enabled = [False]
    def read(fd, amount):
        if enabled[0]: source_reads.append(os.fstat(fd).st_ino)
        return real_read(fd, amount)
    monkeypatch.setattr(negative.os, "read", read)
    lease = h.lease(); h.budget.reserve_start_slot(5)
    source_file(h, "capture/starts/000001/START.spent.json")
    extra = source_file(h, "capture/starts/000001/FOREIGN_SECRET", b"PRIVATE_NOT_TO_READ")
    h.fail(); enabled[0] = True; report = negative.finalize_failed_chunk(lease)
    assert report["requires_process_hold"] and not report["final_negative_manifest_issued"]
    assert not source_reads and not kernel.calls and extra.read_bytes() == b"PRIVATE_NOT_TO_READ"
    assert report["blockers"][0]["contract_code"] == "negative_source_catalogue_changed"
    assert "SECRET" not in str(report)


def test_late_positive_intent_is_unknown_and_cannot_override_global_negative(h, kernel):
    lease = h.lease(); final = source_file(h, "capture/final_closed/closed.json", b'{"status":"complete"}')
    h.fail(); result = negative.finalize_failed_chunk(lease)
    assert result["final_negative_manifest_issued"]
    payload = manifest(h)
    assert payload["positive_intent_has_no_authority"] is True
    row = next(row for row in payload["source_members"] if row["name"] == "capture/final_closed/closed.json")
    assert row["state"] == "UNKNOWN_UNSEALED_OR_PARTIAL" and final.read_bytes() == b'{"status":"complete"}'


def test_late_source_membership_after_marker_seal_prevents_issued_fact(h, kernel, monkeypatch):
    real_audit = negative._audit_files; enabled = [False]
    def audit(lease, files):
        result = real_audit(lease, files)
        if enabled[0] and files[0][0].parent.name == "closure":
            enabled[0] = False; source_file(h, "capture/final_closed/closed.json")
        return result
    monkeypatch.setattr(negative, "_audit_files", audit)
    lease = h.lease(); h.fail(); enabled[0] = True
    result = negative.finalize_failed_chunk(lease)
    assert result["requires_process_hold"] and not result["final_negative_manifest_issued"]
    assert (h.mount / "quarantine/closure" / negative.primitive.BODY_NAME).exists()
    assert (h.mount / "capture/final_closed/closed.json").exists()


def test_partial_native_wire_blocker_cannot_be_hidden_by_global_manifest(h, kernel):
    lease = h.lease(); obs = h.emit(); h.fail(); h.wire_block[0] = "native_partial_chain_unproven"
    negative.preserve_failed_observation(lease, obs)
    result = negative.finalize_failed_chunk(lease)
    assert result["requires_process_hold"] and not result["final_negative_manifest_issued"]
    assert negative._HOLDS[lease] == (obs,) and not kernel.calls


def test_failed_final_native_publication_is_spent_and_holds_original_FD(h, kernel, monkeypatch):
    real_write = os.write; enabled = [False]
    def write(fd, value):
        if enabled[0]: raise OSError(errno.ENOSPC, "PRIVATE_SECRET")
        return real_write(fd, value)
    monkeypatch.setattr(negative.os, "write", write)
    lease = h.lease(); h.fail(); enabled[0] = True
    result = negative.finalize_failed_chunk(lease)
    assert result["requires_process_hold"] and result["original_mount_FD_retained"]
    assert not result["final_negative_manifest_issued"] and result["blockers"][0]["errno_name"] == "ENOSPC"
    enabled[0] = False; again = negative.finalize_failed_chunk(lease)
    assert again["requires_process_hold"] and not again["final_negative_manifest_issued"] and not kernel.calls
    assert "SECRET" not in str(again)


def test_final_manifest_original_nonce_and_files_cannot_be_forged_or_rebased(h, kernel):
    lease = h.lease(); h.fail(); assert negative.finalize_failed_chunk(lease)["final_negative_manifest_issued"]
    original = negative._FINAL_ISSUED[lease]
    replacement = (*original[:7], object())
    negative._FINAL_ISSUED[lease] = negative._FINAL_PINS[lease] = replacement
    result = negative.preservation_binding(lease)
    assert result["requires_process_hold"] and not result["final_negative_manifest_issued"]
    negative._FINAL_ISSUED[lease] = negative._FINAL_PINS[lease] = original
    assert negative.preservation_binding(lease)["requires_process_hold"]


def test_changed_authority_function_cannot_escape_in_a_blocked_public_report(h, kernel, monkeypatch):
    lease = h.lease(); h.fail(); original = negative.authority()
    monkeypatch.setattr(negative, "authority", lambda: {**original, "source_admitted": True, "HTTP_authority": True})
    report = negative.preservation_binding(lease)
    assert report["requires_process_hold"] and report["authority"] == original
    assert report["authority"]["source_admitted"] is report["authority"]["HTTP_authority"] is False
    assert not kernel.calls and report["blockers"][0]["contract_code"] == "negative_original_code_changed"


def test_global_negative_retains_original_settlement_journal_and_new_full_pages(h, kernel, monkeypatch):
    # Explicit fabricated reader seam, genuine plan/budget/ticket/account7
    # append. This test authenticates no real source or terminal HTTP.
    fake = budget_support.fabricated_reader.__wrapped__(monkeypatch)
    h.budget.reserve_start_slot(5); h.budget.reserve_start_slot(6)
    closed = fake.mint(h.budget, outcomes=(("durable", 11), ("durable", 19)))
    h.budget.settle_closed_chunk(closed)
    original_view = negative.accounting.settled_chunk_accounting(h.budget)
    anchor = (*h.anchor[:4], 2, *h.anchor[5:]); h.op._anchor = h.op._identity = anchor
    negative.transport._OPERATIONS[h.op] = anchor, ("LIVE", (), (), (), None, None)
    monkeypatch.setattr(negative.transport, "active_operation_binding", lambda value: anchor)
    lease = h.lease(); ticket = h.budget.reserve_start_slot(7); before = h.budget._state
    h.fail(); negative.accounting._FAILED.add(h.budget)
    result = negative.finalize_failed_chunk(lease)
    assert result["final_negative_manifest_issued"] and not result["requires_process_hold"]
    assert h.budget._state is before and negative.accounting.settled_chunk_accounting(h.budget) is original_view
    assert negative._FINAL_ISSUED[lease][1] is original_view
    payload = manifest(h)
    row = payload["original_irreversible_settlements"][0]
    assert row["charged_bytes"] == 30 and row["START_reservations"] == 2
    assert row["ordered_charges_sha256"] == hash_payload((11, 19))
    assert row["terminal_transport_covered_count"] == 2
    assert payload["original_irreversible_settlements"][0]["original_closure_sha256"] == original_view[3][0][6]
    assert payload["all_current_reserved_tickets"][0]["ordinal"] == negative.accounting._TICKETS[ticket][4] == 3
    assert payload["current_full_page_reservations"] == 2097152


def test_original_closed_control_is_audited_but_partial_neighbor_is_never_read(h, kernel, monkeypatch):
    # Explicit fixed-control issuer seam: the private raw and original9seal
    # are registered as CLOSED, while the second fixed role remains partial.
    real_read = os.read; reads = []; enabled = [False]
    def read(fd, maximum):
        if enabled[0]: reads.append(os.fstat(fd).st_ino)
        return real_read(fd, maximum)
    monkeypatch.setattr(negative.os, "read", read)
    lease = h.lease(); h.budget.reserve_start_slot(5)
    closed = source_file(h, "claim/claim.spent.json", b"SYNTHETIC_CLOSED_CLAIM")
    partial = source_file(h, "capture/starts/000001/START.spent.json")
    with negative.primitive._OwnedOutput(closed.parent, lambda: None) as owned:
        info = closed.lstat(); kernel.flags[info.st_dev, info.st_ino] = 2
        raw = b"SYNTHETIC_CLOSED_CLAIM"; stamp = negative.immutable._stamp(closed.lstat())
        origin = owned, owned._anchor, "claim", closed.name, raw, hash_bytes(raw), owned._anchor[2], -1, stamp[:8], 0, 2, None, 0, None, None
        cap = object.__new__(negative.controls.CountClaim); cap._anchor = cap._identity = origin
        original = origin, h.op, None, None, "claim", "2026-10-27T12:00:00Z", object(), None, None
        negative.controls._CAPS[cap] = negative.controls._ISSUED[cap] = original
        negative.controls._CHOICES[cap] = stamp
    h.fail(); enabled[0] = True; report = negative.finalize_failed_chunk(lease)
    assert report["final_negative_manifest_issued"]
    assert closed.stat().st_ino in reads and partial.stat().st_ino not in reads
    rows = {row["name"]: row for row in manifest(h)["source_members"]}
    assert rows["claim/claim.spent.json"]["state"] == "ORIGINAL_CLOSED_SEAL_AUDITED"
    assert rows["capture/starts/000001/START.spent.json"]["state"] == "UNKNOWN_UNSEALED_OR_PARTIAL"


@pytest.mark.parametrize("change", ["source", "quarantine", "manifest"])
def test_post_marker_original_file_or_membership_drift_permanently_holds(h, kernel, change):
    lease = h.lease(); h.fail(); assert negative.finalize_failed_chunk(lease)["final_negative_manifest_issued"]
    if change == "source": source_file(h, "capture/final_closed/closed.json")
    elif change == "quarantine": (h.mount / "quarantine/FOREIGN").mkdir(mode=0o700)
    else: os.utime(h.mount / "quarantine/closure" / negative.primitive.BODY_NAME, None)
    result = negative.preservation_binding(lease)
    assert result["requires_process_hold"] and not result["final_negative_manifest_issued"]
    assert result["original_mount_FD_retained"] and lease in negative._BLOCKED


def test_maximum_133_chunk_manifest_projection_fits_unchanged_2MiB_cap(monkeypatch):
    """Formatting-only upper bound; NO operational/custody witness is minted.

   132prior chunks,512positions+16extra tickets each, followed by the full
   528current ticket catalogue. The full original account7 objects stay out
    of serialized prior rows and remain required by the real factory.
    """
    registry, accounts = {}, []
    for chunk in range(1, 133):
        tickets = tuple(object() for unused in range(528))
        for ordinal, ticket in enumerate(tickets): registry[ticket] = (None,) * 9 + (hash_payload((chunk, ordinal)),)
        accounts.append((object(), object(), chunk, tickets, (2097152,) * 528,
            tuple(range((chunk - 1) * 512 + 1, chunk * 512 + 1)), hash_payload(("closure", chunk))))
    monkeypatch.setattr(negative.accounting, "_TICKETS", registry)
    settled = object(), object(), object(), tuple(accounts)
    rows = negative._settlement_rows(settled)
    parts = tuple((None, None, None, 133, ordinal, ordinal, None, 3, "f" * 64, "e" * 64) for ordinal in range(1, 529))
    names = negative._catalogue(parts)[0]
    worst = {"original_irreversible_settlements": rows,
        "all_current_reserved_tickets": [{"ordinal": row[4], "position": 999999999, "lifetime_try": 3,
            "request_sha256": "f" * 64, "reservation_sha256": "e" * 64,
            "negative_full_page_charge_unchanged": 2097152} for row in parts],
        "source_members": [{"name": name, "state": "ORIGINAL_CLOSED_SEAL_AUDITED", "bytes": 2097152,
            "sha256": "d" * 64} for name in names],
        "negative_observation_sha256s": ["a" * 64] * 528, "remaining_fixed_control_overhead": "x" * 16384}
    encoded = canonical_json(worst).encode()
    assert len(rows) == 132 and len(names) == 528 * 4 + 5
    assert len(encoded) < 1024 * 1024 < negative.MAXIMUM_BODY_BYTES
    assert all(type(row["charged_bytes"]) is int and "reservation_sha256s" not in row
        and "terminal_transport_covered_positions" not in row for row in rows)


def test_changed_lease_class_hash_refuses_before_any_registry_callback(h, kernel, monkeypatch):
    lease = h.lease(); h.fail(); callbacks = []
    def changed(value): callbacks.append(value); return object.__hash__(value)
    monkeypatch.setattr(negative.OriginalPreservationLease, "__hash__", changed)
    with pytest.raises(negative.NegativePreservationRefusal, match="negative_lease_changed"):
        negative.preservation_binding(lease)
    assert not callbacks and not kernel.calls


def test_changed_operation_class_hash_cannot_run_in_blocked_report(h, kernel, monkeypatch):
    lease = h.lease(); h.fail(); callbacks = []
    def changed(value): callbacks.append(value); return object.__hash__(value)
    monkeypatch.setattr(negative.transport.CountCaptureOperation, "__hash__", changed)
    report = negative.preservation_binding(lease)
    assert report["requires_process_hold"] and not callbacks and not kernel.calls


def test_final_component_cannot_drift_to_a_retry_namespace(h, kernel, monkeypatch):
    lease = h.lease(); h.fail()
    monkeypatch.setattr(negative, "CLOSURE_NAME", "not-a-new-namespace")
    result = negative.finalize_failed_chunk(lease)
    assert result["requires_process_hold"] and not result["final_negative_manifest_issued"]
    assert not (h.mount / "quarantine").exists() and not kernel.calls



@pytest.fixture
def source_negative(monkeypatch,tmp_path):
    """Pre-birth fictional source issuers/native metadata; real tmp RO FDs."""
    import ast
    import sys
    from types import ModuleType
    tree=ast.parse(Path(negative.__file__).read_bytes())
    tree.body=[node for node in tree.body if not (isinstance(node,ast.Assign) and any(
        (isinstance(target,ast.Name) and target.id=="source_negative_entries_registered") or
        (isinstance(target,ast.Tuple) and any(isinstance(item,ast.Name) and item.id=="source_negative_entries_registered"
            for item in target.elts)) for target in node.targets))]
    module=ModuleType("fictional_source_negative_prebirth");module.__file__=negative.__file__
    monkeypatch.setitem(sys.modules,module.__name__,module)
    exec(compile(tree,negative.__file__,"exec"),module.__dict__)
    storage_tree=ast.parse(Path(negative.storage.__file__).read_bytes())
    storage_tree.body=[node for node in storage_tree.body if not (isinstance(node,ast.Assign) and any(
        isinstance(target,ast.Tuple) and any(isinstance(item,ast.Name) and item.id=="_source_volume_internal_caller"
            for item in target.elts) for target in node.targets))]
    toy_storage=ModuleType("fictional_source_negative_storage_prebirth");toy_storage.__file__=negative.storage.__file__
    monkeypatch.setitem(sys.modules,toy_storage.__name__,toy_storage)
    exec(compile(storage_tree,toy_storage.__file__,"exec"),toy_storage.__dict__)
    module.storage=toy_storage
    monkeypatch.setitem(globals(),"negative",module)
    mount=tmp_path/"fictional_SOURCE_mount";mount.mkdir(mode=0o700)
    fd=os.open(mount,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW);close=os.close;dup=os.dup
    info=os.fstat(fd);lock=_thread.RLock();plan=object()
    session=object.__new__(coordinator.SourceProductionPreparedCountSession)
    source=(session,object(),object(),tuple(object() for unused in range(9)),plan,tmp_path,
        "c"*40,"d"*40,(),"e"*64,lock,"2026-11-08T12:00:00Z",10.0,object())
    session._anchor=session._identity=source
    prep=object.__new__(module.transport.SourceProductionPreparingCountOperation)
    op=(prep,session,source,plan,tmp_path,"c"*40,"d"*40,"a"*64,1,lock,
        module.transport.SOURCE_PRODUCTION_PREPARING_PROTOCOL_SHA256,"b"*64,object())
    prep._anchor=prep._identity=op
    volume=object.__new__(module.storage.SourceProductionPreparingCountVolume);volume._anchor=volume._identity=(object(),)
    native={"fsid":(-123,456),"owner":os.getuid(),"flags":0x101000,"flags_ext":0,"type":24,"subtype":0,
        "fstype":"apfs","mounted_on":str(mount),"mounted_from":"/dev/disk77"}
    node=(1,2,info.st_dev,stat.S_IFBLK|0o600,os.getuid(),os.getgid())
    origin=(volume,prep,mount,fd,module._directory(info),(info.st_dev,info.st_ino,info.st_uid,info.st_gid),
        module.storage._mount_identity(native),node,volume._anchor,object())
    failed=[False];calls=[];copies=[];binding=[None];live=[None]
    def session_binding(value):
        calls.append("session");assert value is session
        if failed[0]:raise RuntimeError("fictional_SOURCE_session_failed")
        return source
    def origin_binding(cap,operation,current):
        calls.append("volume");assert cap is volume and operation is prep and current is session
        session_binding(session);return origin
    def duplicate(value):
        assert value==fd;copied=dup(value);copies.append(copied);return copied
    monkeypatch.setattr(coordinator,"source_production_prepared_session_binding",session_binding)
    monkeypatch.setattr(module.transport,"source_production_preparing_operation_binding",lambda value:op if value is prep else None)
    monkeypatch.setattr(module.storage,"source_production_preservation_volume_origin",origin_binding)
    monkeypatch.setattr(module.storage,"_native_statfs",lambda supplied:dict(native))
    monkeypatch.setattr(module.storage,"_node_pin",lambda *args:node)
    monkeypatch.setattr(os,"dup",duplicate)
    monkeypatch.setattr(coordinator,"source_permission_binding",lambda permit:binding[0] if binding[0][0] is permit else None)
    def linking_operation(operation,permit):
        assert module.production_negative_link_factory_frame(sys._getframe(1),permit,operation)
        assert live[0][0] is operation and binding[0][0] is permit
        return live[0]
    monkeypatch.setattr(module.transport,"production_operation_linking_binding",linking_operation,raising=False)
    volume_view=object.__new__(module.storage.ProductionSourceVolumeView)
    volume_view._anchor=volume_view._identity=(object(),)
    def linking_volume(permission,operation):return volume_view
    def production_source_volume_linking_binding(view,permission,operation):
        assert view is volume_view
        return (view,operation,mount,1,"a"*64,live[0][5],view._anchor,live[0],object())
    monkeypatch.setattr(module.storage,"production_source_volume_for_linking",linking_volume)
    monkeypatch.setattr(module.storage,"production_source_volume_linking_binding",production_source_volume_linking_binding)
    toy_storage.source_volume_entries_registered,toy_storage._source_volume_internal_caller,toy_storage.production_source_volume_link_factory_frame=toy_storage._install_source_volume_entries()
    module.source_negative_entries_registered,module.production_negative_link_factory_frame=module._install_source_negative_entries()
    def prepare():return module.prepare_source_production_prepared_preservation_lease(session,prep,volume)
    def link(lease):
        budget=SimpleNamespace(_anchor=(object(),));operation=object.__new__(module.transport.CountCaptureOperation)
        anchor=(operation,budget,plan,object(),1,"6"*64,"7"*64,tmp_path,"c"*40,"d"*40,"a"*64,lock,object(),object())
        operation._anchor=operation._identity=anchor;live[0]=anchor
        kept=module.source_production_prepared_preservation_binding(lease,session,prep,volume)
        vb=(volume,prep,mount,1,"a"*64,op[10],volume._anchor,op,100.0,3610.0,object())
        permit=object();binding[0]=(permit,object(),(),object(),(),source,op,vb,kept,source[3],"8"*64,3610.0,lock,object())
        return module.link_production_negative_view(permit,operation),anchor
    base_closed=[False]
    def close_base():close(fd);base_closed[0]=True
    value=SimpleNamespace(module=module,session=session,source=source,op=op,prep=prep,volume=volume,
        origin=origin,fd=fd,mount=mount,copies=copies,calls=calls,failed=failed,prepare=prepare,link=link,close_base=close_base)
    try:yield value
    finally:
        for descriptor in (*copies,*(() if base_closed[0] else (fd,))):
            try:close(descriptor)
            except OSError:pass


def test_source_negative_original_independentFD_survives_session_failure(source_negative):
    h=source_negative;n=h.module;lease=h.prepare()
    original=n.source_production_prepared_preservation_binding(lease,h.session,h.prep,h.volume)
    assert len(original)==12 and len(h.copies)==1 and original[7][0]==h.copies[0]!=h.fd
    assert fcntl.fcntl(original[7][0],fcntl.F_GETFL)&os.O_ACCMODE==os.O_RDONLY
    h.failed[0]=True;before=len(h.calls)
    assert n.source_production_prepared_preservation_binding(lease,h.session,h.prep,h.volume) is original
    assert len(h.calls)==before and not hasattr(lease,"reserve_start_slot") and not hasattr(lease,"observe")


def test_source_negative_link_borrows_same_independentFD_never_duplicates_again(source_negative):
    h=source_negative;n=h.module;lease=h.prepare();prior=len(h.copies)
    view,op=h.link(lease)
    anchor=n.production_negative_retention_binding(view)
    assert anchor[5]==h.copies[0] and len(h.copies)==prior==1
    assert anchor[1] is op[0] and anchor[2] is op
    h.failed[0]=True;before=len(h.calls)
    assert n.production_negative_retention_binding(view) is anchor and len(h.calls)==before
    assert n.production_negative_root_member(view) is None


@pytest.mark.parametrize("change",["checker","require","fd_flags"])
def test_source_negative_mutation_restore_cannot_redeem_originallease(source_negative,change):
    h=source_negative;n=h.module;lease=h.prepare()
    original=n.source_production_prepared_preservation_binding(lease,h.session,h.prep,h.volume)
    if change=="checker":
        saved=n._check_code;n._check_code=lambda *args:None
        restore=lambda:setattr(n,"_check_code",saved)
    elif change=="require":
        saved=n.require;n.require=lambda *args:None
        restore=lambda:setattr(n,"require",saved)
    else:
        saved=fcntl.fcntl(original[7][0],fcntl.F_GETFL)
        fcntl.fcntl(original[7][0],fcntl.F_SETFL,saved|os.O_NONBLOCK)
        restore=lambda:fcntl.fcntl(original[7][0],fcntl.F_SETFL,saved)
    try:
        with pytest.raises(n.NegativePreservationRefusal):
            n.source_production_prepared_preservation_binding(lease,h.session,h.prep,h.volume)
    finally:restore()
    n._SOURCE_PREPARED_CORRUPT.clear()
    with pytest.raises(n.NegativePreservationRefusal):
        n.source_production_prepared_preservation_binding(lease,h.session,h.prep,h.volume)



def test_source_negative_original_independentFD_survives_base_mountFD_close(source_negative):
    h=source_negative;n=h.module;lease=h.prepare()
    original=n.source_production_prepared_preservation_binding(lease,h.session,h.prep,h.volume)
    h.close_base();h.failed[0]=True;before=len(h.calls)
    assert n.source_production_prepared_preservation_binding(lease,h.session,h.prep,h.volume) is original
    assert len(h.calls)==before and os.fstat(original[7][0]).st_ino==h.mount.lstat().st_ino


def test_poisoned_source_view_still_holds_and_reports_the_failed_observation(source_negative, monkeypatch):
    h = source_negative; n = h.module; view, op = h.link(h.prepare())
    observation = object.__new__(n.transport.UnqualifiedHttpObservation)
    monkeypatch.setitem(n.transport._DRAINED, observation, (observation, op[0], *(None,) * 14))
    h.mount.chmod(0o755)
    with pytest.raises(n.NegativePreservationRefusal): n.production_negative_retention_binding(view)
    report = n.preserve_failed_observation(view, observation)
    assert report["status"] == "blocked_private_bytes_and_FDs_must_remain_alive" and report["requires_process_hold"] is True
    assert report["retained_opaque_observations"] == 1 and n._HOLDS[view] == (observation,)
    h.mount.chmod(0o700)
    with pytest.raises(n.NegativePreservationRefusal): n.production_negative_retention_binding(view)
    assert n.preservation_binding(view)["status"] == "blocked_private_bytes_and_FDs_must_remain_alive"
