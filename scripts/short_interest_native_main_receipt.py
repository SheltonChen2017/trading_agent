"""Purpose-specific, source-free Root export and independently owned Main wait.

Saved JSON never reconstructs ClosedNativeSupervision or a Popen wait. A new
durable observation can be loaded only against the separate committed anchor
written by Main after the *outer* process has actually closed successfully.
This module grants no provider, budget-release, strategy or QC authority.
"""
import argparse
from contextlib import contextmanager
import errno
try:
    import fcntl
except ImportError:  # Legacy pure parsing remains importable on non-POSIX hosts.
    fcntl = None
import json
import math
import os
from pathlib import Path
import re
import select
import secrets
import stat
import subprocess
import sys
import time
from types import CodeType, FrameType, SimpleNamespace

from data.hashing import canonical_json, hash_bytes, hash_payload
from scripts import prove_short_interest_native_supervision as p

ROOT = p.ROOT
DRIVER = "scripts/short_interest_native_main_receipt.py"
MODULE = "scripts.short_interest_native_main_receipt"
ANCHOR = Path("research/short_interest_etf/specs/native_main_receipt_anchor_20261103_v1.json")
PROTOCOL_SHA256 = "8e99009d217b81aa6720e8b313d495943831679cdb7948d21cf11be590ead4c0"
CURRENT_ANCHOR = Path("research/short_interest_etf/specs/native_main_receipt_anchor_20261107_v2.json")
CURRENT_PROTOCOL_SHA256 = "2df5fbb207e89329ad783ee57905021ef2a26c6ccc9b4aee8c453e702e53f2e2"
ROOT_PROJECTION = "root.projection.private.json"
MAIN_RECEIPT = "main.receipt.private.json"
MAXIMUM_SECONDS, MAXIMUM_FILE_BYTES, MAXIMUM_WIRE_BYTES, MAXIMUM_PIPE_BYTES = 300, 4096, 4096, 65536
STAMP_SCHEMA = "si-native-file-full9-v1-gid-permission-mode-flags-separate"
_STAGES = frozenset("registration code root_coordinate root_export root_handshake root_close main_spawn main_receive main_wait main_publish loader cleanup terminal".split())
_CODES = frozenset("main_arguments main_unregistered main_factory main_latched main_clock main_deadline main_wire main_shape main_binding main_file main_directory main_flags main_bytes main_original main_negative main_exit main_source_refused main_anchor_pending main_anchor_changed main_code main_closed main_unknown".split())
_ERRNOS = {getattr(errno, key): key for key in ("EACCES", "EPERM", "ENOENT", "EEXIST", "EIO", "ENOSPC", "EROFS", "EBADF", "ELOOP", "EPIPE", "EINTR")}
_STAGE, _USED = "registration", False
_CHILDREN, _WAITS, _OBSERVED, _AUTHENTICATED, _HELD = {}, {}, {}, {}, []
_OBSERVED_FAILED, _AUTHENTICATED_FAILED = set(), set()


class NativeMainReceiptRefusal(ValueError):
    pass


def require(value, code):
    if not value:
        raise NativeMainReceiptRefusal("REFUSED: " + code)


def _phase(stage):
    global _STAGE
    require(stage in _STAGES, "main_arguments")
    _STAGE = stage


def _profile(value=None):
    value = p.LOCAL_MAIN_V1 if value is None else value
    require(value is p.LOCAL_MAIN_V1 or value is p.LOCAL_MAIN_CURRENT_V2, "main_unregistered")
    return p._profile(value)


def _of(value):
    return _profile(p._profile_of(value))


def _selected(function, *args, profile, **kwargs):
    """Keep V1 invocation shapes intact; V2 carries its explicit birth token."""
    profile = _profile(profile)
    return function(*args, **kwargs) if profile is p.LOCAL_MAIN_V1 else function(*args, profile=profile, **kwargs)


def _protocol(profile):
    return PROTOCOL_SHA256 if _profile(profile) is p.LOCAL_MAIN_V1 else CURRENT_PROTOCOL_SHA256


def _anchor_path(profile):
    return ANCHOR if _profile(profile) is p.LOCAL_MAIN_V1 else CURRENT_ANCHOR


def _schema(value, profile):
    return value if _profile(profile) is p.LOCAL_MAIN_V1 else value.removesuffix("v1") + "v2"


def _tag(value, profile):
    return value if _profile(profile) is p.LOCAL_MAIN_V1 else {**value, "storage_profile": p._profile_id(profile)}


def code_paths():
    return (*p.CODE_FILES, DRIVER)


def authority():
    return {"durable_custody_observation_only": True, "source_admitted": False,
        "source_dispatch_authority": False, "budget_release_authority": False,
        "accounting_resolution_admitted": False, "old_actuals_known": False,
        "count_source_qualified": False, "denominator_admitted": False,
        "actual_input_admitted": False, "ready_for_backtest": False,
        "provider_HTTP": 0, "credential_reads": 0, "new_source_claims": 0,
        "source_STARTs": 0, "source_bytes": 0, "outcome_looks": 0,
        "QC_or_Safari": False, "qc_attempts": 0}


def policy(profile=None):
    profile = _profile(profile)
    return {"schema": _schema("si-native-main-receipt-policy-v1", profile), "root": str(ROOT),
        "native_profile": p._profile_id(profile), "native_policy_sha256": p._policy_sha(profile),
        "code_files": list(code_paths()), "driver_module": MODULE,
        "root_projection": ROOT_PROJECTION, "main_receipt": MAIN_RECEIPT,
        "root_directory": "root-export", "main_directory": "main-receipt",
        "maximum_seconds": MAXIMUM_SECONDS, "maximum_file_bytes": MAXIMUM_FILE_BYTES,
        "maximum_wire_bytes": MAXIMUM_WIRE_BYTES, "maximum_pipe_bytes": MAXIMUM_PIPE_BYTES,
        "stamp_schema": STAMP_SCHEMA, "anchor": _anchor_path(profile).as_posix(),
        "projection": "only_exact_live_Root_factory_original_marker_flags_manifest_native_config_context_clock_no_JSON_Root_reconstruction",
        "handoff": "Root_ready_original_publisher_held_Main_original_RO_open_ACK_then_Root_closed_same_seal_actual_own_Popen_wait0_EOF_no_stderr",
        "wait": "original_launch_frame_process_args_env_binding_and_original_controller_wait_never_caller_exit_flags",
        "directories": "original_empty_full9_before_first_owned_OEXCL_one_known_addition_then_one_new_postpublication_full9_seal_no_rebaseline",
        "publication": "unchanged_genuine_Files_creator_RO_handoff_UF2_original_full9_exact_bytes_all_contexts_and_postclose",
        "unknown": "retain_original_process_FDs_bytes_and_contexts_no_kill_retry_or_positive_recovery",
        "durable_reader": "committed_independent_anchor_original_body_and_stamp_digests_historical_code_current_reader_guard_held_until_close",
        "authority": authority()}


def registered(profile=None):
    profile = _profile(profile); protocol = _protocol(profile)
    require(type(protocol) is str and re.fullmatch(r"[0-9a-f]{64}", protocol)
        and hash_payload(policy(profile)) == protocol, "main_unregistered")
    require(tuple(p.policy(profile)["code_files"]) == code_paths()
        and len(code_paths()) == len(set(code_paths())) == 8, "main_code")
    p.registered(profile)


def failure_summary(error):
    code = None
    if type(error) is NativeMainReceiptRefusal:
        args = BaseException.args.__get__(error, BaseException)
        if type(args) is tuple and len(args) == 1 and type(args[0]) is str:
            code = next((item for item in _CODES if args[0] == "REFUSED: " + item), None)
    number = OSError.errno.__get__(error, OSError) if isinstance(error, OSError) else None
    upstream = p.failure_summary(error)
    return {"stage": _STAGE, "category": "local_contract_refusal" if code or upstream["contract_code"] or upstream["upstream_contract_code"] else "unknown_local_error",
        "contract_code": code, "native_contract_code": upstream["contract_code"],
        "upstream_contract_code": upstream["upstream_contract_code"],
        "errno_name": _ERRNOS.get(number) or upstream["errno_name"],
        "mismatching_fields": upstream["mismatching_fields"]}


def _exact(actual, expected):
    if type(actual) is not type(expected):
        return False
    if type(expected) is dict:
        return set(actual) == set(expected) and all(type(k) is str and _exact(actual[k], expected[k]) for k in expected)
    if type(expected) in (list, tuple):
        return len(actual) == len(expected) and all(_exact(a, b) for a, b in zip(actual, expected))
    return actual == expected


def _digest(value):
    return type(value) is str and re.fullmatch(r"[0-9a-f]{64}", value) is not None


def _head(value):
    return type(value) is str and re.fullmatch(r"[0-9a-f]{40}", value) is not None


def _stamp(value):
    require(type(value) in (list, tuple) and len(value) == 9
        and all(type(item) is int and item >= 0 for item in value), "main_shape")
    return tuple(value)


def _flags(value):
    require(type(value) is int and 0 <= value < 2 ** 32 and value & p.UF_IMMUTABLE, "main_flags")
    return value


def _json(raw, *, wire=False):
    require(type(raw) is bytes and 0 < len(raw) <= (MAXIMUM_WIRE_BYTES if wire else MAXIMUM_FILE_BYTES), "main_wire")
    def pairs(rows):
        result = {}
        for key, value in rows:
            require(key not in result, "main_shape")
            result[key] = value
        return result
    def invalid(unused):
        raise NativeMainReceiptRefusal("REFUSED: main_shape")
    try:
        value = json.loads(raw, object_pairs_hook=pairs, parse_float=invalid, parse_constant=invalid)
    except (ValueError, UnicodeError):
        raise NativeMainReceiptRefusal("REFUSED: main_shape") from None
    require(type(value) is dict and (canonical_json(value) + ("\n" if wire else "")).encode() == raw, "main_shape")
    return value


def _wire(value, fd=1):
    raw = (canonical_json(value) + "\n").encode()
    require(len(raw) <= MAXIMUM_WIRE_BYTES, "main_wire")
    p._write(fd, raw)
    return raw


class _Latched:
    def __init__(self):
        self.failed = False
    def _run(self, operation):
        require(not self.failed, "main_latched")
        try:
            return operation()
        except BaseException:
            self.failed = True
            raise


class _Deadline(_Latched):
    def __init__(self, *, profile=None):
        super().__init__()
        self.begin = self.last = time.monotonic()
        p._bind_profile(self, _profile(profile))
        self.check()
    def check(self):
        def action():
            now = time.monotonic()
            require(type(now) in (int, float) and math.isfinite(now)
                and 0 <= self.begin <= self.last <= now, "main_clock")
            require(now - self.begin <= MAXIMUM_SECONDS, "main_deadline")
            self.last = now
            return MAXIMUM_SECONDS - (now - self.begin)
        return self._run(action)


class _RootDeadline:
    def __init__(self, clock, projection):
        self.clock, self.projection = clock, projection
        profile = _of(clock); p._same_profile(profile, projection)
        p._bind_profile(self, profile)
    def check(self):
        p._same_profile(_of(self), self.clock, self.projection)
        return min(self.clock.check(), self.projection.remaining_seconds())


def _binding(head, remote, operation, *, profile=None):
    profile = _profile(profile)
    require(_head(head) and _head(remote) and type(operation) is str
        and re.fullmatch(r"[0-9a-f]{32}", operation), "main_arguments")
    return _tag({"schema": _schema("si-native-main-bridge-wire-v1", profile), "runtime_head": head,
        "actual_remote": remote, "operation": operation, "protocol_sha256": _protocol(profile),
        "native_policy_sha256": p._policy_sha(profile), "authority": authority()}, profile)


def _packet(raw, binding, event, fields):
    value = _json(raw, wire=True)
    require(set(value) == set(binding) | {"event", *fields}
        and all(_exact(value.get(key), val) for key, val in binding.items())
        and type(value.get("event")) is str and value["event"] == event, "main_binding")
    return value


def _descriptor(value, name, *, profile=None):
    profile = _profile(profile)
    keys = {"schema", "name", "bytes", "sha256", "native_full9", "original_flags", "directory_native_full9"}
    require(type(value) is dict and set(value) == set(_tag(dict.fromkeys(keys), profile))
        and (profile is p.LOCAL_MAIN_V1 or value["storage_profile"] == p._profile_id(profile))
        and value["schema"] == STAMP_SCHEMA and value["name"] == name
        and type(value["bytes"]) is int and 0 < value["bytes"] <= MAXIMUM_FILE_BYTES
        and _digest(value["sha256"]), "main_shape")
    require(_stamp(value["native_full9"])[6] == value["bytes"], "main_shape")
    _stamp(value["directory_native_full9"]); _flags(value["original_flags"])
    return value


def _projection(raw, head, remote, *, profile=None):
    profile = _profile(profile)
    value = _json(raw)
    keys = {"schema", "storage_profile", "runtime_head", "actual_remote", "policy_sha256", "spec_sha256", "nonce", "producer_pid", "actual_kernel_exit", "actual_child_exit", "marker", "inventory", "code_manifest_sha256", "native_inventory_sha256", "config_identity7_sha256", "load_window9_sha256", "root_context_snapshot_sha256", "host_directory_originals", "authority"}
    require(set(value) == keys and value["schema"] == "si-native-root-closure-projection-v1"
        and value["storage_profile"] == p._profile_id(profile)
        and value["runtime_head"] == head and value["actual_remote"] == remote
        and value["policy_sha256"] == p._policy_sha(profile)
        and _exact(value["authority"], p.authority()), "main_binding")
    require(type(value["producer_pid"]) is int and 0 < value["producer_pid"] < 2 ** 31
        and type(value["actual_kernel_exit"]) is int and value["actual_kernel_exit"] == 0
        and type(value["actual_child_exit"]) is int and value["actual_child_exit"] == 0
        and type(value["nonce"]) is str and re.fullmatch(r"[0-9a-f]{32}", value["nonce"]), "main_shape")
    for key in ("spec_sha256", "code_manifest_sha256", "native_inventory_sha256", "config_identity7_sha256", "load_window9_sha256", "root_context_snapshot_sha256"):
        require(_digest(value[key]), "main_shape")
    for name, keys in (("marker", {"sha256", "native_full9", "original_flags"}), ("inventory", {"sha256", "native_full9", "original_flags", "bytes"})):
        row = value[name]
        require(type(row) is dict and set(row) == keys and _digest(row["sha256"]), "main_shape")
        _stamp(row["native_full9"]); _flags(row["original_flags"])
        if name == "inventory": require(type(row["bytes"]) is int and 0 < row["bytes"] <= p.MAXIMUM_NATIVE_BYTES and row["bytes"] == row["native_full9"][6], "main_shape")
    require(type(value["host_directory_originals"]) is dict and set(value["host_directory_originals"]) == {"root-export", "main-receipt"}, "main_shape")
    for row in value["host_directory_originals"].values(): _stamp(row)
    return value


class _Publication(_Latched):
    """Keep initial empty observation separate from one new publication seal."""
    def __init__(self, directory, initial, clock, name):
        super().__init__()
        profile = _of(clock)
        require(type(directory) is p._Directory and p._profile_of(directory) is profile
            and name in {ROOT_PROJECTION, MAIN_RECEIPT}, "main_factory")
        p._bind_profile(self, profile)
        self.directory, self.initial, self.clock, self.name = directory, _stamp(initial), clock, name
        self.files, self.directory_seal, self.closed = None, None, False
        self.check()
        self.files = p._Files(directory.fd, directory.parent, directory.path, self.check, (name,))
    def check(self):
        def action():
            p._same_profile(_of(self), self.clock, self.directory)
            self.clock.check(); self.directory.check()
            require(not self.closed, "main_closed")
            names = set(self.files.originals) if self.files is not None else set()
            require(names <= {self.name} and set(os.listdir(self.directory.fd)) == names, "main_directory")
            a = p._stamp(os.fstat(self.directory.fd)); b = p._stamp(self.directory.path.lstat())
            # This fixed profile requires the observed APFS all-entry nlink
            # contract. This is not a portable ordinary-directory adapter.
            require(a == b and a[:5] == self.initial[:5]
                and a[5] == self.initial[5] + len(names), "main_directory")
            if not names: require(a == self.initial, "main_original")
            if self.directory_seal is not None: require(a == self.directory_seal, "main_original")
        return self._run(action)
    def write(self, raw):
        def action():
            require(self.directory_seal is None and not self.files.originals, "main_factory")
            self.files.write(self.name, raw); self.files.audit(); self.check()
            self.directory_seal = p._stamp(os.fstat(self.directory.fd))
            self.check()
        return self._run(action)
    def descriptor(self):
        self.audit()
        row = self.files.originals[self.name]
        return _tag({"schema": STAMP_SCHEMA, "name": self.name, "bytes": len(row[3]),
            "sha256": hash_bytes(row[3]), "native_full9": list(row[2]),
            "original_flags": p._creator(self.files.creators[self.name])["frozen_flags"],
            "directory_native_full9": list(self.directory_seal)}, _of(self))
    def audit(self):
        return self._run(lambda: (self.check(), self.files.audit()))
    def close(self):
        try:
            if self.files is not None and not self.files.closed: self.files.close()
        except BaseException:
            self.failed = True; raise
        finally: self.closed = True
    def named(self):
        def action():
            self.clock.check(); self.directory.named()
            require(self.closed and self.directory_seal is not None
                and p._stamp(self.directory.path.lstat()) == self.directory_seal, "main_original")
            self.files.named()
            require(p._stamp(self.directory.path.lstat()) == self.directory_seal, "main_original")
        return self._run(action)


