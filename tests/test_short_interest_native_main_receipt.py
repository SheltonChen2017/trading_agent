"""Source-free fabricated Root→Main custody tests; no actual native job.

The named kernel/profile/original-reader boundaries use ordinary temporary
inodes and real raw pipes. They are not APFS, launchd, source or OS proof.
Unchanged original _Files creation/freeze/RO transfer code executes throughout.
"""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
from types import SimpleNamespace

import pytest

from data.hashing import canonical_json, hash_bytes, hash_payload
from scripts import short_interest_native_main_receipt as m

# Only protected-I/O cases require POSIX; pure parsing, transport and early
# refusal checks must remain active on the supported Windows host.
_POSIX_CAPTURE_ONLY = pytest.mark.skipif(
    not hasattr(os, "getuid"),
    reason=(
        "the protected-capture runtime requires POSIX ownership and mode "
        "semantics (os.getuid, O_NOFOLLOW, 0o600/0o700, symlinks); it cannot "
        "execute on this host, see the lane record SI-CR17-002"
    ),
)

p = m.p
HEAD, REMOTE, OPERATION = "a" * 40, "b" * 40, "c" * 32


@pytest.fixture(autouse=True)
def no_actual_external_operations(monkeypatch):
    def denied(*args, **kwargs):
        raise AssertionError("Actual native/source/credential operation forbidden")
    external_names=("_native_command", "_launch_worker", "_launch_service", "_platform", "_native_statfs", "_device_node", "_guard")
    original_external={name:getattr(p,name) for name in external_names}
    for name in external_names:
        monkeypatch.setattr(p, name, denied)
    for name in ("_CHILDREN", "_WAITS", "_OBSERVED", "_AUTHENTICATED"):
        monkeypatch.setattr(m, name, {})
    for name in ("_OBSERVED_FAILED", "_AUTHENTICATED_FAILED"): monkeypatch.setattr(m, name, set())
    monkeypatch.setattr(m, "_HELD", []); monkeypatch.setattr(m, "_USED", False)
    for name in ("_FILE_CREATORS", "_RO_ORIGINS", "_RO_HANDOFFS"):
        monkeypatch.setattr(p, name, {})
    class HoldObserved(BaseException): pass
    holds = []
    def hold(state):
        holds.append(state); m._HELD.append(state); raise HoldObserved()
    monkeypatch.setattr(m, "_hold", hold)
    yield SimpleNamespace(holds=holds, HoldObserved=HoldObserved,original_external=original_external)
    # Explicit test-only descriptor drain of fabricated states; production has
    # no corresponding recovery/disposal route and never resets old evidence.
    for state in holds:
        for name in ("publication", "root_file", "reader", "config", "main_directory", "root_directory", "directory", "config_directory", "code"):
            value = state.get(name)
            if value is not None:
                try: value.close()
                except BaseException: pass


