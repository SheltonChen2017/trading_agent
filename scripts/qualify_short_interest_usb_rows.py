"""One finite original-byte FirstRate row inventory, for local offline use only.

The default CLI owns one fixed Python worker and prints only a safe hash
projection. The worker's private packet is captured in RAM, never printed by
the coordinator. No old observation, claim, namespace or custody seal is adopted.
"""
from __future__ import annotations

import builtins
import csv
import dataclasses
import datetime
import decimal
import fractions
import hashlib
import io
import json
import math
import os
from pathlib import Path
import re
import stat
import struct
import subprocess
import sys
import time
from types import FrameType, FunctionType, ModuleType
import weakref
import zlib

ROOT = Path('/Users/sheltonchen/Documents/Codex/2026-09-03/f/trading_agent__short_interest')
USB = Path('/Volumes/SANDISK/firstrate')
BRANCH = 'codex/strategy-short-interest'
REF = 'refs/heads/' + BRANCH
READER = 'scripts/inspect_short_interest_usb_archive.py'
INSPECTION = 'research/short_interest_etf/firstrate_short_interest_inspection.py'
MODEL = 'research/short_interest_etf/firstrate_short_interest_rows.py'
DRIVER = 'scripts/qualify_short_interest_usb_rows.py'
CODE_FILES = ('data/__init__.py', 'data/hashing.py', INSPECTION, READER, MODEL, DRIVER)
INPUTS = (
    ('full', 'fundamentals/Short_Interest/Full_Dataset.zip', 34319601,
     '08f019c20384bde811b10d1674dc5067cfded4e4c0097fc8c383649c528429c8'),
    ('year', 'fundamentals/Short_Interest/2026_data_only.zip', 9660009,
     '3a8a07dec5c91f4e54cda396d9b1483895769d6ecac1a8d1a15a64e873fa191a'),
    ('manifest', 'manifest.json', 327907,
     'c681af584244d38e3f9dea2ff765cc2c991cb383107a3e542115a4338ee4cdf8'),
    ('readme', 'fundamentals/Short_Interest/Read_Me_Documentation.txt', 1051,
     'bbcddf477ba3ffacb4b0116e9d3f6c2c2a864576ae748abc8daa825602a16ecf'),
)
PYTHON = '/opt/homebrew/Cellar/python@3.13/3.13.15/Frameworks/Python.framework/Versions/3.13/bin/python3.13'
PYTHON_BYTES = 34640
PYTHON_SHA256 = 'fdae91cd6e017f2053cd4e10457b6130e545597b12512ee4180c433ab9ba7dab'
MAX_SECONDS, CONTROLLER_SECONDS, MAX_CODE, MAX_PACKET = 3600, 3630, 1024 ** 2, 65536
SCHEMA = 'si-usb-original-row-observation-v1'
MODEL_SCHEMA = 'si-firstrate-private-row-inventory-v1'
MODEL_POLICY_SHA256 = '59abb633398008b68033542843b41bc7a285a385563ead4029a2c7cf86ef19a7'
PROTOCOL_SHA256 = '32f0f2a2101720df913057030f7c3d26adad69c3d66500e99d0b711f5359ada6'
_ALIASES = tuple('_si_usb_rows_' + x for x in ('data', 'hashing', 'inspection', 'reader', 'model'))
_STDLIB = frozenset(('__future__', 'collections', 'collections.abc', 'typing', 'hashlib',
    'json', 'math', 'csv', 'dataclasses', 'datetime', 'decimal', 'fractions', 'io',
    're', 'struct', 'zlib', 'sys', 'weakref', 'contextlib', 'os', 'pathlib', 'stat',
    'subprocess', 'time', 'types'))
_CODES = frozenset('arguments registration root lane Git code runtime namespace imports input clock latched model packet worker exit stderr EOF timeout cleanup factory spent denied'.split())
_PHASE = 'bootstrap'
_ISSUED = {}
_FAILURE_CAPTURE = [None]
_WORKER_FAILURE = [None]


class UsbRowsRefusal(ValueError):
    pass


def require(value, code):
    if not value:
        raise UsbRowsRefusal(code)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False).encode()


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def authority():
    return {'owner_local_offline_only': True, 'row_inventory_only': True,
        'vendor_rights_verified': False, 'source_admitted': False,
        'protected_source_custody_verified': False, 'native_identity_admitted': False,
        'share_class_admitted': False, 'denominator_admitted': False,
        'actual_input_admitted': False, 'ready_for_backtest': False,
        'point_in_time_data': False, 'outcome_access_authorized': False,
        'qc_authorized': False, 'QC_or_Safari': False, 'trading_authority': False,
        'provider_HTTP': 0, 'credential_reads': 0, 'new_claims': 0,
        'new_STARTs': 0, 'new_charged_bytes': 0, 'outcome_looks': 0, 'qc_attempts': 0}


