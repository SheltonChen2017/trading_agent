"""Fake APFS/kernel plus an explicitly fabricated operation issuer only."""
import ast
from concurrent.futures import ThreadPoolExecutor
import inspect
import json
import os
from pathlib import Path
import subprocess
import textwrap
import threading
import stat
from types import MethodType
from types import SimpleNamespace

import pytest
pytest.importorskip("resource")
fcntl = pytest.importorskip("fcntl")

from scripts import short_interest_count_response_volume as volume
from scripts import short_interest_count_durable_transport as transport
from scripts import short_interest_body_receipt_volume as prior
from scripts import capture_short_interest_durable_counts as coordinator
from data.hashing import hash_payload
import test_short_interest_body_receipt_volume as prior_tests


@pytest.fixture
def prepared(h, monkeypatch):
    """Original physical checks over named fake kernel/command seams and real tmp FDs."""
    session = object.__new__(coordinator.PreparedCountSession)
    source = (session, object(), object(), tuple(object() for unused in range(9)), h.plan, h.root,
        "d" * 40, "e" * 40, (), "f" * 64, h.lock, "2026-11-07T12:00:00Z", 0.0, object())
    session._anchor = session._identity = source
    operation = object.__new__(transport.PreparingCountOperation)
    operation_policy = {"schema": "fictional-preparing-operation-for-volume-test", "budget_accepted": False}
    protocol = hash_payload(operation_policy)
    origin = (operation, session, source, h.plan, h.root, "d" * 40, "e" * 40, "a" * 64,
        1, h.lock, protocol, "c" * 64, object())
    operation._anchor = operation._identity = origin
    failed = [False]
    def session_binding(value):
        assert value is session
        if failed[0]: raise RuntimeError("fictional_preparing_session_failed")
        return source
    def operation_binding(value):
        assert value is operation
        session_binding(session)
        return origin
    monkeypatch.setattr(coordinator, "prepared_session_binding", session_binding)
    monkeypatch.setattr(coordinator, "prepared_session_boundary", lambda value: session_binding(value))
    monkeypatch.setattr(transport, "preparing_operation_binding", operation_binding)
    monkeypatch.setattr(transport, "preparing_policy", lambda: operation_policy)
    monkeypatch.setattr(transport, "PREPARING_PROTOCOL_SHA256", protocol)
    monkeypatch.setattr(volume, "PREPARING_VOLUME_POLICY_SHA256", hash_payload(volume.preparing_policy()))
    h.session, h.preparing_operation, h.preparing_origin, h.preparing_source, h.preparing_failed = session, operation, origin, source, failed
    h.namespace = h.parent / volume._preparing_namespace(origin)
    h.image, h.mount = h.namespace / volume.IMAGE_NAME, h.namespace / volume.MOUNT_NAME
    h.current_entities[-1]["mount-point"] = str(h.mount)
    h.prepare_prepared = lambda: volume.prepare_volume_for_prepared_session(h.root, session=session,
        operation=operation, boundary=h.boundary, monotonic=h.monotonic)
    def forbidden(*args, **kwargs): pytest.fail("PREPARING reached old LIVE or budget API")
    monkeypatch.setattr(transport, "active_operation_binding", forbidden)
    monkeypatch.setattr(transport.accounting, "open_durable_count_budget", forbidden)
    monkeypatch.setattr(transport.accounting.DurableCountBudget, "reserve_start_slot", forbidden)
    return h


@pytest.fixture
def production(h, monkeypatch):
    """Named production issuer/clock/kernel/command seams; no real image or Main."""
    session=object.__new__(coordinator.ProductionPreparedCountSession)
    source=(session,object(),object(),tuple(object() for unused in range(9)),h.plan,h.root,
        "d"*40,"e"*40,(),"f"*64,h.lock,"2026-11-07T12:00:00Z",10.0,object())
    session._anchor=session._identity=source
    operation=object.__new__(transport.ProductionPreparingCountOperation)
    operation_policy={"schema":"fictional-production-preparing-operation-for-volume-test","budget_accepted":False}
    protocol=hash_payload(operation_policy)
    origin=(operation,session,source,h.plan,h.root,"d"*40,"e"*40,"a"*64,1,h.lock,protocol,"c"*64,object())
    operation._anchor=operation._identity=origin
    failed=[False]
    def session_binding(value):
        assert value is session
        if failed[0]:raise RuntimeError("fictional_production_session_failed")
        return source
    def operation_binding(value):
        assert value is operation;session_binding(session);return origin
    monkeypatch.setattr(coordinator,"production_prepared_session_binding",session_binding)
    monkeypatch.setattr(coordinator,"production_prepared_session_boundary",lambda value:session_binding(value))
    monkeypatch.setattr(transport,"production_preparing_operation_binding",operation_binding)
    monkeypatch.setattr(transport,"production_preparing_policy",lambda:operation_policy)
    monkeypatch.setattr(transport,"PRODUCTION_PREPARING_PROTOCOL_SHA256",protocol)
    monkeypatch.setattr(volume,"PRODUCTION_PREPARING_VOLUME_POLICY_SHA256",hash_payload(volume.production_preparing_volume_policy()))
    monkeypatch.setattr(volume,"time",SimpleNamespace(monotonic=h.monotonic))
    h.clock.value=100.0
    h.session,h.production_operation,h.production_origin,h.production_source,h.production_failed=session,operation,origin,source,failed
    h.namespace=h.parent/volume._production_namespace(origin)
    h.image,h.mount=h.namespace/volume.IMAGE_NAME,h.namespace/volume.MOUNT_NAME
    h.current_entities[-1]["mount-point"]=str(h.mount)
    h.prepare_production=lambda:volume.prepare_production_volume_for_prepared_session(h.root,session=session,
        operation=operation,boundary=h.boundary,monotonic=h.monotonic)
    def forbidden(*args,**kwargs):pytest.fail("production preparation reached a budget/source/default/LIVE API")
    for name in ("active_operation_binding","preparing_operation_binding"):
        monkeypatch.setattr(transport,name,forbidden)
    monkeypatch.setattr(transport.accounting,"open_durable_count_budget",forbidden)
    monkeypatch.setattr(transport.accounting.DurableCountBudget,"reserve_start_slot",forbidden)
    return h


def test_production_volume_original11_descriptor_and_root_stay_sourceblocked(production):
    h=production
    with h.prepare_production() as cap:
        original=volume.production_prepared_volume_binding(cap,h.production_operation,h.session)
        assert type(cap) is volume.ProductionPreparingCountVolume and len(original)==11
        assert original[6] is cap._anchor and original[7] is h.production_origin and original[8:10]==(100.0,3610.0)
        origin=volume.production_prepared_preservation_volume_origin(cap,h.production_operation,h.session)
        assert len(origin)==10 and origin is volume.production_prepared_preservation_volume_origin(cap,h.production_operation,h.session)
        raw=volume.production_prepared_volume_descriptor(cap,h.production_operation,h.session);value=json.loads(raw)
        assert raw is volume.production_prepared_volume_descriptor(cap,h.production_operation,h.session)
        assert value["schema"]=="si-count-production-preparing-volume-descriptor-v1" and len(raw)<=16384
        assert value["original_begin"]==100.0 and value["original_deadline"]==3610.0
        assert value["root_protection4"]==list(origin[4]) and value["root_identity4"]==list(origin[5])
        assert value["native_identity9"]==json.loads(json.dumps(origin[6]))
        assert value["source_or_FD_capability"] is False and value["authority"]["source_admitted"] is False
        assert not list(h.mount.iterdir()) and not hasattr(cap,"mountpoint")
        assert not volume._MINTED and not volume._PREPARING_MINTED and not volume._ATTEMPTED and not volume._PREPARING_ATTEMPTED
    assert h.namespace.name.startswith("count-production-preparing-20261107-v1-") and h.image.exists() and h.mount.exists()
    assert not volume._ISSUED


