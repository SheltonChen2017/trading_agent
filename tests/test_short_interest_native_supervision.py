"""New-scope supervision composition with named fabricated I/O boundaries.

Ordinary temporary directories are NOT APFS evidence. The fake worker uses a
pipe and the unchanged original collector/wait registries; it runs no process,
source operation, launchd command, image command or device operation. One
explicit Darwin test exercises real kernel immutable flags on its own new
temporary inode, with identity-checked test-only cleanup. All other kernel
flag behavior uses the named fabricated boundary below.
"""
import json
from contextlib import contextmanager
import os
import plistlib
import stat
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from data.hashing import canonical_json, hash_bytes, hash_payload
from scripts import prove_short_interest_native_supervision as proof


HEAD, REMOTE = "a" * 40, "b" * 40
pytestmark = pytest.mark.skipif(os.name != "posix" or not all(hasattr(os, n) for n in
    ("O_NOFOLLOW", "O_DIRECTORY", "O_NONBLOCK", "openpty")), reason="Explicit POSIX descriptor/PTY contract")


@pytest.fixture(autouse=True)
def fabricated_kernel_file_flags(monkeypatch, request):
    """NAMED fabricated kernel boundary for existing adversarial I/O cases.

    It deliberately permits ordinary temporary-file mutations so all previous
    nine-field/byte/protection regressions remain causal. It is not evidence
    that a real kernel or privileged metadata writer respects immutable flags.
    The separately named real-kernel test never enters this boundary.
    """
    if request.node.name.startswith("test_real_kernel_immutable_"):
        yield None
        return
    actual_fstat, actual_stat, actual_lstat = os.fstat, os.stat, os.lstat
    actual_set_flags = proof._set_file_flags
    flags, ctime_offsets, events = {}, {}, []
    immutable = getattr(stat, "UF_IMMUTABLE", 2)  # Fabricated BSD flag value only.
    def overlay(info):
        key = info.st_dev, info.st_ino
        if key not in flags and hasattr(info, "st_flags"): return info
        value = {name: getattr(info, name) for name in dir(info) if name.startswith("st_")}
        value["st_flags"] = flags.get(key, getattr(info, "st_flags", 0))
        value["st_ctime_ns"] += ctime_offsets.get(key, 0)
        return SimpleNamespace(**value)
    def set_flags(fd, value):
        info = actual_fstat(fd); key = info.st_dev, info.st_ino
        previous = flags.get(key, getattr(info, "st_flags", 0))
        assert type(value) is int and value == previous | immutable
        events.append((fd, value, key))
        flags[key] = value
        ctime_offsets[key] = ctime_offsets.get(key, 0) + 1
    monkeypatch.setattr(proof, "_set_file_flags", set_flags)
    monkeypatch.setattr(os, "fstat", lambda fd: overlay(actual_fstat(fd)))
    monkeypatch.setattr(os, "stat", lambda path, *a, **kw: overlay(actual_stat(path, *a, **kw)))
    monkeypatch.setattr(os, "lstat", lambda path, *a, **kw: overlay(actual_lstat(path, *a, **kw)))
    def drop_flag(fd):
        info = actual_fstat(fd); key = info.st_dev, info.st_ino
        flags[key] = flags.get(key, getattr(info, "st_flags", 0)) & ~immutable
    yield SimpleNamespace(events=events, flags=flags, ctime_offsets=ctime_offsets,
        drop_flag=drop_flag, immutable=immutable, actual_fstat=actual_fstat, real_set_file_flags=actual_set_flags)


@pytest.fixture(autouse=True)
def owned_external_boundaries(monkeypatch, fabricated_kernel_file_flags, request):
    def denied(*args, **kwargs):
        raise AssertionError("actual native, launchd or worker operation forbidden")
    for name in ("_native_command", "_launch_worker", "_launch_service", "_platform",
                 "_native_statfs", "_device_node"):
        if hasattr(proof, name): monkeypatch.setattr(proof, name, denied)
    for name, value in (("_USED", False), ("_PRODUCERS", {}), ("_CLOSED", {}), ("_PREPARED", {}),
                        ("_HELD", []), ("_FAILURES", {}), ("_KERNEL_ORIGINS", {}), ("_ROOT_RECEIPTS", {}),
                        ("_ADVISORIES", {}), ("_COMPARISONS", {}), ("_PRESERVATIONS", {}),
                        ("_NEGATIVE_CLOSURES", {}), ("_NEGATIVE_WAITS", {}),
                        ("_CAPTURED", []), ("_PRIVATE_FAILURES", {}),
                        ("_CREATION_STATES", {}), ("_CREATION_FAILURES", {}),
                        ("_CREATION_MANIFESTS", {}), ("_SYSTEM_FAILURES", {}), ("_PRODUCTION_SCOPES", {}),
                        ("_NATIVE_PLANS", {}), ("_NATIVE_INVOCATIONS", {}), ("_SYSTEM_BASELINES", {}),
                        ("_SYSTEM_INITIALIZATIONS", {}), ("_FILE_CREATORS", {}),
                        ("_COLLECT_RETURNS", {}), ("_STDOUT_FREEZES", {}), ("_ACTIVE_FREEZES", {}),
                        ("_RO_ORIGINS", {}), ("_RO_HANDOFFS", {})):
        monkeypatch.setattr(proof, name, value)
    if request.node.name != "test_real_kernel_immutable_owned_readonly_handoff_denies_owned_and_named_writes":
        monkeypatch.setattr(sys.modules[__name__], "_OWNED_KERNEL_UNIT_ORIGINAL", None)
        monkeypatch.setattr(sys.modules[__name__], "_OWNED_KERNEL_UNIT_PUBLICATIONS", [])
    unexpected_holds = []; original_hold = proof._hold
    class UnexpectedFabricatedHold(BaseException): pass
    def unexpected_hold(state):
        # Never let a software regression enter the real indefinite custodian.
        # Expected-hold cases replace this with their explicit retained witness.
        unexpected_holds.append(state); proof._HELD.append(state)
        raise UnexpectedFabricatedHold()
    monkeypatch.setattr(proof, "_hold", unexpected_hold)
    yield SimpleNamespace(original_hold=original_hold)
    if unexpected_holds:
        pytest.fail("unexpected production hold in fabricated test; original state retained", pytrace=False)


@pytest.fixture
def fabricated(tmp_path, monkeypatch):
    """Only new-owned I/O seams vary; original file and collector code executes."""
    monkeypatch.chdir(tmp_path); monkeypatch.setattr(proof, "ROOT", tmp_path)
    (tmp_path / proof.PARENT).mkdir(parents=True, mode=0o700)
    for name in proof.CODE_FILES:
        path = tmp_path / name; path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"# EXPLICIT FABRICATED COMMITTED CODE\n")
    h = SimpleNamespace(root=tmp_path, events=[], processes=[], volumes=[], status=0, raw=None,
        wait_error=None, terminal_callback=None, named_callback=None, close_callback=None,
        output_callback=None, guard_callback=None)
    master, slave = os.openpty()
    h.master, h.slave = master, slave
    h.observer = {"nonce": "c" * 32, "terminal": list(proof.startup._tty_pin(slave)),
        "slave_path": os.ttyname(slave)}
    monkeypatch.setattr(proof, "_observer_fd", lambda: slave)
    def guard(head, remote):
        assert (head, remote) == (HEAD, REMOTE)
        if h.guard_callback is not None: h.guard_callback()
    def git(arguments):
        assert type(arguments) is list and len(arguments) == 2 and arguments[0] == "show"
        prefix, separator, name = arguments[1].partition(":")
        assert separator and prefix == HEAD and name in proof.CODE_FILES
        return (tmp_path / name).read_bytes()
    monkeypatch.setattr(proof, "_guard", guard); monkeypatch.setattr(proof, "_git", git)

    class FabricatedDomain:
        """Explicit ordinary-temp-volume seam; never an actual native witness."""
        def __init__(self, clock):
            h.events.append("new-domain")
            self.clock, self.fds = clock, []
            self.directory = proof._Directory(proof.DOMAIN, create=True)
            self.path = self.directory.path; self.mount = self.path / "mount"
            self.image = self.path / "backing.sparseimage"; self.image.write_bytes(b"FABRICATED_IMAGE_IDENTITY")
            self.image.chmod(0o600); self.backing_pin = proof.native._backing(self.image.lstat())
            self.mount.mkdir(mode=0o700)
            self.mount_fd = os.open(self.mount, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
            self.fds.append(self.mount_fd)
            (self.mount / "main").mkdir(mode=0o700)
            self.main_fd = os.open(self.mount / "main", os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
            self.fds.append(self.main_fd); self.main_pin = proof._stamp(os.fstat(self.main_fd))
            self.system_pin = None
            self.origins = {role: plistlib.dumps({"named_fabricated_native": role})
                for role in ("before", "create", "attach", "initial")}
            h.volumes.append(self)
        def check(self):
            self.directory.check(); self.clock.check()
            proof._same(proof._stamp(os.fstat(self.main_fd)), self.main_pin)
            proof._same(proof._stamp((self.mount / "main").lstat()), self.main_pin)
            assert not os.listdir(self.main_fd)
        def outputs(self):
            self.check(); path = self.mount / "proof"; path.mkdir(mode=0o700)
            fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW); self.fds.append(fd)
            self.output = proof._Files(fd, self.mount_fd, path, self.check, proof.ROLES)
            if h.output_callback is not None: h.output_callback(self.output)
            return self.output
        def terminal(self):
            self.check(); self.origins["terminal"] = plistlib.dumps({"named_fabricated_native": "terminal"})
            if h.terminal_callback is not None: h.terminal_callback(self)
        def inventory(self):
            self.check(); return {"explicit_fabricated_native_inventory": True}
        def named(self):
            self.directory.named()
            proof._same(proof._stamp((self.mount / "main").lstat()), self.main_pin)
            assert not os.listdir(self.mount / "main")
            if h.named_callback is not None: h.named_callback(self)
        def close(self):
            proof._drain(self.fds); self.directory.close()
            if h.close_callback is not None: h.close_callback(self)
    monkeypatch.setattr(proof, "_new_domain", FabricatedDomain)
    def launch(head, remote):
        assert (head, remote) == (HEAD, REMOTE)
        h.events.append("worker-launched")
        raw = h.raw if h.raw is not None else b"".join(canonical_json(proof.worker._worker_line(stage, 4321, os.getpid())).encode()
            + b"\n" for stage in ("entered", "completed"))
        read_fd, write_fd = os.pipe(); os.write(write_fd, raw); os.close(write_fd)
        class Child:
            pid = 4321
            def __init__(self): self.stdout = os.fdopen(read_fd, "rb", buffering=0); self.waits = []
            def wait(self, *, timeout):
                self.waits.append(timeout)
                if h.wait_error is not None: raise h.wait_error
                return h.status
        child = Child(); h.processes.append(child); return child
    monkeypatch.setattr(proof, "_launch_worker", launch)
    monkeypatch.setattr(proof, "POLICY_SHA256", hash_payload(proof.policy()))
    h.prepare = lambda: proof.prepare_bootstrap(HEAD, REMOTE, h.observer)["spec_sha256"]
    h.produce = lambda digest: proof.run_registered(HEAD, REMOTE, digest, h.observer)
    try: yield h
    finally:
        # Test-only drain of this fixture's retained unknown handles, never a
        # production disposal/recovery path or another scope's global reset.
        for state in proof._HELD:
            for name in ("outputs", "volume", "code", "config", "directory", "config_directory", "reporter"):
                obj = state.get(name)
                if obj is not None:
                    try: obj.close()
                    except BaseException: pass
        for child in h.processes:
            if not child.stdout.closed: child.stdout.close()
            proof.worker._CHILDREN.pop(child, None); proof.worker._WAITS.pop(child, None)
        os.close(master); os.close(slave)


@pytest.fixture
def genuine_domain(fabricated, monkeypatch):
    """Original DomainVolume lifecycle with explicitly FABRICATED native facts.

    There is no image command, APFS mount, root-owned directory or device node.
    Temporary files, descriptors, exclusive creation and original Python
    constructor/check/output methods are real. Only mounted-device/native/root
    metadata is projected at the syscall/native boundary.
    """
    h = fabricated
    h.native_calls, h.system_changes, h.system_reads = [], {}, 0
    h.root_changes = {}
    h.native_callback = h.native_transform = h.before_outputs = h.before_system = None
    h.initial_time, h.initial_sleeps, h.initial_callback = 0.0, [], None
    monkeypatch.setattr(proof, "_initialization_now", lambda: h.initial_time)
    def initialization_sleep(seconds):
        assert seconds == 0.25
        h.initial_sleeps.append(seconds); h.initial_time += seconds
        if h.initial_callback is not None: h.initial_callback()
    monkeypatch.setattr(proof, "_initialization_sleep", initialization_sleep)
    h.attached = False
    h.include_system = True
    h.domain_path = h.root / proof.PARENT / proof.DOMAIN
    h.mount_path = h.domain_path / "mount"
    h.image_path = h.domain_path / "backing.sparseimage"
    actual_open, actual_dup, actual_fstat = os.open, os.dup, os.fstat
    actual_stat, actual_lstat = os.stat, os.lstat
    h.actual_lstat = actual_lstat
    fd_paths = {}
    fake_device = actual_stat(h.root).st_dev + 987654321
    def full_path(path, dir_fd=None):
        if isinstance(path, int): return fd_paths.get(path, (None, False))[0]
        value = Path(path)
        if value.is_absolute(): return value
        parent = fd_paths.get(dir_fd, (h.root, False))[0] if dir_fd is not None else Path.cwd()
        return parent / value
    def mounted(path):
        return path is not None and (path == h.mount_path or h.mount_path in path.parents)
    def projected(info, path, is_mounted):
        values = {name: getattr(info, name) for name in dir(info) if name.startswith("st_")}
        if is_mounted: values["st_dev"] = fake_device
        if path == h.mount_path and is_mounted: values.update(h.root_changes)
        if path == h.mount_path / ".fseventsd" and is_mounted:
            h.system_reads += 1
            if h.before_system is not None: h.before_system()
            values["st_uid"] = 0  # Explicit fabricated root-ownership/native fact.
            values.update(h.system_changes)
        return SimpleNamespace(**values)
    def open_file(path, flags, mode=0o777, *, dir_fd=None):
        fd = actual_open(path, flags, mode, dir_fd=dir_fd)
        resolved = full_path(path, dir_fd)
        fd_paths[fd] = (resolved, h.attached and mounted(resolved))
        return fd
    def duplicate(fd):
        result = actual_dup(fd)
        if fd in fd_paths: fd_paths[result] = fd_paths[fd]
        return result
    def fstat(fd):
        path, on_mount = fd_paths.get(fd, (None, False))
        return projected(actual_fstat(fd), path, on_mount)
    def stat_path(path, *, dir_fd=None, follow_symlinks=True):
        resolved = full_path(path, dir_fd)
        return projected(actual_stat(path, dir_fd=dir_fd, follow_symlinks=follow_symlinks), resolved,
            h.attached and mounted(resolved))
    def lstat_path(path, *, dir_fd=None):
        resolved = full_path(path, dir_fd)
        return projected(actual_lstat(path, dir_fd=dir_fd), resolved, h.attached and mounted(resolved))
    monkeypatch.setattr(os, "open", open_file); monkeypatch.setattr(os, "dup", duplicate)
    monkeypatch.setattr(os, "fstat", fstat); monkeypatch.setattr(os, "stat", stat_path)
    monkeypatch.setattr(os, "lstat", lstat_path)
    monkeypatch.setattr(proof, "_platform", lambda: None)
    def statfs(fd):
        on_mount = fd_paths.get(fd, (None, False))[1]
        return {"bsize": 4096, "blocks": 2 ** 21, "bavail": 2 ** 21 if on_mount else 2 ** 24,
            "fsid": (123, 456), "owner": os.getuid(), "flags": proof.native.MNT_LOCAL | proof.native.MNT_DONTBROWSE,
            "flags_ext": 0, "type": 26, "subtype": 0, "fstype": "apfs" if on_mount else "explicit_fake_host",
            "mounted_on": str(h.mount_path) if on_mount else str(h.root),
            "mounted_from": "/dev/disk987s1" if on_mount else "/dev/explicit_fake_host"}
    monkeypatch.setattr(proof, "_native_statfs", statfs)
    monkeypatch.setattr(proof, "_device_node", lambda device, dev: ("explicit_fake_node", device, dev))
    def command(arguments, timeout):
        h.native_calls.append(tuple(arguments))
        assert arguments[0] == proof.native.HDIUTIL and 0 < timeout <= proof.COMMAND_SECONDS
        if h.native_callback is not None: h.native_callback(arguments, timeout)
        verb = arguments[1]
        entities = [{"dev-entry": "/dev/disk987s1", "content-hint": "Apple_APFS", "volume-kind": "apfs", "mount-point": str(h.mount_path)}]
        if verb == "create":
            assert not h.attached and arguments[-1] == str(h.image_path)
            h.image_path.write_bytes(b"EXPLICIT FABRICATED BACKING CONTENTS")
            raw = plistlib.dumps([str(h.image_path)])
        elif verb == "attach":
            assert not h.attached
            if h.include_system: (h.mount_path / ".fseventsd").mkdir(mode=0o700)
            h.attached = True
            raw = plistlib.dumps({"system-entities": entities})
        else:
            assert verb == "info"
            raw = plistlib.dumps({"images": [{"image-path": str(h.image_path), "system-entities": entities}] if h.attached else []})
        result = subprocess.CompletedProcess(arguments, 0, raw, b"")
        return h.native_transform(result) if h.native_transform is not None else result
    monkeypatch.setattr(proof, "_native_command", command)
    def create(clock):
        # Test retention is not production preservation: tests separately
        # require the driver's exact issued creation state and original FDs.
        volume = object.__new__(proof._DomainVolume); h.volumes.append(volume)
        proof._DomainVolume.__init__(volume, clock)
        original = volume.outputs
        def outputs():
            if h.before_outputs is not None: h.before_outputs(volume)
            result = original(); volume.output = result
            if h.output_callback is not None: h.output_callback(result)
            return result
        volume.outputs = outputs
        return volume
    monkeypatch.setattr(proof, "_new_domain", create)
    h.create_domain = lambda: create(proof._Clock())
    try: yield h
    finally:
        for volume in h.volumes:
            # Test-only closure of this fixture's original, possibly held
            # carrier descriptors; never a production recovery/disposal path.
            state = proof._CREATION_STATES.get(volume)
            if state is not None and state["carrier"] is not None:
                try: state["carrier"].close()
                except BaseException: pass
            try: volume.close()
            except BaseException: pass


@pytest.fixture
def coordinator(fabricated, monkeypatch):
    """Coordinator lifecycle seam, explicitly NOT original APFS requalification.

The launchd boundary emits genuine CompletedProcess records parsed by the
original new query issuer. Bootstrap, PTY observation, inner wait and producer
controls are real; only the independent APFS reader is fabricated.
"""
    h = fabricated; h.loaded = h.started = False; h.kernel_exit = 0; h.kernel_pending = False
    h.reader_event = None; h.reader_count = 0; h.kernel_calls = []; h.observation_suffix = b""; h.start_failure = None
    h.pty_writer = None
    def kernel_raw():
        lines = [proof._target() + " = {", "\tpath = " + str(h.root / proof.PARENT / proof.BOOTSTRAP / "job.plist"),
            "\tstate = not running", "\truns = " + str(int(h.started)), "\tactive count = 0"]
        lines.append("\tlast exit code = " + ("(never exited)" if not h.started or h.kernel_pending else str(h.kernel_exit)))
        return ("\n".join(lines) + "\n}\n").encode()
    def launch(role):
        assert role in ("query", "load", "start"); h.kernel_calls.append(role)
        if role == "query":
            return subprocess.CompletedProcess([proof.LAUNCHCTL, "print", proof._target()], 0 if h.loaded else 113,
                kernel_raw() if h.loaded else b"", b"")
        if role == "load":
            assert h.loaded is False; h.loaded = True
            return subprocess.CompletedProcess([proof.LAUNCHCTL, "bootstrap", "gui/" + str(os.getuid()),
                str(h.root / proof.PARENT / proof.BOOTSTRAP / "job.plist")], 0, b"", b"")
        assert h.loaded and not h.started; h.started = True
        if h.start_failure == "timeout": raise TimeoutError()
        if h.start_failure in ("empty", "malformed"):
            return subprocess.CompletedProcess([proof.LAUNCHCTL, "kickstart", "-p", proof._target()], 0,
                b"" if h.start_failure == "empty" else b"PID_NOT_AUTHENTICATED", b"")
        path = h.root / proof.PARENT / proof.BOOTSTRAP / "launch.spec.json"
        raw = path.read_bytes(); spec = json.loads(raw); digest = hash_bytes(raw)
        h.pty_writer = os.open(spec["observer"]["slave_path"], os.O_RDWR | os.O_NOFOLLOW | getattr(os, "O_NOCTTY", 0))
        result = proof.run_registered(HEAD, REMOTE, digest, spec["observer"])
        monkeypatch.setattr(proof, "_observer_fd", lambda: h.pty_writer)
        proof._Observer(spec["observer"], digest).emit(result=result)
        if h.observation_suffix: os.write(h.pty_writer, h.observation_suffix)
        return subprocess.CompletedProcess([proof.LAUNCHCTL, "kickstart", "-p", proof._target()], 0,
            str(os.getpid()).encode() + b"\n", b"")
    monkeypatch.setattr(proof, "_launch_service", launch)
    OriginalRead = proof._OriginalRead
    class FabricatedOriginalRead(OriginalRead):
        def __init__(self, head, remote, digest, observer, pid, marker):
            h.reader_count += 1
            assert (head, remote, pid) == (HEAD, REMOTE, os.getpid())
            self.head, self.remote, self.digest, self.observer, self.producer_pid = head, remote, digest, observer, pid
            volume = h.volumes[-1]; outputs = volume.output
            self.path, self.mount, self.image, self.proof_path = volume.path, volume.mount, volume.image, outputs.path
            self.directory = proof._Directory(proof.DOMAIN, create=False)
            self.inventory = json.loads((self.proof_path / proof.INVENTORY_ROLE).read_bytes())
            self.fds, self.files = [], []
            self.mount_fd = os.open(self.mount, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW); self.fds.append(self.mount_fd)
            self.proof_fd = os.open(self.proof_path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW); self.fds.append(self.proof_fd)
            self.backing_fd = os.open(self.image, os.O_RDONLY | os.O_NOFOLLOW); self.fds.append(self.backing_fd)
            self.main_fd = os.open(self.mount / "main", os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW); self.fds.append(self.main_fd)
            self.anchors = [(self.path, self.directory.fd, proof._dir(os.fstat(self.directory.fd), True)),
                (self.mount, self.mount_fd, proof._dir(os.fstat(self.mount_fd), True)),
                (self.proof_path, self.proof_fd, proof._dir(os.fstat(self.proof_fd), True))]
            self.native = {"named_fabricated_APFS_boundary": True, "backing_original_identity": volume.backing_pin,
                "main_original_seal": volume.main_pin, "system_original_metadata": volume.system_pin,
                "fresh_root_creation_identity": proof.native._fresh_root_identity(os.fstat(self.mount_fd)),
                "mount_original_identity": proof._dir(os.fstat(self.mount_fd), True),
                "domain_original_identity": proof._dir(os.fstat(self.directory.fd), True)}
            self.device = "fabricated_device"
            self.attach_entities = ()
            self.marker = marker
            for name, (unused, unused_pin, seal, raw) in outputs.originals.items():
                fd = os.open(self.proof_path / name, os.O_RDONLY | os.O_NOFOLLOW); self.fds.append(fd)
                proof._same(proof._stamp(os.fstat(fd)), seal)
                self.files.append((name, fd, seal, raw))
            self.audit_local()
            if h.reader_event: h.reader_event("entry", self)
        def native_audit(self):
            self._native_originals(self.mount_fd, self.backing_fd, self.main_fd, self.directory.fd)
        def _native_originals(self, mount_fd, backing_fd, main_fd, domain_fd):
            # APFS/device syscalls alone are fabricated. Every local backing,
            # root roster, system and main ORIGINAL pin comparison is real.
            proof.require(proof.native._backing(os.fstat(backing_fd))
                == proof.native._backing(self.image.lstat()) == tuple(self.native["backing_original_identity"]), "supervision_original")
            proof.require(set(os.listdir(domain_fd)) == {"backing.sparseimage", "mount"}, "supervision_original")
            proof.require(set(os.listdir(mount_fd)) == {"proof", "main"}, "supervision_original")
            proof._same(proof._stamp(os.fstat(main_fd)), tuple(self.native["main_original_seal"]))
            proof._same(proof._stamp((self.mount / "main").lstat()), tuple(self.native["main_original_seal"]))
            proof.require(not os.listdir(main_fd), "supervision_original")
        def current_association(self, clock):
            clock.check(); self.native_audit()
            if h.reader_event: h.reader_event("native", self)
        def audit_local(self):
            OriginalRead.audit_local(self)
            if h.reader_event: h.reader_event("audit", self)
        def close(self):
            OriginalRead.close(self)
            if h.reader_event: h.reader_event("close", self)
        def named(self):
            OriginalRead.named(self)
            if h.reader_event: h.reader_event("named", self)
    monkeypatch.setattr(proof, "_OriginalRead", FabricatedOriginalRead)
    try: yield h
    finally:
        if h.pty_writer is not None: os.close(h.pty_writer)


def test_policy_is_new_scope_with_zero_source_authority():
    assert proof.MODULE == "scripts.prove_short_interest_native_supervision"
    assert proof.CODE_FILES == (*proof.old.CODE_FILES, proof.startup.DRIVER, proof.DRIVER)
    assert len(proof.CODE_FILES) == len(set(proof.CODE_FILES)) == 7
    assert proof._COLLECT is proof.worker._collect
    a = proof.authority()
    assert a["source_free_native_supervision_only"] is True
    assert all(a[key] is False for key in ("source_admitted", "source_dispatch_authority", "budget_release_authority",
        "old_V1_admitted", "durable_Main_receipt", "ready_for_backtest", "QC_or_Safari"))
    assert all(type(a[key]) is int and a[key] == 0 for key in
        ("provider_HTTP", "credential_reads", "source_STARTs", "source_bytes", "new_source_claims", "qc_attempts"))


@pytest.mark.skipif(sys.platform != "darwin", reason="Explicit Darwin owned-inode kernel boundary")
def test_real_kernel_immutable_external_alias_is_outside_owned_handle_contract(tmp_path):
    """Escaped writers are NOT revoked by the controlled two-handle contract.

    The historical UF-only experiment was RED: a pre-freeze RW duplicate wrote
    successfully, and original nine-field/byte audits refused the mutation.
    Its old temporary receipt later became unavailable. This ongoing boundary
    regression permits OS denial OR requires the original audit to refuse an
    allowed write; neither branch proves global writer revocation.
    """
    import ctypes
    import errno
    import fcntl
    with _new_owned_bucket(tmp_path) as files:
        fd = files.create("run.started.json"); cap = files.creators["run.started.json"]
        raw = b"FIXED EXTERNAL-ALIAS BOUNDARY BYTES"; proof._write(fd, raw)
        escaped = os.dup(fd)  # Deliberate test-only alias, never created/exported by production.
        identity = proof._stamp(os.fstat(fd))[:6]
        try:
            seal = proof._freeze_new_file(cap, len(raw), raw); files.seal("run.started.json", fd, seal, raw)
            assert fcntl.fcntl(fd, fcntl.F_GETFL) & os.O_ACCMODE == os.O_RDONLY
            assert fcntl.fcntl(escaped, fcntl.F_GETFL) & os.O_ACCMODE == os.O_RDWR
            assert proof._file_flags(os.fstat(escaped)) & proof.UF_IMMUTABLE
            try: written = os.write(escaped, b"EXTERNAL_ALIAS_MUTATION")
            except OSError as error:
                assert error.errno in (errno.EPERM, errno.EACCES)
                assert proof._stamp(os.fstat(escaped)) == seal
                assert (files.path / "run.started.json").read_bytes() == raw
                files.audit()
            else:
                assert written > 0 and proof._stamp(os.fstat(escaped)) != seal
                assert (files.path / "run.started.json").read_bytes() != raw
                with pytest.raises((proof.SupervisionRefusal, proof.old.NativeProofRefusal)): files.audit()
                assert files.originals["run.started.json"][2] is seal
            assert proof._PRODUCERS == proof._CLOSED == {}
        finally:
            # Test-only cleanup of this exact newly created inode. No old file,
            # image, source claim or production clear-flags path is involved.
            info = os.fstat(escaped); named = (files.path / "run.started.json").lstat()
            assert proof._stamp(info)[:6] == proof._stamp(named)[:6] == identity
            assert info.st_uid == os.getuid() and stat.S_IMODE(info.st_mode) == 0o600 and info.st_nlink == 1
            assert files.path.resolve() == files.path and not (files.path / "run.started.json").is_symlink()
            if info.st_flags & proof.UF_IMMUTABLE:
                library = ctypes.CDLL("/usr/lib/libSystem.B.dylib", use_errno=True)
                operation = library.fchflags; operation.argtypes = (ctypes.c_int, ctypes.c_uint32); operation.restype = ctypes.c_int
                ctypes.set_errno(0); result = operation(escaped, info.st_flags & ~proof.UF_IMMUTABLE)
                if result != 0: raise OSError(ctypes.get_errno(), "test-only original temporary inode cleanup failed")
            os.close(escaped)


_OWNED_KERNEL_UNIT_ORIGINAL = None
_OWNED_KERNEL_UNIT_PUBLICATIONS = []
_OWNED_KERNEL_UNIT_LANE = Path("/Users/sheltonchen/Documents/Codex/2026-09-03/f/trading_agent__short_interest")
_OWNED_KERNEL_UNIT_DIRECTORY = "native-supervision-v4-ro-owned-20261030-v2"
_OWNED_KERNEL_UNIT_JOURNAL_NAME = "unit.observation.private.json"


def _owned_kernel_unit_configuration(environment, source_sha):
    mode = environment.get("SI_NATIVE_SUPERVISION_KERNEL_UNIT")
    expected = environment.get("SI_NATIVE_SUPERVISION_KERNEL_SOURCE_SHA256")
    if mode is None:
        assert expected is None, "source pin without an explicit named kernel unit configuration"
        return None  # Ordinary pytest has no lane writes or fixed-receipt collision.
    assert mode == "owned-ro-v2", "only the fixed named v2 configuration is allowed"
    assert type(expected) is str and proof.re.fullmatch(r"[0-9a-f]{64}", expected) and expected == source_sha
    return "owned-ro-v2"


def _open_owned_kernel_unit_journal():
    lane = _OWNED_KERNEL_UNIT_LANE
    assert Path(__file__).resolve().parents[1] == lane and Path.cwd().resolve() == lane
    ancestry = []
    try:
        ancestry.append(os.open(lane, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW))
        for part in ("artifacts", "short_interest", "private", "kernel_unit"):
            fd = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=ancestry[-1]); ancestry.append(fd)
        parent = ancestry[-1]; info = os.fstat(parent)
        assert info.st_uid == os.getuid() and stat.S_IMODE(info.st_mode) == 0o700
        # Existing/partial namespaces are never adopted, cleared or retried.
        os.mkdir(_OWNED_KERNEL_UNIT_DIRECTORY, 0o700, dir_fd=parent); os.fsync(parent)
        fd = os.open(_OWNED_KERNEL_UNIT_DIRECTORY, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent)
        ancestry.append(fd); path = lane / "artifacts/short_interest/private/kernel_unit" / _OWNED_KERNEL_UNIT_DIRECTORY
        anchors = [(descriptor, proof._dir(os.fstat(descriptor), True)) for descriptor in (parent, fd)]
        def check():
            assert path.resolve() == path and proof._dir(path.lstat(), True) == anchors[-1][1]
            for descriptor, original in anchors: assert proof._dir(os.fstat(descriptor), True) == original
        check()
        return proof._Files(fd, parent, path, check, {_OWNED_KERNEL_UNIT_JOURNAL_NAME}), ancestry
    except BaseException:
        for fd in reversed(ancestry): os.close(fd)
        raise