def policy():
    return {'schema': SCHEMA + '-policy', 'authority_id': 'SI-AUTH-20261107-01',
        'decision_id': 'SI-DEC-20261107-01', 'root': str(ROOT), 'usb': str(USB),
        'branch': BRANCH, 'code_files': list(CODE_FILES), 'inputs': [list(x) for x in INPUTS],
        'worker_seconds': MAX_SECONDS, 'controller_seconds': CONTROLLER_SECONDS,
        'maximum_code_bytes': MAX_CODE, 'maximum_private_packet_bytes': MAX_PACKET,
        'row_model': [MODEL_SCHEMA, MODEL_POLICY_SHA256],
        'graph_checks': 'before_fixed_1024_row_batches_and_after_exhaustion_no_input_authority',
        'python': [PYTHON, PYTHON_BYTES, PYTHON_SHA256],
        'attempt': 'one_original_owned_process_no_retry_no_persistence_no_old_namespace',
        'worker_shutdown': 'fresh_owned_session_live_original_leader_group_only_never_signal_after_observed_exit_unknown_descendants_refuse',
        'code': 'committed_original_file10_verified_RAM_initial_and_terminal_finite_windows',
        'sources': 'four_original_RO_full10_and_bytes_held_through_iteration_terminal_code_then_original_close_and_postclose_comparisons',
        'terminal': 'last_matching_Git_then_code_bytes_then_original_source_checks_then_cleanup_clock_serialization',
        'temporal': 'settlement_not_publication_or_historical_availability;latest_revised_source_only',
        'authority': authority()}


def _registered():
    require(digest(canonical(policy())) == PROTOCOL_SHA256 and len(CODE_FILES) == len(set(CODE_FILES)) == 6,
        'registration')


def _once_factory():
    spent = [False]
    def once():
        require(not spent[0], 'spent')
        spent[0] = True
    return once


_consume_once = _once_factory()


class _Clock:
    def __init__(self, maximum):
        self.maximum = maximum * 10 ** 9
        self.begin = self.last = time.monotonic_ns()
        self.failed = False
        require(type(self.begin) is int and self.begin >= 0, 'clock')
    def check(self):
        require(not self.failed, 'latched')
        now = time.monotonic_ns()
        if not (type(now) is int and self.last <= now and 0 <= now - self.begin <= self.maximum):
            self.failed = True
            raise UsbRowsRefusal('clock')
        self.last = now
        return (self.maximum - (now - self.begin)) / 10 ** 9


def _environment():
    return {'PATH': '/usr/bin:/bin', 'GIT_OPTIONAL_LOCKS': '0',
        'GIT_TERMINAL_PROMPT': '0', 'GIT_CONFIG_NOSYSTEM': '1', 'PYTHONDONTWRITEBYTECODE': '1'}


def _git_command(arguments, head):
    permitted = (('rev-parse', '--show-toplevel'), ('branch', '--show-current'),
        ('rev-parse', 'HEAD'), ('status', '--porcelain=v1', '-z', '--untracked-files=all'),
        ('rev-parse', 'refs/remotes/origin/' + BRANCH),
        ('ls-remote', '--exit-code', '--refs', 'origin', REF))
    args = tuple(arguments)
    require(args in permitted or len(args) == 2 and args[0] == 'show'
        and args[1] in tuple(head + ':' + name for name in CODE_FILES), 'Git')
    return ['/usr/bin/git', '-c', 'credential.helper=', '-c', 'core.fsmonitor=false',
        '-c', 'core.hooksPath=/dev/null', *args]


_SPAWN = [None]
_OWNED_CHILD = [None]
_TERMINATION_UNKNOWN = [False]


def _git(clock, head, *arguments):
    clock.check(); command = _git_command(arguments, head)
    environment = _environment(); _SPAWN[0] = (command, str(ROOT), environment, sys._getframe(), 'git')
    try:
        result = subprocess.run(command, cwd=ROOT, env=environment, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, check=False, timeout=max(.001, min(20, clock.check())))
    except subprocess.TimeoutExpired:
        _TERMINATION_UNKNOWN[0] = True
        raise UsbRowsRefusal('Git') from None
    except OSError:
        raise UsbRowsRefusal('Git') from None
    finally:
        _SPAWN[0] = None
        clock.check()
    require(type(result.returncode) is int and result.returncode == 0 and type(result.stdout) is bytes
        and len(result.stdout) <= 16 * MAX_CODE, 'Git')
    return result.stdout


def _guard(clock, head, remote):
    require(type(head) is str and re.fullmatch('[0-9a-f]{40}', head)
        and type(remote) is str and re.fullmatch('[0-9a-f]{40}', remote), 'arguments')
    require(Path.cwd().resolve() == ROOT and ROOT.resolve() == ROOT, 'root')
    require(_git(clock, head, 'rev-parse', '--show-toplevel').decode().strip() == str(ROOT)
        and _git(clock, head, 'branch', '--show-current').decode().strip() == BRANCH
        and _git(clock, head, 'rev-parse', 'HEAD').decode().strip() == head
        and _git(clock, head, 'status', '--porcelain=v1', '-z', '--untracked-files=all') == b''
        and _git(clock, head, 'rev-parse', 'refs/remotes/origin/' + BRANCH).decode().strip() == remote
        and _git(clock, head, 'ls-remote', '--exit-code', '--refs', 'origin', REF).decode().split() == [remote, REF], 'lane')


def _stamp(s):
    return (s.st_dev, s.st_ino, s.st_uid, s.st_gid, s.st_mode, s.st_nlink,
        s.st_size, s.st_mtime_ns, s.st_ctime_ns, getattr(s, 'st_flags', 0))