@pytest.mark.parametrize("name",("capture","claim","checkpoint","live-opening"))
def test_production_preparing_root_cannot_gain_source_or_opening_files(production,name):
    h=production
    with pytest.raises(volume.CountResponseVolumeRefusal):
        with h.prepare_production() as cap:
            (h.mount/name).mkdir(mode=0o700)
            volume.production_prepared_volume_binding(cap,h.production_operation,h.session)
    assert id(cap) in volume._PRODUCTION_FAILED and (h.mount/name).exists()


def test_production_volume_deadline_never_restarts_at_descriptor_or_check(production):
    h=production
    with pytest.raises(volume.CountResponseVolumeRefusal,match="deadline"):
        with h.prepare_production() as cap:
            original=volume.production_prepared_volume_binding(cap,h.production_operation,h.session)
            h.clock.value=3609.0
            assert volume.production_prepared_volume_binding(cap,h.production_operation,h.session) is original
            assert json.loads(volume.production_prepared_volume_descriptor(cap,h.production_operation,h.session))["original_deadline"]==3610.0
            h.clock.value=3610.0
            volume.production_prepared_volume_binding(cap,h.production_operation,h.session)
    assert id(cap) in volume._PRODUCTION_FAILED and original[8:10]==(100.0,3610.0)


@pytest.mark.parametrize("accessor",("default","LIVE","descriptor_clone","volume_anchor"))
def test_production_volume_cannot_convert_or_adopt_default_or_copied_origins(production,accessor):
    h=production
    with pytest.raises(volume.CountResponseVolumeRefusal):
        with h.prepare_production() as cap:
            if accessor=="default":volume.prepared_volume_binding(cap,h.production_operation,h.session)
            elif accessor=="LIVE":volume.volume_binding(cap,live=True)
            elif accessor=="descriptor_clone":
                original=volume._PRODUCTION_DESCRIPTORS[id(cap)]
                volume._PRODUCTION_DESCRIPTORS[id(cap)]=tuple(list(original))
                volume.production_prepared_volume_descriptor(cap,h.production_operation,h.session)
            else:
                cap._anchor=cap._identity=(object(),)
                volume.production_prepared_volume_binding(cap,h.production_operation,h.session)


@pytest.mark.parametrize("phase",("enter","exit"))
def test_production_lazy_context_require_drift_precedes_all_physical_work(production,monkeypatch,phase):
    h=production;context=h.prepare_production();cap=None;original=volume.require
    if phase=="exit":cap=context.__enter__()
    before=len(h.calls),len(h.native_reads),len(h.node_reads),len(volume._PRODUCTION_MINTED)
    try:
        monkeypatch.setattr(volume,"require",lambda *args:None)
        with pytest.raises(volume.CountResponseVolumeRefusal):
            context.__enter__() if phase=="enter" else context.__exit__(None,None,None)
    finally:monkeypatch.setattr(volume,"require",original)
    assert (len(h.calls),len(h.native_reads),len(h.node_reads),len(volume._PRODUCTION_MINTED))==before
    if phase=="enter":assert not h.calls and not h.namespace.exists()
    else:assert id(cap) in volume._PRODUCTION_FAILED


def test_production_volume_require_rebind_then_restore_never_restores_capability(production,monkeypatch):
    h=production;original=volume.require
    with pytest.raises(volume.CountResponseVolumeRefusal):
        with h.prepare_production() as cap:
            before=len(h.native_reads)
            try:
                monkeypatch.setattr(volume,"require",lambda *args:None)
                with pytest.raises(volume.CountResponseVolumeRefusal):volume.production_prepared_volume_binding(cap,h.production_operation,h.session)
            finally:monkeypatch.setattr(volume,"require",original)
            with pytest.raises(volume.CountResponseVolumeRefusal):volume.production_prepared_volume_binding(cap,h.production_operation,h.session)
            assert len(h.native_reads)==before and id(cap) in volume._PRODUCTION_FAILED


def test_production_namespace_cannot_be_recycled_and_closed_objects_cannot_reenter(production):
    h=production
    with h.prepare_production() as cap:pass
    before=len(h.calls)
    with pytest.raises(volume.CountResponseVolumeRefusal):volume.production_prepared_volume_binding(cap,h.production_operation,h.session)
    with pytest.raises(volume.CountResponseVolumeRefusal):
        with h.prepare_production():pytest.fail("production namespace recycled")
    assert len(h.calls)==before


def test_preparing_fresh_volume_is_distinct_and_has_only_original_prepared_bindings(prepared, monkeypatch):
    h = prepared; legacy_policy = hash_payload(volume.policy())
    with h.prepare_prepared() as cap:
        assert type(cap) is volume.PreparingCountVolume and not hasattr(cap, "mountpoint")
        original = volume.prepared_volume_binding(cap, h.preparing_operation, h.session)
        assert len(original) == 9 and original[0] is cap and original[1] is h.preparing_operation
        assert original[7] is h.preparing_origin and original[6] is cap._anchor
        monkeypatch.setattr(os, "dup", lambda *args: pytest.fail("volume origin must not duplicate/reopen"))
        origin = volume.prepared_preservation_volume_origin(cap, h.preparing_operation, h.session)
        assert origin is volume.prepared_preservation_volume_origin(cap, h.preparing_operation, h.session)
        assert len(origin) == 10 and origin[8] is cap._anchor
        assert fcntl.fcntl(origin[3], fcntl.F_GETFL) & os.O_ACCMODE == os.O_RDONLY
        for live in (False, True):
            with pytest.raises(volume.CountResponseVolumeRefusal): volume.volume_binding(cap, live=live)
        with pytest.raises(volume.CountResponseVolumeRefusal): volume.preservation_volume_origin(cap, h.preparing_operation)
        assert not volume._MINTED and not volume._VOLUME_BINDINGS and not volume._ATTEMPTED
    assert h.image.exists() and h.mount.exists() and not volume._ISSUED
    assert hash_payload(volume.policy()) == legacy_policy
    assert all(args[1] in ("create", "attach", "info") for args, unused in h.calls)
    with pytest.raises(volume.CountResponseVolumeRefusal): volume.prepared_volume_binding(cap, h.preparing_operation, h.session)