class _HeldArtifact(_Latched):
    def __init__(self, directory, descriptor, name, clock):
        super().__init__()
        profile = _of(clock); p._same_profile(profile, directory); p._bind_profile(self, profile)
        self.directory, self.clock = directory, clock
        self._descriptor_raw = canonical_json(_descriptor(descriptor, name, profile=profile))
        self._descriptor_value = json.loads(self._descriptor_raw)
        self.path, self.fd, self.raw, self.closed = directory.path / name, None, None, False
        try:
            directory.check()
            self.fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory.fd)
            require(p._descriptor_access(self.fd) == os.O_RDONLY and os.get_inheritable(self.fd) is False, "main_file")
            self.audit()
        except BaseException:
            self.failed = True; self.close(); raise
    @property
    def descriptor(self):
        return json.loads(self._descriptor_raw)
    def _info(self, info):
        require(stat.S_ISREG(info.st_mode) and info.st_uid == os.getuid()
            and stat.S_IMODE(info.st_mode) == 0o600 and info.st_nlink == 1
            and p._stamp(info) == tuple(self.descriptor["native_full9"])
            and p._file_flags(info) == self.descriptor["original_flags"], "main_original")
    def audit(self):
        def action():
            p._same_profile(_of(self), self.clock, self.directory)
            self.clock.check(); self.directory.check()
            require(not self.closed and set(os.listdir(self.directory.fd)) == {self.descriptor["name"]}
                and p._stamp(os.fstat(self.directory.fd)) == p._stamp(self.directory.path.lstat()) == tuple(self.descriptor["directory_native_full9"]), "main_directory")
            self._info(os.fstat(self.fd)); self._info(self.path.lstat())
            os.lseek(self.fd, 0, os.SEEK_SET); raw = os.read(self.fd, MAXIMUM_FILE_BYTES + 1)
            require(len(raw) == self.descriptor["bytes"] and hash_bytes(raw) == self.descriptor["sha256"]
                and (self.raw is None or self.raw == raw), "main_bytes")
            self.raw = raw; self._info(os.fstat(self.fd)); self._info(self.path.lstat())
        return self._run(action)
    def close(self):
        if self.fd is not None:
            fd, self.fd = self.fd, None
            try: p._close(fd)
            except BaseException: self.failed = True; raise
        self.closed = True
    def named(self):
        def action():
            self.clock.check(); self.directory.named()
            require(p._stamp(self.directory.path.lstat()) == tuple(self.descriptor["directory_native_full9"])
                and set(os.listdir(self.directory.path)) == {self.descriptor["name"]}, "main_directory")
            self._info(self.path.lstat())
            fd = os.open(self.path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
            try:
                self._info(os.fstat(fd)); raw = os.read(fd, MAXIMUM_FILE_BYTES + 1)
                require(raw == self.raw, "main_bytes"); self._info(os.fstat(fd))
            finally: p._close(fd)
            self._info(self.path.lstat())
            require(p._stamp(self.directory.path.lstat()) == tuple(self.descriptor["directory_native_full9"]), "main_directory")
        return self._run(action)


class _Lines(_Latched):
    def __init__(self, fd, clock):
        super().__init__(); self.fd, self.clock, self.pending, self.total = fd, clock, bytearray(), 0
    def read(self):
        def action():
            while True:
                self.clock.check(); index = self.pending.find(b"\n")
                if index >= 0:
                    require(index + 1 <= MAXIMUM_WIRE_BYTES, "main_wire")
                    raw = bytes(self.pending[:index + 1]); del self.pending[:index + 1]; return raw
                require(len(self.pending) < MAXIMUM_WIRE_BYTES, "main_wire")
                ready, unused, unused2 = select.select([self.fd], [], [], min(0.25, self.clock.check()))
                if ready:
                    block = os.read(self.fd, MAXIMUM_WIRE_BYTES - len(self.pending))
                    require(type(block) is bytes and bool(block), "main_wire")
                    self.pending.extend(block); self.total += len(block)
                    require(self.total <= MAXIMUM_PIPE_BYTES, "main_wire")
        return self._run(action)
    def finish(self):
        def action():
            require(not self.pending, "main_wire")
            while True:
                self.clock.check(); ready, unused, unused2 = select.select([self.fd], [], [], min(0.25, self.clock.check()))
                if ready: require(os.read(self.fd, 1) == b"", "main_wire"); return
        return self._run(action)


def _entry(head, remote, operation, *, profile=None):
    profile = _profile(profile)
    global _USED
    require(not _USED, "main_latched"); _USED = True
    clock = _selected(_Deadline, profile=profile); binding = _binding(head, remote, operation, profile=profile)
    _selected(registered, profile=profile); p._guard(head, remote); code = p._Code7(head, remote, clock)
    require(set(code.manifest) == set(code_paths()), "main_code")
    return clock, binding, code


def _directory(kind, *, profile=None):
    return p._Directory(kind, create=False, profile=_profile(profile))


def _hold(state):
    """Unknown lifecycle/unpreserved original bytes are never released or killed."""
    _HELD.append(state)
    while True: time.sleep(1)


def root_export(head, remote, operation, *, input_fd=0, output_fd=1, profile=None):
    profile = _profile(profile)
    _phase("registration"); clock, binding, code = _selected(_entry, head, remote, operation, profile=profile)
    directory = publication = projection = None; failure = None; held = False
    try:
        with p._source_denied():
            _phase("root_coordinate")
            root = p.coordinate_registered(head, remote, profile=profile)
            projection = p.project_root_closure(root)
            raw = projection.canonical_bytes(); body = _selected(_projection, raw, head, remote, profile=profile)
            require(body["code_manifest_sha256"] == hash_payload(code.manifest), "main_code")
            coupled = _RootDeadline(clock, projection)
            _phase("root_export"); directory = _selected(_directory, "root-export", profile=profile)
            publication = _Publication(directory, body["host_directory_originals"]["root-export"], coupled, ROOT_PROJECTION)
            publication.write(raw); descriptor = publication.descriptor(); code.audit(); publication.audit()
            ready = {**binding, "event": "projection_ready", "root_pid": os.getpid(), "projection": descriptor}
            _wire(ready, output_fd)
            _phase("root_handshake"); reader = _Lines(input_fd, coupled)
            ack = _packet(reader.read(), binding, "main_original_projection_open", ("root_pid", "main_pid", "projection_sha256"))
            require(type(ack["main_pid"]) is int and ack["main_pid"] == os.getppid()
                and type(ack["root_pid"]) is int and ack["root_pid"] == os.getpid()
                and ack["projection_sha256"] == descriptor["sha256"], "main_binding")
            reader.finish(); publication.audit(); code.audit(); publication.audit()
            _phase("root_close"); publication.close(); publication.named(); directory.check()
            code.close(); code.named(); publication.named(); directory.close(); directory.named(); publication.named(); coupled.check()
            _wire({**ready, "event": "projection_closed"}, output_fd)
    except BaseException as error:
        failure = error
        if publication is not None and (publication.failed or publication.files and publication.files.originals):
            held = True; _hold({"role": "root", "error": error, "code": code, "directory": directory, "publication": publication, "projection": projection})
        raise
    finally:
        if not held:
            first = failure
            for item in (publication, directory, code):
                if item is not None:
                    try: item.close()
                    except BaseException as error:
                        if first is None: first = error
            if failure is None and first is not None: raise first


def _command(head, remote, operation, *, profile=None):
    value = [p.worker.PYTHON, "-B", "-m", MODULE, "root-export", "--head", head, "--remote", remote, "--operation", operation]
    return value if _profile(profile) is p.LOCAL_MAIN_V1 else [*value, "--profile", "current-main-v2"]


def _launch_root(head, remote, operation, *, profile=None):
    profile = _profile(profile)
    arguments = _command(head, remote, operation, profile=profile); environment = p.worker._environment()
    process = subprocess.Popen(arguments, cwd=ROOT, env=environment, stdin=subprocess.PIPE,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, shell=False, close_fds=True)
    require(type(process) is subprocess.Popen and type(process.pid) is int and process.pid > 0
        and process.stdin is not None and process.stdout is not None and process.stderr is not None, "main_factory")
    row = process, tuple(arguments), hash_payload(environment), sys._getframe(), object()
    p._bind_profile(process, profile); _CHILDREN[process] = row
    return process


def _origin(process):
    row = _CHILDREN.get(process)
    require(type(row) is tuple and len(row) == 5 and row[0] is process
        and type(process) is subprocess.Popen and type(process.args) is list
        and tuple(process.args) == row[1], "main_factory")
    frame = row[3]
    require(type(frame) is FrameType and frame.f_code is _launch_root.__code__ and frame.f_globals is globals()
        and frame.f_locals.get("process") is process
        and frame.f_locals.get("row") is row and frame.f_locals.get("profile") is _of(process)
        and tuple(frame.f_locals.get("arguments", ())) == row[1]
        and hash_payload(frame.f_locals.get("environment")) == row[2], "main_factory")
    return row


class _Pump(_Latched):
    def __init__(self, process, clock):
        super().__init__(); _origin(process); p._bind_profile(self, _of(process))
        self.process, self.clock = process, clock
        self.stdout, self.stderr, self.pending, self.blocks = bytearray(), bytearray(), bytearray(), []
        self.open = {process.stdout.fileno(): "stdout", process.stderr.fileno(): "stderr"}
        for fd in self.open: os.set_blocking(fd, False)
    def _step(self):
        self.clock.check()
        ready, unused, unused2 = select.select(list(self.open), [], [], min(0.25, self.clock.check()))
        for fd in ready:
            try: block = os.read(fd, MAXIMUM_WIRE_BYTES)
            except BlockingIOError: continue
            if not block: del self.open[fd]; continue
            role = self.open[fd]; self.blocks.append((role, block))  # retain BEFORE any refusal
            target = self.stdout if role == "stdout" else self.stderr; target.extend(block)
            if role == "stdout": self.pending.extend(block)
            require(len(target) <= MAXIMUM_PIPE_BYTES and role != "stderr", "main_negative")
    def read(self):
        def action():
            while True:
                index = self.pending.find(b"\n")
                if index >= 0:
                    require(index + 1 <= MAXIMUM_WIRE_BYTES, "main_wire")
                    raw = bytes(self.pending[:index + 1]); del self.pending[:index + 1]; return raw
                require(len(self.pending) < MAXIMUM_WIRE_BYTES and self.process.stdout.fileno() in self.open, "main_wire")
                self._step()
        return self._run(action)
    def finish(self):
        def action():
            require(not self.pending, "main_wire")
            while self.open:
                self._step(); require(not self.pending, "main_wire")
            require(not self.stderr, "main_negative")
            status = self.process.wait(timeout=max(0.001, self.clock.check()))
            require(type(status) is int and status == 0, "main_exit")
            self.clock.check()
            origin = _origin(self.process)
            frame = sys._getframe()
            wait = origin, status, hash_bytes(bytes(self.stdout)), hash_bytes(bytes(self.stderr)), frame, object()
            require(self.process not in _WAITS, "main_factory"); _WAITS[self.process] = wait
            return wait
        return self._run(action)


def _wait(process, pump):
    row = _WAITS.get(process); origin = _origin(process)
    require(type(row) is tuple and len(row) == 6 and row[0] is origin and type(row[1]) is int and row[1] == 0
        and row[2] == hash_bytes(bytes(pump.stdout)) and row[3] == hash_bytes(bytes(pump.stderr))
        and not pump.open and not pump.pending and not pump.stderr, "main_factory")
    frame = row[4]
    require(type(frame) is FrameType and frame.f_code is _PUMP_WAIT_CODE and frame.f_globals is globals()
        and frame.f_locals.get("self") is pump and pump.process is process
        and frame.f_locals.get("wait") is row and frame.f_locals.get("origin") is origin
        and frame.f_locals.get("status") == 0, "main_factory")
    return row


def _close_all(items, primary=None):
    first = primary
    for item in items:
        if item is not None:
            try: item.close()
            except BaseException as error:
                if first is None: first = error
    if first is not None and primary is None: raise first


def _config(head, remote, body, code, *, profile=None):
    profile = _profile(profile)
    directory = _selected(_directory, "bootstrap", profile=profile); inputs = None
    try:
        inputs = p._Inputs(directory)
        raw = inputs.read("launch.spec.json")
        require(hash_bytes(raw) == body["spec_sha256"], "main_code")
        spec = _json(raw)
        require(raw == canonical_json(p._payload(head, remote, code.manifest, spec["observer"], profile=profile)).encode(), "main_code")
        import plistlib
        require(inputs.read("job.plist") == plistlib.dumps(p.build_launchd_plist(head, remote, hash_bytes(raw), spec["observer"], profile=profile), sort_keys=True), "main_code")
        require(p.config_identity7_sha256(inputs) == body["config_identity7_sha256"], "main_original")
        return directory, inputs
    except BaseException as error:
        _close_all((inputs, directory), error); raise


def _originals(head, remote, body, code, clock):
    profile = _of(clock)
    marker = body["marker"]
    reader = p._OriginalRead(head, remote, body["spec_sha256"], {"nonce": body["nonce"]}, body["producer_pid"],
        {"sha256": marker["sha256"], "stamp": marker["native_full9"], "original_flags": marker["original_flags"]}, profile=profile)
    try:
        require(hash_payload(reader.inventory["code_manifest"]) == body["code_manifest_sha256"]
            and _exact(reader.inventory["code_manifest"], code.manifest)
            and hash_payload(reader.native) == body["native_inventory_sha256"], "main_code")
        require(_exact(body["inventory"], {"sha256": reader.marker["inventory_sha256"],
            "native_full9": reader.marker["inventory_original_stamp"],
            "original_flags": reader.marker["inventory_original_flags"],
            "bytes": reader.marker["inventory_bytes"]}), "main_original")
        reader.current_association(clock); reader.audit()
        return reader
    except BaseException:
        reader.close(); raise


class MainReceiptObservation:
    __slots__ = ("_anchor",)
    def __init__(self): raise NativeMainReceiptRefusal("REFUSED: main_factory")
    def public_summary(self):
        try:
            require(id(self) not in _OBSERVED_FAILED, "main_latched")
            row = _OBSERVED.get(id(self))
            require(type(self) is MainReceiptObservation and type(row) is tuple and len(row) == 6
                and row[0] is self and self._anchor is row, "main_factory")
            frame = row[5]
            require(type(frame) is FrameType and frame.f_code is _COORDINATE_CODE and frame.f_globals is globals()
                and frame.f_locals.get("value") is self and frame.f_locals.get("row") is row
                and frame.f_locals.get("process") is row[2] and frame.f_locals.get("pump") is row[3]
                and frame.f_locals.get("clock") is row[4]
                and _of(self) is _of(row[4]), "main_factory")
            _wait(row[2], row[3]); row[4].check()
            return json.loads(row[1])
        except BaseException:
            if type(self) is MainReceiptObservation and id(self) in _OBSERVED: _OBSERVED_FAILED.add(id(self))
            raise


def _public_packet(receipt, descriptor):
    require(receipt["storage_profile"] in {p._profile_id(p.LOCAL_MAIN_V1), p._profile_id(p.LOCAL_MAIN_CURRENT_V2)}, "main_binding")
    profile = _profile(p.LOCAL_MAIN_CURRENT_V2 if receipt["storage_profile"] == p._profile_id(p.LOCAL_MAIN_CURRENT_V2) else p.LOCAL_MAIN_V1)
    projection = receipt["root_projection"]
    return _tag({"schema": _schema("si-native-main-observation-v1", profile), "status": "closed_candidate_requires_outer_actual_exit_and_committed_anchor",
        "runtime_head": receipt["runtime_head"], "actual_remote": receipt["actual_remote"], "operation": receipt["operation"],
        "protocol_sha256": receipt["protocol_sha256"], "native_policy_sha256": receipt["native_policy_sha256"],
        "receipt_sha256": descriptor["sha256"], "receipt_native_full9_json": canonical_json(descriptor["native_full9"]),
        "receipt_native_full9_sha256": hash_payload(descriptor["native_full9"]),
        "receipt_directory_full9_json": canonical_json(descriptor["directory_native_full9"]),
        "receipt_directory_full9_sha256": hash_payload(descriptor["directory_native_full9"]),
        "receipt_original_flags": descriptor["original_flags"], "receipt_bytes": descriptor["bytes"],
        "projection_sha256": projection["sha256"], "projection_native_full9_sha256": hash_payload(projection["native_full9"]),
        "actual_root_exit": 0, "authority": authority()}, profile)


def coordinate_registered(head, remote, operation=None, *, profile=None):
    profile = _profile(profile)
    operation = secrets.token_hex(16) if operation is None else operation
    _phase("registration"); clock, binding, code = _selected(_entry, head, remote, operation, profile=profile)
    p._same_profile(profile, clock)
    process = pump = root_directory = root_file = reader = config_directory = config = main_directory = publication = None
    failure = None; held = False
    try:
        with p._source_denied():
            _phase("main_spawn"); process = _selected(_launch_root, head, remote, operation, profile=profile)
            p._same_profile(profile, process, clock); pump = _Pump(process, clock)
            _phase("main_receive"); ready_raw = pump.read()
            ready = _packet(ready_raw, binding, "projection_ready", ("root_pid", "projection"))
            require(type(ready["root_pid"]) is int and ready["root_pid"] == process.pid, "main_binding")
            descriptor = _descriptor(ready["projection"], ROOT_PROJECTION, profile=profile)
            root_directory = _selected(_directory, "root-export", profile=profile); root_file = _HeldArtifact(root_directory, descriptor, ROOT_PROJECTION, clock)
            body = _selected(_projection, root_file.raw, head, remote, profile=profile)
            reader = _originals(head, remote, body, code, clock); config_directory, config = _selected(_config, head, remote, body, code, profile=profile)
            root_file.audit(); reader.audit(); config.audit(); clock.check()
            ack = {**binding, "event": "main_original_projection_open", "root_pid": process.pid,
                "main_pid": os.getpid(), "projection_sha256": descriptor["sha256"]}
            process.stdin.write((canonical_json(ack) + "\n").encode()); process.stdin.flush(); process.stdin.close()
            closed_raw = pump.read(); closed = _packet(closed_raw, binding, "projection_closed", ("root_pid", "projection"))
            require(_exact(closed, {**ready, "event": "projection_closed"}), "main_binding")
            _phase("main_wait"); pump.finish(); wait = _wait(process, pump)
            code.audit(); config.audit(); reader.current_association(clock); reader.audit(); root_file.audit(); clock.check()
            _phase("main_publish"); main_directory = _selected(_directory, "main-receipt", profile=profile)
            publication = _Publication(main_directory, body["host_directory_originals"]["main-receipt"], clock, MAIN_RECEIPT)
            receipt = {"schema": _schema("si-native-main-counter-receipt-v1", profile), "runtime_head": head, "actual_remote": remote,
                "operation": operation, "protocol_sha256": _protocol(profile), "native_policy_sha256": p._policy_sha(profile),
                "storage_profile": p._profile_id(profile), "root_projection": descriptor,
                "root_pid": process.pid, "actual_root_exit": wait[1], "root_stdout_sha256": wait[2],
                "root_stderr_sha256": wait[3], "root_ready_sha256": hash_bytes(ready_raw), "root_closed_sha256": hash_bytes(closed_raw),
                "command_sha256": hash_payload(list(_origin(process)[1])), "environment_sha256": _origin(process)[2],
                "code_manifest": code.manifest, "root_context_snapshot_sha256": body["root_context_snapshot_sha256"],
                "native_inventory_sha256": body["native_inventory_sha256"], "status": "candidate_requires_independent_outer_actual_exit_and_committed_anchor", "authority": authority()}
            receipt_raw = canonical_json(receipt).encode(); require(len(receipt_raw) <= MAXIMUM_FILE_BYTES, "main_shape")
            publication.write(receipt_raw); receipt_descriptor = publication.descriptor()
            code.audit(); config.audit(); reader.audit(); root_file.audit(); publication.audit(); _wait(process, pump); clock.check()
            # No subsequent Git/native callbacks may obscure the final original audit.
            publication.close(); publication.named(); reader.close(); reader.named(); config.close(); config.audit(named=True)
            code.close(); code.named(); root_file.close(); root_file.named()
            main_directory.close(); main_directory.named(); publication.named()
            root_directory.close(); root_directory.named(); root_file.named()
            config_directory.close(); config_directory.named(); config.audit(named=True)
            reader.named(); publication.named(); root_file.named(); clock.check()
            public = _public_packet(receipt, receipt_descriptor)
    except BaseException as error:
        failure = error
        # poll()/caller flags cannot establish the owned wait, drained EOF or
        # preservation of still unread pipe bytes. Retain every pre-wait error.
        if process is not None and (process not in _WAITS or pump is not None and (pump.failed or pump.stderr)):
            held = True; _hold({"role": "main", "process": process, "pump": pump, "code": code, "root_directory": root_directory,
                "root_file": root_file, "reader": reader, "config_directory": config_directory, "config": config,
                "main_directory": main_directory, "publication": publication, "error": error})
        raise
    finally:
        if not held:
            _close_all((publication, reader, config, root_file, main_directory, root_directory, config_directory, code), failure)
            if process is not None:
                _close_all((process.stdin, process.stdout, process.stderr), failure)
    clock.check(); _wait(process, pump)
    value = object.__new__(MainReceiptObservation)
    row = value, canonical_json(public), process, pump, clock, sys._getframe()
    p._bind_profile(value, profile); value._anchor = row; _OBSERVED[id(value)] = row
    return value


class _Anchor(_Latched):
    def __init__(self, head, *, profile=None):
        profile = _profile(profile); p._bind_profile(self, profile)
        super().__init__(); self.path, self.fd, self.closed = ROOT / _anchor_path(profile), None, False
        require(self.path.is_file() and not self.path.is_symlink() and self.path.resolve() == self.path, "main_anchor_pending")
        try:
            self.fd = os.open(self.path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
            info = os.fstat(self.fd)
            require(stat.S_ISREG(info.st_mode) and info.st_uid == os.getuid() and info.st_nlink == 1
                and not stat.S_IMODE(info.st_mode) & 0o022 and 0 < info.st_size <= MAXIMUM_FILE_BYTES, "main_anchor_changed")
            self.original = p._stamp(info); self.raw = os.read(self.fd, MAXIMUM_FILE_BYTES + 1)
            require(len(self.raw) == info.st_size and self.raw == p._git(["show", head + ":" + _anchor_path(profile).as_posix()]), "main_anchor_changed")
            self.audit()
        except BaseException:
            self.failed = True; self.close(); raise
    def audit(self):
        def action():
            require(not self.closed and self.path.resolve() == self.path
                and p._stamp(os.fstat(self.fd)) == p._stamp(self.path.lstat()) == self.original, "main_anchor_changed")
            os.lseek(self.fd, 0, os.SEEK_SET); require(os.read(self.fd, MAXIMUM_FILE_BYTES + 1) == self.raw, "main_anchor_changed")
            require(self.path.resolve() == self.path
                and p._stamp(os.fstat(self.fd)) == p._stamp(self.path.lstat()) == self.original, "main_anchor_changed")
        return self._run(action)
    def close(self):
        if self.fd is not None:
            fd, self.fd = self.fd, None
            try: p._close(fd)
            except BaseException: self.failed = True; raise
        self.closed = True
    def named(self):
        return self._run(lambda: require(self.path.resolve() == self.path
            and p._stamp(self.path.lstat()) == self.original, "main_anchor_changed"))


def _anchor_value(value, head, *, profile=None):
    profile = _profile(profile)
    keys = {"schema", "runtime_head", "native_policy_sha256", "protocol_sha256", "receipt_sha256", "receipt_native_full9_sha256", "receipt_directory_full9_sha256", "receipt_original_flags", "projection_sha256", "projection_native_full9_sha256", "outer_stdout_sha256", "outer_actual_exit", "outer_stderr_bytes", "outer_elapsed_ns"}
    require(set(value) == set(_tag(dict.fromkeys(keys), profile)) and value["schema"] == _schema("si-native-main-committed-anchor-v1", profile)
        and (profile is p.LOCAL_MAIN_V1 or value["storage_profile"] == p._profile_id(profile))
        and _head(value["runtime_head"]) and value["native_policy_sha256"] == p._policy_sha(profile)
        and value["protocol_sha256"] == _protocol(profile)
        and type(value["outer_actual_exit"]) is int and value["outer_actual_exit"] == 0
        and type(value["outer_stderr_bytes"]) is int and value["outer_stderr_bytes"] == 0
        and type(value["outer_elapsed_ns"]) is int and 0 <= value["outer_elapsed_ns"] <= MAXIMUM_SECONDS * 10 ** 9,
        "main_anchor_changed")
    for key in ("receipt_sha256", "receipt_native_full9_sha256", "receipt_directory_full9_sha256", "projection_sha256", "projection_native_full9_sha256", "outer_stdout_sha256"):
        require(_digest(value[key]), "main_anchor_changed")
    _flags(value["receipt_original_flags"])
    try:
        result = subprocess.run(["git", "merge-base", "--is-ancestor", value["runtime_head"], head], cwd=ROOT,
            env=p.worker._environment(), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            check=False, timeout=30)
    except subprocess.TimeoutExpired:
        raise NativeMainReceiptRefusal("REFUSED: main_anchor_changed") from None
    require(type(result.returncode) is int and result.returncode == 0, "main_anchor_changed")
    return value


def _anchor(head, *, profile=None):
    profile = _profile(profile)
    path = ROOT / _anchor_path(profile)
    require(path.is_file() and not path.is_symlink(), "main_anchor_pending")
    held = _selected(_Anchor, head, profile=profile)
    try:
        raw = held.raw
        value = _json(raw[:-1] if raw.endswith(b"\n") else raw)
        _selected(_anchor_value, value, head, profile=profile); held.audit()
        return value, held
    except BaseException:
        held.close(); raise


class AuthenticatedDurableMainReceipt:
    __slots__ = ("_anchor",)
    def __init__(self): raise NativeMainReceiptRefusal("REFUSED: main_factory")
    def validate(self):
        try:
            require(id(self) not in _AUTHENTICATED_FAILED, "main_latched")
            row = _AUTHENTICATED.get(id(self))
            require(type(self) is AuthenticatedDurableMainReceipt and type(row) is tuple and len(row) == 4
                and row[0] is self and self._anchor is row and type(row[2]) is _Loaded, "main_factory")
            frame = row[3]
            require(type(frame) is FrameType and frame.f_code is _LOAD_CODE and frame.f_globals is globals()
                and frame.f_locals.get("value") is self and frame.f_locals.get("row") is row
                and frame.f_locals.get("loaded") is row[2]
                and _of(self) is _of(row[2]), "main_factory")
            return row[2].validate()
        except BaseException:
            if type(self) is AuthenticatedDurableMainReceipt and id(self) in _AUTHENTICATED: _AUTHENTICATED_FAILED.add(id(self))
            raise
    def public_summary(self):
        self.validate(); return json.loads(_AUTHENTICATED[id(self)][1])


class _Loaded(_Latched):
    def __init__(self, head, remote, clock, code, anchor, anchor_holder):
        profile = _of(clock); p._bind_profile(self, profile)
        super().__init__(); self.head, self.remote, self.clock, self.code = head, remote, clock, code
        self.anchor, self.anchor_holder, self.closed = anchor, anchor_holder, False
        self.main_directory = self.main_file = self.root_directory = self.root_file = self.reader = self.config_directory = self.config = None
        try:
            self.main_directory = _selected(_directory, "main-receipt", profile=profile)
            info = os.stat(MAIN_RECEIPT, dir_fd=self.main_directory.fd, follow_symlinks=False)
            original = p._stamp(info); directory_original = p._stamp(os.fstat(self.main_directory.fd))
            # These are comparisons with INDEPENDENT committed original digests,
            # never a newly sampled stamp substituted for a missing seal.
            require(hash_payload(list(original)) == anchor["receipt_native_full9_sha256"]
                and hash_payload(list(directory_original)) == anchor["receipt_directory_full9_sha256"], "main_original")
            desc = {"schema": STAMP_SCHEMA, "name": MAIN_RECEIPT, "bytes": original[6], "sha256": anchor["receipt_sha256"],
                "native_full9": list(original), "original_flags": anchor["receipt_original_flags"], "directory_native_full9": list(directory_original)}
            desc = _tag(desc, profile)
            self.main_file = _HeldArtifact(self.main_directory, desc, MAIN_RECEIPT, clock)
            self.receipt = _json(self.main_file.raw)
            self._receipt()
            self.root_directory = _selected(_directory, "root-export", profile=profile)
            self.root_file = _HeldArtifact(self.root_directory, self.receipt["root_projection"], ROOT_PROJECTION, clock)
            body = _selected(_projection, self.root_file.raw, anchor["runtime_head"], self.receipt["actual_remote"], profile=profile)
            require(hash_bytes(self.root_file.raw) == anchor["projection_sha256"]
                and hash_payload(self.receipt["root_projection"]["native_full9"]) == anchor["projection_native_full9_sha256"], "main_original")
            historical = self.receipt["code_manifest"]
            require(set(historical) == set(code_paths()) and all(_digest(value) for value in historical.values())
                and hash_payload(historical) == body["code_manifest_sha256"], "main_code")
            for name, digest in historical.items():
                require(hash_bytes(p._git(["show", anchor["runtime_head"] + ":" + name])) == digest, "main_code")
            # OriginalReader consumes only the exported original seals. It does
            # not and cannot mint the vanished Root closure capability.
            historical_code = SimpleNamespace(manifest=historical)
            self.reader = _originals(anchor["runtime_head"], self.receipt["actual_remote"], body, historical_code, clock)
            self.config_directory, self.config = _selected(_config, anchor["runtime_head"], self.receipt["actual_remote"], body, historical_code, profile=profile)
            self.body = body
            public = _public_packet(self.receipt, self.main_file.descriptor)
            require(hash_bytes((canonical_json(public) + "\n").encode()) == anchor["outer_stdout_sha256"], "main_anchor_changed")
            self.validate()
        except BaseException:
            self.failed = True
            # Cleanup failure must not replace the refusal that is already propagating.
            try: self.close()
            except BaseException: pass
            raise
    def _receipt(self):
        profile = _of(self); r = self.receipt
        keys = {"schema", "runtime_head", "actual_remote", "operation", "protocol_sha256", "native_policy_sha256", "storage_profile", "root_projection", "root_pid", "actual_root_exit", "root_stdout_sha256", "root_stderr_sha256", "root_ready_sha256", "root_closed_sha256", "command_sha256", "environment_sha256", "code_manifest", "root_context_snapshot_sha256", "native_inventory_sha256", "status", "authority"}
        require(set(r) == keys and r["schema"] == _schema("si-native-main-counter-receipt-v1", profile)
            and r["runtime_head"] == self.anchor["runtime_head"] and _head(r["actual_remote"])
            and r["protocol_sha256"] == _protocol(profile) and r["native_policy_sha256"] == p._policy_sha(profile)
            and r["storage_profile"] == p._profile_id(profile) and _exact(r["authority"], authority())
            and r["status"] == "candidate_requires_independent_outer_actual_exit_and_committed_anchor"
            and type(r["root_pid"]) is int and r["root_pid"] > 0
            and type(r["actual_root_exit"]) is int and r["actual_root_exit"] == 0
            and r["root_stderr_sha256"] == hash_bytes(b""), "main_shape")
        _descriptor(r["root_projection"], ROOT_PROJECTION, profile=profile)
        require(type(r["operation"]) is str and re.fullmatch(r"[0-9a-f]{32}", r["operation"]), "main_shape")
        for key in ("root_stdout_sha256", "root_stderr_sha256", "root_ready_sha256", "root_closed_sha256", "command_sha256", "environment_sha256", "root_context_snapshot_sha256", "native_inventory_sha256"):
            require(_digest(r[key]), "main_shape")
    def validate(self):
        def action():
            require(not self.closed, "main_closed"); self.clock.check(); self.code.audit()
            self.anchor_holder.audit()
            self.main_file.audit(); self.root_file.audit()
            self.reader.current_association(self.clock); self.reader.audit(); self.config.audit()
            require(self.receipt["root_context_snapshot_sha256"] == self.body["root_context_snapshot_sha256"]
                and self.receipt["native_inventory_sha256"] == self.body["native_inventory_sha256"], "main_binding")
            return True
        return self._run(action)
    def close(self):
        if self.closed: return
        first = None
        for item in (self.reader, self.config, self.main_file, self.root_file, self.main_directory, self.root_directory, self.config_directory, self.code, self.anchor_holder):
            if item is not None:
                try: item.close()
                except BaseException as error:
                    if first is None: first = error
        self.closed = True
        # An already latched item has raised its own refusal. Auditing it again would
        # only raise main_latched and replace that primary, so it is not reread; the
        # receipt stays failed, so validate() still refuses.
        latched = lambda item: getattr(item, "failed", False) is True
        if any(latched(item) for item in (self.code, self.reader, self.config, self.main_file,
                self.root_file, self.anchor_holder, self.clock)):
            self.failed = True
        for item in (self.code, self.reader, self.config, self.main_file, self.root_file):
            if item is not None and not latched(item):
                try: item.audit(named=True) if type(item) is p._Inputs else item.named()
                except BaseException as error:
                    if first is None: first = error
        if not latched(self.anchor_holder):
            try: self.anchor_holder.named()
            except BaseException as error:
                if first is None: first = error
        if not latched(self.clock):
            try: self.clock.check()
            except BaseException as error:
                if first is None: first = error
        if first is not None: self.failed = True; raise first


@contextmanager
def load_registered(head, remote, *, profile=None):
    """Held custody-only receipt; pending anchor refuses before private I/O."""
    profile = _profile(profile)
    _phase("loader"); clock = _selected(_Deadline, profile=profile); _selected(registered, profile=profile); p._guard(head, remote)
    anchor, anchor_holder = _selected(_anchor, head, profile=profile)
    code = loaded = primary = None
    try:
        code = p._Code7(head, remote, clock)
        with p._source_denied():
            loaded = _Loaded(head, remote, clock, code, anchor, anchor_holder)
            value = object.__new__(AuthenticatedDurableMainReceipt)
            summary = _tag({"status": "authenticated_durable_main_custody_observation", "runtime_head": anchor["runtime_head"],
                "receipt_sha256": anchor["receipt_sha256"], "projection_sha256": anchor["projection_sha256"], "authority": authority()}, profile)
            row = value, canonical_json(summary), loaded, sys._getframe()
            p._bind_profile(value, profile); value._anchor = row; _AUTHENTICATED[id(value)] = row
            yield value
            loaded.validate()
    except BaseException as error:
        primary = error; raise
    finally:
        # A close failure reports only when nothing else has already refused.
        try:
            if loaded is not None: loaded.close()
            else: _close_all((code, anchor_holder), primary)
        except BaseException:
            if primary is None: raise



COUNT_PRODUCTION_MAIN_POLICY_SHA256 = "ed0e913e9421c3b3f9379b31db79e7be3bad1f45696e0421c0b2cb3c9b713c3f"
_COUNT_SCHEMA = "si-count-production-stage-a-v1"
_COUNT_LINE_BYTES, _COUNT_PIPE_BYTES = 65536, 1024 * 1024
_COUNT_INVOCATIONS, _COUNT_ROOT_ROLES, _COUNT_WORKER_ROLES = {}, {}, {}
_COUNT_CHILDREN, _COUNT_WAITS, _COUNT_OPENINGS, _COUNT_CLOSED = {}, {}, {}, {}
_COUNT_HELD = []
_COUNT_ROLE_FAILED, _COUNT_OPENING_FAILED = set(), set()
_COUNT_ACKS, _COUNT_DRAINS, _COUNT_CHILD_EOF = {}, {}, {}
_COUNT_ROLE_STATES, _COUNT_READERS, _COUNT_CHILD_FAILED = {}, {}, set()
_COUNT_AUDIT_FAILED=set()
_COUNT_POPEN_TYPE = subprocess.Popen
_COUNT_BOOTSTRAP = ("import sys;sys.path.insert(0," + repr(str(ROOT)) + ")\n"
    + p.count_production_namespace_bootstrap()
    + "from scripts import short_interest_native_main_receipt as m;raise SystemExit(m.main(sys.argv[1:]))")


def count_production_main_policy():
    return {"schema": _COUNT_SCHEMA + "-Main-policy", "native_lifecycle_policy_sha256": p.COUNT_PRODUCTION_POLICY_SHA256,
        "roles": ["Main", "Root", "GUI_producer", "source_worker"], "maximum_seconds": 3600,
        "line_bytes": _COUNT_LINE_BYTES, "pipe_bytes": _COUNT_PIPE_BYTES,
        "opening": "Main_original_readonly_opens_creator_derived_root_native_code_identity_before_ACK",
        "bootstrap_sha256":hash_bytes(_COUNT_BOOTSTRAP.encode()),
        "CLI_roles":["count-production-coordinate","count-production-root","count-production-worker"],
        "events":["production_opening","main_open_ack","production_acknowledged","main_drain",
            "worker_source_blocked_closed","producer_source_blocked_closed","root_source_blocked_closed"],
        "opaque_receivers":"Root_original_fd0_pipe_role_frame_nonce_issued_ACK_and_drain_not_raw_JSON_caps",
        "readonly_observer":"original_root4_gid4_native9_signed_int32_fsid_node6_backing5_parents_system_tuple_and_exact_unique_all_code_stamp9_SHA_no_root_full9_claim",
        "identity": "private_owned_Popen_pipes_GUI_kernel_nonce_and_original_creation_not_saved_JSON_or_local_FDnumber",
        "deadline": "original_minimum_Main_Root_worker_session_volume_no_ACK_reset",
        "closure": "sourceworker_original_wait0_bothEOF_Root_GUI_kernel0_Main_original_Root_wait0_bothEOF_original_audits",
        "worker_action": "fixed_source_BLOCKED_body_no_callback_permission_budget_or_engine",
        "authority": p.count_production_authority()}


def count_production_main_registered():
    require(type(COUNT_PRODUCTION_MAIN_POLICY_SHA256) is str and re.fullmatch(r"[0-9a-f]{64}",COUNT_PRODUCTION_MAIN_POLICY_SHA256)
        and hash_payload(count_production_main_policy())==COUNT_PRODUCTION_MAIN_POLICY_SHA256,"main_unregistered")
    p.count_production_registered()


def _count_json(raw):
    require(type(raw) is bytes and 0<len(raw)<=_COUNT_LINE_BYTES and raw.endswith(b"\n"),"main_wire")
    def pairs(items):
        result={}
        for key,value in items:
            require(type(key) is str and key not in result,"main_wire");result[key]=value
        return result
    try:value=json.loads(raw,object_pairs_hook=pairs,parse_constant=lambda unused:require(False,"main_wire"))
    except (ValueError,UnicodeError,RecursionError):raise NativeMainReceiptRefusal("REFUSED: main_wire") from None
    require(type(value) is dict and (canonical_json(value)+"\n").encode()==raw,"main_wire")
    return value


def _count_write(fd,value):
    raw=(canonical_json(value)+"\n").encode();require(len(raw)<=_COUNT_LINE_BYTES,"main_wire")
    offset=0
    while offset<len(raw):
        count=os.write(fd,raw[offset:]);require(type(count) is int and 0<count<=len(raw)-offset,"main_wire");offset+=count


def _count_common(value,head,remote,nonce):
    require(type(value) is dict and value.get("schema")==_COUNT_SCHEMA and value.get("head")==head
        and value.get("remote")==remote and value.get("operation")==nonce,"main_binding")


def _count_positive_write(file,raw):
    require(type(raw) is bytes and 0<len(raw)<=_COUNT_LINE_BYTES,"main_wire")
    offset=0
    while offset<len(raw):
        count=file.write(raw[offset:]);require(type(count) is int and 0<count<=len(raw)-offset,"main_wire");offset+=count
    file.flush()


def _count_pipe_pin(file):
    fd=file.fileno();info=os.fstat(fd)
    require(type(fd) is int and fd>=0 and stat.S_ISFIFO(info.st_mode),"main_factory")
    return file,fd,info.st_dev,info.st_ino,info.st_uid,info.st_gid,info.st_mode,fcntl.fcntl(fd,fcntl.F_GETFL),fcntl.fcntl(fd,fcntl.F_GETFD)


def _count_pipe_check(original,*,closed=False):
    file,fd,*unused=original
    if closed:
        require(file.closed is True,"main_closed");return
    require(file.closed is False and file.fileno()==fd and _count_pipe_pin(file)==original,"main_factory")


class _CountOwnedChild(_Latched):
    """Original process and privately retained original pipe transcript."""
    def __init__(self,process,argv,environment,clock,owner,role,frame):
        caller=sys._getframe(1)
        require(caller is frame and caller.f_code in (_count_spawn.__code__,
            globals().get("_COUNT_SOURCE_SPAWN_CODE")) and caller.f_globals is globals(),"main_factory")
        super().__init__();self.process,self.clock,self.owner,self.role=process,clock,owner,role
        opened={process.stdout.fileno():"stdout",process.stderr.fileno():"stderr"}
        for fd in opened:os.set_blocking(fd,False)
        pins=tuple(_count_pipe_pin(file) for file in (process.stdin,process.stdout,process.stderr))
        origin=(self,process,tuple(argv),hash_payload(environment),clock,owner,role,frame,pins,process.pid,object())
        self.origin=origin;_COUNT_CHILDREN[self]=origin;self.input_closed=False
        _count_channel_access(self,birth={"stdout":bytearray(),"stderr":bytearray(),"pending":bytearray(),
            "blocks":[],"open":opened,"EOF":(),"failed":False,"origin":origin})
        _COUNT_CHILD_EOF[self]=()
    @property
    def stdout(self):return bytes(_count_channel_access(self)["stdout"])
    @property
    def stderr(self):return bytes(_count_channel_access(self)["stderr"])
    @property
    def pending(self):return bytes(_count_channel_access(self)["pending"])
    @pending.setter
    def pending(self,unused):_COUNT_CHILD_FAILED.add(self);raise NativeMainReceiptRefusal("REFUSED: main_original")
    @property
    def open(self):return dict(_count_channel_access(self)["open"])
    @property
    def blocks(self):return tuple(_count_channel_access(self)["blocks"])
    def _run(self,action):
        state=_count_channel_access(self)
        require(not state["failed"] and self not in _COUNT_CHILD_FAILED and not self.failed,"main_latched")
        try:return action()
        except BaseException:state["failed"]=True;_COUNT_CHILD_FAILED.add(self);self.failed=True;raise
    def _origin(self):
        state=_count_channel_access(self);original=state["origin"]
        require(_COUNT_CHILDREN.get(self) is original and original is self.origin and original[0] is self
            and original[1] is self.process and type(self.process) is _COUNT_POPEN_TYPE
            and tuple(self.process.args)==original[2] and type(self.process.pid) is int and self.process.pid==original[9]
            and original[4] is self.clock and original[5] is self.owner and original[6]==self.role,"main_factory")
        frame=original[7]
        require(type(frame) is FrameType and frame.f_code in (_count_spawn.__code__,
            globals().get("_COUNT_SOURCE_SPAWN_CODE")) and frame.f_globals is globals()
            and frame.f_locals.get("process") is self.process and frame.f_locals.get("owner") is self.owner
            and tuple(frame.f_locals.get("argv",()))==original[2]
            and hash_payload(frame.f_locals.get("environment"))==original[3],"main_factory")
        for index,file in enumerate((self.process.stdin,self.process.stdout,self.process.stderr)):
            require(file is original[8][index][0],"main_factory")
            _count_pipe_check(original[8][index],closed=(index==0 and self.input_closed))
        require(_COUNT_CHILD_EOF.get(self) is state["EOF"],"main_original")
        return original
    def live(self):
        def action():
            self._origin();self.clock.check();require(self.process.poll() is None,"main_exit")
            require(not self.stderr,"main_negative")
        return self._run(action)
    def _step(self, *, settling=False):
        _CountOwnedChild._origin(self);state=_count_channel_access(self)
        if settling:
            caller=sys._getframe(1)
            require(caller.f_code is _CountOwnedChild._settle_negative.__code__
                and caller.f_globals is globals() and caller.f_locals.get("self") is self
                and state["failed"],"main_factory")
            timeout=.25
        else:
            self.clock.check()
            timeout=min(.25,self.clock.check())
        ready,unused,unused2=select.select(list(state["open"]),[],[],timeout)
        for fd in ready:
            role=state["open"][fd]
            require(len(state[role])<=_COUNT_PIPE_BYTES,"main_negative")
            # In settlement, keep the original transcript and read at most one
            # byte beyond its cap to distinguish exact EOF from excess output.
            size=min(_COUNT_LINE_BYTES,_COUNT_PIPE_BYTES-len(state[role])+1) if settling else _COUNT_LINE_BYTES
            try:block=os.read(fd,size)
            except BlockingIOError:continue
            if not block:
                _count_record_EOF(self,fd,role,block);del state["open"][fd];continue
            state["blocks"].append((role,block))
            state[role].extend(block)
            if role=="stdout":state["pending"].extend(block)
            require(len(state[role])<=_COUNT_PIPE_BYTES and (settling or not state["stderr"]),"main_negative")
    def _check_output_eof(self):
        _CountOwnedChild._origin(self);state=_count_channel_access(self);observed=state["EOF"]
        require(not state["open"] and type(observed) is tuple and len(observed)==2
            and {entry[0] for entry in observed}=={"stdout","stderr"},"main_factory")
        for role,fd,frame in observed:
            require(frame.f_code is _count_record_EOF.__code__ and frame.f_globals is globals()
                and frame.f_locals.get("child") is self and frame.f_locals.get("role")==role
                and frame.f_locals.get("fd")==fd and frame.f_locals.get("block")==b"","main_factory")
    def _settle_negative(self):
        original=_CountOwnedChild._origin(self);state=_count_channel_access(self)
        require(self not in _COUNT_WAITS and sys.exc_info()[1] is not None,"main_factory")
        # This bounded cleanup can run after the positive clock has latched.
        # It never restores the positive channel or changes its original pins.
        state["failed"]=True;_COUNT_CHILD_FAILED.add(self);self.failed=True
        for unused in range(_COUNT_SETTLE_POLLS):
            if state["open"]:
                _CountOwnedChild._step(self,settling=True)
            if not state["open"]:
                _CountOwnedChild._check_output_eof(self)
                status=_COUNT_POPEN_TYPE.poll(original[1])
                if status is not None:
                    require(_CountOwnedChild._origin(self) is original,"main_factory")
                    return type(status) is int and status!=0
                time.sleep(.25)
        return False
    def read(self):
        def action():
            state=_count_channel_access(self);self._origin()
            while True:
                index=state["pending"].find(b"\n")
                if index>=0:
                    require(index+1<=_COUNT_LINE_BYTES,"main_wire")
                    raw=bytes(state["pending"][:index+1]);del state["pending"][:index+1];return _count_json(raw)
                require(len(state["pending"])<_COUNT_LINE_BYTES and self.process.stdout.fileno() in state["open"],"main_wire")
                self._step()
        return self._run(action)
    def send(self,value):
        def action():
            self.live();require(not self.input_closed,"main_closed")
            raw=(canonical_json(value)+"\n").encode();require(len(raw)<=_COUNT_LINE_BYTES,"main_wire")
            _count_positive_write(self.process.stdin,raw);self.live()
        return self._run(action)
    def send_source_begin(self,value):return _source_send_begin(self,value)
    def send_drain(self,value):
        def action():
            self.live();require(not self.input_closed and type(value) is dict and value.get("event")=="main_drain","main_closed")
            raw=(canonical_json(value)+"\n").encode();_count_positive_write(self.process.stdin,raw)
            self.process.stdin.close();self.input_closed=True;self.clock.check()
        return self._run(action)
    def finish(self):
        def action():
            state=_count_channel_access(self);self._origin();require(not state["pending"],"main_wire")
            while state["open"]:self._step();require(not state["pending"],"main_wire")
            self._check_output_eof()
            require(not state["stderr"],"main_negative");status=self.process.wait(timeout=max(.001,self.clock.check()))
            require(type(status) is int and status==0,"main_exit");self.clock.check()
            require(self not in _COUNT_WAITS,"main_factory")
            witness=(self.origin,status,hash_bytes(bytes(state["stdout"])),hash_bytes(bytes(state["stderr"])),sys._getframe(),object())
            _COUNT_WAITS[self]=witness;return witness
        return self._run(action)
    def close(self):
        state=_count_channel_access(self)
        require(self in _COUNT_WAITS and not state["open"] and not state["pending"] and not state["stderr"],"main_closed")
        for file in (self.process.stdin,self.process.stdout,self.process.stderr):
            if file is not None:file.close()
        self.input_closed=True


def _count_record_EOF(child,fd,role,block):
    caller=sys._getframe(1)
    require(caller.f_code is _CountOwnedChild._step.__code__ and caller.f_globals is globals()
        and caller.f_locals.get("self") is child and type(block) is bytes and block==b""
        and role in ("stdout","stderr") and child.process in (child.origin[1],)
        and fd==child.origin[8][1 if role=="stdout" else 2][1],"main_factory")
    state=_count_channel_access(child);previous=state["EOF"]
    require(type(previous) is tuple and not any(item[0]==role for item in previous),"main_factory")
    state["EOF"]=(*previous,(role,fd,sys._getframe()));_COUNT_CHILD_EOF[child]=state["EOF"]


def _count_spawn(argv,clock,owner,role):
    """Only the two fixed production owners can create their one child."""
    caller=sys._getframe(1)
    expected=(_COUNT_BODY_CODES["coordinate_count_production_stage_a"] if role=="Root" else _COUNT_BODY_CODES["launch_count_production_source_worker"])
    require(role in ("Root","source_worker") and caller.f_code is expected
        and caller.f_globals is globals(),"main_factory")
    if role=="Root":
        require(_COUNT_INVOCATIONS.get(id(owner)) is owner and owner[6] is caller.f_locals.get("code")
            and owner[7] is clock and owner[8] is caller,"main_factory")
        expected_argv=_count_root_command(owner[0],owner[1],owner[2],owner[3],owner[4],owner[5])
    else:
        source=p.production_producer_binding(owner)
        require(source[7] is clock and caller.f_locals.get("scope") is owner,"main_factory")
        expected_argv=_count_worker_command(source)
    require(type(argv) is list and argv==expected_argv,"main_factory")
    environment=p.worker._environment()
    process=subprocess.Popen(argv,cwd=ROOT,env=environment,stdin=subprocess.PIPE,stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,shell=False,close_fds=True)
    try:
        require(type(process) is _COUNT_POPEN_TYPE and type(process.pid) is int and process.pid>0
            and all(file is not None for file in (process.stdin,process.stdout,process.stderr)),"main_factory")
        return _CountOwnedChild(process,argv,environment,clock,owner,role,sys._getframe())
    except BaseException:
        # The child is already running: hold it as unknown, never orphan it.
        _count_unknown_hold(owner,process,sys.exc_info()[1])
        raise


_COUNT_SETTLE_POLLS=40


def production_child_known_negative(child):
    """True only for a reaped nonzero exit with both output pipes at EOF.

    That outcome is known, so its owner reports the refusal and exits. A live
    child, a missing EOF, or a claimed zero exit stays unknown and is held.
    """
    try:
        count_production_main_registered()
        if type(child) is _CountOwnedChild and child in _COUNT_CHILDREN:
            return _CountOwnedChild._settle_negative(child)
    except BaseException:pass
    return False


def _count_unknown_hold(owner,*originals):
    # Unknown process outcome never closes its only owned channels/contexts.
    state=(owner,originals,sys._getframe());_COUNT_HELD.append(state)
    p._hold_notice("production-parent")
    while True:time.sleep(1)


def _count_root_command(head,remote,operation,main_pid,begin,deadline):
    return [p.worker.PYTHON,"-I","-B","-c",_COUNT_BOOTSTRAP,"count-production-root","--head",head,"--remote",remote,
        "--operation",operation,"--main-pid",str(main_pid),"--original-begin",repr(begin),"--original-deadline",repr(deadline)]


def _count_worker_command(source):
    require(type(source) is tuple and len(source)==12,"main_factory")
    body=_count_json(source[5]+b"\n")
    require(set(body)=={"head","remote","operation","main_pid","root_pid","original_begin","original_deadline"},"main_shape")
    return [p.worker.PYTHON,"-I","-B","-c",_COUNT_BOOTSTRAP,"count-production-worker","--head",source[1],"--remote",source[2],
        "--operation",body["operation"],"--main-pid",str(body["main_pid"]),"--root-pid",str(body["root_pid"]),
        "--producer-pid",str(source[8]),"--original-begin",repr(body["original_begin"]),
        "--original-deadline",repr(min(body["original_deadline"],source[7].deadline))]


def launch_count_production_source_worker(scope):
    source=p.production_producer_binding(scope)
    return _count_spawn(_count_worker_command(source),source[7],scope,"source_worker")


def _count_ack(opening,audit_sha):
    return {"schema":_COUNT_SCHEMA,"event":"main_open_ack","head":opening["head"],"remote":opening["remote"],
        "operation":opening["operation"],"main_pid":os.getpid(),"root_pid":opening["root_pid"],
        "producer_pid":opening["producer_pid"],"worker_pid":opening["worker_pid"],
        "opening_sha256":opening["opening_sha256"],"main_audit_sha256":audit_sha,
        "original_deadline":opening["original_deadline"]}


def _count_drain(opening):
    return {"schema":_COUNT_SCHEMA,"event":"main_drain","head":opening["head"],"remote":opening["remote"],
        "operation":opening["operation"],"main_pid":opening["main_pid"],"root_pid":opening["root_pid"],
        "producer_pid":opening["producer_pid"],"worker_pid":opening["worker_pid"],
        "opening_sha256":opening["opening_sha256"],"original_deadline":opening["original_deadline"]}


class CountProductionRootRole:
    __slots__=("_anchor",)
    def __init__(self):raise NativeMainReceiptRefusal("REFUSED: main_factory")


class CountProductionSourceWorkerRole:
    __slots__=("_anchor",)
    def __init__(self):raise NativeMainReceiptRefusal("REFUSED: main_factory")


class RootReceivedMainAck:
    __slots__=("_anchor",)
    def __init__(self):raise NativeMainReceiptRefusal("REFUSED: main_factory")


class RootReceivedMainDrain:
    __slots__=("_anchor",)
    def __init__(self):raise NativeMainReceiptRefusal("REFUSED: main_factory")


class CountProductionLiveOpening:
    __slots__=("_anchor",)
    def __init__(self):raise NativeMainReceiptRefusal("REFUSED: main_factory")


def _count_stdio_pin(fd):
    info=os.fstat(fd)
    require(type(fd) is int and fd in (0,1,2) and stat.S_ISFIFO(info.st_mode),"main_factory")
    return fd,info.st_dev,info.st_ino,info.st_uid,info.st_gid,info.st_mode,fcntl.fcntl(fd,fcntl.F_GETFL),fcntl.fcntl(fd,fcntl.F_GETFD)


def _count_role_row(role):
    if type(role) in (globals().get("CountProductionSourceRootRole"),globals().get("CountProductionFirstChunkWorkerRole")):
        return _source_role_row(role)
    registry=(_COUNT_ROOT_ROLES if type(role) is CountProductionRootRole else
        _COUNT_WORKER_ROLES if type(role) is CountProductionSourceWorkerRole else {})
    row=registry.get(id(role))
    try:
        require(type(row) is tuple and len(row)==8 and row[0] is role and role._anchor is row
            and id(role) not in _COUNT_ROLE_FAILED and _COUNT_ROLE_STATES.get(id(role))=="LIVE","main_factory")
        frame=row[6]
        expected=(_count_root_context.__wrapped__.__code__ if type(role) is CountProductionRootRole
            else _count_worker_context.__wrapped__.__code__)
        require(type(frame) is FrameType and frame.f_code is expected and frame.f_globals is globals()
            and frame.f_locals.get("role") is role and frame.f_locals.get("row") is row
            and frame.f_locals.get("code") is row[2] and frame.f_locals.get("clock") is row[3]
            and os.getppid()==row[5],"main_factory")
        for original in row[4]:require(_count_stdio_pin(original[0])==original,"main_factory")
        row[3].check();row[2].audit();return row
    except BaseException:_COUNT_ROLE_FAILED.add(id(role));raise


def production_root_role_binding(role):
    require(type(role) is CountProductionRootRole,"main_factory");return _count_role_row(role)[1]


def production_root_context_binding(role):
    require(type(role) is CountProductionRootRole,"main_factory");row=_count_role_row(role);return row[2],row[3]


def production_source_worker_role_binding(role):
    require(type(role) is CountProductionSourceWorkerRole,"main_factory");return _count_role_row(role)[1]


def production_source_worker_context_binding(role):
    require(type(role) is CountProductionSourceWorkerRole,"main_factory");row=_count_role_row(role);return row[2],row[3]


def _count_role_arguments(head,remote,operation,main_pid,begin,deadline):
    require(_head(head) and _head(remote) and type(operation) is str and re.fullmatch(r"[0-9a-f]{32}",operation)
        and type(main_pid) is int and main_pid>0 and type(begin) in (int,float) and type(deadline) in (int,float)
        and math.isfinite(begin) and math.isfinite(deadline) and 0<=begin<=deadline<=begin+3600,"main_arguments")


@contextmanager
def _count_root_context(head,remote,operation,main_pid,begin,deadline):
    _count_role_arguments(head,remote,operation,main_pid,begin,deadline)
    require(main_pid==os.getppid() and not _COUNT_ROOT_ROLES,"main_factory")
    count_production_main_registered();p._guard(head,remote);clock=p._CountProductionClock();clock.tighten(deadline)
    code=p._Code7(head,remote,clock);role=None;primary=None
    try:
        role=object.__new__(CountProductionRootRole)
        body={"head":head,"remote":remote,"operation":operation,"main_pid":main_pid,"root_pid":os.getpid(),
            "original_begin":begin,"original_deadline":clock.deadline}
        row=role,canonical_json(body).encode(),code,clock,tuple(_count_stdio_pin(fd) for fd in (0,1,2)),os.getppid(),sys._getframe(),object()
        role._anchor=row;_COUNT_ROOT_ROLES[id(role)]=row;_COUNT_ROLE_STATES[id(role)]="LIVE"
        production_root_role_binding(role);yield role;production_root_role_binding(role)
    except BaseException as error:
        primary=error
        if role is not None:_COUNT_ROLE_FAILED.add(id(role))
        raise
    finally:
        if role is not None:_COUNT_ROLE_STATES[id(role)]="CLOSING"
        try:
            code.close();code.named();p._guard(head,remote);clock.check()
        except BaseException:
            if role is not None:_COUNT_ROLE_FAILED.add(id(role))
            if primary is None:raise
        finally:
            if role is not None:_COUNT_ROLE_STATES[id(role)]="CLOSED"


@contextmanager
def _count_worker_context(head,remote,operation,main_pid,root_pid,producer_pid,begin,deadline):
    _count_role_arguments(head,remote,operation,main_pid,begin,deadline)
    require(all(type(value) is int and value>0 for value in (root_pid,producer_pid))
        and producer_pid==os.getppid() and not _COUNT_WORKER_ROLES,"main_factory")
    count_production_main_registered();p._guard(head,remote);clock=p._CountProductionClock();clock.tighten(deadline)
    code=p._Code7(head,remote,clock);role=None;primary=None
    try:
        role=object.__new__(CountProductionSourceWorkerRole)
        body={"head":head,"remote":remote,"operation":operation,"main_pid":main_pid,"root_pid":root_pid,
            "producer_pid":producer_pid,"worker_pid":os.getpid(),"original_begin":begin,"original_deadline":clock.deadline}
        row=role,canonical_json(body).encode(),code,clock,tuple(_count_stdio_pin(fd) for fd in (0,1,2)),os.getppid(),sys._getframe(),object()
        role._anchor=row;_COUNT_WORKER_ROLES[id(role)]=row;_COUNT_ROLE_STATES[id(role)]="LIVE"
        production_source_worker_role_binding(role);yield role;production_source_worker_role_binding(role)
    except BaseException as error:
        primary=error
        if role is not None:_COUNT_ROLE_FAILED.add(id(role))
        raise
    finally:
        if role is not None:_COUNT_ROLE_STATES[id(role)]="CLOSING"
        try:
            code.close();code.named();p._guard(head,remote);clock.check()
        except BaseException:
            if role is not None:_COUNT_ROLE_FAILED.add(id(role))
            if primary is None:raise
        finally:
            if role is not None:_COUNT_ROLE_STATES[id(role)]="CLOSED"


class _CountRoleLines(_Latched):
    def __init__(self,role):
        super().__init__();self.role=role
        require(id(role) not in _COUNT_READERS,"main_factory");_count_role_row(role);_COUNT_READERS[id(role)]=self
        _count_channel_access(self,birth={"role":role,"pending":bytearray(),"total":0,"failed":False})
    @property
    def pending(self):return bytes(_count_channel_access(self)["pending"])
    @pending.setter
    def pending(self,unused):
        _COUNT_ROLE_FAILED.add(id(self.role));raise NativeMainReceiptRefusal("REFUSED: main_original")
    @property
    def total(self):return _count_channel_access(self)["total"]
    def _run(self,action):
        state=_count_channel_access(self)
        require(not state["failed"] and not self.failed and state["role"] is self.role,"main_latched")
        try:return action()
        except BaseException:state["failed"]=True;self.failed=True;_COUNT_ROLE_FAILED.add(id(state["role"]));raise
    def read(self):
        def action():
            state=_count_channel_access(self);row=_count_role_row(state["role"]);clock=row[3]
            while True:
                index=state["pending"].find(b"\n")
                if index>=0:
                    raw=bytes(state["pending"][:index+1]);del state["pending"][:index+1];return _count_json(raw)
                require(len(state["pending"])<_COUNT_LINE_BYTES,"main_wire")
                ready,unused,unused2=select.select([0],[],[],min(.25,clock.check()))
                if ready:
                    block=os.read(0,_COUNT_LINE_BYTES-len(state["pending"]));require(type(block) is bytes and bool(block),"main_wire")
                    state["pending"].extend(block);state["total"]+=len(block);require(state["total"]<=_COUNT_PIPE_BYTES,"main_wire")
                _count_role_row(state["role"])
        return self._run(action)
    def finish(self):
        def action():
            state=_count_channel_access(self);require(not state["pending"],"main_wire");clock=_count_role_row(state["role"])[3]
            while True:
                ready,unused,unused2=select.select([0],[],[],min(.25,clock.check()))
                if ready:
                    block=os.read(0,1);require(block==b"","main_wire");_count_record_role_EOF(self,block);return
        return self._run(action)


def _count_receive(role,opening,event):
    row=_count_role_row(role);reader=_COUNT_READERS.get(id(role))
    if reader is None:reader=_CountRoleLines(role)
    value=reader.read();_count_common(value,opening["head"],opening["remote"],opening["operation"])
    expected=set(_count_drain(opening))|({"main_audit_sha256"} if event=="main_open_ack" else set())
    require(set(value)==expected and value["event"]==event
        and all(_exact(value[name],opening[name]) for name in ("main_pid","root_pid","producer_pid","worker_pid","opening_sha256","original_deadline"))
        and (event!="main_open_ack" or _digest(value["main_audit_sha256"])),"main_binding")
    return value,reader,(canonical_json(value)+"\n").encode()


def _count_root_message(role,opening,event):
    caller=sys._getframe(1)
    require(caller.f_code is _COUNT_BODY_CODES["count_production_root"] and caller.f_globals is globals(),"main_factory")
    value,reader,raw=_count_receive(role,opening,event)
    cls=RootReceivedMainAck if event=="main_open_ack" else RootReceivedMainDrain
    cap=object.__new__(cls);row=cap,role,_count_role_row(role),opening["opening_sha256"],raw,reader,sys._getframe(),object()
    cap._anchor=row;(_COUNT_ACKS if event=="main_open_ack" else _COUNT_DRAINS)[id(cap)]=row
    return cap


def _count_root_message_binding(cap,cls,registry):
    row=registry.get(id(cap)) if type(cap) is cls else None
    require(type(row) is tuple and len(row)==8 and row[0] is cap and cap._anchor is row
        and _count_role_row(row[1]) is row[2] and _COUNT_READERS.get(id(row[1])) is row[5],"main_factory")
    frame=row[6]
    require(frame.f_code is _count_root_message.__code__ and frame.f_globals is globals()
        and frame.f_locals.get("cap") is cap and frame.f_locals.get("row") is row
        and frame.f_locals.get("raw") is row[4],"main_factory")
    return row[4]


def production_main_ack_binding(cap):return _count_root_message_binding(cap,RootReceivedMainAck,_COUNT_ACKS)


def production_main_drain_binding(cap):return _count_root_message_binding(cap,RootReceivedMainDrain,_COUNT_DRAINS)


def _count_validate_opening(value,head,remote,nonce,root_pid):
    _count_common(value,head,remote,nonce)
    require(set(value)=={"schema","event","head","remote","operation","main_pid","root_pid","producer_pid","worker_pid",
        "original_begin","original_deadline","code_manifest","code_observations","volume_descriptor","retention_sha256","opening_sha256","authority"}
        and value["event"]=="production_opening" and value["root_pid"]==root_pid
        and all(type(value[key]) is int and value[key]>0 for key in ("main_pid","root_pid","producer_pid","worker_pid")),"main_shape")
    candidate={key:item for key,item in value.items() if key!="opening_sha256"}
    require(hash_payload(candidate)==value["opening_sha256"] and _exact(value["authority"],p.count_production_authority()),"main_binding")
    require(type(value["original_begin"]) in (int,float) and type(value["original_deadline"]) in (int,float)
        and math.isfinite(value["original_begin"]) and math.isfinite(value["original_deadline"])
        and 0<=value["original_begin"]<=value["original_deadline"]<=value["original_begin"]+3600,"main_deadline")


def _count_native9(value):
    require(type(value) is list and len(value)==9 and type(value[0]) is list and len(value[0])==2
        and all(type(number) is int and -(2**31)<=number<2**31 for number in value[0])
        and all(type(value[index]) is int and 0<=value[index]<2**64 for index in range(1,6))
        and value[6]=="apfs" and all(type(value[index]) is str for index in (6,7,8)),"main_shape")
    return (tuple(value[0]),*value[1:])


def _count_volume_descriptor(value):
    from scripts import short_interest_count_response_volume as storage
    keys={"schema","policy_sha256","operator_registration_sha256","session_code_identity_sha256",
        "session_code_manifest_sha256","namespace","mount","chunk","plan_sha256","root_protection4",
        "root_identity4","native_identity9","device_node6","backing_identity5","parents","original_system_entries",
        "original_begin","original_deadline","mutable_container_not_file_evidence_seal","source_or_FD_capability","authority"}
    require(type(value) is dict and set(value)==keys
        and value["schema"]=="si-count-production-preparing-volume-descriptor-v1"
        and value["policy_sha256"]==storage.PRODUCTION_PREPARING_VOLUME_POLICY_SHA256
        and all(_digest(value[name]) for name in ("policy_sha256","operator_registration_sha256","session_code_identity_sha256",
            "session_code_manifest_sha256","plan_sha256"))
        and type(value["chunk"]) is int and value["chunk"]==1
        and value["mutable_container_not_file_evidence_seal"] is True and value["source_or_FD_capability"] is False
        and _exact(value["authority"],storage.authority()),"main_shape")
    namespace="count-production-preparing-20261107-v1-"+value["plan_sha256"]+"-chunk001"
    path=ROOT/storage.PARENT/namespace/storage.MOUNT_NAME
    require(value["namespace"]==namespace and value["mount"]==str(path),"main_binding")
    for name,length in (("root_protection4",4),("root_identity4",4),("device_node6",6),("backing_identity5",5)):
        require(type(value[name]) is list and len(value[name])==length
            and all(type(number) is int and 0<=number<2**64 for number in value[name]),"main_shape")
    native=_count_native9(value["native_identity9"])
    require(native[7]==str(path) and re.fullmatch(r"/dev/disk[0-9]+(?:s[0-9]+)+",native[8]) is not None,"main_shape")
    require(type(value["parents"]) is list and len(value["parents"])==2,"main_shape")
    for record,expected in zip(value["parents"],(ROOT/storage.PARENT,path.parent)):
        require(type(record) is list and len(record)==2 and record[0]==str(expected)
            and type(record[1]) is list and len(record[1])==4
            and all(type(number) is int and 0<=number<2**64 for number in record[1]),"main_shape")
    require(type(value["original_system_entries"]) is list and len(value["original_system_entries"])<=1,"main_shape")
    for record in value["original_system_entries"]:
        require(type(record) is list and len(record)==2 and record[0]==".fseventsd"
            and type(record[1]) is list and len(record[1])==5
            and all(type(number) is int and 0<=number<2**64 for number in record[1]),"main_shape")
    require(type(value["original_begin"]) in (int,float) and type(value["original_deadline"]) in (int,float)
        and math.isfinite(value["original_begin"]) and math.isfinite(value["original_deadline"])
        and 0<=value["original_begin"]<=value["original_deadline"]<=value["original_begin"]+3600,"main_deadline")
    return path,native


class _CountOpeningAudit(_Latched):
    """Main's readonly opens against original creator observations, not reseals."""
    def __init__(self,opening,code,clock):
        super().__init__();self.fds=[];self.opening=opening;self.code=code;self.clock=clock
        self.opening_raw=canonical_json(opening).encode();self.parents=[];self.backing=None;self.closed=False
        from scripts import short_interest_count_response_volume as storage
        descriptor=opening["volume_descriptor"]
        path,native=_count_volume_descriptor(descriptor)
        require(path.resolve()==path,"main_directory")
        try:
            for parent,pin in descriptor["parents"]:
                parent=Path(parent);require(parent.resolve()==parent,"main_directory")
                fd=os.open(parent,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW);self.fds.append(fd)
                self.parents.append((parent,fd,tuple(pin)))
            fd=os.open(storage.IMAGE_NAME,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=self.parents[-1][1]);self.fds.append(fd)
            self.backing=fd,tuple(descriptor["backing_identity5"])
            fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW);self.fds.append(fd)
            self.original=(fd,tuple(descriptor["root_protection4"]),tuple(descriptor["root_identity4"]),native,tuple(descriptor["device_node6"]))
            self.audit()
        except BaseException:
            self.failed=True;_COUNT_AUDIT_FAILED.add(self);remaining=[]
            for fd in self.fds:
                try:os.close(fd)
                except BaseException:remaining.append(fd)
            self.fds=remaining;raise
    def _run(self,action):
        require(self not in _COUNT_AUDIT_FAILED and not self.failed,"main_latched")
        try:return action()
        except BaseException:self.failed=True;_COUNT_AUDIT_FAILED.add(self);raise
    def audit(self):
        return self._run(self._audit)
    def _audit(self):
        from scripts import short_interest_count_response_volume as storage
        require(not self.closed and not self.failed and canonical_json(self.opening).encode()==self.opening_raw,"main_original")
        self.clock.check();fd,pin,identity,native,node=self.original
        for info in (os.fstat(fd),os.lstat(self.opening["volume_descriptor"]["mount"])):
            require(storage._directory(info)==pin and (info.st_dev,info.st_ino,info.st_uid,info.st_gid)==identity,"main_original")
        require(storage._mount_identity(storage._native_statfs(fd))==native
            and storage._node_pin(native[-1],pin[0])==node,"main_original")
        for path,descriptor,original in self.parents:
            require(storage._directory(os.fstat(descriptor))==storage._directory(path.lstat())==original,"main_original")
        require(tuple(sorted(os.listdir(self.parents[-1][1])))==(storage.IMAGE_NAME,storage.MOUNT_NAME),"main_original")
        require(storage._backing(os.fstat(self.backing[0]))==storage._backing(os.stat(storage.IMAGE_NAME,
            dir_fd=self.parents[-1][1],follow_symlinks=False))==self.backing[1],"main_original")
        expected=self.opening["volume_descriptor"]["original_system_entries"]
        require(tuple(sorted(os.listdir(fd)))==tuple(record[0] for record in expected),"main_original")
        for name,original in expected:
            info=os.stat(name,dir_fd=fd,follow_symlinks=False)
            require((info.st_dev,info.st_ino,info.st_uid,info.st_gid,info.st_mode)==tuple(original),"main_original")
        require(_exact(self.code.manifest,self.opening["code_manifest"]),"main_code")
        require(type(self.opening["code_observations"]) is list and len(self.opening["code_observations"])==len(self.code.rows),"main_code")
        observed=self.opening["code_observations"]
        require(all(type(record) is dict and set(record)=={"path","stamp9","sha256"}
            and type(record["path"]) is str for record in observed)
            and len({record["path"] for record in observed})==len(observed)
            and {record["path"] for record in observed}==set(self.code.rows),"main_code")
        for record in observed:
            require(type(record) is dict and set(record)=={"path","stamp9","sha256"} and record["path"] in self.code.rows,"main_code")
            unused,stamp,raw=self.code.rows[record["path"]]
            require(tuple(record["stamp9"])==stamp and hash_bytes(raw)==record["sha256"],"main_code")
        self.code.audit();self.clock.check()
        return hash_payload({"opening_sha256":self.opening["opening_sha256"],"root":list(pin),"native":list(native),"code":self.code.manifest})
    def close(self):
        if self.closed:return
        first=None
        try:self.audit()
        except BaseException as error:first=error
        remaining=[]
        for fd in reversed(self.fds):
            try:os.close(fd)
            except BaseException as error:
                remaining.append(fd)
                if first is None:first=error
        self.fds=list(reversed(remaining));self.closed=not self.fds
        if first is None:
            try:
                from scripts import short_interest_count_response_volume as storage
                for path,unused,original in self.parents:require(storage._directory(path.lstat())==original,"main_original")
                descriptor=self.opening["volume_descriptor"];root=Path(descriptor["mount"])
                require(storage._directory(root.lstat())==self.original[1]
                    and storage._backing((root.parent/storage.IMAGE_NAME).lstat())==self.backing[1],"main_original")
                self.code.named();self.clock.check()
            except BaseException as error:first=error
        if first is not None:self.failed=True;_COUNT_AUDIT_FAILED.add(self);raise first


def _count_progress(opening,event):
    return {**_count_drain(opening),"event":event,"authority":p.count_production_authority()}


def _count_validate_progress(value,opening,event):
    require(_exact(value,_count_progress(opening,event)),"main_binding")


def _count_closed(opening,event):
    return {"schema":_COUNT_SCHEMA,"event":event,"head":opening["head"],"remote":opening["remote"],
        "operation":opening["operation"],"main_pid":opening["main_pid"],"root_pid":opening["root_pid"],
        "producer_pid":opening["producer_pid"],"worker_pid":opening["worker_pid"],
        "opening_sha256":opening["opening_sha256"],"authority":p.count_production_authority()}


def _count_validate_root_closed(value,opening):
    expected=_count_closed(opening,"root_source_blocked_closed")
    require(type(value) is dict and set(value)==set(expected)|{"worker_stdout_sha256","worker_stderr_sha256","GUI_kernel_exit"}
        and all(_exact(value[name],item) for name,item in expected.items())
        and _digest(value["worker_stdout_sha256"]) and value["worker_stderr_sha256"]==hash_bytes(b"")
        and type(value["GUI_kernel_exit"]) is int and value["GUI_kernel_exit"]==0,"main_closed")


def count_production_root(head,remote,operation,main_pid,begin,deadline):
    """Root owns GUI/kernel evidence; Main owns this Root process and its pipes."""
    with _count_root_context(head,remote,operation,main_pid,begin,deadline) as role:
        clock=production_root_context_binding(role)[1]
        with p.open_count_production_root(head,remote,role) as native:
            opening=native.opening_packet();_count_validate_opening(opening,head,remote,operation,os.getpid())
            require(opening["main_pid"]==main_pid and opening["original_deadline"]<=clock.deadline,"main_binding")
            clock.tighten(opening["original_deadline"]);_count_write(1,opening)
            ack=_count_root_message(role,opening,"main_open_ack")
            acknowledged=native.accept_main_ack(ack);_count_validate_progress(acknowledged,opening,"production_acknowledged")
            _count_write(1,acknowledged)
            drain=_count_root_message(role,opening,"main_drain");native.drain(drain)
            _COUNT_READERS[id(role)].finish()
        closed=native.closed_packet();_count_validate_root_closed(closed,opening)
        production_root_role_binding(role);_count_write(1,closed);clock.check()


def _count_worker_opening(role,objects):
    from scripts import capture_short_interest_durable_counts as coordinator
    from scripts import short_interest_count_durable_transport as transport
    from scripts import short_interest_count_response_volume as storage
    from scripts import short_interest_count_negative_custody as negative
    require(type(objects) is tuple and len(objects)==4,"main_factory")
    session,operation,volume,retention=objects
    source=coordinator.production_prepared_session_binding(session);op=transport.production_preparing_operation_binding(operation)
    original=storage.production_prepared_volume_binding(volume,operation,session)
    kept=negative.production_prepared_preservation_binding(retention,session,operation,volume)
    row=_count_role_row(role);body=_count_json(row[1]+b"\n");clock=row[3];code=row[2]
    require(op[1] is session and op[2] is source and original[7] is op and kept[2] is source and kept[4] is op
        and source[6]==body["head"] and source[7]==body["remote"],"main_binding")
    clock.tighten(min(source[12]+3600,original[9]));body["original_deadline"]=clock.deadline
    raw=storage.production_prepared_volume_descriptor(volume,operation,session)
    descriptor=_count_json(raw+b"\n");_count_volume_descriptor(descriptor)
    observations=[{"path":name,"stamp9":list(values[1]),"sha256":hash_bytes(values[2])} for name,values in sorted(code.rows.items())]
    candidate={"schema":_COUNT_SCHEMA,"event":"production_opening",**body,"code_manifest":dict(code.manifest),
        "code_observations":observations,"volume_descriptor":descriptor,
        "retention_sha256":hash_payload({"policy":kept[9],"root":kept[6][4],"root_identity":kept[6][5],
            "native":kept[6][6],"node":kept[6][7],"readonly_independent_FD":True}),
        "authority":p.count_production_authority()}
    value={**candidate,"opening_sha256":hash_payload(candidate)}
    _count_validate_opening(value,body["head"],body["remote"],body["operation"],body["root_pid"])
    return value,(source,op,original,kept)


def _count_make_live_opening(role,objects,origins,opening,ack,reader):
    caller=sys._getframe(1)
    require(caller.f_code is _COUNT_BODY_CODES["count_production_source_worker"] and caller.f_globals is globals()
        and _COUNT_READERS.get(id(role)) is reader,"main_factory")
    cap=object.__new__(CountProductionLiveOpening)
    anchor=cap,role,_count_role_row(role),objects,origins,canonical_json(opening).encode(),canonical_json(ack).encode(),reader,sys._getframe(),object()
    cap._anchor=anchor;_COUNT_OPENINGS[id(cap)]=anchor
    production_live_opening_binding(cap);return cap


def production_live_opening_binding(cap):
    row=_COUNT_OPENINGS.get(id(cap)) if type(cap) is CountProductionLiveOpening else None
    try:
        require(type(row) is tuple and len(row)==10 and row[0] is cap and cap._anchor is row
            and id(cap) not in _COUNT_OPENING_FAILED and _count_role_row(row[1]) is row[2]
            and _COUNT_READERS.get(id(row[1])) is row[7],"main_factory")
        frame=row[8]
        require(frame.f_code is _count_make_live_opening.__code__ and frame.f_globals is globals()
            and frame.f_locals.get("cap") is cap and frame.f_locals.get("anchor") is row,"main_factory")
        from scripts import capture_short_interest_durable_counts as coordinator
        from scripts import short_interest_count_durable_transport as transport
        from scripts import short_interest_count_response_volume as storage
        from scripts import short_interest_count_negative_custody as negative
        session,operation,volume,retention=row[3]
        current=(coordinator.production_prepared_session_binding(session),transport.production_preparing_operation_binding(operation),
            storage.production_prepared_volume_binding(volume,operation,session),
            negative.production_prepared_preservation_binding(retention,session,operation,volume))
        require(all(new is old for new,old in zip(current,row[4])),"main_original")
        return row
    except BaseException:_COUNT_OPENING_FAILED.add(id(cap));raise


def count_production_source_worker(head,remote,operation,main_pid,root_pid,producer_pid,begin,deadline):
    """Only fixed source-BLOCKED preparation/ACK/drain; never an engine callback."""
    from scripts import capture_short_interest_durable_counts as coordinator
    opening=None;live=None
    with _count_worker_context(head,remote,operation,main_pid,root_pid,producer_pid,begin,deadline) as role:
        clock=production_source_worker_context_binding(role)[1]
        with coordinator.prepare_production_source_blocked_worker(role) as objects:
            opening,origins=_count_worker_opening(role,objects);_count_write(1,opening)
            ack,reader,unused=_count_receive(role,opening,"main_open_ack")
            live=_count_make_live_opening(role,objects,origins,opening,ack,reader)
            _count_write(1,_count_progress(opening,"production_acknowledged"))
            _count_receive(role,opening,"main_drain");reader.finish();production_live_opening_binding(live)
        _COUNT_OPENING_FAILED.add(id(live))
        production_source_worker_role_binding(role);_count_write(1,_count_closed(opening,"worker_source_blocked_closed"));clock.check()


def coordinate_count_production_stage_a(head,remote):
    """Main owns ONLY Root Popen; Root/GUI each attest their own child/kernel."""
    count_production_main_registered();require(not _COUNT_INVOCATIONS,"main_latched");p.count_production_registered();p._guard(head,remote)
    clock=p._CountProductionClock();code=p._Code7(head,remote,clock)
    operation=secrets.token_hex(16);child=audit=None;failure=None;known_negative=False
    invocation=(head,remote,operation,os.getpid(),clock.begin,clock.deadline,code,clock,sys._getframe(),object())
    _COUNT_INVOCATIONS[id(invocation)]=invocation
    try:
        argv=_count_root_command(head,remote,operation,os.getpid(),clock.begin,clock.deadline)
        child=_count_spawn(argv,clock,invocation,"Root")
        opening=child.read();_count_validate_opening(opening,head,remote,operation,child.process.pid)
        require(opening["main_pid"]==os.getpid() and opening["original_deadline"]<=clock.deadline,"main_binding")
        clock.tighten(opening["original_deadline"])
        child.live();audit=_CountOpeningAudit(opening,code,clock);audit_sha=audit.audit();child.live()
        child.send(_count_ack(opening,audit_sha))
        acknowledged=child.read();_count_validate_progress(acknowledged,opening,"production_acknowledged")
        audit.audit();child.live();child.send_drain(_count_drain(opening))
        closed=child.read();_count_validate_root_closed(closed,opening)
        wait=child.finish();audit.audit();code.audit();p._guard(head,remote)
        audit.close();audit=None;code.close();code.named();clock.check();child.close()
        p._guard(head,remote);clock.check()
        summary={"schema":_COUNT_SCHEMA+"-Main-closed","status":"closed_source_BLOCKED_production_stage_a",
            "runtime_head":head,"actual_remote":remote,"operation":operation,"opening_sha256":opening["opening_sha256"],
            "Root_actual_wait":wait[1],"Root_stdout_sha256":wait[2],"Root_stderr_sha256":wait[3],
            "original_begin":clock.begin,"original_deadline":clock.deadline,"authority":p.count_production_authority()}
        value=object.__new__(CountProductionStageAObservation);record=(value,canonical_json(summary).encode(),invocation,child,wait,sys._getframe(),object())
        value._anchor=record;_COUNT_CLOSED[id(value)]=record;return value
    except BaseException as error:
        failure=error
        if child is not None and child not in _COUNT_WAITS:
            known_negative=production_child_known_negative(child)
            if not known_negative:_count_unknown_hold(invocation,child,audit,code,error)
        raise
    finally:
        if failure is not None and (child is None or child in _COUNT_WAITS or known_negative):
            if audit is not None:
                try:audit.close()
                except BaseException:pass
            try:code.close()
            except BaseException:pass


def _count_wait_binding(child):
    row=_COUNT_WAITS.get(child);origin=_COUNT_CHILDREN.get(child)
    require(type(row) is tuple and len(row)==6 and row[0] is origin and type(row[1]) is int and row[1]==0
        and row[2]==hash_bytes(bytes(child.stdout)) and row[3]==hash_bytes(bytes(child.stderr))
        and not child.open and not child.pending and not child.stderr,"main_exit")
    frame=row[4]
    require(type(frame) is FrameType and frame.f_code is _COUNT_FINISH_ACTION_CODE and frame.f_globals is globals()
        and frame.f_locals.get("self") is child and frame.f_locals.get("witness") is row
        and type(frame.f_locals.get("status")) is int and frame.f_locals["status"]==0,"main_factory")
    return row


class CountProductionStageAObservation:
    __slots__=("_anchor",)
    def __init__(self):raise NativeMainReceiptRefusal("REFUSED: main_factory")
    def public_summary(self):
        row=_COUNT_CLOSED.get(id(self));require(type(row) is tuple and row[0] is self and self._anchor is row,"main_factory")
        frame=row[5];require(frame.f_code is _COUNT_BODY_CODES["coordinate_count_production_stage_a"] and frame.f_globals is globals()
            and frame.f_locals.get("value") is self and frame.f_locals.get("record") is row,"main_factory")
        require(_count_wait_binding(row[3]) is row[4],"main_exit")
        return json.loads(row[1])


def _count_main(argv):
    parser=argparse.ArgumentParser(description="Fixed source-BLOCKED count production lifecycle")
    parser.add_argument("role",choices=("count-production-coordinate","count-production-root","count-production-worker"))
    parser.add_argument("--head",required=True);parser.add_argument("--remote",required=True)
    parser.add_argument("--operation");parser.add_argument("--main-pid",type=int)
    parser.add_argument("--root-pid",type=int);parser.add_argument("--producer-pid",type=int)
    parser.add_argument("--original-begin",type=float);parser.add_argument("--original-deadline",type=float)
    args=parser.parse_args(argv)
    try:
        if args.role=="count-production-coordinate":
            value=coordinate_count_production_stage_a(args.head,args.remote)
            _count_write(1,value.public_summary())
        elif args.role=="count-production-root":
            count_production_root(args.head,args.remote,args.operation,args.main_pid,args.original_begin,args.original_deadline)
        else:
            count_production_source_worker(args.head,args.remote,args.operation,args.main_pid,args.root_pid,args.producer_pid,
                args.original_begin,args.original_deadline)
    except BaseException as error:
        _count_write(1,{"schema":_COUNT_SCHEMA,"event":"process_refused","role":args.role,
            "failure":failure_summary(error),"authority":p.count_production_authority()})
        return 2
    return 0



COUNT_PRODUCTION_SOURCE_MAIN_POLICY_SHA256="6f3ff6d178224a0a3f4a9b958357b7283d2d71a260006654ad5b1945ac9a7e79"
_SOURCE_SCHEMA="si-count-production-source-first-chunk-v1"
_SOURCE_ROOT_ROLES,_SOURCE_WORKER_ROLES,_SOURCE_ROLE_PHASES={},{},{}
_SOURCE_ROLE_FAILED=set()
_SOURCE_MAIN_INVOCATIONS,_SOURCE_LIVE_OPENINGS,_SOURCE_BEGIN_CAPS,_SOURCE_ROOT_MESSAGES={},{},{},{}
_SOURCE_LIVE_FAILED,_SOURCE_BEGIN_FAILED=set(),set()
_SOURCE_MAIN_CLOSED,_SOURCE_AUDIT_ROSTERS={},{ }
_COUNT_ROLE_EOF={}


def count_production_source_main_policy():
    return {"schema":_SOURCE_SCHEMA+"-Main-policy",
        "native_lifecycle_policy_sha256":p.COUNT_PRODUCTION_SOURCE_POLICY_SHA256,
        "bootstrap_sha256":hash_bytes(_COUNT_BOOTSTRAP.encode()),"maximum_seconds":3600,
        "line_bytes":_COUNT_LINE_BYTES,"pipe_bytes":_COUNT_PIPE_BYTES,
        "birth":"distinct_SOURCE_FIRST_CHUNK_before_anyphysicalcreation_same14_13_11_12_no_StageA_conversion",
        "sequence":["production_opening","main_open_ack","production_acknowledged","main_source_begin_and_EOF",
            "fixed_chunk_original_context_closure","local_settlement","worker_wait0_EOF","GUI_kernel0","Root_wait0_EOF"],
        "source_begin":"original_parent_controlled_fd0_frame_then_EOF_opaque7_no_raw_JSON_authority",
        "final_observer":"same_original_Main_root_mount_native_backing_codeFDs_exact_creator_terminal_root_roster",
        "runtime":"SourcePermission_actual_registration_PENDING_before_budget_claim_key_START_HTTP",
        "closure":"worker_local_nonpublic_settlement_then_independently_owned_parent_wait_EOF_kernel_Main",
        "worker_failure":"original_worker_frame_private_runtime_independent_negative_FD_preservation_hold_including_all_late_context_exits",
        "authority":p.count_production_source_authority()}


def count_production_source_main_registered():
    require(_digest(COUNT_PRODUCTION_SOURCE_MAIN_POLICY_SHA256)
        and hash_payload(count_production_source_main_policy())==COUNT_PRODUCTION_SOURCE_MAIN_POLICY_SHA256,"main_unregistered")
    p.count_production_source_registered()


class CountProductionSourceRootRole:
    __slots__=("_anchor",)
    def __init__(self):raise NativeMainReceiptRefusal("REFUSED: main_factory")


class CountProductionFirstChunkWorkerRole:
    __slots__=("_anchor",)
    def __init__(self):raise NativeMainReceiptRefusal("REFUSED: main_factory")


class SourceLiveOpening:
    __slots__=("_anchor",)
    def __init__(self):raise NativeMainReceiptRefusal("REFUSED: main_factory")


class ProductionSourceBeginCommand:
    __slots__=("_anchor",)
    def __init__(self):raise NativeMainReceiptRefusal("REFUSED: main_factory")


class RootReceivedSourceMainAck:
    __slots__=("_anchor",)
    def __init__(self):raise NativeMainReceiptRefusal("REFUSED: main_factory")


class RootReceivedMainSourceBegin:
    __slots__=("_anchor",)
    def __init__(self):raise NativeMainReceiptRefusal("REFUSED: main_factory")


def _source_role_row(role):
    registry=_SOURCE_ROOT_ROLES if type(role) is CountProductionSourceRootRole else _SOURCE_WORKER_ROLES
    row=registry.get(id(role))
    try:
        require(type(row) is tuple and len(row)==8 and row[0] is role and role._anchor is row
            and id(role) not in _SOURCE_ROLE_FAILED and id(role) not in _COUNT_ROLE_FAILED and _SOURCE_ROLE_PHASES.get(id(role))=="LIVE","main_factory")
        frame=row[6]
        expected=(_source_root_context.__wrapped__.__code__ if type(role) is CountProductionSourceRootRole
            else _source_worker_context.__wrapped__.__code__)
        require(frame.f_code is expected and frame.f_globals is globals() and frame.f_locals.get("role") is role
            and frame.f_locals.get("row") is row and frame.f_locals.get("code") is row[2]
            and frame.f_locals.get("clock") is row[3] and os.getppid()==row[5],"main_factory")
        for pin in row[4]:require(_count_stdio_pin(pin[0])==pin,"main_factory")
        row[3].check();row[2].audit();return row
    except BaseException:_SOURCE_ROLE_FAILED.add(id(role));raise


@contextmanager
def _source_root_context(head,remote,operation,main_pid,begin,deadline):
    _count_role_arguments(head,remote,operation,main_pid,begin,deadline)
    require(main_pid==os.getppid() and not _SOURCE_ROOT_ROLES,"main_factory")
    count_production_source_main_registered();p._guard(head,remote)
    clock=p._CountProductionClock(profile=p.COUNT_PRODUCTION_SOURCE_FIRST_CHUNK);clock.tighten(deadline)
    code=p._Code7(head,remote,clock);role=None;primary=None
    try:
        role=object.__new__(CountProductionSourceRootRole)
        body={"head":head,"remote":remote,"operation":operation,"main_pid":main_pid,"root_pid":os.getpid(),
            "original_begin":begin,"original_deadline":clock.deadline}
        row=role,canonical_json(body).encode(),code,clock,tuple(_count_stdio_pin(fd) for fd in (0,1,2)),os.getppid(),sys._getframe(),object()
        role._anchor=row;_SOURCE_ROOT_ROLES[id(role)]=row;_SOURCE_ROLE_PHASES[id(role)]="LIVE"
        production_source_root_role_binding(role);yield role;production_source_root_role_binding(role)
    except BaseException as error:
        primary=error
        if role is not None:_SOURCE_ROLE_FAILED.add(id(role))
        raise
    finally:
        if role is not None:_SOURCE_ROLE_PHASES[id(role)]="CLOSING"
        try:code.close();code.named();p._guard(head,remote);clock.check()
        except BaseException:
            if role is not None:_SOURCE_ROLE_FAILED.add(id(role))
            if primary is None:raise
        finally:
            if role is not None:_SOURCE_ROLE_PHASES[id(role)]="CLOSED"


@contextmanager
def _source_worker_context(head,remote,operation,main_pid,root_pid,producer_pid,begin,deadline):
    _count_role_arguments(head,remote,operation,main_pid,begin,deadline)
    require(type(root_pid) is int and root_pid>0 and producer_pid==os.getppid() and not _SOURCE_WORKER_ROLES,"main_factory")
    count_production_source_main_registered();p._guard(head,remote)
    clock=p._CountProductionClock(profile=p.COUNT_PRODUCTION_SOURCE_FIRST_CHUNK);clock.tighten(deadline)
    code=p._Code7(head,remote,clock);role=None;primary=None
    try:
        role=object.__new__(CountProductionFirstChunkWorkerRole)
        body={"head":head,"remote":remote,"operation":operation,"main_pid":main_pid,"root_pid":root_pid,
            "producer_pid":producer_pid,"worker_pid":os.getpid(),"original_begin":begin,"original_deadline":clock.deadline}
        row=role,canonical_json(body).encode(),code,clock,tuple(_count_stdio_pin(fd) for fd in (0,1,2)),os.getppid(),sys._getframe(),object()
        role._anchor=row;_SOURCE_WORKER_ROLES[id(role)]=row;_SOURCE_ROLE_PHASES[id(role)]="LIVE"
        production_first_chunk_worker_role_binding(role);yield role;production_first_chunk_worker_role_binding(role)
    except BaseException as error:
        primary=error
        if role is not None:_SOURCE_ROLE_FAILED.add(id(role))
        raise
    finally:
        if role is not None:_SOURCE_ROLE_PHASES[id(role)]="CLOSING"
        try:code.close();code.named();p._guard(head,remote);clock.check()
        except BaseException:
            if role is not None:_SOURCE_ROLE_FAILED.add(id(role))
            if primary is None:raise
        finally:
            if role is not None:_SOURCE_ROLE_PHASES[id(role)]="CLOSED"


def production_source_root_role_binding(role):
    require(type(role) is CountProductionSourceRootRole,"main_factory");return _source_role_row(role)[1]


def production_source_root_context_binding(role):
    require(type(role) is CountProductionSourceRootRole,"main_factory");row=_source_role_row(role);return row[2],row[3]


def production_first_chunk_worker_role_binding(role):
    require(type(role) is CountProductionFirstChunkWorkerRole,"main_factory");return _source_role_row(role)[1]


def production_first_chunk_worker_context_binding(role):
    require(type(role) is CountProductionFirstChunkWorkerRole,"main_factory");row=_source_role_row(role);return row[2],row[3]


def _source_validate_opening(value,head,remote,nonce,root_pid):
    require(type(value) is dict and value.get("schema")==_SOURCE_SCHEMA
        and value.get("head")==head and value.get("remote")==remote and value.get("operation")==nonce,"main_binding")
    require(set(value)=={"schema","event","head","remote","operation","main_pid","root_pid","producer_pid","worker_pid",
        "original_begin","original_deadline","code_manifest","code_observations","volume_descriptor","retention_sha256","opening_sha256","authority"}
        and value["event"]=="production_opening" and value["root_pid"]==root_pid
        and all(type(value[key]) is int and value[key]>0 for key in ("main_pid","root_pid","producer_pid","worker_pid"))
        and _exact(value["authority"],p.count_production_source_authority()),"main_shape")
    require(hash_payload({key:item for key,item in value.items() if key!="opening_sha256"})==value["opening_sha256"],"main_binding")
    _count_role_arguments(head,remote,nonce,value["main_pid"],value["original_begin"],value["original_deadline"])


def _source_begin(opening):
    return {"schema":_SOURCE_SCHEMA,"event":"main_source_begin","head":opening["head"],"remote":opening["remote"],
        "operation":opening["operation"],"main_pid":opening["main_pid"],"root_pid":opening["root_pid"],
        "producer_pid":opening["producer_pid"],"worker_pid":opening["worker_pid"],
        "opening_sha256":opening["opening_sha256"],"original_deadline":opening["original_deadline"]}


def _source_ack(opening,audit_sha):
    return {**_source_begin(opening),"event":"main_open_ack","main_audit_sha256":audit_sha}


def _source_progress(opening,event):
    return {**_source_begin(opening),"event":event,"authority":p.count_production_source_authority()}


def _source_closed(opening,event,metadata):
    return {"schema":_SOURCE_SCHEMA,"event":event,"head":opening["head"],"remote":opening["remote"],
        "operation":opening["operation"],"main_pid":opening["main_pid"],"root_pid":opening["root_pid"],
        "producer_pid":opening["producer_pid"],"worker_pid":opening["worker_pid"],"opening_sha256":opening["opening_sha256"],
        "local_settlement_sha256":metadata["local_settlement_sha256"],"source_root_members":metadata["source_root_members"],
        "authority":p.count_production_source_authority()}


def _source_receive(role,opening,event):
    _source_role_row(role);reader=_COUNT_READERS.get(id(role))
    if reader is None:reader=_CountRoleLines(role)
    value=reader.read();expected=(_source_ack(opening,value.get("main_audit_sha256")) if event=="main_open_ack"
        else _source_begin(opening))
    require(type(value) is dict and _exact(value,expected) and value["event"]==event
        and (event!="main_open_ack" or _digest(value["main_audit_sha256"])),"main_binding")
    return value,reader,(canonical_json(value)+"\n").encode()


def _count_record_role_EOF(reader,block):
    caller=sys._getframe(1)
    require(caller.f_code is _COUNT_ROLE_FINISH_CODE and caller.f_globals is globals()
        and caller.f_locals.get("self") is reader and caller.f_locals.get("block") is block and block==b""
        and _COUNT_READERS.get(id(reader.role)) is reader,"main_factory")
    require(reader not in _COUNT_ROLE_EOF,"main_factory")
    _COUNT_ROLE_EOF[reader]=(reader,reader.role,_count_role_row(reader.role),sys._getframe())


def _source_root_message(role,opening,event):
    caller=sys._getframe(1)
    require(caller.f_code is _COUNT_SOURCE_BODY_CODES["count_production_source_root"] and caller.f_globals is globals(),"main_factory")
    value,reader,raw=_source_receive(role,opening,event)
    if event=="main_source_begin":reader.finish()
    cls=RootReceivedSourceMainAck if event=="main_open_ack" else RootReceivedMainSourceBegin
    cap=object.__new__(cls);row=(cap,role,_source_role_row(role),opening["opening_sha256"],raw,reader,sys._getframe(),object())
    cap._anchor=row;_SOURCE_ROOT_MESSAGES[id(cap)]=row;return cap


def _source_root_message_binding(cap,cls,event):
    row=_SOURCE_ROOT_MESSAGES.get(id(cap)) if type(cap) is cls else None
    require(type(row) is tuple and len(row)==8 and row[0] is cap and cap._anchor is row
        and _source_role_row(row[1]) is row[2] and _COUNT_READERS.get(id(row[1])) is row[5],"main_factory")
    frame=row[6]
    require(frame.f_code is _source_root_message.__code__ and frame.f_globals is globals()
        and frame.f_locals.get("cap") is cap and frame.f_locals.get("row") is row and frame.f_locals.get("raw") is row[4],
        "main_factory")
    if event=="main_source_begin":_source_reader_eof(row[5])
    return row[4]


def production_source_main_ack_binding(cap):
    return _source_root_message_binding(cap,RootReceivedSourceMainAck,"main_open_ack")


def production_main_source_begin_binding(cap):
    return _source_root_message_binding(cap,RootReceivedMainSourceBegin,"main_source_begin")


def _source_reader_eof(reader):
    row=_COUNT_ROLE_EOF.get(reader)
    require(type(row) is tuple and len(row)==4 and row[0] is reader and row[1] is reader.role
        and _count_role_row(row[1]) is row[2],"main_factory")
    frame=row[3]
    require(frame.f_code is _count_record_role_EOF.__code__ and frame.f_globals is globals()
        and frame.f_locals.get("reader") is reader and frame.f_locals.get("block")==b"","main_factory")
    return row


def _source_worker_opening(role,objects):
    from scripts import capture_short_interest_durable_counts as q
    from scripts import short_interest_count_durable_transport as t
    from scripts import short_interest_count_response_volume as v
    from scripts import short_interest_count_negative_custody as n
    require(type(objects) is tuple and len(objects)==4,"main_factory")
    session,operation,volume,retention=objects
    source=q.source_production_prepared_session_binding(session);op=t.source_production_preparing_operation_binding(operation)
    vb=v.source_production_prepared_volume_binding(volume,operation,session)
    kept=n.source_production_prepared_preservation_binding(retention,session,operation,volume)
    row=_source_role_row(role);body=_count_json(row[1]+b"\n");clock=row[3];code=row[2]
    require(op[1] is session and op[2] is source and vb[7] is op and kept[2] is source and kept[4] is op
        and source[6:8]==(body["head"],body["remote"]),"main_binding")
    clock.tighten(min(source[12]+3600,vb[9]));body["original_deadline"]=clock.deadline
    descriptor=_count_json(v.source_production_prepared_volume_descriptor(volume,operation,session)+b"\n")
    candidate={"schema":_SOURCE_SCHEMA,"event":"production_opening",**body,"code_manifest":dict(code.manifest),
        "code_observations":[{"path":name,"stamp9":list(values[1]),"sha256":hash_bytes(values[2])} for name,values in sorted(code.rows.items())],
        "volume_descriptor":descriptor,"retention_sha256":hash_payload({"policy":kept[9],"root":kept[6][4],
            "root_identity":kept[6][5],"native":kept[6][6],"node":kept[6][7],"readonly_independent_FD":True}),
        "authority":p.count_production_source_authority()}
    opening={**candidate,"opening_sha256":hash_payload(candidate)}
    _source_validate_opening(opening,body["head"],body["remote"],body["operation"],body["root_pid"])
    return opening,(source,op,vb,kept)


def _source_make_live_opening(role,objects,origins,opening,ack,reader):
    caller=sys._getframe(1)
    require(caller.f_code is _COUNT_SOURCE_BODY_CODES["count_production_source_worker_first_chunk"]
        and caller.f_globals is globals() and _COUNT_READERS.get(id(role)) is reader,"main_factory")
    cap=object.__new__(SourceLiveOpening)
    row=(cap,role,_source_role_row(role),objects,origins,canonical_json(opening).encode(),
        canonical_json(ack).encode(),reader,sys._getframe(),object())
    cap._anchor=row;_SOURCE_LIVE_OPENINGS[id(cap)]=row
    production_source_live_opening_binding(cap);return cap


def production_source_live_opening_binding(cap):
    row=_SOURCE_LIVE_OPENINGS.get(id(cap)) if type(cap) is SourceLiveOpening else None
    try:
        require(type(row) is tuple and len(row)==10 and row[0] is cap and cap._anchor is row
            and id(cap) not in _SOURCE_LIVE_FAILED and _source_role_row(row[1]) is row[2]
            and _COUNT_READERS.get(id(row[1])) is row[7],"main_factory")
        frame=row[8]
        require(frame.f_code is _source_make_live_opening.__code__ and frame.f_globals is globals()
            and frame.f_locals.get("cap") is cap and frame.f_locals.get("row") is row,"main_factory")
        from scripts import capture_short_interest_durable_counts as q
        from scripts import short_interest_count_durable_transport as t
        from scripts import short_interest_count_response_volume as v
        from scripts import short_interest_count_negative_custody as n
        session,op,volume,negative=row[3]
        current=(q.source_production_prepared_session_binding(session),t.source_production_preparing_operation_binding(op),
            v.source_production_prepared_volume_binding(volume,op,session),
            n.source_production_prepared_preservation_binding(negative,session,op,volume))
        require(all(new is old for new,old in zip(current,row[4])),"main_original");return row
    except BaseException:_SOURCE_LIVE_FAILED.add(id(cap));raise


def _source_make_begin(live,role,opening):
    caller=sys._getframe(1)
    require(caller.f_code is _COUNT_SOURCE_BODY_CODES["count_production_source_worker_first_chunk"]
        and caller.f_globals is globals(),"main_factory")
    value,reader,raw=_source_receive(role,opening,"main_source_begin");reader.finish();_source_reader_eof(reader)
    original=production_source_live_opening_binding(live)
    cap=object.__new__(ProductionSourceBeginCommand)
    row=(cap,live,original,raw,reader,sys._getframe(),object())
    cap._anchor=row;_SOURCE_BEGIN_CAPS[id(cap)]=row;return cap


def production_source_begin_binding(cap):
    row=_SOURCE_BEGIN_CAPS.get(id(cap)) if type(cap) is ProductionSourceBeginCommand else None
    try:
        require(type(row) is tuple and len(row)==7 and row[0] is cap and cap._anchor is row
            and id(cap) not in _SOURCE_BEGIN_FAILED and production_source_live_opening_binding(row[1]) is row[2]
            and _COUNT_READERS.get(id(row[2][1])) is row[4],"main_factory")
        frame=row[5]
        require(frame.f_code is _source_make_begin.__code__ and frame.f_globals is globals()
            and frame.f_locals.get("cap") is cap and frame.f_locals.get("row") is row
            and frame.f_locals.get("raw") is row[3],"main_factory")
        _source_reader_eof(row[4]);return row
    except BaseException:_SOURCE_BEGIN_FAILED.add(id(cap));raise


def count_production_source_worker_first_chunk(head,remote,operation,main_pid,root_pid,producer_pid,begin,deadline):
    _source_actual_guard()
    from scripts import capture_short_interest_durable_counts as q
    live=command=runtime=role=None
    try:
        with _source_worker_context(head,remote,operation,main_pid,root_pid,producer_pid,begin,deadline) as role:
            clock=production_first_chunk_worker_context_binding(role)[1]
            with q.prepare_production_source_worker(role) as objects:
                opening,origins=_source_worker_opening(role,objects);_count_write(1,opening)
                ack,reader,raw=_source_receive(role,opening,"main_open_ack")
                live=_source_make_live_opening(role,objects,origins,opening,ack,reader)
                _count_write(1,_source_progress(opening,"production_acknowledged"))
                command=_source_make_begin(live,role,opening)
                permission=q.issue_registered_source_permission(live,command)
                with q.open_production_source_operation(permission) as runtime:q.execute_production_source_chunk(runtime)
            _SOURCE_LIVE_FAILED.add(id(live));_SOURCE_BEGIN_FAILED.add(id(command))
            settled=q.finish_production_source_chunk(runtime)
            q.production_local_settlement_binding(settled)
            metadata=q.production_local_settlement_metadata(settled)
            production_first_chunk_worker_role_binding(role)
            _count_write(1,_source_closed(opening,"worker_source_first_chunk_closed",metadata));clock.check()
    except BaseException as error:
        # The original worker frame remains the owner after a failed context
        # exit.  Only q's private issued runtime can recover its same original
        # independent negative FD; expired LIVE callbacks are not consulted.
        if role is not None:q.preserve_production_source_worker_failure(role,error)
        raise


def _source_root_command(head,remote,nonce,pid,begin,deadline):
    return [p.worker.PYTHON,"-I","-B","-c",_COUNT_BOOTSTRAP,"count-production-source-root","--head",head,"--remote",remote,
        "--operation",nonce,"--main-pid",str(pid),"--original-begin",repr(begin),"--original-deadline",repr(deadline)]


def _source_worker_command(source):
    body=_count_json(source[5]+b"\n")
    return [p.worker.PYTHON,"-I","-B","-c",_COUNT_BOOTSTRAP,"count-production-source-worker","--head",source[1],"--remote",source[2],
        "--operation",body["operation"],"--main-pid",str(body["main_pid"]),"--root-pid",str(body["root_pid"]),
        "--producer-pid",str(source[8]),"--original-begin",repr(body["original_begin"]),
        "--original-deadline",repr(min(body["original_deadline"],source[7].deadline))]


def _source_spawn(argv,clock,owner,role):
    caller=sys._getframe(1)
    expected=(_COUNT_SOURCE_BODY_CODES["coordinate_count_production_source_first_chunk"] if role=="Root"
        else _COUNT_SOURCE_BODY_CODES["launch_count_production_source_worker_first_chunk"])
    require(caller.f_code is expected and caller.f_globals is globals(),"main_factory")
    if role=="Root":
        require(_SOURCE_MAIN_INVOCATIONS.get(id(owner)) is owner and owner[6] is caller.f_locals.get("code")
            and owner[7] is clock and owner[8] is caller,"main_factory")
        wanted=_source_root_command(*owner[:6])
    else:
        source=p.production_source_producer_binding(owner)
        require(source[7] is clock and caller.f_locals.get("scope") is owner,"main_factory");wanted=_source_worker_command(source)
    require(type(argv) is list and argv==wanted,"main_factory")
    environment=p.worker._environment()
    process=subprocess.Popen(argv,cwd=ROOT,env=environment,stdin=subprocess.PIPE,stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,shell=False,close_fds=True)
    try:
        require(type(process) is _COUNT_POPEN_TYPE and type(process.pid) is int and process.pid>0
            and all(file is not None for file in (process.stdin,process.stdout,process.stderr)),"main_factory")
        return _CountOwnedChild(process,argv,environment,clock,owner,role,sys._getframe())
    except BaseException:
        # The child is already running: hold it as unknown, never orphan it.
        _count_unknown_hold(owner,process,sys.exc_info()[1])
        raise


def launch_count_production_source_worker_first_chunk(scope):
    _source_actual_guard()
    source=p.production_source_producer_binding(scope)
    return _source_spawn(_source_worker_command(source),source[7],scope,"source_worker")


def _source_send_begin(child,value):
    def action():
        child._origin()
        if child.role=="Root":require(_SOURCE_MAIN_INVOCATIONS.get(id(child.owner)) is child.owner,"main_factory")
        else:require(p.production_source_producer_binding(child.owner)[7] is child.clock,"main_factory")
        require(type(value) is dict and value.get("schema")==_SOURCE_SCHEMA and value.get("event")=="main_source_begin","main_binding")
        child.live();_count_positive_write(child.process.stdin,(canonical_json(value)+"\n").encode())
        child.process.stdin.close();child.input_closed=True;child.clock.check()
    return child._run(action)


def count_production_source_root(head,remote,operation,main_pid,begin,deadline):
    _source_actual_guard()
    with _source_root_context(head,remote,operation,main_pid,begin,deadline) as role:
        clock=production_source_root_context_binding(role)[1]
        with p.open_count_production_source_root(head,remote,role) as native:
            opening=native.opening_packet();_source_validate_opening(opening,head,remote,operation,os.getpid())
            require(opening["main_pid"]==main_pid and opening["original_deadline"]<=clock.deadline,"main_binding")
            clock.tighten(opening["original_deadline"]);_count_write(1,opening)
            ack=_source_root_message(role,opening,"main_open_ack")
            acknowledged=native.accept_main_ack(ack)
            require(_exact(acknowledged,_source_progress(opening,"production_acknowledged")),"main_binding")
            _count_write(1,acknowledged)
            begin_cap=_source_root_message(role,opening,"main_source_begin");native.begin_source(begin_cap)
        closed=native.closed_packet();_source_validate_root_closed(closed,opening)
        production_source_root_role_binding(role);_count_write(1,closed);clock.check()


def _source_validate_root_closed(value,opening):
    validate_production_source_closed_metadata(value)
    expected=_source_closed(opening,"root_source_first_chunk_closed",value)
    require(set(value)==set(expected)|{"worker_stdout_sha256","worker_stderr_sha256","GUI_kernel_exit"}
        and all(_exact(value[name],item) for name,item in expected.items())
        and _digest(value["local_settlement_sha256"]) and _digest(value["worker_stdout_sha256"])
        and value["worker_stderr_sha256"]==hash_bytes(b"") and type(value["GUI_kernel_exit"]) is int
        and value["GUI_kernel_exit"]==0,"main_closed")


def _source_volume_descriptor(value):
    from scripts import short_interest_count_response_volume as storage
    keys={"schema","policy_sha256","operator_registration_sha256","session_code_identity_sha256",
        "session_code_manifest_sha256","namespace","mount","chunk","plan_sha256","root_protection4",
        "root_identity4","native_identity9","device_node6","backing_identity5","parents","original_system_entries",
        "original_begin","original_deadline","mutable_container_not_file_evidence_seal","source_or_FD_capability","authority"}
    require(type(value) is dict and set(value)==keys
        and value["schema"]=="si-count-source-production-preparing-volume-descriptor-v1"
        and value["policy_sha256"]==storage.SOURCE_PRODUCTION_VOLUME_POLICY_SHA256
        and all(_digest(value[name]) for name in ("policy_sha256","operator_registration_sha256","session_code_identity_sha256",
            "session_code_manifest_sha256","plan_sha256"))
        and type(value["chunk"]) is int and value["chunk"]==1
        and value["mutable_container_not_file_evidence_seal"] is True and value["source_or_FD_capability"] is False
        and _exact(value["authority"],storage.authority()),"main_shape")
    namespace="count-production-source-20261108-v1-"+value["plan_sha256"]+"-chunk001"
    path=ROOT/storage.PARENT/namespace/storage.MOUNT_NAME
    require(value["namespace"]==namespace and value["mount"]==str(path),"main_binding")
    for name,length in (("root_protection4",4),("root_identity4",4),("device_node6",6),("backing_identity5",5)):
        require(type(value[name]) is list and len(value[name])==length
            and all(type(number) is int and 0<=number<2**64 for number in value[name]),"main_shape")
    native=_count_native9(value["native_identity9"])
    require(native[7]==str(path) and re.fullmatch(r"/dev/disk[0-9]+(?:s[0-9]+)+",native[8]) is not None,"main_shape")
    require(type(value["parents"]) is list and len(value["parents"])==2,"main_shape")
    for record,expected in zip(value["parents"],(ROOT/storage.PARENT,path.parent)):
        require(type(record) is list and len(record)==2 and record[0]==str(expected)
            and type(record[1]) is list and len(record[1])==4
            and all(type(number) is int and 0<=number<2**64 for number in record[1]),"main_shape")
    require(type(value["original_system_entries"]) is list and len(value["original_system_entries"])<=1,"main_shape")
    for record in value["original_system_entries"]:
        require(type(record) is list and len(record)==2 and record[0]==".fseventsd"
            and type(record[1]) is list and len(record[1])==5
            and all(type(number) is int and 0<=number<2**64 for number in record[1]),"main_shape")
    require(type(value["original_begin"]) in (int,float) and type(value["original_deadline"]) in (int,float)
        and math.isfinite(value["original_begin"]) and math.isfinite(value["original_deadline"])
        and 0<=value["original_begin"]<=value["original_deadline"]<=value["original_begin"]+3600,"main_deadline")
    return path,native


_SOURCE_AUDIT_FAILED=set()

class _SourceOpeningAudit(_Latched):
    """Main's readonly opens against original creator observations, not reseals."""
    def __init__(self,opening,code,clock):
        super().__init__();self.fds=[];self.opening=opening;self.code=code;self.clock=clock
        self.opening_raw=canonical_json(opening).encode();self.parents=[];self.backing=None;self.closed=False
        from scripts import short_interest_count_response_volume as storage
        descriptor=opening["volume_descriptor"]
        path,native=_source_volume_descriptor(descriptor)
        require(path.resolve()==path,"main_directory")
        try:
            for parent,pin in descriptor["parents"]:
                parent=Path(parent);require(parent.resolve()==parent,"main_directory")
                fd=os.open(parent,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW);self.fds.append(fd)
                self.parents.append((parent,fd,tuple(pin)))
            fd=os.open(storage.IMAGE_NAME,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=self.parents[-1][1]);self.fds.append(fd)
            self.backing=fd,tuple(descriptor["backing_identity5"])
            fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW);self.fds.append(fd)
            self.original=(fd,tuple(descriptor["root_protection4"]),tuple(descriptor["root_identity4"]),native,tuple(descriptor["device_node6"]))
            self.audit()
        except BaseException:
            self.failed=True;_SOURCE_AUDIT_FAILED.add(self);remaining=[]
            for fd in self.fds:
                try:os.close(fd)
                except BaseException:remaining.append(fd)
            self.fds=remaining;raise
    def _run(self,action):
        require(self not in _SOURCE_AUDIT_FAILED and not self.failed,"main_latched")
        try:return action()
        except BaseException:self.failed=True;_SOURCE_AUDIT_FAILED.add(self);raise
    def audit(self):
        return self._run(self._audit)
    def _audit(self):
        from scripts import short_interest_count_response_volume as storage
        require(not self.closed and not self.failed and canonical_json(self.opening).encode()==self.opening_raw,"main_original")
        self.clock.check();fd,pin,identity,native,node=self.original
        for info in (os.fstat(fd),os.lstat(self.opening["volume_descriptor"]["mount"])):
            require(storage._directory(info)==pin and (info.st_dev,info.st_ino,info.st_uid,info.st_gid)==identity,"main_original")
        require(storage._mount_identity(storage._native_statfs(fd))==native
            and storage._node_pin(native[-1],pin[0])==node,"main_original")
        for path,descriptor,original in self.parents:
            require(storage._directory(os.fstat(descriptor))==storage._directory(path.lstat())==original,"main_original")
        require(tuple(sorted(os.listdir(self.parents[-1][1])))==(storage.IMAGE_NAME,storage.MOUNT_NAME),"main_original")
        require(storage._backing(os.fstat(self.backing[0]))==storage._backing(os.stat(storage.IMAGE_NAME,
            dir_fd=self.parents[-1][1],follow_symlinks=False))==self.backing[1],"main_original")
        expected=self.opening["volume_descriptor"]["original_system_entries"]
        source=_SOURCE_AUDIT_ROSTERS.get(self)
        members=() if source is None else _source_audit_roster(self,source)
        expected_names={name for name,_ in expected}|{name for name,_ in members}
        require(set(os.listdir(fd))==expected_names,"main_original")
        for name,original in expected:
            info=os.stat(name,dir_fd=fd,follow_symlinks=False)
            require((info.st_dev,info.st_ino,info.st_uid,info.st_gid,info.st_mode)==tuple(original),"main_original")
        for name,member_pin in members:
            info=os.stat(name,dir_fd=fd,follow_symlinks=False)
            require(storage._directory(info)==member_pin and info.st_gid==identity[3]
                and info.st_dev==identity[0],"main_original")
        require(_exact(self.code.manifest,self.opening["code_manifest"]),"main_code")
        require(type(self.opening["code_observations"]) is list and len(self.opening["code_observations"])==len(self.code.rows),"main_code")
        observed=self.opening["code_observations"]
        require(all(type(record) is dict and set(record)=={"path","stamp9","sha256"}
            and type(record["path"]) is str for record in observed)
            and len({record["path"] for record in observed})==len(observed)
            and {record["path"] for record in observed}==set(self.code.rows),"main_code")
        for record in observed:
            require(type(record) is dict and set(record)=={"path","stamp9","sha256"} and record["path"] in self.code.rows,"main_code")
            unused,stamp,raw=self.code.rows[record["path"]]
            require(tuple(record["stamp9"])==stamp and hash_bytes(raw)==record["sha256"],"main_code")
        self.code.audit()
        require(set(os.listdir(fd))==expected_names,"main_original")
        self.clock.check()
        return hash_payload({"opening_sha256":self.opening["opening_sha256"],"root":list(pin),"native":list(native),"code":self.code.manifest})
    def close(self):
        if self.closed:return
        first=None
        try:self.audit()
        except BaseException as error:first=error
        remaining=[]
        for fd in reversed(self.fds):
            try:os.close(fd)
            except BaseException as error:
                remaining.append(fd)
                if first is None:first=error
        self.fds=list(reversed(remaining));self.closed=not self.fds
        if first is None:
            try:
                from scripts import short_interest_count_response_volume as storage
                for path,unused,original in self.parents:require(storage._directory(path.lstat())==original,"main_original")
                descriptor=self.opening["volume_descriptor"];root=Path(descriptor["mount"])
                require(storage._directory(root.lstat())==self.original[1]
                    and storage._backing((root.parent/storage.IMAGE_NAME).lstat())==self.backing[1],"main_original")
                self.code.named();self.clock.check()
            except BaseException as error:first=error
        if first is not None:self.failed=True;_SOURCE_AUDIT_FAILED.add(self);raise first