def _bootstrap(clock, head, remote, own_sha):
    _registered(); _guard(clock, head, remote)
    require(type(own_sha) is str and re.fullmatch('[0-9a-f]{64}', own_sha), 'arguments')
    bodies, pins = {}, {}
    for name in CODE_FILES:
        clock.check(); path = ROOT / name
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        try:
            info = os.fstat(fd); pin = _stamp(info)
            require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1
                and info.st_uid == os.getuid() and not info.st_mode & 0o022
                and 0 <= info.st_size <= MAX_CODE, 'code')
            body = os.read(fd, MAX_CODE + 1)
            require(len(body) == info.st_size and _stamp(os.fstat(fd)) == _stamp(path.lstat()) == pin
                and body == _git(clock, head, 'show', head + ':' + name), 'code')
            require(_stamp(os.fstat(fd)) == _stamp(path.lstat()) == pin, 'code')
            bodies[name], pins[name] = body, pin
        finally:
            os.close(fd)
    require(digest(bodies[DRIVER]) == own_sha, 'code')
    expected = ModuleType('_si_usb_rows_expected_bootstrap')
    exec(compile(bodies[DRIVER], str(ROOT / DRIVER), 'exec'), expected.__dict__)
    for name, value in expected.__dict__.items():
        if type(value) is FunctionType and value.__module__ == expected.__name__:
            actual = globals().get(name)
            require(type(actual) is FunctionType and actual.__code__ == value.__code__, 'runtime')
        elif type(value) is type and value.__module__ == expected.__name__:
            actual = globals().get(name); require(type(actual) is type, 'runtime')
            for key, method in value.__dict__.items():
                if type(method) is FunctionType:
                    require(type(actual.__dict__.get(key)) is FunctionType
                        and actual.__dict__[key].__code__ == method.__code__, 'runtime')
    for name in ('ROOT', 'USB', 'BRANCH', 'REF', 'READER', 'INSPECTION', 'MODEL', 'DRIVER',
            'CODE_FILES', 'INPUTS', 'PYTHON', 'PYTHON_BYTES', 'PYTHON_SHA256',
            'MAX_SECONDS', 'CONTROLLER_SECONDS', 'MAX_CODE', 'MAX_PACKET', 'PROTOCOL_SHA256',
            'MODEL_SCHEMA', 'MODEL_POLICY_SHA256'):
        require(globals()[name] == expected.__dict__[name], 'runtime')
    return bodies, pins


def _shape(module, mutable=()):
    rows = []
    for name, value in module.__dict__.items():
        if name.startswith('__'): continue
        if type(value) is FunctionType and value.__module__ == module.__name__:
            rows.append((name, 'function', value, value.__code__))
        elif type(value) is type and value.__module__ == module.__name__:
            methods = tuple((key, method, method.__code__) for key, method in value.__dict__.items() if type(method) is FunctionType)
            rows.append((name, 'class', value, methods))
        elif name in mutable:
            rows.append((name, 'mutable', value, None))
        elif type(value) in (dict, list, tuple, set, frozenset):
            rows.append((name, 'constant', value, repr(value)))
        else:
            rows.append((name, 'identity', value, None))
    return tuple(rows)


def _check_shape(module, rows):
    for name, kind, value, detail in rows:
        require(module.__dict__.get(name) is value, 'runtime')
        if kind == 'function': require(value.__code__ is detail, 'runtime')
        elif kind == 'class':
            for key, function, code in detail:
                require(value.__dict__.get(key) is function and function.__code__ is code, 'runtime')
        elif kind == 'constant': require(repr(value) == detail, 'runtime')


class _Graph:
    def __init__(self, bodies):
        require(all(name not in sys.modules for name in _ALIASES), 'namespace')
        self.modules, self.shapes, self.failed = [], [], False
        table = {}; original_import = builtins.__import__
        research = ModuleType('_si_usb_rows_research'); research.short_interest_etf = ModuleType('_si_usb_rows_etf')
        def fixed_import(name, globals=None, locals=None, fromlist=(), level=0):
            require(level == 0, 'imports')
            if name == 'data.hashing': return table[name] if fromlist else table['data']
            if name == 'research.short_interest_etf.firstrate_short_interest_inspection': return research
            require(name in _STDLIB, 'imports')
            return original_import(name, globals, locals, fromlist, level)
        self.importer, self.importer_code = fixed_import, fixed_import.__code__
        try:
            paths = CODE_FILES[:2] + (INSPECTION, READER, MODEL)
            for alias, path in zip(_ALIASES, paths):
                module = ModuleType(alias); module.__file__ = str(ROOT / path)
                module.__dict__['__builtins__'] = {**vars(builtins), '__import__': fixed_import}
                self.modules.append((alias, module)); sys.modules[alias] = module
                if path == CODE_FILES[0]: table['data'] = module
                if path == CODE_FILES[1]: table['data.hashing'] = module; table['data'].hashing = module
                if path == INSPECTION: research.short_interest_etf.firstrate_short_interest_inspection = module
                exec(compile(bodies[path], module.__file__, 'exec'), module.__dict__)
            self.inspection, self.reader, self.model = (self.modules[i][1] for i in (2, 3, 4))
            require(self.reader.INPUTS == INPUTS and self.reader.ROOT == ROOT and self.reader.USB == USB, 'runtime')
            require(self.model.SCHEMA == MODEL_SCHEMA
                and digest(canonical(self.model.row_inventory_policy())) == MODEL_POLICY_SHA256, 'model')
            mutable = ((), (), ('_ISSUED',), ('_STAMP_FAILURES', '_READ_ORIGINS'),
                ('_INVENTORIES', '_ROWS', '_COMPLETIONS', '_FAILED', '_STARTED'))
            self.shapes = [(module, _shape(module, names)) for (unused, module), names in zip(self.modules, mutable)]
            self.failure_sources = (self.reader.UsbInspectionRefusal, self.reader._CODES,
                self.reader.comparison_diagnostic, self.reader.comparison_diagnostic.__code__,
                self.model.FirstRateRowsRefusal, self.model._CODES,
                self.model.failure_summary, self.model.failure_summary.__code__)
        except BaseException:
            self.close(); raise
    def check(self):
        require(not self.failed and self.importer.__code__ is self.importer_code, 'latched')
        try:
            for alias, module in self.modules: require(sys.modules.get(alias) is module, 'namespace')
            for module, rows in self.shapes: _check_shape(module, rows)
        except BaseException:
            self.failed = True; raise
    def close(self):
        first = None
        for alias, module in reversed(self.modules):
            if sys.modules.get(alias) is module: del sys.modules[alias]
            elif first is None: first = UsbRowsRefusal('namespace')
        self.failed = True
        if first is not None: raise first