def test_old_live_factory_rejects_preparing_operation_before_physical_commands(prepared):
    h = prepared
    with pytest.raises(volume.CountResponseVolumeRefusal):
        with volume.prepare_registered_volume(h.root, operation=h.preparing_operation, boundary=h.boundary):
            pytest.fail("new preparing operation entered old LIVE factory")
    assert not h.calls and not h.namespace.exists()


@pytest.mark.parametrize("change", ("session", "operation", "anchor", "origin_clone", "private_origin"))
def test_prepared_volume_original_issuance_cannot_be_replaced_or_adopted(prepared, change):
    h = prepared
    with pytest.raises(volume.CountResponseVolumeRefusal):
        with h.prepare_prepared() as cap:
            volume.prepared_preservation_volume_origin(cap, h.preparing_operation, h.session)
            session, operation = h.session, h.preparing_operation
            if change == "session": session = object()
            elif change == "operation": operation = object()
            elif change == "anchor": cap._anchor = cap._identity = (object(),)
            elif change == "origin_clone": volume._PREPARING_ORIGINS[cap] = tuple(list(volume._PREPARING_ORIGINS[cap]))
            else:
                state = volume._PREPARING_MINTED[id(cap)][2]
                volume._PREPARING_STATES[id(state)] = tuple(list(volume._PREPARING_STATES[id(state)]))
            volume.prepared_preservation_volume_origin(cap, operation, session)
    assert id(cap) in volume._PREPARING_FAILED


def test_prepared_session_failure_and_attribute_restore_never_restore_volume_access(prepared):
    h = prepared
    with pytest.raises(RuntimeError, match="fictional_preparing_session_failed"):
        with h.prepare_prepared() as cap:
            original = volume.prepared_preservation_volume_origin(cap, h.preparing_operation, h.session)
            h.preparing_failed[0] = True
            try: volume.prepared_volume_binding(cap, h.preparing_operation, h.session)
            finally: h.preparing_failed[0] = False
    assert original[8] is cap._anchor and id(cap) in volume._PREPARING_FAILED
    with pytest.raises(volume.CountResponseVolumeRefusal): volume.prepared_volume_binding(cap, h.preparing_operation, h.session)


def test_preparing_volume_require_rebinding_refuses_and_permanently_latches(prepared,monkeypatch):
    h=prepared;original=volume.require
    with pytest.raises(volume.CountResponseVolumeRefusal):
        with h.prepare_prepared() as cap:
            try:
                monkeypatch.setattr(volume,"require",lambda *args:None)
                with pytest.raises(volume.CountResponseVolumeRefusal):volume.prepared_volume_binding(cap,h.preparing_operation,h.session)
            finally:monkeypatch.setattr(volume,"require",original)
    assert id(cap) in volume._PREPARING_FAILED


@pytest.mark.parametrize("phase",("enter","exit"))
def test_lazy_preparing_context_checks_drift_before_physical_work_or_late_audit(prepared,monkeypatch,phase):
    h=prepared;context=h.prepare_prepared();cap=None;original=volume.require
    if phase=="exit":cap=context.__enter__()
    before=(len(h.calls),len(h.native_reads),len(h.node_reads),len(volume._PREPARING_MINTED))
    try:
        monkeypatch.setattr(volume,"require",lambda *args:None)
        with pytest.raises(volume.CountResponseVolumeRefusal):
            if phase=="enter":context.__enter__()
            else:context.__exit__(None,None,None)
    finally:monkeypatch.setattr(volume,"require",original)
    assert (len(h.calls),len(h.native_reads),len(h.node_reads),len(volume._PREPARING_MINTED))==before
    if phase=="enter":assert not h.calls and not h.namespace.exists() and not volume._PREPARING_ATTEMPTED
    else:assert id(cap) in volume._PREPARING_FAILED and h.image.exists() and h.mount.exists()


@pytest.mark.parametrize("change", ("device", "native_flags", "root_gid", "foreign_name"))
def test_prepared_volume_preserves_original_physical_refusals_without_rebaseline(prepared, change):
    h = prepared
    with pytest.raises(volume.CountResponseVolumeRefusal):
        with h.prepare_prepared() as cap:
            if change == "device": h.node_change = lambda value: {**value, "st_ino": value["st_ino"] + 1}
            elif change == "native_flags": h.native_change = lambda value: {**value, "flags": value["flags"] | volume.MNT_RDONLY}
            elif change == "root_gid": h.root_change = lambda value: {**value, "st_gid": value["st_gid"] + 1}
            else: (h.mount / "capture").mkdir(mode=0o700)
            volume.prepared_volume_binding(cap, h.preparing_operation, h.session)
    assert id(cap) in volume._PREPARING_FAILED


def test_preparing_namespace_is_once_only_and_never_reuses_old_count_namespace(prepared):
    h = prepared
    with h.prepare_prepared(): pass
    assert h.namespace.name.startswith("count-preparing-20261107-v1-")
    assert not h.namespace.name.startswith(volume.NAMESPACE_PREFIX + "-")
    before = len(h.calls)
    with pytest.raises(volume.CountResponseVolumeRefusal, match="already_used"):
        with h.prepare_prepared(): pytest.fail("spent preparation namespace reused")
    assert len(h.calls) == before and h.image.exists()