def validate_production_source_opening(value,head,remote,nonce,root_pid):
    return _source_validate_opening(value,head,remote,nonce,root_pid)


def validate_production_source_closed_metadata(value):
    require(type(value) is dict and _digest(value.get("local_settlement_sha256"))
        and type(value.get("source_root_members")) is list and len(value["source_root_members"])==3,"main_closed")
    roles=set()
    for row in value["source_root_members"]:
        require(type(row) is list and len(row)==2,"main_shape")
        role,pin=row
        require(type(role) is str and role in ("capture","claim","checkpoint") and role not in roles
            and type(pin) is list and len(pin)==4 and all(type(item) is int and 0<=item<2**64 for item in pin),"main_shape")
        roles.add(role)
    return value


def _source_audit_roster(audit,source):
    require(type(source) is tuple and len(source)==4 and source[0] is audit,"main_factory")
    frame=source[2]
    require(frame.f_code is _COUNT_SOURCE_BODY_CODES["coordinate_count_production_source_first_chunk"]
        and frame.f_globals is globals() and frame.f_locals.get("audit") is audit
        and canonical_json(frame.f_locals.get("closed")).encode()==source[1],"main_factory")
    value=json.loads(source[1]);return tuple((role,tuple(pin)) for role,pin in value["source_root_members"])