def _install_audit(graph, clock, head, remote, driver_sha):
    state = {'failed': False, 'denials': 0}
    read_code = graph.reader._Read.__init__.__code__
    popen_code = subprocess.Popen.__init__.__code__
    send_code = subprocess.Popen.send_signal.__code__
    allowed = {str(ROOT / name) for name in CODE_FILES} | {str(USB / row[1]) for row in INPUTS} | {PYTHON}
    def deny():
        state['failed'] = True; state['denials'] += 1
        raise UsbRowsRefusal('denied')
    def hook(event, args):
        if event.startswith('socket.') or event in ('os.system', 'os.posix_spawn', 'os.spawn',
                'os.exec', 'os.fork', 'os.forkpty', 'pty.spawn', 'os.startfile', 'ctypes.dlopen',
                'os.chmod', 'os.chown', 'os.chflags', 'os.utime', 'os.truncate', 'os.remove',
                'os.rename', 'os.mkdir', 'os.rmdir', 'os.link', 'os.symlink',
                'os.setxattr', 'os.removexattr'):
            deny()
        if event == 'subprocess.Popen':
            expected = _SPAWN[0]
            valid = (type(expected) is tuple and len(expected) == 5 and len(args) == 4
                and type(args[1]) in (list, tuple) and list(args[1]) == expected[0]
                and args[0] == expected[0][0]
                and ((args[2] is ROOT and str(ROOT) == expected[1])
                    or type(args[2]) is str and args[2] == expected[1])
                and args[3] == expected[2])
            if valid:
                frame = expected[3]
                valid = (frame.f_globals is globals() and frame.f_locals.get('command') is expected[0]
                    and frame.f_locals.get('environment') is expected[2]
                    and frame.f_locals.get('clock') is clock and frame.f_locals.get('head') == head)
                if expected[4] == 'git':
                    valid = valid and frame.f_code is _GIT_CODE and expected[0] == _git_command(frame.f_locals['arguments'], head)
                else:
                    valid = (valid and expected[4] == 'worker' and frame.f_code is _COORDINATE_CODE
                        and frame.f_locals.get('remote') == remote and frame.f_locals.get('driver_sha256') == driver_sha
                        and expected[0] == [PYTHON, '-I', '-S', '-B', str(ROOT / DRIVER), '--worker', head, remote, driver_sha])
            if not valid: deny()
        if event in ('os.kill', 'os.killpg'):
            # subprocess.run enforces its timeout by killing its own child. If
            # that kill is refused it waits without limit, so the Git and
            # whole-operation deadlines stop holding.
            ticket, sender = _SPAWN[0], sys._getframe(1)
            if (event == 'os.kill' and type(ticket) is tuple and ticket[4] == 'git' and sender.f_code is send_code):
                timed = sender.f_locals.get('self')
                if (type(timed) is subprocess.Popen and timed.args is ticket[0] and timed.returncode is None
                        and args == (timed.pid, 9)): return
            owned = _OWNED_CHILD[0]
            valid = type(owned) is tuple and len(owned) == 2
            if valid:
                child, frame = owned
                valid = (frame.f_code is _COORDINATE_CODE and frame.f_globals is globals()
                    and frame.f_locals.get('process') is child and child.returncode is None
                    and event == 'os.killpg' and len(args) == 2
                    and type(args[0]) is int and args == (child.pid, 9))
            if not valid: deny()
        if event == 'open':
            path, mode, flags = args
            if type(flags) is not int or flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND): deny()
            frame = sys._getframe(1)
            while frame is not None:
                if frame.f_code is read_code and frame.f_globals is graph.reader.__dict__:
                    item = frame.f_locals.get('self')
                    if type(item) is graph.reader._Read and str(item.path) in allowed and item.clock is clock: return
                if type(path) is int and frame.f_code is popen_code and _SPAWN[0] is not None: return
                frame = frame.f_back
            deny()
    sys.addaudithook(hook)
    return state


def _audit_state(state):
    require(state == {'failed': False, 'denials': 0}, 'denied')


class _OwnedReads:
    """Own each original close attempt once; never make the old reader idempotent."""
    def __init__(self):
        self.rows = []
        self.failed = False
    def add(self, item):
        require(not self.failed, 'latched')
        self.rows.append([item, False])
        return item
    def items(self):
        return tuple(row[0] for row in self.rows)
    def close(self, primary=None):
        first = None
        for row in reversed(self.rows):
            if row[1]: continue
            row[1] = True  # An uncertain close is spent, never retried.
            try: row[0].close()
            except BaseException as error:
                self.failed = True
                if first is None: first = error
        if first is not None and primary is None: raise first
    def after_close(self):
        require(not self.failed and all(row[1] for row in self.rows), 'cleanup')
        try:
            for row in self.rows: row[0].after_close()
        except BaseException:
            self.failed = True; raise