@pytest.fixture
def h(tmp_path, monkeypatch):
    for name in ("_MINTED", "_ISSUED", "_FROZEN", "_CLOCKS", "_COMMANDS", "_ORIGIN_ISSUED",
            "_STATE_ORIGINS", "_ASSOCIATION_ISSUED", "_ROOT_ENFORCEMENTS", "_OPERATIONS", "_VOLUME_BINDINGS"):
        monkeypatch.setattr(volume, name, {})
    monkeypatch.setattr(volume, "_PRESERVATION_ORIGINS", {}, raising=False)
    monkeypatch.setattr(volume, "_PRESERVATION_PINS", {}, raising=False)
    monkeypatch.setattr(volume, "_SYSTEM_ORIGINS", {})
    monkeypatch.setattr(volume, "_SYSTEM_PINS", {})
    monkeypatch.setattr(volume, "_FAILED", set()); monkeypatch.setattr(volume, "_ATTEMPTED", set())
    monkeypatch.setattr(volume, "_PLAN", None); monkeypatch.setattr(volume, "_LAST_ASSOCIATION", None)
    for name in ("_PREPARING_MINTED", "_PREPARING_STATES", "_PREPARING_STATE_PINS", "_PREPARING_BINDINGS",
            "_PREPARING_ORIGINS", "_PREPARING_ORIGIN_PINS"):
        monkeypatch.setattr(volume, name, {})
    for name in ("_PREPARING_ATTEMPTED", "_PREPARING_FAILED"): monkeypatch.setattr(volume, name, set())
    monkeypatch.setattr(volume, "_PREPARING_PLAN", None)
    for name in ("_PRODUCTION_MINTED","_PRODUCTION_STATES","_PRODUCTION_STATE_PINS","_PRODUCTION_BINDINGS",
            "_PRODUCTION_ORIGINS","_PRODUCTION_ORIGIN_PINS","_PRODUCTION_DESCRIPTORS","_PRODUCTION_DESCRIPTOR_PINS"):
        monkeypatch.setattr(volume,name,{})
    for name in ("_PRODUCTION_ATTEMPTED","_PRODUCTION_FAILED"):monkeypatch.setattr(volume,name,set())
    monkeypatch.setattr(volume,"_PRODUCTION_PLAN",None)
    namespace = volume.NAMESPACE_PREFIX + "-" + "a" * 64 + "-chunk001"
    # Reuse the established fabricated native/device/command fixture, with
    # only its expected fixed volume name adapted. No actual image is made.
    monkeypatch.setattr(prior_tests, "volume", volume)
    monkeypatch.setattr(volume, "NAMESPACE", namespace, raising=False)  # Fixture-only convenience; production never reads it.
    value = prior_tests.Harness(tmp_path, monkeypatch)
    source = textwrap.dedent(inspect.getsource(prior_tests.Harness.runner)).replace(
        "SI_BODY_RECEIPT_CUSTODY_V2", "SI_COUNT_RESPONSE_CUSTODY_V1")
    namespace_globals = {**prior_tests.__dict__, "volume": volume}
    functions = {}; exec(compile(source, "<fixed_fake_count_volume_runner>", "exec"), namespace_globals, functions)
    value.runner = MethodType(functions["runner"], value)
    monkeypatch.setattr(subprocess, "run", value.runner)
    value.operation = object.__new__(transport.CountCaptureOperation)
    value.plan, value.lock = object(), threading.RLock()
    value.origin = (value.operation, object(), value.plan, object(), 1, "b" * 64, "c" * 64,
        value.root, "d" * 40, "e" * 40, "a" * 64, value.lock, object(), object())
    current = [value.origin]
    def origin(operation):
        assert operation is value.operation
        return current[0]
    # Named semantic-operation issuer seam: genuine transport/source issuance
    # is covered separately; this fixture tests the new volume's full kernel.
    monkeypatch.setattr(transport, "active_operation_binding", origin)
    monkeypatch.setattr(transport, "operation_binding", origin)
    value.current = current
    original_hook = value.hook
    def locked():
        assert value.lock._is_owned(), "shared volume callback escaped original operation lock"
        original_hook()
    value.hook = locked
    value.monotonic = lambda: value.clock.value
    value.prepare = lambda: volume.prepare_registered_volume(value.root, operation=value.operation,
        boundary=value.boundary, monotonic=value.monotonic)
    return value


def test_registered_plan_chunk_has_fresh_volume_and_original_live_then_closed_binding(h):
    with h.prepare() as cap:
        assert type(cap) is volume.CountResponseVolume
        binding = volume.volume_binding(cap, live=True)
        assert len(binding) == 9 and binding[:3] == (cap, h.operation, h.mount)
        assert binding[3:6] == (1, "a" * 64, "b" * 64)
        assert cap.observation()["status"] == "live_provisional_count_chunk_volume"
        assert h.namespace.name == volume._namespace(h.origin)
    assert volume.volume_binding(cap) is binding
    assert cap.closed_summary()["status"] == "closed_count_chunk_storage_only"
    assert cap.closed_summary()["authority"]["source_admitted"] is False
    with pytest.raises(volume.CountResponseVolumeRefusal): volume.volume_binding(cap, live=True)
    assert h.image.exists() and h.mount.exists()
    assert all(args[1] in ("create", "attach", "info") for args, unused in h.calls)


def fabricated_system_entry(h, monkeypatch, *, name=".fseventsd", make=True):
    """Fake rootUID/native device metadata, never chown/native/mount calls."""
    control = {"uid": 0, "gid": None, "mode": 0o700, "device": h.host_device + 101}
    original_stat, original_hook = os.stat, h.command_hook
    def names(verb):
        original_hook(verb)
        if make and verb == "info" and h.attached and not (h.mount / name).exists():
            (h.mount / name).mkdir(mode=0o700)
            if control["gid"] is None: control["gid"] = original_stat(h.mount).st_gid
    h.command_hook = names
    def changed(*args, **kwargs):
        info = original_stat(*args, **kwargs); value = os.fspath(args[0])
        component = Path(value).name
        if component in (name, "capture", "claim", "checkpoint"):
            fields = {key: getattr(info, key) for key in dir(info) if key.startswith("st_")}
            fields["st_dev"] = control["device"]
            if component == name:
                fields.update(st_uid=control["uid"], st_gid=control["gid"],
                    st_mode=stat.S_IFMT(info.st_mode) | control["mode"])
            return SimpleNamespace(**fields)
        return info
    from types import SimpleNamespace
    monkeypatch.setattr(os, "stat", changed)
    return control


def test_original_optional_system_tuple_is_captured_before_source_and_never_reads_contents(h, monkeypatch):
    fabricated_system_entry(h, monkeypatch)
    real_open, calls = os.open, []
    def opened(name, *args, **kwargs):
        calls.append(os.fspath(name))
        assert Path(name).name != ".fseventsd", "root-owned system contents must not be opened"
        return real_open(name, *args, **kwargs)
    monkeypatch.setattr(os, "open", opened)
    monkeypatch.setattr(os, "supports_dir_fd", os.supports_dir_fd | {opened})  # Truthful test-only forwarding declaration.
    with h.prepare() as cap:
        first = volume.volume_system_entries(cap, h.operation)
        assert first is volume.volume_system_entries(cap, h.operation) and type(first) is tuple
        assert first[0][0] == ".fseventsd" and first[0][1][2:] == (0, h.mount.stat().st_gid, stat.S_IFDIR | 0o700)
        assert first[0][1][0] == h.host_device + 101 and not (h.mount / "claim").exists()
        for name in ("capture", "claim", "checkpoint"): (h.mount / name).mkdir(mode=0o700)
        cap.check()
    assert cap.closed_summary()["status"] == "closed_count_chunk_storage_only"


def test_absent_system_directory_cannot_appear_later_or_be_adopted(h):
    with pytest.raises(volume.CountResponseVolumeRefusal, match="root_membership_changed"):
        with h.prepare() as cap:
            assert volume.volume_system_entries(cap, h.operation) == ()
            (h.mount / ".fseventsd").mkdir(mode=0o700)
            cap.check()
    assert id(cap) in volume._FAILED and (h.mount / ".fseventsd").exists()


@pytest.mark.parametrize("name", ["FOREIGN", ".Spotlight-V100", "claim", "checkpoint"])
def test_unknown_or_source_name_before_baseline_refuses_before_capability(h, monkeypatch, name):
    fabricated_system_entry(h, monkeypatch, name=name)
    with pytest.raises(volume.CountResponseVolumeRefusal, match="root_membership_changed"):
        with h.prepare(): pytest.fail("unexpected pre-source name was adopted")
    assert not volume._MINTED and (h.mount / name).exists()


@pytest.mark.parametrize("field,value", [("uid", 50101), ("gid", 50102), ("mode", 0o755), ("device", -1)])
def test_fixed_known_name_requires_original_system_protection_before_source(h, monkeypatch, field, value):
    control = fabricated_system_entry(h, monkeypatch); control[field] = value
    with pytest.raises(volume.CountResponseVolumeRefusal, match="system_entry_refused"):
        with h.prepare(): pytest.fail("unprotected known name admitted")
    assert not volume._MINTED