def _source_accept_roster(audit,closed,child):
    caller=sys._getframe(1)
    require(caller.f_code is _COUNT_SOURCE_BODY_CODES["coordinate_count_production_source_first_chunk"]
        and caller.f_globals is globals() and caller.f_locals.get("audit") is audit
        and caller.f_locals.get("closed") is closed and caller.f_locals.get("child") is child
        and audit not in _SOURCE_AUDIT_ROSTERS,"main_factory")
    raw=canonical_json(closed).encode()
    require(raw+b"\n" in child.stdout,"main_original")
    _SOURCE_AUDIT_ROSTERS[audit]=(audit,raw,caller,object())


def coordinate_count_production_source_first_chunk(head,remote):
    _source_actual_guard()
    count_production_source_main_registered();require(not _SOURCE_MAIN_INVOCATIONS,"main_latched")
    p.count_production_source_registered();p._guard(head,remote)
    clock=p._CountProductionClock(profile=p.COUNT_PRODUCTION_SOURCE_FIRST_CHUNK);code=p._Code7(head,remote,clock)
    nonce=secrets.token_hex(16);child=audit=None;failure=None;known_negative=False
    invocation=(head,remote,nonce,os.getpid(),clock.begin,clock.deadline,code,clock,sys._getframe(),object())
    _SOURCE_MAIN_INVOCATIONS[id(invocation)]=invocation
    try:
        child=_source_spawn(_source_root_command(*invocation[:6]),clock,invocation,"Root")
        opening=child.read();_source_validate_opening(opening,head,remote,nonce,child.process.pid)
        require(opening["main_pid"]==os.getpid() and opening["original_deadline"]<=clock.deadline,"main_binding")
        clock.tighten(opening["original_deadline"]);child.live()
        audit=_SourceOpeningAudit(opening,code,clock);digest=audit.audit();child.live()
        child.send(_source_ack(opening,digest))
        acknowledged=child.read();require(_exact(acknowledged,_source_progress(opening,"production_acknowledged")),"main_binding")
        audit.audit();code.audit();p._guard(head,remote);child.live()
        child.send_source_begin(_source_begin(opening))
        closed=child.read();_source_validate_root_closed(closed,opening)
        _source_accept_roster(audit,closed,child)
        wait=child.finish();audit.audit();code.audit();p._guard(head,remote)
        audit.close();audit=None;code.close();code.named();clock.check();child.close()
        p._guard(head,remote);clock.check()
        summary={"schema":_SOURCE_SCHEMA+"-Main-closed","status":"closed_production_source_first_chunk_transport_only",
            "runtime_head":head,"actual_remote":remote,"operation":nonce,"opening_sha256":opening["opening_sha256"],
            "local_settlement_sha256":closed["local_settlement_sha256"],"Root_actual_wait":wait[1],
            "Root_stdout_sha256":wait[2],"Root_stderr_sha256":wait[3],"original_begin":clock.begin,
            "original_deadline":clock.deadline,"authority":p.count_production_source_authority()}
        value=object.__new__(CountProductionSourceObservation)
        record=(value,canonical_json(summary).encode(),invocation,child,wait,sys._getframe(),object())
        value._anchor=record;_SOURCE_MAIN_CLOSED[id(value)]=record;return value
    except BaseException as error:
        failure=error
        if child is not None and child not in _COUNT_WAITS:
            known_negative=production_child_known_negative(child)
            if not known_negative:_count_unknown_hold(invocation,child,audit,code,error)
        raise
    finally:
        if failure is not None and (child is None or child in _COUNT_WAITS or known_negative):
            if audit is not None:
                try:audit.close()
                except BaseException:pass
            try:code.close()
            except BaseException:pass