def _code_window(graph, clock, bodies, initial):
    owned = _OwnedReads(); primary = None
    try:
        for ordinal, name in enumerate(CODE_FILES, 1):
            item = graph.reader._Read(ROOT / name, MAX_CODE, clock, minimum=0, component=('code', ordinal))
            owned.add(item)
            require(item.raw == bodies[name] and item.original == initial[name], 'code')
        graph.check()
        for item in owned.items(): item.audit()
    except BaseException as error:
        primary = error; raise
    finally:
        owned.close(primary)
    owned.after_close()
    graph.check(); clock.check()


def _close_sources(items):
    first = None
    for item in reversed(items):
        try: item.close()
        except BaseException as error:
            if first is None: first = error
    if first is not None: raise first


class ClosedUsbRowObservation:
    __slots__ = ('_anchor', '_failed')
    def __init__(self): raise UsbRowsRefusal('factory')
    def _record(self):
        try:
            row = _ISSUED.get(id(self))
            require(not self._failed and type(row) is tuple and len(row) == 8
                and row[0] is self and self._anchor is row and type(row[1]) is bytes
                and digest(row[1]) == row[2] and type(row[3]) is bytes
                and digest(row[3]) == row[4], 'factory')
            caller, issuer = row[6:]
            require(type(issuer) is FrameType
                and issuer.f_locals.get('row') is row and issuer.f_locals.get('value') is self
                and issuer.f_locals.get('clock') is row[5]
                and issuer.f_locals.get('caller') is caller
                and type(caller) is FrameType, 'factory')
            _ISSUER_GUARD(caller, issuer.f_locals.get('packet'), row[5], issuer)
            row[5].check()
            return row
        except BaseException:
            self._failed = True; raise
    def private_packet(self): return self._record()[1]
    def public_summary(self): return json.loads(self._record()[3])
    def require_actual_input(self): raise UsbRowsRefusal('input')


def _issue(packet, clock):
    caller = sys._getframe(1)
    _ISSUER_GUARD(caller, packet, clock)
    raw = canonical(packet); require(len(raw) <= MAX_PACKET, 'packet')
    summary = {'schema': SCHEMA + '-public', 'status': 'closed_offline_original_row_inventory_only',
        'runtime_head': packet['runtime_head'], 'matching_remote': packet['matching_remote'],
        'protocol_sha256': PROTOCOL_SHA256, 'private_packet_sha256': digest(raw),
        'private_inventory_sha256': packet['private_inventory_sha256'],
        'code_mapping_sha256': packet['code_mapping_sha256'], 'authority': authority()}
    public = canonical(summary); clock.check()
    value = object.__new__(ClosedUsbRowObservation); value._failed = False
    row = value, raw, digest(raw), public, digest(public), clock, caller, sys._getframe()
    value._anchor = row; _ISSUED[id(value)] = row
    return value


def run_registered(head, remote, driver_sha256):
    """Worker API: all row data stay private; only a closed source-only packet leaves."""
    global _PHASE
    _consume_once(); clock = _Clock(MAX_SECONDS); graph = None; sources = _OwnedReads()
    primary = None
    try:
        _PHASE = 'bootstrap'; bodies, initial = _bootstrap(clock, head, remote, driver_sha256)
        graph = _Graph(bodies); _code_window(graph, clock, bodies, initial)
        audit = _install_audit(graph, clock, head, remote, driver_sha256); blobs = {}
        _PHASE = 'source'
        for role, name, size, sha in INPUTS:
            item = graph.reader._Read(USB / name, size, clock, component=(role, None)); sources.add(item)
            require(len(item.raw) == size and item.digest == sha, 'input'); blobs[role] = item.raw
        _PHASE = 'model'; graph.check()
        inventory = graph.model.build_registered_row_inventory(**blobs)
        iterator = inventory.iter_private_rows()
        try:
            for number, row in enumerate(iterator):
                clock.check()
                if number % 1024 == 0: graph.check()
                require(type(row) is graph.model.FirstRatePrivateRow, 'model')
                row.canonical_bytes()  # Private validation; never printed or persisted.
        finally: iterator.close()
        private = inventory.private_summary(); inventory_sha = inventory.sha256
        require(digest(canonical(private)) == inventory_sha, 'model'); _inventory_packet(private)
        _PHASE = 'terminal'; _guard(clock, head, remote)
        _code_window(graph, clock, bodies, initial)
        for item in sources.items(): item.audit()
        sources.close()
        sources.after_close()
        # Last Git operation precedes the last code and original-source checks.
        _guard(clock, head, remote); _code_window(graph, clock, bodies, initial)
        sources.after_close()
        _audit_state(audit); graph.check()
        packet = {'schema': SCHEMA + '-private', 'status': 'closed_offline_original_row_inventory_only',
            'runtime_head': head, 'matching_remote': remote, 'protocol_sha256': PROTOCOL_SHA256,
            'code_mapping_sha256': digest(canonical({name: digest(body) for name, body in bodies.items()})),
            'private_inventory': private, 'private_inventory_sha256': inventory_sha,
            'source_original10_sha256': digest(canonical([list(item.original) for item in sources.items()])),
            'all_original_source_contexts_closed': True, 'all_code_windows_closed': True,
            'authority': authority()}
        _PHASE = 'cleanup'; graph.close(); graph = None; _audit_state(audit); clock.check()
    except BaseException as error:
        primary = error; _capture_failure(error, graph); raise
    finally:
        try: sources.close(primary)
        except BaseException:
            if primary is None: raise
        if graph is not None:
            try: graph.close()
            except BaseException:
                if primary is None: raise
    return _issue(packet, clock)