def _publish_owned_kernel_unit_observation(journal, ancestry, observation, primary=None):
    """Register strong originals BEFORE I/O; partial/unknown publication holds.

    The outer same-process pytest wrapper can retain this state before exit.
    There is no retry, namespace adoption, journal unflagging or success token
    from provisional bytes, a close failure or a post-close seal discrepancy.
    """
    global _OWNED_KERNEL_UNIT_ORIGINAL
    state = {"journal": journal, "ancestry": ancestry, "original_ancestry": tuple(ancestry),
        "observation": observation, "encoded": None, "original": None, "failure": None, "trace": None,
        "primary": primary, "primary_trace": None if primary is None else primary.__traceback__,
        "stage": "encoding", "closed_ancestry": [], "final_read_fd": None, "final_read_closed": False}
    _OWNED_KERNEL_UNIT_PUBLICATIONS.append(state)
    try:
        encoded = canonical_json(observation).encode() + b"\n"; state["encoded"] = encoded
        assert 0 < len(encoded) <= 16384
        name = _OWNED_KERNEL_UNIT_JOURNAL_NAME
        state["stage"] = "publication"
        journal.write(name, encoded); journal.audit()
        original = journal.originals[name][2]; state["original"] = original
        assert journal.originals[name][3] == encoded
        state["original_data_fds"] = tuple(journal.fds)
        state["stage"] = "journal_close"; journal.close(); journal.named()
        state["stage"] = "ancestry_close"
        for fd in reversed(ancestry):
            os.close(fd); state["closed_ancestry"].append(fd)
        ancestry.clear()
        state["stage"] = "final_original_audit"
        # Independent RO read compares to FIRST9 and original bytes; it never
        # substitutes its new snapshot for a failed original seal.
        cap = journal.creators[name]
        fd = os.open(journal.path / name, os.O_RDONLY | os.O_NOFOLLOW); state["final_read_fd"] = fd
        proof._check_frozen(cap, os.fstat(fd)); proof._same(proof._stamp(os.fstat(fd)), original)
        assert os.read(fd, 16385) == encoded
        proof._check_frozen(cap, os.fstat(fd)); proof._same(proof._stamp(os.fstat(fd)), original)
        os.close(fd); state["final_read_closed"] = True
        journal.named(); proof._same(proof._stamp((journal.path / name).lstat()), original)
        result = {"path": str(journal.path / name), "raw": encoded, "stamp": original,
            "raw_sha256": hash_bytes(encoded), "stamp_sha256": hash_bytes(canonical_json(list(original)).encode())}
        state["stage"], state["result"] = "closed_original_journal", result
        _OWNED_KERNEL_UNIT_ORIGINAL = result  # All required close/audit calls already succeeded.
        return result
    except BaseException as error:
        state["failure"], state["trace"] = error, error.__traceback__
        _OWNED_KERNEL_UNIT_ORIGINAL = None
        raise  # Retain every still-open original handle and complete encoded bytes.


def test_kernel_unit_lane_capture_is_explicit_fixed_and_source_pinned():
    sha = "a" * 64
    assert _owned_kernel_unit_configuration({}, sha) is None
    environment = {"SI_NATIVE_SUPERVISION_KERNEL_UNIT": "owned-ro-v2", "SI_NATIVE_SUPERVISION_KERNEL_SOURCE_SHA256": sha}
    assert _owned_kernel_unit_configuration(environment, sha) == "owned-ro-v2"
    assert _OWNED_KERNEL_UNIT_DIRECTORY == "native-supervision-v4-ro-owned-20261030-v2"
    assert _OWNED_KERNEL_UNIT_JOURNAL_NAME == "unit.observation.private.json"


@pytest.mark.parametrize("mode,expected", [(None, "a" * 64), ("/arbitrary/path", "a" * 64),
    ("owned-ro-v1", "a" * 64), ("owned-ro-v2", None), ("owned-ro-v2", "A" * 64),
    ("owned-ro-v2", "b" * 64), ("owned-ro-v2", "a" * 63)])
def test_kernel_unit_capture_rejects_unregistered_modes_or_bad_source_pin(mode, expected):
    environment = {}
    if mode is not None: environment["SI_NATIVE_SUPERVISION_KERNEL_UNIT"] = mode
    if expected is not None: environment["SI_NATIVE_SUPERVISION_KERNEL_SOURCE_SHA256"] = expected
    with pytest.raises(AssertionError): _owned_kernel_unit_configuration(environment, "a" * 64)