class CountProductionSourceObservation:
    __slots__=("_anchor",)
    def __init__(self):raise NativeMainReceiptRefusal("REFUSED: main_factory")
    def public_summary(self):
        row=_SOURCE_MAIN_CLOSED.get(id(self))
        require(type(row) is tuple and row[0] is self and self._anchor is row,"main_factory")
        frame=row[5]
        require(frame.f_code is _COUNT_SOURCE_BODY_CODES["coordinate_count_production_source_first_chunk"]
            and frame.f_globals is globals() and frame.f_locals.get("value") is self
            and frame.f_locals.get("record") is row and _count_wait_binding(row[3]) is row[4],"main_factory")
        return json.loads(row[1])


def _source_actual_guard_factory():
    from scripts import short_interest_count_source_authority as scope
    original,code=scope.require_production_dispatch_allowed,scope.require_production_dispatch_allowed.__code__
    def guard():
        if scope.require_production_dispatch_allowed is not original or original.__code__ is not code:
            raise NativeMainReceiptRefusal("REFUSED: main_source_refused")
        original()
    return guard


def _source_failure_summary(error):
    from scripts import short_interest_count_source_authority as scope
    value=scope.production_failure_summary(error)
    return value if value["contract_code"] is not None else failure_summary(error)


def _source_main(argv):
    parser=argparse.ArgumentParser(description="Fixed pending SOURCE-first-chunk production controller")
    parser.add_argument("role",choices=("count-production-source-coordinate","count-production-source-root","count-production-source-worker"))
    parser.add_argument("--head",required=True);parser.add_argument("--remote",required=True)
    parser.add_argument("--operation");parser.add_argument("--main-pid",type=int);parser.add_argument("--root-pid",type=int)
    parser.add_argument("--producer-pid",type=int);parser.add_argument("--original-begin",type=float);parser.add_argument("--original-deadline",type=float)
    args=parser.parse_args(argv)
    try:
        _source_actual_guard()
        if args.role=="count-production-source-coordinate":
            result=coordinate_count_production_source_first_chunk(args.head,args.remote);_count_write(1,result.public_summary())
        elif args.role=="count-production-source-root":
            count_production_source_root(args.head,args.remote,args.operation,args.main_pid,args.original_begin,args.original_deadline)
        else:count_production_source_worker_first_chunk(args.head,args.remote,args.operation,args.main_pid,args.root_pid,
            args.producer_pid,args.original_begin,args.original_deadline)
    except BaseException as error:
        _count_write(1,{"schema":_SOURCE_SCHEMA,"event":"process_refused","role":args.role,
            "failure":_source_failure_summary(error),"authority":p.count_production_source_authority()})
        return 2
    return 0