def _inventory_authority():
    return {'row_inventory_only': True, 'owner_local_only': True,
        'vendor_terms_verified': False, 'upstream_authentication_verified': False,
        'source_admitted': False, 'custody_qualified': False, 'point_in_time_data': False,
        'historical_availability_verified': False, 'native_identity_admitted': False,
        'share_class_admitted': False, 'denominator_admitted': False,
        'actual_input_execution_admitted': False, 'ready_for_backtesting': False,
        'outcome_access_authorized': False, 'qc_authorized': False, 'trading_authority': False,
        'new_source_requests': 0, 'credential_reads': 0, 'new_claims': 0, 'new_STARTs': 0,
        'new_charged_bytes': 0, 'outcome_looks': 0, 'allocated_alpha': 0, 'qc_attempts': 0}


def _inventory_packet(value):
    require(type(value) is dict and set(value) == {'schema', 'policy_sha256', 'inspection_sha256',
        'role_summaries', 'primary_population_role', 'year_rows_add_to_population',
        'all_lexical_rows_visited', 'source_custody_observed_by_this_pure_model', 'authority',
        'row_inventory_sha256', 'pair_consistency'}, 'packet')
    require(value['schema'] == MODEL_SCHEMA and value['policy_sha256'] == MODEL_POLICY_SHA256
        and value['primary_population_role'] == 'full' and value['year_rows_add_to_population'] is False
        and value['source_custody_observed_by_this_pure_model'] is False
        and canonical(value['authority']) == canonical(_inventory_authority()), 'packet')
    require(type(value['role_summaries']) is dict and set(value['role_summaries']) == {'full', 'year'}, 'packet')
    pair = value['pair_consistency']
    require(type(pair) is dict and set(pair) == {'paired_member_mismatches', 'year_is_exact_full_2026_token_multiset_subset'}
        and type(pair['paired_member_mismatches']) is int and 0 <= pair['paired_member_mismatches'] <= 100000
        and type(pair['year_is_exact_full_2026_token_multiset_subset']) is bool
        and pair['year_is_exact_full_2026_token_multiset_subset'] is (pair['paired_member_mismatches'] == 0), 'packet')
    total = 0
    reasons = {'row_width', 'field_length', 'settlement_date', 'short_interest_numeric',
        'avg_daily_share_volume_numeric', 'days_to_cover_numeric', 'short_interest_nonintegral',
        'duplicate_settlement_all_peers'}
    for index, role in enumerate(('full', 'year')):
        item = value['role_summaries'][role]
        require(type(item) is dict and set(item) == {'archive_sha256', 'member_count', 'rows',
            'structurally_clear_rows', 'quarantined_rows', 'empty_members', 'row_reason_counts',
            'origin_disposition_sha256', 'contribution_role'}, 'packet')
        require(item['archive_sha256'] == INPUTS[index][3]
            and item['contribution_role'] == ('primary_full' if role == 'full' else 'comparison_year_only'), 'packet')
        for key in ('member_count', 'rows', 'structurally_clear_rows', 'quarantined_rows', 'empty_members'):
            require(type(item[key]) is int and 0 <= item[key] <= 3000000, 'packet')
        require(1 <= item['member_count'] <= 50000 and item['empty_members'] <= item['member_count']
            and item['structurally_clear_rows'] + item['quarantined_rows'] == item['rows'], 'packet')
        require(type(item['row_reason_counts']) is dict and set(item['row_reason_counts']) <= reasons
            and all(type(x) is int and 0 < x <= item['quarantined_rows'] for x in item['row_reason_counts'].values()), 'packet')
        require(type(item['origin_disposition_sha256']) is str
            and re.fullmatch('[0-9a-f]{64}', item['origin_disposition_sha256']), 'packet')
        total += item['rows']
    require(type(value['all_lexical_rows_visited']) is int and value['all_lexical_rows_visited'] == total
        and digest(canonical({key: item for key, item in value.items() if key != 'row_inventory_sha256'})) == value['row_inventory_sha256']
        and type(value['inspection_sha256']) is str and re.fullmatch('[0-9a-f]{64}', value['inspection_sha256']), 'packet')


def _packet(raw, head, remote):
    require(type(raw) is bytes and 0 < len(raw) <= MAX_PACKET, 'packet')
    def pairs(rows):
        value = {}
        for key, item in rows:
            require(key not in value, 'packet'); value[key] = item
        return value
    try: value = json.loads(raw, object_pairs_hook=pairs, parse_constant=lambda unused: require(False, 'packet'))
    except (UnicodeError, ValueError, TypeError): raise UsbRowsRefusal('packet') from None
    require(type(value) is dict and canonical(value) == raw and set(value) == {
        'schema', 'status', 'runtime_head', 'matching_remote', 'protocol_sha256', 'code_mapping_sha256',
        'private_inventory', 'private_inventory_sha256', 'source_original10_sha256',
        'all_original_source_contexts_closed', 'all_code_windows_closed', 'authority'}, 'packet')
    require(value['schema'] == SCHEMA + '-private' and value['status'] == 'closed_offline_original_row_inventory_only'
        and value['runtime_head'] == head and value['matching_remote'] == remote
        and value['protocol_sha256'] == PROTOCOL_SHA256 and canonical(value['authority']) == canonical(authority())
        and value['all_original_source_contexts_closed'] is True and value['all_code_windows_closed'] is True
        and digest(canonical(value['private_inventory'])) == value['private_inventory_sha256'], 'packet')
    _inventory_packet(value['private_inventory'])
    for key in ('code_mapping_sha256', 'private_inventory_sha256', 'source_original10_sha256'):
        require(type(value[key]) is str and re.fullmatch('[0-9a-f]{64}', value[key]), 'packet')
    return value