@pytest.fixture
def kernel(tmp_path, monkeypatch, request):
    profile = getattr(request, "param", p.LOCAL_MAIN_V1)
    """Named fabricated immutable flags; real original publication and RO FDs."""
    kernel_profile = profile
    flags, offsets, events, directories, directory_paths, links = {}, {}, [], [], {}, {}
    actual_fstat, actual_stat, actual_lstat = os.fstat, os.stat, os.lstat
    def overlay(info):
        key = info.st_dev, info.st_ino
        result = {name: getattr(info, name) for name in dir(info) if name.startswith("st_")}
        result["st_flags"] = flags.get(key, getattr(info, "st_flags", 0))
        result["st_ctime_ns"] += offsets.get(key, 0)
        # Named APFS all-entry-nlink seam. Ordinary POSIX temporary-directory
        # nlink semantics are not evidence of this fixed Darwin/APFS profile.
        if key in directory_paths:
            result["st_nlink"] = links[key] + len(os.listdir(directory_paths[key]))
        return SimpleNamespace(**result)
    monkeypatch.setattr(os, "fstat", lambda fd: overlay(actual_fstat(fd)))
    monkeypatch.setattr(os, "stat", lambda path, *args, **kw: overlay(actual_stat(path, *args, **kw)))
    monkeypatch.setattr(os, "lstat", lambda path, *args, **kw: overlay(actual_lstat(path, *args, **kw)))
    def set_flags(fd, value):
        info = actual_fstat(fd); key = info.st_dev, info.st_ino
        assert type(value) is int and value == flags.get(key, getattr(info, "st_flags", 0)) | p.UF_IMMUTABLE
        flags[key] = value; offsets[key] = offsets.get(key, 0) + 1; events.append((key, value))
    monkeypatch.setattr(p, "_set_file_flags", set_flags)
    class Directory:
        """Explicit temporary-host ancestry seam, not a real local profile."""
        def __init__(self, kind, *, create=False, profile=None):
            assert create is False and profile is kernel_profile
            self.path = tmp_path / kind; self.path.mkdir(mode=0o700, exist_ok=True)
            self.fd = os.open(self.path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
            self.parent = os.open(tmp_path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
            native = actual_fstat(self.fd); key = native.st_dev, native.st_ino
            if key not in directory_paths: directory_paths[key] = self.path; links[key] = native.st_nlink
            self.initial5 = p._stamp(os.fstat(self.fd))[:5]; self.closed = False
            p._bind_profile(self, profile); directories.append(self)
        def check(self):
            assert not self.closed
            assert p._stamp(self.path.lstat())[:5] == p._stamp(os.fstat(self.fd))[:5] == self.initial5
        def named(self): assert p._stamp(self.path.lstat())[:5] == self.initial5
        def close(self):
            if not self.closed:
                os.close(self.fd); os.close(self.parent); self.closed = True
    monkeypatch.setattr(p, "_Directory", Directory)
    clock = SimpleNamespace(check=lambda: 290.0); p._bind_profile(clock, profile)
    def publication(kind="root-export", name=m.ROOT_PROJECTION, raw=b'{"fixed":"fabricated"}'):
        directory = Directory(kind, profile=profile)
        initial = p._stamp(os.fstat(directory.fd))
        value = m._Publication(directory, initial, clock, name); value.write(raw)
        return value, directory
    try: yield SimpleNamespace(root=tmp_path, flags=flags, offsets=offsets, events=events,
        directories=directories, links=links, clock=clock, publication=publication, profile=profile)
    finally:
        for directory in directories: directory.close()


@pytest.fixture
def process_boundary(monkeypatch):
    """Real raw pipes and original _launch_root/owned wait; no process launched."""
    processes = []
    class Child:
        status, wait_error, on_ack, initial_stdout, initial_stderr = 0, None, None, b"", b""
        write_error, poll_override, on_wait = None, None, None
        def __init__(self, arguments, **kwargs):
            assert kwargs["shell"] is False and kwargs["close_fds"] is True
            self.args, self.pid, self.waits, self.acks = arguments, 7654, [], []
            ro, self.wo = os.pipe(); re, self.we = os.pipe()
            self.stdout, self.stderr = os.fdopen(ro, "rb", buffering=0), os.fdopen(re, "rb", buffering=0)
            child = self
            class Input:
                closed = False
                def write(self, raw):
                    if child.write_error is not None: raise child.write_error
                    child.acks.append(raw); return len(raw)
                def flush(self): pass
                def close(self):
                    if not self.closed:
                        self.closed = True
                        if child.on_ack is not None: child.on_ack(child)
            self.stdin = Input(); processes.append(self)
            if self.initial_stdout: os.write(self.wo, self.initial_stdout)
            if self.initial_stderr: os.write(self.we, self.initial_stderr)
        def finish_writes(self):
            for name in ("wo", "we"):
                fd = getattr(self, name)
                if fd is not None: os.close(fd); setattr(self, name, None)
        def wait(self, *, timeout):
            self.waits.append(timeout)
            if self.wait_error is not None: raise self.wait_error
            if self.on_wait is not None: self.on_wait()
            return self.status
        def poll(self): return self.poll_override if self.poll_override is not None else self.status if self.wo is None and self.we is None else None
    monkeypatch.setattr(m.subprocess, "Popen", Child)
    try: yield SimpleNamespace(Child=Child, processes=processes)
    finally:
        for child in processes:
            child.finish_writes(); child.stdout.close(); child.stderr.close()


@_POSIX_CAPTURE_ONLY
def test_policy_freeze_exact_eight_source_closure_and_no_source_authority():
    m.registered()
    assert len(m.code_paths()) == len(set(m.code_paths())) == 8
    assert hash_payload(m.policy()) == m.PROTOCOL_SHA256
    assert m.authority()["durable_custody_observation_only"] is True
    assert all(value is False or type(value) is int and value == 0
        for key, value in m.authority().items() if key != "durable_custody_observation_only")
    assert p.policy(p.LOCAL_MAIN_V1)["Main_receipt"] != "durable_writing_unavailable"


@pytest.mark.parametrize("raw", [b'{"x":1,"x":1}', b'{"x":NaN}', b'{"x":1.0}', b'{ "x":1}', b'{"x":1}\n', b'[]', b'{}\n\n'])
def test_strict_canonical_no_boolean_alias_or_duplicate_json(raw):
    with pytest.raises(m.NativeMainReceiptRefusal): m._json(raw)


def test_strict_types_and_large_native_timestamps():
    assert m._exact({"x": 0}, {"x": False}) is False
    assert m._stamp([1, 2, 3, 4, 384, 1, 9, 1762000000000000001, 1762000000000000002])[-1] == 1762000000000000002
    with pytest.raises(m.NativeMainReceiptRefusal): m._stamp([True] * 9)
    with pytest.raises(m.NativeMainReceiptRefusal): m._flags(True)
    with pytest.raises(m.NativeMainReceiptRefusal): m._flags(0)


def test_pending_anchor_refuses_before_private_or_code_open(tmp_path, monkeypatch):
    monkeypatch.setattr(m, "ROOT", tmp_path); monkeypatch.setattr(m, "registered", lambda: None)
    monkeypatch.setattr(p, "_guard", lambda *args: None)
    def denied(*args, **kwargs): raise AssertionError("private/code read before pending anchor refusal")
    monkeypatch.setattr(p, "_Code7", denied); monkeypatch.setattr(m, "_directory", denied)
    with pytest.raises(m.NativeMainReceiptRefusal, match="main_anchor_pending"):
        with m.load_registered(HEAD, REMOTE): pytest.fail("pending receipt yielded")


@_POSIX_CAPTURE_ONLY
def test_raw_reader_drains_two_coalesced_lines_without_textio_buffer_loss():
    r, w = os.pipe(); os.write(w, b'{"n":1762000000000000001}\n{"n":2}\n'); os.close(w)
    value = m._Lines(r, SimpleNamespace(check=lambda: 1))
    try:
        assert m._json(value.read(), wire=True)["n"] == 1762000000000000001
        assert value.read() == b'{"n":2}\n'; value.finish()
    finally: os.close(r)


@pytest.mark.parametrize("raw", [b"missing-newline", b"x" * 4096 + b"\n", b"{}\nextra"])
@_POSIX_CAPTURE_ONLY
def test_raw_reader_refuses_incomplete_overlong_or_extra_after_ack(raw):
    r, w = os.pipe(); os.write(w, raw); os.close(w)
    value = m._Lines(r, SimpleNamespace(check=lambda: 1))
    try:
        with pytest.raises(m.NativeMainReceiptRefusal): value.read(); value.finish()
        with pytest.raises(m.NativeMainReceiptRefusal, match="main_latched"): value.read()
    finally: os.close(r)


def test_clock_permanently_latches_regression_and_late_deadline(monkeypatch):
    ticks = iter([5.0, 5.0, 305.001, 6.0]); monkeypatch.setattr(m.time, "monotonic", lambda: next(ticks))
    clock = m._Deadline()
    with pytest.raises(m.NativeMainReceiptRefusal, match="main_deadline"): clock.check()
    with pytest.raises(m.NativeMainReceiptRefusal, match="main_latched"): clock.check()


@_POSIX_CAPTURE_ONLY
def test_original_publication_ro_handoff_and_original_descriptor_held(kernel):
    value, directory = kernel.publication(); descriptor = value.descriptor()
    assert value.initial != tuple(descriptor["directory_native_full9"])
    assert type(value.files) is p._Files and kernel.events
    assert p._descriptor_access(value.files.originals[m.ROOT_PROJECTION][0]) == os.O_RDONLY
    held = m._HeldArtifact(directory, descriptor, m.ROOT_PROJECTION, kernel.clock)
    descriptor["native_full9"][8] += 1
    assert held.raw == b'{"fixed":"fabricated"}'
    held.audit(); value.close(); value.named(); held.audit(); held.close(); held.named()


@pytest.mark.parametrize("mutation", ["ctime", "flags", "bytes", "mode", "hardlink", "rename", "extra", "directory", "nlink"])
@_POSIX_CAPTURE_ONLY
def test_original_metadata_drift_never_reseals_or_rebaselines(kernel, mutation):
    value, directory = kernel.publication(); descriptor = value.descriptor()
    held = m._HeldArtifact(directory, descriptor, m.ROOT_PROJECTION, kernel.clock)
    path = directory.path / m.ROOT_PROJECTION; info = path.lstat(); key = info.st_dev, info.st_ino
    if mutation == "ctime": kernel.offsets[key] += 1
    elif mutation == "flags": kernel.flags[key] = 0
    elif mutation == "bytes": path.write_bytes(b'{"fixed":"fabricated!"}')
    elif mutation == "mode": path.chmod(0o640)
    elif mutation == "hardlink": os.link(path, directory.path / "other")
    elif mutation == "rename": path.rename(directory.path / "other")
    elif mutation == "extra": (directory.path / "other").write_bytes(b"extra")
    elif mutation == "directory": os.utime(directory.path, None)
    elif mutation == "nlink":
        info = directory.path.lstat(); kernel.links[(info.st_dev, info.st_ino)] += 1
    with pytest.raises((m.NativeMainReceiptRefusal, p.SupervisionRefusal)): held.audit()
    with pytest.raises(m.NativeMainReceiptRefusal, match="main_latched"): held.audit()
    held.close(); value.close()


@_POSIX_CAPTURE_ONLY
def test_postclose_original_metadata_drift_is_still_negative(kernel):
    value, directory = kernel.publication(); held = m._HeldArtifact(directory, value.descriptor(), m.ROOT_PROJECTION, kernel.clock)
    value.close(); held.close(); key = tuple((directory.path / m.ROOT_PROJECTION).lstat().__dict__[name] for name in ("st_dev", "st_ino"))
    kernel.offsets[key] += 1
    with pytest.raises(m.NativeMainReceiptRefusal): held.named()


@_POSIX_CAPTURE_ONLY
def test_original_owned_root_wait_requires_both_raw_eof_and_actual_zero(process_boundary):
    Child = process_boundary.Child; Child.initial_stdout = b'{"one":1}\n{"two":2}\n'
    child = m._launch_root(HEAD, REMOTE, OPERATION); child.finish_writes()
    pump = m._Pump(child, SimpleNamespace(check=lambda: 2))
    assert pump.read() == b'{"one":1}\n'; assert pump.read() == b'{"two":2}\n'
    with pytest.raises(m.NativeMainReceiptRefusal): m._wait(child, pump)
    pump.finish(); row = m._wait(child, pump)
    assert type(row[1]) is int and row[1] == 0 and len(child.waits) == 1
    assert row[2] == hash_bytes(b'{"one":1}\n{"two":2}\n')


@pytest.mark.parametrize("copy_kind", ["origin", "wait", "wait_and_stdout"])
@_POSIX_CAPTURE_ONLY
def test_original_launch_and_wait_tuple_identity_cannot_be_copied_or_rebaselined(process_boundary, copy_kind):
    child = m._launch_root(HEAD, REMOTE, OPERATION); child.finish_writes()
    pump = m._Pump(child, SimpleNamespace(check=lambda: 1)); pump.finish()
    if copy_kind == "origin":
        m._CHILDREN[child] = tuple(list(m._CHILDREN[child]))
    else:
        row = list(m._WAITS[child])
        if copy_kind == "wait_and_stdout":
            pump.stdout.extend(b"new caller baseline"); row[2] = hash_bytes(bytes(pump.stdout))
        m._WAITS[child] = tuple(row)
    with pytest.raises(m.NativeMainReceiptRefusal, match="main_factory"): m._wait(child, pump)


@pytest.mark.parametrize("status", [True, False, 1, -9, None])
@_POSIX_CAPTURE_ONLY
def test_nonzero_unknown_and_boolean_root_wait_cannot_issue_receipt(process_boundary, status):
    process_boundary.Child.status = status
    child = m._launch_root(HEAD, REMOTE, OPERATION); child.finish_writes(); pump = m._Pump(child, SimpleNamespace(check=lambda: 1))
    with pytest.raises(m.NativeMainReceiptRefusal, match="main_exit"): pump.finish()
    assert child not in m._WAITS


@_POSIX_CAPTURE_ONLY
def test_wait_failure_and_late_clock_are_not_a_success(process_boundary):
    child = m._launch_root(HEAD, REMOTE, OPERATION); child.finish_writes()
    child.wait_error = subprocess.TimeoutExpired("fabricated-controlled-command", 1)
    pump = m._Pump(child, SimpleNamespace(check=lambda: 1))
    with pytest.raises(subprocess.TimeoutExpired): pump.finish()
    assert child not in m._WAITS


@_POSIX_CAPTURE_ONLY
def test_original_deadline_is_rechecked_after_actual_zero_wait(process_boundary):
    state = {"late": False}
    def check():
        m.require(not state["late"], "main_deadline"); return 1
    process_boundary.Child.on_wait = staticmethod(lambda: state.update(late=True))
    child = m._launch_root(HEAD, REMOTE, OPERATION); child.finish_writes(); pump = m._Pump(child, SimpleNamespace(check=check))
    with pytest.raises(m.NativeMainReceiptRefusal, match="main_deadline"): pump.finish()
    assert child not in m._WAITS and len(child.waits) == 1


@pytest.mark.parametrize("problem", ["stderr", "extra_stdout", "overlong", "args", "forged_wait"])
@_POSIX_CAPTURE_ONLY
def test_pipe_negative_bytes_and_forged_launch_wait_are_rejected(process_boundary, problem):
    Child = process_boundary.Child
    if problem == "stderr": Child.initial_stderr = b"sensitive dynamic text must never become diagnostics"
    elif problem == "extra_stdout": Child.initial_stdout = b"extra"
    elif problem == "overlong": Child.initial_stdout = b"x" * 4096
    child = m._launch_root(HEAD, REMOTE, OPERATION); child.finish_writes()
    if problem == "args":
        child.args = ["forged"]
        with pytest.raises(m.NativeMainReceiptRefusal): m._Pump(child, SimpleNamespace(check=lambda: 1))
        return
    pump = m._Pump(child, SimpleNamespace(check=lambda: 1))
    if problem == "forged_wait":
        m._WAITS[child] = (m._origin(child), 0, hash_bytes(b""), hash_bytes(b""), None, object())
        with pytest.raises((m.NativeMainReceiptRefusal, AttributeError)): m._wait(child, pump)
    else:
        with pytest.raises(m.NativeMainReceiptRefusal): pump.finish() if problem == "extra_stdout" else pump.read()
    if problem == "stderr": assert pump.stderr and pump.blocks


def test_failure_diagnostics_never_emit_exception_text_or_dynamic_type():
    secret = "SECRET /private/path dynamic actor"
    error = RuntimeError(secret); result = m.failure_summary(error)
    assert secret not in canonical_json(result) and "RuntimeError" not in canonical_json(result)
    assert m.failure_summary(m.NativeMainReceiptRefusal("REFUSED: main_bytes"))["contract_code"] == "main_bytes"


def _fabricated_body(kernel, manifest):
    def native9(size): return [1, 2, os.getuid(), os.getgid(), 384, 1, size, 1762000000000000001, 1762000000000000002]
    dirs = {name: m._directory(name, profile=kernel.profile) for name in ("root-export", "main-receipt")}
    return {"schema": "si-native-root-closure-projection-v1", "storage_profile": p._profile_id(kernel.profile),
        "runtime_head": HEAD, "actual_remote": REMOTE, "policy_sha256": p._policy_sha(kernel.profile),
        "spec_sha256": "1" * 64, "nonce": "2" * 32, "producer_pid": 4321,
        "actual_kernel_exit": 0, "actual_child_exit": 0,
        "marker": {"sha256": "3" * 64, "native_full9": native9(500), "original_flags": 2},
        "inventory": {"sha256": "4" * 64, "native_full9": native9(1000), "original_flags": 2, "bytes": 1000},
        "code_manifest_sha256": hash_payload(manifest), "native_inventory_sha256": "5" * 64,
        "config_identity7_sha256": "6" * 64, "load_window9_sha256": "7" * 64,
        "root_context_snapshot_sha256": "8" * 64,
        "host_directory_originals": {name: list(p._stamp(os.fstat(value.fd))) for name, value in dirs.items()},
        "authority": p.authority()}


@pytest.mark.parametrize("drift", [None, "sha256", "native_full9", "original_flags", "bytes", "boolean_flags"])
@_POSIX_CAPTURE_ONLY
def test_projection_inventory_reference_matches_authenticated_original_marker(kernel, monkeypatch, drift):
    manifest = {name: hash_bytes(name.encode()) for name in m.code_paths()}
    body = _fabricated_body(kernel, manifest); native = {"EXPLICIT_FABRICATED_NATIVE": True}
    body["native_inventory_sha256"] = hash_payload(native)
    original = dict(body["inventory"]); instances = []
    class OriginalReader:
        def __init__(self, head, remote, spec, observer, pid, marker, *, profile):
            assert head == HEAD and remote == REMOTE and profile is p.LOCAL_MAIN_V1
            assert marker["stamp"] is body["marker"]["native_full9"]
            self.inventory, self.native, self.closed = {"code_manifest": manifest}, native, False
            self.marker = {"inventory_sha256": original["sha256"], "inventory_original_stamp": original["native_full9"],
                "inventory_original_flags": original["original_flags"], "inventory_bytes": original["bytes"]}
            instances.append(self)
        def audit(self): pass
        def current_association(self, clock): clock.check()
        def close(self): self.closed = True
    monkeypatch.setattr(p, "_OriginalRead", OriginalReader)
    if drift == "sha256": body["inventory"][drift] = "9" * 64
    elif drift == "native_full9": body["inventory"][drift] = [*body["inventory"][drift][:-1], 9]
    elif drift == "original_flags": body["inventory"][drift] = 6
    elif drift == "bytes": body["inventory"][drift] += 1
    elif drift == "boolean_flags": body["inventory"]["original_flags"] = True
    if drift:
        with pytest.raises(m.NativeMainReceiptRefusal, match="main_original"):
            m._originals(HEAD, REMOTE, body, SimpleNamespace(manifest=manifest), kernel.clock)
        assert instances[0].closed
    else:
        assert m._originals(HEAD, REMOTE, body, SimpleNamespace(manifest=manifest), kernel.clock) is instances[0]
        instances[0].close()


@pytest.fixture
def composition(kernel, process_boundary, monkeypatch):
    """Explicit Root projection/native-config seams; whole Main path is real."""
    manifest = {name: hash_bytes(("FABRICATED " + name).encode()) for name in m.code_paths()}
    class Code:
        def __init__(self): self.manifest, self.closed, self.fail_close = manifest, False, False
        def audit(self): assert not self.closed
        def close(self):
            self.closed = True
            if self.fail_close: raise m.NativeMainReceiptRefusal("REFUSED: main_code")
        def named(self): pass
    class Source:
        def __init__(self): self.closed = False
        def audit(self, named=False): assert named or not self.closed
        def current_association(self, clock): clock.check()
        def close(self): self.closed = True
        def named(self): pass
    code = Code(); clock = kernel.clock
    binding = m._binding(HEAD, REMOTE, OPERATION, profile=kernel.profile); body = _fabricated_body(kernel, manifest)
    pub, root_dir = kernel.publication(raw=canonical_json(body).encode()); descriptor = pub.descriptor()
    monkeypatch.setattr(m, "_entry", lambda *args, **kwargs: (clock, binding, code))
    sources, configs = [], []
    def originals(*args): value = Source(); sources.append(value); return value
    def config(*args, **kwargs): value = Source(); configs.append(value); return m._directory("bootstrap", profile=kernel.profile), value
    monkeypatch.setattr(m, "_originals", originals); monkeypatch.setattr(m, "_config", config)
    Child = process_boundary.Child
    ready = {**binding, "event": "projection_ready", "root_pid": 7654, "projection": descriptor}
    Child.initial_stdout = (canonical_json(ready) + "\n").encode()
    def on_ack(child):
        assert len(child.acks) == 1 and m._json(child.acks[0], wire=True)["event"] == "main_original_projection_open"
        # Original projection has been opened RO before Root publisher closes.
        pub.audit(); pub.close(); pub.named()
        os.write(child.wo, (canonical_json({**ready, "event": "projection_closed"}) + "\n").encode())
        child.finish_writes()
    Child.on_ack = staticmethod(on_ack)
    yield SimpleNamespace(kernel=kernel, Child=Child, Code=Code, code=code, clock=clock, body=body,
        pub=pub, root_dir=root_dir, descriptor=descriptor, sources=sources, configs=configs)
    pub.close()


@_POSIX_CAPTURE_ONLY
def test_full_main_handoff_actual_owned_wait_and_original_counterreceipt(composition, process_boundary):
    value = m.coordinate_registered(HEAD, REMOTE, OPERATION); summary = value.public_summary()
    child = process_boundary.processes[0]
    assert len(child.waits) == 1 and child.acks
    assert summary["actual_root_exit"] == 0 and summary["authority"] == m.authority()
    assert summary["status"] == "closed_candidate_requires_outer_actual_exit_and_committed_anchor"
    raw = (composition.kernel.root / "main-receipt" / m.MAIN_RECEIPT).read_bytes(); body = m._json(raw)
    assert body["actual_root_exit"] == 0 and body["root_projection"] == composition.descriptor
    assert summary["receipt_sha256"] == hash_bytes(raw)
    assert type(summary["receipt_native_full9_json"]) is str
    assert hash_payload(json.loads(summary["receipt_native_full9_json"])) == summary["receipt_native_full9_sha256"]
    assert len(raw) <= 4096 and composition.sources[0].closed and composition.code.closed


@_POSIX_CAPTURE_ONLY
def test_main_observation_copied_factory_frame_and_restored_bytes_do_not_undo_failure(composition):
    value = m.coordinate_registered(HEAD, REMOTE, OPERATION); row = m._OBSERVED[id(value)]
    forged = object.__new__(m.MainReceiptObservation)
    copy = (forged, *row[1:]); forged._anchor = copy; m._OBSERVED[id(forged)] = copy
    with pytest.raises(m.NativeMainReceiptRefusal, match="main_factory"): forged.public_summary()
    pump = row[3]; original = bytes(pump.stdout); pump.stdout.extend(b"drift")
    with pytest.raises(m.NativeMainReceiptRefusal, match="main_factory"): value.public_summary()
    pump.stdout[:] = original
    with pytest.raises(m.NativeMainReceiptRefusal, match="main_latched"): value.public_summary()


@_POSIX_CAPTURE_ONLY
def test_final_code_close_failure_vetoes_main_observation_and_retains_evidence(composition, no_actual_external_operations):
    composition.code.fail_close = True
    with pytest.raises(m.NativeMainReceiptRefusal, match="main_code"):
        m.coordinate_registered(HEAD, REMOTE, OPERATION)
    assert not m._OBSERVED
    # Counterreceipt may exist provisionally; no outer successful completion
    # or committed independent anchor exists and no loader admits it.
    assert (composition.kernel.root / "main-receipt" / m.MAIN_RECEIPT).exists()


@_POSIX_CAPTURE_ONLY
def test_missing_closed_frame_can_never_publish_main_receipt(composition, process_boundary, no_actual_external_operations):
    def no_closed(child): child.finish_writes()
    composition.Child.on_ack = staticmethod(no_closed)
    with pytest.raises(no_actual_external_operations.HoldObserved): m.coordinate_registered(HEAD, REMOTE, OPERATION)
    assert not m._OBSERVED and not (composition.kernel.root / "main-receipt" / m.MAIN_RECEIPT).exists()
    assert no_actual_external_operations.holds[0]["root_file"].fd is not None


@_POSIX_CAPTURE_ONLY
def test_epipe_before_owned_wait_retains_original_fds_and_raw_bytes_even_if_poll_claims_zero(composition,
        process_boundary, no_actual_external_operations):
    process_boundary.Child.poll_override = 0  # Insufficient caller-poll seam.
    process_boundary.Child.write_error = BrokenPipeError(32, "SECRET must never be printed")
    with pytest.raises(no_actual_external_operations.HoldObserved): m.coordinate_registered(HEAD, REMOTE, OPERATION)
    state = no_actual_external_operations.holds[0]
    assert state["root_file"].fd is not None and state["pump"].stdout and not m._WAITS
    assert not (composition.kernel.root / "main-receipt" / m.MAIN_RECEIPT).exists()


def test_public_factories_reject_json_and_constructor_flags():
    for cls in (m.MainReceiptObservation, m.AuthenticatedDurableMainReceipt):
        with pytest.raises(m.NativeMainReceiptRefusal, match="main_factory"): cls()
        forged = object.__new__(cls)
        with pytest.raises(m.NativeMainReceiptRefusal, match="main_factory"): forged.public_summary()


def test_strict_anchor_rejects_boolean_wait_and_overbudget_elapsed(monkeypatch):
    anchor = {"schema": "si-native-main-committed-anchor-v1", "runtime_head": HEAD,
        "native_policy_sha256": p._policy_sha(p.LOCAL_MAIN_V1), "protocol_sha256": m.PROTOCOL_SHA256,
        "receipt_sha256": "1" * 64, "receipt_native_full9_sha256": "2" * 64,
        "receipt_directory_full9_sha256": "3" * 64, "receipt_original_flags": 2,
        "projection_sha256": "4" * 64, "projection_native_full9_sha256": "5" * 64,
        "outer_stdout_sha256": "6" * 64, "outer_actual_exit": 0, "outer_stderr_bytes": 0, "outer_elapsed_ns": 1000}
    monkeypatch.setattr(m.subprocess, "run", lambda *args, **kwargs: SimpleNamespace(returncode=0))
    assert m._anchor_value(anchor, HEAD) is anchor
    for key, value in (("outer_actual_exit", False), ("outer_stderr_bytes", False),
                       ("outer_elapsed_ns", 300000000001), ("receipt_original_flags", True)):
        with pytest.raises(m.NativeMainReceiptRefusal): m._anchor_value({**anchor, key: value}, HEAD)


def test_caller_fabricated_registry_row_is_not_an_authenticated_factory_receipt(monkeypatch):
    class Held(m._Latched):
        def __init__(self): super().__init__(); self.closed = False
        def validate(self): return self._run(lambda: m.require(not self.closed, "main_closed"))
    held = Held(); value = object.__new__(m.AuthenticatedDurableMainReceipt)
    row = value, canonical_json({"authority": m.authority()}), held
    value._anchor = row; m._AUTHENTICATED[id(value)] = row
    with pytest.raises(m.NativeMainReceiptRefusal, match="main_factory"): value.public_summary()


@pytest.mark.parametrize("kernel", [p.LOCAL_MAIN_V1, p.LOCAL_MAIN_CURRENT_V2], indirect=True)
@pytest.mark.parametrize("late_error", [False, True])
@_POSIX_CAPTURE_ONLY
def test_root_exports_ready_then_same_original_closed_only_after_ack_and_all_exits(kernel, monkeypatch,
        no_actual_external_operations, late_error):
    profile = kernel.profile
    manifest = {name: hash_bytes(("FABRICATED " + name).encode()) for name in m.code_paths()}
    body = _fabricated_body(kernel, manifest); raw = canonical_json(body).encode(); frames = []
    class Code:
        manifest = None
        def audit(self): pass
        def named(self): pass
        def close(self):
            if late_error: raise m.NativeMainReceiptRefusal("REFUSED: main_code")
    code = Code(); code.manifest = manifest
    monkeypatch.setattr(m, "_entry", lambda *args, **kwargs: (kernel.clock, m._binding(HEAD, REMOTE, OPERATION, profile=profile), code))
    root_value = object()
    def coordinate(*args, profile):
        assert args == (HEAD, REMOTE) and profile is kernel.profile
        return root_value
    class Projection:
        def canonical_bytes(self): return raw
        def remaining_seconds(self): return 280.0
    def project(value):
        assert value is root_value  # Explicit LIVE Root factory boundary, never JSON reconstruction.
        return Projection()
    original_project = project
    def project(value):
        result = original_project(value); p._bind_profile(result, profile); return result
    monkeypatch.setattr(p, "coordinate_registered", coordinate); monkeypatch.setattr(p, "project_root_closure", project)
    monkeypatch.setattr(m, "_wire", lambda value, fd=1: frames.append(value))
    ack = {**m._binding(HEAD, REMOTE, OPERATION, profile=profile), "event": "main_original_projection_open",
        "root_pid": os.getpid(), "main_pid": os.getppid(), "projection_sha256": hash_bytes(raw)}
    r, w = os.pipe(); os.write(w, (canonical_json(ack) + "\n").encode()); os.close(w)
    try:
        if late_error:
            with pytest.raises(no_actual_external_operations.HoldObserved): m.root_export(HEAD, REMOTE, OPERATION, input_fd=r, profile=profile)
            assert [frame["event"] for frame in frames] == ["projection_ready"]
            assert no_actual_external_operations.holds[0]["projection"] is not None
        else:
            m.root_export(HEAD, REMOTE, OPERATION, input_fd=r, profile=profile)
            assert [frame["event"] for frame in frames] == ["projection_ready", "projection_closed"]
            assert frames[0]["projection"] == frames[1]["projection"]
            assert frames[0]["projection"]["native_full9"][6] == len(raw)
    finally: os.close(r)


@pytest.fixture
def durable(composition, monkeypatch):
    """Committed Git/outer observation seam after genuine Main composition.

    The anchor pins the original published receipt seal. This fixture never
    supplies a Root capability or a caller-selected Popen wait to the loader.
    """
    profile = composition.kernel.profile
    public = m.coordinate_registered(HEAD, REMOTE, OPERATION, profile=profile).public_summary()
    anchor = {"schema": m._schema("si-native-main-committed-anchor-v1", profile), "runtime_head": HEAD,
        "native_policy_sha256": p._policy_sha(profile), "protocol_sha256": m._protocol(profile),
        **{name: public[name] for name in ("receipt_sha256", "receipt_native_full9_sha256",
            "receipt_directory_full9_sha256", "receipt_original_flags", "projection_sha256", "projection_native_full9_sha256")},
        "outer_stdout_sha256": hash_bytes((canonical_json(public) + "\n").encode()),
        "outer_actual_exit": 0, "outer_stderr_bytes": 0, "outer_elapsed_ns": 1000000000}
    monkeypatch.setattr(m, "ROOT", composition.kernel.root)
    anchor = m._tag(anchor, profile)
    path = m.ROOT / m._anchor_path(profile); path.parent.mkdir(parents=True); path.write_bytes((canonical_json(anchor) + "\n").encode()); path.chmod(0o600)
    anchor_raw = path.read_bytes()
    def git(arguments):
        assert arguments[0] == "show"
        head, name = arguments[1].split(":", 1)
        assert head == HEAD
        if name == m._anchor_path(profile).as_posix(): return anchor_raw
        assert name in m.code_paths()
        return ("FABRICATED " + name).encode()
    monkeypatch.setattr(p, "_git", git); monkeypatch.setattr(m, "registered", lambda **kwargs: None)
    monkeypatch.setattr(p, "_guard", lambda *args: None)
    monkeypatch.setattr(p, "_Code7", lambda *args: composition.Code())
    monkeypatch.setattr(m.subprocess, "run", lambda *args, **kw: SimpleNamespace(returncode=0))
    yield SimpleNamespace(anchor=anchor, path=path, composition=composition)


@_POSIX_CAPTURE_ONLY
def test_durable_loader_uses_committed_original_seal_and_historical_code_and_stays_held(durable):
    with m.load_registered(HEAD, REMOTE) as receipt:
        assert type(receipt) is m.AuthenticatedDurableMainReceipt
        assert receipt.public_summary()["status"] == "authenticated_durable_main_custody_observation"
        row = m._AUTHENTICATED[id(receipt)]; held = row[2]
        assert held.main_file.fd is not None and held.root_file.fd is not None
        assert held.anchor_holder.fd is not None
        assert receipt.public_summary()["authority"]["accounting_resolution_admitted"] is False
    with pytest.raises(m.NativeMainReceiptRefusal, match="main_closed"): receipt.public_summary()


@_POSIX_CAPTURE_ONLY
def test_original_factory_frame_cannot_be_transplanted_to_copied_receipt(durable):
    with m.load_registered(HEAD, REMOTE) as receipt:
        original = m._AUTHENTICATED[id(receipt)]
        forged = object.__new__(m.AuthenticatedDurableMainReceipt)
        row = (forged, *original[1:]); forged._anchor = row; m._AUTHENTICATED[id(forged)] = row
        with pytest.raises(m.NativeMainReceiptRefusal, match="main_factory"): forged.public_summary()
        assert receipt.public_summary()["authority"]["source_admitted"] is False


@pytest.mark.parametrize("after_close", [False, True])
@_POSIX_CAPTURE_ONLY
def test_anchor_ancestor_redirection_is_negative_even_when_original_file_stamp_and_bytes_match(durable, after_close):
    holder = m._Anchor(HEAD); original = holder.original
    if after_close: holder.close()
    parent = durable.path.parent; renamed = parent.with_name(parent.name + "-moved")
    parent.rename(renamed); parent.symlink_to(renamed, target_is_directory=True)
    assert p._stamp(durable.path.lstat()) == original
    try:
        with pytest.raises(m.NativeMainReceiptRefusal, match="main_anchor_changed"):
            holder.named() if after_close else holder.audit()
    finally: holder.close()


@pytest.mark.parametrize("mutation", ["copied_receipt", "receipt_flags", "root_flags", "anchor", "root_dir", "historical_code"])
@_POSIX_CAPTURE_ONLY
def test_durable_loader_never_adopts_copied_changed_or_wrong_epoch_evidence(durable, monkeypatch, mutation):
    kernel = durable.composition.kernel
    receipt = kernel.root / "main-receipt" / m.MAIN_RECEIPT
    root = kernel.root / "root-export" / m.ROOT_PROJECTION
    if mutation == "copied_receipt":
        raw = receipt.read_bytes(); receipt.unlink(); receipt.write_bytes(raw); receipt.chmod(0o600)
    elif mutation in {"receipt_flags", "root_flags"}:
        info = (receipt if mutation == "receipt_flags" else root).lstat(); kernel.flags[(info.st_dev, info.st_ino)] = 0
    elif mutation == "anchor": durable.path.write_bytes(b"{}\n")
    elif mutation == "root_dir": os.utime(root.parent, None)
    elif mutation == "historical_code":
        original = p._git
        monkeypatch.setattr(p, "_git", lambda args: b"CHANGED HISTORICAL CODE" if args[1].endswith(":" + m.DRIVER) else original(args))
    with pytest.raises((m.NativeMainReceiptRefusal, p.SupervisionRefusal)):
        with m.load_registered(HEAD, REMOTE): pytest.fail("changed original admitted")


@_POSIX_CAPTURE_ONLY
def test_well_formed_but_uncommitted_anchor_is_never_admitted(durable, monkeypatch):
    """SI-CR27-005: the held anchor must equal the committed bytes, not just parse."""
    committed = {**durable.anchor, "outer_elapsed_ns": durable.anchor["outer_elapsed_ns"] + 1}
    original = p._git
    monkeypatch.setattr(p, "_git", lambda args: (canonical_json(committed) + "\n").encode()
        if args[1].endswith(":" + m.ANCHOR.as_posix()) else original(args))
    with pytest.raises(m.NativeMainReceiptRefusal, match="main_anchor_changed"):
        with m.load_registered(HEAD, REMOTE): pytest.fail("uncommitted anchor admitted")


@_POSIX_CAPTURE_ONLY
def test_anchor_runtime_head_must_be_an_ancestor_of_the_loading_head(durable, monkeypatch):
    """SI-CR27-005: a failed merge-base ancestry check refuses the anchor."""
    monkeypatch.setattr(m.subprocess, "run", lambda *args, **kwargs: SimpleNamespace(returncode=1))
    with pytest.raises(m.NativeMainReceiptRefusal, match="main_anchor_changed"):
        with m.load_registered(HEAD, REMOTE): pytest.fail("non-ancestor runtime head admitted")


@pytest.mark.parametrize("mutation", ["root_flags", "anchor", "clock", "association"])
@_POSIX_CAPTURE_ONLY
def test_held_durable_getter_permanently_latches_late_mutation(durable, monkeypatch, mutation):
    # SI-CR27-005: record each getter refusal inside the context; a close-time
    # refusal must not stand in for a getter that stopped rechecking.
    codes = []
    with pytest.raises((m.NativeMainReceiptRefusal, AssertionError)):
        with m.load_registered(HEAD, REMOTE) as receipt:
            held = m._AUTHENTICATED[id(receipt)][2]
            if mutation == "root_flags":
                info = held.root_file.path.lstat(); durable.composition.kernel.flags[(info.st_dev, info.st_ino)] = 0
            elif mutation == "anchor": durable.path.write_bytes(b"{}\n")
            elif mutation == "clock":
                monkeypatch.setattr(held.clock, "check", lambda: m.require(False, "main_deadline"))
            else:
                monkeypatch.setattr(held.reader, "current_association", lambda *args: m.require(False, "main_original"))
            for unused in range(2):
                try: receipt.public_summary()
                except m.NativeMainReceiptRefusal as error: codes.append(str(error))
    assert len(codes) == 2 and "main_latched" not in codes[0] and "main_latched" in codes[1]


@_POSIX_CAPTURE_ONLY
def test_anchor_is_closed_when_current_code_constructor_fails(durable, monkeypatch):
    holders = []; original = m._Anchor
    def anchor(head):
        value = original(head); holders.append(value); return value
    monkeypatch.setattr(m, "_Anchor", anchor)
    def fail(*args): raise m.NativeMainReceiptRefusal("REFUSED: main_code")
    monkeypatch.setattr(p, "_Code7", fail)
    with pytest.raises(m.NativeMainReceiptRefusal, match="main_code"):
        with m.load_registered(HEAD, REMOTE): pytest.fail("failed code yielded")
    assert len(holders) == 1 and holders[0].closed and holders[0].fd is None


@_POSIX_CAPTURE_ONLY
def test_final_durable_close_clock_check_vetoes_after_last_context(durable, monkeypatch):
    with pytest.raises(m.NativeMainReceiptRefusal, match="main_deadline"):
        with m.load_registered(HEAD, REMOTE) as receipt:
            held = m._AUTHENTICATED[id(receipt)][2]; original = held.anchor_holder.named
            def late():
                original(); monkeypatch.setattr(held.clock, "check", lambda: m.require(False, "main_deadline"))
            monkeypatch.setattr(held.anchor_holder, "named", late)


def _bare_loaded(**latched):
    class Item(m._Latched):
        def __init__(self, label, audit_error=None):
            super().__init__(); self.label, self.audit_error = label, audit_error
        def close(self): pass
        def named(self):
            def action():
                if self.audit_error is not None: raise self.audit_error
            return self._run(action)
        check = named
    value = object.__new__(m._Loaded); value.failed = value.closed = False
    for name in ("reader", "config", "main_file", "root_file", "main_directory", "root_directory", "config_directory", "code", "anchor_holder", "clock"):
        item = Item(name, latched.get(name)); setattr(value, name, item)
    return value, Item


def test_close_does_not_replace_the_primary_with_main_latched():
    # The artifact already raised main_bytes; rereading it could only say main_latched.
    value, unused = _bare_loaded(); value.main_file.failed = True
    value.close()
    assert value.closed and value.failed
    with pytest.raises(m.NativeMainReceiptRefusal, match="main_latched"): value.validate()


def test_close_does_not_replace_a_deadline_refusal_with_main_latched():
    value, unused = _bare_loaded(); value.clock.failed = True
    value.close()
    assert value.closed and value.failed


def test_close_still_reports_a_fresh_failure_on_an_unlatched_item():
    error = m.NativeMainReceiptRefusal("REFUSED: main_bytes")
    value, unused = _bare_loaded(root_file=error)
    with pytest.raises(m.NativeMainReceiptRefusal, match="main_bytes"): value.close()
    assert value.closed and value.failed


@pytest.fixture
def stub_loader(monkeypatch):
    class Code:
        def close(self): pass
    class Holder(Code): pass
    h = SimpleNamespace(close_error=None, validated=[])
    class Loaded:
        def __init__(self, *args): pass
        def validate(self): h.validated.append(True)
        def close(self):
            if h.close_error is not None: raise h.close_error
    monkeypatch.setattr(m, "_phase", lambda *a: None); monkeypatch.setattr(m, "registered", lambda: None)
    monkeypatch.setattr(m.p, "_guard", lambda *a: None); monkeypatch.setattr(m.p, "_Code7", lambda *a: Code())
    monkeypatch.setattr(m, "_anchor", lambda head: ({"runtime_head": head, "receipt_sha256": "a" * 64, "projection_sha256": "b" * 64}, Holder()))
    monkeypatch.setattr(m, "_Loaded", Loaded)
    @contextmanager
    def denied(): yield
    monkeypatch.setattr(m.p, "_source_denied", denied)
    return h


def test_cleanup_failure_cannot_replace_a_refusal_from_the_held_body(stub_loader):
    stub_loader.close_error = m.NativeMainReceiptRefusal("REFUSED: main_cleanup")
    with pytest.raises(m.NativeMainReceiptRefusal, match="main_primary"):
        with m.load_registered(HEAD, REMOTE):
            raise m.NativeMainReceiptRefusal("REFUSED: main_primary")


def test_cleanup_failure_still_refuses_when_nothing_else_did(stub_loader):
    stub_loader.close_error = m.NativeMainReceiptRefusal("REFUSED: main_cleanup")
    with pytest.raises(m.NativeMainReceiptRefusal, match="main_cleanup"):
        with m.load_registered(HEAD, REMOTE): pass
    assert stub_loader.validated == [True]


def test_failed_construction_keeps_its_primary_when_cleanup_also_fails(monkeypatch):
    def primary(name): raise m.NativeMainReceiptRefusal("REFUSED: main_primary")
    def secondary(self): raise m.NativeMainReceiptRefusal("REFUSED: main_cleanup")
    monkeypatch.setattr(m, "_directory", primary); monkeypatch.setattr(m._Loaded, "close", secondary)
    with pytest.raises(m.NativeMainReceiptRefusal, match="main_primary"):
        clock = SimpleNamespace(check=lambda: 290); p._bind_profile(clock, p.LOCAL_MAIN_V1)
        m._Loaded(HEAD, REMOTE, clock, object(), {}, object())


def test_current_main_profile_has_new_fixed_protocol_and_absent_anchor_keeps_v1_exact():
    profile = p.LOCAL_MAIN_CURRENT_V2
    assert m._profile() is p.LOCAL_MAIN_V1
    assert m._anchor_path(profile) == Path("research/short_interest_etf/specs/native_main_receipt_anchor_20261107_v2.json")
    assert m._anchor_path(profile) != m.ANCHOR
    assert hash_payload(m.policy()) == "8e99009d217b81aa6720e8b313d495943831679cdb7948d21cf11be590ead4c0"
    assert hash_payload(m.policy(profile)) == m.CURRENT_PROTOCOL_SHA256
    assert m.policy(profile)["maximum_seconds"] == m.policy()["maximum_seconds"] == 300
    assert m.policy(profile)["authority"] == m.authority()
    old = [p.worker.PYTHON, "-B", "-m", m.MODULE, "root-export", "--head", HEAD, "--remote", REMOTE, "--operation", OPERATION]
    assert m._command(HEAD, REMOTE, OPERATION) == old
    assert m._command(HEAD, REMOTE, OPERATION, profile=profile) == old + ["--profile", "current-main-v2"]


def test_current_main_pending_anchor_refuses_before_private_code_or_source_open(tmp_path, monkeypatch):
    profile = p.LOCAL_MAIN_CURRENT_V2; opened = []
    monkeypatch.setattr(m, "ROOT", tmp_path)
    monkeypatch.setattr(m, "registered", lambda **kwargs: None)
    monkeypatch.setattr(p, "_guard", lambda *args: None)
    def denied(*args, **kwargs): opened.append(True); raise AssertionError("No private/code open before new independent anchor")
    monkeypatch.setattr(p, "_Code7", denied); monkeypatch.setattr(m, "_directory", denied)
    with pytest.raises(m.NativeMainReceiptRefusal, match="main_anchor_pending"):
        with m.load_registered(HEAD, REMOTE, profile=profile): pass
    assert opened == []


@pytest.mark.parametrize("kernel", [p.LOCAL_MAIN_CURRENT_V2], indirect=True)
def test_current_main_genuine_publication_profile_tag_rejects_old_identical_stat_descriptor(kernel):
    pub, directory = kernel.publication(); descriptor = pub.descriptor()
    assert descriptor["storage_profile"] == p._profile_id(kernel.profile)
    assert m._descriptor(descriptor, m.ROOT_PROJECTION, profile=kernel.profile) == descriptor
    with pytest.raises(m.NativeMainReceiptRefusal, match="main_shape"):
        m._descriptor(descriptor, m.ROOT_PROJECTION)
    old = {k: value for k, value in descriptor.items() if k != "storage_profile"}
    with pytest.raises(m.NativeMainReceiptRefusal, match="main_shape"):
        m._HeldArtifact(directory, old, m.ROOT_PROJECTION, kernel.clock)
    reader = m._HeldArtifact(directory, descriptor, m.ROOT_PROJECTION, kernel.clock)
    assert reader.raw == pub.files.originals[m.ROOT_PROJECTION][3]
    reader.close(); pub.close()


def test_current_main_wire_rejects_cross_profile_even_when_head_remote_nonce_match():
    old = m._binding(HEAD, REMOTE, OPERATION)
    new = m._binding(HEAD, REMOTE, OPERATION, profile=p.LOCAL_MAIN_CURRENT_V2)
    for actual, expected in ((old, new), (new, old)):
        raw = (canonical_json({**actual, "event": "fixed"}) + "\n").encode()
        with pytest.raises(m.NativeMainReceiptRefusal, match="main_binding"):
            m._packet(raw, expected, "fixed", ())


@pytest.mark.parametrize("kernel", [p.LOCAL_MAIN_CURRENT_V2], indirect=True)
def test_current_main_full_original_handoff_actual_wait_and_distinct_receipt(composition):
    profile = composition.kernel.profile
    value = m.coordinate_registered(HEAD, REMOTE, OPERATION, profile=profile)
    public = value.public_summary(); child = composition.Child
    assert public["schema"] == "si-native-main-observation-v2"
    assert public["storage_profile"] == p._profile_id(profile)
    assert public["protocol_sha256"] == m.CURRENT_PROTOCOL_SHA256
    assert public["actual_root_exit"] == 0 and public["authority"] == m.authority()
    assert p._profile_of(value) is profile
    record = m._OBSERVED[id(value)]
    assert p._profile_of(record[2]) is p._profile_of(record[4]) is profile
    receipt = json.loads((composition.kernel.root / "main-receipt" / m.MAIN_RECEIPT).read_bytes())
    assert receipt["schema"] == "si-native-main-counter-receipt-v2"
    assert receipt["storage_profile"] == receipt["root_projection"]["storage_profile"] == p._profile_id(profile)
    assert m._WAITS[record[2]][1] == 0
    assert not public["authority"]["source_dispatch_authority"]


@pytest.mark.parametrize("kernel", [p.LOCAL_MAIN_CURRENT_V2], indirect=True)
def test_current_main_durable_reader_uses_only_new_independent_anchor_and_closed_originals(durable):
    profile = durable.composition.kernel.profile
    with m.load_registered(HEAD, REMOTE, profile=profile) as value:
        public = value.public_summary()
        assert public["storage_profile"] == p._profile_id(profile)
        assert p._profile_of(value) is profile
    with pytest.raises(m.NativeMainReceiptRefusal, match="main_anchor_pending"):
        with m.load_registered(HEAD, REMOTE): pass


@pytest.mark.parametrize("kernel", [p.LOCAL_MAIN_V1, p.LOCAL_MAIN_CURRENT_V2], indirect=True)
def test_device_drift_still_refuses_original_upfront_seal_without_reading_receipt_body(durable, monkeypatch):
    profile = durable.composition.kernel.profile
    path = durable.composition.kernel.root / "main-receipt" / m.MAIN_RECEIPT
    inode = path.stat().st_ino; original_stamp = p._stamp; opened = []
    def changed(info):
        value = original_stamp(info)
        return (value[0] + 1, *value[1:]) if info.st_ino == inode else value
    monkeypatch.setattr(p, "_stamp", changed)
    def forbidden(*args): opened.append(True); raise AssertionError("No receipt body after original device seal mismatch")
    monkeypatch.setattr(m, "_HeldArtifact", forbidden)
    with pytest.raises(m.NativeMainReceiptRefusal, match="main_original"):
        with m.load_registered(HEAD, REMOTE, profile=profile): pass
    assert opened == []


@pytest.mark.parametrize("kernel", [p.LOCAL_MAIN_CURRENT_V2], indirect=True)
@pytest.mark.parametrize("case", ["nonzero", "missing_EOF", "late_close"])
def test_current_main_original_negative_wait_eof_or_final_close_vetoes_receipt(composition, monkeypatch, case, no_actual_external_operations):
    profile = composition.kernel.profile
    if case == "nonzero": composition.Child.status = 2
    elif case == "missing_EOF":
        def incomplete(child): child.finish_writes()
        composition.Child.on_ack = staticmethod(incomplete)
    else: composition.code.fail_close = True
    with pytest.raises(BaseException) as caught: m.coordinate_registered(HEAD, REMOTE, OPERATION, profile=profile)
    primary = no_actual_external_operations.holds[-1]["error"] if no_actual_external_operations.holds else caught.value
    assert type(primary) is m.NativeMainReceiptRefusal
    assert m.failure_summary(primary)["contract_code"] == {"nonzero": "main_exit", "missing_EOF": "main_wire", "late_close": "main_code"}[case]
    assert not m._OBSERVED


def test_current_main_cli_routes_explicit_profile_without_mutating_default(monkeypatch, capsys):
    calls = []
    def coordinate(head, remote, operation, *, profile):
        calls.append(profile); return SimpleNamespace(public_summary=lambda: {"authority": m.authority()})
    monkeypatch.setattr(m, "coordinate_registered", coordinate)
    assert m.main(["coordinate", "--head", HEAD, "--remote", REMOTE, "--operation", OPERATION,
        "--profile", "current-main-v2"]) == 0
    assert calls == [p.LOCAL_MAIN_CURRENT_V2] and m._profile() is p.LOCAL_MAIN_V1
    capsys.readouterr()



def test_current_main_cli_refusal_retains_its_exact_birth_profile_and_primary(monkeypatch, capfd):
    def refused(*args, **kwargs): raise m.NativeMainReceiptRefusal("REFUSED: main_original")
    monkeypatch.setattr(m, "coordinate_registered", refused)
    assert m.main(["coordinate", "--head", HEAD, "--remote", REMOTE, "--profile", "current-main-v2"]) == 2
    packet = json.loads(capfd.readouterr().out)
    assert packet["schema"] == "si-native-main-process-refusal-v2"
    assert packet["storage_profile"] == p._profile_id(p.LOCAL_MAIN_CURRENT_V2)
    assert packet["failure"]["contract_code"] == "main_original" and packet["authority"] == m.authority()


# New production-only controls use a freshly compiled public driver with explicit
# PRE-BIRTH code/Git/native/transport seams. Real readonly tmp FDs and raw pipes
# exercise the Main observer/collector; they are not APFS, GUI or source proof.
@pytest.fixture
def count_main(tmp_path, monkeypatch, request):
    import ast
    import importlib.util
    import sys
    from types import ModuleType
    from scripts import short_interest_count_response_volume as storage

    tree = ast.parse(Path(m.__file__).read_bytes())
    tree.body = [node for node in tree.body if not (
        isinstance(node, ast.Assign) and any(
            isinstance(target, ast.Tuple) and any(isinstance(item, ast.Name)
                and item.id in ("_COUNT_BODY_CODES","_COUNT_SOURCE_BODY_CODES") for item in target.elts)
            for target in node.targets))]
    fresh = ModuleType("fictional_count_main_prebirth")
    fresh.__file__ = m.__file__
    exec(compile(tree, m.__file__, "exec"), fresh.__dict__)
    fresh.ROOT = tmp_path
    role_mode=getattr(request,"param",None)
    is_source=type(role_mode) is str and role_mode.startswith("source")
    state = SimpleNamespace(guard_failure=False, late_code=False, native_failure=False,
        wait_status=0, stderr=b"", trailing=b"", poll_failure=False, partial=7,
        zero_write=False, duplicate_code=False, on_ack=None, events=[], clocks=[], codes=[], children=[],
        source_roots=("capture", "claim", "checkpoint"), foreign_capture_device=False)
    class Clock:
        def __init__(self,profile=None):
            self.begin = 100.0; self.deadline = 3700.0; self.failed = False
            state.clocks.append(self)
        def check(self):
            if self.failed: raise fresh.NativeMainReceiptRefusal("REFUSED: main_deadline")
            return self.deadline - 100.0
        def tighten(self, deadline):
            self.deadline = min(self.deadline, deadline); self.check()
    class Code:
        def __init__(self, head, remote, clock):
            self.clock = clock; self.closed = False
            self.rows = {"fictional/a.py": (None, tuple(range(9)), b"a"),
                         "fictional/b.py": (None, tuple(range(10,19)), b"b")}
            self.manifest = {name: hash_bytes(row[2]) for name, row in self.rows.items()}
            state.codes.append(self)
        def audit(self):
            state.events.append("code_audit"); self.clock.check()
        def close(self):
            state.events.append("code_close")
            if state.late_code: raise fresh.NativeMainReceiptRefusal("REFUSED: main_code")
            self.closed = True
        def named(self): state.events.append("code_named")
    def guard(*args):
        state.events.append("guard")
        if state.guard_failure: raise fresh.NativeMainReceiptRefusal("REFUSED: main_binding")
    fakep = SimpleNamespace(**vars(p))
    fakep._CountProductionClock = Clock; fakep._Code7 = Code; fakep._guard = guard
    fakep.count_production_registered = lambda: None
    fakep.count_production_source_registered = lambda: None
    fresh.p = fakep
    if is_source:fresh._source_actual_guard=lambda:None

    parent = tmp_path / storage.PARENT
    parent.mkdir(parents=True, mode=0o700)
    parent.chmod(0o700)
    namespace = ("count-production-source-20261108-v1-" if is_source else "count-production-preparing-20261107-v1-") + "d"*64 + "-chunk001"
    directory = parent / namespace; directory.mkdir(mode=0o700)
    mount = directory / storage.MOUNT_NAME; mount.mkdir(mode=0o700)
    backing = directory / storage.IMAGE_NAME; backing.write_bytes(b"fictional-image"); backing.chmod(0o600)
    info = mount.lstat()
    native = {"fsid": (-123,456), "owner": os.getuid(), "flags": 0, "flags_ext":0,
        "type":1, "subtype":0, "fstype":"apfs", "mounted_on":str(mount),
        "mounted_from":"/dev/disk999s1"}
    node = (1,2,info.st_dev,stat.S_IFBLK|0o600,0,0)
    def native_statfs(fd):
        if state.native_failure: return {**native, "fsid": (9,9)}
        return native
    monkeypatch.setattr(storage, "_native_statfs", native_statfs)
    monkeypatch.setattr(storage, "_node_pin", lambda *args: node)
    descriptor = {"schema":("si-count-source-production-preparing-volume-descriptor-v1" if is_source else "si-count-production-preparing-volume-descriptor-v1"),
        "policy_sha256":(storage.SOURCE_PRODUCTION_VOLUME_POLICY_SHA256 if is_source else storage.PRODUCTION_PREPARING_VOLUME_POLICY_SHA256),
        "operator_registration_sha256":"e"*64, "session_code_identity_sha256":"f"*64,
        "session_code_manifest_sha256":"1"*64, "namespace":namespace, "mount":str(mount),
        "chunk":1, "plan_sha256":"d"*64, "root_protection4":list(storage._directory(info)),
        "root_identity4":[info.st_dev,info.st_ino,info.st_uid,info.st_gid],
        "native_identity9":[list(native["fsid"]),*storage._mount_identity(native)[1:]],
        "device_node6":list(node), "backing_identity5":list(storage._backing(backing.lstat())),
        "parents":[[str(item),list(storage._directory(item.lstat()))] for item in (parent,directory)],
        "original_system_entries":[], "original_begin":100.0, "original_deadline":3700.0,
        "mutable_container_not_file_evidence_seal":True, "source_or_FD_capability":False,
        "authority":storage.authority()}
    def opening(nonce=OPERATION, root_pid=7211, main_pid=None):
        code = state.codes[-1] if state.codes else Code(HEAD,REMOTE,Clock())
        value={"schema":fresh._SOURCE_SCHEMA if is_source else fresh._COUNT_SCHEMA,"event":"production_opening","head":HEAD,"remote":REMOTE,
            "operation":nonce,"main_pid":os.getpid() if main_pid is None else main_pid,
            "root_pid":root_pid,"producer_pid":7212,"worker_pid":7213,
            "original_begin":100.0,"original_deadline":3700.0,"code_manifest":dict(code.manifest),
            "code_observations":[{"path":name,"stamp9":list(row[1]),"sha256":hash_bytes(row[2])}
                for name,row in sorted(code.rows.items())],"volume_descriptor":json.loads(canonical_json(descriptor)),
            "retention_sha256":"2"*64,"authority":(fakep.count_production_source_authority() if is_source else fakep.count_production_authority())}
        if state.duplicate_code: value["code_observations"][1]=value["code_observations"][0]
        value["opening_sha256"]=hash_payload(value)
        return value
    class Input:
        def __init__(self, child):
            self.child=child; self.readfd,self.fd=os.pipe(); self.closed=False; self.buffer=bytearray()
        def fileno(self): return self.fd
        def write(self, raw):
            if state.zero_write: return 0
            length=min(state.partial,len(raw));self.buffer.extend(raw[:length])
            while b"\n" in self.buffer:
                line,unused,rest=self.buffer.partition(b"\n");self.buffer[:]=rest
                packet=json.loads(line);state.events.append(packet["event"])
                if packet["event"]=="main_open_ack":
                    if state.on_ack is not None:state.on_ack()
                    self.child.emit((fresh._source_progress if is_source else fresh._count_progress)(self.child.opening,"production_acknowledged"))
                elif packet["event"]=="main_source_begin":
                    members = []
                    for role in state.source_roots:
                        path = mount / role
                        path.mkdir(mode=0o700)
                        info = path.lstat()
                        if role == "capture" and state.foreign_capture_device:
                            info = member_on_other_device(info)
                        members.append([role, list(storage._directory(info))])
                    metadata={"local_settlement_sha256":"5"*64,"source_root_members":members}
                    closed={**fresh._source_closed(self.child.opening,"root_source_first_chunk_closed",metadata),
                        "worker_stdout_sha256":"3"*64,"worker_stderr_sha256":hash_bytes(b""),"GUI_kernel_exit":0}
                    self.child.emit(closed)
                    if state.trailing:os.write(self.child.outwrite,state.trailing)
                    if state.stderr:os.write(self.child.errwrite,state.stderr)
                    self.child.finish_writes()
                elif packet["event"]=="main_drain":
                    closed={**fresh._count_closed(self.child.opening,"root_source_blocked_closed"),
                        "worker_stdout_sha256":"3"*64,"worker_stderr_sha256":hash_bytes(b""),"GUI_kernel_exit":0}
                    self.child.emit(closed)
                    if state.trailing:os.write(self.child.outwrite,state.trailing)
                    if state.stderr:os.write(self.child.errwrite,state.stderr)
                    self.child.finish_writes()
                else: raise AssertionError("Unexpected fictional command")
            return length
        def flush(self): pass
        def close(self):
            if not self.closed:
                os.close(self.fd);os.close(self.readfd);self.closed=True
    class Child:
        def __init__(self, argv, **kwargs):
            assert kwargs["stdin"]==kwargs["stdout"]==kwargs["stderr"]==subprocess.PIPE
            assert kwargs["shell"] is False and kwargs["close_fds"] is True
            self.args=argv;self.pid=7211;self.waits=[]
            ro,self.outwrite=os.pipe();re,self.errwrite=os.pipe()
            self.stdout=os.fdopen(ro,"rb",buffering=0);self.stderr=os.fdopen(re,"rb",buffering=0)
            self.stdin=Input(self);state.children.append(self)
            self.opening=opening(argv[argv.index("--operation")+1],self.pid)
            self.emit(self.opening)
        def emit(self, value):os.write(self.outwrite,(canonical_json(value)+"\n").encode())
        def finish_writes(self):
            for name in ("outwrite","errwrite"):
                fd=getattr(self,name)
                if fd is not None:os.close(fd);setattr(self,name,None)
        def poll(self):
            if state.poll_failure:return 7
            return state.wait_status if self.outwrite is None and self.errwrite is None else None
        def wait(self, *, timeout):self.waits.append(timeout);state.events.append("actual_wait");return state.wait_status
    # Named pre-birth transport only. No process, launchd, device, key or source
    # command is created; all new collector/observer controller bodies are real.
    fresh.subprocess=SimpleNamespace(Popen=Child,PIPE=subprocess.PIPE)
    fresh._COUNT_POPEN_TYPE=Child
    class UnknownHeld(BaseException): pass
    def hold(*args):
        state.events.append("unknown_held");fresh._COUNT_HELD.append(args);raise UnknownHeld()
    fresh._count_unknown_hold=hold;fresh._COUNT_SETTLE_POLLS=2
    def member_on_other_device(info):
        fields = {name: getattr(info, name) for name in ("st_mode", "st_ino", "st_uid", "st_gid")}
        return SimpleNamespace(**fields, st_dev=info.st_dev + 1)
    if is_source:
        original_stat = os.stat
        def source_stat(path, *args, **kwargs):
            info = original_stat(path, *args, **kwargs)
            if state.foreign_capture_device and path == "capture" and kwargs.get("dir_fd") is not None:
                return member_on_other_device(info)
            return info
        monkeypatch.setattr(fresh.os, "stat", source_stat)
    # Named fd0/1/2 identity seam is used only by separate role-controller tests;
    # Main's child and readonly mount/code path FDs remain real ordinary pipes.
    fresh._count_stdio_pin=lambda fd:(fd,"fictional-owned-pipe")
    role_mode=getattr(request,"param",None)
    state.role_writes=[];state.role_messages=[];state.role_caps=[];state.late_source=False
    state.role_after_ack=None;state.role_after_drain=None
    if role_mode=="roles":
        # Explicit pre-birth channel/producer seams for genuine Root/worker
        # controller and opaque issuer bodies. No caller payload is production
        # authority, and no source/session/volume is created by this fixture.
        class Reader:
            def finish(self):state.events.append("input_EOF")
        def receive(role,value,event):
            reader=fresh._COUNT_READERS.setdefault(id(role),Reader())
            packet=(fresh._count_ack(value,"a"*64) if event=="main_open_ack"
                else fresh._count_drain(value))
            packet["main_pid"]=value["main_pid"];state.role_messages.append(event)
            return packet,reader,(canonical_json(packet)+"\n").encode()
        fresh._count_receive=receive
        def write(fd,value):
            state.role_writes.append(value)
            if value["event"]=="production_acknowledged" and state.role_after_ack:
                state.role_after_ack()
        fresh._count_write=write
        class Native:
            def __init__(self,role):self.role=role;self.done=False
            def opening_packet(self):
                body=json.loads(fresh.production_root_role_binding(self.role))
                self.value=opening(body["operation"],os.getpid(),body["main_pid"])
                return self.value
            def accept_main_ack(self,cap):
                raw=fresh.production_main_ack_binding(cap)
                assert raw.endswith(b"\n") and json.loads(raw)["event"]=="main_open_ack"
                state.role_caps.append(cap);state.events.append("opaque_ACK")
                return fresh._count_progress(self.value,"production_acknowledged")
            def drain(self,cap):
                assert json.loads(fresh.production_main_drain_binding(cap))["event"]=="main_drain"
                state.role_caps.append(cap);state.events.append("opaque_DRAIN")
            def closed_packet(self):
                assert self.done
                return {**fresh._count_closed(self.value,"root_source_blocked_closed"),
                    "worker_stdout_sha256":"3"*64,"worker_stderr_sha256":hash_bytes(b""),"GUI_kernel_exit":0}
        @contextmanager
        def root_open(head,remote,role):
            native=Native(role);yield native
            native.done=True;state.events.append("GUI_kernel0")
        fakep.open_count_production_root=root_open
        from scripts import capture_short_interest_durable_counts as coordinator
        from scripts import short_interest_count_durable_transport as transport
        from scripts import short_interest_count_negative_custody as negative
        objects=tuple(object() for unused in range(4));session,op,vol,retention=objects
        source=(session,None,None,None,None,tmp_path,HEAD,REMOTE,(),None,None,None,100.0,object())
        operation=(op,session,source,None,tmp_path,HEAD,REMOTE,"d"*64,1,None,None,None,object())
        volume=(vol,op,mount,1,"d"*64,None,None,operation,100.0,3700.0,object())
        keptroot=(vol,op,mount,-1,tuple(descriptor["root_protection4"]),
            tuple(descriptor["root_identity4"]),tuple(descriptor["native_identity9"]),
            tuple(descriptor["device_node6"]),object(),object())
        kept=(retention,session,source,op,operation,vol,keptroot,None,None,"4"*64,None,object())
        def selected(actual,expected,result):
            assert actual is expected
            return result
        monkeypatch.setattr(coordinator,"production_prepared_session_binding",
            lambda actual:selected(actual,session,source))
        monkeypatch.setattr(transport,"production_preparing_operation_binding",
            lambda actual:selected(actual,op,operation))
        monkeypatch.setattr(storage,"production_prepared_volume_binding",
            lambda actual,a,b:selected(actual,vol,volume))
        monkeypatch.setattr(negative,"production_prepared_preservation_binding",
            lambda actual,a,b,c:selected(actual,retention,kept))
        monkeypatch.setattr(storage,"production_prepared_volume_descriptor",
            lambda *args:canonical_json(descriptor).encode())
        @contextmanager
        def worker_body(role):
            fresh.production_source_worker_role_binding(role);state.events.append("prep_enter")
            try:yield objects
            finally:
                state.events.append("prep_exit")
                if state.late_source:raise fresh.NativeMainReceiptRefusal("REFUSED: main_original")
        monkeypatch.setattr(coordinator,"prepare_production_source_blocked_worker",worker_body)
    if role_mode in ("source_root_roles","source_worker_roles"):
        # Original role reader/factory bodies consume bytes only through this
        # named pre-birth fd0 transport seam. No caller pending/EOF flag exists.
        state.fd0=bytearray();state.source_extra=b"";state.source_grants=[]
        real_read=os.read;real_select=fresh.select.select
        fake_os=SimpleNamespace(**vars(os))
        def read(fd,size):
            if fd!=0:return real_read(fd,size)
            raw=bytes(state.fd0[:size]);del state.fd0[:size];return raw
        fake_os.read=read;fresh.os=fake_os
        fresh.select=SimpleNamespace(select=lambda r,w,x,timeout:([0],[],[]) if r==[0] else real_select(r,w,x,timeout))
        def source_write(fd,value):
            state.role_writes.append(value)
            if value["event"]=="production_opening":
                ack=fresh._source_ack(value,"a"*64)
                state.fd0.extend((canonical_json(ack)+"\n"+canonical_json(fresh._source_begin(value))+"\n").encode()+state.source_extra)
            elif value["event"]=="production_acknowledged" and state.role_after_ack is not None:
                state.role_after_ack()
        fresh._count_write=source_write
        class SourceNative:
            def __init__(self,role):self.role=role;self.done=False
            def opening_packet(self):
                body=json.loads(fresh.production_source_root_role_binding(self.role))
                self.value=opening(body["operation"],os.getpid(),body["main_pid"])
                return self.value
            def accept_main_ack(self,cap):
                assert json.loads(fresh.production_source_main_ack_binding(cap))["event"]=="main_open_ack"
                state.role_caps.append(cap);state.events.append("source_ACK")
                return fresh._source_progress(self.value,"production_acknowledged")
            def begin_source(self,cap):
                assert json.loads(fresh.production_main_source_begin_binding(cap))["event"]=="main_source_begin"
                state.role_caps.append(cap);state.events.append("source_BEGIN_EOF")
            def closed_packet(self):
                assert self.done
                return {**fresh._source_closed(self.value,"root_source_first_chunk_closed",
                    {"local_settlement_sha256":"5"*64,
                     "source_root_members":[[role,[1,2,3,0o700]] for role in ("capture","claim","checkpoint")]}),
                    "worker_stdout_sha256":"3"*64,"worker_stderr_sha256":hash_bytes(b""),"GUI_kernel_exit":0}
        @contextmanager
        def source_root_open(head,remote,role):
            value=SourceNative(role);yield value;value.done=True;state.events.append("source_kernel0")
        fakep.open_count_production_source_root=source_root_open
        if role_mode=="source_worker_roles":
            from scripts import capture_short_interest_durable_counts as coordinator
            from scripts import short_interest_count_durable_transport as transport
            from scripts import short_interest_count_negative_custody as negative
            session=object.__new__(coordinator.SourceProductionPreparedCountSession)
            source=(session,None,None,tuple(object() for unused in range(9)),object(),tmp_path,HEAD,REMOTE,(),
                "a"*64,None,None,100.0,object())
            session._anchor=session._identity=source
            prep=object.__new__(transport.SourceProductionPreparingCountOperation)
            op=(prep,session,source,source[4],tmp_path,HEAD,REMOTE,"d"*64,1,None,"b"*64,"c"*64,object())
            prep._anchor=prep._identity=op
            volume=object.__new__(storage.SourceProductionPreparingCountVolume);volume._anchor=volume._identity=(object(),)
            vb=(volume,prep,mount,1,"d"*64,"b"*64,volume._anchor,op,100.0,3700.0,object())
            retained=object.__new__(negative.SourceProductionPreparedPreservationLease)
            root=(volume,prep,mount,-1,tuple(descriptor["root_protection4"]),tuple(descriptor["root_identity4"]),
                tuple(descriptor["native_identity9"]),tuple(descriptor["device_node6"]),volume._anchor,object())
            kept=(retained,session,source,prep,op,volume,root,None,None,"4"*64,None,object())
            retained._anchor=retained._identity=kept
            objects=(session,prep,volume,retained)
            monkeypatch.setattr(coordinator,"source_production_prepared_session_binding",lambda value:source if value is session else None)
            monkeypatch.setattr(transport,"source_production_preparing_operation_binding",lambda value:op if value is prep else None)
            monkeypatch.setattr(storage,"source_production_prepared_volume_binding",lambda *args:vb)
            monkeypatch.setattr(storage,"source_production_prepared_volume_descriptor",lambda *args:canonical_json(descriptor).encode())
            monkeypatch.setattr(negative,"source_production_prepared_preservation_binding",lambda *args:kept)
            @contextmanager
            def preparing(role):
                fresh.production_first_chunk_worker_role_binding(role);state.events.append("source_prep_enter")
                try:yield objects
                finally:state.events.append("source_prep_exit")
            monkeypatch.setattr(coordinator,"prepare_production_source_worker",preparing,raising=False)
            def permission(live,begin):
                a=fresh.production_source_live_opening_binding(live);b=fresh.production_source_begin_binding(begin)
                assert b[1] is live and b[2] is a
                forged=object.__new__(fresh.ProductionSourceBeginCommand);forged._anchor=b
                with pytest.raises(fresh.NativeMainReceiptRefusal):fresh.production_source_begin_binding(forged)
                state.source_grants.append((live,begin));return object()
            monkeypatch.setattr(coordinator,"issue_registered_source_permission",permission)
            runtime=object();settled=object()
            @contextmanager
            def source_operation(permission):
                state.events.append("source_op_enter")
                try:yield runtime
                finally:state.events.append("source_op_exit")
            monkeypatch.setattr(coordinator,"open_production_source_operation",source_operation,raising=False)
            monkeypatch.setattr(coordinator,"execute_production_source_chunk",lambda value:state.events.append("source_execute"),raising=False)
            def finish(value):
                assert value is runtime and state.events.index("source_op_exit")<state.events.index("source_prep_exit")
                state.events.append("local_settlement");return settled
            monkeypatch.setattr(coordinator,"finish_production_source_chunk",finish,raising=False)
            monkeypatch.setattr(coordinator,"production_local_settlement_binding",lambda value:(settled,),raising=False)
            monkeypatch.setattr(coordinator,"production_local_settlement_metadata",
                lambda value:{"local_settlement_sha256":"5"*64,"source_root_members":[]},raising=False)
    fresh.COUNT_PRODUCTION_SOURCE_MAIN_POLICY_SHA256=hash_payload(fresh.count_production_source_main_policy())
    fresh.count_production_source_main_registered,fresh._COUNT_SOURCE_BODY_CODES=fresh._install_source_main_entries()
    fresh.count_production_main_registered,fresh._COUNT_BODY_CODES=fresh._install_count_production_entry_checks()
    fresh.count_production_main_registered()
    try:yield SimpleNamespace(m=fresh,state=state,opening=opening,descriptor=descriptor,storage=storage,
        Clock=Clock,Code=Code,UnknownHeld=UnknownHeld,mount=mount)
    finally:
        for child in state.children:
            child.finish_writes()
            for stream in (child.stdin,child.stdout,child.stderr):
                try:stream.close()
                except BaseException:pass
        for held in fresh._COUNT_HELD:
            for item in held:
                if isinstance(item,fresh._CountOpeningAudit):
                    for fd in item.fds:
                        try:os.close(fd)
                        except OSError:pass


def test_count_production_registered_default_policies_remain_separate(no_actual_external_operations,monkeypatch):
    # Pure registration executes original functions only as identities; it must
    # not mistake the other tests' deliberate denied-function seams for birth.
    with monkeypatch.context() as original:
        for name,function in no_actual_external_operations.original_external.items():
            original.setattr(p,name,function)
        m.count_production_main_registered()
        assert hash_payload(m.count_production_main_policy())==m.COUNT_PRODUCTION_MAIN_POLICY_SHA256
        assert m.policy()["schema"] != m.count_production_main_policy()["schema"]
        assert m.MAXIMUM_SECONDS==300
        assert m.count_production_main_policy()["maximum_seconds"]==3600
        assert "-m" not in m._count_root_command(HEAD,REMOTE,OPERATION,1,1.,2.)
        assert "from scripts import short_interest_native_main_receipt as m" in m._COUNT_BOOTSTRAP
        from scripts import short_interest_count_response_volume as storage
        from scripts import short_interest_count_negative_custody as negative
        storage.production_preparing_volume_registered()
        negative.production_prepared_preservation_registered()


def test_count_production_strict_larger_wire_and_signed_native_fsid():
    raw=(canonical_json({"fixed":"x"*5000})+"\n").encode()
    assert m._count_json(raw)["fixed"]=="x"*5000
    for invalid in (b'{"x":1,"x":1}\n',b'{"x":NaN}\n',b' {}\n',b'{}\n\n',b'[]\n',b'{}',b'{"x":"' + b"x"*65536+b'"}\n'):
        with pytest.raises(m.NativeMainReceiptRefusal):m._count_json(invalid)
    assert m._count_native9([[-2**31,2**31-1],1,2,3,4,5,"apfs","mount","/dev/disk1s1"])[0]==(-2**31,2**31-1)
    for pair in ([True,1],[2**31,1],[-2**31-1,1],[1]):
        with pytest.raises(m.NativeMainReceiptRefusal):m._count_native9([pair,1,2,3,4,5,"apfs","mount","device"])


@pytest.mark.parametrize("result", [0, True, None, -1, 100])
def test_count_production_positive_write_refuses_nonprogress_or_false_lengths(result):
    file=SimpleNamespace(write=lambda raw:result,flush=lambda:None)
    with pytest.raises(m.NativeMainReceiptRefusal):m._count_positive_write(file,b"abc")


def test_count_production_full_partial_progress_and_readonly_open_before_ack(count_main):
    h=count_main;q=h.m
    value=q.coordinate_count_production_stage_a(HEAD,REMOTE);summary=value.public_summary()
    assert summary["status"]=="closed_source_BLOCKED_production_stage_a"
    assert summary["Root_actual_wait"]==0 and summary["Root_stderr_sha256"]==hash_bytes(b"")
    assert summary["authority"]==q.p.count_production_authority()
    assert summary["authority"]["source_dispatch_authority"] is False
    assert h.state.events.index("code_audit")<h.state.events.index("main_open_ack")
    assert h.state.events.index("main_open_ack")<h.state.events.index("main_drain")<h.state.events.index("actual_wait")
    child=next(iter(q._COUNT_CHILDREN))
    assert set(item[0] for item in q._COUNT_CHILD_EOF[child])=={"stdout","stderr"}
    assert child.process.stdin.closed and child.process.stdout.closed and child.process.stderr.closed
    with pytest.raises(q.NativeMainReceiptRefusal):q.coordinate_count_production_stage_a(HEAD,REMOTE)


def test_count_production_opening_code_coverage_is_unique_not_count_only(count_main):
    h=count_main;q=h.m;code=h.Code(HEAD,REMOTE,h.Clock());opening=h.opening()
    opening["code_observations"][1]=opening["code_observations"][0]
    opening["opening_sha256"]=hash_payload({k:v for k,v in opening.items() if k!="opening_sha256"})
    with pytest.raises(q.NativeMainReceiptRefusal,match="main_code"):q._CountOpeningAudit(opening,code,code.clock)


def test_count_production_opening_audit_failure_restore_stays_latched(count_main):
    h=count_main;q=h.m;code=h.Code(HEAD,REMOTE,h.Clock());audit=q._CountOpeningAudit(h.opening(),code,code.clock)
    h.state.native_failure=True
    with pytest.raises(q.NativeMainReceiptRefusal):audit.audit()
    h.state.native_failure=False;audit.failed=False
    with pytest.raises(q.NativeMainReceiptRefusal,match="main_latched"):audit.audit()
    with pytest.raises(q.NativeMainReceiptRefusal):audit.close()
    assert audit.closed and not audit.fds


@pytest.mark.parametrize("fault", ["wait_nonzero","wait_boolean","stderr","trailing","zero_write","late_code"])
def test_count_production_terminal_vetoes_preserve_unknown_owner(count_main,fault):
    h=count_main;q=h.m
    if fault=="wait_nonzero":h.state.wait_status=2
    if fault=="wait_boolean":h.state.wait_status=True
    if fault=="stderr":h.state.stderr=b"fixed-fictional-stderr"
    if fault=="trailing":h.state.trailing=b'{"extra":true}\n'
    if fault=="zero_write":h.state.zero_write=True
    if fault=="late_code":h.state.late_code=True
    with pytest.raises((q.NativeMainReceiptRefusal,h.UnknownHeld)):
        q.coordinate_count_production_stage_a(HEAD,REMOTE)
    assert not q._COUNT_CLOSED
    # A reaped nonzero exit with both EOFs is known, so its owner may report it.
    if fault=="wait_nonzero":assert "unknown_held" not in h.state.events
    elif fault!="late_code":assert "unknown_held" in h.state.events


def test_count_production_direct_child_live_failure_cannot_reset(count_main):
    h=count_main;q=h.m;observed=[]
    def while_original_child_live():
        child=next(iter(q._COUNT_CHILDREN))
        assert child.process.poll() is None and all(not file.closed
            for file in (child.process.stdin,child.process.stdout,child.process.stderr))
        h.state.poll_failure=True
        with pytest.raises(q.NativeMainReceiptRefusal,match="main_exit"):child.live()
        h.state.poll_failure=False;child.failed=False
        assert child.process.poll() is None
        with pytest.raises(q.NativeMainReceiptRefusal,match="main_latched"):child.live()
        observed.append(child)
    h.state.on_ack=while_original_child_live
    with pytest.raises(h.UnknownHeld):q.coordinate_count_production_stage_a(HEAD,REMOTE)
    assert len(observed)==1 and not q._COUNT_CLOSED


def test_count_production_original_require_rebind_latches_genuine_audit(count_main):
    h=count_main;q=h.m;code=h.Code(HEAD,REMOTE,h.Clock());audit=q._CountOpeningAudit(h.opening(),code,code.clock)
    original=q.require;q.require=lambda *args:None
    with pytest.raises(q.NativeMainReceiptRefusal,match="main_unregistered"):audit.audit()
    q.require=original;audit.failed=False
    with pytest.raises(q.NativeMainReceiptRefusal,match="main_latched"):audit.audit()
    with pytest.raises(q.NativeMainReceiptRefusal):audit.close()


def test_count_production_raw_copies_cannot_issue_roles_ack_or_live_opening(count_main):
    q=count_main.m
    for cls in (q.CountProductionRootRole,q.CountProductionSourceWorkerRole,q.RootReceivedMainAck,
            q.RootReceivedMainDrain,q.CountProductionLiveOpening,q.CountProductionStageAObservation):
        with pytest.raises(q.NativeMainReceiptRefusal):cls()
    for getter,value in ((q.production_root_role_binding,{}),(q.production_main_ack_binding,{}),
            (q.production_main_drain_binding,{}),(q.production_live_opening_binding,{})):
        with pytest.raises(q.NativeMainReceiptRefusal):getter(value)


@pytest.mark.parametrize("count_main",["roles"],indirect=True)
def test_count_production_root_original_roles_opaque_ACK_DRAIN_and_context_expiry(count_main):
    h=count_main;q=h.m
    q.count_production_root(HEAD,REMOTE,OPERATION,os.getppid(),100.0,3700.0)
    assert [item["event"] for item in h.state.role_writes]==[
        "production_opening","production_acknowledged","root_source_blocked_closed"]
    assert h.state.role_messages==["main_open_ack","main_drain"]
    assert h.state.events.index("opaque_ACK")<h.state.events.index("opaque_DRAIN")<h.state.events.index("GUI_kernel0")
    assert h.state.events.index("GUI_kernel0")<h.state.events.index("code_close")
    role=next(iter(q._COUNT_ROOT_ROLES.values()))[0]
    with pytest.raises(q.NativeMainReceiptRefusal):q.production_root_role_binding(role)
    for cap,getter in zip(h.state.role_caps,(q.production_main_ack_binding,q.production_main_drain_binding)):
        with pytest.raises(q.NativeMainReceiptRefusal):getter(cap)
    assert h.state.clocks[0].begin==100.0 and h.state.clocks[0].deadline==3700.0


@pytest.mark.parametrize("count_main",["roles"],indirect=True)
def test_count_production_worker_same_original_objects_opaque_opening_and_expiry(count_main):
    h=count_main;q=h.m;observed=[]
    def live_now():
        row=next(iter(q._COUNT_OPENINGS.values()));cap=row[0]
        assert q.production_live_opening_binding(cap) is row
        forged=object.__new__(q.CountProductionLiveOpening);forged._anchor=row
        with pytest.raises(q.NativeMainReceiptRefusal):q.production_live_opening_binding(forged)
        observed.append(cap)
    h.state.role_after_ack=live_now
    q.count_production_source_worker(HEAD,REMOTE,OPERATION,10,11,os.getppid(),100.0,3700.0)
    assert [item["event"] for item in h.state.role_writes]==[
        "production_opening","production_acknowledged","worker_source_blocked_closed"]
    assert h.state.role_messages==["main_open_ack","main_drain"]
    assert h.state.events.index("prep_enter")<h.state.events.index("prep_exit")<h.state.events.index("code_close")
    assert len(observed)==1
    with pytest.raises(q.NativeMainReceiptRefusal):q.production_live_opening_binding(observed[0])
    role=next(iter(q._COUNT_WORKER_ROLES.values()))[0]
    with pytest.raises(q.NativeMainReceiptRefusal):q.production_source_worker_role_binding(role)


@pytest.mark.parametrize("count_main",["roles"],indirect=True)
def test_count_production_worker_original_source_context_late_failure_vetoes_closed(count_main):
    h=count_main;q=h.m;h.state.late_source=True
    with pytest.raises(q.NativeMainReceiptRefusal,match="main_original"):
        q.count_production_source_worker(HEAD,REMOTE,OPERATION,10,11,os.getppid(),100.0,3700.0)
    assert [item["event"] for item in h.state.role_writes]==["production_opening","production_acknowledged"]
    cap=next(iter(q._COUNT_OPENINGS.values()))[0]
    with pytest.raises(q.NativeMainReceiptRefusal):q.production_live_opening_binding(cap)


def test_count_production_final_lane_change_after_original_code_close_vetoes_summary(count_main):
    h=count_main;q=h.m
    # Code teardown is a named fixture boundary. The original final lane guard
    # still runs after it and permanently prevents a closed observation.
    original=h.Code.close
    def late_close(self):
        original(self);h.state.guard_failure=True
    h.Code.close=late_close
    with pytest.raises(q.NativeMainReceiptRefusal,match="main_binding"):
        q.coordinate_count_production_stage_a(HEAD,REMOTE)
    assert not q._COUNT_CLOSED


def test_count_production_original_clock_failure_after_wait_vetoes_summary(count_main):
    h=count_main;q=h.m
    original=h.Code.named
    def late_named(self):
        original(self);self.clock.failed=True
    h.Code.named=late_named
    with pytest.raises(q.NativeMainReceiptRefusal,match="main_deadline"):
        q.coordinate_count_production_stage_a(HEAD,REMOTE)
    assert not q._COUNT_CLOSED


def test_count_production_owned_process_alias_cannot_be_replaced_after_birth(count_main):
    h=count_main;q=h.m
    code=h.Code(HEAD,REMOTE,h.Clock());audit=q._CountOpeningAudit(h.opening(),code,code.clock)
    original=q.subprocess.Popen;q.subprocess.Popen=lambda *a,**k:None
    with pytest.raises(q.NativeMainReceiptRefusal,match="main_unregistered"):audit.audit()
    q.subprocess.Popen=original;audit.failed=False
    with pytest.raises(q.NativeMainReceiptRefusal,match="main_latched"):audit.audit()
    with pytest.raises(q.NativeMainReceiptRefusal):audit.close()


def test_count_production_original_child_refuses_caller_injected_pending_packet(count_main):
    h=count_main;q=h.m;observed=[]
    def while_original_child_live():
        child=next(iter(q._COUNT_CHILDREN))
        assert child.process.poll() is None
        assert type(child.pending) is bytes
        with pytest.raises(q.NativeMainReceiptRefusal):
            child.pending=bytearray(b'{"caller_forged_packet":true}\n')
        with pytest.raises(q.NativeMainReceiptRefusal):child.read()
        observed.append(child)
    h.state.on_ack=while_original_child_live
    with pytest.raises(h.UnknownHeld):q.coordinate_count_production_stage_a(HEAD,REMOTE)
    assert len(observed)==1 and not q._COUNT_CLOSED


@pytest.mark.parametrize("tamper",["public_pending","private_accessor"])
def test_count_production_fd0_pending_and_total_are_original_private_state(count_main,tamper):
    h=count_main;q=h.m
    with pytest.raises(q.NativeMainReceiptRefusal), q._count_root_context(HEAD,REMOTE,OPERATION,os.getppid(),100.,3700.) as role:
        reader=q._CountRoleLines(role)
        assert type(reader.pending) is bytes and reader.pending==b"" and reader.total==0
        with pytest.raises(q.NativeMainReceiptRefusal):
            if tamper=="public_pending":reader.pending=bytearray(b'{"caller_forged_ACK":true}\n')
            else:q._count_channel_access(reader)
        reader.failed=False
        with pytest.raises(q.NativeMainReceiptRefusal):reader.read()
        assert id(role) in q._COUNT_ROLE_FAILED
        # The surrounding original context must likewise refuse closure.
        with pytest.raises(q.NativeMainReceiptRefusal):q.production_root_role_binding(role)
        raise q.NativeMainReceiptRefusal("REFUSED: main_latched")


def test_count_production_real_public_code_catalogue_and_namespace_shape():
    """Real public repo bytes only; no protected inputs or lifecycle invoked."""
    import importlib.machinery
    import scripts
    names=p._count_production_code_paths()
    assert len(names)==len(set(names))==92
    assert "scripts/__init__.py" not in names
    assert not (m.ROOT/"scripts/__init__.py").exists()
    for name in names:
        path=m.ROOT/name
        assert path.is_file() and not path.is_symlink()
        compile(path.read_bytes(),str(path),"exec")
    assert scripts.__spec__.origin is None and scripts.__file__ is None
    assert type(scripts.__spec__.loader) is importlib.machinery.NamespaceLoader
    assert scripts.__path__ is scripts.__spec__.submodule_search_locations
    assert list(scripts.__path__)==[str(m.ROOT/"scripts")]


def test_count_production_original_fresh_namespace_bootstrap_help_and_foreign_path(tmp_path):
    """Original isolated Python help only; no production coordinator action."""
    prefix=p.count_production_namespace_bootstrap()
    assert prefix in m._COUNT_BOOTSTRAP and m._COUNT_BOOTSTRAP.index("sys.path.insert")<m._COUNT_BOOTSTRAP.index(prefix)
    environment={"PATH":"/usr/bin:/bin","PYTHONDONTWRITEBYTECODE":"1"}
    command=[p.worker.PYTHON,"-I","-B","-c",m._COUNT_BOOTSTRAP,"count-production-root","--help"]
    result=subprocess.run(command,cwd=m.ROOT,env=environment,stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,stderr=subprocess.PIPE,shell=False,timeout=10)
    assert type(result.returncode) is int and result.returncode==0 and result.stderr==b""
    assert b"count-production-root" in result.stdout
    (tmp_path/"scripts").mkdir()
    untrusted="import sys;sys.path.insert(0,"+repr(str(tmp_path))+");"+m._COUNT_BOOTSTRAP
    result=subprocess.run([*command[:4],untrusted,*command[5:]],cwd=m.ROOT,env=environment,
        stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,shell=False,timeout=10)
    assert type(result.returncode) is int and result.returncode!=0
    assert result.stdout==b""  # The foreign namespace refuses before help/target action.



@pytest.mark.parametrize("role",["count-production-source-coordinate","count-production-source-root","count-production-source-worker"])
def test_source_first_chunk_real_pending_entry_has_zero_process_volume_or_budget_effects(monkeypatch,role,capfd):
    calls=[]
    def forbidden(*args,**kwargs):calls.append("effect");raise AssertionError("real SOURCE effect forbidden")
    monkeypatch.setattr(m.subprocess,"Popen",forbidden)
    from scripts import short_interest_count_durable_budget as budget
    monkeypatch.setattr(budget,"open_durable_count_budget",forbidden)
    status=m._source_main([role,"--head",HEAD,"--remote",REMOTE])
    assert status==2 and calls==[]
    raw=capfd.readouterr().out
    packet=json.loads(raw)
    assert packet["event"]=="process_refused"
    assert packet["failure"]["category"]=="local_contract_refusal"
    assert packet["failure"]["contract_code"]=="count_source_production_actual_pending"
    assert set(packet["failure"])=={"category","contract_code","errno_name"}


@pytest.mark.parametrize("count_main",["source"],indirect=True)
def test_source_first_chunk_original_Main_wait_and_creator_roster_after_sourcebegin(count_main):
    h=count_main;q=h.m
    result=q.coordinate_count_production_source_first_chunk(HEAD,REMOTE);summary=result.public_summary()
    assert summary["status"]=="closed_production_source_first_chunk_transport_only"
    assert summary["Root_actual_wait"]==0 and summary["local_settlement_sha256"]=="5"*64
    assert h.state.events.index("main_open_ack")<h.state.events.index("main_source_begin")<h.state.events.index("actual_wait")
    assert (h.mount/"capture").is_dir()
    child=next(iter(q._COUNT_CHILDREN))
    assert child.process.stdin.closed and set(row[0] for row in q._COUNT_CHILD_EOF[child])=={"stdout","stderr"}
    with pytest.raises(q.NativeMainReceiptRefusal):q.coordinate_count_production_source_first_chunk(HEAD,REMOTE)


@pytest.mark.parametrize("count_main",["source"],indirect=True)
@pytest.mark.parametrize("fault",["stderr","trailing","wait_nonzero","late_code"])
def test_source_first_chunk_owned_terminal_fault_never_issues_public_observation(count_main,fault):
    h=count_main;q=h.m
    if fault=="stderr":h.state.stderr=b"fixed-fictional-stderr"
    if fault=="trailing":h.state.trailing=b'{"extra":true}\n'
    if fault=="wait_nonzero":h.state.wait_status=2
    if fault=="late_code":h.state.late_code=True
    with pytest.raises((q.NativeMainReceiptRefusal,h.UnknownHeld)):q.coordinate_count_production_source_first_chunk(HEAD,REMOTE)
    assert "main_source_begin" in h.state.events
    assert not q._SOURCE_MAIN_CLOSED


@pytest.mark.parametrize("count_main", ["source"], indirect=True)
@pytest.mark.parametrize("roots", [
    (),
    ("capture", "claim"),
    ("capture", "claim", "checkpoint", "quarantine"),
])
def test_source_first_chunk_success_requires_all_positive_roots(count_main, roots):
    h = count_main
    h.state.source_roots = roots
    with pytest.raises(h.UnknownHeld):
        h.m.coordinate_count_production_source_first_chunk(HEAD, REMOTE)
    assert "main_source_begin" in h.state.events
    assert not h.m._SOURCE_MAIN_CLOSED


@pytest.mark.parametrize("count_main", ["source"], indirect=True)
def test_source_first_chunk_rejects_positive_member_on_a_foreign_device(count_main):
    h = count_main
    h.state.foreign_capture_device = True
    with pytest.raises(h.m.NativeMainReceiptRefusal, match="main_original"):
        h.m.coordinate_count_production_source_first_chunk(HEAD, REMOTE)
    assert "actual_wait" in h.state.events
    assert not h.m._SOURCE_MAIN_CLOSED



@pytest.mark.parametrize("count_main",["source_root_roles"],indirect=True)
def test_source_first_chunk_root_sourcebegin_requires_original_frame_read_and_EOF(count_main):
    h=count_main;q=h.m
    q.count_production_source_root(HEAD,REMOTE,OPERATION,os.getppid(),100.,3700.)
    assert [row["event"] for row in h.state.role_writes]==[
        "production_opening","production_acknowledged","root_source_first_chunk_closed"]
    assert h.state.events.index("source_ACK")<h.state.events.index("source_BEGIN_EOF")<h.state.events.index("source_kernel0")
    begin=h.state.role_caps[-1]
    row=q._SOURCE_ROOT_MESSAGES[id(begin)]
    assert row[5] in q._COUNT_ROLE_EOF
    with pytest.raises(q.NativeMainReceiptRefusal):q.production_main_source_begin_binding(begin)


@pytest.mark.parametrize("count_main",["source_worker_roles"],indirect=True)
def test_source_first_chunk_worker_original_sourcebegin7_and_postcontext_settlement(count_main):
    h=count_main;q=h.m
    q.count_production_source_worker_first_chunk(HEAD,REMOTE,OPERATION,10,11,os.getppid(),100.,3700.)
    assert len(h.state.source_grants)==1
    live,begin=h.state.source_grants[0]
    assert q._SOURCE_BEGIN_CAPS[id(begin)][4] in q._COUNT_ROLE_EOF
    assert h.state.events.index("source_execute")<h.state.events.index("source_op_exit")<h.state.events.index(
        "source_prep_exit")<h.state.events.index("local_settlement")
    assert h.state.role_writes[-1]["event"]=="worker_source_first_chunk_closed"
    with pytest.raises(q.NativeMainReceiptRefusal):q.production_source_begin_binding(begin)
    with pytest.raises(q.NativeMainReceiptRefusal):q.production_source_live_opening_binding(live)


@pytest.mark.parametrize("count_main",["source_worker_roles"],indirect=True)
def test_source_first_chunk_extra_bytes_before_EOF_cannot_grant_permission(count_main):
    h=count_main;q=h.m;h.state.source_extra=b"X"
    with pytest.raises(q.NativeMainReceiptRefusal):
        q.count_production_source_worker_first_chunk(HEAD,REMOTE,OPERATION,10,11,os.getppid(),100.,3700.)
    assert not h.state.source_grants and not q._SOURCE_BEGIN_CAPS
    assert [row["event"] for row in h.state.role_writes]==["production_opening","production_acknowledged"]



@pytest.mark.parametrize("count_main",["source_root_roles"],indirect=True)
def test_source_first_chunk_original_read_alias_cannot_be_substituted_after_ACK(count_main):
    h=count_main;q=h.m;original=q.os.read
    def substitute():q.os.read=lambda *args:b""
    h.state.role_after_ack=substitute
    try:
        with pytest.raises(q.NativeMainReceiptRefusal,match="main_unregistered"):
            q.count_production_source_root(HEAD,REMOTE,OPERATION,os.getppid(),100.,3700.)
    finally:q.os.read=original
    assert not any(type(row[0]) is q.RootReceivedMainSourceBegin for row in q._SOURCE_ROOT_MESSAGES.values())
    assert [row["event"] for row in h.state.role_writes]==["production_opening","production_acknowledged"]


@pytest.mark.parametrize("count_main",["source_worker_roles"],indirect=True)
@pytest.mark.parametrize("stage",["operation_exit","preparation_exit","settlement","role_exit"])
def test_source_worker_outer_failure_keeps_original_frame_and_requires_hold(count_main,monkeypatch,stage):
    """Original worker control flow; named toy producer/retention endpoints.

    The coherent q integration separately proves the genuine independent-FD
    preservation. This small control ensures no late worker context escapes
    that handler, including role-code teardown after local publication.
    """
    import sys
    from scripts import capture_short_interest_durable_counts as coordinator
    h=count_main;q=h.m;captured=[]
    primary=RuntimeError("FICTIONAL_LATE_ORIGINAL_EXIT")
    class OriginalHoldEndpoint(BaseException):pass
    def hold(role,error):
        frame=sys._getframe(1)
        assert frame.f_code is q._COUNT_SOURCE_BODY_CODES['count_production_source_worker_first_chunk']
        assert frame.f_globals is q.__dict__ and frame.f_locals['role'] is role
        assert q._SOURCE_WORKER_ROLES[id(role)][0] is role
        captured.append((role,error));raise OriginalHoldEndpoint()
    monkeypatch.setattr(coordinator,'preserve_production_source_worker_failure',hold)
    if stage in ('operation_exit','preparation_exit'):
        name='open_production_source_operation' if stage=='operation_exit' else 'prepare_production_source_worker'
        original=getattr(coordinator,name)
        @contextmanager
        def late(*args):
            with original(*args) as value:yield value
            raise primary
        monkeypatch.setattr(coordinator,name,late)
    elif stage=='settlement':
        def fail(value):raise primary
        monkeypatch.setattr(coordinator,'finish_production_source_chunk',fail)
    else:h.state.late_code=True
    with pytest.raises(OriginalHoldEndpoint):
        q.count_production_source_worker_first_chunk(HEAD,REMOTE,OPERATION,10,11,os.getppid(),100.,3700.)
    assert len(captured)==1
    assert captured[0][1] is primary if stage!='role_exit' else type(captured[0][1]) is q.NativeMainReceiptRefusal
    assert not q._SOURCE_MAIN_CLOSED


@pytest.mark.parametrize("source",[False,True])
def test_running_child_is_held_when_its_wrapper_cannot_be_built(monkeypatch,source):
    held=[]
    class Held(BaseException):pass
    def hold(owner,*rest):held.append((owner,rest));raise Held()
    process=SimpleNamespace(pid=4321,stdin=object(),stdout=object(),stderr=object())
    monkeypatch.setattr(m,"_count_unknown_hold",hold)
    monkeypatch.setattr(m,"_COUNT_POPEN_TYPE",SimpleNamespace)
    monkeypatch.setattr(m.subprocess,"Popen",lambda *a,**k:process)
    def refuse(*args):raise OSError("fictional setup failure")
    monkeypatch.setattr(m,"_CountOwnedChild",refuse)
    name="_source_spawn" if source else "_count_spawn"
    launcher="launch_count_production_source_worker"+("_first_chunk" if source else "")
    clock=object();row=(None,)*7+(clock,)+(None,)*4;scope=object()
    monkeypatch.setattr(m.p,"production_source_producer_binding" if source else "production_producer_binding",lambda value:row)
    monkeypatch.setattr(m,"_source_worker_command" if source else "_count_worker_command",lambda value:["fixed"])
    space=m.__dict__;monkeypatch.setitem(space,"_fictional_launch",None)
    exec("def _fictional_launch(scope,clock):\n return "+name+"(['fixed'],clock,scope,'source_worker')\n",space)
    registry=m._COUNT_SOURCE_BODY_CODES if source else m._COUNT_BODY_CODES
    monkeypatch.setitem(registry,launcher,space["_fictional_launch"].__code__)
    with pytest.raises(Held):space["_fictional_launch"](scope,clock)
    assert held[0][0] is scope and held[0][1][0] is process and type(held[0][1][1]) is OSError


@pytest.mark.parametrize("status,eof,known",[
    (2, ("stdout", "stderr"), True), (0, ("stdout", "stderr"), False),
    (True, ("stdout", "stderr"), False), (None, ("stdout", "stderr"), False),
    (2, ("stdout",), False), (2, ("stderr",), False),
])
def test_only_a_reaped_nonzero_exit_with_both_original_EOF_is_a_known_negative(count_main,status,eof,known):
    h=count_main;q=h.m;h.state.wait_status=status
    primary=q.NativeMainReceiptRefusal("REFUSED: main_negative")
    def fail_with_output():
        process=h.state.children[0]
        for role,name in (("stdout","outwrite"),("stderr","errwrite")):
            fd=getattr(process,name)
            os.write(fd,role.encode()+b" settlement bytes")
            if role in eof:
                os.close(fd)
                setattr(process,name,None)
        if len(eof)==1:h.state.poll_failure=True
        raise primary
    h.state.on_ack=fail_with_output
    with pytest.raises(q.NativeMainReceiptRefusal if known else h.UnknownHeld) as caught:
        q.coordinate_count_production_stage_a(HEAD,REMOTE)
    if known:assert caught.value is primary
    child=next(iter(q._COUNT_CHILDREN))
    assert {entry[0] for entry in q._COUNT_CHILD_EOF[child]}==set(eof)
    assert child.blocks[-2:]==(("stdout",b"stdout settlement bytes"),("stderr",b"stderr settlement bytes"))
    assert not q._COUNT_CLOSED


def test_replacement_pipe_cannot_settle_the_original_child_as_known_negative(count_main):
    h=count_main;q=h.m;h.state.wait_status=2
    fd,writer=os.pipe()
    os.set_blocking(fd,False)
    os.close(writer)
    original=[]
    with os.fdopen(fd,"rb",buffering=0) as foreign:
        def replace_stdout():
            process=h.state.children[0]
            original.append(process.stdout)
            process.finish_writes()
            process.stdout=foreign
            raise q.NativeMainReceiptRefusal("REFUSED: main_negative")
        h.state.on_ack=replace_stdout
        try:
            with pytest.raises(h.UnknownHeld):
                q.coordinate_count_production_stage_a(HEAD,REMOTE)
            assert not q._COUNT_CLOSED
        finally:
            if original:h.state.children[0].stdout=original[0]


@pytest.mark.parametrize("shadow",["settle","step","origin","EOF","poll"])
def test_instance_shadow_cannot_manufacture_negative_settlement(count_main,shadow):
    h=count_main;q=h.m
    called=[]
    def forged(*args,**kwargs):
        called.append(shadow)
        return 2
    def fail_with_shadow():
        child=next(iter(q._COUNT_CHILDREN))
        if shadow=="poll":
            child.process.finish_writes()  # The original exit status is zero.
            child.process.poll=forged
        else:
            name={"settle":"_settle_negative","step":"_step","origin":"_origin","EOF":"_check_output_eof"}[shadow]
            setattr(child,name,forged)
            if shadow=="EOF":child.process.finish_writes()
        raise q.NativeMainReceiptRefusal("REFUSED: main_negative")
    h.state.on_ack=fail_with_shadow
    with pytest.raises(h.UnknownHeld):
        q.coordinate_count_production_stage_a(HEAD,REMOTE)
    assert called==[]


def test_main_receipt_imports_without_fcntl():
    root=Path(__file__).resolve().parents[1]
    code="import sys;sys.path.insert(0,%r);sys.modules['fcntl']=None\nimport scripts.short_interest_native_main_receipt\n"%str(root)
    result=subprocess.run([sys.executable,"-B","-c",code],cwd=root,stdin=subprocess.DEVNULL,capture_output=True,timeout=60)
    assert result.returncode==0,result.stderr.decode()[-600:]