def _install_source_main_entries():
    reject,reject_code,error_class=require,require.__code__,NativeMainReceiptRefusal
    names=("coordinate_count_production_source_first_chunk","count_production_source_root","count_production_source_worker_first_chunk",
        "launch_count_production_source_worker_first_chunk","production_source_root_role_binding","production_source_root_context_binding",
        "production_first_chunk_worker_role_binding","production_first_chunk_worker_context_binding","production_source_main_ack_binding",
        "production_main_source_begin_binding","production_source_live_opening_binding","production_source_begin_binding","_source_role_row")
    bodies={name:globals()[name].__code__ for name in names};originals=tuple((globals()[name],globals()[name].__code__) for name in names)
    native_owners=(("os",os),("select",select),("fcntl",fcntl),("sys",sys))
    native_pins=tuple((owner,name,getattr(owner,name)) for owner,names2 in (
        (os,("open","close","read","write","fstat","stat","lstat","getuid","getgid","getpid","getppid","listdir","set_blocking")),
        (select,("select",)),(fcntl,("fcntl",)),(sys,("_getframe",))) for name in names2
        if owner is not None and hasattr(owner,name))  # Importable on non-POSIX hosts; every POSIX primitive exists here.
    check=checker_code=None
    def fail(args):
        if not args:return
        value=args[0]
        if type(value) in (CountProductionSourceRootRole,CountProductionFirstChunkWorkerRole):_SOURCE_ROLE_FAILED.add(id(value))
        if type(value) is SourceLiveOpening:_SOURCE_LIVE_FAILED.add(id(value))
        if type(value) is ProductionSourceBeginCommand:_SOURCE_BEGIN_FAILED.add(id(value))
        if type(value) is _SourceOpeningAudit:_SOURCE_AUDIT_FAILED.add(value)
    def wrap(function):
        def guarded(*args,**kwargs):
            try:
                if check.__code__ is not checker_code:raise error_class("REFUSED: main_unregistered")
                check();return function(*args,**kwargs)
            except BaseException:fail(args);raise
        guarded.__name__=function.__name__;return guarded
    for name in names:globals()[name]=wrap(globals()[name])
    _SourceOpeningAudit._run=wrap(_SourceOpeningAudit._run)
    functions=tuple((name,value,value.__code__) for name,value in tuple(globals().items())
        if (name.startswith("_source_") or name.startswith("production_source_") or name.startswith("production_first_chunk_") or name=="production_main_source_begin_binding")
        and name not in ("production_source_worker_role_binding","production_source_worker_context_binding")
        and callable(value) and hasattr(value,"__code__"))
    methods=tuple((cls,name,method,method.__code__) for cls in (_SourceOpeningAudit,CountProductionSourceObservation)
        for name,method in vars(cls).items() if hasattr(method,"__code__"))
    def registration():
        if require is not reject or reject.__code__ is not reject_code or NativeMainReceiptRefusal is not error_class:
            raise error_class("REFUSED: main_unregistered")
        reject(globals().get("count_production_source_main_registered") is registration
            and all(globals().get(name) is original for name,original in native_owners)
            and all(getattr(owner,name) is original for owner,name,original in native_pins)
            and all(globals().get(name) is function and function.__code__ is code for name,function,code in functions)
            and all(function.__code__ is code for function,code in originals)
            and all(vars(cls).get(name) is method and method.__code__ is code for cls,name,method,code in methods),
            "main_unregistered")
        # Pure software registration; actual entry remains separately PENDING.
        reject(_digest(COUNT_PRODUCTION_SOURCE_MAIN_POLICY_SHA256)
            and hash_payload(count_production_source_main_policy())==COUNT_PRODUCTION_SOURCE_MAIN_POLICY_SHA256,"main_unregistered")
        p.count_production_source_registered()
    check=registration;checker_code=registration.__code__;return registration,bodies