@pytest.mark.parametrize("fault", ["write", "immutable_flag", "readback", "named", "ancestry_close", "final_named"])
def test_kernel_journal_failure_retains_original_state_without_closed_token(tmp_path, monkeypatch, fault):
    path = tmp_path / "fresh-unit-journal"; path.mkdir(mode=0o700)
    parent = os.open(tmp_path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    directory = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    ancestry = [parent, directory]
    journal = proof._Files(directory, parent, path, lambda: None, {_OWNED_KERNEL_UNIT_JOURNAL_NAME})
    observation = {"schema": "EXPLICIT FABRICATED UNIT OBSERVATION", "status": "negative_only_no_authority"}
    primary = ValueError("FIXED FABRICATED ORIGINAL UNIT FAILURE")
    injected = OSError(5, "FIXED FABRICATED PRIVATE JOURNAL FAILURE")
    original_write, original_read, original_named, original_close = proof._write, os.read, journal.named, os.close
    original_flags = proof._set_file_flags; named_calls = []
    def write(fd, raw):
        if fault == "write" and fd in journal.fds: raise injected
        return original_write(fd, raw)
    def flags(fd, value):
        if fault == "immutable_flag" and fd in journal.fds: raise injected
        return original_flags(fd, value)
    def read(fd, maximum):
        raw = original_read(fd, maximum)
        if fault == "readback" and fd in journal.fds: return raw + b"FIXED READBACK DIFFERENCE"
        return raw
    def named():
        named_calls.append(True)
        if fault == "named" or fault == "final_named" and len(named_calls) == 2: raise injected
        return original_named()
    def close(fd):
        if fault == "ancestry_close" and fd == directory: raise injected
        return original_close(fd)
    monkeypatch.setattr(proof, "_write", write); monkeypatch.setattr(proof, "_set_file_flags", flags)
    monkeypatch.setattr(os, "read", read); monkeypatch.setattr(journal, "named", named); monkeypatch.setattr(os, "close", close)
    try:
        with pytest.raises((OSError, proof.SupervisionRefusal, proof.old.NativeProofRefusal)) as caught:
            _publish_owned_kernel_unit_observation(journal, ancestry, observation, primary)
        assert _OWNED_KERNEL_UNIT_ORIGINAL is None and len(_OWNED_KERNEL_UNIT_PUBLICATIONS) == 1
        state = _OWNED_KERNEL_UNIT_PUBLICATIONS[0]
        assert state["failure"] is caught.value and state["trace"] is not None
        assert state["primary"] is primary and state["observation"] is observation and state["journal"] is journal
        assert state["encoded"] == canonical_json(observation).encode() + b"\n"
        assert state["original_ancestry"] == (parent, directory)
        if fault in ("write", "immutable_flag", "readback"):
            assert journal.fds and not journal.closed and all(os.fstat(fd).st_ino > 0 for fd in journal.fds)
            assert ancestry == [parent, directory] and all(os.fstat(fd).st_ino > 0 for fd in ancestry)
        if fault == "ancestry_close":
            assert state["closed_ancestry"] == [] and ancestry == [parent, directory]
            assert os.fstat(directory).st_ino > 0
        if fault == "final_named":
            assert ancestry == [] and state["final_read_closed"] is True and state["original"] is not None
    finally:
        # Test-only cleanup of this fabricated scope; production unit failures
        # deliberately return with their original still-open state retained.
        monkeypatch.setattr(os, "close", original_close)
        try: journal.close()
        except OSError: pass
        for fd in (directory, parent):
            try: original_close(fd)
            except OSError: pass


def test_kernel_journal_token_is_issued_only_after_all_close_and_final_original_audits(tmp_path):
    path = tmp_path / "fresh-unit-journal"; path.mkdir(mode=0o700)
    parent = os.open(tmp_path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    directory = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    ancestry = [parent, directory]
    journal = proof._Files(directory, parent, path, lambda: None, {_OWNED_KERNEL_UNIT_JOURNAL_NAME})
    result = _publish_owned_kernel_unit_observation(journal, ancestry, {"schema": "EXPLICIT FABRICATED UNIT OBSERVATION"})
    state = _OWNED_KERNEL_UNIT_PUBLICATIONS[0]
    assert _OWNED_KERNEL_UNIT_ORIGINAL is result and state["result"] is result
    assert ancestry == [] and journal.closed and state["final_read_closed"] is True
    assert set(state["closed_ancestry"]) == {parent, directory} and state["failure"] is None
    assert state["stage"] == "closed_original_journal"
    assert proof._stamp((path / _OWNED_KERNEL_UNIT_JOURNAL_NAME).lstat()) == result["stamp"]
    assert (path / _OWNED_KERNEL_UNIT_JOURNAL_NAME).read_bytes() == result["raw"]


@pytest.mark.skipif(sys.platform != "darwin", reason="Explicit Darwin owned-inode kernel contract")
def test_real_kernel_immutable_owned_readonly_handoff_denies_owned_and_named_writes(tmp_path):
    """One owned-temp kernel unit, never a native proof or APFS/source admission.

    Default execution writes only a new temp inode. The explicit fixed v2
    configuration alone writes an immutable journal outside pytest retention.
    No RW descriptor escapes
    the two-handle factory: the sole extra dup is created AFTER handoff and is
    itself O_RDONLY. Test-only unflagging applies only to this exact new inode.
    """
    import ctypes
    import errno
    import fcntl
    global _OWNED_KERNEL_UNIT_ORIGINAL
    source = Path(proof.__file__).resolve(); source_sha = hash_bytes(source.read_bytes())
    configuration = _owned_kernel_unit_configuration(os.environ, source_sha)
    journal = None; ancestry = []
    if configuration is not None:
        journal, ancestry = _open_owned_kernel_unit_journal()
    observation = {"schema": "si-native-supervision-owned-ro-kernel-unit-v1", "status": "failed",
        "driver_source_sha256": source_sha, "stage": "new_owned_file", "operations": [],
        "authority": proof.authority(), "source_requests": 0, "claims": 0, "native_proof_invocations": 0,
        "first_seal": None, "final_seal_before_test_cleanup": None, "cleanup": "not_entered"}
    access = lambda fd: fcntl.fcntl(fd, fcntl.F_GETFL) & os.O_ACCMODE
    failure = cleanup_failure = None
    try:
        with _new_owned_bucket(tmp_path) as files:
            original_fd = files.create("run.started.json"); cap = files.creators["run.started.json"]
            row = proof._creator(cap); ro = row["original_ro_fd"]; duplicate_ro = None
            original_identity = proof._stamp(os.fstat(original_fd))[:6]
            raw = b"FIXED SOURCE-FREE OWNED READONLY HANDOFF KERNEL UNIT\n"
            observation["creation_access"] = [access(original_fd), access(ro)]
            observation["creation_original_identity"] = list(original_identity)
            try:
                assert observation["creation_access"] == [os.O_RDWR, os.O_RDONLY] and original_fd != ro
                proof._write(original_fd, raw); observation["stage"] = "readonly_handoff_and_freeze"
                seal = proof._freeze_new_file(cap, len(raw), raw)
                observation["first_seal"] = list(seal)
                assert row["handoff_verified"] is row["verified"] is True
                assert row["handoff_receipt"] is proof._RO_HANDOFFS[cap]
                assert row["dup2_returned"] == original_fd and row["handoff_attempted"] is True
                assert proof._file_flags(os.fstat(original_fd)) & proof.UF_IMMUTABLE
                duplicate_ro = os.dup(ro)  # The only extra alias is created after the RO handoff.
                handles = (original_fd, ro, duplicate_ro)
                observation["posthandoff_access"] = [access(fd) for fd in handles]
                assert observation["posthandoff_access"] == [os.O_RDONLY] * 3
                observation["stage"] = "owned_readonly_denials"
                for ordinal, fd in enumerate(handles, 1):
                    os.fsync(fd)  # Actual RO fsync compatibility, including the unchanged collector's slot.
                    for operation in ("write", "truncate"):
                        try:
                            if operation == "write": os.write(fd, b"MUTATION_MUST_NOT_SUCCEED")
                            else: os.ftruncate(fd, len(raw) - 1)
                        except OSError as error:
                            observation["operations"].append({"role": "owned_ro_" + str(ordinal),
                                "operation": operation, "errno": error.errno, "denied": True})
                            # Darwin truncate(2) also documents EINVAL for an
                            # fd not open for writing; writes still require EBADF.
                            assert error.errno in ((errno.EBADF,) if operation == "write" else (errno.EBADF, errno.EINVAL))
                        else:
                            observation["operations"].append({"role": "owned_ro_" + str(ordinal),
                                "operation": operation, "errno": None, "denied": False})
                            pytest.fail("owned O_RDONLY kernel handle unexpectedly allowed data mutation")
                        assert proof._stamp(os.fstat(fd)) == seal
                observation["stage"] = "named_writable_denials"
                for operation, flags in (("open_readwrite", os.O_RDWR), ("open_truncate", os.O_WRONLY | os.O_TRUNC)):
                    try: writable = os.open("run.started.json", flags | os.O_NOFOLLOW, dir_fd=files.fd)
                    except OSError as error:
                        observation["operations"].append({"role": "named", "operation": operation,
                            "errno": error.errno, "denied": True})
                        assert error.errno in (errno.EPERM, errno.EACCES)
                    else:
                        os.close(writable)
                        observation["operations"].append({"role": "named", "operation": operation,
                            "errno": None, "denied": False})
                        pytest.fail("named immutable inode unexpectedly allowed a writable open")
                    assert proof._stamp(os.fstat(original_fd)) == seal
                observation["stage"] = "original_final_audit"
                files.seal("run.started.json", original_fd, seal, raw); files.audit()
                assert (files.path / "run.started.json").read_bytes() == raw
                assert proof._stamp(os.fstat(original_fd)) == proof._stamp((files.path / "run.started.json").lstat()) == seal
                assert proof._file_flags(os.fstat(original_fd)) & proof.UF_IMMUTABLE
                observation["final_seal_before_test_cleanup"] = list(seal)
                observation["raw_sha256"], observation["raw_bytes"] = hash_bytes(raw), len(raw)
                observation["status"] = "owned_readonly_kernel_unit_passed_no_proof_authority"
            finally:
                observation["cleanup"] = "entered_exact_owned_inode_only"
                try:
                    cleanup_fd = ro if duplicate_ro is None else duplicate_ro
                    info = os.fstat(cleanup_fd); named = (files.path / "run.started.json").lstat()
                    assert proof._stamp(info)[:6] == proof._stamp(named)[:6] == original_identity
                    assert info.st_uid == os.getuid() and stat.S_IMODE(info.st_mode) == 0o600 and info.st_nlink == 1
                    assert files.path.resolve() == files.path and (files.path / "run.started.json").is_symlink() is False
                    if info.st_flags & proof.UF_IMMUTABLE:
                        library = ctypes.CDLL("/usr/lib/libSystem.B.dylib", use_errno=True)
                        operation = library.fchflags; operation.argtypes = (ctypes.c_int, ctypes.c_uint32); operation.restype = ctypes.c_int
                        ctypes.set_errno(0); returned = operation(cleanup_fd, info.st_flags & ~proof.UF_IMMUTABLE)
                        number = ctypes.get_errno()
                        if returned != 0: raise OSError(number, "test-only exact owned inode cleanup refused")
                    observation["cleanup"] = "only_exact_new_owned_inode_unflagged"
                except BaseException as error:
                    cleanup_failure = error; observation["cleanup"] = "failed_original_evidence_retained"
                finally:
                    if duplicate_ro is not None: os.close(duplicate_ro)
        assert hash_bytes(source.read_bytes()) == source_sha
        if cleanup_failure is not None: raise cleanup_failure
    except BaseException as error:
        failure = error
        observation["status"] = "kernel_unit_failed_no_proof_authority"
        observation["fixed_failure"] = proof.failure_summary(error)
    finally:
        if journal is not None:
            try: _publish_owned_kernel_unit_observation(journal, ancestry, observation, failure)
            except BaseException:
                if failure is not None: raise failure
                raise
    if failure is not None: raise failure


@contextmanager
def _new_owned_bucket(tmp_path, roles=("run.started.json",)):
    path = tmp_path / "new-owned-test-bucket"; path.mkdir(mode=0o700)
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    parent = os.open(tmp_path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    files = proof._Files(fd, parent, path, lambda: None, roles)
    try: yield files
    finally: files.close(); os.close(fd); os.close(parent)


def test_new_creator_hands_off_exactly_once_to_both_original_readonly_handles_before_freeze(tmp_path, monkeypatch, fabricated_kernel_file_flags):
    """Descriptor access modes are real; native and UF facts remain fabricated."""
    import fcntl
    boundary = fabricated_kernel_file_flags
    with _new_owned_bucket(tmp_path) as files:
        fd = files.create("run.started.json"); cap = files.creators["run.started.json"]
        row = proof._creator(cap); ro = row["original_ro_fd"]; origin = proof._RO_ORIGINS[cap]
        access = lambda target: fcntl.fcntl(target, fcntl.F_GETFL) & os.O_ACCMODE
        assert ro != fd and row["writer_fd"] == fd and access(fd) == os.O_RDWR and access(ro) == os.O_RDONLY
        assert files.fds.count(fd) == files.fds.count(ro) == 1 and row["handoff_attempted"] is False
        assert proof._stamp(os.fstat(fd)) == proof._stamp(os.fstat(ro)) and os.fstat(fd).st_size == 0
        raw = b"FIXED CREATION-TIME READONLY HANDOFF BYTES"; proof._write(fd, raw)
        calls, flag_checks = [], []
        original_dup2, original_flags = os.dup2, proof._set_file_flags
        def dup2(source, target, inheritable=True):
            if (source, target) != (ro, fd): return original_dup2(source, target, inheritable=inheritable)
            assert inheritable is False
            assert access(source) == os.O_RDONLY and access(target) == os.O_RDWR
            assert files.originals["run.started.json"][2] is None and boundary.events == []
            calls.append((source, target)); return original_dup2(source, target, inheritable=inheritable)
        def flags(target, value):
            assert calls == [(ro, fd)] and target == fd
            assert access(fd) == access(ro) == os.O_RDONLY
            assert row["handoff_verified"] is True and files.originals["run.started.json"][2] is None
            assert os.get_inheritable(fd) is os.get_inheritable(ro) is False
            flag_checks.append(target); return original_flags(target, value)
        monkeypatch.setattr(os, "dup2", dup2); monkeypatch.setattr(proof, "_set_file_flags", flags)
        seal = proof._freeze_new_file(cap, len(raw), raw)
        receipt = proof._RO_HANDOFFS[cap]
        assert row["handoff_receipt"] is receipt and receipt[0] is cap and receipt[1] is row and receipt[2] is origin
        assert receipt[4:7] == (fd, ro, len(raw)) and receipt[7] is row["before_raw"]
        assert proof._readonly_handoff(row) is receipt and flag_checks == [fd]
        assert row["frozen9"] is seal and row["handoff_verified"] and row["verified"]
        files.seal("run.started.json", fd, seal, raw); files.audit()
        assert len(calls) == 1 and access(fd) == access(ro) == os.O_RDONLY
        for target in (fd, ro):
            with pytest.raises(OSError) as caught: os.write(target, b"X")
            assert caught.value.errno == 9  # Genuine O_RDONLY descriptor, not fake UF enforcement.
            with pytest.raises(OSError): os.ftruncate(target, len(raw) - 1)
        assert (files.path / "run.started.json").read_bytes() == raw
        files.audit()  # Denied writes did not change any original nine-field seal.


@pytest.mark.parametrize("fault", ["dup2_failure", "dup2_no_effect", "wrong_ro_access"])
def test_readonly_handoff_failure_keeps_originals_without_flag_or_first_seal(tmp_path, monkeypatch, fabricated_kernel_file_flags, fault):
    import fcntl
    boundary = fabricated_kernel_file_flags
    with _new_owned_bucket(tmp_path) as files:
        fd = files.create("run.started.json"); cap = files.creators["run.started.json"]; row = proof._creator(cap)
        ro = row["original_ro_fd"]; raw = b"FIXED HANDOFF REFUSAL BYTES"; proof._write(fd, raw)
        original_dup2 = os.dup2; calls = []
        if fault == "wrong_ro_access": original_dup2(fd, ro, inheritable=False)
        def dup2(source, target, inheritable=True):
            if (source, target) != (ro, fd): return original_dup2(source, target, inheritable=inheritable)
            assert inheritable is False
            calls.append((source, target))
            if fault == "dup2_failure": raise OSError(5, "FIXED FABRICATED HANDOFF SYSCALL FAILURE")
            if fault == "dup2_no_effect": return target  # Explicit syscall-result fabrication.
            return original_dup2(source, target, inheritable=inheritable)
        monkeypatch.setattr(os, "dup2", dup2)
        with pytest.raises((proof.SupervisionRefusal, OSError)): proof._freeze_new_file(cap, len(raw), raw)
        assert row["handoff_attempted"] is True and row["handoff_verified"] is False
        assert row["handoff_error"] is not None and row["handoff_trace"] is not None
        assert not row["verified"] and row["frozen9"] is None and cap not in proof._RO_HANDOFFS
        assert files.originals["run.started.json"][2] is None and boundary.events == []
        assert len(calls) == (0 if fault == "wrong_ro_access" else 1)
        assert fcntl.fcntl(fd, fcntl.F_GETFL) & os.O_ACCMODE == os.O_RDWR
        assert os.fstat(ro).st_ino == os.fstat(fd).st_ino and (files.path / "run.started.json").read_bytes() == raw
        before = tuple(calls)
        with pytest.raises(proof.SupervisionRefusal): proof._freeze_new_file(cap, len(raw), raw)
        assert tuple(calls) == before and boundary.events == []


@pytest.mark.parametrize("slot", ["writer_fd", "original_ro_fd"])
def test_frozen_owned_handle_replaced_by_escaped_rw_alias_refuses_without_data_mutation(tmp_path, slot):
    """Adversarial test alias is outside the production two-handle creator."""
    with _new_owned_bucket(tmp_path) as files:
        fd = files.create("run.started.json"); raw = b"FIXED OWNED HANDLE ACCESS AUDIT BYTES"; proof._write(fd, raw)
        cap = files.creators["run.started.json"]; row = proof._creator(cap)
        escaped_rw = os.dup(fd)  # Test-only unregistered pre-handoff writer, never a claimed revoked handle.
        try:
            seal = proof._freeze_new_file(cap, len(raw), raw); files.seal("run.started.json", fd, seal, raw)
            os.dup2(escaped_rw, row[slot], inheritable=False)
            assert proof._stamp(os.fstat(row[slot])) == proof._stamp((files.path / "run.started.json").lstat()) == seal
            assert (files.path / "run.started.json").read_bytes() == raw
            with pytest.raises(proof.SupervisionRefusal, match="immutable_file_changed"): files.named()
            assert files.originals["run.started.json"][2] is seal and proof._PRODUCERS == proof._CLOSED == {}
        finally: os.close(escaped_rw)


@pytest.mark.parametrize("drift", ["ctime_ns", "non_immutable_flags"])
def test_named_audit_rejects_fresh_metadata_drift_after_outer_snapshot(tmp_path, monkeypatch, fabricated_kernel_file_flags, drift):
    """Fresh helper reads must match the original seal, not only one another."""
    boundary = fabricated_kernel_file_flags
    with _new_owned_bucket(tmp_path) as files:
        raw = b"FIXED STALE OUTER SNAPSHOT REGRESSION BYTES"; files.write("run.started.json", raw)
        cap = files.creators["run.started.json"]; row = proof._creator(cap)
        seal = files.originals["run.started.json"][2]; frozen = row["frozen9"]
        assert frozen == seal
        original = proof._readonly_handoff; changed = []
        info = boundary.actual_fstat(row["fd"]); key = info.st_dev, info.st_ino
        def handoff(current, *, live=True):
            if current is row and live and not changed:
                # Named fabricated privileged metadata mutation only; all
                # current fstat/named/RO observations agree after this boundary.
                assert current["verified"] and proof._stamp(os.fstat(current["fd"])) == seal
                if drift == "ctime_ns": boundary.ctime_offsets[key] += 1
                else: boundary.flags[key] |= 1  # Keep UF set; producer pins ALL original flag bits.
                changed.append(drift)
            return original(current, live=live)
        monkeypatch.setattr(proof, "_readonly_handoff", handoff)
        with pytest.raises((proof.SupervisionRefusal, proof.old.NativeProofRefusal)): files.named()
        assert changed == [drift] and row["frozen9"] is frozen and files.originals["run.started.json"][2] is seal
        assert (files.path / "run.started.json").read_bytes() == raw
        assert proof._file_flags(os.fstat(row["fd"])) & proof.UF_IMMUTABLE
        assert proof._PRODUCERS == proof._CLOSED == {}


def test_direct_handoff_or_copied_receipt_cannot_replace_original_factory_operation(tmp_path, fabricated_kernel_file_flags):
    with _new_owned_bucket(tmp_path) as files:
        fd = files.create("run.started.json"); raw = b"FIXED ORIGINAL HANDOFF RECEIPT BYTES"; proof._write(fd, raw)
        cap = files.creators["run.started.json"]; row = proof._creator(cap)
        with pytest.raises(proof.SupervisionRefusal): proof._handoff_readonly(cap, len(raw), raw)
        assert row["handoff_attempted"] is False and fabricated_kernel_file_flags.events == []
        seal = proof._freeze_new_file(cap, len(raw), raw); files.seal("run.started.json", fd, seal, raw)
        original = row["handoff_receipt"]; row["handoff_receipt"] = tuple(list(original))
        assert row["handoff_receipt"] == original and row["handoff_receipt"] is not original
        with pytest.raises(proof.SupervisionRefusal): files.audit()
        assert proof._RO_HANDOFFS[cap] is original and files.originals["run.started.json"][2] is seal


def test_frozen_creator_requires_original_factory_identity_and_unsealed_new_inode(tmp_path, fabricated_kernel_file_flags):
    boundary = fabricated_kernel_file_flags
    with pytest.raises(proof.SupervisionRefusal): proof._FileCreator()
    with _new_owned_bucket(tmp_path) as files:
        fd = files.create("run.started.json"); raw = b"FIXED NEW OWNED BYTES"; proof._write(fd, raw)
        cap = files.creators["run.started.json"]; row = proof._creator(cap)
        forged = object.__new__(proof._FileCreator); forged._anchor = dict(row)
        with pytest.raises(proof.SupervisionRefusal): proof._freeze_new_file(forged, len(raw), raw)
        assert boundary.events == [] and row["attempted"] is False
        original_seal = proof._stamp(os.fstat(fd))
        files.originals["run.started.json"][2:] = original_seal, raw
        with pytest.raises(proof.SupervisionRefusal): proof._freeze_new_file(cap, len(raw), raw)
        assert boundary.events == [] and files.originals["run.started.json"][2] is original_seal
        assert row["verified"] is False and row["frozen9"] is None


def test_existing_named_file_cannot_gain_a_creator_or_kernel_flag(tmp_path, fabricated_kernel_file_flags):
    with _new_owned_bucket(tmp_path) as files:
        path = files.path / "run.started.json"; path.write_bytes(b"PREEXISTING OWNED TEST BYTES"); path.chmod(0o600)
        before = proof._stamp(path.lstat())
        with pytest.raises(FileExistsError): files.create("run.started.json")
        assert files.creators == {} and proof._stamp(path.lstat()) == before
        assert path.read_bytes() == b"PREEXISTING OWNED TEST BYTES"
        assert fabricated_kernel_file_flags.events == []


def test_flags_added_immediately_before_sdk_call_are_preserved_and_refused(tmp_path, monkeypatch, fabricated_kernel_file_flags):
    boundary = fabricated_kernel_file_flags
    with _new_owned_bucket(tmp_path) as files:
        fd = files.create("run.started.json"); raw = b"FIXED NEW OWNED BYTES"; proof._write(fd, raw)
        cap = files.creators["run.started.json"]; info = boundary.actual_fstat(fd); key = info.st_dev, info.st_ino
        added_flag = 1  # Explicit fabricated non-immutable BSD bit, not an actual flag mutation.
        calls = []
        def before_sdk():
            boundary.flags[key] = added_flag
            boundary.ctime_offsets[key] = 1
        def sdk(fd, flags):
            calls.append((fd, flags)); boundary.flags[key] = flags
        monkeypatch.setattr(proof, "_require_immutable_platform", before_sdk)
        monkeypatch.setattr(proof, "_set_file_flags", boundary.real_set_file_flags)
        monkeypatch.setattr(proof, "_sdk_fchflags", sdk)  # Named fabricated SDK; no kernel call.
        with pytest.raises(proof.SupervisionRefusal): proof._freeze_new_file(cap, len(raw), raw)
        assert calls == [] and boundary.flags[key] == added_flag
        row = proof._creator(cap)
        assert row["attempted"] is True and row["verified"] is False and row["frozen9"] is None
        assert files.originals["run.started.json"][2] is None
        assert (files.path / "run.started.json").read_bytes() == raw


@pytest.mark.parametrize("fault", ["denied", "readback", "postflag_stamp"])
def test_freeze_failure_latches_without_retry_or_first_seal(tmp_path, monkeypatch, fabricated_kernel_file_flags, fault):
    boundary = fabricated_kernel_file_flags
    with _new_owned_bucket(tmp_path) as files:
        fd = files.create("run.started.json"); raw = b"FIXED NEW OWNED BYTES"; proof._write(fd, raw)
        cap = files.creators["run.started.json"]; original_read, original_fsync = os.read, os.fsync
        if fault == "denied":
            def refused(fd, flags): raise PermissionError(1, "fabricated kernel freeze denial")
            monkeypatch.setattr(proof, "_set_file_flags", refused)
        elif fault == "readback":
            def read(target, maximum):
                value = original_read(target, maximum)
                return b"X" + value[1:] if target == fd and boundary.events and value else value
            monkeypatch.setattr(os, "read", read)
        else:
            def fsync(target):
                if target == fd and boundary.events: os.fchmod(fd, 0o600)
                return original_fsync(target)
            monkeypatch.setattr(os, "fsync", fsync)
        with pytest.raises((proof.SupervisionRefusal, proof.old.NativeProofRefusal, PermissionError)):
            proof._freeze_new_file(cap, len(raw), raw)
        row = proof._creator(cap); events = tuple(boundary.events)
        assert row["attempted"] is True and row["verified"] is False and row["frozen9"] is None
        assert row["failure"] is not None and row["trace"] is not None
        assert files.originals["run.started.json"][2] is None
        with pytest.raises(proof.SupervisionRefusal): proof._freeze_new_file(cap, len(raw), raw)
        assert tuple(boundary.events) == events


def test_missing_immutable_bit_refuses_even_when_original_nine_fields_and_bytes_match(tmp_path, fabricated_kernel_file_flags):
    boundary = fabricated_kernel_file_flags
    with _new_owned_bucket(tmp_path) as files:
        raw = b"FIXED NEW OWNED BYTES"; files.write("run.started.json", raw)
        fd, unused, seal, original = files.originals["run.started.json"]
        assert original == raw and proof._stamp(os.fstat(fd)) == seal
        boundary.drop_flag(fd)  # Fabricated privileged change; no real flag is cleared.
        assert proof._stamp(os.fstat(fd)) == seal and (files.path / "run.started.json").read_bytes() == raw
        before = tuple(boundary.events)
        with pytest.raises(proof.SupervisionRefusal): files.audit()
        assert tuple(boundary.events) == before and files.originals["run.started.json"][2] is seal


@pytest.mark.parametrize("route", ["direct_freeze", "direct_write"])
def test_direct_stdout_write_or_freeze_cannot_substitute_for_original_final_collector(tmp_path, fabricated_kernel_file_flags, route):
    with _new_owned_bucket(tmp_path, ("stdout.jsonl",)) as files:
        raw = b"FIXED OUTSIDE-COLLECTOR BYTES"
        with pytest.raises(proof.SupervisionRefusal):
            if route == "direct_write": files.write("stdout.jsonl", raw)
            else:
                fd = files.create("stdout.jsonl"); proof._write(fd, raw)
                proof._freeze_new_file(files.creators["stdout.jsonl"], len(raw), raw)
        cap = files.creators["stdout.jsonl"]; row = proof._creator(cap)
        assert row["verified"] is False and row["frozen9"] is None
        assert files.originals["stdout.jsonl"][2] is None
        assert fabricated_kernel_file_flags.events == [] and cap not in proof._STDOUT_FREEZES


def test_genuine_domain_constructor_and_outputs_keep_all_original_checks(genuine_domain):
    h = genuine_domain; early = []
    def before_system():
        state = proof._CREATION_STATES[h.volumes[0]]
        if not early:
            assert state["system_baseline"] is None and state["carrier"] is not None
            assert state["carrier"].fds and all(os.fstat(fd).st_ino > 0 for fd in state["carrier"].fds)
        early.append(state)
    h.before_system = before_system
    volume = h.create_domain()
    assert type(volume) is proof._DomainVolume
    assert [row[1] for row in h.native_calls] == ["info", "create", "attach", "info"]
    assert volume.system == proof._stamp(os.stat(".fseventsd", dir_fd=volume.mount_fd, follow_symlinks=False))[:6]
    assert h.system_reads >= 2 and volume.system[2] == 0
    assert early and all(state is proof._CREATION_STATES[volume] for state in early)
    volume.check()
    files = volume.outputs()
    assert type(files) is proof._Files and files.path == h.mount_path / "proof"
    assert proof._PRODUCERS == proof._CLOSED == {} and h.processes == []


def test_late_fresh_system_arrival_settles_before_first_positive_evidence_freeze(genuine_domain, monkeypatch):
    h = genuine_domain; h.include_system = False
    arrived, freezes = [], []
    def advance():
        assert not proof._FILE_CREATORS and not h.processes
        if h.initial_time == 1.0:
            (h.mount_path / ".fseventsd").mkdir(mode=0o700); arrived.append(h.initial_time)
    h.initial_callback = advance
    original_flags = proof._set_file_flags
    def flags(fd, value):
        # Observe the named fabricated kernel boundary, leaving the original
        # creator/freeze/handoff issuer code and its genuine frames unchanged.
        rows = [row for row in proof._FILE_CREATORS.values() if row["fd"] == fd]
        assert len(rows) == 1
        if rows[0]["path"] == h.mount_path / "proof":
            state = proof._CREATION_STATES[h.volumes[0]]
            assert state["system_initialization"]["sealed"] and state["system_baseline"] is not None
            freezes.append(h.initial_time)
        return original_flags(fd, value)
    monkeypatch.setattr(proof, "_set_file_flags", flags)
    result = h.produce(h.prepare())
    volume = h.volumes[0]; init = proof._SYSTEM_INITIALIZATIONS[volume][1]
    assert arrived == [1.0] and freezes and min(freezes) >= 2.0
    assert any(not sample["present"] for sample in init["samples"])
    assert init["sealed"] and init["first_identity"] == volume.system[:2]
    assert len(init["samples"]) <= 33 and h.initial_time <= 8.0
    assert type(result) is proof.ProducerObservation and proof._CLOSED == {}


def test_fresh_valid_link_count_candidate_may_settle_once_but_never_change_after_baseline(genuine_domain):
    h = genuine_domain; changed = []
    def advance():
        if h.initial_time == 0.5:
            original = h.actual_lstat(h.mount_path / ".fseventsd").st_nlink
            h.system_changes["st_nlink"] = original + 1; changed.append(original + 1)
    h.initial_callback = advance
    volume = h.create_domain(); init = proof._SYSTEM_INITIALIZATIONS[volume][1]
    assert changed == [volume.system[5]] and h.initial_time >= 1.5
    assert init["quiet_begin"] == 0.5 and init["sealed"]
    original = volume.system; samples = tuple(init["samples"])
    h.system_changes["st_nlink"] += 1
    with pytest.raises(proof.SupervisionRefusal): volume.check()
    with pytest.raises(proof.SupervisionRefusal): volume._initialize_system()
    assert volume.system is proof._SYSTEM_BASELINES[volume][1] is original
    assert tuple(init["samples"]) == samples


@pytest.mark.parametrize("field,index", [("st_ino", 1), ("st_dev", 0)])
def test_fresh_initialization_never_adopts_replaced_first_identity(genuine_domain, monkeypatch, field, index):
    h = genuine_domain; held = _bounded_test_hold(monkeypatch)
    def advance():
        if h.initial_time == 0.5:
            init = proof._SYSTEM_INITIALIZATIONS[h.volumes[0]][1]
            h.system_changes[field] = init["samples"][0]["metadata"][index] + 1
    h.initial_callback = advance
    with pytest.raises(proof.SupervisionRefusal) as caught: h.produce(h.prepare())
    volume = h.volumes[0]; state = proof._CREATION_STATES[volume]; init = state["system_initialization"]
    assert held == [] and state["failure"] is caught.value
    assert init["first_identity"] == init["samples"][0]["metadata"][:2]
    assert not init["sealed"] and volume not in proof._SYSTEM_BASELINES
    assert state["system_baseline"] is None and h.processes == []
    assert not (volume.mount / "proof").exists()
    assert proof._PRODUCERS == proof._CLOSED == {}


def test_disappearance_after_first_valid_fresh_sample_never_becomes_known_absence(genuine_domain, monkeypatch):
    h = genuine_domain; held = _bounded_test_hold(monkeypatch)
    def advance():
        if h.initial_time == 0.25: (h.mount_path / ".fseventsd").rmdir()  # Empty owned fixture directory only.
    h.initial_callback = advance
    with pytest.raises(proof.SupervisionRefusal) as caught: h.produce(h.prepare())
    volume = h.volumes[0]; state = proof._CREATION_STATES[volume]
    assert held == [] and state["failure"] is caught.value
    assert state["system_initialization"]["first_identity"] is not None
    assert state["system_initialization"]["sealed"] is False and state["system_baseline"] is None
    assert volume not in proof._SYSTEM_BASELINES and h.processes == []


@pytest.mark.parametrize("clock", ["backward", "stalled"])
def test_fresh_initialization_clock_or_sample_cap_refuses_without_any_baseline(genuine_domain, monkeypatch, clock):
    h = genuine_domain; h.include_system = False
    held = _bounded_test_hold(monkeypatch)
    if clock == "backward": h.initial_callback = lambda: setattr(h, "initial_time", -0.25)
    else: monkeypatch.setattr(proof, "_initialization_sleep", lambda seconds: h.initial_sleeps.append(seconds))
    with pytest.raises(proof.SupervisionRefusal) as caught: h.produce(h.prepare())
    volume = h.volumes[0]; state = proof._CREATION_STATES[volume]; init = state["system_initialization"]
    assert held == [] and state["failure"] is caught.value and state["system_baseline"] is None
    assert not init["sealed"] and volume not in proof._SYSTEM_BASELINES and h.processes == []
    assert len(init["samples"]) == (1 if clock == "backward" else 33)
    assert len(h.initial_sleeps) == (1 if clock == "backward" else 32)
    assert all(not sample["present"] for sample in init["samples"])
    assert proof.failure_summary(caught.value)["creation_manifest_sha256"] == hash_bytes(state["manifest_raw"])


def test_genuine_domain_producer_closes_empty_carrier_but_remains_provisional(genuine_domain):
    h = genuine_domain; result = h.produce(h.prepare())
    assert type(result) is proof.ProducerObservation
    volume = h.volumes[0]; state = proof._CREATION_STATES[volume]
    assert state["failure"] is None and state["carrier"].closed and state["carrier"].originals == {}
    assert state["carrier"].attempted == set() and proof._CREATION_MANIFESTS == {}
    assert result.public_summary()["actual_child_exit"] == 0
    assert result.public_summary()["authority"] == proof.authority()
    assert result.public_summary()["kernel_exit_attested"] is False
    assert len(proof._PRODUCERS) == 1 and proof._CLOSED == {}


@pytest.mark.parametrize("field,value,relation,projected_field", [("st_mode", stat.S_IFREG | 0o700, "system_directory_type", "mode"),
    ("st_mode", stat.S_IFLNK | 0o700, "system_directory_type", "mode"),
    ("st_mode", stat.S_IFDIR | 0o600, "system_directory_mode", "mode"),
    ("st_mode", stat.S_IFDIR | 0o750, "system_directory_mode", "mode"),
    ("st_uid", 12345, "system_directory_uid", "uid"), ("st_gid", -1, "system_directory_gid", "gid"),
    ("st_dev", -1, "system_directory_dev", "dev")])
def test_original_system_current_protection_predicates_remain_mandatory(genuine_domain, field, value, relation, projected_field):
    h = genuine_domain; volume = h.create_domain(); original = volume.system
    h.system_changes[field] = value
    with pytest.raises((proof.SupervisionRefusal, proof.old.NativeProofRefusal)) as caught:
        volume._system()
    public = proof.failure_summary(caught.value)
    assert public["comparison_relation"] == relation and public["mismatching_fields"] == [projected_field]
    assert public["creation_manifest_sha256"] is None
    assert volume.system is original
    assert proof._PRODUCERS == proof._CLOSED == {} and h.processes == []


@pytest.mark.parametrize("field,value,reads", [("st_mode", stat.S_IFREG | 0o700, 0),
    ("st_mode", stat.S_IFDIR | 0o750, 0), ("st_uid", 12345, 0), ("st_gid", -1, 1), ("st_dev", -1, 2)])
def test_system_telemetry_preserves_original_short_circuit_reference_order(genuine_domain, monkeypatch, field, value, reads):
    h = genuine_domain; volume = h.create_domain()
    h.system_changes[field] = value
    original = os.fstat; references = []
    def fstat(fd):
        if fd == volume.mount_fd: references.append(fd)
        return original(fd)
    monkeypatch.setattr(os, "fstat", fstat)
    with pytest.raises(proof.SupervisionRefusal): volume._system()
    assert len(references) == reads


@pytest.mark.parametrize("field,index", [("st_ino", 1), ("st_nlink", 5)])
@pytest.mark.parametrize("entry", ["check", "named"])
def test_original_system_identity_and_link_count_never_rebaseline_or_gain_exceptions(genuine_domain, field, index, entry):
    h = genuine_domain; volume = h.create_domain(); original = volume.system
    volume.outputs()  # named() also requires the original proof directory.
    h.system_changes[field] = original[index] + 1
    assert volume._system()[index] != original[index]  # Current protection still passes.
    with pytest.raises((proof.SupervisionRefusal, proof.old.NativeProofRefusal)) as caught:
        getattr(volume, entry)()
    public = proof.failure_summary(caught.value)
    assert public["comparison_relation"] == ("system_original_metadata" if entry == "check" else "system_named_original_metadata")
    assert public["mismatching_fields"] == [proof.old._STAMP_NAMES[index]]
    assert public["creation_manifest_sha256"] is None
    assert volume.system is original
    assert proof._PRODUCERS == proof._CLOSED == {} and h.processes == []


@pytest.mark.parametrize("field", ["st_size", "st_mtime_ns", "st_ctime_ns"])
def test_system_original_identity_keeps_the_existing_six_field_contract(genuine_domain, field):
    h = genuine_domain; volume = h.create_domain(); original = volume.system
    current = os.stat(".fseventsd", dir_fd=volume.mount_fd, follow_symlinks=False)
    h.system_changes[field] = getattr(current, field) + 1
    assert volume._system() == original
    volume.check()
    assert volume.system is original


@pytest.mark.parametrize("entry", ["check", "named"])
@pytest.mark.parametrize("replace", ["instance", "state", "both"])
def test_original_system_baseline_cannot_be_replaced_to_adopt_current_link_drift(genuine_domain, entry, replace):
    h = genuine_domain; volume = h.create_domain(); volume.outputs()
    state = proof._CREATION_STATES[volume]
    original = volume.system
    h.system_changes["st_nlink"] = original[5] + 1
    changed = volume._system()
    if replace in ("instance", "both"): volume.system = changed
    if replace in ("state", "both"): state["system_baseline"] = changed
    with pytest.raises((proof.SupervisionRefusal, proof.old.NativeProofRefusal)):
        getattr(volume, entry)()
    assert proof._SYSTEM_BASELINES[volume][1] is original
    assert proof._PRODUCERS == proof._CLOSED == {}


@pytest.mark.parametrize("field", ["st_mode", "st_uid", "st_gid", "st_dev", "st_ino"])
def test_genuine_domain_root_protection_and_original_identity_still_precede_system_checks(genuine_domain, field):
    h = genuine_domain; volume = h.create_domain()
    current = os.fstat(volume.mount_fd)
    h.root_changes[field] = (stat.S_IFDIR | 0o755) if field == "st_mode" else getattr(current, field) + 1
    before_system = h.system_reads
    with pytest.raises((proof.SupervisionRefusal, proof.old.NativeProofRefusal, proof.native.IsolatedVolumeRefusal)):
        volume.check()
    assert h.system_reads == before_system
    assert proof._PRODUCERS == proof._CLOSED == {} and h.processes == []


def test_system_relation_requires_original_created_instance_and_original_error(genuine_domain):
    h = genuine_domain; volume = h.create_domain()
    h.system_changes["st_uid"] = 12345
    with pytest.raises((proof.SupervisionRefusal, proof.old.NativeProofRefusal)) as genuine:
        volume._system()
    assert proof.failure_summary(genuine.value)["comparison_relation"] == "system_directory_uid"
    clone = type(genuine.value)(*BaseException.args.__get__(genuine.value, BaseException))
    copied = proof.failure_summary(clone)
    assert copied["comparison_relation"] is copied["creation_manifest_sha256"] is None
    assert copied["mismatching_fields"] == []
    unissued = object.__new__(proof._DomainVolume)
    unissued.mount_fd = volume.mount_fd
    with pytest.raises((proof.SupervisionRefusal, proof.old.NativeProofRefusal)) as forged:
        unissued._system()
    public = proof.failure_summary(forged.value)
    assert public["comparison_relation"] is public["creation_manifest_sha256"] is None
    assert public["mismatching_fields"] == []


@pytest.mark.parametrize("kind", ["predicate", "original_comparison"])
def test_outside_system_helper_call_cannot_claim_original_system_relation(genuine_domain, kind):
    h = genuine_domain; volume = h.create_domain()
    with pytest.raises(proof.SupervisionRefusal) as caught:
        if kind == "predicate": proof._system_require(volume, False, "system_directory_uid", {})
        else: proof._compared_system(volume, (1,) * 6, (2,) * 6, "system_original_metadata")
    public = proof.failure_summary(caught.value)
    assert public["comparison_relation"] is public["creation_manifest_sha256"] is None
    assert public["mismatching_fields"] == []


@pytest.mark.parametrize("case,relation,field", [("first_system", "system_directory_uid", "uid"),
    ("outputs_predicate", "system_directory_mode", "mode"),
    ("outputs_original", "system_original_metadata", "nlink")])
def test_original_preoutput_failure_preserves_private_native_and_system_origins_before_any_worker(genuine_domain, monkeypatch, case, relation, field):
    h = genuine_domain
    held = _bounded_test_hold(monkeypatch)
    expected_baseline = []
    if case == "first_system": h.system_changes["st_uid"] = 12345
    else:
        def before_outputs(volume):
            expected_baseline.append(volume.system)
            if case == "outputs_predicate": h.system_changes["st_mode"] = stat.S_IFDIR | 0o750
            else: h.system_changes["st_nlink"] = volume.system[5] + 1
        h.before_outputs = before_outputs
    original_publish = proof._CreationCarrier.publish
    observed = []
    def publish(carrier, name, raw):
        state = carrier.state
        assert proof._CREATION_STATES[state["volume"]] is state
        assert proof._CREATION_FAILURES[id(state["failure"])][1] is state
        assert state["trace"] is not None
        assert h.processes == [] and proof._PRODUCERS == proof._CLOSED == {}
        observed.append(name)
        return original_publish(carrier, name, raw)
    monkeypatch.setattr(proof._CreationCarrier, "publish", publish)
    with pytest.raises((proof.SupervisionRefusal, proof.old.NativeProofRefusal)) as caught:
        h.produce(h.prepare())
    assert held == [] and observed
    volume = h.volumes[0]; state = proof._CREATION_STATES[volume]; carrier = state["carrier"]
    assert state["failure"] is caught.value and state["trace"] is not None
    assert list(state["commands"]) == ["before", "create", "attach", "initial"]
    assert carrier.closed and carrier.originals
    assert h.processes == [] and proof._PRODUCERS == proof._CLOSED == {}
    assert not (h.mount_path / "proof").exists()
    assert not (h.mount_path / "run.started.json").exists()
    system = json.loads((carrier.path / proof.CREATION_SYSTEM_ROLE).read_bytes())
    if case == "first_system":
        assert state["system_baseline"] is None and system["original_baseline"] is None
        assert system["baseline_established"] is False
    else:
        assert state["system_baseline"] is expected_baseline[0]
        assert system["original_baseline"] == list(expected_baseline[0])
        assert system["baseline_established"] is True
    assert system["present_observations"] and state["system_observations"]
    for role, command in state["commands"].items():
        name = "creation.native." + role + ".private.plist"
        assert (carrier.path / name).read_bytes() == command["stdout"]
    for name, (unused, seal, raw) in carrier.originals.items():
        assert (carrier.path / name).read_bytes() == raw
        assert proof._stamp((carrier.path / name).lstat()) == seal
        assert seal[4:6] == (0o600, 1)
    public = proof.failure_summary(caught.value)
    assert public["comparison_relation"] == relation and public["mismatching_fields"] == [field]
    receipt = proof._CREATION_MANIFESTS[id(caught.value)]
    assert receipt[0] is caught.value and receipt[1] is state and receipt[2] is carrier
    assert receipt[3] is state["manifest_raw"]
    assert public["creation_manifest_sha256"] == hash_bytes(receipt[3]) == receipt[4]
    assert public["creation_manifest_sha256"] != hash_payload(json.loads((h.root / proof.PARENT / proof.BOOTSTRAP / "launch.spec.json").read_bytes())["code_manifest"])
    assert str(h.root) not in canonical_json(public)


def test_direct_constructor_failure_retains_original_state_but_cannot_issue_producer_manifest(genuine_domain, monkeypatch):
    h = genuine_domain; h.system_changes["st_uid"] = 12345
    _bounded_test_hold(monkeypatch)
    with pytest.raises((proof.SupervisionRefusal, proof.old.NativeProofRefusal)) as caught:
        h.create_domain()
    volume = h.volumes[0]; state = proof._CREATION_STATES[volume]
    assert proof._CREATION_FAILURES[id(caught.value)][1] is state
    assert state["failure"] is caught.value and state["system_baseline"] is None
    assert state["commands"] and state["system_observations"]
    assert state["operation"] is None
    assert proof.failure_summary(caught.value)["creation_manifest_sha256"] is None
    assert proof._CREATION_MANIFESTS == proof._PRODUCERS == proof._CLOSED == {}


def test_creation_state_exists_before_platform_or_any_directory_effect(genuine_domain, monkeypatch):
    h = genuine_domain; held = _bounded_test_hold(monkeypatch); observed = []
    def refused():
        assert len(proof._CREATION_STATES) == len(h.volumes) == 1
        state = proof._CREATION_STATES[h.volumes[0]]
        assert state["commands"] == {} and state["system_observations"] == []
        assert state["system_baseline"] is state["carrier"] is None
        assert state["volume"].directory is None and not h.domain_path.exists()
        observed.append(state)
        raise OSError(38, "fabricated pre-effect platform refusal")
    monkeypatch.setattr(proof, "_platform", refused)
    with pytest.raises(OSError) as caught: h.produce(h.prepare())
    assert len(observed) == len(held) == 1
    state = observed[0]
    assert state["failure"] is caught.value and state["trace"] is not None
    assert proof._CREATION_FAILURES[id(caught.value)][1] is state
    assert proof.failure_summary(caught.value)["creation_manifest_sha256"] is None
    assert h.native_calls == h.processes == [] and not h.domain_path.exists()
    assert proof._CREATION_MANIFESTS == proof._PRODUCERS == proof._CLOSED == {}


def test_native_timeout_output_is_retained_without_inventing_terminal_or_system_baseline(genuine_domain, monkeypatch):
    h = genuine_domain; held = _bounded_test_hold(monkeypatch)
    original_output = b"EXACT_GENERATED_LOCAL_TIMEOUT_BYTES"
    timeout = []
    def fail(arguments, seconds):
        if arguments[1] == "create":
            error = subprocess.TimeoutExpired(arguments, seconds, output=original_output)
            timeout.append(error)
            raise error
    h.native_callback = fail
    with pytest.raises(subprocess.TimeoutExpired) as caught: h.produce(h.prepare())
    assert caught.value is timeout[0] and len(held) == 1
    volume = h.volumes[0]; state = proof._CREATION_STATES[volume]
    assert state["failure"] is caught.value and state["trace"] is not None
    assert state["system_baseline"] is None and state["system_observations"] == []
    assert state["commands"]["create"]["stdout"] is original_output
    assert state["commands"]["create"]["known_terminal"] is False
    assert state["carrier"] is None
    assert os.fstat(volume.directory.fd).st_ino > 0
    assert h.processes == [] and proof._CREATION_MANIFESTS == proof._PRODUCERS == proof._CLOSED == {}


def test_native_output_is_strongly_retained_before_its_acceptance_size_guard(genuine_domain, monkeypatch):
    h = genuine_domain; held = _bounded_test_hold(monkeypatch)
    oversized = b"F" * (proof.MAXIMUM_NATIVE_BYTES + 1)
    def transform(result):
        result.stdout = oversized
        return result
    h.native_transform = transform
    with pytest.raises((proof.SupervisionRefusal, proof.old.NativeProofRefusal)) as caught:
        h.produce(h.prepare())
    assert len(held) == 1
    state = proof._CREATION_STATES[h.volumes[0]]
    assert state["failure"] is caught.value and state["commands"]["before"]["stdout"] is oversized
    assert state["commands"]["before"]["known_terminal"] is True
    assert state["carrier"] is state["system_baseline"] is None
    assert state["system_observations"] == []
    assert os.fstat(h.volumes[0].directory.fd).st_ino > 0
    assert proof.failure_summary(caught.value)["creation_manifest_sha256"] is None
    assert h.processes == [] and proof._CREATION_MANIFESTS == proof._PRODUCERS == proof._CLOSED == {}


@pytest.mark.parametrize("fault", ["nonzero", "bad_plist"])
def test_terminal_native_failure_after_worker_wait0_preserves_original_new_native_bytes(genuine_domain, monkeypatch, fault):
    h = genuine_domain; held = _bounded_test_hold(monkeypatch)
    terminal_raw = b"EXACT_PRIVATE_GENERATED_TERMINAL_NATIVE_BYTES"
    def transform(result):
        if len(h.native_calls) == 5:
            assert result.args[1] == "info"
            result.returncode = 2 if fault == "nonzero" else 0
            result.stdout, result.stderr = terminal_raw, None
        return result
    h.native_transform = transform
    with pytest.raises((proof.SupervisionRefusal, proof.old.NativeProofRefusal, plistlib.InvalidFileException)) as caught:
        h.produce(h.prepare())
    assert held == [] and len(h.processes) == 1 and len(h.native_calls) == 5
    child = h.processes[0]
    assert proof.worker._WAITS[child][1] == 0 and child.stdout.closed
    state = proof._CREATION_STATES[h.volumes[0]]; carrier = state["carrier"]
    assert state["failure"] is caught.value and state["commands"]["terminal"]["stdout"] is terminal_raw
    assert state["commands"]["terminal"]["known_terminal"] is True
    assert (carrier.path / "creation.native.terminal.private.plist").read_bytes() == terminal_raw
    assert proof.failure_summary(caught.value)["creation_manifest_sha256"] == hash_bytes(state["manifest_raw"])
    assert proof._PRODUCERS == proof._CLOSED == {}
    assert not (h.mount_path / "proof" / proof.MARKER_ROLE).exists()
    assert (h.mount_path / "proof" / "stdout.jsonl").read_bytes() == _two_original_lines()


def test_system_absence_deadline_cannot_establish_baseline_or_be_retried_after_late_arrival(genuine_domain, monkeypatch):
    # V4 deliberately strengthens V3's known-absence behavior: absence is now
    # a failed fresh initialization, never an admitted baseline.
    h = genuine_domain; h.include_system = False
    held = _bounded_test_hold(monkeypatch)
    with pytest.raises(proof.SupervisionRefusal) as caught: h.produce(h.prepare())
    assert held == [] and h.processes == [] and len(h.native_calls) == 4
    volume = h.volumes[0]; state = proof._CREATION_STATES[volume]
    init = state["system_initialization"]
    assert volume not in proof._SYSTEM_BASELINES and state["system_baseline"] is None
    assert len(init["samples"]) == 33 and len(h.initial_sleeps) == 32 and h.initial_time == 8.0
    assert not init["sealed"] and all(not sample["present"] for sample in init["samples"])
    system = json.loads((volume.mount / proof.CREATION_SYSTEM_ROLE).read_bytes())
    assert system["original_baseline"] is None and system["baseline_established"] is False
    assert system["present_observations"] == []
    assert proof.failure_summary(caught.value)["creation_manifest_sha256"] == hash_bytes(state["manifest_raw"])
    original_samples = tuple(init["samples"])
    (volume.mount / ".fseventsd").mkdir(mode=0o700)  # Late fixture timeline only, after the spent negative.
    with pytest.raises(proof.SupervisionRefusal): volume._initialize_system()
    assert tuple(init["samples"]) == original_samples and volume not in proof._SYSTEM_BASELINES
    assert not (volume.mount / "proof").exists() and not (volume.mount / "main").exists()
    assert proof._PRODUCERS == proof._CLOSED == {}


def test_unknown_terminal_native_timeout_keeps_original_worker_and_all_creation_contexts(genuine_domain, monkeypatch):
    h = genuine_domain; held = _bounded_test_hold(monkeypatch)
    terminal_raw = b"EXACT_PARTIAL_TERMINAL_NATIVE_TIMEOUT_BYTES"
    def timeout(arguments, seconds):
        if len(h.native_calls) == 5: raise subprocess.TimeoutExpired(arguments, seconds, output=terminal_raw)
    h.native_callback = timeout
    with pytest.raises(subprocess.TimeoutExpired) as caught: h.produce(h.prepare())
    assert len(held) == 1 and len(h.processes) == 1 and len(h.native_calls) == 5
    child = h.processes[0]; state = proof._CREATION_STATES[h.volumes[0]]
    assert state["failure"] is caught.value and state["commands"]["terminal"]["stdout"] is terminal_raw
    assert state["commands"]["terminal"]["known_terminal"] is False
    assert proof.worker._WAITS[child][1] == 0 and child.stdout.closed is False
    assert state["carrier"].fds and os.fstat(h.volumes[0].mount_fd).st_ino > 0
    assert proof.failure_summary(caught.value)["creation_manifest_sha256"] is None
    assert proof._CREATION_MANIFESTS == proof._PRODUCERS == proof._CLOSED == {}


def test_terminal_precondition_failure_preserves_exact_not_invoked_fact_without_empty_native_output(genuine_domain, monkeypatch):
    h = genuine_domain; held = _bounded_test_hold(monkeypatch); changed = []
    def guard():
        if proof._STAGE == "terminal_code" and not changed:
            volume = h.volumes[0]
            h.system_changes["st_nlink"] = volume.system[5] + 1
            changed.append(volume)
    h.guard_callback = guard
    with pytest.raises(proof.SupervisionRefusal) as caught: h.produce(h.prepare())
    assert held == [] and len(changed) == len(h.processes) == 1 and len(h.native_calls) == 4
    child = h.processes[0]; volume = h.volumes[0]; state = proof._CREATION_STATES[volume]
    assert proof.worker._WAITS[child][1] == 0 and child.stdout.closed
    terminal = state["commands"]["terminal"]
    assert terminal["invocation_attempted"] is False and terminal["stdout"] is terminal["result"] is terminal["failure"] is None
    assert (volume, "terminal") in proof._NATIVE_PLANS and (volume, "terminal") not in proof._NATIVE_INVOCATIONS
    assert not (volume.mount / "creation.native.terminal.private.plist").exists()
    failure = json.loads((volume.mount / proof.CREATION_FAILURE_ROLE).read_bytes())
    assert failure["native_invocations"] == [{"role": role, "invocation_attempted": role != "terminal"}
        for role in ("before", "create", "attach", "initial", "terminal")]
    public = proof.failure_summary(caught.value)
    assert public["comparison_relation"] == "system_original_metadata" and public["mismatching_fields"] == ["nlink"]
    assert public["creation_manifest_sha256"] == hash_bytes(state["manifest_raw"])
    assert proof._PRODUCERS == proof._CLOSED == {}


def test_caller_false_invocation_flag_cannot_hide_original_entered_native_timeout(genuine_domain, monkeypatch):
    h = genuine_domain; held = _bounded_test_hold(monkeypatch)
    raw = b"EXACT_ENTERED_TERMINAL_TIMEOUT_BYTES"
    def timeout(arguments, seconds):
        if len(h.native_calls) == 5:
            state = proof._CREATION_STATES[h.volumes[0]]
            state["commands"]["terminal"]["invocation_attempted"] = False
            raise subprocess.TimeoutExpired(arguments, seconds, output=raw)
    h.native_callback = timeout
    with pytest.raises(subprocess.TimeoutExpired) as caught: h.produce(h.prepare())
    volume = h.volumes[0]; state = proof._CREATION_STATES[volume]
    assert len(held) == 1 and len(h.native_calls) == 5
    assert (volume, "terminal") in proof._NATIVE_INVOCATIONS
    assert state["commands"]["terminal"]["stdout"] is raw and state["failure"] is caught.value
    assert h.processes[0].stdout.closed is False and state["carrier"].fds
    assert proof.failure_summary(caught.value)["creation_manifest_sha256"] is None
    assert proof._CREATION_MANIFESTS == proof._PRODUCERS == proof._CLOSED == {}


@pytest.mark.parametrize("fault", ["partial_write", "readback", "fsync", "cleanup", "postclose_stamp"])
def test_early_creation_preservation_failure_holds_all_original_state_without_manifest_authority(genuine_domain, monkeypatch, fault):
    h = genuine_domain; h.system_changes["st_uid"] = 12345
    held = _bounded_test_hold(monkeypatch)
    original_write, original_read, original_fsync = proof._write, os.read, os.fsync
    original_volume_close, original_carrier_close = proof._DomainVolume.close, proof._CreationCarrier.close
    def carrier():
        return proof._CREATION_STATES.get(h.volumes[0], {}).get("carrier") if h.volumes else None
    with monkeypatch.context() as patch:
        if fault == "partial_write":
            def write(fd, raw):
                current = carrier()
                if current is not None and fd in current.file_fds:
                    original_write(fd, raw[:1]); raise OSError(28, "fabricated early private partial write")
                return original_write(fd, raw)
            patch.setattr(proof, "_write", write)
        elif fault == "readback":
            def read(fd, maximum):
                raw = original_read(fd, maximum); current = carrier()
                return b"X" + raw[1:] if current is not None and fd in current.file_fds and raw else raw
            patch.setattr(os, "read", read)
        elif fault == "fsync":
            def fsync(fd):
                current = carrier()
                if current is not None and fd in current.file_fds: raise OSError(5, "fabricated early private fsync")
                return original_fsync(fd)
            patch.setattr(os, "fsync", fsync)
        elif fault == "cleanup":
            def close(volume):
                state = proof._CREATION_STATES.get(volume)
                if state is not None and state["failure"] is not None: raise OSError(5, "fabricated early original cleanup")
                return original_volume_close(volume)
            patch.setattr(proof._DomainVolume, "close", close)
        else:
            def close(current):
                original_carrier_close(current)
                if current.originals:
                    name = next(iter(current.originals))
                    (current.path / name).chmod(0o600)  # Same bytes/mode; changed ORIGINAL ctime still refuses.
            patch.setattr(proof._CreationCarrier, "close", close)
        with pytest.raises((proof.SupervisionRefusal, proof.old.NativeProofRefusal)) as caught:
            h.produce(h.prepare())
        assert len(held) == 1
        state = proof._CREATION_STATES[h.volumes[0]]
        assert state["failure"] is caught.value and state["trace"] is not None
        assert state["system_baseline"] is None and state["system_observations"]
        assert list(state["commands"]) == ["before", "create", "attach", "initial"]
        assert state["carrier"] is carrier()
        if fault != "postclose_stamp":
            assert carrier().fds and all(os.fstat(fd).st_ino > 0 for fd in carrier().fds)
        assert proof.failure_summary(caught.value)["creation_manifest_sha256"] is None
        assert proof._CREATION_MANIFESTS == proof._PRODUCERS == proof._CLOSED == {} and h.processes == []


def test_pending_registration_refuses_before_owned_io(monkeypatch):
    monkeypatch.setattr(proof, "POLICY_SHA256", "PENDING")
    monkeypatch.setattr(proof, "_guard", lambda *a: pytest.fail("pending registration reached guard"))
    with pytest.raises(proof.SupervisionRefusal, match="supervision_unregistered"):
        proof.prepare_bootstrap(HEAD, REMOTE, {})


def test_capture_cli_stays_source_blocked_before_registration(monkeypatch, capsys):
    monkeypatch.setattr(proof, "registered", lambda: pytest.fail("source mode reached registration"))
    assert proof.main(["capture"]) == 2
    result = json.loads(capsys.readouterr().out)
    assert result["failure"]["contract_code"] == "supervision_source_refused"
    assert result["authority"]["source_dispatch_authority"] is False


def test_kernel_never_exited_is_pending_not_zero():
    raw = (proof._target() + " = {\n\tpath = " + str(proof.ROOT / proof.PARENT / proof.BOOTSTRAP / "job.plist")
        + "\n\tstate = not running\n\truns = 0\n\tactive count = 0\n\tlast exit code = (never exited)\n}\n").encode()
    kernel = proof._kernel_metadata(raw)
    assert kernel["exit"] is None and kernel["pending"] is True
    proof._never_started(kernel)
    assert not proof._terminal(kernel)


@pytest.mark.parametrize("change", [{"runs": 0}, {"pid": 123}, {"active_count": 1}, {"state": "running"},
    {"pending": True}, {"exit": None}, {"exit": False}])
def test_terminal_kernel_needs_actual_single_inactive_integer_exit(change):
    kernel = {"state": "not running", "runs": 1, "active_count": 0, "pid": None, "exit": 0, "pending": False}
    assert proof._terminal(kernel)
    kernel.update(change)
    assert not proof._terminal(kernel)


@pytest.mark.parametrize("typ", [proof.ProducerObservation, proof.ClosedNativeSupervision])
def test_result_types_cannot_be_caller_constructed(typ):
    with pytest.raises(proof.SupervisionRefusal, match="supervision_factory"): typ()
    forged = object.__new__(typ); forged._anchor = ()
    with pytest.raises(proof.SupervisionRefusal, match="supervision_factory"): forged.public_summary()


def test_prepare_authenticates_two_original_new_configuration_files(fabricated):
    h = fabricated; digest = h.prepare()
    path = h.root / proof.PARENT / proof.BOOTSTRAP
    assert set(os.listdir(path)) == {"launch.spec.json", "job.plist"}
    assert hash_bytes((path / "launch.spec.json").read_bytes()) == digest
    assert h.events == []
    job = plistlib.loads((path / "job.plist").read_bytes())
    assert job["Label"] == proof.LABEL and job["RunAtLoad"] is False and job["KeepAlive"] is False
    assert job["StandardOutPath"] == "/dev/null" and job["StandardErrorPath"] == h.observer["slave_path"]
    assert not any("status" in name for name in os.listdir(path))


def test_prepare_existing_namespace_is_spent_not_adopted(fabricated):
    h = fabricated; h.prepare()
    with pytest.raises(proof.SupervisionRefusal, match="exists"): h.prepare()
    assert h.events == []


def test_wrong_digest_refuses_before_domain_creation(fabricated):
    h = fabricated; h.prepare()
    with pytest.raises(proof.SupervisionRefusal): h.produce("d" * 64)
    assert h.events == []


def test_genuine_producer_is_only_provisional_even_after_original_worker_wait0(fabricated):
    h = fabricated; result = h.produce(h.prepare())
    assert type(result) is proof.ProducerObservation
    public = result.public_summary()
    assert public["status"] == "producer_checks_complete_provisional"
    assert public["actual_child_exit"] == 0 and public["kernel_exit_attested"] is False
    assert public["durable_Main_receipt"] is False
    assert proof._CLOSED == {}
    child = h.processes[0]
    assert len(child.waits) == 1 and 0 < child.waits[0] <= proof.worker.MAXIMUM_SECONDS
    assert proof.worker._WAITS[child][0] is proof.worker._CHILDREN[child]
    outputs = h.volumes[0].output
    assert set(os.listdir(outputs.path)) == proof.POSITIVE_ROLES
    marker_raw = (outputs.path / proof.MARKER_ROLE).read_bytes()
    assert public["marker"] == {"sha256": hash_bytes(marker_raw), "stamp": list(proof._stamp((outputs.path / proof.MARKER_ROLE).lstat()))}
    inventory = json.loads((outputs.path / proof.INVENTORY_ROLE).read_bytes())
    assert all(len(row["original_stamp"]) == 9 for row in inventory["controls"])
    assert all(row["sha256"] == hash_bytes((outputs.path / row["name"]).read_bytes()) for row in inventory["controls"])


def test_producer_public_payload_is_a_copy_and_anchor_cannot_be_replaced(fabricated):
    h = fabricated; result = h.produce(h.prepare()); public = result.public_summary()
    public["marker"]["stamp"][0] += 1; public["authority"]["source_admitted"] = True
    assert result.public_summary()["authority"]["source_admitted"] is False
    result._anchor = tuple(list(result._anchor))
    with pytest.raises(proof.SupervisionRefusal, match="supervision_factory"): result.public_summary()


@pytest.mark.parametrize("name", ["launch.spec.json", "job.plist"])
def test_bootstrap_bytes_changed_cannot_create_domain(fabricated, name):
    h = fabricated; digest = h.prepare(); path = h.root / proof.PARENT / proof.BOOTSTRAP / name
    path.write_bytes(path.read_bytes() + b" ")
    with pytest.raises(proof.SupervisionRefusal): h.produce(digest)
    assert h.events == []


@pytest.mark.parametrize("mutation", ["bytes", "protection", "hardlink", "sibling"])
def test_new_files_retained_original_integrity(mutation, tmp_path):
    path = tmp_path / "owned"; path.mkdir(mode=0o700)
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    parent = os.open(tmp_path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    files = proof._Files(fd, parent, path, lambda: None, {"run.started.json"})
    try:
        files.write("run.started.json", b"original")
        target = path / "run.started.json"
        if mutation == "bytes": target.write_bytes(b"changed!")
        elif mutation == "protection": target.chmod(0o640)
        elif mutation == "hardlink": os.link(target, tmp_path / "linked")
        else: (path / "foreign").write_bytes(b"negative")
        with pytest.raises((proof.SupervisionRefusal, proof.old.NativeProofRefusal)): files.audit()
    finally: files.close(); os.close(fd); os.close(parent)


def test_original_terminal_native_failure_dominates_worker_wait0(fabricated):
    h = fabricated
    def refused(volume): raise proof.SupervisionRefusal("REFUSED: native_proof_mount")
    h.terminal_callback = refused
    with pytest.raises(proof.SupervisionRefusal, match="native_proof_mount"): h.produce(h.prepare())
    assert proof.worker._WAITS[h.processes[0]][1] == 0
    assert proof._PRODUCERS == {} and proof._CLOSED == {}
    assert (h.volumes[0].output.path / "run.refused.json").is_file()


def test_close_failure_dominates_provisional_marker(fabricated, monkeypatch):
    h = fabricated; held = _bounded_test_hold(monkeypatch)
    def refused(volume): raise proof.SupervisionRefusal("REFUSED: supervision_original")
    h.close_callback = refused
    with pytest.raises(proof.SupervisionRefusal, match="supervision_original"): h.produce(h.prepare())
    path = h.volumes[0].output.path
    assert (path / proof.MARKER_ROLE).is_file()
    assert len(held) == 1 and held[0]["cleanup_error"] is held[0]["failure"]
    assert held[0]["returned_receipt"] is proof._COLLECT_RETURNS[h.processes[0]]
    assert held[0]["reporter"].fds and proof._PRODUCERS == proof._CLOSED == {}


def test_named_negative_after_context_close_vetoes_producer(fabricated, monkeypatch):
    h = fabricated; held = _bounded_test_hold(monkeypatch)
    def negative(volume):
        path = volume.output.path / "run.refused.json"
        if not path.exists(): path.write_bytes(b"negative")
    h.named_callback = negative
    with pytest.raises(proof.SupervisionRefusal): h.produce(h.prepare())
    assert len(held) == 1 and held[0]["reporter"].fds
    assert proof._PRODUCERS == {} and proof._CLOSED == {}


@pytest.mark.parametrize("secondary_fault", ["publication", "readback", "immutable_flag"])
def test_late_named_failure_and_refusal_persistence_failure_retain_originals(fabricated, monkeypatch, secondary_fault):
    """A late failure plus broken negative storage can never discard its state.

    Native facts and kernel flags are explicitly fabricated here. The genuine
    producer, original collector, late named route and negative writer execute;
    this is not an actual proof or a claim about real immutable-file behavior.
    """
    h = fabricated; held = _bounded_test_hold(monkeypatch)
    first = proof.SupervisionRefusal("REFUSED: supervision_original")
    injected = OSError(28, "FIXED FABRICATED PRIVATE REFUSAL STORAGE FAILURE")
    reporters, refusals, secondary_errors = [], [], []
    original_refuse = proof._NegativeReporter.refuse
    original_preserve = proof._NegativeReporter.preserve
    original_read, original_flags = os.read, proof._set_file_flags
    def named(volume):
        assert volume.output.closed and not volume.fds
        assert proof.worker._WAITS[h.processes[0]][1] == 0
        assert h.processes[0] in proof._COLLECT_RETURNS
        raise first
    h.named_callback = named
    def refuse(reporter, error):
        reporters.append(reporter); refusals.append(error)
        return original_refuse(reporter, error)
    def preserve(reporter, name, raw):
        try:
            if name == "run.refused.json" and secondary_fault == "publication": raise injected
            return original_preserve(reporter, name, raw)
        except BaseException as error:
            secondary_errors.append(error)
            raise
    def is_negative_fd(fd):
        return bool(reporters and fd in reporters[-1].private_fds)
    def read(fd, maximum):
        raw = original_read(fd, maximum)
        if secondary_fault == "readback" and is_negative_fd(fd):
            return raw + b"FIXED FABRICATED READBACK DIFFERENCE"
        return raw
    def flags(fd, value):
        if secondary_fault == "immutable_flag" and is_negative_fd(fd): raise injected
        return original_flags(fd, value)
    monkeypatch.setattr(proof._NegativeReporter, "refuse", refuse)
    monkeypatch.setattr(proof._NegativeReporter, "preserve", preserve)
    monkeypatch.setattr(os, "read", read); monkeypatch.setattr(proof, "_set_file_flags", flags)
    with pytest.raises(proof.SupervisionRefusal) as caught: h.produce(h.prepare())
    assert caught.value is first and refusals == [first]
    assert len(secondary_errors) == len(reporters) == len(held) == len(proof._HELD) == 1
    state = held[0]; reporter = reporters[0]; secondary = secondary_errors[0]
    assert state["failure"] is first and state["trace"] is not None
    assert state["reporter"] is reporter and state["process"] is h.processes[0]
    assert state["returned_receipt"] is proof._COLLECT_RETURNS[h.processes[0]]
    assert state["reporter_error"] is secondary and state["reporter_trace"] is not None
    assert reporter.used and len(reporter.fds) == 3
    assert all(os.fstat(fd).st_ino > 0 for fd in reporter.fds + reporter.private_fds)
    assert h.processes[0].waits and len(h.processes[0].waits) == 1
    assert proof._PRODUCERS == proof._CLOSED == {}
    assert (h.volumes[0].output.path / proof.MARKER_ROLE).is_file()
    if secondary_fault == "publication":
        assert secondary is injected and reporter.private_fds == []
        assert not (reporter.path / "run.refused.json").exists()
    else:
        assert "run.refused.json" in reporter.attempted and "run.refused.json" not in reporter.originals
        assert reporter.private_fds and (reporter.path / "run.refused.json").is_file()


@pytest.mark.parametrize("case", ["unknown_wait", "nonzero", "partial_tail", "extra_line"])
def test_unverified_or_unpreserved_worker_keeps_all_original_contexts(fabricated, monkeypatch, case):
    h = fabricated; retained = []
    # A known terminal child may now close NEGATIVELY after complete private
    # preservation. This case deliberately makes that preservation unavailable;
    # the historical hold assertion remains required in that failure direction.
    original_preserve = proof._NegativeReporter.preserve
    def fail_private(reporter, name, raw):
        if name == "child.failure.buffers.private.json": raise OSError(28, "fabricated disk full")
        return original_preserve(reporter, name, raw)
    monkeypatch.setattr(proof._NegativeReporter, "preserve", fail_private)
    class StopTestHold(BaseException): pass
    def hold(state):
        retained.append(state); proof._HELD.append(state)
        raise StopTestHold()
    monkeypatch.setattr(proof, "_hold", hold)
    if case == "unknown_wait": h.wait_error = TimeoutError()
    elif case == "nonzero": h.status = 2
    else:
        h.raw = b"".join(canonical_json(proof.worker._worker_line(stage, 4321, os.getpid())).encode()
            + b"\n" for stage in ("entered", "completed"))
        h.raw += b"UNVERIFIED_PARTIAL_TAIL" + (b"\n" if case == "extra_line" else b"")
    with pytest.raises(BaseException) as caught: h.produce(h.prepare())
    assert not isinstance(caught.value, StopTestHold)
    assert len(retained) == len(proof._HELD) == 1
    state = retained[0]; child = h.processes[0]
    assert state["process"] is child and state["origin"] is proof.worker._CHILDREN[child]
    assert state["failure"] is caught.value and state["trace"] is not None
    assert child.stdout.closed is False and len(child.waits) == (0 if case == "extra_line" else 1)
    assert not state["outputs"].closed and not state["directory"].closed
    for obj, field in ((state["outputs"], "fd"), (state["volume"], "mount_fd")):
        assert os.fstat(getattr(obj, field)).st_ino > 0
    assert h.events == ["new-domain", "worker-launched"]
    assert proof._PRODUCERS == {} and proof._CLOSED == {}
    if case in ("partial_tail", "extra_line"):
        frames = []
        trace = state["trace"]
        while trace is not None: frames.append(trace.tb_frame.f_locals); trace = trace.tb_next
        assert any(b"UNVERIFIED_PARTIAL_TAIL" in frame.get("pending", b"") + frame.get("block", b"")
            for frame in frames if type(frame.get("pending", b"")) is bytes and type(frame.get("block", b"")) is bytes)


def _bounded_test_hold(monkeypatch):
    retained = []
    class StopTestHold(BaseException): pass
    def hold(state):
        retained.append(state); proof._HELD.append(state)
        raise StopTestHold()
    monkeypatch.setattr(proof, "_hold", hold)
    return retained


def _two_original_lines():
    return b"".join(canonical_json(proof.worker._worker_line(stage, 4321, os.getpid())).encode() + b"\n"
        for stage in ("entered", "completed"))


def _collection_fault(h, monkeypatch, case):
    h.raw = _two_original_lines()
    h.injected = False
    if case == "third_line": h.raw += b"UNVERIFIED_THIRD_LINE\n"
    elif case == "partial_tail": h.raw += b"UNVERIFIED_PARTIAL_TAIL"
    elif case == "nonzero": h.status = 2
    elif case == "unknown_wait": h.wait_error = TimeoutError()
    elif case in ("postwrite", "prewrite"):
        original_write = proof.worker._write
        def fail_write(fd, raw):
            if case == "postwrite": original_write(fd, raw)
            h.injected = True
            raise OSError(28, "fabricated original collector write refusal")
        monkeypatch.setattr(proof.worker, "_write", fail_write)
    elif case in ("stdout_relation", "postwait_relation"):
        original_stat = os.stat
        def fail_named(path, *args, **kwargs):
            info = original_stat(path, *args, **kwargs)
            if (path == "stdout.jsonl" and h.volumes and not h.injected
                    and kwargs.get("dir_fd") == h.volumes[-1].output.fd
                    and info.st_size > 0 and (case == "stdout_relation" or (h.processes[0].waits
                        and proof._creator(h.volumes[-1].output.creators["stdout.jsonl"])["verified"]))):
                h.injected = True
                return _only_ctime_changed(info)
            return info
        monkeypatch.setattr(os, "stat", fail_named)
    else: raise AssertionError("unknown explicit fabricated fault")
    def forbid_positive_callback_after_capture(files):
        original = files.callback
        def check():
            assert not proof._CAPTURED, "negative preservation called a failed positive source/native guard"
            return original()
        files.callback = check
    h.output_callback = forbid_positive_callback_after_capture


@pytest.mark.parametrize("after_seal_drift", [False, True])
def test_failed_collector_with_original_local_seal_never_uses_fresh_partial_freeze(fabricated, monkeypatch, fabricated_kernel_file_flags, after_seal_drift):
    h = fabricated; held = _bounded_test_hold(monkeypatch); injected = []
    original_read = os.read
    def read(fd, maximum):
        raw = original_read(fd, maximum); frame = sys._getframe(1)
        if (not injected and frame.f_code is proof._COLLECT_CODE and frame.f_globals is proof.worker.__dict__
                and frame.f_locals.get("log_fd") == fd and "seal" in frame.f_locals):
            original_seal = frame.f_locals["seal"]; injected.append(original_seal)
            assert h.processes[0] not in proof._COLLECT_RETURNS
            assert h.volumes[0].output.originals["stdout.jsonl"][2] is None
            if after_seal_drift:
                # Named fabricated privileged mutation: real native flags are
                # NOT set in this test. Original all-nine checks must refuse it.
                path = h.volumes[0].output.path / "stdout.jsonl"
                path.write_bytes(b"X" + raw[1:])
            return raw + b"FIXED ORIGINAL COLLECTOR READBACK REFUSAL"
        return raw
    monkeypatch.setattr(os, "read", read)
    with pytest.raises(proof.worker.ProcessSupervisorRefusal) as caught: h.produce(h.prepare())
    state = proof._CAPTURED[0]; outputs = h.volumes[0].output
    cap = outputs.creators["stdout.jsonl"]; creator = proof._creator(cap)
    assert len(injected) == 1 and state["failure"] is caught.value
    assert state["collector_seal_present"] is True and state["collector_seal"] is injected[0]
    assert state["frame"].f_locals["seal"] is injected[0] and outputs.originals["stdout.jsonl"][2] is None
    assert h.processes[0] not in proof._COLLECT_RETURNS and len(h.processes[0].waits) == 1
    assert proof._STDOUT_FREEZES[cap][1] == "collector_final"  # Never negative_partial or a reissued freeze.
    own_key = creator["identity"][:2]
    assert len([event for event in fabricated_kernel_file_flags.events if event[2] == own_key]) == 1
    assert creator["frozen9"] == injected[0] and creator["handoff_verified"] is True
    if after_seal_drift:
        assert held == [state] and state["preservation_error"] is not None
        assert proof._NEGATIVE_CLOSURES == {} and not outputs.closed
        assert proof._stamp((outputs.path / "stdout.jsonl").lstat()) != injected[0]
    else:
        assert held == [] and len(proof._NEGATIVE_CLOSURES) == 1 and outputs.closed
        assert state["partial_stamp"] is injected[0]
        assert proof._stamp((outputs.path / "stdout.jsonl").lstat()) == injected[0]
        assert (outputs.path / "child.negative.closed.json").is_file()
    assert proof._PRODUCERS == proof._CLOSED == {}


def test_copied_returned_collector_receipt_never_issues_negative_preservation(fabricated):
    h = fabricated; result = h.produce(h.prepare()); child = h.processes[0]
    receipt = proof._COLLECT_RETURNS[child]; copied = tuple(list(receipt))
    assert copied == receipt and copied is not receipt and proof._collector_return(child) is receipt
    before = set(os.listdir(h.volumes[0].output.path)); state = {}
    with pytest.raises(proof.SupervisionRefusal): proof._preserve_returned_stdout(copied, None, state)
    assert set(os.listdir(h.volumes[0].output.path)) == before == proof.POSITIVE_ROLES
    assert state == {} and proof._CLOSED == {} and type(result) is proof.ProducerObservation


@pytest.mark.parametrize("case", ["stdout_relation", "postwait_relation", "prewrite", "postwrite", "third_line", "partial_tail", "nonzero"])
def test_genuine_collection_failure_preserves_every_present_buffer_and_closes_only_negative(fabricated, monkeypatch, case):
    h = fabricated; _collection_fault(h, monkeypatch, case)
    held = _bounded_test_hold(monkeypatch)
    original_closed = proof._negative_closed
    tokens = []
    def closed(token, state):
        # Do not replace the original preservation issuer: its exact frame is
        # part of the new negative-only stdout freeze provenance contract.
        assert proof._CAPTURED[-1] is state
        assert proof._PRESERVATIONS[id(state["failure"])][1] is state
        answer = original_closed(token, state)
        if answer:
            assert original_closed(object(), state) is False
            assert original_closed(token, dict(state)) is False
            tokens.append(token)
        return answer
    monkeypatch.setattr(proof, "_negative_closed", closed)
    with pytest.raises((proof.old.NativeProofRefusal, proof.worker.ProcessSupervisorRefusal, OSError)) as caught:
        h.produce(h.prepare())
    assert held == [] and len(tokens) == len(proof._NEGATIVE_CLOSURES) == 1
    state = proof._CAPTURED[0]; child = h.processes[0]
    assert state["failure"] is caught.value and state["capture_error"] is state["preservation_error"] is None
    assert state["frame"].f_code is proof._COLLECT_CODE and state["frame"].f_globals is proof.worker.__dict__
    local = state["frame"].f_locals
    assert set(state["buffers"]) == {name for name in ("output", "pending", "line", "block") if name in local}
    assert all(local[name] is raw for name, raw in state["buffers"].items())
    path = h.volumes[0].output.path
    encoded = json.loads((path / "child.failure.buffers.private.json").read_bytes())
    assert encoded["present"] == sorted(state["buffers"])
    assert encoded["private_bytes_hex"] == {name: raw.hex() for name, raw in state["buffers"].items()}
    assert state["tail"] == b"".join(state["blocks"])
    assert (path / "child.remaining.pipe.private.bin").read_bytes() == state["tail"]
    assert (path / "child.partial.stdout.private.bin").read_bytes() == state["partial_log"] == (path / "stdout.jsonl").read_bytes()
    closed = json.loads((path / "child.negative.closed.json").read_bytes())
    assert closed["status"] == "all_original_collection_bytes_preserved_negative_only"
    assert closed["actual_child_exit"] == h.status and closed["collector_returned"] is False and closed["pipe_EOF"] is True
    assert (path / "run.refused.json").is_file()
    assert not any((path / name).exists() for name in (proof.MARKER_ROLE, proof.INVENTORY_ROLE, "child.exit.provisional.json"))
    assert proof._PRODUCERS == proof._CLOSED == {} and child.stdout.closed
    assert len(child.waits) == 1
    if case in ("stdout_relation", "prewrite", "postwrite", "third_line"):
        assert child not in proof.worker._WAITS
        assert proof._NEGATIVE_WAITS[child][0] is state["origin"]
    else: assert child in proof.worker._WAITS and child not in proof._NEGATIVE_WAITS
    if case in ("stdout_relation", "postwait_relation"):
        assert closed["original_failure"]["comparison_relation"] == "stdout_fd_named_pair"
        assert closed["original_failure"]["mismatching_fields"] == ["ctime_ns"]
    if case == "postwait_relation": assert state["tail"] == b"" and state["partial_log"] == h.raw
    if case == "prewrite": assert state["partial_log"] == b"" and state["buffers"]["line"]
    if case == "postwrite": assert state["partial_log"] == state["buffers"]["line"] + b"\n" and state["buffers"]["output"] == b""
    assert not (path / "child.returned.stdout.private.json").exists()
    for name in set(proof.PRIVATE_ROLES) - {"child.returned.stdout.private.json"}:
        info = (path / name).lstat()
        assert info.st_mode & 0o777 == 0o600 and info.st_nlink == 1


@pytest.mark.parametrize("case", ["third_line", "nonzero", "postwrite"])
def test_genuine_domain_collector_failure_finishes_both_private_negative_preservations(genuine_domain, monkeypatch, case):
    h = genuine_domain; _collection_fault(h, monkeypatch, case)
    held = _bounded_test_hold(monkeypatch)
    with pytest.raises((proof.worker.ProcessSupervisorRefusal, OSError)) as caught:
        h.produce(h.prepare())
    assert held == []
    volume = h.volumes[0]; creation = proof._CREATION_STATES[volume]
    collection = proof._CAPTURED[0]
    assert creation["failure"] is collection["failure"] is caught.value
    assert collection["preservation_error"] is None and collection["eof"] is True
    assert creation["carrier"].closed and creation["carrier"].originals
    assert (volume.mount / "proof" / "child.negative.closed.json").is_file()
    assert (volume.mount / "proof" / "child.failure.buffers.private.json").is_file()
    assert (volume.mount / proof.CREATION_MANIFEST_ROLE).is_file()
    assert proof.failure_summary(caught.value)["creation_manifest_sha256"] == hash_bytes(creation["manifest_raw"])
    failure = json.loads((volume.mount / proof.CREATION_FAILURE_ROLE).read_bytes())
    assert any(row["site"] == "original_producer" for row in failure["original_own_trace_sites"])
    assert h.processes[0].stdout.closed and proof._PRODUCERS == proof._CLOSED == {}
    assert not (volume.mount / "proof" / proof.MARKER_ROLE).exists()


def test_unknown_negative_wait_retains_every_original_context_and_never_marks_closed(fabricated, monkeypatch):
    h = fabricated; _collection_fault(h, monkeypatch, "unknown_wait")
    held = _bounded_test_hold(monkeypatch)
    with pytest.raises(TimeoutError) as caught: h.produce(h.prepare())
    assert len(held) == 1 and held[0] is proof._CAPTURED[0]
    state = held[0]
    assert state["failure"] is caught.value and isinstance(state["preservation_error"], TimeoutError)
    assert state["frame"] is not None and state["buffers"] and state["eof"] is True
    assert state["process"].stdout.closed is False
    assert state["reporter"].fds and not state["outputs"].closed and not state["directory"].closed
    assert not (state["outputs"].path / "child.negative.closed.json").exists()
    assert proof._NEGATIVE_CLOSURES == proof._PRODUCERS == proof._CLOSED == {}


@pytest.mark.parametrize("fault", ["fileno", "missing_buffer", "partial_write", "readback", "fsync", "cleanup"])
def test_negative_preservation_faults_hold_original_buffers_and_surviving_anchors(fabricated, monkeypatch, fault):
    h = fabricated; _collection_fault(h, monkeypatch, "postwrite")
    held = _bounded_test_hold(monkeypatch)
    if fault in ("fileno", "missing_buffer"):
        original_capture = proof._capture_collection_failure
        def capture(*args):
            state = original_capture(*args)
            if fault == "fileno":
                def refused(): raise OSError(9, "fabricated live descriptor callback")
                monkeypatch.setattr(state["stdout"], "fileno", refused)
            else: state["buffers"].pop("pending")
            return state
        monkeypatch.setattr(proof, "_capture_collection_failure", capture)
    elif fault == "cleanup":
        def refused(volume): raise OSError(5, "fabricated negative context cleanup")
        h.close_callback = refused
    else:
        armed = []
        original_preserve = proof._NegativeReporter.preserve
        def preserve(reporter, name, raw):
            if name == "child.failure.buffers.private.json": armed.append(reporter)
            return original_preserve(reporter, name, raw)
        monkeypatch.setattr(proof._NegativeReporter, "preserve", preserve)
        if fault == "partial_write":
            original_write = proof._write
            def write(fd, raw):
                if armed and fd in armed[-1].private_fds:
                    original_write(fd, raw[:1])
                    raise OSError(28, "fabricated private partial write")
                return original_write(fd, raw)
            monkeypatch.setattr(proof, "_write", write)
        elif fault == "readback":
            original_read = os.read
            def read(fd, maximum):
                raw = original_read(fd, maximum)
                return b"X" + raw[1:] if armed and fd in armed[-1].private_fds and raw else raw
            monkeypatch.setattr(os, "read", read)
        else:
            original_fsync = os.fsync
            def fsync(fd):
                if armed and fd in armed[-1].private_fds: raise OSError(5, "fabricated private fsync")
                return original_fsync(fd)
            monkeypatch.setattr(os, "fsync", fsync)
    with pytest.raises(OSError) as caught: h.produce(h.prepare())
    assert len(held) == 1 and held[0] is proof._CAPTURED[0]
    state = held[0]
    assert state["failure"] is caught.value and state["trace"] is not None
    assert state["frame"].f_locals["line"] + b"\n" == (state["outputs"].path / "stdout.jsonl").read_bytes()
    assert state["frame"].f_locals["pending"] is not None
    assert state["reporter"].fds and all(os.fstat(fd).st_ino > 0 for fd in state["reporter"].fds)
    assert proof._PRODUCERS == proof._CLOSED == {}
    if fault != "cleanup":
        assert state["process"].stdout.closed is False and not state["outputs"].closed
        assert state["preservation_error"] is not None
        assert proof._NEGATIVE_CLOSURES == {}
        assert not (state["outputs"].path / "child.negative.closed.json").exists()
    else:
        assert state["cleanup_error"] is not None
        assert (state["outputs"].path / "child.negative.closed.json").is_file()


def test_tail_overflow_retains_the_newly_consumed_block_before_holding(fabricated, monkeypatch):
    h = fabricated; _collection_fault(h, monkeypatch, "postwrite")
    h.raw += b"UNVERIFIED_REMAINING_PIPE" * 120
    original_read = os.read
    def small_original_reads(fd, maximum):
        # Keep the genuine original collector/frame, but make its first failed
        # line arrive in bounded small pipe reads so the buffer report itself
        # fits the explicit smaller fabricated preservation cap.
        if h.processes and fd == h.processes[0].stdout.fileno() and not proof._CAPTURED:
            maximum = min(maximum, 32)
        return original_read(fd, maximum)
    monkeypatch.setattr(os, "read", small_original_reads)
    monkeypatch.setattr(proof, "MAXIMUM_PRIVATE_BYTES", 2048)
    monkeypatch.setattr(proof, "POLICY_SHA256", hash_payload(proof.policy()))
    held = _bounded_test_hold(monkeypatch)
    with pytest.raises(OSError): h.produce(h.prepare())
    assert len(held) == 1
    state = held[0]
    assert len(state["tail"]) > proof.MAXIMUM_PRIVATE_BYTES
    assert state["tail"] == b"".join(state["blocks"]) and state["blocks"][-1]
    assert isinstance(state["preservation_error"], proof.SupervisionRefusal)
    assert state["process"].stdout.closed is False and state["reporter"].fds
    assert proof._NEGATIVE_CLOSURES == proof._PRODUCERS == proof._CLOSED == {}


def test_missing_genuine_collector_frame_or_copied_state_cannot_preserve_anything(monkeypatch):
    class HostileError(ValueError):
        def __str__(self): raise AssertionError("do not format a private error")
    error = HostileError("PRIVATE_UNFORMATTED_DETAIL")
    state = proof._capture_collection_failure(error, None, None, None, None, None)
    assert proof._CAPTURED == [state] and state["failure"] is error
    assert state["capture_error"] is not None and state["frame"] is None
    assert proof._preserve_collection_failure(dict(state)) is None
    assert proof._preserve_collection_failure(state) is None
    assert proof._NEGATIVE_CLOSURES == proof._NEGATIVE_WAITS == {}


@pytest.mark.parametrize("when", ["context_close", "reporter_close"])
def test_final_partial_log_original_seal_drift_holds_after_negative_copies_exist(fabricated, monkeypatch, when):
    h = fabricated; _collection_fault(h, monkeypatch, "postwrite")
    held = _bounded_test_hold(monkeypatch)
    changed = []
    def mutate():
        path = h.volumes[0].output.path / "stdout.jsonl"
        raw = path.read_bytes()
        path.write_bytes(bytes([raw[0] ^ 1]) + raw[1:])
        changed.append(path)
    if when == "context_close": h.close_callback = lambda volume: mutate()
    else:
        original = proof._NegativeReporter.close
        def close(reporter):
            original(reporter)
            if proof._CAPTURED: mutate()
        monkeypatch.setattr(proof._NegativeReporter, "close", close)
    with pytest.raises(OSError): h.produce(h.prepare())
    assert len(held) == len(changed) == 1
    state = held[0]
    assert state is proof._CAPTURED[0] and isinstance(state["cleanup_error"], proof.old.NativeProofRefusal)
    assert (state["reporter"].path / "child.negative.closed.json").is_file()
    assert (state["reporter"].path / "child.partial.stdout.private.bin").read_bytes() == state["partial_log"]
    assert changed[0].read_bytes() != state["partial_log"]
    assert proof._PRODUCERS == proof._CLOSED == {}


def test_root_private_overflow_retains_the_exact_consumed_block_and_latches_reads(monkeypatch, owned_external_boundaries):
    read_fd, write_fd = os.pipe()
    previous = b"P" * (65536 + 4096)
    consumed = b"SOURCE_FREE_DIAGNOSTIC_BLOCK"
    try:
        os.write(write_fd, consumed)
        with pytest.raises(proof.SupervisionRefusal) as caught:
            proof._read_private(read_fd, previous)
        row = proof._private_failure(caught.value, read_fd)
        assert row is proof._PRIVATE_FAILURES[id(caught.value)]
        assert row[2] is previous and row[3] == consumed and row[4] == previous + consumed
        assert proof._private_failure(caught.value, write_fd) is None
        os.write(write_fd, b"MUST_REMAIN_UNREAD")
        calls = []
        original = proof._read_private
        def read(*args): calls.append(args); return original(*args)
        monkeypatch.setattr(proof, "_read_private", read)
        class StopTestHold(BaseException): pass
        monkeypatch.setattr(proof.time, "sleep", lambda seconds: (_ for _ in ()).throw(StopTestHold()))
        state = {"master": read_fd, "raw": row[4], "private_failure": row, "private_error": caught.value}
        with pytest.raises(StopTestHold): owned_external_boundaries.original_hold(state)
        assert calls == [] and os.read(read_fd, 4096) == b"MUST_REMAIN_UNREAD"
    finally:
        os.close(read_fd); os.close(write_fd)


def test_unexpected_prestart_private_bytes_are_held_and_never_reset(coordinator, monkeypatch):
    h = coordinator; original = proof._launch_service
    unexpected = b"UNEXPECTED_PRIVATE_PRESTART_BYTES"
    def launch(role):
        result = original(role)
        if role == "load":
            spec = json.loads((h.root / proof.PARENT / proof.BOOTSTRAP / "launch.spec.json").read_bytes())
            fd = os.open(spec["observer"]["slave_path"], os.O_RDWR | os.O_NOFOLLOW | getattr(os, "O_NOCTTY", 0))
            try: os.write(fd, unexpected)
            finally: os.close(fd)
        return result
    monkeypatch.setattr(proof, "_launch_service", launch)
    held = _bounded_test_hold(monkeypatch)
    with pytest.raises(proof.SupervisionRefusal): proof.coordinate_registered(HEAD, REMOTE)
    assert len(held) == 1
    state = held[0]
    assert state["raw"] == unexpected and state["private_failure"][4] == unexpected
    assert h.kernel_calls.count("start") == 0 and h.processes == []
    assert proof._PRODUCERS == proof._CLOSED == {}
    os.close(state["master"]); os.close(state["slave"])
    state["master"] = state["slave"] = None


def test_observer_emits_only_genuine_factory_result_as_pending_pty_observation(fabricated):
    h = fabricated; digest = h.prepare(); result = h.produce(digest)
    channel = proof._Observer(h.observer, digest); channel.emit(result=result)
    raw = os.read(h.master, proof.MAX_WIRE + 1)
    # The real PTY is only a transport; its ONLCR may map the one logical LF.
    raw = raw.replace(b"\r\n", b"\n")
    public = json.loads(raw)
    assert public["status"] == "producer_complete_provisional" and public["failure"] is None
    assert proof._filtered_observation(raw, h.observer, digest, os.getpid()) == result.public_summary()["marker"]
    with pytest.raises(proof.SupervisionRefusal): channel.emit(result=result)


def test_observer_cannot_accept_caller_summary(fabricated):
    h = fabricated; channel = proof._Observer(h.observer, "d" * 64)
    with pytest.raises(proof.SupervisionRefusal, match="supervision_factory"):
        channel.emit(result={"status": "producer_checks_complete_provisional"})
    assert channel.attempted is True


def test_largest_allowlisted_failure_fits_original_wire_and_roundtrips_exact_correlation(fabricated, monkeypatch):
    h = fabricated
    detail = {"stage": max(proof._STAGES, key=len), "component": max(proof._COMPONENTS, key=len),
        "contract_code": max(proof._CODES, key=len),
        "upstream_contract_code": max(proof.old._CODES | proof.worker._CODES | proof.native._CODES, key=len),
        "errno_name": max(set(proof._ERRNOS.values()) | set(proof.native._ERRNOS.values())
            | set(proof.worker._ERRNOS.values()), key=len),
        "mismatching_fields": list(proof.old._STAMP_NAMES),
        "comparison_relation": max(proof._COMPARISON_ROLES, key=len), "creation_manifest_sha256": "f" * 64}
    monkeypatch.setattr(proof, "failure_summary", lambda error: dict(detail))  # Explicit maximal fixed-diagnostic seam.
    digest = "d" * 64
    proof._Observer(h.observer, digest).emit(error=ValueError("never formatted"))
    raw = os.read(h.master, proof.MAX_WIRE + 1).replace(b"\r\n", b"\n")
    assert 0 < len(raw) <= proof.MAX_WIRE == 1024
    checked = proof._validated_observation(raw, h.observer, digest, os.getpid())
    assert checked["failure"] == detail and checked["nonce"] == h.observer["nonce"]
    assert checked["status"] == "refused" and checked["marker"] is None
    assert checked["authority_sha256"] == hash_payload(proof.authority())
    worst_pid = dict(checked); worst_pid["pid"] = 2 ** 31 - 1
    # Serialization upper bound only, not another observed process/PTY result.
    assert len(canonical_json(worst_pid).encode() + b"\n") <= proof.MAX_WIRE


@pytest.mark.parametrize("value", ["unknown_relation", 1, True, [], {}])
def test_failure_wire_rejects_unregistered_or_nonliteral_comparison_relation(value):
    detail = {"stage": "child_observation", "component": "operation", "contract_code": None,
        "upstream_contract_code": None, "errno_name": None, "mismatching_fields": [], "comparison_relation": value,
        "creation_manifest_sha256": None}
    with pytest.raises(proof.SupervisionRefusal): proof._checked_failure(detail)


@pytest.mark.parametrize("value", [True, 123, "", "a" * 63, "A" * 64, {"sha256": "a" * 64}])
def test_failure_wire_rejects_malformed_creation_manifest_identity(value):
    detail = {"stage": "output_creation", "component": "native_system", "contract_code": None,
        "upstream_contract_code": None, "errno_name": None, "mismatching_fields": [], "comparison_relation": None,
        "creation_manifest_sha256": value}
    with pytest.raises(proof.SupervisionRefusal): proof._checked_failure(detail)


def test_root_accepts_only_kernel0_plus_genuine_inner_wait_and_independent_reader(coordinator):
    h = coordinator; result = proof.coordinate_registered(HEAD, REMOTE)
    assert type(result) is proof.ClosedNativeSupervision
    public = result.public_summary()
    assert public["status"] == "closed_source_free_native_supervision_in_memory_only"
    assert public["actual_kernel_exit"] == public["actual_child_exit"] == 0
    assert public["durable_Main_receipt"] is False and public["sourceAUTH_blocked"] is True
    assert public["authority"] == proof.authority()
    assert h.reader_count == 1 and h.kernel_calls.count("start") == h.kernel_calls.count("load") == 1
    child = h.processes[0]
    assert proof.worker._WAITS[child][0] is proof.worker._CHILDREN[child]
    assert proof.worker._WAITS[child][1] == 0 and len(child.waits) == 1
    assert len(proof._PRODUCERS) == len(proof._CLOSED) == 1


def test_query_uses_explicit_current_remote_after_prior_startup_epoch(coordinator, monkeypatch):
    h = coordinator
    assert REMOTE != proof.startup.REMOTE
    guarded = []
    def guard(head, remote):
        guarded.append((head, remote))
        assert (head, remote) == (HEAD, REMOTE)
    monkeypatch.setattr(proof, "_guard", guard)
    assert proof._query_service(HEAD, REMOTE) is None
    assert guarded == [(HEAD, REMOTE)] and h.kernel_calls == ["query"]


def test_root_kernel_nonzero_vetoes_positive_marker_and_pty(coordinator):
    h = coordinator; h.kernel_exit = 2
    with pytest.raises(proof.SupervisionRefusal, match="supervision_negative"):
        proof.coordinate_registered(HEAD, REMOTE)
    assert len(proof._PRODUCERS) == 1 and proof._CLOSED == {} and h.reader_count == 0
    assert h.kernel_calls.count("start") == 1


@pytest.mark.parametrize("tail", [b"UNVERIFIED_TAIL", b"\n", b"{}\n"])
def test_root_kernel0_does_not_cure_unknown_observer_tail(coordinator, tail):
    h = coordinator; h.observation_suffix = tail
    with pytest.raises(proof.SupervisionRefusal, match="supervision_negative"):
        proof.coordinate_registered(HEAD, REMOTE)
    assert proof._CLOSED == {} and h.reader_count == 0 and h.kernel_calls.count("start") == 1


@pytest.mark.parametrize("when", ["entry", "native", "audit", "close", "named"])
def test_root_reader_failure_and_postclose_drift_never_issue_closed_result(coordinator, when):
    h = coordinator
    def fail(stage, read):
        if stage == when: raise proof.SupervisionRefusal("REFUSED: supervision_original")
    h.reader_event = fail
    with pytest.raises(proof.SupervisionRefusal, match="supervision_original"):
        proof.coordinate_registered(HEAD, REMOTE)
    assert proof._CLOSED == {} and h.kernel_calls.count("start") == 1


def test_root_requires_immutable_bit_even_with_exact_original_nine_fields_and_bytes(coordinator, fabricated_kernel_file_flags):
    h = coordinator; changed = []
    def change(stage, reader):
        if stage != "entry" or changed: return
        name, fd, seal, raw = reader.files[0]
        fabricated_kernel_file_flags.drop_flag(fd)  # Named fabricated privileged metadata boundary only.
        assert proof._stamp(os.fstat(fd)) == proof._stamp((reader.proof_path / name).lstat()) == seal
        assert (reader.proof_path / name).read_bytes() == raw
        changed.append(name)
    h.reader_event = change
    with pytest.raises(proof.SupervisionRefusal, match="immutable_file_changed"):
        proof.coordinate_registered(HEAD, REMOTE)
    assert len(changed) == 1 and h.reader_count == 1 and h.kernel_calls.count("start") == 1
    assert proof._CLOSED == {}  # Root has no newly invented all-flags baseline.


def test_root_result_anchor_copy_and_public_payload_cannot_grant_source(coordinator):
    result = proof.coordinate_registered(HEAD, REMOTE)
    public = result.public_summary(); public["authority"]["source_admitted"] = True
    assert result.public_summary()["authority"]["source_admitted"] is False
    result._anchor = tuple(list(result._anchor))
    with pytest.raises(proof.SupervisionRefusal, match="supervision_factory"): result.public_summary()


@pytest.mark.parametrize("mutation", ["backing", "mount_sibling", "system_presence", "main"])
def test_last_code_callback_native_metadata_drift_vetoes_root_result(coordinator, mutation):
    h = coordinator; armed = False; changed = []
    def reader_event(stage, reader):
        nonlocal armed
        if stage == "native": armed = True
    def final_guard():
        if not armed or changed: return
        volume = h.volumes[-1]
        if mutation == "backing": volume.image.chmod(0o640)
        elif mutation == "mount_sibling": (volume.mount / "late.foreign").mkdir(mode=0o700)
        elif mutation == "system_presence": (volume.mount / ".fseventsd").mkdir(mode=0o700)
        else: (volume.mount / "main" / "late.foreign").write_bytes(b"foreign")
        changed.append(mutation)
    h.reader_event, h.guard_callback = reader_event, final_guard
    with pytest.raises((proof.SupervisionRefusal, proof.native.IsolatedVolumeRefusal, proof.old.NativeProofRefusal)):
        proof.coordinate_registered(HEAD, REMOTE)
    assert changed == [mutation] and proof._CLOSED == {} and h.kernel_calls.count("start") == 1


@pytest.mark.parametrize("mutation", ["backing", "mount_sibling", "system_presence", "main"])
def test_postclose_original_named_metadata_drift_vetoes_root_result(coordinator, mutation):
    h = coordinator; changed = []
    def reader_event(stage, reader):
        if stage != "close": return
        volume = h.volumes[-1]
        if mutation == "backing": volume.image.chmod(0o640)
        elif mutation == "mount_sibling": (volume.mount / "late.foreign").mkdir(mode=0o700)
        elif mutation == "system_presence": (volume.mount / ".fseventsd").mkdir(mode=0o700)
        else: (volume.mount / "main" / "late.foreign").write_bytes(b"foreign")
        changed.append(mutation)
    h.reader_event = reader_event
    with pytest.raises((proof.SupervisionRefusal, proof.native.IsolatedVolumeRefusal, proof.old.NativeProofRefusal)):
        proof.coordinate_registered(HEAD, REMOTE)
    assert changed == [mutation] and proof._CLOSED == {} and h.kernel_calls.count("start") == 1


@pytest.mark.parametrize("fault", ["empty", "malformed", "timeout"])
def test_start_attempt_without_authenticated_pid_retains_original_root_contexts(coordinator, monkeypatch, fault):
    h = coordinator; h.start_failure = fault; retained = []
    class StopTestHold(BaseException): pass
    def hold(state):
        retained.append(state); proof._HELD.append(state)
        raise StopTestHold()
    monkeypatch.setattr(proof, "_hold", hold)
    with pytest.raises((proof.SupervisionRefusal, TimeoutError)) as caught:
        proof.coordinate_registered(HEAD, REMOTE)
    assert len(retained) == 1
    state = retained[0]
    assert state["failure"] is caught.value and state["start_attempted"] is True
    assert state["start_PID_validated"] is False and state["kernel"] is None
    assert state["code"].fds and not state["config_directory"].closed
    assert state["config"].directory is state["config_directory"]
    assert os.fstat(state["master"]).st_ino > 0 and os.fstat(state["slave"]).st_ino > 0
    assert h.kernel_calls.count("start") == 1 and h.processes == [] and h.reader_count == 0
    assert proof._PRODUCERS == {} and proof._CLOSED == {}
    # Test-only closure of the exact retained original PTY endpoints.
    os.close(state["master"]); os.close(state["slave"])
    state["master"] = state["slave"] = None


def test_root_kernel_json_copy_is_not_an_original_query_record(coordinator):
    result = proof.coordinate_registered(HEAD, REMOTE)
    receipt = proof._ROOT_RECEIPTS[result._anchor[2]]
    original = receipt[2][0]
    assert proof._kernel_origin(original) is receipt[2]
    with pytest.raises(proof.SupervisionRefusal, match="supervision_factory"):
        proof._kernel_origin(json.loads(canonical_json(original)))


@pytest.mark.parametrize("change", ["parsed", "argv", "returncode", "raw", "reader_lineage", "code_manifest", "load_rows"])
def test_closed_summary_rechecks_original_kernel_and_context_anchors(coordinator, change):
    result = proof.coordinate_registered(HEAD, REMOTE)
    receipt = proof._ROOT_RECEIPTS[result._anchor[2]]; kernel = receipt[2]
    reader, code, config, load = receipt[3]
    if change == "parsed": kernel[0]["exit"] = False
    elif change == "argv": kernel[1].args.append("--unregistered")
    elif change == "returncode": kernel[1].returncode = 2
    elif change == "raw": kernel[1].stdout += b"\nUNREGISTERED"
    elif change == "reader_lineage": reader.head = "d" * 40
    elif change == "code_manifest": code.manifest[next(iter(code.manifest))] = "d" * 64
    else: load.rows = []
    with pytest.raises(proof.SupervisionRefusal): result.public_summary()


def test_fixed_failure_summary_never_formats_arbitrary_error_text():
    class HostileError(ValueError):
        def __str__(self): raise AssertionError("exception formatting forbidden")
    public = proof.failure_summary(HostileError("PRIVATE_SECRET_PATH"))
    assert "PRIVATE_SECRET_PATH" not in canonical_json(public)
    assert public["contract_code"] is None


def _only_ctime_changed(info):
    value = {name: getattr(info, name) for name in dir(info) if name.startswith("st_")}
    value["st_ctime_ns"] += 1
    return SimpleNamespace(**value)


@pytest.mark.parametrize("relation", ["main_fd_original_seal", "main_named_original_seal"])
def test_exact_original_main_comparison_names_only_the_failed_relation(genuine_domain, monkeypatch, relation):
    # Native APFS/device facts remain an explicitly fabricated boundary. The
    # actual new DomainVolume.check and unchanged old._same execute against
    # real temporary directory/backing/main originals.
    h = genuine_domain; volume = h.create_domain()
    if relation == "main_fd_original_seal":
        volume.main_seal = (*volume.main_seal[:-1], volume.main_seal[-1] - 1)
    else:
        actual = Path.lstat
        main = volume.mount / "main"
        monkeypatch.setattr(Path, "lstat", lambda path: _only_ctime_changed(actual(path))
            if path == main else actual(path))
    with pytest.raises(proof.old.NativeProofRefusal, match="native_proof_stamp") as caught:
        volume.check()
    public = proof.failure_summary(caught.value)
    assert public["comparison_relation"] == relation
    assert public["mismatching_fields"] == ["ctime_ns"]
    assert str(volume.mount) not in canonical_json(public)
    assert proof._PRODUCERS == proof._CLOSED == {}


@pytest.mark.parametrize("relation", ["main_fd_original_seal", "main_named_original_seal", "stdout_fd_named_pair"])
def test_outside_helper_call_cannot_claim_a_production_comparison_relation(relation):
    original = tuple(range(9))
    with pytest.raises(proof.old.NativeProofRefusal) as caught:
        proof._compared_stamp((*original[:-1], 999), original, relation)
    public = proof.failure_summary(caught.value)
    assert public["comparison_relation"] is None
    assert proof._comparison(caught.value) is None


@pytest.mark.parametrize("mutation", ["extra", "wrong_nonce", "wrong_pid", "bool_pid", "wrong_authority", "bad_marker", "negative", "trailing", "duplicate"])
def test_observation_wire_is_strict_and_cannot_attest_kernel(mutation):
    observer = {"nonce": "a" * 32}; digest = "b" * 64; pid = 123
    payload = {"schema": "si-native-supervision-observation-v1", "nonce": observer["nonce"], "spec_sha256": digest,
        "pid": pid, "status": "producer_complete_provisional", "marker": {"sha256": "c" * 64, "stamp": [1] * 9},
        "failure": None, "authority_sha256": hash_payload(proof.authority())}
    if mutation == "extra": payload["kernel_exit"] = 0
    elif mutation == "wrong_nonce": payload["nonce"] = "d" * 32
    elif mutation == "wrong_pid": payload["pid"] += 1
    elif mutation == "bool_pid": payload["pid"] = True
    elif mutation == "wrong_authority": payload["authority_sha256"] = "d" * 64
    elif mutation == "bad_marker": payload["marker"]["stamp"][0] = True
    elif mutation == "negative": payload["status"] = "refused"
    raw = canonical_json(payload).encode() + b"\n"
    if mutation == "trailing": raw += b"unverified"
    elif mutation == "duplicate": raw = raw.replace(b'"pid":123', b'"pid":123,"pid":123')
    with pytest.raises((proof.SupervisionRefusal, json.JSONDecodeError)):
        proof._filtered_observation(raw, observer, digest, pid)



def test_local_profile_legacy_payload_and_plist_match_trusted_07ca_vector():
    # Expected bytes were independently compared with Git07CA's e477 SDK,
    # executing only pure serializers; no TTY, source, job or native operation.
    observer = {"nonce": "c" * 32, "terminal": [1, 2, 3, 4, 5, 6], "slave_path": "/dev/ttys999"}
    manifest = {name: "d" * 64 for name in proof.CODE_FILES}
    raw = canonical_json(proof._payload(HEAD, REMOTE, manifest, observer)).encode()
    assert len(raw) == 1514 and hash_bytes(raw) == "799c7d8a13562730046e0e9637d82538156847b62a85ace30df8109a85d7880c"
    job = plistlib.dumps(proof.build_launchd_plist(HEAD, REMOTE, hash_bytes(raw), observer), sort_keys=True)
    assert len(job) == 3325 and hash_bytes(job) == "b816cec206422477a85aad2490b5383cb417fda3257c656ad3f7943ffd42e7ae"
    assert "storage_profile" not in json.loads(raw)


def test_local_profile_preserves_exact_legacy_hashes_and_fixed_local_contract():
    assert proof.POLICY_SHA256 == hash_payload(proof.policy()) == "848ceb48bc42aa02a4974d95da2ba113c172a26aed31d5d0827a4a8fa62c3a94"
    assert hash_bytes(proof._wrapper_body().encode()) == "8ef2cb1f267ce3682b591daa005cb73a9fbee0177024beb8ab9d3e91607b390b"
    assert hash_bytes(proof._wrapper().encode()) == "fee43fc39c8df2b96b751c81f2972f156f1fd4e0257bfdbc4cda237a0c99c024"
    root, parent = proof.ROOT, proof.PARENT
    local = proof.policy(proof.LOCAL_NATIVE_V1)
    assert local["storage_profile"] == "local-native-v1"
    assert local["base"] == "/Users/sheltonchen/Library/Application Support/CodexShortInterestCustody"
    assert local["run"] == str(proof.LOCAL_BASE / "native-supervision-20261103-v1")
    assert local["bootstrap"] == str(proof.LOCAL_RUN / "bootstrap")
    assert local["domain"] == str(proof.LOCAL_RUN / "domain")
    assert all("Documents" not in Path(local[key]).parts for key in ("base", "run", "bootstrap", "domain"))
    assert local["maximum_seconds"] == proof.MAXIMUM_SECONDS == 300
    assert local["authority"] == proof.authority()
    assert all(local["authority"][key] is False for key in
        ("source_admitted", "source_dispatch_authority", "budget_release_authority", "ready_for_backtest", "QC_or_Safari"))
    assert proof._bootstrap_path(proof.LEGACY_V4) == root / parent / proof.BOOTSTRAP
    assert proof._domain_path(proof.LEGACY_V4) == root / parent / proof.DOMAIN
    assert (proof.ROOT, proof.PARENT) == (root, parent)


@pytest.mark.parametrize("fake", [None, "local-native-v1", {}, SimpleNamespace(profile="local-native-v1")])
def test_local_profile_rejects_unissued_profile_before_io(fake, monkeypatch):
    calls = []
    monkeypatch.setattr(proof, "_require_immutable_platform", lambda: calls.append("platform"))
    with pytest.raises(proof.SupervisionRefusal): proof.policy(fake)
    with pytest.raises(proof.SupervisionRefusal): proof.registered(fake)
    with pytest.raises(proof.SupervisionRefusal): proof._Clock(profile=fake)
    with pytest.raises(proof.SupervisionRefusal): proof._Directory("container", create=True, profile=fake)
    assert calls == []


def test_local_profile_sealed_identity_and_external_rebind_do_not_crosscast():
    with pytest.raises(proof.SupervisionRefusal): proof._StorageProfile()
    forged = object.__new__(proof._StorageProfile)
    with pytest.raises(proof.SupervisionRefusal): proof.policy(forged)
    with pytest.raises((AttributeError, TypeError)): proof.LOCAL_NATIVE_V1.path = Path("/private/fabricated")
    value = SimpleNamespace(storage_profile=proof.LEGACY_V4)
    proof._bind_profile(value, proof.LOCAL_NATIVE_V1)
    value.storage_profile = proof.LEGACY_V4
    assert proof._profile_of(value) is proof.LOCAL_NATIVE_V1
    proof._bind_profile(value, proof.LOCAL_NATIVE_V1)
    with pytest.raises(proof.SupervisionRefusal): proof._bind_profile(value, proof.LEGACY_V4)
    with pytest.raises(proof.SupervisionRefusal): proof._same_profile(proof.LEGACY_V4, value)
    assert proof._profile_of(value) is proof.LOCAL_NATIVE_V1


def test_local_profile_clock_keeps_original_global_300_second_boundary(monkeypatch):
    now = [100.0]
    monkeypatch.setattr(proof.time, "monotonic", lambda: now[0])
    clock = proof._Clock(profile=proof.LOCAL_NATIVE_V1)
    assert proof._profile_of(clock) is proof.LOCAL_NATIVE_V1
    now[0] = 400.0
    assert clock.check() == 0
    now[0] = 400.001
    with pytest.raises(proof.SupervisionRefusal, match="native_proof_deadline"): clock.check()
    assert proof._profile_of(clock) is proof.LOCAL_NATIVE_V1


@pytest.mark.parametrize("field", ["LOCAL_BASE", "LOCAL_RUN", "LOCAL_LABEL"])
def test_local_profile_registration_binds_exact_fixed_storage_before_platform(field, monkeypatch):
    calls = []
    monkeypatch.setattr(proof, "_require_immutable_platform", lambda: calls.append("platform"))
    proof.registered(proof.LOCAL_NATIVE_V1)
    assert calls == ["platform"]
    calls.clear()
    value = "fabricated.other.label" if field == "LOCAL_LABEL" else Path("/private/fabricated-other-profile")
    monkeypatch.setattr(proof, field, value)
    with pytest.raises(proof.SupervisionRefusal, match="supervision_unregistered"):
        proof.registered(proof.LOCAL_NATIVE_V1)
    assert calls == []


def test_local_profile_wrapper_plist_and_prepared_keys_are_disjoint(fabricated):
    h = fabricated; digest = "d" * 64; local = proof.LOCAL_NATIVE_V1; legacy = proof.LEGACY_V4
    root, parent = proof.ROOT, proof.PARENT
    value = proof.build_launchd_plist(HEAD, REMOTE, digest, h.observer, profile=local)
    assert value["Label"] == proof.LOCAL_LABEL != proof.LABEL
    assert value["WorkingDirectory"] == str(root)
    assert value["ProgramArguments"][3] == proof._wrapper(local)
    assert value["ProgramArguments"][4] == "run-local-proof"
    assert "run-local-proof" in proof._wrapper_body(local)
    assert "run-local-proof" not in proof._wrapper_body()
    assert value["RunAtLoad"] is value["KeepAlive"] is False
    a = proof._prepared_key(HEAD, REMOTE, digest, h.observer, legacy)
    b = proof._prepared_key(HEAD, REMOTE, digest, h.observer, local)
    assert a == (HEAD, REMOTE, digest, h.observer["nonce"])
    assert b == (*a, "local-native-v1", proof.LOCAL_POLICY_SHA256) and a != b
    proof._PREPARED[a] = ()
    with pytest.raises(proof.SupervisionRefusal, match="supervision_original"):
        proof._LoadTransaction(HEAD, REMOTE, digest, h.observer, profile=local)
    assert (proof.ROOT, proof.PARENT) == (root, parent)


def _local_profile_kernel_raw(profile, *, started=True, exit_code=0):
    return ("\n".join([proof._target(profile) + " = {",
        "\tpath = " + str(proof._bootstrap_path(profile) / "job.plist"), "\tstate = not running",
        "\truns = " + str(int(started)), "\tactive count = 0",
        "\tlast exit code = " + (str(exit_code) if started else "(never exited)"), "}"]) + "\n").encode()


@pytest.mark.parametrize("profile", [proof.LEGACY_V4, proof.LOCAL_NATIVE_V1])
def test_local_profile_kernel_service_targets_and_original_query_cannot_crosscast(profile, monkeypatch):
    other = proof.LOCAL_NATIVE_V1 if profile is proof.LEGACY_V4 else proof.LEGACY_V4
    target = proof._target(profile)
    assert proof._service_arguments("query", profile=profile) == [proof.LAUNCHCTL, "print", target]
    assert proof._service_arguments("load", profile=profile) == [proof.LAUNCHCTL, "bootstrap", "gui/" + str(os.getuid()),
        str(proof._bootstrap_path(profile) / "job.plist")]
    assert proof._service_arguments("start", profile=profile) == [proof.LAUNCHCTL, "kickstart", "-p", target]
    raw = _local_profile_kernel_raw(profile)
    assert proof._kernel_metadata(raw, profile=profile)["exit"] == 0
    with pytest.raises(proof.SupervisionRefusal, match="supervision_kernel"): proof._kernel_metadata(raw, profile=other)
    monkeypatch.setattr(proof, "_guard", lambda head, remote: None)
    def launch(role, **kwargs):
        assert kwargs.get("profile", proof.LEGACY_V4) is profile
        return subprocess.CompletedProcess(proof._service_arguments(role, profile=profile), 0, raw, b"")
    monkeypatch.setattr(proof, "_launch_service", launch)
    issued = proof._query_service(HEAD, REMOTE, profile=profile)
    assert proof._profile_of(issued) is profile and proof._kernel_origin(issued)[0] is issued
    with pytest.raises(proof.SupervisionRefusal): proof._same_profile(other, issued)
    copy = dict(issued)
    with pytest.raises(proof.SupervisionRefusal): proof._kernel_origin(copy)


@pytest.fixture
def local_profile_domain(genuine_domain, monkeypatch):
    """The genuine local path/domain lifecycle, with explicit temporary/native facts.

    Actual file creation, original seals, nofollow descriptors, bootstrap,
    producer and collector code execute. Ancestor protection, directory link
    counts and mounted-device/APFS facts are projected only for this fixture;
    no actual configured local base, image, flags, service or source is touched.
    """
    h = genuine_domain
    base = h.root / "fabricated-owner" / "Library" / "Application Support" / "CodexShortInterestCustody"
    base.mkdir(parents=True, mode=0o700)
    base.parent.chmod(0o700)
    (base / "local-metadata-20261103-v1").mkdir(mode=0o700)
    run = base / "native-supervision-20261103-v1"
    monkeypatch.setattr(proof, "LOCAL_BASE", base); monkeypatch.setattr(proof, "LOCAL_RUN", run)
    monkeypatch.setattr(proof, "LOCAL_POLICY_SHA256", hash_payload(proof.policy(proof.LOCAL_NATIVE_V1)))
    h.local_base, h.local_run = base, run
    h.domain_path = run / "domain"; h.mount_path = h.domain_path / "mount"; h.image_path = h.domain_path / "backing.sparseimage"
    original_local_dir, original_statfs = proof._local_dir, proof._native_statfs
    def local_dir(info, private=False):
        if private: return original_local_dir(info, True)
        fields = {name: getattr(info, name) for name in dir(info) if name.startswith("st_")}
        fields.update(st_mode=stat.S_IFDIR | 0o700, st_uid=os.getuid())
        return original_local_dir(SimpleNamespace(**fields), False)
    monkeypatch.setattr(proof, "_local_dir", local_dir)
    def statfs(fd):
        value = original_statfs(fd)
        return value if value["fstype"] == "apfs" else {**value, "fstype": "apfs"}
    monkeypatch.setattr(proof, "_native_statfs", statfs)
    h.prepare_local = lambda: proof.prepare_bootstrap(HEAD, REMOTE, h.observer, profile=proof.LOCAL_NATIVE_V1)["spec_sha256"]
    h.produce_local = lambda digest: proof.run_registered(HEAD, REMOTE, digest, h.observer, profile=proof.LOCAL_NATIVE_V1)
    return h


def test_local_profile_bootstrap_original_controls_and_crosscast_refusal(local_profile_domain):
    h = local_profile_domain; clock = proof._Clock(profile=proof.LOCAL_NATIVE_V1)
    root, parent = proof.ROOT, proof.PARENT
    digest = h.prepare_local()
    spec = json.loads((h.local_run / "bootstrap" / "launch.spec.json").read_bytes())
    assert spec["storage_profile"] == "local-native-v1" and spec["policy_sha256"] == proof.LOCAL_POLICY_SHA256
    assert set(proof._PREPARED) == {proof._prepared_key(HEAD, REMOTE, digest, h.observer, proof.LOCAL_NATIVE_V1)}
    code = proof._Code7(HEAD, REMOTE, clock)
    directory = config = None
    try:
        directory, config = proof._read_config(HEAD, REMOTE, digest, h.observer, code.manifest, profile=proof.LOCAL_NATIVE_V1)
        proof._same_profile(proof.LOCAL_NATIVE_V1, clock, code, directory, config)
        # The same exact local bytes copied only into a new fabricated legacy
        # directory remain the wrong profile; absence alone is not this proof.
        legacy = proof._Directory(proof.BOOTSTRAP, create=True)
        try:
            for name in proof._Inputs.ROLES:
                proof._config_write(legacy, name, (h.local_run / "bootstrap" / name).read_bytes())
        finally: legacy.close()
        with pytest.raises(proof.SupervisionRefusal, match="supervision_code"):
            proof._read_config(HEAD, REMOTE, digest, h.observer, code.manifest)
        assert (proof.ROOT, proof.PARENT) == (root, parent)
    finally:
        if config is not None: config.close()
        if directory is not None: directory.close()
        code.close()


def test_local_profile_genuine_fabricated_producer_tags_every_original_positive_control(local_profile_domain):
    h = local_profile_domain
    digest = h.prepare_local(); result = h.produce_local(digest)
    public = result.public_summary()
    assert public["actual_child_exit"] == 0 and public["kernel_exit_attested"] is False
    assert proof._profile_of(result) is proof.LOCAL_NATIVE_V1
    volume = h.volumes[-1]
    assert volume.path == h.local_run / "domain"
    for name in ("run.started.json", "child.exit.provisional.json", proof.INVENTORY_ROLE, proof.MARKER_ROLE):
        control = json.loads((volume.mount / "proof" / name).read_bytes())
        assert control["storage_profile"] == "local-native-v1" and control["policy_sha256"] == proof.LOCAL_POLICY_SHA256
        assert control["authority"] == proof.authority()
    assert len(h.processes[0].waits) == 1 and h.processes[0].waits[0] > 0
    assert not (h.root / proof.PARENT / proof.DOMAIN).exists()


def test_local_profile_full_fabricated_coordinator_preserves_genuine_reader_and_closure(local_profile_domain, monkeypatch):
    h = local_profile_domain; loaded = started = False; local = proof.LOCAL_NATIVE_V1; kernel_calls = []
    writer = [None]
    def launch(role, *, profile=proof.LEGACY_V4):
        nonlocal loaded, started
        assert profile is local; kernel_calls.append(role)
        if role == "query":
            return subprocess.CompletedProcess(proof._service_arguments(role, profile=local), 0 if loaded else 113,
                _local_profile_kernel_raw(local, started=started) if loaded else b"", b"")
        if role == "load":
            assert not loaded; loaded = True
            return subprocess.CompletedProcess(proof._service_arguments(role, profile=local), 0, b"", b"")
        assert role == "start" and loaded and not started; started = True
        spec_raw = (h.local_run / "bootstrap" / "launch.spec.json").read_bytes()
        spec = json.loads(spec_raw); digest = hash_bytes(spec_raw)
        writer[0] = os.open(spec["observer"]["slave_path"], os.O_RDWR | os.O_NOFOLLOW | getattr(os, "O_NOCTTY", 0))
        result = proof.run_registered(HEAD, REMOTE, digest, spec["observer"], profile=local)
        monkeypatch.setattr(proof, "_observer_fd", lambda: writer[0])
        observer = proof._Observer(spec["observer"], digest)
        proof._bind_profile(observer, local)  # Exact local CLI performs this binding.
        observer.emit(result=result)
        return subprocess.CompletedProcess(proof._service_arguments(role, profile=local), 0, str(os.getpid()).encode() + b"\n", b"")
    monkeypatch.setattr(proof, "_launch_service", launch)
    try:
        result = proof.coordinate_registered(HEAD, REMOTE, profile=local)
        public = result.public_summary()
        assert public["storage_profile"] == "local-native-v1" and public["policy_sha256"] == proof.LOCAL_POLICY_SHA256
        assert public["actual_kernel_exit"] == public["actual_child_exit"] == 0
        assert public["durable_Main_receipt"] is False and public["sourceAUTH_blocked"] is True
        assert public["authority"] == proof.authority()
        assert kernel_calls.count("start") == kernel_calls.count("load") == 1
        receipt = proof._ROOT_RECEIPTS[result._anchor[2]]
        reader, code, config, load = receipt[3]
        assert type(reader) is proof._OriginalRead and all(not item.fds for item in (reader, code, load))
        proof._same_profile(local, result, reader, code, config, load)
        assert not (h.root / proof.PARENT / proof.BOOTSTRAP).exists()
    finally:
        if writer[0] is not None: os.close(writer[0])



@pytest.mark.parametrize("command", ["prepare-local-proof", "run-local-proof", "coordinate-local-proof"])
def test_local_profile_cli_routes_only_the_exact_sealed_profile(command, fabricated, monkeypatch, capsys):
    h = fabricated; calls = []; digest = "d" * 64
    class Observation:
        def __init__(self, config, value):
            assert config == h.observer and value == digest
            self.config = config
        def emit(self, result=None, error=None):
            calls.append(("emit", proof._profile_of(self), result, error))
    monkeypatch.setattr(proof, "_Observer", Observation)
    def prepare(head, remote, observer, *, profile):
        calls.append(("prepare", profile)); return {"status": "fabricated_only"}
    def run(head, remote, value, observer, *, profile):
        calls.append(("run", profile)); return "fabricated_only"
    def coordinate(head, remote, *, profile):
        calls.append(("coordinate", profile)); return SimpleNamespace(public_summary=lambda: {"status": "fabricated_only"})
    monkeypatch.setattr(proof, "prepare_bootstrap", prepare)
    monkeypatch.setattr(proof, "run_registered", run)
    monkeypatch.setattr(proof, "coordinate_registered", coordinate)
    assert proof.main([command, "--head", HEAD, "--remote", REMOTE, "--spec-sha256", digest,
        "--observer", canonical_json(h.observer)]) == 0
    assert calls and all(row[1] is proof.LOCAL_NATIVE_V1 for row in calls)
    capsys.readouterr()


def test_local_profile_prepare_preserves_and_never_opens_spent_metadata_sibling(local_profile_domain, monkeypatch):
    h = local_profile_domain; old = h.local_base / "local-metadata-20261103-v1"
    sentinel = old / "FABRICATED_old_spent_control"
    sentinel.write_bytes(b"FABRICATED old spent metadata; never adopt or mutate\n")
    sentinel.chmod(0o600)
    before = sentinel.read_bytes(), proof._stamp(sentinel.lstat())
    real_open = os.open; openings = []
    def open_file(path, flags, mode=0o777, *, dir_fd=None):
        if not isinstance(path, int):
            value = Path(path)
            assert old not in (value, *value.parents) and value.name != old.name
        openings.append(path)
        return real_open(path, flags, mode, dir_fd=dir_fd)
    monkeypatch.setattr(os, "open", open_file)
    h.prepare_local()
    assert openings and (sentinel.read_bytes(), proof._stamp(sentinel.lstat())) == before



@pytest.mark.parametrize("case", ["nonzero", "partial_tail"])
def test_local_profile_original_collector_wait_before_failure_closes_only_negative(local_profile_domain, monkeypatch, case):
    h = local_profile_domain; _collection_fault(h, monkeypatch, case)
    held = _bounded_test_hold(monkeypatch)
    with pytest.raises(proof.worker.ProcessSupervisorRefusal) as caught:
        h.produce_local(h.prepare_local())
    assert held == [] and proof._HELD == []
    assert len(proof._CAPTURED) == len(proof._NEGATIVE_CLOSURES) == 1
    state = proof._CAPTURED[0]; child = h.processes[0]
    assert state["failure"] is caught.value and state["preservation_error"] is None
    assert state["frame"].f_code is proof._COLLECT_CODE and state["frame"].f_globals is proof.worker.__dict__
    wait = proof.worker._WAITS[child]
    assert state["wait"] is wait and wait[0] is state["origin"] is proof.worker._CHILDREN[child]
    assert child not in proof._NEGATIVE_WAITS and len(child.waits) == 1
    proof._same_profile(proof.LOCAL_NATIVE_V1, state, child, state["origin"], wait)
    path = h.volumes[0].output.path
    buffers = json.loads((path / "child.failure.buffers.private.json").read_bytes())
    assert buffers["private_bytes_hex"] == {name: raw.hex() for name, raw in state["buffers"].items()}
    assert (path / "child.remaining.pipe.private.bin").read_bytes() == state["tail"]
    assert (path / "child.partial.stdout.private.bin").read_bytes() == state["partial_log"] == (path / "stdout.jsonl").read_bytes()
    closed = json.loads((path / "child.negative.closed.json").read_bytes())
    assert closed["status"] == "all_original_collection_bytes_preserved_negative_only"
    assert closed["actual_child_exit"] == h.status and closed["collector_returned"] is False and closed["pipe_EOF"] is True
    assert (path / "run.refused.json").is_file() and child.stdout.closed
    assert not any((path / role).exists() for role in (proof.MARKER_ROLE, proof.INVENTORY_ROLE, "child.exit.provisional.json"))
    assert proof._PRODUCERS == proof._CLOSED == proof._ROOT_RECEIPTS == {}
    creation = proof._CREATION_STATES[h.volumes[0]]
    assert creation["carrier"].closed and (h.volumes[0].mount / proof.CREATION_MANIFEST_ROLE).is_file()


@pytest.fixture
def main_profile_domain(local_profile_domain, monkeypatch):
    """Main's third profile with genuine SDK objects; native facts stay fake."""
    h = local_profile_domain
    h.local_run.mkdir(mode=0o700)  # Named preserved, already spent native-only antecedent.
    run = h.local_base / "native-supervision-main-20261103-v1"
    monkeypatch.setattr(proof, "MAIN_RUN", run)
    module = h.root / proof.MAIN_DRIVER
    module.write_bytes(b"# EXPLICIT FABRICATED MAIN CONTROLLER CODE\n")
    def git(arguments):
        assert len(arguments) == 2 and arguments[0] == "show"
        head, separator, name = arguments[1].partition(":")
        assert separator and head == HEAD and name in proof._code_files(proof.LOCAL_MAIN_V1)
        return (h.root / name).read_bytes()
    monkeypatch.setattr(proof, "_git", git)
    monkeypatch.setattr(proof, "MAIN_POLICY_SHA256", hash_payload(proof.policy(proof.LOCAL_MAIN_V1)))
    h.main_run = run
    h.domain_path = run / "domain"; h.mount_path = h.domain_path / "mount"; h.image_path = h.domain_path / "backing.sparseimage"
    h.prepare_main = lambda: proof.prepare_bootstrap(HEAD, REMOTE, h.observer, profile=proof.LOCAL_MAIN_V1)["spec_sha256"]
    h.produce_main = lambda digest: proof.run_registered(HEAD, REMOTE, digest, h.observer, profile=proof.LOCAL_MAIN_V1)
    h.main_after_produce = None
    return h


def _main_profile_coordinator(h, monkeypatch, main):
    h.main_loaded = h.main_started = False; h.main_writer = None
    def launch(role, *, profile=proof.LEGACY_V4):
        assert profile is main
        if role == "query":
            return subprocess.CompletedProcess(proof._service_arguments(role, profile=main),
                0 if h.main_loaded else 113,
                _local_profile_kernel_raw(main, started=h.main_started) if h.main_loaded else b"", b"")
        if role == "load":
            assert not h.main_loaded; h.main_loaded = True
            return subprocess.CompletedProcess(proof._service_arguments(role, profile=main), 0, b"", b"")
        assert role == "start" and h.main_loaded and not h.main_started; h.main_started = True
        spec_raw = (h.main_run / "bootstrap" / "launch.spec.json").read_bytes()
        spec = json.loads(spec_raw); digest = hash_bytes(spec_raw)
        h.main_writer = os.open(spec["observer"]["slave_path"], os.O_RDWR | os.O_NOFOLLOW | getattr(os, "O_NOCTTY", 0))
        result = proof.run_registered(HEAD, REMOTE, digest, spec["observer"], profile=main)
        if h.main_after_produce is not None: h.main_after_produce(result)
        monkeypatch.setattr(proof, "_observer_fd", lambda: h.main_writer)
        endpoint = proof._Observer(spec["observer"], digest); proof._bind_profile(endpoint, main); endpoint.emit(result=result)
        return subprocess.CompletedProcess(proof._service_arguments(role, profile=main), 0,
            str(os.getpid()).encode() + b"\n", b"")
    monkeypatch.setattr(proof, "_launch_service", launch)
    h.coordinate_main = lambda: proof.coordinate_registered(HEAD, REMOTE, profile=main)
    try: yield h
    finally:
        if h.main_writer is not None: os.close(h.main_writer)


@pytest.fixture
def main_profile_coordinator(main_profile_domain, monkeypatch):
    yield from _main_profile_coordinator(main_profile_domain, monkeypatch, proof.LOCAL_MAIN_V1)


@pytest.fixture
def current_main_domain(main_profile_domain, monkeypatch):
    """Independent ABSENT temporary base; original creator/reader logic, fake APFS."""
    h = main_profile_domain
    base = h.local_base.parent / "CodexShortInterestCustodyEpoch20261107V2"
    run = base / "native-supervision-main-20261107-v2"
    monkeypatch.setattr(proof, "CURRENT_MAIN_BASE", base)
    monkeypatch.setattr(proof, "CURRENT_MAIN_RUN", run)
    monkeypatch.setattr(proof, "CURRENT_MAIN_POLICY_SHA256", hash_payload(proof.policy(proof.LOCAL_MAIN_CURRENT_V2)))
    h.current_base, h.main_run = base, run
    h.domain_path = run / "domain"; h.mount_path = h.domain_path / "mount"; h.image_path = h.domain_path / "backing.sparseimage"
    h.prepare_main = lambda: proof.prepare_bootstrap(HEAD, REMOTE, h.observer, profile=proof.LOCAL_MAIN_CURRENT_V2)["spec_sha256"]
    h.produce_main = lambda digest: proof.run_registered(HEAD, REMOTE, digest, h.observer, profile=proof.LOCAL_MAIN_CURRENT_V2)
    return h


@pytest.fixture
def current_main_coordinator(current_main_domain, monkeypatch):
    yield from _main_profile_coordinator(current_main_domain, monkeypatch, proof.LOCAL_MAIN_CURRENT_V2)


def test_main_profile_fixed_third_profile_keeps_old_contracts_and_eight_code_files():
    assert proof._profile_id(proof.LOCAL_MAIN_V1) == "local-main-v1"
    value = proof.policy(proof.LOCAL_MAIN_V1)
    assert value["schema"] == "si-native-supervision-Main-policy-v1"
    assert value["run"] == str(proof.LOCAL_BASE / "native-supervision-main-20261103-v1")
    assert value["host_directories"] == ["root-export", "main-receipt"]
    assert value["projection_bytes"] == 4096 and value["maximum_seconds"] == 300
    assert proof._code_files(proof.LOCAL_MAIN_V1) == (*proof.CODE_FILES, "scripts/short_interest_native_main_receipt.py")
    assert proof._code_files(proof.LEGACY_V4) == proof._code_files(proof.LOCAL_NATIVE_V1) == proof.CODE_FILES
    assert len(proof.CODE_FILES) == 7 and len(value["code_files"]) == 8
    assert hash_payload(proof.policy()) == proof.POLICY_SHA256 == "848ceb48bc42aa02a4974d95da2ba113c172a26aed31d5d0827a4a8fa62c3a94"
    assert hash_payload(proof.policy(proof.LOCAL_NATIVE_V1)) == proof.LOCAL_POLICY_SHA256 == "3451e95b0073165067b95b2c98eaada1b82cda035bc22c966a317ec57ce98e5f"
    assert hash_payload(value) == proof.MAIN_POLICY_SHA256
    assert value["authority"] == proof.authority()
    assert "Documents" not in Path(value["run"]).parts


def test_main_profile_bootstrap_precreates_empty_host_originals_before_load(main_profile_domain):
    h = main_profile_domain; digest = h.prepare_main()
    key = proof._prepared_key(HEAD, REMOTE, digest, h.observer, proof.LOCAL_MAIN_V1)
    hosts = proof._MAIN_HOST_ORIGINS[key]
    assert hosts[0] is proof.LOCAL_MAIN_V1 and [name for name, pin in hosts[1]] == ["root-export", "main-receipt"]
    for name, original in hosts[1]:
        assert not os.listdir(h.main_run / name)
        assert proof._stamp((h.main_run / name).lstat()) == original
        assert len(original) == 9 and original[4] == 0o700
    job = plistlib.loads((h.main_run / "bootstrap" / "job.plist").read_bytes())
    assert job["Label"] == proof.MAIN_LABEL and job["ProgramArguments"][4] == "run-main-proof"
    assert job["WorkingDirectory"] == str(h.root)
    code = proof._Code7(HEAD, REMOTE, proof._Clock(profile=proof.LOCAL_MAIN_V1))
    try: assert len(code.manifest) == 8
    finally: code.close()


def test_main_profile_genuine_publisher_exports_original_flags_in_wire_and_inventory(main_profile_domain):
    h = main_profile_domain
    result = h.produce_main(h.prepare_main()); volume = h.volumes[-1]
    marker = result.public_summary()["marker"]
    assert set(marker) == {"sha256", "stamp", "original_flags"} and marker["original_flags"] == 2
    controls = volume.output.originals
    inventory = json.loads(controls[proof.INVENTORY_ROLE][3])
    assert len(inventory["code_manifest"]) == 8
    for row in inventory["controls"]:
        assert row["original_flags"] == proof._creator(volume.output.creators[row["name"]])["frozen_flags"] == 2
    body = json.loads(controls[proof.MARKER_ROLE][3])
    assert body["inventory_original_flags"] == proof._creator(volume.output.creators[proof.INVENTORY_ROLE])["frozen_flags"] == 2


def test_main_profile_full_genuine_coordinator_projects_live_originals_and_same_clock(main_profile_coordinator):
    h = main_profile_coordinator; closed = h.coordinate_main()
    result = proof.project_root_closure(closed)
    raw = result.canonical_bytes(); value = json.loads(raw)
    assert raw == canonical_json(value).encode() and 0 < len(raw) <= 4096
    assert value["schema"] == "si-native-root-closure-projection-v1" and value["storage_profile"] == "local-main-v1"
    assert value["actual_kernel_exit"] == value["actual_child_exit"] == 0
    assert value["authority"] == proof.authority() and value["authority"]["durable_Main_receipt"] is False
    receipt = proof._ROOT_RECEIPTS[closed._anchor[2]]
    reader, code, config, load = receipt[3]
    assert type(reader) is proof._OriginalRead and len(code.manifest) == 8
    for role, name in ((proof.MARKER_ROLE, "marker"), (proof.INVENTORY_ROLE, "inventory")):
        row = next(row for row in reader.files if row[0] == role)
        assert value[name]["native_full9"] == list(row[2])
        assert value[name]["sha256"] == hash_bytes(row[3]) and value[name]["original_flags"] == 2
    assert value["code_manifest_sha256"] == hash_payload(code.manifest)
    assert value["native_inventory_sha256"] == hash_payload(reader.native)
    assert value["config_identity7_sha256"] == proof.config_identity7_sha256(config)
    assert value["load_window9_sha256"] == proof._load_window9_sha256(load)
    assert value["root_context_snapshot_sha256"] == hash_bytes(receipt[4].encode())
    assert proof._ROOT_CLOSURE_CLOCKS[closed._anchor[2]][1] is result._anchor[4][1]
    assert 0 < result.remaining_seconds() <= 300
    assert not os.listdir(h.mount_path / "main")
    with pytest.raises(proof.SupervisionRefusal): proof.project_root_closure(closed)


@pytest.mark.parametrize("value", [None, {}, {"status": "closed_source_free_native_supervision_in_memory_only"}])
def test_main_profile_projection_rejects_payloads_before_filesystem(value):
    with pytest.raises(proof.SupervisionRefusal, match="supervision_factory"): proof.project_root_closure(value)
    with pytest.raises(proof.SupervisionRefusal, match="supervision_factory"): proof.RootClosureProjection()


def test_main_profile_projection_cannot_cast_native_only_value(local_profile_domain):
    h = local_profile_domain; producer = h.produce_local(h.prepare_local())
    with pytest.raises(proof.SupervisionRefusal, match="supervision_factory"): proof.project_root_closure(producer)


def test_main_profile_projection_remaining_uses_expiring_original_clock_and_latches(main_profile_coordinator, monkeypatch):
    now = [100.0]
    monkeypatch.setattr(proof.time, "monotonic", lambda: now[0])
    closed = main_profile_coordinator.coordinate_main(); result = proof.project_root_closure(closed)
    now[0] = 399.0
    assert result.remaining_seconds() == 1
    now[0] = 400.001
    with pytest.raises(proof.SupervisionRefusal, match="native_proof_deadline"): result.canonical_bytes()
    now[0] = 101.0
    with pytest.raises(proof.SupervisionRefusal, match="supervision_factory"): result.remaining_seconds()


@pytest.mark.parametrize("mutation", ["marker", "inventory", "control"])
def test_main_profile_exact_original_flags_survive_closed_root_and_veto_late_drift(main_profile_coordinator, fabricated_kernel_file_flags, mutation):
    h = main_profile_coordinator; closed = h.coordinate_main()
    role = {"marker": proof.MARKER_ROLE, "inventory": proof.INVENTORY_ROLE, "control": "run.started.json"}[mutation]
    path = h.mount_path / "proof" / role
    fd = os.open(path, os.O_RDONLY)
    try: info = fabricated_kernel_file_flags.actual_fstat(fd)
    finally: os.close(fd)
    fabricated_kernel_file_flags.flags[info.st_dev, info.st_ino] = 66  # Keeps UF2; fabricated no stamp change.
    with pytest.raises(proof.SupervisionRefusal, match="supervision_original"): proof.project_root_closure(closed)


def test_main_profile_projection_rejects_changed_private_context_and_copied_anchor(main_profile_coordinator):
    closed = main_profile_coordinator.coordinate_main(); result = proof.project_root_closure(closed)
    copy = object.__new__(proof.RootClosureProjection); copy._anchor = result._anchor
    with pytest.raises(proof.SupervisionRefusal): copy.canonical_bytes()
    receipt = proof._ROOT_RECEIPTS[closed._anchor[2]]; reader = receipt[3][0]
    previous = reader.marker["nonce"]; reader.marker["nonce"] = "f" * 32
    with pytest.raises(proof.SupervisionRefusal): result.canonical_bytes()
    reader.marker["nonce"] = previous
    with pytest.raises(proof.SupervisionRefusal): result.canonical_bytes()


def test_main_profile_initial_host9_is_distinct_from_own_postpublication_state(main_profile_coordinator):
    h = main_profile_coordinator; closed = h.coordinate_main(); projection = proof.project_root_closure(closed)
    raw = projection.canonical_bytes(); original = json.loads(raw)["host_directory_originals"]
    # A named fabricated own publication occurs only AFTER projection issuance.
    # The descriptor module owns its separate postpublication seal and guards.
    path = h.main_run / "root-export" / "FABRICATED_own_export"
    path.write_bytes(raw); path.chmod(0o600)
    assert proof._stamp(path.parent.lstat()) != tuple(original["root-export"])
    assert projection.canonical_bytes() == raw and projection.remaining_seconds() > 0


@pytest.mark.parametrize("flags", [None, False, 0, 64, -1, 2 ** 32])
def test_main_profile_original_flags_require_exact_uint32_UF2(flags):
    with pytest.raises(proof.SupervisionRefusal, match="supervision_original"): proof._original_flags(flags)
    assert proof._original_flags(2) == 2


@pytest.mark.parametrize("mutation", ["missing", "bool", "extra", "legacy"])
def test_main_profile_wire_flags_are_explicit_original_fields_not_current_guesses(mutation):
    observer = {"nonce": "c" * 32}; digest = "d" * 64
    marker = {"sha256": "e" * 64, "stamp": [1, 2, os.getuid(), os.getgid(), 384, 1, 100, 5, 6], "original_flags": 2}
    value = {"schema": "si-native-supervision-observation-v1", "nonce": observer["nonce"], "spec_sha256": digest,
        "pid": 123, "status": "producer_complete_provisional", "marker": marker, "failure": None,
        "authority_sha256": hash_payload(proof.authority())}
    if mutation == "missing": marker.pop("original_flags")
    elif mutation == "bool": marker["original_flags"] = True
    elif mutation == "extra": marker["current_flags"] = 2
    raw = canonical_json(value).encode() + b"\n"
    with pytest.raises(proof.SupervisionRefusal):
        proof._validated_observation(raw, observer, digest, 123,
            profile=proof.LOCAL_NATIVE_V1 if mutation == "legacy" else proof.LOCAL_MAIN_V1)


@pytest.mark.parametrize("mutation", ["begin", "callable"])
def test_main_profile_projection_cannot_reset_or_replace_original_clock(main_profile_coordinator, mutation):
    closed = main_profile_coordinator.coordinate_main(); projection = proof.project_root_closure(closed)
    clock = proof._ROOT_CLOSURE_CLOCKS[closed._anchor[2]][1]
    original_begin, original_callable = clock.begin, clock.clock
    if mutation == "begin": clock.begin += 1
    else: clock.clock = lambda: original_callable()
    with pytest.raises(proof.SupervisionRefusal): projection.remaining_seconds()
    clock.begin, clock.clock = original_begin, original_callable
    with pytest.raises(proof.SupervisionRefusal): projection.remaining_seconds()


def test_main_profile_projection_rejects_nonempty_original_host_before_export(main_profile_coordinator):
    h = main_profile_coordinator; closed = h.coordinate_main()
    (h.main_run / "root-export" / "FABRICATED_unregistered").write_bytes(b"x")
    with pytest.raises(proof.SupervisionRefusal, match="supervision_original"): proof.project_root_closure(closed)


@pytest.mark.parametrize("stage", ["after_producer", "after_reader_close"])
def test_main_profile_original_flag_drift_cannot_close_the_Root_conjunction(main_profile_coordinator, fabricated_kernel_file_flags, monkeypatch, stage):
    h = main_profile_coordinator
    def change():
        path = h.mount_path / "proof" / proof.MARKER_ROLE
        fd = os.open(path, os.O_RDONLY)
        try: info = fabricated_kernel_file_flags.actual_fstat(fd)
        finally: os.close(fd)
        fabricated_kernel_file_flags.flags[info.st_dev, info.st_ino] = 66
        assert proof._file_flags(path.lstat()) == 66
    if stage == "after_producer": h.main_after_produce = lambda result: change()
    else:
        original = proof._OriginalRead.close
        def close_then_change(self):
            original(self); change()
        monkeypatch.setattr(proof._OriginalRead, "close", close_then_change)
    with pytest.raises(proof.SupervisionRefusal, match="supervision_original"): h.coordinate_main()
    assert proof._CLOSED == {}


@pytest.mark.parametrize("command", ["prepare-main-proof", "run-main-proof", "coordinate-main-proof"])
def test_main_profile_cli_uses_only_third_sealed_profile(command, fabricated, monkeypatch, capsys):
    h = fabricated; calls = []; digest = "d" * 64
    class Observation:
        def __init__(self, config, value): self.config = config
        def emit(self, result=None, error=None): calls.append(("emit", proof._profile_of(self)))
    monkeypatch.setattr(proof, "_Observer", Observation)
    def prepare(head, remote, observer, *, profile): calls.append(("prepare", profile)); return {"status": "fabricated"}
    def run(head, remote, value, observer, *, profile): calls.append(("run", profile)); return object()
    def coordinate(head, remote, *, profile):
        calls.append(("coordinate", profile)); return SimpleNamespace(public_summary=lambda: {"status": "fabricated"})
    monkeypatch.setattr(proof, "prepare_bootstrap", prepare); monkeypatch.setattr(proof, "run_registered", run)
    monkeypatch.setattr(proof, "coordinate_registered", coordinate)
    assert proof.main([command, "--head", HEAD, "--remote", REMOTE, "--spec-sha256", digest,
        "--observer", canonical_json(h.observer)]) == 0
    assert calls and all(profile is proof.LOCAL_MAIN_V1 for name, profile in calls)
    capsys.readouterr()



def test_current_main_profile_fixed_disjoint_namespace_preserves_frozen_legacy_policy():
    v2 = proof.LOCAL_MAIN_CURRENT_V2; value = proof.policy(v2)
    assert value["schema"] == "si-native-supervision-Main-policy-v2"
    assert value["storage_profile"] == "local-main-current-v2"
    assert proof.CURRENT_MAIN_BASE == Path("/Users/sheltonchen/Library/Application Support/CodexShortInterestCustodyEpoch20261107V2")
    assert proof.CURRENT_MAIN_RUN.parent == proof.CURRENT_MAIN_BASE != proof.LOCAL_BASE
    assert proof._base_children(v2, before_creation=True) == set()
    assert proof._base_children(v2) == {"native-supervision-main-20261107-v2"}
    assert proof._code_files(v2) == proof._code_files(proof.LOCAL_MAIN_V1)
    assert value["maximum_seconds"] == 300 and value["authority"] == proof.authority()
    assert hash_payload(proof.policy()) == "848ceb48bc42aa02a4974d95da2ba113c172a26aed31d5d0827a4a8fa62c3a94"
    assert hash_payload(proof.policy(proof.LOCAL_NATIVE_V1)) == "3451e95b0073165067b95b2c98eaada1b82cda035bc22c966a317ec57ce98e5f"
    assert hash_payload(proof.policy(proof.LOCAL_MAIN_V1)) == "a05247ff9f4203caea24cbc8e78aaa5c5abf97797c16bdf19d1b6532eb469526"
    assert hash_payload(value) == proof.CURRENT_MAIN_POLICY_SHA256


def test_current_main_absent_base_creator_preserves_old_membership_and_cannot_retry(current_main_domain):
    h = current_main_domain; old = set(os.listdir(h.local_base))
    assert not h.current_base.exists()
    h.prepare_main()
    assert stat.S_IMODE(h.current_base.stat().st_mode) == 0o700
    assert set(os.listdir(h.current_base)) == {h.main_run.name}
    assert set(os.listdir(h.local_base)) == old
    job = plistlib.loads((h.main_run / "bootstrap" / "job.plist").read_bytes())
    assert job["Label"] == proof.CURRENT_MAIN_LABEL and job["ProgramArguments"][4] == "run-main-proof-v2"
    with pytest.raises(proof.SupervisionRefusal, match="native_proof_exists"): h.prepare_main()


@pytest.mark.parametrize("kind", ["empty", "foreign", "symlink"])
def test_current_main_never_adopts_an_existing_base(current_main_domain, kind):
    h = current_main_domain
    if kind == "symlink": h.current_base.symlink_to(h.local_base, target_is_directory=True)
    else:
        h.current_base.mkdir(mode=0o700)
        if kind == "foreign": (h.current_base / "foreign").write_bytes(b"retained")
    with pytest.raises(proof.SupervisionRefusal, match="native_proof_exists"): h.prepare_main()
    assert not h.main_run.exists()
    if kind == "foreign": assert (h.current_base / "foreign").read_bytes() == b"retained"


def test_current_main_full_original_coordinator_flags_projection_and_birth_profile(current_main_coordinator):
    h = current_main_coordinator; value = h.coordinate_main(); projection = proof.project_root_closure(value)
    body = json.loads(projection.canonical_bytes()); profile = proof.LOCAL_MAIN_CURRENT_V2
    assert body["storage_profile"] == proof._profile_id(profile) and body["policy_sha256"] == proof._policy_sha(profile)
    assert body["actual_kernel_exit"] == body["actual_child_exit"] == 0
    assert body["marker"]["original_flags"] == body["inventory"]["original_flags"] == 2
    reader, code, config, load = proof._ROOT_RECEIPTS[value._anchor[2]][3]
    assert all(proof._profile_of(obj) is profile for obj in (value, projection, reader, code, config, load))
    assert len(code.manifest) == 8 and 0 < projection.remaining_seconds() <= 300
    with pytest.raises(proof.SupervisionRefusal): proof._same_profile(proof.LOCAL_MAIN_V1, value)
    with pytest.raises(proof.SupervisionRefusal): proof._bind_profile(value, proof.LOCAL_MAIN_V1)
    assert body["authority"] == proof.authority()


@pytest.mark.parametrize("role", [proof.MARKER_ROLE, proof.INVENTORY_ROLE, "run.started.json"])
def test_current_main_original_flags_remain_mandatory_after_closed_contexts(current_main_coordinator, fabricated_kernel_file_flags, role):
    h = current_main_coordinator; value = h.coordinate_main()
    path = h.mount_path / "proof" / role
    fd = os.open(path, os.O_RDONLY)
    try: info = fabricated_kernel_file_flags.actual_fstat(fd)
    finally: os.close(fd)
    fabricated_kernel_file_flags.flags[info.st_dev, info.st_ino] = 66
    with pytest.raises(proof.SupervisionRefusal, match="supervision_original"): proof.project_root_closure(value)


@pytest.mark.parametrize("case", ["child_wait", "kernel", "late_close"])
def test_current_main_negative_child_kernel_and_final_close_never_issue_positive(current_main_coordinator, monkeypatch, case):
    h = current_main_coordinator; _bounded_test_hold(monkeypatch)
    if case == "child_wait": _collection_fault(h, monkeypatch, "nonzero")
    elif case == "kernel":
        original = proof._launch_service
        def launch(role, *, profile):
            result = original(role, profile=profile)
            if role == "query" and h.main_started:
                return subprocess.CompletedProcess(result.args, 0, _local_profile_kernel_raw(profile, exit_code=2), b"")
            return result
        monkeypatch.setattr(proof, "_launch_service", launch)
    else:
        original = proof._OriginalRead.close
        def close(self): original(self); raise proof.SupervisionRefusal("REFUSED: supervision_original")
        monkeypatch.setattr(proof._OriginalRead, "close", close)
    with pytest.raises(BaseException): h.coordinate_main()
    assert proof._CLOSED == {}


_COUNT_STAGE_A_BIRTHS=0


def count_stage_a_fixture(monkeypatch, *, reverse_latch=False, reverse_component=False, actual_tty=False, source=False, real_payload=False):
    """Named RAM code/config/kernel/pipe seams; no actual GUI or source."""
    import importlib.util
    global _COUNT_STAGE_A_BIRTHS
    _COUNT_STAGE_A_BIRTHS+=1
    path=Path(__file__).resolve().parents[1]/'scripts/prove_short_interest_native_supervision.py'
    name='_count_stage_a_fixture_'+str(_COUNT_STAGE_A_BIRTHS)
    spec=importlib.util.spec_from_file_location(name,path);p=importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules,name,p)
    h=SimpleNamespace(p=p,tick=100.,events=[],loaded=False,started=False,terminal=False,kernel_fail=False,
        late_code=False,late_config=False,worker_dead=False,hold=[],queue=[],sent=[],kernel_pid=777)
    monkeypatch.setattr(proof.time,'monotonic',lambda:h.tick)
    class Code:
        def __init__(self,*unused):self.manifest={key:hash_bytes(b'toy code') for key in p._count_production_code_paths()}
        def audit(self):
            h.events.append('code_audit')
            if h.late_code:raise p.SupervisionRefusal('REFUSED: supervision_code')
            return self.manifest
        def named(self):self.audit()
        def close(self):h.events.append('code_close')
    class Config:
        def audit(self,**unused):
            h.events.append('config_audit')
            if h.late_config:raise p.SupervisionRefusal('REFUSED: supervision_original')
        def close(self):h.events.append('config_close')
        def named(self):self.audit()
    class TTY:
        def __init__(self,*args,**kwargs):self.pending=bytearray()
        def read(self,ended=None):h.events.append('read_'+h.queue[0]['event']);return h.queue.pop(0)
        def quiet(self):h.events.append('quiet')
        def send(self,packet):h.sent.append(packet);h.events.append('send_'+packet['event'])
    def kernel(*args,**kwargs):
        if h.kernel_fail:raise p.SupervisionRefusal('REFUSED: supervision_kernel')
        if not h.loaded:return None
        if h.terminal:return {'runs':1,'state':'not running','active_count':0,'pid':None,'exit':0,'pending':False}
        return {'runs':int(h.started),'state':'running' if h.started else 'not running','active_count':int(h.started),
            'pid':h.kernel_pid if h.started else None,'exit':None,'pending':False}
    def launch(role,**kwargs):
        h.events.append(role)
        if role=='load':h.loaded=True
        if role=='start':h.started=True
        return subprocess.CompletedProcess([],0,b'777\n' if role=='start' else b'',b'')
    class Transaction(Config):
        def __init__(self,*args,**kwargs):pass
    def closed_hold(*items):h.hold.append(items);raise RuntimeError('NAMED_TEST_ONLY_UNKNOWN_HOLD')
    h.root_role,h.ack_cap,h.drain_cap=object(),object(),object();h.known_negative=False;h.payloads=[]
    h.begin_cap=h.drain_cap
    facts={'head':HEAD,'remote':REMOTE,'operation':'c'*32,'main_pid':os.getpid()+10,'root_pid':os.getpid(),
        'original_begin':100.,'original_deadline':3700.}
    h.facts=facts
    def packet(event):return {'schema':'si-count-production-source-first-chunk-v1' if source else 'si-count-production-stage-a-v1',**facts,'event':event,
        'producer_pid':777,'worker_pid':778,'opening_sha256':'d'*64}
    h.packet=packet
    def raw_packet(event):return (canonical_json(packet(event))+'\n').encode()
    class Child:
        def __init__(self):self.process=SimpleNamespace(pid=778);self.finished=False
        def read(self):return h.child_queue.pop(0)
        def live(self):
            h.events.append('child_live')
            if h.worker_dead:raise p.SupervisionRefusal('REFUSED: supervision_unknown')
        def send(self,value):self.live();h.events.append('worker_ACK');self.live()
        def send_drain(self,value):
            assert value['event']=='main_drain'
            self.live();h.events.append('worker_drain')
        def send_source_begin(self,value):
            # Original fixed sender policy and full-write/close body over a
            # named memory-pipe/process-origin seam, not an owned-process proof.
            from scripts import short_interest_native_main_receipt as original_main
            return original_main._CountOwnedChild.send_source_begin(self,value)
        def _origin(self):h.events.append('child_origin')
        def _run(self,action):return action()
        def finish(self):h.events.append('worker_wait_EOF');self.finished=True;return (0,True,'e'*64,'f'*64)
        def close(self):assert self.finished;h.events.append('worker_close')
    def spawn(scope):
        origin=(p.production_source_producer_binding if source else p.production_producer_binding)(scope)
        assert len(origin)==12 and origin[9]==['LIVE']
        h.scope=scope;h.child=Child()
        if source:
            class Input:
                def write(self,raw):h.source_begin_bytes+=raw;return len(raw)
                def flush(self):h.events.append('source_begin_flush')
                def close(self):h.events.append('worker_source_begin')
            h.source_begin_bytes=b'';h.child.process.stdin=Input()
            h.child.owner=scope;h.child.role='source_worker';h.child.clock=origin[7];h.child.input_closed=False
        return h.child
    main=SimpleNamespace(
        production_root_role_binding=lambda role:canonical_json(facts).encode() if role is h.root_role else (_ for _ in ()).throw(p.SupervisionRefusal('REFUSED: supervision_factory')),
        production_root_context_binding=lambda role:(h.code,h.clock),
        production_main_ack_binding=lambda cap:raw_packet('main_open_ack') if cap is h.ack_cap else b'{}\n',
        production_main_drain_binding=lambda cap:raw_packet('main_drain') if cap is h.drain_cap else b'{}\n',
        _count_validate_opening=lambda *args:None,launch_count_production_source_worker=spawn,
        production_child_known_negative=lambda child:h.known_negative)
    if source:
        from scripts import short_interest_native_main_receipt as original_main
        monkeypatch.setattr(original_main,'p',p)
        main.production_source_root_role_binding=main.production_root_role_binding
        main.production_source_root_context_binding=main.production_root_context_binding
        main.production_source_main_ack_binding=main.production_main_ack_binding
        main.production_main_source_begin_binding=lambda cap:raw_packet('main_source_begin') if cap is h.begin_cap else b'{}\n'
        main.validate_production_source_opening=lambda *args:None
        main.validate_production_source_closed_metadata=lambda packet:None
        main.launch_count_production_source_worker_first_chunk=spawn
    hooks={'_Code7':Code,'_CountProductionTTY':TTY,'_query_service':kernel,'_launch_service':launch,
        '_LoadTransaction':Transaction,'prepare_bootstrap':lambda *a,**kw:{'spec_sha256':'1'*64},
        '_read_config':lambda *a,**kw:(Config(),Config()),'_count_main_module':lambda:main,
        '_read_count_production_config':lambda *a,**kw:(Config(),Config(),facts),'_count_hold_unknown':closed_hold,
        '_guard':lambda *args:None,'_SETTLE_POLLS':2}
    def payload(head,remote,observer,*,profile):
        # The real preparation normalizes the observer into a new mapping.
        h.payloads.append(p._payload(head,remote,h.code.manifest,p.startup._observer_config(observer),profile=profile))
        return {'spec_sha256':'1'*64}
    if real_payload:hooks['prepare_bootstrap']=payload
    if source:
        for old,new in (('_CountProductionTTY','_SourceProductionTTY'),('_count_main_module','_source_main_module'),
                ('_read_count_production_config','_read_source_production_config'),('_count_hold_unknown','_source_hold_unknown')):
            hooks[new]=hooks.pop(old)
        hooks['_source_actual_gate']=lambda:None
    if actual_tty:
        del hooks['_SourceProductionTTY' if source else '_CountProductionTTY']
        hooks['prepare_bootstrap']=lambda *a,**kw:(h.on_bootstrap(a[2]) or {'spec_sha256':'1'*64})
    p._TEST_STAGE_A_HOOKS=hooks
    body=path.read_text()
    if reverse_latch:body=body.replace('except BaseException:latch();raise','except BaseException:raise')
    if reverse_component:body=body.replace('_code_component(_profile_of(self), ordinal)','_component("code_file", ordinal)')
    marker='_SOURCE_PRODUCTION_GUARD=_source_production_seal()' if source else '_COUNT_PRODUCTION_GUARD=_count_production_seal()'
    body=body.replace(marker,'globals().update(_TEST_STAGE_A_HOOKS)\n'+marker)
    exec(compile(body,str(path),'exec'),p.__dict__)
    p.COUNT_PRODUCTION_POLICY_SHA256=hash_payload(p.count_production_policy())
    if source:p.COUNT_PRODUCTION_SOURCE_POLICY_SHA256=hash_payload(p.count_production_source_policy())
    h.clock=p._CountProductionClock(profile=p.COUNT_PRODUCTION_SOURCE_FIRST_CHUNK if source else p.COUNT_PRODUCTION_STAGE_A)
    h.code=Code();h.config=Config();h.main=main
    h.queue=[packet('production_opening'),packet('production_acknowledged'),
        packet('producer_source_first_chunk_closed' if source else 'producer_source_blocked_closed')]
    return h


def test_count_production_original_root_open_ACKed_drain_then_kernel_closure(monkeypatch):
    h=count_stage_a_fixture(monkeypatch);p=h.p
    with p.open_count_production_root(HEAD,REMOTE,h.root_role) as opening:
        assert opening.opening_packet()['event']=='production_opening'
        assert opening.accept_main_ack(h.ack_cap)['event']=='production_acknowledged'
        assert not h.terminal and opening._anchor[9]==['ACKED']
        opening.drain(h.drain_cap);h.terminal=True
    assert opening.closed_packet()['event']=='root_source_blocked_closed'
    assert [item['event'] for item in h.sent]==['main_open_ack','main_drain']
    assert h.events.index('send_main_open_ack')<h.events.index('read_production_acknowledged')<h.events.index('send_main_drain')
    assert not h.hold


@pytest.mark.parametrize('failure',['kernel','late_clock','getter_restore','late_config'])
def test_count_production_root_failure_cannot_restore_or_emit_closure(monkeypatch,failure):
    h=count_stage_a_fixture(monkeypatch);p=h.p;observed=[];phases=[]
    def refuses(call):
        try:call()
        except p.SupervisionRefusal:return True
        return False
    with pytest.raises((p.SupervisionRefusal,RuntimeError)) as caught:
        with p.open_count_production_root(HEAD,REMOTE,h.root_role) as opening:
            if failure in ('kernel','getter_restore'):
                h.kernel_fail=True;observed.append(refuses(opening.opening_packet));phases.append(opening._anchor[9][0])
                h.kernel_fail=False;observed.append(refuses(opening.opening_packet))
            elif failure=='late_clock':h.tick=3701.;observed.append(refuses(lambda:opening.accept_main_ack(h.ack_cap)))
            else:
                opening.accept_main_ack(h.ack_cap);opening.drain(h.drain_cap);h.terminal=True;h.late_config=True
                phases.append(opening._anchor[9][0]);h.events.clear()
    # Outside the expected-error context: its unknown-hold cannot mask these.
    if failure in ('kernel','getter_restore'):assert observed==[True,True] and phases==['FAILED']
    elif failure=='late_clock':assert observed==[True]
    else:
        # The drained exit reached the final config audit; no earlier refusal.
        assert phases==['DRAINED'] and caught.value.args==('REFUSED: supervision_original',)
        assert h.events[:3]==['read_producer_source_blocked_closed','code_audit','config_audit'] and not h.hold
    assert p._COUNT_ROOT_CLOSED=={}


def test_count_production_public_getter_failure_latch_causal_reversal(monkeypatch):
    h=count_stage_a_fixture(monkeypatch,reverse_latch=True);p=h.p
    with p.open_count_production_root(HEAD,REMOTE,h.root_role) as opening:
        h.kernel_fail=True
        with pytest.raises(p.SupervisionRefusal):opening.opening_packet()
        h.kernel_fail=False
        assert opening._anchor[9]==['OPENING']  # Reversed old behavior, never production policy.
        opening.accept_main_ack(h.ack_cap);opening.drain(h.drain_cap);h.terminal=True
    assert opening.closed_packet()['event']=='root_source_blocked_closed'


def test_count_production_GUI_owns_worker_wait_before_producer_close(monkeypatch):
    h=count_stage_a_fixture(monkeypatch);p=h.p
    h.loaded=h.started=True
    monkeypatch.setattr(p.os,'getpid',lambda:777)
    monkeypatch.setattr(p.startup,'_tty_check',lambda *args:None)
    h.queue=[h.packet('main_open_ack'),h.packet('main_drain')]
    h.child_queue=[h.packet('production_opening'),h.packet('production_acknowledged'),h.packet('worker_source_blocked_closed')]
    observer={'nonce':'c'*32,'terminal':[1,2,3,4,5,6],'slave_path':'/dev/ttys999'}
    assert p.run_count_production_stage_a(HEAD,REMOTE,'1'*64,observer)==0
    assert h.events.index('worker_ACK')<h.events.index('worker_drain')<h.events.index('worker_wait_EOF')<h.events.index('send_producer_source_blocked_closed')
    assert h.scope._anchor[9]==['CLOSED'] and h.child.finished and not h.hold


def test_count_production_child_exit_after_ready_before_ACK_never_closes(monkeypatch):
    h=count_stage_a_fixture(monkeypatch);p=h.p
    h.loaded=h.started=True;monkeypatch.setattr(p.os,'getpid',lambda:777)
    monkeypatch.setattr(p.startup,'_tty_check',lambda *args:None)
    h.queue=[h.packet('main_open_ack')];h.child_queue=[h.packet('production_opening')]
    original=h.main.launch_count_production_source_worker
    def launch(scope):
        child=original(scope);read=child.read
        def ready():value=read();h.worker_dead=True;return value
        child.read=ready;return child
    h.main.launch_count_production_source_worker=launch
    with pytest.raises(RuntimeError,match='UNKNOWN_HOLD'):
        p.run_count_production_stage_a(HEAD,REMOTE,'1'*64,{'nonce':'c'*32,'terminal':[1,2,3,4,5,6],'slave_path':'/dev/ttys999'})
    assert h.scope._anchor[9]==['FAILED'] and h.hold
    assert 'worker_ACK' not in h.events and not any(item['event']=='producer_source_blocked_closed' for item in h.sent)


def test_count_production_clock_private_birth_cannot_reset_or_adopt(monkeypatch):
    h=count_stage_a_fixture(monkeypatch);p=h.p;clock=h.clock
    clock.tighten(101.);assert clock.deadline==101.
    with pytest.raises(AttributeError):clock.deadline=99999.
    clone=object.__new__(p._CountProductionClock);clone._anchor=clock._anchor
    with pytest.raises(p.SupervisionRefusal):clone.check()
    h.tick=102.
    with pytest.raises(p.SupervisionRefusal):clock.check()
    h.tick=100.
    with pytest.raises(p.SupervisionRefusal):clock.check()


@pytest.mark.parametrize('entry',['context','raw_generator'])
def test_count_production_root_actual_lazy_entry_guard_precedes_code(monkeypatch,entry):
    h=count_stage_a_fixture(monkeypatch);p=h.p
    cm=p.open_count_production_root(HEAD,REMOTE,h.root_role) if entry=='context' else p.open_count_production_root.__wrapped__(HEAD,REMOTE,h.root_role)
    p.count_production_registered=lambda:None
    with pytest.raises(p.SupervisionRefusal,match='unregistered'):
        cm.__enter__() if entry=='context' else next(cm)
    assert h.events==[] and not h.loaded


def test_count_production_92_original_Code7_rows_preserve_legacy32_limit(tmp_path,monkeypatch):
    # Genuine Code7 FD/bytes/stamp loops; only current Git/root/lane are toy seams.
    paths=proof._count_production_code_paths();assert len(paths)==92
    monkeypatch.setattr(proof,'ROOT',tmp_path);monkeypatch.setattr(proof,'_guard',lambda *a:None)
    for name in paths:
        path=tmp_path/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(b'# committed toy\n')
    monkeypatch.setattr(proof,'_git',lambda args:(tmp_path/args[1].split(':',1)[1]).read_bytes())
    clock=proof._CountProductionClock();code=proof._Code7(HEAD,REMOTE,clock)
    try:assert len(code.manifest)==92 and code.audit()==code.manifest;code.named()
    finally:code.close()
    with pytest.raises(proof.SupervisionRefusal):proof._component('code_file',33)
    with pytest.raises(proof.SupervisionRefusal):proof._code_component(proof.COUNT_PRODUCTION_STAGE_A,93)


def test_count_production_policy_has_separate_namespaces_and_no_source_factory():
    scope=proof.count_production_policy()
    assert scope['maximum_seconds']==3600 and scope['line_bytes']==65536 and scope['pipe_bytes']==1048576
    assert scope['authority']['SourcePermission_issued'] is False and scope['authority']['provider_HTTP']==0
    assert scope['volume_root']=='empty_except_original_system_entries_no_opening_files'
    assert proof.MAXIMUM_SECONDS==300
    assert proof.COUNT_PRODUCTION_STAGE_A not in (proof.LEGACY_V4,proof.LOCAL_MAIN_V1,proof.LOCAL_MAIN_CURRENT_V2)


@pytest.mark.parametrize('mutation',['phase','root_registry','opening_bytes','observer','producer_pid'])
def test_count_production_root_mirror_mutation_restore_cannot_revive(monkeypatch,mutation):
    h=count_stage_a_fixture(monkeypatch);p=h.p;refused=[]
    def observe(opening):
        try:opening.opening_packet()
        except p.SupervisionRefusal:refused.append(True)
        else:refused.append(False)
    with pytest.raises((p.SupervisionRefusal,RuntimeError)):
        with p.open_count_production_root(HEAD,REMOTE,h.root_role) as opening:
            row=opening._anchor;table=dict(p._COUNT_ROOTS);phase=row[9][0];raw=row[10][0];observer=dict(row[6])
            if mutation=='phase':row[9][0]='DRAINED'
            elif mutation=='root_registry':p._COUNT_ROOTS.clear()
            elif mutation=='opening_bytes':row[10][0]=canonical_json(h.packet('forged')).encode()
            elif mutation=='observer':row[6]['nonce']='f'*32
            else:row[11][0]=h.kernel_pid=888
            observe(opening)
            p._COUNT_ROOTS.update(table);row[9][0]=phase;row[10][0]=raw;row[6].update(observer);row[11][0]=h.kernel_pid=777;observe(opening)
    assert refused==[True,True] and not p._COUNT_ROOT_CLOSED


def test_count_production_original_owned_PTY_bytes_ACK_and_drain(monkeypatch):
    # Real owned PTY FDs/reads/full writes, fake GUI kernel/code, no subprocess.
    import threading
    h=count_stage_a_fixture(monkeypatch,actual_tty=True);p=h.p;h.thread_errors=[]
    def start(observer):
        def writer():
            fd=None
            try:
                fd=os.open(observer['slave_path'],os.O_RDWR|os.O_NOFOLLOW|os.O_NOCTTY)
                def send(event):
                    raw=(canonical_json(h.packet(event))+'\n').encode();assert os.write(fd,raw)==len(raw)
                def receive():
                    raw=bytearray()
                    while not raw.endswith(b'\n'):
                        block=os.read(fd,1)
                        if not block:raise OSError('OWNED_TEST_PTY_CLOSED')
                        raw.extend(block)
                    return json.loads(raw)
                send('production_opening');assert receive()['event']=='main_open_ack'
                send('production_acknowledged');assert receive()['event']=='main_drain'
                h.terminal=True;send('producer_source_blocked_closed')
            except BaseException as error:h.thread_errors.append(error)
            finally:
                if fd is not None:os.close(fd)
        h.thread=threading.Thread(target=writer,daemon=True);h.thread.start()
    h.on_bootstrap=start
    with p.open_count_production_root(HEAD,REMOTE,h.root_role) as opening:
        opening.accept_main_ack(h.ack_cap);opening.drain(h.drain_cap)
    h.thread.join(timeout=3)
    assert not h.thread.is_alive() and not h.thread_errors
    assert opening.closed_packet()['event']=='root_source_blocked_closed'


def test_count_production_genuine_Code7_old32_rule_causally_refuses_at33(tmp_path,monkeypatch):
    paths=proof._count_production_code_paths();monkeypatch.setattr(proof,'ROOT',tmp_path)
    monkeypatch.setattr(proof,'_guard',lambda *a:None)
    for name in paths:
        path=tmp_path/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(b'# committed toy\n')
    monkeypatch.setattr(proof,'_git',lambda args:(tmp_path/args[1].split(':',1)[1]).read_bytes())
    seen=[]
    def old_rule(profile,ordinal):seen.append(ordinal);proof._component('code_file',ordinal)
    monkeypatch.setattr(proof,'_code_component',old_rule)
    with pytest.raises(proof.SupervisionRefusal,match='supervision_arguments'):
        proof._Code7(HEAD,REMOTE,proof._CountProductionClock())
    assert seen==list(range(1,34))


def test_count_production_role_bootstrap_dispatches_same_canonical_module(monkeypatch):
    h=count_stage_a_fixture(monkeypatch);calls=[]
    monkeypatch.setattr(proof,'run_count_production_stage_a',lambda *args:(calls.append(args) or 17))
    observer={'nonce':'c'*32,'terminal':[1,2,3,4,5,6],'slave_path':'/dev/ttys999'}
    result=h.p._count_production_service_cli(['run-count-production-stage-a','--head',HEAD,'--remote',REMOTE,
        '--spec-sha256','1'*64,'--observer',canonical_json(observer)])
    assert result==17 and calls==[(HEAD,REMOTE,'1'*64,observer)] and not h.events


def test_count_production_delegated_registrar_rejects_original_helper_replacement(monkeypatch):
    h=count_stage_a_fixture(monkeypatch);p=h.p
    p._guard=lambda *args:None
    with pytest.raises(p.SupervisionRefusal,match='unregistered'):p.count_production_registered()
    assert h.events==[] and not h.loaded


def test_count_production_private_TTY_buffers_cannot_escape_to_external_frame(monkeypatch):
    h=count_stage_a_fixture(monkeypatch,actual_tty=True);p=h.p;refused=[]
    # Original Root creates the channel. A fixed in-memory peer supplies only
    # ready; no real sourceworker, GUI process or arbitrary external records.
    import threading
    h.thread_errors=[]
    def start(observer):
        def writer():
            fd=None
            try:
                fd=os.open(observer['slave_path'],os.O_RDWR|os.O_NOFOLLOW|os.O_NOCTTY)
                raw=(canonical_json(h.packet('production_opening'))+'\n').encode();os.write(fd,raw)
                os.read(fd,1)  # Original Root close ends this bounded peer.
            except OSError:pass
            finally:
                if fd is not None:os.close(fd)
        h.thread=threading.Thread(target=writer,daemon=True);h.thread.start()
    h.on_bootstrap=start
    with pytest.raises((p.SupervisionRefusal,RuntimeError)):
        with p.open_count_production_root(HEAD,REMOTE,h.root_role) as opening:
            channel=opening._anchor[7]
            for call in (lambda:p._count_tty_record(channel),channel.read):
                try:call()
                except p.SupervisionRefusal:refused.append(True)
                else:refused.append(False)
    h.thread.join(timeout=3)
    assert refused==[True,True] and not h.thread.is_alive() and not p._COUNT_ROOT_CLOSED


@pytest.mark.parametrize('shadow',['none','regular','extra_namespace'])
def test_count_production_namespace_prefix_rejects_shadow_before_initializer(tmp_path,shadow):
    # Actual fresh interpreter resolves only namespace metadata; no role/workflow.
    root=Path(__file__).resolve().parents[1];setup='import sys\nsys.path.insert(0,'+repr(str(root))+')\n'
    if shadow!='none':
        package=tmp_path/'shadow'/'scripts';package.mkdir(parents=True)
        if shadow=='regular':(package/'__init__.py').write_text("raise AssertionError('FOREIGN_INITIALIZER_MUST_NOT_EXECUTE')\n")
        setup+='sys.path.append('+repr(str(package.parent))+')\n'
    body=setup+proof.count_production_namespace_bootstrap()+"print('namespace_only_closed')\n"
    result=subprocess.run([proof.worker.PYTHON,'-I','-B','-c',body],cwd=root,stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=False,timeout=10,env=proof.worker._environment())
    assert result.returncode==(0 if shadow=='none' else 2)
    assert result.stderr==b''
    assert result.stdout==(b'namespace_only_closed\n' if shadow=='none' else b'')


def test_count_production_generated_GUI_argv_help_has_successful_original_exit():
    observer={'nonce':'c'*32,'terminal':[1,2,3,4,5,6],'slave_path':'/dev/ttys999'}
    profile=proof.COUNT_PRODUCTION_STAGE_A
    value=proof.build_launchd_plist(HEAD,REMOTE,'1'*64,observer,profile=profile)
    argv=value['ProgramArguments'];assert argv[1:4]==['-I','-B','-c']
    result=subprocess.run([*argv,'--help'],cwd=proof.ROOT,env=value['EnvironmentVariables'],stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=False,timeout=10)
    assert result.returncode==0 and b'run-count-production-stage-a' in result.stdout and result.stderr==b''


def test_count_source_root_original_ACK_then_SourceBegin_then_kernel_closure(monkeypatch):
    h=count_stage_a_fixture(monkeypatch,source=True);p=h.p
    with p.open_count_production_source_root(HEAD,REMOTE,h.root_role) as opening:
        assert opening.opening_packet()['event']=='production_opening'
        assert opening.accept_main_ack(h.ack_cap)['event']=='production_acknowledged'
        assert opening._anchor[9]==['ACKED'] and not h.terminal
        opening.begin_source(h.begin_cap);h.terminal=True
    assert opening.closed_packet()['event']=='root_source_first_chunk_closed'
    assert [item['event'] for item in h.sent]==['main_open_ack','main_source_begin']
    assert h.events.index('send_main_open_ack')<h.events.index('read_production_acknowledged')<h.events.index('send_main_source_begin')
    assert not h.hold and proof.MAXIMUM_SECONDS==300


@pytest.mark.parametrize('failure',['kernel_restore','late_begin','late_config','producer_replacement'])
def test_count_source_root_original_failure_is_permanent_and_never_closes(monkeypatch,failure):
    h=count_stage_a_fixture(monkeypatch,source=True);p=h.p;refused=[];phases=[]
    with pytest.raises((p.SupervisionRefusal,RuntimeError)) as caught:
        with p.open_count_production_source_root(HEAD,REMOTE,h.root_role) as opening:
            if failure=='kernel_restore':
                for broken in (True,False):
                    h.kernel_fail=broken
                    try:opening.opening_packet()
                    except p.SupervisionRefusal:refused.append(True)
                    else:refused.append(False)
            elif failure=='producer_replacement':
                for pid in (888,777):
                    opening._anchor[11][0]=h.kernel_pid=pid
                    try:opening.opening_packet()
                    except p.SupervisionRefusal:refused.append(True)
                    else:refused.append(False)
            else:
                opening.accept_main_ack(h.ack_cap)
                phases.append(opening._anchor[9][0]);h.events.clear()
                if failure=='late_begin':h.tick=3701.;h.terminal=True
                opening.begin_source(h.begin_cap);h.terminal=True;h.late_config=True
                phases.append(opening._anchor[9][0]);h.events.clear()
    if failure in ('kernel_restore','producer_replacement'):assert refused==[True,True]
    elif failure=='late_begin':
        # The expired original clock refuses before SourceBegin is written.
        assert phases==['ACKED'] and caught.value.args==('REFUSED: native_proof_deadline',)
        assert [item['event'] for item in h.sent]==['main_open_ack'] and not h.hold
    else:
        assert phases==['ACKED','BEGUN'] and caught.value.args==('REFUSED: supervision_original',)
        assert h.events[:3]==['read_producer_source_first_chunk_closed','code_audit','config_audit'] and not h.hold
    assert not p._SOURCE_ROOT_CLOSED


def test_count_source_GUI_owns_worker_wait_and_EOF_before_source_closed(monkeypatch):
    h=count_stage_a_fixture(monkeypatch,source=True);p=h.p;h.loaded=h.started=True
    monkeypatch.setattr(p.os,'getpid',lambda:777)
    monkeypatch.setattr(p.startup,'_tty_check',lambda *args:None)
    h.queue=[h.packet('main_open_ack'),h.packet('main_source_begin')]
    h.child_queue=[h.packet('production_opening'),h.packet('production_acknowledged'),h.packet('worker_source_first_chunk_closed')]
    observer={'nonce':'c'*32,'terminal':[1,2,3,4,5,6],'slave_path':'/dev/ttys999'}
    assert p.run_count_production_source_first_chunk(HEAD,REMOTE,'1'*64,observer)==0
    assert h.events.index('worker_ACK')<h.events.index('worker_source_begin')<h.events.index('worker_wait_EOF')<h.events.index('send_producer_source_first_chunk_closed')
    assert json.loads(h.source_begin_bytes)['event']=='main_source_begin' and h.child.input_closed
    assert h.scope._anchor[9]==['CLOSED'] and h.child.finished and not h.hold


def test_count_source_actual_pending_refusal_is_fixed_and_before_role_effects(capsys):
    observer={'nonce':'c'*32,'terminal':[1,2,3,4,5,6],'slave_path':'/dev/ttys999'}
    assert proof._source_production_service_cli(['run-count-production-source-first-chunk','--head',HEAD,'--remote',REMOTE,
        '--spec-sha256','1'*64,'--observer',canonical_json(observer)])==2
    packet=json.loads(capsys.readouterr().out)
    assert packet['event']=='process_refused'
    assert packet['failure']['contract_code']=='count_source_production_actual_pending'
    assert packet['authority']['actual_CLI_enabled'] is False and not proof._SOURCE_ROOTS


def test_count_source_actual_guard_original_cannot_be_replaced_with_matching_public_aliases(monkeypatch):
    replacement=lambda:None
    monkeypatch.setattr(proof._source_scope,'require_production_dispatch_allowed',replacement)
    monkeypatch.setattr(proof,'_SOURCE_ACTUAL_GATE',replacement)
    monkeypatch.setattr(proof,'_SOURCE_ACTUAL_GATE_CODE',replacement.__code__)
    with pytest.raises(proof.SupervisionRefusal,match='supervision_unregistered'):
        proof._source_actual_gate()


def test_count_source_genuine_generated_GUI_bootstrap_help_is_source_free():
    observer={'nonce':'c'*32,'terminal':[1,2,3,4,5,6],'slave_path':'/dev/ttys999'}
    value=proof.build_launchd_plist(HEAD,REMOTE,'1'*64,observer,profile=proof.COUNT_PRODUCTION_SOURCE_FIRST_CHUNK)
    argv=value['ProgramArguments'];assert argv[1:4]==['-I','-B','-c']
    result=subprocess.run([*argv,'--help'],cwd=proof.ROOT,env=value['EnvironmentVariables'],stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=False,timeout=10)
    assert result.returncode==0 and b'run-count-production-source-first-chunk' in result.stdout and result.stderr==b''


@pytest.mark.parametrize('profile',proof._PROFILES if hasattr(proof,'_PROFILES') else (proof.LEGACY_V4,proof.LOCAL_NATIVE_V1,
    proof.LOCAL_MAIN_V1,proof.LOCAL_MAIN_CURRENT_V2,proof.COUNT_PRODUCTION_STAGE_A,proof.COUNT_PRODUCTION_SOURCE_FIRST_CHUNK))
def test_every_committed_roster_file_fits_the_code_reader(profile):
    root=Path(proof.__file__).resolve().parents[1];names=tuple(proof._code_files(profile))
    assert 'scripts/prove_short_interest_native_supervision.py' in names
    assert max((root/name).stat().st_size for name in names)<=proof.MAXIMUM_CODE_BYTES


def test_code_blob_reads_exceed_the_control_cap_which_other_git_output_keeps(monkeypatch):
    monkeypatch.setattr(proof.worker,'_physical',lambda:None);size=[300_000]
    def run(argv,**kwargs):
        assert argv[0]=='git' and kwargs['timeout']==30 and kwargs['env']==proof.worker._environment()
        return subprocess.CompletedProcess(argv,0,b'x'*size[0],None)
    monkeypatch.setattr(proof.subprocess,'run',run)
    assert len(proof._git(['show',HEAD+':file']))==300_000
    with pytest.raises(Exception,match='REFUSED'):proof._git(['rev-parse','HEAD'])
    size[0]=proof.MAXIMUM_CODE_BYTES+1
    with pytest.raises(proof.SupervisionRefusal,match='supervision_code'):proof._git(['show',HEAD+':file'])


@pytest.mark.parametrize('source',[False,True])
def test_production_payload_accepts_the_normalized_observer_and_fits_its_own_limit(monkeypatch,source):
    h=count_stage_a_fixture(monkeypatch,source=source,real_payload=True);p=h.p
    opened=p.open_count_production_source_root if source else p.open_count_production_root
    with opened(HEAD,REMOTE,h.root_role) as opening:
        opening.accept_main_ack(h.ack_cap)
        (opening.begin_source if source else opening.drain)(h.begin_cap if source else h.drain_cap);h.terminal=True
    raw=canonical_json(h.payloads[0]).encode()
    profile=p.COUNT_PRODUCTION_SOURCE_FIRST_CHUNK if source else p.COUNT_PRODUCTION_STAGE_A
    assert len(h.payloads)==1 and h.payloads[0]['production']['operation']=='c'*32
    assert p.MAX_CONFIG<len(raw)<=p._config_limit(profile)==p.MAX_PRODUCTION_CONFIG
    assert all(p._config_limit(old)==p.MAX_CONFIG==4096 for old in
        (p.LEGACY_V4,p.LOCAL_NATIVE_V1,p.LOCAL_MAIN_V1,p.LOCAL_MAIN_CURRENT_V2))


def test_production_payload_still_refuses_a_different_observer(monkeypatch):
    h=count_stage_a_fixture(monkeypatch);p=h.p
    with p.open_count_production_root(HEAD,REMOTE,h.root_role) as opening:
        observer=dict(opening._anchor[6],nonce='f'*32)
        with pytest.raises(p.SupervisionRefusal):p._count_current_root_facts(HEAD,REMOTE,observer)
        opening.accept_main_ack(h.ack_cap);opening.drain(h.drain_cap);h.terminal=True


def test_production_code_audit_is_bracketed_by_two_lane_guards(tmp_path,monkeypatch):
    paths=proof._count_production_code_paths();calls=[];monkeypatch.setattr(proof,'ROOT',tmp_path)
    monkeypatch.setattr(proof,'_guard',lambda *a:calls.append(a))
    for name in paths:
        path=tmp_path/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(b'# committed toy\n')
    monkeypatch.setattr(proof,'_git',lambda args:(tmp_path/args[1].split(':',1)[1]).read_bytes())
    code=proof._Code7(HEAD,REMOTE,proof._CountProductionClock())
    try:calls.clear();code.audit();assert calls==[(HEAD,REMOTE)]*2
    finally:code.close()


def _advance(h,stop):
    while not stop.wait(.02):h.tick+=1


def _peer(h,script):
    """One bounded owned PTY peer; it creates no GUI job or source process."""
    import threading
    h.thread_errors=[]
    def start(observer):
        def run():
            try:
                h.peer=os.open(observer['slave_path'],os.O_RDWR|os.O_NOFOLLOW|os.O_NOCTTY)
                def send(event):os.write(h.peer,(canonical_json(h.packet(event))+'\n').encode())
                def receive():
                    raw=bytearray()
                    while not raw.endswith(b'\n'):raw.extend(os.read(h.peer,1))
                script(send,receive)
            except BaseException as error:h.thread_errors.append(error)
        h.thread=threading.Thread(target=run,daemon=True);h.thread.start()
    h.on_bootstrap=start


def test_root_reports_a_producer_that_exits_without_a_packet(monkeypatch):
    import threading
    h=count_stage_a_fixture(monkeypatch,actual_tty=True);p=h.p;stop=threading.Event()
    def exits(send,receive):
        while not h.started:stop.wait(.01)
        h.terminal=True
    _peer(h,exits)
    ticker=threading.Thread(target=_advance,args=(h,stop),daemon=True);ticker.start()
    try:
        with pytest.raises(p.SupervisionRefusal,match='supervision_negative'):
            with p.open_count_production_root(HEAD,REMOTE,h.root_role):pytest.fail('no opening exists')
    finally:stop.set();ticker.join(3);h.thread.join(3);os.close(h.peer)
    assert not h.hold and not p._COUNT_ROOT_CLOSED


def test_bytes_written_after_the_final_packet_veto_the_closure(monkeypatch):
    h=count_stage_a_fixture(monkeypatch,actual_tty=True);p=h.p
    def whole(send,receive):
        send('production_opening');receive();send('production_acknowledged');receive()
        h.terminal=True;send('producer_source_blocked_closed')
    _peer(h,whole)
    class Events(list):
        def append(self,value):
            super().append(value)
            if value=='config_audit' and h.terminal and 'late' not in self:super().append('late');os.write(h.peer,b'late\n')
    h.events=Events(h.events)
    with pytest.raises(p.SupervisionRefusal,match='supervision_original'):
        with p.open_count_production_root(HEAD,REMOTE,h.root_role) as opening:
            opening.accept_main_ack(h.ack_cap);opening.drain(h.drain_cap)
    h.thread.join(3);os.close(h.peer)
    assert 'late' in h.events and not h.thread_errors and not p._COUNT_ROOT_CLOSED


def test_unread_PTY_write_ends_at_the_original_deadline(monkeypatch):
    h=count_stage_a_fixture(monkeypatch,actual_tty=True);p=h.p;import threading;stop=threading.Event();seen=[]
    def unread(send,receive):
        # Without canonical mode a full input queue pushes back on the writer.
        settings=proof.startup.termios.tcgetattr(h.peer);settings[3]&=~proof.startup.termios.ICANON
        proof.startup.termios.tcsetattr(h.peer,proof.startup.termios.TCSANOW,settings);send('production_opening')
    _peer(h,unread)
    def late():
        while not stop.wait(.02):h.tick+=60
    with pytest.raises((p.SupervisionRefusal,RuntimeError)):
        with p.open_count_production_root(HEAD,REMOTE,h.root_role) as opening:
            threading.Thread(target=late,daemon=True).start()
            try:opening._anchor[7].send({'fill':'x'*60000})
            except BaseException as error:seen.append(error)
            finally:stop.set()
    h.thread.join(3);os.close(h.peer)
    assert len(seen)==1 and type(seen[0]) is p.SupervisionRefusal and 'deadline' in str(seen[0])


def test_exit_that_races_the_refusal_is_a_negative_not_an_unknown_hold(monkeypatch):
    h=count_stage_a_fixture(monkeypatch);p=h.p;h.queue=[{**h.packet('forged')}]
    query=p._query_service.__code__  # The fixture's kernel stays the only observer.
    class Queue(list):
        def pop(self,index):h.terminal=True;return super().pop(index)
    h.queue=Queue(h.queue)
    with pytest.raises(p.SupervisionRefusal,match='supervision_original'):
        with p.open_count_production_root(HEAD,REMOTE,h.root_role):pytest.fail('forged opening accepted')
    assert query is p._query_service.__code__ and not h.hold and not p._COUNT_ROOT_CLOSED


@pytest.mark.parametrize('known',[True,False])
def test_producer_holds_only_a_child_whose_exit_is_unknown(monkeypatch,known):
    h=count_stage_a_fixture(monkeypatch);p=h.p;h.known_negative=known
    h.loaded=h.started=True;monkeypatch.setattr(p.os,'getpid',lambda:777)
    monkeypatch.setattr(p.startup,'_tty_check',lambda *args:None);h.child_queue=[h.packet('process_refused')]
    observer={'nonce':'c'*32,'terminal':[1,2,3,4,5,6],'slave_path':'/dev/ttys999'}
    with pytest.raises(p.SupervisionRefusal if known else RuntimeError):p.run_count_production_stage_a(HEAD,REMOTE,'1'*64,observer)
    assert len(h.hold)==(0 if known else 1)


def test_hold_emits_one_bounded_fixed_line(capfd):
    try:raise proof.SupervisionRefusal('REFUSED: supervision_kernel')
    except proof.SupervisionRefusal:proof._hold_notice('count-production-stage-a')
    raw=capfd.readouterr().err
    assert raw.count('\n')==1 and len(raw)<=2048
    value=json.loads(raw)
    assert value['event']=='unknown_held' and value['failure']['contract_code']=='supervision_kernel'


@pytest.mark.parametrize("profile", [proof.COUNT_PRODUCTION_STAGE_A, proof.COUNT_PRODUCTION_SOURCE_FIRST_CHUNK])
@pytest.mark.parametrize("oversized", ["specification", "job"])
def test_production_configuration_size_is_checked_before_creating_directories(monkeypatch, profile, oversized):
    observer = {"nonce": "c" * 32, "terminal": [1, 2, 3, 4, 5, 6], "slave_path": "/dev/ttys999"}
    clock = object()
    code = SimpleNamespace(manifest={}, close=lambda: None)
    monkeypatch.setattr(proof, "_registered_for", lambda checked: None)
    monkeypatch.setattr(proof, "_clock_for", lambda checked: clock)
    monkeypatch.setattr(proof, "_guard", lambda *args: None)
    monkeypatch.setattr(proof, "_Code7", lambda *args: code)
    too_large = "x" * proof.MAX_PRODUCTION_CONFIG
    monkeypatch.setattr(proof, "_payload", lambda *args, **kwargs: {"value": too_large if oversized == "specification" else "ok"})
    monkeypatch.setattr(proof, "build_launchd_plist", lambda *args, **kwargs: {"value": too_large if oversized == "job" else "ok"})

    def unexpected_creation(*args, **kwargs):
        pytest.fail("oversized configuration reached directory creation")

    monkeypatch.setattr(proof, "_prepare_local_container", unexpected_creation)
    monkeypatch.setattr(proof, "_directory_for", unexpected_creation)
    with pytest.raises(proof.SupervisionRefusal, match="startup_config"):
        proof.prepare_bootstrap(HEAD, REMOTE, observer, profile=profile)


@pytest.mark.parametrize("source", [False, True])
def test_production_tty_acquires_nonblocking_writer_before_bootstrap(monkeypatch, source):
    h = count_stage_a_fixture(monkeypatch, actual_tty=True, source=source)
    p = h.p
    original_openpty = os.openpty
    original_set_blocking = os.set_blocking
    endpoints = []

    def open_blocking_pair():
        master, slave = original_openpty()
        assert os.get_blocking(master)
        endpoints.append(master)
        return master, slave

    def skip_root_setup(fd, blocking):
        if endpoints and fd == endpoints[0] and not blocking and not h.events.count("initial_master_setup"):
            # Model the independently opened launchd tty, which has no prior
            # nonblocking setup. The actual channel constructor still runs.
            h.events.append("initial_master_setup")
            return
        original_set_blocking(fd, blocking)

    def stop_before_launch(observer):
        assert len(endpoints) == 1 and not os.get_blocking(endpoints[0])
        raise p.SupervisionRefusal("REFUSED: supervision_original")

    monkeypatch.setattr(p.os, "openpty", open_blocking_pair)
    monkeypatch.setattr(p.os, "set_blocking", skip_root_setup)
    h.on_bootstrap = stop_before_launch
    opened = p.open_count_production_source_root if source else p.open_count_production_root
    with pytest.raises(p.SupervisionRefusal, match="supervision_original"):
        with opened(HEAD, REMOTE, h.root_role):
            pytest.fail("fabricated bootstrap must not start a job")
    assert not h.loaded and not h.started