@pytest.mark.parametrize("change", ["inode", "uid", "gid", "mode", "missing", "foreign", "symlink"])
def test_postbaseline_system_or_root_change_is_permanent_without_rebaseline(h, monkeypatch, change):
    control = fabricated_system_entry(h, monkeypatch)
    with pytest.raises(volume.CountResponseVolumeRefusal):
        with h.prepare() as cap:
            original = volume.volume_system_entries(cap, h.operation)
            if change in ("uid", "gid", "mode"): control[change] += 1
            elif change == "foreign": (h.mount / "unregistered.refused.json").write_bytes(b"SYNTHETIC")
            else:
                (h.mount / ".fseventsd").rename(h.root / "retained-original-system-directory")
                if change == "inode": (h.mount / ".fseventsd").mkdir(mode=0o700)
                if change == "symlink": (h.mount / ".fseventsd").symlink_to(h.root / "retained-original-system-directory")
            cap.check()
    assert id(cap) in volume._FAILED and original[0][0] == ".fseventsd"


def test_copied_system_tuple_cannot_replace_the_factory_original(h, monkeypatch):
    fabricated_system_entry(h, monkeypatch)
    with pytest.raises(volume.CountResponseVolumeRefusal, match="system_entry_changed"):
        with h.prepare() as cap:
            state = volume._MINTED[id(cap)][2]
            original = volume.volume_system_entries(cap, h.operation)
            state["system_entries"] = tuple(list(original))
            cap.check()
    assert id(cap) in volume._FAILED


def test_closed_original_volume_rejects_late_foreign_root_membership(h):
    with h.prepare() as cap: pass
    (h.mount / "unregistered.refused.json").write_bytes(b"SYNTHETIC")
    with pytest.raises(volume.CountResponseVolumeRefusal, match="root_membership_changed"):
        volume.volume_binding(cap)


def test_system_names_policy_cannot_expand_into_a_new_adoption_catalogue(h, monkeypatch):
    monkeypatch.setattr(volume, "SYSTEM_ENTRY_NAMES", frozenset((".fseventsd", "OTHER")))
    with pytest.raises(volume.CountResponseVolumeRefusal, match="system_entry_refused"):
        with h.prepare(): pytest.fail("expanded catalogue admitted")
    assert not h.calls


def test_same_original_plan_chunk_cannot_be_restarted_after_first_creation(h):
    with h.prepare(): pass
    before = len(h.calls)
    with pytest.raises(volume.CountResponseVolumeRefusal, match="already_used"):
        with h.prepare(): pytest.fail("spent chunk namespace reused")
    assert len(h.calls) == before and h.image.exists()


def test_namespace_is_only_exact_plan_digest_and_bounded_chunk(h):
    assert volume._namespace(h.origin) == volume.NAMESPACE_PREFIX + "-" + "a" * 64 + "-chunk001"
    for chunk in (0, 134, True):
        h.current[0] = (*h.origin[:4], chunk, *h.origin[5:])
        with pytest.raises(volume.CountResponseVolumeRefusal): volume._operation_origin(h.operation, active=True)
    h.current[0] = (*h.origin[:10], "../not-a-plan", *h.origin[11:])
    with pytest.raises(volume.CountResponseVolumeRefusal): volume._operation_origin(h.operation, active=True)
    assert h.calls == []


@pytest.mark.parametrize("kind", ["exact_deadline", "backwards"])
def test_registered_one_hour_is_strict_and_clock_failure_is_permanent(h, kind):
    cap = None
    with pytest.raises(volume.CountResponseVolumeRefusal, match="deadline|clock_refused|failure_latched"):
        with h.prepare() as cap:
            state = volume._MINTED[id(cap)][2]
            h.clock.value = state["begin"] + 3600 if kind == "exact_deadline" else state["begin"] - 1
            cap.check()
    assert cap is not None and id(cap) not in volume._ISSUED
    h.clock.value = 20
    with pytest.raises(volume.CountResponseVolumeRefusal): cap.closed_summary()
    assert h.image.exists() and h.mount.exists()


def test_eight_workers_serialize_shared_volume_callbacks_without_global_clock_race(h):
    with h.prepare() as cap:
        with ThreadPoolExecutor(max_workers=8) as workers:
            futures = [workers.submit(lambda: [cap.check() for unused in range(8)]) for unused in range(8)]
            for result in futures: result.result(timeout=10)
    assert cap.closed_summary()["chunk"] == 1 and h.boundaries > 64


def test_operation_origin_replacement_cannot_be_restored_after_detected_drift(h):
    with pytest.raises(volume.CountResponseVolumeRefusal):
        with h.prepare() as cap:
            h.current[0] = tuple(list(h.origin))
            with pytest.raises(volume.CountResponseVolumeRefusal): cap.check()
            h.current[0] = h.origin
            cap.check()
    assert h.image.exists() and id(cap) not in volume._ISSUED


@pytest.mark.parametrize("field,value", [("flags", 0), ("owner", 999999), ("fstype", "hfs")])
def test_original_native_mount_predicates_still_refuse(h, field, value):
    h.native_change = lambda row: {**row, field: value}
    with pytest.raises(volume.CountResponseVolumeRefusal):
        with h.prepare(): pytest.fail("bad original kernel identity admitted")


def test_postclose_original_image_or_device_drift_vetoes_reloader(h):
    with h.prepare() as cap: pass
    h.node_change = lambda row: {**row, "st_ino": row["st_ino"] + 1}
    with pytest.raises(volume.CountResponseVolumeRefusal, match="device_node_changed"):
        volume.volume_binding(cap)
    h.node_change = lambda row: row
    with pytest.raises(volume.CountResponseVolumeRefusal): cap.closed_summary()


def test_late_filesystem_identity_cannot_be_rebaselined(h):
    with pytest.raises(volume.CountResponseVolumeRefusal, match="native_identity_changed"):
        with h.prepare() as cap:
            h.native_change = lambda row: {**row, "fsid": (0, 0)}
            cap.check()
    assert id(cap) not in volume._ISSUED


def test_kernel_predicate_ast_is_unchanged_from_closed_body_volume():
    names = ("_StatFS64", "_platform", "_native_statfs", "_directory", "_backing", "_mount_identity",
        "_entities", "_mounted_descriptor", "_device_node_stat", "_check_mount", "_node_pin", "_native_contract",
        "_fresh_root_identity", "_root_enforcement_record", "_enforce_new_root")
    class Normalize(ast.NodeTransformer):
        def visit_Name(self, node):
            if node.id == "CountResponseVolumeRefusal": node.id = "IsolatedVolumeRefusal"
            return node
        def visit_Constant(self, node):
            if type(node.value) is str: node.value = node.value.replace("count_volume_", "isolated_")
            return node
    for name in names:
        old = ast.parse(textwrap.dedent(inspect.getsource(getattr(prior, name))))
        new = ast.parse(textwrap.dedent(inspect.getsource(getattr(volume, name))))
        assert ast.dump(Normalize().visit(new), include_attributes=False) == ast.dump(old, include_attributes=False)