def _count_channel_issuer():
    reject,reject_code=require,require.__code__
    states={}
    methods=tuple((cls,method.__code__) for cls in (_CountOwnedChild,_CountRoleLines)
        for item in vars(cls).values()
        for method in ([item.fget,item.fset] if isinstance(item,property) else [item])
        if method is not None and hasattr(method,"__code__"))
    nested=tuple((cls,constant) for cls,code in methods for constant in code.co_consts
        if isinstance(constant,CodeType))
    allowed=methods+nested
    def access(value,*,birth=None):
        caller=sys._getframe(1)
        valid=(caller.f_globals is globals() and any(type(value) is cls and caller.f_code is code
            and caller.f_locals.get("self") is value for cls,code in allowed))
        if type(value) is _CountOwnedChild and caller.f_code is _count_record_EOF.__code__:
            valid=(caller.f_globals is globals() and caller.f_locals.get("child") is value)
        if require is not reject or reject.__code__ is not reject_code or not valid:
            if type(value) is _CountOwnedChild:_COUNT_CHILD_FAILED.add(value)
            elif type(value) is _CountRoleLines:_COUNT_ROLE_FAILED.add(id(value.role))
            reject(False,"main_factory")
        if birth is not None:
            reject(caller.f_code is type(value).__init__.__code__ and value not in states
                and type(birth) is dict,"main_factory")
            states[value]=birth
        reject(value in states,"main_factory")
        return states[value]
    return access