def coordinate_registered(head, remote, driver_sha256):
    """Own exactly one fixed worker; actual communicate proves wait plus both EOF."""
    global _PHASE
    _consume_once(); clock = _Clock(CONTROLLER_SECONDS); graph = None; process = None; primary = None
    try:
        _PHASE = 'bootstrap'; bodies, initial = _bootstrap(clock, head, remote, driver_sha256)
        graph = _Graph(bodies); _code_window(graph, clock, bodies, initial)
        runtime_owned = _OwnedReads()
        runtime = runtime_owned.add(graph.reader._Read(Path(PYTHON), PYTHON_BYTES, clock))
        try:
            require(len(runtime.raw) == PYTHON_BYTES and runtime.digest == PYTHON_SHA256, 'runtime')
            audit = _install_audit(graph, clock, head, remote, driver_sha256)
            command = [PYTHON, '-I', '-S', '-B', str(ROOT / DRIVER), '--worker', head, remote, driver_sha256]
            environment = _environment(); _SPAWN[0] = (command, str(ROOT), environment, sys._getframe(), 'worker')
            _PHASE = 'worker'
            try: process = subprocess.Popen(command, cwd=ROOT, env=environment, stdout=subprocess.PIPE,
                stderr=subprocess.PIPE, start_new_session=True)
            finally: _SPAWN[0] = None
            _OWNED_CHILD[0] = process, sys._getframe()
            try: stdout, stderr = process.communicate(timeout=max(.001, clock.check()))
            except subprocess.TimeoutExpired:
                _kill_original_worker_group(process)
                try: process.communicate(timeout=5)
                except BaseException:
                    _TERMINATION_UNKNOWN[0] = True
                raise UsbRowsRefusal('timeout') from None
            if type(process.returncode) is int and process.returncode == 2 and stderr == b'':
                _WORKER_FAILURE[0] = _safe_worker_refusal(stdout, graph)
            require(type(process.returncode) is int and process.returncode == 0, 'exit')
            require(type(stderr) is bytes and stderr == b'', 'stderr')
            require(process.stdout.closed and process.stderr.closed, 'EOF')
            packet = _packet(stdout, head, remote)
            expected_map = digest(canonical({name: digest(body) for name, body in bodies.items()}))
            require(packet['code_mapping_sha256'] == expected_map, 'packet')
            _PHASE = 'terminal'; _guard(clock, head, remote); _code_window(graph, clock, bodies, initial)
            runtime.audit(); runtime_owned.close(); runtime_owned.after_close()
            _audit_state(audit); graph.check(); graph.close(); graph = None; clock.check()
        finally: runtime_owned.close(sys.exc_info()[1])
    except BaseException as error:
        primary = error; _capture_failure(error, graph); raise
    finally:
        if process is not None and process.poll() is None:
            _kill_original_worker_group(process)
            try: process.communicate(timeout=5)
            except BaseException:
                _TERMINATION_UNKNOWN[0] = True
                if primary is None: raise UsbRowsRefusal('cleanup') from None
        if graph is not None:
            try: graph.close()
            except BaseException:
                if primary is None: raise
        _OWNED_CHILD[0] = None
    return _issue(packet, clock)


def _kill_original_worker_group(process):
    owned = _OWNED_CHILD[0]
    require(type(owned) is tuple and len(owned) == 2 and owned[0] is process
        and owned[1].f_code is _COORDINATE_CODE and owned[1].f_globals is globals()
        and owned[1].f_locals.get('process') is process, 'cleanup')
    if process.poll() is not None:
        _TERMINATION_UNKNOWN[0] = True
        return False
    require(type(process.pid) is int and process.pid > 0
        and os.getpgid(process.pid) == process.pid and os.getsid(process.pid) == process.pid, 'cleanup')
    # The original child is still unreaped; its PID cannot be reused here.
    os.killpg(process.pid, 9)
    return True


def _safe_worker_refusal(raw, graph):
    """A failed worker may disclose only its fixed safe diagnostic, never its packet."""
    try:
        require(type(raw) is bytes and 0 < len(raw) <= MAX_PACKET, 'packet')
        value = json.loads(raw)
        require(type(value) is dict and canonical(value) == raw
            and set(value) == {'schema', 'status', 'failure', 'authority'}
            and value['schema'] == SCHEMA + '-refusal' and value['status'] == 'incomplete'
            and canonical(value['authority']) == canonical(authority()), 'packet')
        detail = value['failure']
        require(type(detail) is dict and set(detail) == {'phase', 'family', 'code', 'errno',
            'original_comparison', 'source_authority', 'owner_action_required_if_descendant_closure_unknown', 'worker_failure'}
            and detail['source_authority'] is False and detail['worker_failure'] is None
            and type(detail['owner_action_required_if_descendant_closure_unknown']) is bool
            and detail['phase'] in ('bootstrap', 'source', 'model', 'terminal', 'cleanup', 'worker'), 'packet')
        family = detail['family']; code = detail['code']
        require(type(family) is str and family in ('driver', 'original_reader', 'row_model', 'local_os', 'unknown'), 'packet')
        catalogue = {'driver': _CODES, 'original_reader': graph.reader._CODES,
            'row_model': graph.model._CODES, 'local_os': (), 'unknown': ()}[family]
        require(code is None or type(code) is str and code in catalogue, 'packet')
        require(detail['errno'] is None or type(detail['errno']) is int
            and detail['errno'] in (1, 2, 5, 9, 13, 20, 24, 28, 40), 'packet')
        comparison = detail['original_comparison']
        if comparison is not None:
            require(family == 'original_reader' and type(comparison) is dict and set(comparison) == {
                'schema', 'entered_phase', 'role', 'code_ordinal', 'chain_ordinal', 'relation', 'mismatching_fields'}
                and comparison['schema'] == 'si-usb-original-comparison-diagnostic-v1'
                and comparison['entered_phase'] in graph.reader._PHASES
                and comparison['relation'] in graph.reader._RELATIONS
                and comparison['role'] in ('full', 'year', 'manifest', 'readme', 'code', 'unknown')
                and (comparison['code_ordinal'] is None or type(comparison['code_ordinal']) is int
                    and 1 <= comparison['code_ordinal'] <= 4)
                and type(comparison['chain_ordinal']) is int and 0 <= comparison['chain_ordinal'] <= 128
                and type(comparison['mismatching_fields']) is list and 0 < len(comparison['mismatching_fields']) <= 10
                and len(set(comparison['mismatching_fields'])) == len(comparison['mismatching_fields'])
                and all(type(name) is str and name in graph.reader._STAMP_FIELDS for name in comparison['mismatching_fields']), 'packet')
        return json.loads(canonical(detail))
    except BaseException:
        return None