def test_new_volume_policy_separates_source_cap_and_virtual_container():
    value = volume.policy()
    assert value["virtual_bytes"] == 8 * 1024 ** 3 and value["source_byte_ceiling"] == 4 * 1024 ** 3
    assert value["maximum_seconds"] == 3600 and value["subprocess_seconds"] == 120
    assert value["maximum_chunks"] == 133 and value["extra_tickets_per_chunk"] == 16
    assert value["payload_output_component"] == "capture" and value["external_claim_component"] == "claim"
    assert value["virtual_image_bytes_are_source_budget"] is False
    assert value["authority"]["source_admitted"] is value["authority"]["ready_for_backtest"] is False
    assert prior.MAXIMUM_SECONDS == 300


def active_capacity_ticket(h, monkeypatch):
    """Named typed-ticket issuer seam; no real reservation/source authority."""
    budget = transport.accounting
    ticket = object.__new__(budget.CountAttemptTicket)
    original = (ticket, h.origin[1], h.origin[2], h.origin[4], 1, 5, 5, 1,
        "1" * 64, "2" * 64, "3" * 64, 2097152, h.origin[3], b"fabricated")
    def issued(value):
        budget.require(value is ticket, "attempt_ticket_binding_changed")
        return original
    monkeypatch.setattr(budget, "active_ticket_binding", issued)
    return ticket


def test_preservation_origin_is_live_original_once_and_retained_fd_is_readonly(h):
    with h.prepare() as cap:
        original = volume.preservation_volume_origin(cap, h.operation)
        assert len(original) == 10 and original[:3] == (cap, h.operation, h.mount)
        assert original[4][:3] == original[5][:3]
        assert original[4][-1] == 0o700 and len(original[6]) == 9 and len(original[7]) == 6
        assert original[8] is cap._anchor
        assert fcntl.fcntl(original[3], fcntl.F_GETFL) & os.O_ACCMODE == os.O_RDONLY
        assert volume.preservation_volume_origin(cap, h.operation) is original
        copied = list(original); copied[2] = Path("/fabricated/not-original")
        assert volume.preservation_volume_origin(cap, h.operation) is original
        duplicate = os.dup(original[3])
    try:
        # This independent live duplicate is the prospective negative lease's
        # own resource. The old accessor does not reopen or adopt any inode.
        assert os.fstat(duplicate).st_ino == original[4][1]
        with pytest.raises(volume.CountResponseVolumeRefusal):
            volume.preservation_volume_origin(cap, h.operation)
    finally: os.close(duplicate)


def test_preservation_origin_never_mints_from_failed_or_cross_operation_volume(h):
    with pytest.raises(volume.CountResponseVolumeRefusal):
        with h.prepare() as cap:
            with pytest.raises(volume.CountResponseVolumeRefusal):
                volume.preservation_volume_origin(cap, object())
            volume.preservation_volume_origin(cap, h.operation)
    assert cap not in volume._PRESERVATION_ORIGINS


def test_preservation_origin_registry_replacement_cannot_issue_a_new_nonce(h):
    with pytest.raises(volume.CountResponseVolumeRefusal):
        with h.prepare() as cap:
            original = volume.preservation_volume_origin(cap, h.operation)
            volume._PRESERVATION_ORIGINS[cap] = (*original[:-1], object())
            volume.preservation_volume_origin(cap, h.operation)
    assert id(cap) not in volume._ISSUED


def test_capacity_gate_rechecks_original_host_and_mounted_native_before_dispatch(h, monkeypatch):
    ticket = active_capacity_ticket(h, monkeypatch)
    with h.prepare() as cap:
        before, commands = len(h.native_reads), len(h.calls)
        assert cap.check_capacity_before_dispatch(ticket) is None
        assert len(h.native_reads) > before and len(h.calls) == commands


@pytest.mark.parametrize("kind", ["host_free", "mount_free", "host_fsid", "mount_fsid", "wrong_ticket", "not_live_op"])
def test_capacity_failure_is_before_dispatch_and_cannot_be_rebased(h, monkeypatch, kind):
    ticket = active_capacity_ticket(h, monkeypatch)
    with pytest.raises((volume.CountResponseVolumeRefusal, transport.accounting.DurableCountBudgetRefusal,
            transport.CountTransportRefusal)):
        with h.prepare() as cap:
            if kind == "host_free": h.host_change = lambda row: {**row, "bavail": 0}
            elif kind == "mount_free": h.native_change = lambda row: {**row, "bavail": 0}
            elif kind == "host_fsid": h.host_change = lambda row: {**row, "fsid": (0, 0)}
            elif kind == "mount_fsid": h.native_change = lambda row: {**row, "fsid": (0, 0)}
            elif kind == "wrong_ticket": ticket = object()
            else:
                def inactive(unused): raise transport.CountTransportRefusal("REFUSED: count_operator_not_live")
                monkeypatch.setattr(transport, "active_operation_binding", inactive)
            cap.check_capacity_before_dispatch(ticket)
    assert id(cap) not in volume._ISSUED
    h.host_change = h.native_change = lambda row: row
    with pytest.raises(volume.CountResponseVolumeRefusal): cap.closed_summary()