def _install_count_production_entry_checks():
    """Original new-profile checks; legacy300 entry points remain untouched."""
    reject,reject_code,error_class=require,require.__code__,NativeMainReceiptRefusal
    process_module,process_class=subprocess,_COUNT_POPEN_TYPE
    process_methods=tuple((name,getattr(process_class,name),getattr(process_class,name).__code__)
        for name in ("__init__","poll","wait"))
    check=check_code=None
    functions=("coordinate_count_production_stage_a","count_production_root","count_production_source_worker",
        "launch_count_production_source_worker","production_root_role_binding","production_root_context_binding",
        "production_source_worker_role_binding","production_source_worker_context_binding","production_main_ack_binding",
        "production_main_drain_binding","production_live_opening_binding")
    bodies={name:globals()[name].__code__ for name in functions}
    original_bodies=tuple((globals()[name],globals()[name].__code__) for name in functions)
    def fail(args):
        if not args:return
        value=args[0]
        if type(value) in (CountProductionRootRole,CountProductionSourceWorkerRole):_COUNT_ROLE_FAILED.add(id(value))
        elif type(value) is CountProductionLiveOpening:_COUNT_OPENING_FAILED.add(id(value))
        elif type(value) is _CountOwnedChild:_COUNT_CHILD_FAILED.add(value)
        elif type(value) is _CountOpeningAudit:_COUNT_AUDIT_FAILED.add(value)
    def wrap(function):
        def checked(*args,**kwargs):
            try:
                if check.__code__ is not check_code:raise error_class("REFUSED: main_unregistered")
                check();return function(*args,**kwargs)
            except BaseException:fail(args);raise
        checked.__name__=function.__name__
        return checked
    for name in functions:globals()[name]=wrap(globals()[name])
    for cls in (_CountOwnedChild,_CountOpeningAudit,_CountRoleLines):cls._run=wrap(cls._run)
    namespace=globals()
    pinned=tuple((name,value,value.__code__) for name,value in tuple(namespace.items())
        if (name.startswith("_count_") or name.startswith("production_") or name.startswith("count_production_"))
        and callable(value) and hasattr(value,"__code__") and name!="count_production_main_registered")
    methods=tuple((cls,name,value,value.__code__) for cls in (_CountOwnedChild,_CountOpeningAudit,_CountRoleLines)
        for name,value in tuple(vars(cls).items()) if hasattr(value,"__code__"))
    properties=tuple((cls,name,value,value.fget,value.fget.__code__,value.fset,
        None if value.fset is None else value.fset.__code__)
        for cls in (_CountOwnedChild,_CountRoleLines) for name,value in vars(cls).items() if isinstance(value,property))
    def registration():
        if require is not reject or reject.__code__ is not reject_code or NativeMainReceiptRefusal is not error_class:
            raise error_class("REFUSED: main_unregistered")
        reject(namespace.get("count_production_main_registered") is registration
            and all(namespace.get(name) is function and function.__code__ is code for name,function,code in pinned)
            and all(function.__code__ is code for function,code in original_bodies)
            and all(vars(cls).get(name) is method and method.__code__ is code for cls,name,method,code in methods)
            and all(vars(cls).get(name) is prop and getter.__code__ is getcode
                and (setter is None or setter.__code__ is setcode)
                for cls,name,prop,getter,getcode,setter,setcode in properties)
            and subprocess is process_module and subprocess.Popen is process_class and _COUNT_POPEN_TYPE is process_class
            and all(getattr(process_class,name) is method and method.__code__ is code
                for name,method,code in process_methods)
            and _digest(COUNT_PRODUCTION_MAIN_POLICY_SHA256)
            and hash_payload(count_production_main_policy())==COUNT_PRODUCTION_MAIN_POLICY_SHA256,"main_unregistered")
        p.count_production_registered()
    check=registration;check_code=registration.__code__
    return registration,bodies

def main(argv=None):
    arguments=sys.argv[1:] if argv is None else argv
    if arguments and type(arguments[0]) is str and arguments[0].startswith("count-production-source-"):
        return _source_main(arguments)
    if arguments and type(arguments[0]) is str and arguments[0].startswith("count-production-"):
        return _count_main(arguments)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("role", choices=("root-export", "coordinate", "load"))
    parser.add_argument("--head", required=True); parser.add_argument("--remote", required=True)
    parser.add_argument("--operation")
    parser.add_argument("--profile", choices=("current-main-v2",))
    args = parser.parse_args(argv)
    profile = p.LOCAL_MAIN_V1 if args.profile is None else p.LOCAL_MAIN_CURRENT_V2
    try:
        if args.role == "root-export":
            _selected(root_export, args.head, args.remote, args.operation, profile=profile)
        elif args.role == "coordinate":
            print(canonical_json(_selected(coordinate_registered, args.head, args.remote, args.operation, profile=profile).public_summary()))
        else:
            with _selected(load_registered, args.head, args.remote, profile=profile) as receipt: print(canonical_json(receipt.public_summary()))
    except BaseException as error:
        _wire(_tag({"schema": _schema("si-native-main-process-refusal-v1", profile), "status": "refused", "role": args.role,
            "failure": failure_summary(error), "authority": authority()}, profile))
        return 2
    return 0


_PUMP_WAIT_CODE = next(item for item in _Pump.finish.__code__.co_consts if isinstance(item, CodeType) and item.co_name == "action")
_COORDINATE_CODE, _LOAD_CODE = coordinate_registered.__code__, load_registered.__wrapped__.__code__
_COUNT_FINISH_ACTION_CODE=next(item for item in _CountOwnedChild.finish.__code__.co_consts if isinstance(item,CodeType) and item.co_name=="action")
_COUNT_ROLE_FINISH_CODE=next(item for item in _CountRoleLines.finish.__code__.co_consts if isinstance(item,CodeType) and item.co_name=="action")
_COUNT_SOURCE_SPAWN_CODE=_source_spawn.__code__
_count_channel_access=_count_channel_issuer()
_source_actual_guard=_source_actual_guard_factory()
count_production_source_main_registered,_COUNT_SOURCE_BODY_CODES=_install_source_main_entries()
count_production_main_registered,_COUNT_BODY_CODES=_install_count_production_entry_checks()


if __name__ == "__main__":
    raise SystemExit(main())