def _capture_failure(error, graph=None):
    code, family, comparison = None, 'unknown', None
    args = BaseException.args.__get__(error, BaseException)
    if type(error) is UsbRowsRefusal:
        family = 'driver'
        if type(args) is tuple and len(args) == 1 and type(args[0]) is str and args[0] in _CODES: code = args[0]
    if graph is not None and hasattr(graph, 'failure_sources'):
        old_class, old_codes, project, project_code, row_class, row_codes, row_project, row_project_code = graph.failure_sources
        if type(error) is old_class:
            family = 'original_reader'
            if type(args) is tuple and len(args) == 1 and type(args[0]) is str and args[0] in old_codes: code = args[0]
            if project.__code__ is project_code:
                try: comparison = project(error)
                except BaseException: comparison = None
        elif type(error) is row_class:
            family = 'row_model'
            if row_project.__code__ is row_project_code:
                try:
                    detail = row_project(error)
                    if type(detail) is dict and type(detail.get('code')) is str and detail['code'] in row_codes:
                        code = detail['code']
                except BaseException: pass
    number = None
    if isinstance(error, OSError):
        # Bypass a subclass's overridden property; never format the exception.
        number = OSError.errno.__get__(error, type(error))
        if family == 'unknown': family = 'local_os'
    projection = {'phase': _PHASE if type(_PHASE) is str and _PHASE in ('bootstrap', 'source', 'model', 'terminal', 'cleanup', 'worker') else 'bootstrap',
        'family': family, 'code': code,
        'errno': number if type(number) is int and number in (1, 2, 5, 9, 13, 20, 24, 28, 40) else None,
        'original_comparison': comparison, 'source_authority': False, 'worker_failure': _WORKER_FAILURE[0]}
    _FAILURE_CAPTURE[0] = error, canonical(projection)
    return projection


def failure_summary(error):
    original = _FAILURE_CAPTURE[0]
    if type(original) is tuple and len(original) == 2 and original[0] is error:
        result = json.loads(original[1])
    else: result = _capture_failure(error)
    result['owner_action_required_if_descendant_closure_unknown'] = (_TERMINATION_UNKNOWN[0] is not False
        or type(result['worker_failure']) is dict
        and result['worker_failure'].get('owner_action_required_if_descendant_closure_unknown') is True)
    return result


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    try:
        worker = len(args) == 4 and args[0] == '--worker'
        require(worker or len(args) == 3, 'arguments')
        value = run_registered(*args[1:]) if worker else coordinate_registered(*args)
        raw = value.private_packet() if worker else canonical(value.public_summary())
        sys.stdout.buffer.write(raw); sys.stdout.buffer.flush()
        value._record()  # Same original worker/controller deadline includes write and flush.
        return 0
    except BaseException as error:
        sys.stdout.buffer.write(canonical({'schema': SCHEMA + '-refusal', 'status': 'incomplete',
            'failure': failure_summary(error), 'authority': authority()})); sys.stdout.buffer.flush()
        return 2


def _make_issuer_guard(run, coordinate, issue, clock_class):
    namespace = globals()
    run_code, coordinate_code, issue_code = run.__code__, coordinate.__code__, issue.__code__
    clock_check = clock_class.check.__code__
    def verify(caller, packet, clock, issuer=None):
        require(namespace.get('run_registered') is run and run.__code__ is run_code
            and namespace.get('coordinate_registered') is coordinate and coordinate.__code__ is coordinate_code
            and namespace.get('_issue') is issue and issue.__code__ is issue_code
            and namespace.get('_Clock') is clock_class and clock_class.check.__code__ is clock_check
            and type(clock) is clock_class and type(caller) is FrameType
            and caller.f_globals is namespace and caller.f_code in (run_code, coordinate_code)
            and caller.f_locals.get('packet') is packet and caller.f_locals.get('clock') is clock
            and caller.f_locals.get('graph') is None, 'factory')
        if issuer is not None:
            require(type(issuer) is FrameType and issuer.f_globals is namespace and issuer.f_code is issue_code, 'factory')
    return verify


_CLOCK_CHECK_CODE = _Clock.check.__code__
_RUN_CODE, _COORDINATE_CODE, _ISSUE_CODE = run_registered.__code__, coordinate_registered.__code__, _issue.__code__
_GIT_CODE = _git.__code__
_ISSUER_GUARD = _make_issuer_guard(run_registered, coordinate_registered, _issue, _Clock)


if __name__ == '__main__':
    raise SystemExit(main())