def test_fresh_capacity_thresholds_match_initial_fixed_thresholds_exactly(h, monkeypatch):
    ticket = active_capacity_ticket(h, monkeypatch)
    with h.prepare() as cap:
        h.host_change = lambda row: {**row, "bsize": 4096, "bavail": (9 * 1024 ** 3) // 4096}
        h.native_change = lambda row: {**row, "bsize": 4096, "bavail": (4 * 1024 ** 3) // 4096}
        cap.check_capacity_before_dispatch(ticket)



@pytest.fixture
def source_volume(tmp_path,monkeypatch,request):
    """Named BEFORE-birth issuer/native/command seams; real tmp FDs, no image."""
    import ast
    from types import ModuleType
    tree=ast.parse(Path(volume.__file__).read_bytes())
    tree.body=[node for node in tree.body if not (isinstance(node,ast.Assign) and any(
        isinstance(target,ast.Tuple) and any(isinstance(item,ast.Name) and item.id=="_source_volume_internal_caller"
            for item in target.elts) for target in node.targets))]
    module=ModuleType("fictional_source_volume_prebirth");module.__file__=volume.__file__
    exec(compile(tree,volume.__file__,"exec"),module.__dict__)
    monkeypatch.setitem(globals(),"volume",module)
    h=request.getfixturevalue("h")
    import sys as actual_sys
    # Preserve real original-frame introspection under the named Darwin seam.
    monkeypatch.setattr(module,"sys",SimpleNamespace(**{**vars(actual_sys),"platform":"darwin"}))
    session=object.__new__(coordinator.SourceProductionPreparedCountSession)
    source=(session,object(),object(),tuple(object() for unused in range(9)),h.plan,h.root,
        "d"*40,"e"*40,(),"f"*64,h.lock,"2026-11-08T12:00:00Z",10.0,object())
    session._anchor=session._identity=source
    prep=object.__new__(transport.SourceProductionPreparingCountOperation)
    prep_policy={"schema":"fictional_SOURCE_preparing_operation","source_rights":False}
    prep_proto=hash_payload(prep_policy)
    origin=(prep,session,source,h.plan,h.root,"d"*40,"e"*40,"a"*64,1,h.lock,prep_proto,"c"*64,object())
    prep._anchor=prep._identity=origin
    failed=[False];counts=[]
    def session_binding(value):
        counts.append("session");assert value is session
        if failed[0]:raise RuntimeError("fictional_failed_SOURCE_session")
        return source
    monkeypatch.setattr(coordinator,"source_production_prepared_session_binding",session_binding)
    monkeypatch.setattr(coordinator,"source_production_prepared_session_boundary",lambda value:session_binding(value))
    def operation_binding(value):
        assert value is prep and session_binding(session) is origin[2]
        return origin
    monkeypatch.setattr(transport,"source_production_preparing_operation_binding",operation_binding)
    # Install this fixture's explicitly fabricated operation issuer before
    # the original volume registry pins the original getter and its code.
    module._source_preparing_binding=module._source_preparing_binding_factory()
    monkeypatch.setattr(transport,"source_production_preparing_policy",lambda:prep_policy)
    monkeypatch.setattr(module,"SOURCE_PRODUCTION_VOLUME_POLICY_SHA256",hash_payload(module.source_production_volume_policy()))
    monkeypatch.setattr(module,"SOURCE_VOLUME_VIEW_POLICY_SHA256",hash_payload(module.source_volume_view_policy()))
    monkeypatch.setattr(module,"time",SimpleNamespace(monotonic=h.monotonic))
    h.clock.value=100.0;h.namespace=h.parent/module._source_namespace(origin)
    h.image,h.mount=h.namespace/module.IMAGE_NAME,h.namespace/module.MOUNT_NAME
    h.current_entities[-1]["mount-point"]=str(h.mount)
    # Explicit mounted-child-device metadata seam; no chown/mount/device write.
    actual_stat=os.stat
    def member_stat(path,*args,**kwargs):
        info=actual_stat(path,*args,**kwargs)
        if Path(os.fspath(path)).name in ("capture","claim","checkpoint","quarantine"):
            fields={name:getattr(info,name) for name in dir(info) if name.startswith("st_")}
            fields["st_dev"]=h.host_device+101;return SimpleNamespace(**fields)
        return info
    monkeypatch.setattr(os,"stat",member_stat)
    binding=[None];operation=[None];members=[]
    def permission(value):
        assert binding[0] is not None and binding[0][0] is value;return binding[0]
    def link_op(op,permit):
        import sys
        assert module.production_source_volume_link_factory_frame(sys._getframe(1),permit,op)
        assert operation[0] is not None and operation[0][0] is op and binding[0][0] is permit;return operation[0]
    monkeypatch.setattr(coordinator,"source_permission_binding",permission)
    monkeypatch.setattr(coordinator,"production_source_root_members",lambda op:tuple(members),raising=False)
    monkeypatch.setattr(transport,"production_operation_linking_binding",link_op,raising=False)
    monkeypatch.setattr(transport,"production_operation_original_binding",lambda op:operation[0] if op is operation[0][0] else None,raising=False)
    h.source_session,h.source_origin,h.source_prep=session,source,prep
    h.source_calls,h.source_failed,h.source_members=counts,failed,members
    h.prepare_source=lambda:module.prepare_source_production_volume_for_prepared_session(h.root,
        session=session,operation=prep,boundary=h.boundary,monotonic=h.monotonic)
    def link(cap):
        vb=module.source_production_prepared_volume_binding(cap,prep,session)
        permit=object();liveop=object.__new__(transport.CountCaptureOperation)
        budget=object()
        op=(liveop,budget,h.plan,object(),1,"6"*64,"7"*64,h.root,"d"*40,"e"*40,"a"*64,h.lock,object(),object())
        liveop._anchor=liveop._identity=op;operation[0]=op
        bound=(permit,object(),(),object(),(),source,origin,vb,(),source[3],"8"*64,3610.0,h.lock,object())
        binding[0]=bound
        return module.link_production_source_volume(permit,liveop),bound,op
    h.link_source=link
    module.source_volume_entries_registered,module._source_volume_internal_caller,module.production_source_volume_link_factory_frame=module._install_source_volume_entries()
    return h


def test_source_volume_origin_reuses_same_live_session_once(source_volume):
    h = source_volume
    assert volume._source_operation_origin(h.source_prep, h.source_session) is h.source_prep._anchor
    assert h.source_calls == ["session"]


@pytest.mark.parametrize("drift", ["getter_alias", "getter_code"])
def test_source_volume_pins_the_issuer_and_latches_on_drift(source_volume, monkeypatch, drift):
    h = source_volume
    def forged(value):
        return value._anchor
    with pytest.raises(volume.CountResponseVolumeRefusal, match="failure_latched"), h.prepare_source() as cap:
        with monkeypatch.context() as patch:
            if drift == "getter_alias":
                patch.setattr(transport, "source_production_preparing_operation_binding", forged)
            else:
                original = transport.source_production_preparing_operation_binding
                patch.setattr(original, "__code__", original.__code__.replace(co_name="substituted_volume_issuer"))
            with pytest.raises(volume.CountResponseVolumeRefusal, match="capability_changed"):
                volume.source_production_prepared_volume_binding(cap, h.source_prep, h.source_session)
        with pytest.raises(volume.CountResponseVolumeRefusal, match="failure_latched"):
            volume.source_production_prepared_volume_binding(cap, h.source_prep, h.source_session)


def test_source_volume_lock_lookup_does_not_expose_the_issued_record(source_volume):
    h = source_volume
    with pytest.raises(volume.CountResponseVolumeRefusal, match="failure_latched"), h.prepare_source() as cap:
        state = volume._SOURCE_MINTED[id(cap)][2]
        with pytest.raises(volume.CountResponseVolumeRefusal, match="factory_required"):
            volume._source_record_links(state)
        with pytest.raises(volume.CountResponseVolumeRefusal, match="failure_latched"):
            volume.source_production_prepared_volume_binding(cap, h.source_prep, h.source_session)


def test_source_volume_birth_zero_rights_original11_and_original10(source_volume):
    h=source_volume
    with h.prepare_source() as cap:
        original=volume.source_production_prepared_volume_binding(cap,h.source_prep,h.source_session)
        assert len(original)==11 and original[8:10]==(100.0,3610.0)
        pin=volume.source_production_preservation_volume_origin(cap,h.source_prep,h.source_session)
        assert volume.source_production_preservation_volume_origin(cap,h.source_prep,h.source_session) is pin
        assert fcntl.fcntl(pin[3],fcntl.F_GETFL)&os.O_ACCMODE==os.O_RDONLY
        raw=volume.source_production_prepared_volume_descriptor(cap,h.source_prep,h.source_session)
        assert json.loads(raw)["source_or_FD_capability"] is False
        assert h.namespace.name.startswith("count-production-source-20261108-v1-")
    assert h.image.exists() and h.mount.exists()


def test_source_volume_link_sameFD_creator_roster_and_expired_live_terminal(source_volume):
    h=source_volume
    with h.prepare_source() as cap:
        origin=volume.source_production_preservation_volume_origin(cap,h.source_prep,h.source_session)
        view,permission,op=h.link_source(cap)
        binding=volume.volume_binding(view,live=True)
        assert binding[1] is op[0] and binding[2] is origin[2]
        facts=volume.production_source_checkpoint_volume_facts(view)
        assert facts[0] is binding and len(facts)==10 and facts[1] is origin[4]
        path=h.mount/"capture";path.mkdir(mode=0o700)
        h.source_members.append(("capture",path,volume._directory(path.lstat())))
        view.check()
        # Zero-rights SOURCE getter retains lineage after publication, without
        # recursing through active SourcePermission or pretending root empty.
        assert volume.source_production_prepared_volume_binding(cap,h.source_prep,h.source_session) is permission[7]
    h.source_failed[0]=True;before=len(h.source_calls)
    terminal=volume.production_source_volume_terminal_binding(view)
    assert volume.production_source_volume_terminal_binding(view) is terminal
    assert len(h.source_calls)==before
    assert view.closed_summary()["status"]=="closed_production_source_volume_only"


def test_source_view_original_preservation_accessor_sameFD_and_no_new_open(source_volume):
    h=source_volume
    with h.prepare_source() as cap:
        prior=volume.source_production_preservation_volume_origin(cap,h.source_prep,h.source_session)
        view,permission,op=h.link_source(cap)
        descriptors=tuple(sorted(os.listdir('/dev/fd')))
        original=volume.preservation_volume_origin(view,op[0])
        assert len(original)==10 and original[0] is view and original[1] is op[0]
        assert original[2:8]==prior[2:8] and original[8] is view._anchor
        assert volume.preservation_volume_origin(view,op[0]) is original
        assert fcntl.fcntl(original[3],fcntl.F_GETFL)&os.O_ACCMODE==os.O_RDONLY
        assert tuple(sorted(os.listdir('/dev/fd')))==descriptors
        assert volume.volume_system_entries(view,op[0])==()
        for unrelated in (cap,object.__new__(volume.PreparingCountVolume),
                object.__new__(volume.ProductionPreparingCountVolume)):
            with pytest.raises(volume.CountResponseVolumeRefusal):volume.preservation_volume_origin(unrelated,op[0])
    assert volume.volume_system_entries(view,op[0])==()
    assert volume.production_source_volume_terminal_binding(view)


@pytest.mark.parametrize("drift", ("roster", "backing"))
def test_source_volume_after_close_detects_physical_drift_and_latches(source_volume, drift):
    h = source_volume
    with h.prepare_source() as cap:
        view, permission, operation = h.link_source(cap)
    h.source_failed[0] = True
    calls = len(h.source_calls)
    view.check_after_close()
    assert len(h.source_calls) == calls
    changed = h.mount / "unissued"
    if drift == "roster":
        changed.mkdir(mode=0o700)
    else:
        h.image.chmod(0o644)
    with pytest.raises(volume.CountResponseVolumeRefusal):
        view.check_after_close()
    if drift == "roster":
        changed.rmdir()
    else:
        h.image.chmod(0o600)
    with pytest.raises(volume.CountResponseVolumeRefusal):
        view.closed_summary()
    assert len(h.source_calls) == calls


def test_source_view_wrong_preservation_owner_permanently_latches(source_volume):
    h=source_volume
    with pytest.raises(volume.CountResponseVolumeRefusal):
        with h.prepare_source() as cap:
            view,permission,op=h.link_source(cap)
            original=volume.preservation_volume_origin(view,op[0])
            with pytest.raises(volume.CountResponseVolumeRefusal):volume.preservation_volume_origin(view,object())
            volume._SOURCE_VIEW_FAILED.clear()
            with pytest.raises(volume.CountResponseVolumeRefusal):volume.preservation_volume_origin(view,op[0])
            assert fcntl.fcntl(original[3],fcntl.F_GETFL)&os.O_ACCMODE==os.O_RDONLY


def test_source_volume_caller_state_callback_permanently_refuses(source_volume):
    h=source_volume;reached=[]
    with pytest.raises(volume.CountResponseVolumeRefusal):
        with h.prepare_source() as cap:
            reached.append(cap)
            with pytest.raises(volume.CountResponseVolumeRefusal):cap._guarded(lambda state:state)
            assert id(cap) in volume._SOURCE_FAILED
            volume.source_production_prepared_volume_binding(cap,h.source_prep,h.source_session)
    assert len(reached)==1


def test_source_volume_unauthorized_membership_not_adopted_after_restore(source_volume):
    h=source_volume;reached=[]
    with pytest.raises(volume.CountResponseVolumeRefusal):
        with h.prepare_source() as cap:
            view,permission,op=h.link_source(cap);reached.append(view)
            path=h.mount/"capture";path.mkdir(mode=0o700)
            with pytest.raises(volume.CountResponseVolumeRefusal):view.check()
            h.source_members.append(("capture",path,volume._directory(path.lstat())))
            volume._SOURCE_VIEW_FAILED.clear()
            with pytest.raises(volume.CountResponseVolumeRefusal):view.check()
    assert len(reached)==1


def test_source_volume_lazy_require_rebind_refuses_before_any_physical_work(source_volume):
    h=source_volume;context=h.prepare_source();before=len(h.calls)
    original=volume.require;volume.require=lambda *args:None
    try:
        with pytest.raises(volume.CountResponseVolumeRefusal):context.__enter__()
    finally:volume.require=original
    assert len(h.calls)==before and not h.image.exists()


@pytest.mark.parametrize("fault,code",[("host_fsid","count_volume_host_native_identity_changed"),
    ("host_free","count_volume_host_capacity_refused"),("mount_free","count_volume_mount_capacity_refused"),
    ("ticket","count_volume_ticket_changed"),(None,None)])
def test_source_view_capacity_names_the_actual_cause(source_volume,monkeypatch,fault,code):
    h=source_volume;ticket=object();reached=[]
    def run():
        with h.prepare_source() as cap:
            view,permission,op=h.link_source(cap)
            row=(object() if fault=="ticket" else ticket,op[1],op[2],1,*(None,)*10)
            monkeypatch.setattr(transport.accounting,"active_ticket_binding",lambda value:row)
            if fault=="host_fsid":h.host_change=lambda value:{**value,"fsid":(0,0)}
            if fault=="host_free":h.host_change=lambda value:{**value,"bavail":0}
            if fault=="mount_free":h.native_change=lambda value:{**value,"bavail":0}
            try:view.check_capacity_before_dispatch(ticket)
            except volume.CountResponseVolumeRefusal as error:reached.append(str(error));raise
            reached.append(None)
    if fault is None:run();assert reached==[None]
    else:
        with pytest.raises(volume.CountResponseVolumeRefusal):run()
        assert reached==["REFUSED: "+code]
