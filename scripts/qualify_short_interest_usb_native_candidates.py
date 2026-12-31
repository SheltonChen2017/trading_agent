"""One original-byte, offline USB/native candidate observation; no input admission.

Repository modules run under their canonical names from held committed bytes.
The existing native readers retain their checks; the unchanged USB reader owns
the four fresh archive inputs. Installed calendar dependencies are disclosed,
not represented as a completely attested binary environment.
"""
from __future__ import annotations

import argparse
import ast
import dis
import errno
import hashlib
import importlib
import json
import math
import os
from pathlib import Path
import re
import selectors
import signal
import stat
import subprocess
import sys
import time
from types import ModuleType, MappingProxyType

ROOT = Path('/Users/sheltonchen/Documents/Codex/2026-09-03/f/trading_agent__short_interest')
USB = Path('/Volumes/SANDISK/firstrate')
BRANCH = 'codex/strategy-short-interest'
REF = 'refs/heads/' + BRANCH
DRIVER = 'scripts/qualify_short_interest_usb_native_candidates.py'
PRIMITIVE = 'scripts/inspect_short_interest_conservative_count_preflight.py'
PYTHON = '/Users/sheltonchen/.venvs/trading_agent-py313/bin/python'
RUNTIME = '/opt/homebrew/Cellar/python@3.13/3.13.15/Frameworks/Python.framework/Versions/3.13/bin/python3.13'
RUNTIME_BYTES, RUNTIME_SHA256 = 34640, 'fdae91cd6e017f2053cd4e10457b6130e545597b12512ee4180c433ab9ba7dab'
MAX_SECONDS, CONTROLLER_SECONDS, CLEANUP_SECONDS = 7200, 7230, 5
MAX_CODE, MAX_PACKET, GRAPH_BATCH = 8 * 1024 ** 2, 65536, 1024
SCHEMA = 'si-usb-native-private-candidates-observation-v5'
PROTOCOL_SHA256 = 'e937788b7a0a0a7d5cd8a860b3fd227eb7bacab23c1502464cba93f3b310ce9e'
CODE_FILES = (
    'data/__init__.py', 'data/exchange_calendar.py', 'data/financial_primitives.py', 'data/hashing.py',
    'ml/__init__.py', 'ml/immutable_io.py', 'research/__init__.py', 'research/short_interest_etf/__init__.py',
    'research/short_interest_etf/availability.py', 'research/short_interest_etf/contracts.py',
    'research/short_interest_etf/finra_source_qualification.py',
    'research/short_interest_etf/firstrate_dated_class_coverage.py',
    'research/short_interest_etf/firstrate_native_candidates.py',
    'research/short_interest_etf/firstrate_short_interest_inspection.py',
    'research/short_interest_etf/firstrate_short_interest_rows.py',
    'research/short_interest_etf/massive_action_supplement.py', 'research/short_interest_etf/massive_class_denominator.py',
    'research/short_interest_etf/native_dated_class_reference.py', 'research/short_interest_etf/native_dated_identity.py',
    'research/short_interest_etf/native_listed_venue_namespace.py', 'research/short_interest_etf/native_population_class_matrix.py',
    'research/short_interest_etf/preregistration.py', 'research/short_interest_etf/sharadar_actual_input_binding.py',
    'research/short_interest_etf/sharadar_companion_qualification.py', 'research/short_interest_etf/sharadar_master_segments.py',
    'research/short_interest_etf/sharadar_native_master_index.py', 'research/short_interest_etf/sharadar_native_observations.py',
    'research/short_interest_etf/sharadar_securities_master.py',
    'scripts/build_short_interest_native_master_offline.py', 'scripts/capture_short_interest_native_identity.py',
    'scripts/capture_short_interest_native_population.py', 'scripts/capture_short_interest_securities_master.py',
    'scripts/continue_short_interest_native_identity.py', 'scripts/finalize_short_interest_master_offline.py',
    'scripts/inspect_short_interest_conservative_count_preflight.py', 'scripts/inspect_short_interest_usb_archive.py',
    'scripts/load_short_interest_native_class_matrix.py', 'scripts/load_short_interest_native_identity_continuation.py',
    'scripts/qualify_finra_short_interest.py', 'scripts/qualify_sharadar_companion.py',
    'scripts/qualify_short_interest_action_supplement.py', 'scripts/qualify_short_interest_usb_native_candidates.py',
    'scripts/qualify_short_interest_usb_rows.py', 'scripts/read_short_interest_native_identity_continuation.py',
    'scripts/short_interest_keychain.py', 'scripts/stream_short_interest_native_identity_continuation.py',
    'scripts/verify_short_interest_native_identity_continuation.py',
)
ORIGINAL_FILES = ('data/hashing.py', 'ml/immutable_io.py', 'research/short_interest_etf/contracts.py',
    'research/short_interest_etf/native_population_class_matrix.py', 'research/short_interest_etf/native_dated_identity.py',
    'research/short_interest_etf/sharadar_securities_master.py', 'research/short_interest_etf/sharadar_master_segments.py',
    'scripts/qualify_finra_short_interest.py', 'scripts/qualify_sharadar_companion.py',
    'scripts/qualify_short_interest_action_supplement.py', 'scripts/short_interest_keychain.py',
    'scripts/capture_short_interest_securities_master.py', 'scripts/finalize_short_interest_master_offline.py',
    'scripts/build_short_interest_native_master_offline.py', 'scripts/capture_short_interest_native_population.py',
    'scripts/load_short_interest_native_class_matrix.py', 'scripts/capture_short_interest_native_identity.py')
HISTORICAL = (
    ('ab169b34f8763af7bd529ba98dbe151b5aa46e6c', ('research/short_interest_etf/sharadar_securities_master.py',
        'research/short_interest_etf/sharadar_master_segments.py', 'scripts/finalize_short_interest_master_offline.py')),
    ('f61a40bf497747cffdda367d2a20c393383c8232', ORIGINAL_FILES),
    ('64f372ea8bfbcc542e87356a5e3e58fe07da1c27', ORIGINAL_FILES + ('data/exchange_calendar.py',
        'scripts/continue_short_interest_native_identity.py')),
)
NATIVE_ROOTS = ('artifacts/short_interest/native_dated_identity', 'artifacts/short_interest/native_identity_continuation',
    'artifacts/short_interest/sharadar_securities_master', 'artifacts/short_interest/native_class_matrix')
_CODES = frozenset('arguments registration root lane Git code imports runtime clock deadline denied source model conservation packet exit stderr EOF timeout cleanup spent'.split())
_STAGES = frozenset('bootstrap imports code_preflight runtime_preflight source native binder terminal native_close source_close code_close coordinator cleanup'.split())
_USED, _OWNED, _UNKNOWN, _PUBLICATION_CLOCK, _WORKER_NEGATIVE = [False], [None], [False], [None], [None]
_ERRNOS = frozenset(getattr(errno, name) for name in ('EACCES', 'EPERM', 'ENOENT', 'EIO', 'EBADF', 'ENOSPC', 'EROFS', 'ELOOP', 'EINTR', 'EMFILE'))
_DENIAL_RULES = frozenset('network process Git_arguments write_open metadata_mutation credential_path read_unregistered native_caller native_callsite native_root native_owner native_binding native_flags native_fd native_stamp native_member native_limit native_selector native_roster native_closed'.split())
_COMPONENTS = frozenset('other_read process network mutation credentials native_relative native_child_directory native_original_directory native_child_member native_child_parent_claim native_original_report'.split())
_DENIAL_FIELDS = frozenset('caller globals code callsite root owner binding flags fd name selector limit members dev ino uid mode'.split())


class CandidateObservationRefusal(ValueError):
    pass


def require(value, code):
    if not value: raise CandidateObservationRefusal(code)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False).encode()


def digest(raw): return hashlib.sha256(raw).hexdigest()


def authority():
    return {'offline_candidate_observation_only': True, 'owner_local_only': True,
        'vendor_label_identity_verified': False, 'source_admitted': False, 'native_identity_admitted': False,
        'share_class_admitted': False, 'denominator_admitted': False, 'actual_input_admitted': False,
        'ready_for_backtest': False, 'point_in_time_data': False, 'QC_or_Safari': False,
        'provider_HTTP': 0, 'credential_reads': 0, 'new_claims': 0, 'new_STARTs': 0,
        'new_charged_bytes': 0, 'outcome_looks': 0, 'allocated_alpha': 0, 'qc_attempts': 0}


def policy():
    return {'schema': SCHEMA, 'root': str(ROOT), 'usb': str(USB), 'branch': BRANCH,
        'code_files': list(CODE_FILES), 'historical_code': [[head, list(paths)] for head, paths in HISTORICAL],
        'runtime': [PYTHON, RUNTIME, RUNTIME_BYTES, RUNTIME_SHA256],
        'invocation_binding': 'original_PYTHON_lstat10_and_resolved_target_no_rebaseline_before_after_dispatch_and_final_closure',
        'installed_dependencies': 'disclosed_versions_paths_not_complete_binary_attestation',
        'maximum_worker_seconds': MAX_SECONDS, 'maximum_controller_seconds': CONTROLLER_SECONDS,
        'maximum_code_bytes': MAX_CODE, 'maximum_packet_bytes': MAX_PACKET, 'graph_batch': GRAPH_BATCH,
        'calibration': 'fabricated10000_positive_rows4714ms_native_factories148ms_not_actual_data_runtime_proof',
        'source': 'fresh_original_four_USB_bytes_genuine_canonical_row_factory_live112_native_dates_original_index',
        'class_reference': 'None_no_authenticated_full_study_dated_class_reader_in_this_profile',
        'dated_class_coverage': 'held_original_candidate_stream_literal_exact_date_distinct_full_and_year_roles_private_no_admission',
        'code': 'held_committed_current_bytes_canonical_imports_original_USB_full10_code_windows',
        'code_window_order': 'validate_all_fixed_commit_blobs_before_first_original_read_compare_bootstrap_stamps_and_bytes_through_postclose',
        'source_closure': 'unchanged_native_context_exits_original_USB_full10_audits_close_postclose',
        'relative_native_reads': 'only_original_ctor_and_read_callsites_original_two_role_owners_directory_FDs_member_rosters_claim_and_limits_no_basename_or_prefix_expansion',
        'Git_stdin_device': 'only_original_stdlib_get_devnull_CALL_chain_active_approved_Git_constructor_DEVNULL_PIPE_PIPE_RDWR_no_general_device_write',
        'scope': 'private_exact_label_date_candidates_full_primary_year_comparison_no_numeric_S1_or_input',
        'attempt': 'one_fixed_owned_worker_actual_wait0_both_EOF_stderr0_no_retry_or_persistent_output',
        'cleanup': 'only_original_still_live_session_group_unknown_descendant_closure_refuses_no_universal_absence_claim',
        'authority': authority()}


def registered():
    require(CODE_FILES == tuple(sorted(set(CODE_FILES))) and len(CODE_FILES) == 47
        and digest(canonical(policy())) == PROTOCOL_SHA256, 'registration')


class _Clock:
    def __init__(self, seconds):
        self.begin = self.previous = time.monotonic(); self.seconds = seconds; self.failed = False
    def check(self):
        now = time.monotonic()
        if self.failed or not (type(now) in (float, int) and math.isfinite(now)
                and 0 <= self.begin <= self.previous <= now and now - self.begin <= self.seconds):
            self.failed = True; raise CandidateObservationRefusal('deadline')
        self.previous = now
        return self.seconds - (now - self.begin)


def _environment():
    return {'PATH': '/usr/bin:/bin', 'GIT_OPTIONAL_LOCKS': '0', 'GIT_TERMINAL_PROMPT': '0',
        'GIT_CONFIG_NOSYSTEM': '1', 'PYTHONDONTWRITEBYTECODE': '1', 'LC_ALL': 'C'}


def _git_allowed(arguments, head):
    args = tuple(arguments)
    if args in (('rev-parse', '--show-toplevel'), ('branch', '--show-current'), ('rev-parse', 'HEAD'),
            ('status', '--porcelain'), ('status', '--porcelain=v1', '-z', '--untracked-files=all'),
            ('rev-parse', 'refs/remotes/origin/' + BRANCH), ('ls-remote', 'origin', REF),
            ('ls-remote', '--exit-code', '--refs', 'origin', REF)): return True
    if len(args) == 2 and args[0] == 'show':
        commit, separator, path = args[1].partition(':')
        return bool(separator and (commit == head and path in CODE_FILES
            or any(commit == old and path in paths for old, paths in HISTORICAL)))
    return len(args) == 4 and args[:2] == ('merge-base', '--is-ancestor') and args[3] == head and args[2] in (
        'f61a40bf497747cffdda367d2a20c393383c8232', '64f372ea8bfbcc542e87356a5e3e58fe07da1c27')


def _git(args, head, clock):
    require(_git_allowed(args, head), 'Git'); clock.check()
    try:
        result = subprocess.run(['/usr/bin/git', '-c', 'credential.helper=', '-c', 'core.fsmonitor=false',
            '-c', 'core.hooksPath=/dev/null', *args], cwd=ROOT, env=_environment(),
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            timeout=max(.001, min(20, clock.check())), check=False)
    except subprocess.TimeoutExpired:
        _UNKNOWN[0] = True  # Git's own transport children may outlive it.
        raise CandidateObservationRefusal('Git') from None
    require(result.returncode == 0 and result.stderr == b'' and len(result.stdout) <= MAX_CODE, 'Git')
    clock.check(); return result.stdout


def _guard(head, remote, clock):
    require(type(head) is str and re.fullmatch('[0-9a-f]{40}', head)
        and type(remote) is str and re.fullmatch('[0-9a-f]{40}', remote), 'arguments')
    require(ROOT.resolve() == ROOT and Path.cwd().resolve() == ROOT, 'root')
    require(_git(['rev-parse', '--show-toplevel'], head, clock).decode().strip() == str(ROOT)
        and _git(['branch', '--show-current'], head, clock).decode().strip() == BRANCH
        and _git(['rev-parse', 'HEAD'], head, clock).decode().strip() == head
        and _git(['status', '--porcelain=v1', '-z', '--untracked-files=all'], head, clock) == b''
        and _git(['rev-parse', 'refs/remotes/origin/' + BRANCH], head, clock).decode().strip() == remote
        and _git(['ls-remote', '--exit-code', '--refs', 'origin', REF], head, clock).decode().split() == [remote, REF], 'lane')


def _stamp(info):
    return (info.st_dev, info.st_ino, info.st_uid, info.st_gid, info.st_mode, info.st_nlink,
        info.st_size, info.st_mtime_ns, info.st_ctime_ns, getattr(info, 'st_flags', 0))


def _bootstrap(head, remote, clock):
    registered(); _guard(head, remote, clock); bodies, stamps = {}, {}
    for name in CODE_FILES:
        clock.check(); path = ROOT / name
        require(path.resolve() == path, 'code')
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        try:
            info = os.fstat(fd); stamp = _stamp(info)
            require(stat.S_ISREG(info.st_mode) and info.st_uid == os.getuid() and info.st_nlink == 1
                and not info.st_mode & 0o022 and 0 <= info.st_size <= MAX_CODE, 'code')
            raw = os.read(fd, MAX_CODE + 1)
            require(len(raw) == info.st_size and _stamp(os.fstat(fd)) == _stamp(path.lstat()) == stamp
                and raw == _git(['show', head + ':' + name], head, clock), 'code')
            require(_stamp(os.fstat(fd)) == _stamp(path.lstat()) == stamp, 'code')
            bodies[name], stamps[name] = raw, stamp
        finally: os.close(fd)
    primitive = ModuleType('_si_native_byte_import_primitive')
    primitive.__file__ = str(ROOT / PRIMITIVE)
    exec(compile(bodies[PRIMITIVE], primitive.__file__, 'exec', dont_inherit=True), primitive.__dict__)
    return MappingProxyType(bodies), MappingProxyType(stamps), primitive


class _Runtime:
    def __init__(self, bodies, primitive):
        self.loader = primitive._Graph(dict(bodies)); self.bodies = bodies; self.closed = False
        self.original_meta = tuple(sys.meta_path); sys.meta_path.insert(0, self.loader)
        self.modules = []
        self.counters = {name: 0 for name in ('network', 'credentials', 'capture', 'publication', 'mutation', 'subprocess', 'unrelated_read')}
        self.first_denial = None
        try:
            self.usb = importlib.import_module('scripts.qualify_short_interest_usb_rows')
            self.reader = importlib.import_module('scripts.inspect_short_interest_usb_archive')
            self.rows = importlib.import_module('research.short_interest_etf.firstrate_short_interest_rows')
            self.candidate = importlib.import_module('research.short_interest_etf.firstrate_native_candidates')
            self.coverage = importlib.import_module('research.short_interest_etf.firstrate_dated_class_coverage')
            self.native = importlib.import_module('scripts.read_short_interest_native_identity_continuation')
            # Native ZIP/CSV validation loads these standard codecs lazily.
            # Finish those fixed imports before the source-read deny seam.
            importlib.import_module('encodings.cp437')
            importlib.import_module('encodings.utf_8_sig')
            self.modules = [(name, module) for name, module in tuple(sys.modules.items())
                if name.split('.')[0] in self.loader.roots]
            self._block_sources()
            self.native_errors = frozenset(value for unused, module in self.modules for value in module.__dict__.values()
                if isinstance(value, type) and value.__module__ == module.__name__ and issubclass(value, ValueError))
            contracts = []
            for raw in bodies.values():
                for node in ast.walk(ast.parse(raw)):
                    if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Name): continue
                    ordinal = 0 if node.func.id == '_refuse' else 1 if node.func.id in ('require', '_require') else None
                    if ordinal is not None and len(node.args) > ordinal:
                        item = node.args[ordinal]
                        if isinstance(item, ast.Constant) and type(item.value) is str and re.fullmatch('[A-Za-z0-9_]{1,128}', item.value):
                            contracts.append(item.value)
            self.native_codes = frozenset(contracts)
            self.reader_failure = (self.reader.UsbInspectionRefusal, frozenset(self.reader._CODES),
                self.reader.comparison_diagnostic, self.reader.comparison_diagnostic.__code__)
            mutable = {'scripts.inspect_short_interest_usb_archive': ('_STAMP_FAILURES', '_READ_ORIGINS'),
                'research.short_interest_etf.firstrate_short_interest_inspection': ('_ISSUED',),
                'research.short_interest_etf.firstrate_short_interest_rows': ('_INVENTORIES', '_ROWS', '_COMPLETIONS', '_FAILED', '_STARTED'),
                'research.short_interest_etf.firstrate_native_candidates': ('_ISSUED', '_COMPLETIONS', '_FAILED', '_STARTED')}
            self.shapes = [(module, self.usb._shape(module, mutable.get(name, ()))) for name, module in self.modules]
            self.loader_methods = tuple((name, getattr(type(self.loader), name), getattr(type(self.loader), name).__code__)
                for name in ('__init__', 'find_spec', 'create_module', 'exec_module'))
            self.names = dict(self.loader.names)
            self.dependencies = {name: {'version': str(importlib.import_module(name).__version__),
                'path': str(importlib.import_module(name).__file__)} for name in ('pandas', 'pandas_market_calendars')}
            # Installed dependency importers may register their normal finder
            # while imports run. Freeze the completed pre-source import graph;
            # later changes still refuse rather than being adopted.
            require(sys.meta_path[0] is self.loader, 'imports')
            self.original_meta = tuple(sys.meta_path[1:])
            self.relative = _NativeRelativeReads(self, bodies)
            self.check()
        except BaseException:
            self.close(); raise
    def denied(self, kind, rule=None, component=None, fields=()):
        if rule is None:
            rule, component = {'network': ('network', 'network'), 'credentials': ('credential_path', 'credentials'),
                'capture': ('process', 'process'), 'publication': ('write_open', 'mutation'),
                'mutation': ('metadata_mutation', 'mutation'), 'subprocess': ('process', 'process')}.get(kind,
                    ('read_unregistered', 'other_read'))
        require(rule in _DENIAL_RULES and component in _COMPONENTS
            and all(field in _DENIAL_FIELDS for field in fields), 'registration')
        if self.first_denial is None:
            self.first_denial = {'rule': rule, 'component': component, 'fields': list(fields)}
        self.counters[kind] += 1
        raise CandidateObservationRefusal('denied')
    def _block_sources(self):
        # These source entry points are intentionally disabled before the RAM
        # graph's one initial snapshot. Original readonly readers are untouched.
        self.blocks = []
        def block(kind):
            def refuse(*args, **kwargs): self.denied(kind)
            self.blocks.append((refuse, refuse.__code__))
            return refuse
        for name, module in self.modules:
            for attr in ('read_named_keychain', '_validate_keychain', '_read_credentials', 'read_credentials', '_read_key'):
                if hasattr(module, attr): setattr(module, attr, block('credentials'))
            if name.startswith('scripts.capture_'):
                for attr in ('run', 'run_registered', 'main', '_run_cli'):
                    if hasattr(module, attr): setattr(module, attr, block('capture'))
        self.native.capture._OwnedOutput.publish = block('publication')
    def check(self):
        require(not self.closed and sys.meta_path[0] is self.loader and tuple(sys.meta_path[1:]) == self.original_meta
            and self.loader.names == self.names and set(self.loader.bodies) == set(self.bodies)
            and all(self.loader.bodies[name] is raw for name, raw in self.bodies.items()), 'imports')
        for name, function, code in self.loader_methods:
            require(getattr(type(self.loader), name) is function and function.__code__ is code, 'imports')
        for function, code in self.blocks: require(function.__code__ is code, 'imports')
        for name, module in self.modules: require(sys.modules.get(name) is module, 'imports')
        for module, shape in self.shapes: self.usb._check_shape(module, shape)
        self.relative.check_code()
    def close(self):
        if self.closed: return
        self.closed = True
        if self.loader in sys.meta_path: sys.meta_path.remove(self.loader)
        modules = self.modules or [(name, module) for name, module in tuple(sys.modules.items())
            if name.split('.')[0] in self.loader.roots]
        for name, module in reversed(modules):
            if sys.modules.get(name) is module: del sys.modules[name]


def _callsite(function, raw, *, class_name=None, function_name, assigned=None, call_name):
    tree = ast.parse(raw)
    scope = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == class_name) if class_name else tree
    node = next(node for node in scope.body if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == function_name)
    calls = []
    for item in ast.walk(node):
        if not isinstance(item, ast.Call) or not isinstance(item.func, ast.Attribute) or item.func.attr != call_name: continue
        if assigned is not None:
            owners = [parent for parent in ast.walk(node) if isinstance(parent, ast.Assign) and parent.value is item
                and any(isinstance(target, ast.Name) and target.id == assigned for target in parent.targets)]
            if not owners: continue
        calls.append(item)
    require(len(calls) == 1, 'registration'); call = calls[0]
    instructions = list(dis.get_instructions(function, show_caches=True))
    selected = [i for i, ins in enumerate(instructions) if ins.opname in ('CALL', 'CALL_KW')
        and ins.positions.lineno == call.lineno and ins.positions.col_offset == call.col_offset]
    require(len(selected) == 1, 'registration'); i = selected[0]; offsets = [instructions[i].offset]
    for ins in instructions[i + 1:]:
        if ins.opname != 'CACHE': break
        offsets.append(ins.offset)
    return frozenset(offsets)


class _NativeRelativeReads:
    """Two original native directory births; no general relative-read permit."""
    def __init__(self, runtime, bodies):
        self.runtime = runtime; n = runtime.native; self.records = {}; self.finished = False
        self.ctor = n.capture._OwnedOutput.__init__; self.read = n.base.read_owned_source
        self.wrapper_ctor = n.ReadOnlyCustody.__init__; self.wrapper_read = n.ReadOnlyCustody.read
        self.loader = n.load_batched_for_current_runtime.__wrapped__
        self.functions = tuple((fn, fn.__code__, fn.__globals__) for fn in
            (self.ctor, self.read, self.wrapper_ctor, self.wrapper_read, self.loader))
        self.sites = (
            _callsite(self.ctor, bodies['scripts/continue_short_interest_native_identity.py'], class_name='_OwnedOutput', function_name='__init__', assigned='directory_fd', call_name='open'),
            _callsite(self.read, bodies['scripts/load_short_interest_native_identity_continuation.py'], function_name='read_owned_source', assigned='fd', call_name='open'),
            _callsite(self.wrapper_ctor, bodies['scripts/read_short_interest_native_identity_continuation.py'], class_name='ReadOnlyCustody', function_name='__init__', assigned='owned', call_name='_OwnedOutput'),
            _callsite(self.wrapper_read, bodies['scripts/read_short_interest_native_identity_continuation.py'], class_name='ReadOnlyCustody', function_name='read', call_name='read_owned_source'))
        self.paths = {ROOT / n.base.CHILD: 'native_child', ROOT / n.capture.SOURCE: 'native_original'}
        self.flags = (os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        self.head = self.remote = None
    def check_code(self):
        n = self.runtime.native
        originals = (n.capture._OwnedOutput.__init__, n.base.read_owned_source, n.ReadOnlyCustody.__init__,
            n.ReadOnlyCustody.read, n.load_batched_for_current_runtime.__wrapped__)
        require(all(actual is fn and fn.__code__ is code and fn.__globals__ is namespace
            for actual, (fn, code, namespace) in zip(originals, self.functions)), 'imports')
    def _check(self, condition, rule, component, fields):
        if not condition: self.runtime.denied('unrelated_read', rule, component, fields)
    def _frame(self, frame, which, site):
        unused, code, namespace = self.functions[which]
        return frame is not None and frame.f_code is code and frame.f_globals is namespace and frame.f_lasti in self.sites[site]
    def _stamp(self, info):
        return self.runtime.native.capture._OwnedOutput._stamp(info)
    def _directory(self, path, parent_fd, expected, expected_parent, component):
        self._check(type(expected) is tuple and type(expected_parent) is tuple and len(expected) == len(expected_parent) == 4,
            'native_stamp', component, ('binding',))
        self._check(type(parent_fd) is int and path.resolve() == path and path.parent.resolve() == path.parent,
            'native_root', component, ('root', 'fd'))
        current = (self._stamp(path.lstat()), self._stamp(path.parent.lstat()), self._stamp(os.fstat(parent_fd)))
        self._check(current == (expected, expected_parent, expected_parent), 'native_stamp', component,
            tuple(name for i, name in enumerate(('dev', 'ino', 'uid', 'mode')) if current[0][i] != expected[i]
                or current[1][i] != expected_parent[i] or current[2][i] != expected_parent[i]))
    def admit(self, path, flags, frame):
        self.check_code()
        if self._frame(frame, 0, 0): return self._constructor(path, flags, frame)
        if self._frame(frame, 1, 1): return self._member(path, flags, frame)
        self.runtime.denied('unrelated_read', 'native_caller', 'native_relative', ('caller', 'globals', 'callsite'))
    def _constructor(self, name, flags, frame):
        n = self.runtime.native; local = frame.f_locals; wrapper = frame.f_back
        self._check(self._frame(wrapper, 2, 2), 'native_caller', 'native_relative', ('caller', 'callsite'))
        loader = wrapper.f_back
        self._check(loader is not None and loader.f_code is self.functions[4][1] and loader.f_globals is self.functions[4][2],
            'native_caller', 'native_relative', ('caller', 'globals'))
        directory = local.get('directory'); role = self.paths.get(directory)
        component = role + '_directory' if role else 'native_relative'
        self._check(role is not None and loader.f_locals.get('root') == ROOT
            and loader.f_locals.get('runtime_head') == self.head and loader.f_locals.get('actual_remote') == self.remote,
            'native_root', component, ('root',))
        owner = local.get('self')
        self._check(not self.finished and role not in self.records and type(owner) is n.capture._OwnedOutput
            and wrapper.f_locals.get('directory') is directory and local.get('parent') == directory.parent,
            'native_owner', component, ('owner', 'binding'))
        self._check(name == directory.name and flags in (self.flags[0], self.flags[0] | getattr(os, 'O_CLOEXEC', 0)),
            'native_flags', component, ('name', 'flags'))
        expected, expected_parent = local.get('directory_stamp'), local.get('parent_stamp')
        self._directory(directory, local.get('parent_fd'), expected, expected_parent, component)
        self._check(self._stamp(os.stat(name, dir_fd=local['parent_fd'], follow_symlinks=False)) == expected,
            'native_fd', component, ('fd', 'name'))
        source = loader.f_locals.get('source')
        self._check(type(source) is n.capture.ParentIdentity, 'native_binding', component, ('binding',))
        source.check(); state = source.payload()
        reports = tuple(item['report_path'] for item in state['completed_reports'])
        claim = digest(canonical({'source_inventory_sha256': state['source_inventory_sha256'],
            'failed_request_sha256': state['failed_request_sha256'], 'failed_start_bytes_sha256': state['failed_start_bytes_sha256'],
            'purpose': 'single_explicit_native_identity_manual_continuation'}))
        self._check(len(reports) == 44 and len(set(reports)) == 44 and all(type(item) is str
            and re.fullmatch(r'date-[0-9]{3}\.qualified\.private\.json', item) for item in reports),
            'native_roster', component, ('members',))
        self.records[role] = {'owner': owner, 'frame': frame, 'loader': loader, 'directory': directory,
            'parent_fd': local['parent_fd'], 'expected': expected, 'expected_parent': expected_parent,
            'members': None, 'reports': reports, 'budget': 'budget-' + claim + '.json'}
        return True
    def _member(self, name, flags, frame):
        n = self.runtime.native; local = frame.f_locals; wrapper = frame.f_back
        self._check(self._frame(wrapper, 3, 3), 'native_caller', 'native_relative', ('caller', 'callsite'))
        owner = local.get('owned'); record = next((item for item in self.records.values() if item['owner'] is owner), None)
        self._check(not self.finished and record is not None, 'native_owner', 'native_relative', ('owner',))
        role = self.paths[record['directory']]; parent = local.get('parent')
        component = 'native_child_parent_claim' if role == 'native_child' and parent is True else role + ('_member' if role == 'native_child' else '_report')
        self._check(type(parent) is bool and (role == 'native_child' or parent is False), 'native_selector', component, ('selector',))
        anchor = owner._anchor; born = record['frame'].f_locals; custodian = wrapper.f_locals.get('self')
        self._check(type(owner) is n.capture._OwnedOutput and owner._anchor is owner._anchor_identity
            and born.get('anchor') is anchor and born.get('self') is owner and len(anchor) == 7
            and anchor[0] is record['directory'] and anchor[2] == born.get('directory_fd')
            and anchor[3] == record['parent_fd'] and anchor[4] == record['expected'] and anchor[5] == record['expected_parent']
            and type(custodian) is n.ReadOnlyCustody and custodian._anchor is custodian._identity and custodian._anchor[0] is owner,
            'native_binding', component, ('binding', 'owner'))
        self._check(owner._closed is False, 'native_closed', component, ('owner',))
        owner.check(); self._directory(record['directory'], anchor[3], anchor[4], anchor[5], component)
        self._check(local.get('directory_fd') == anchor[3 if parent else 2] and type(local.get('directory_fd')) is int,
            'native_fd', component, ('fd', 'selector'))
        self._check(type(name) is str and local.get('name') == wrapper.f_locals.get('name') == name
            and flags in (self.flags[1], self.flags[1] | getattr(os, 'O_CLOEXEC', 0)), 'native_flags', component, ('name', 'flags'))
        limit = local.get('limit')
        if parent:
            allowed, maximum = (record['budget'],), 65536
        elif role == 'native_original':
            allowed, maximum = record['reports'], n.capture.identity.MAXIMUM_DATE_REPORT_BYTES
        else:
            names = record['loader'].f_locals.get('names')
            self._check(type(names) is tuple and len(names) == n.base.FILE_COUNT and names == tuple(sorted(set(names))),
                'native_roster', component, ('members',))
            if record['members'] is None:
                self._check(names == tuple(sorted(os.listdir(anchor[2]))), 'native_roster', component, ('members',))
                record['members'] = names
            allowed = record['members']
            try: maximum = n.base.maximum(name)
            except BaseException: self.runtime.denied('unrelated_read', 'native_member', component, ('name',))
        self._check(name in allowed, 'native_member', component, ('name',))
        self._check(type(limit) is int and limit == wrapper.f_locals.get('maximum') == maximum,
            'native_limit', component, ('limit',))
        return True
    def final(self):
        self._check(set(self.records) == {'native_child', 'native_original'}, 'native_owner', 'native_relative', ('owner',))
        for record in self.records.values():
            owner = record['owner']; born = record['frame'].f_locals
            self._check(owner._closed is True and owner._anchor is owner._anchor_identity is born.get('anchor'),
                'native_closed', 'native_relative', ('owner', 'binding'))
            self._check(self._stamp(record['directory'].lstat()) == record['expected']
                and self._stamp(record['directory'].parent.lstat()) == record['expected_parent'],
                'native_stamp', 'native_relative', ('dev', 'ino', 'uid', 'mode'))
        self.finished = True


def _code_window(runtime, bodies, stamps, head, clock):
    # Validate immutable commit objects before entering the custody window.
    # The original full-stamp readers then compare against that same byte map
    # and the bootstrap stamps without waiting for a Git subprocess.
    for name in CODE_FILES:
        require(_git(['show', head + ':' + name], head, clock) == bodies[name], 'code')
    owned = runtime.usb._OwnedReads(); primary = None
    try:
        for name in CODE_FILES:
            item = owned.add(runtime.reader._Read(ROOT / name, MAX_CODE, clock, minimum=0))
            require(item.original == stamps[name] and item.raw == bodies[name], 'code')
        runtime.check()
        for item in owned.items(): item.audit()
    except BaseException as error: primary = error; raise
    finally: owned.close(primary)
    owned.after_close(); runtime.check(); clock.check()


def _install_denials(runtime, head, clock, remote=None):
    counters = runtime.counters
    denied = runtime.denied
    relative = getattr(runtime, 'relative', None)
    if relative is not None:
        require(relative.head is None and relative.remote is None, 'spent')
        relative.head, relative.remote = head, remote
    original_popen, original_run = subprocess.Popen, subprocess.run
    # Popen opens its stdin device before the subprocess audit event. Bind this
    # one original constructor operation, rather than admitting device writes.
    active_git = [None]
    original_os, original_open, original_device = os, os.open, os.devnull
    original_flags = (os.O_RDWR, os.O_RDWR | getattr(os, 'O_CLOEXEC', 0))
    original_stdio = (subprocess.DEVNULL, subprocess.PIPE)
    methods = tuple(getattr(original_popen, name, None) for name in ('_get_devnull', '_get_handles', '__init__'))
    method_pins = tuple((function, getattr(function, '__code__', None), getattr(function, '__globals__', None))
        for function in methods)
    def calls(function, name):
        if not hasattr(function, '__code__'): return ()
        instructions = list(dis.get_instructions(function, show_caches=True)); result = []
        for i, instruction in enumerate(instructions):
            if instruction.opname != 'LOAD_ATTR' or instruction.argval != name: continue
            index = next((j for j in range(i + 1, len(instructions))
                if instructions[j].opname in ('CALL', 'CALL_KW')), None)
            if index is None: return ()
            offsets = [instructions[index].offset]
            for following in instructions[index + 1:]:
                if following.opname != 'CACHE': break
                offsets.append(following.offset)
            result.append(tuple(offsets))
        return tuple(result)
    call_pins = (calls(methods[0], 'open'), calls(methods[1], '_get_devnull'), calls(methods[2], '_get_handles'))
    def git_stdin_device(path, mode, flags, frame):
        ticket = active_git[0]
        if (ticket is None or type(path) is not str or path != original_device or mode is not None
                or type(flags) is not int or flags not in original_flags
                or os is not original_os or os.open is not original_open or os.devnull != original_device
                or (subprocess.DEVNULL, subprocess.PIPE) != original_stdio
                or tuple(len(value) for value in call_pins) != (1, 3, 1)): return False
        chain = []
        for (function, code, namespace), name, offsets in zip(method_pins,
                ('_get_devnull', '_get_handles', '__init__'), (call_pins[0][0], call_pins[1][0], call_pins[2][0])):
            if (frame is None or frame.f_code is not code or frame.f_globals is not namespace
                    or frame.f_lasti not in offsets or getattr(original_popen, name, None) is not function
                    or getattr(function, '__code__', None) is not code or namespace.get('os') is not original_os): return False
            chain.append(frame); frame = frame.f_back
        if (frame is not ticket[0] or frame.f_code is not guarded_popen_code
                or guarded_popen.__code__ is not guarded_popen_code or frame.f_globals is not globals()): return False
        device, handles, constructor = (item.f_locals for item in chain)
        owner = constructor.get('self')
        if (type(owner) is not original_popen or device.get('self') is not owner or handles.get('self') is not owner
                or constructor.get('args') is not ticket[1] or tuple(ticket[1]) != ticket[2]
                or constructor.get('cwd') != ROOT or constructor.get('env') is not ticket[3]
                or ticket[3] != _environment() or constructor.get('executable') is not None
                or constructor.get('shell') is not False or constructor.get('preexec_fn') is not None
                or constructor.get('close_fds') is not True or constructor.get('pass_fds') != ()
                or any(values.get('stdin') != original_stdio[0] or values.get('stdout') != original_stdio[1]
                    or values.get('stderr') != original_stdio[1] for values in (handles, constructor))): return False
        clock.check()
        return True
    def command_policy(command, kwargs):
        if (type(command) not in (tuple, list) or not all(type(v) is str for v in command)
                or kwargs.get('shell') or kwargs.get('executable') is not None): denied('subprocess', 'Git_arguments', 'process', ('caller',))
        values = list(command)
        while len(values) > 2 and values[1] == '-c' and values[2] in ('credential.helper=', 'core.fsmonitor=false', 'core.hooksPath=/dev/null'):
            del values[1:3]
        cwd = kwargs.get('cwd')
        facade = runtime.native.capture._GuardedSourcePath
        if type(cwd) is facade:
            # The historical master verifier passes its original guarded
            # PathLike facade to Popen. Exercise its unchanged callback once,
            # then use the same resolved lane path for the fixed Git command.
            cwd = os.fspath(cwd)
        if (cwd not in (ROOT, str(ROOT)) or not values or values[0] not in ('git', '/usr/bin/git')
                or not _git_allowed(values[1:], head)): denied('subprocess', 'Git_arguments', 'process', ('root',))
        kwargs['cwd'] = ROOT
        return ['/usr/bin/git', '-c', 'credential.helper=', '-c', 'core.fsmonitor=false',
            '-c', 'core.hooksPath=/dev/null', *values[1:]]
    def guarded_popen(command, *args, **kwargs):
        if args: denied('subprocess', 'Git_arguments', 'process', ('caller',))
        approved = command_policy(command, kwargs)
        kwargs['env'] = _environment()
        clock.check()
        require(active_git[0] is None, 'spent')
        ticket = (sys._getframe(), approved, tuple(approved), kwargs['env'])
        active_git[0] = ticket
        try: return original_popen(approved, **kwargs)
        finally: active_git[0] = None
    guarded_popen_code = guarded_popen.__code__
    def guarded_run(command, *args, **kwargs):
        if args: denied('subprocess', 'Git_arguments', 'process', ('caller',))
        approved = command_policy(command, kwargs)
        kwargs['env'] = _environment()
        kwargs['timeout'] = min(20, max(.001, clock.check()), kwargs.get('timeout', 20))
        return original_run(approved, **kwargs)
    def hook(event, args):
        if event.startswith('socket.') and event != 'socket.gethostname': denied('network', 'network', 'network')
        if event in ('os.system', 'os.exec', 'os.posix_spawn', 'os.fork', 'os.forkpty', 'pty.spawn'): denied('subprocess', 'process', 'process')
        if event in ('os.chmod', 'os.chown', 'os.chflags', 'os.utime', 'os.truncate', 'os.remove', 'os.rename',
                'os.mkdir', 'os.rmdir', 'os.link', 'os.symlink', 'os.setxattr', 'os.removexattr'): denied('mutation', 'metadata_mutation', 'mutation')
        if event == 'subprocess.Popen':
            executable, command, cwd, environment = args
            approved = command_policy(command, {'cwd': cwd})
            if executable != approved[0] or command != approved or environment != _environment(): denied('subprocess', 'Git_arguments', 'process', ('caller',))
        if event == 'open':
            path, mode, flags = args
            if git_stdin_device(path, mode, flags, sys._getframe(1)): return
            if type(flags) is not int or flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND): denied('mutation', 'write_open', 'mutation', ('flags',))
            if type(path) is int: return
            if type(path) not in (str, bytes): denied('unrelated_read', 'read_unregistered', 'other_read', ('root',))
            path = os.fsdecode(path)
            if '/Library/Keychains/' in path: denied('credentials', 'credential_path', 'credentials', ('root',))
            if path in {str(ROOT / name) for name in CODE_FILES} | {RUNTIME, os.devnull}: return
            if os.path.isabs(path) and os.path.normpath(path) != path:
                denied('unrelated_read', 'read_unregistered', 'other_read', ('root',))
            if any(path == str(ROOT / prefix) or path.startswith(str(ROOT / prefix) + '/') for prefix in NATIVE_ROOTS): return
            if path in {str(USB / row[1]) for row in runtime.usb.INPUTS}: return
            # The original USB reader alone may open ancestor directories.
            frame = sys._getframe(1)
            while frame is not None:
                if frame.f_code is runtime.reader._Read.__init__.__code__ and frame.f_globals is runtime.reader.__dict__: return
                frame = frame.f_back
            if not os.path.isabs(path) and relative is not None:
                return relative.admit(path, flags, sys._getframe(1))
            denied('unrelated_read', 'read_unregistered', 'other_read', ('root',))
    subprocess.Popen = guarded_popen; subprocess.run = guarded_run
    sys.addaudithook(hook)
    return counters


class _InvocationBinding:
    """Keep the original invocation name distinct from the held base inode."""
    def __init__(self, item, clock, invocation_stamp, target):
        self.item, self.clock, self.original, self.target = item, clock, invocation_stamp, target
        self.failed = False
    def _name(self):
        try:
            require(not self.failed and sys.executable == PYTHON and sys.version_info[:3] == (3, 13, 15)
                and _stamp(Path(PYTHON).lstat()) == self.original
                and Path(PYTHON).resolve(strict=True) == self.target == Path(RUNTIME), 'runtime')
            self.clock.check()
        except BaseException:
            self.failed = True; raise
    def audit(self):
        try: self._name(); self.item.audit(); self._name()
        except BaseException: self.failed = True; raise
    def after_close(self):
        try: self._name(); self.item.after_close(); self._name()
        except BaseException: self.failed = True; raise


def _runtime_read(runtime, clock):
    held = runtime.usb._OwnedReads()
    try:
        require(sys.executable == PYTHON and sys.version_info[:3] == (3, 13, 15), 'runtime')
        invocation_stamp = _stamp(Path(PYTHON).lstat())
        target = Path(PYTHON).resolve(strict=True)
        require(target == Path(RUNTIME), 'runtime')
        item = held.add(runtime.reader._Read(Path(RUNTIME), RUNTIME_BYTES, clock, minimum=0))
        require(item.digest == RUNTIME_SHA256 and len(item.raw) == RUNTIME_BYTES, 'runtime')
        binding = _InvocationBinding(item, clock, invocation_stamp, target)
        binding.audit()
        return held, binding
    except BaseException:
        held.close(sys.exc_info()[1]); raise


def _compose(runtime, head, remote, clock, state, sources):
    blobs = {}; state['stage'] = 'source'
    for role, name, size, sha in runtime.usb.INPUTS:
        item = sources.add(runtime.reader._Read(USB / name, size, clock, component=(role, None)))
        require(len(item.raw) == size and item.digest == sha, 'source'); blobs[role] = item.raw
    state['stage'] = 'native'
    with runtime.native.load_batched_for_current_runtime(ROOT, runtime_head=head, actual_remote=remote) as (replayed, dates):
        replayed.check(); replayed._source.check(); index = replayed._source._index; index._guard()
        expected = replayed.payload()['parent_source']
        require(index.metadata() == expected['original_native_index'] and len(expected['dates']) == 112, 'source')
        collected, total = [], 0
        for item in dates:
            require(type(item) is runtime.candidate.identity.DatedIdentityQualification, 'source')
            raw = item.to_bytes(); total += len(raw)
            require(len(collected) < 112 and total <= runtime.candidate.MAX_IDENTITY_BYTES, 'source')
            collected.append(item)
        qualified = tuple(collected)
        require(len(qualified) == 112 and [item.to_payload()['query_date'] for item in qualified] == expected['dates'], 'source')
        state['stage'] = 'binder'; runtime.check()
        original = runtime.rows.build_registered_row_inventory(**blobs)
        candidate = runtime.candidate.bind_first_rate_native_candidates(original, qualified, index, class_reference=None)
        def boundary(processed):
            clock.check()
            if processed % GRAPH_BATCH == 0: runtime.check()
        coverage = runtime.coverage.measure_dated_class_coverage(candidate, boundary=boundary)
        source = original.private_summary()
        require(coverage['source_rows_emitted'] == source['all_lexical_rows_visited']
            and coverage['source_row_inventory_sha256'] == original.sha256, 'conservation')
        result = {'candidate_sha256': candidate.sha256, 'row_inventory_sha256': original.sha256,
            'native_replay_sha256': digest(canonical(replayed.payload())), 'dated_class_coverage': coverage}
        runtime.check(); clock.check(); state['stage'] = 'native_close'
    clock.check(); runtime.check()
    return result


def worker(head, remote):
    require(not _USED[0], 'spent'); _USED[0] = True
    clock = _Clock(MAX_SECONDS); runtime = None; sources = None; interpreter_owned = None; primary = None
    _PUBLICATION_CLOCK[0] = clock
    state = {'stage': 'bootstrap'}; counters = {}; packet = None
    try:
        bodies, stamps, primitive = _bootstrap(head, remote, clock)
        state['stage'] = 'imports'; runtime = _Runtime(bodies, primitive)
        state['stage'] = 'code_preflight'; _code_window(runtime, bodies, stamps, head, clock)
        state['stage'] = 'runtime_preflight'; interpreter_owned, interpreter = _runtime_read(runtime, clock)
        counters = _install_denials(runtime, head, clock, remote)
        sources = runtime.usb._OwnedReads()
        result = _compose(runtime, head, remote, clock, state, sources)
        runtime.relative.final()
        state['stage'] = 'terminal'; _guard(head, remote, clock); _code_window(runtime, bodies, stamps, head, clock)
        for item in sources.items(): item.audit()
        state['stage'] = 'source_close'; sources.close(); sources.after_close()
        _guard(head, remote, clock); state['stage'] = 'code_close'; _code_window(runtime, bodies, stamps, head, clock)
        sources.after_close(); runtime.check(); clock.check()
        interpreter.audit(); interpreter_owned.close(); interpreter_owned.after_close(); interpreter.after_close()
        require(all(type(v) is int and v == 0 for v in counters.values()), 'denied')
        packet = {'schema': SCHEMA, 'status': 'closed_offline_candidates_only', 'head': head, 'remote': remote,
            'protocol_sha256': PROTOCOL_SHA256, 'code_mapping_sha256': digest(canonical({n: digest(b) for n, b in bodies.items()})),
            **result, 'installed_dependencies': runtime.dependencies, 'seam_attempts': counters,
            'first_denial': runtime.first_denial,
            'all_original_source_contexts_closed': True, 'all_code_windows_closed': True, 'authority': authority()}
        state['stage'] = 'cleanup'; runtime.close(); runtime = None; interpreter.after_close(); clock.check()
        return packet
    except BaseException as error:
        primary = error
        packet = {'schema': SCHEMA, 'status': 'incomplete', 'head': head, 'remote': remote,
            'protocol_sha256': PROTOCOL_SHA256, 'diagnostic': _failure(error, state, runtime),
            'seam_attempts': counters, 'first_denial': getattr(runtime, 'first_denial', None),
            'cleanup_failed': state['stage'] == 'cleanup' and runtime is not None,
            'authority': authority()}
        return packet
    finally:
        failure = None
        for owned in (sources, interpreter_owned):
            if owned is not None:
                try: owned.close(primary)
                except BaseException as error:
                    if failure is None: failure = error
                if getattr(owned, 'failed', False) and failure is None:
                    failure = CandidateObservationRefusal('cleanup')
        if runtime is not None:
            try: runtime.close()
            except BaseException as error:
                if failure is None: failure = error
        if failure is not None and packet is not None:
            if packet['status'] != 'incomplete':
                packet.clear(); packet.update({'schema': SCHEMA, 'status': 'incomplete', 'head': head, 'remote': remote,
                    'protocol_sha256': PROTOCOL_SHA256, 'diagnostic': _failure(failure, {'stage': 'cleanup'}),
                    'seam_attempts': counters, 'first_denial': getattr(runtime, 'first_denial', None), 'authority': authority()})
            packet['cleanup_failed'] = True


def _failure(error, state, runtime=None):
    family, code, comparison = 'unknown', None, None
    args = BaseException.args.__get__(error, BaseException)
    if type(error) is CandidateObservationRefusal:
        family = 'driver'
        if len(args) == 1 and type(args[0]) is str and args[0] in _CODES: code = args[0]
    if runtime is not None:
        old_class, old_codes, project, project_code = runtime.reader_failure
        if type(error) is old_class:
            family = 'original_reader'
            if len(args) == 1 and type(args[0]) is str and args[0] in old_codes: code = args[0]
            if project.__code__ is project_code:
                try:
                    projected = project(error)
                    _comparison(projected, runtime)
                    comparison = projected
                except BaseException: pass
        for name, kind in (('rows', 'FirstRateRowsRefusal'), ('candidate', 'FirstRateNativeCandidateRefusal')):
            if type(error) is getattr(getattr(runtime, name), kind):
                family = name
                if len(args) == 1 and type(args[0]) is str and args[0].removeprefix('REFUSED: ') in getattr(runtime, name)._CODES:
                    code = args[0].removeprefix('REFUSED: ')
        if family == 'unknown' and type(error) in runtime.native_errors:
            family = 'native'
            if len(args) == 1 and type(args[0]) is str and args[0].removeprefix('REFUSED: ') in runtime.native_codes:
                code = args[0].removeprefix('REFUSED: ')
    number = OSError.errno.__get__(error, type(error)) if isinstance(error, OSError) else None
    return {'stage': state['stage'] if state['stage'] in _STAGES else 'bootstrap', 'family': family,
        'code': code, 'errno': number if type(number) is int and number in _ERRNOS else None,
        'original_comparison': comparison, 'source_authority': False,
        'descendant_closure_unknown': _UNKNOWN[0] is not False}


def _comparison(comparison, runtime):
    require(type(comparison) is dict and set(comparison) == {
        'schema', 'entered_phase', 'role', 'code_ordinal', 'chain_ordinal', 'relation', 'mismatching_fields'}
        and comparison['schema'] == 'si-usb-original-comparison-diagnostic-v1'
        and comparison['entered_phase'] in runtime.reader._PHASES and comparison['relation'] in runtime.reader._RELATIONS
        and comparison['role'] in ('full', 'year', 'manifest', 'readme', 'code', 'unknown')
        and (comparison['code_ordinal'] is None or type(comparison['code_ordinal']) is int and 1 <= comparison['code_ordinal'] <= 4)
        and type(comparison['chain_ordinal']) is int and 0 <= comparison['chain_ordinal'] <= 128
        and type(comparison['mismatching_fields']) is list and 0 < len(comparison['mismatching_fields']) <= 10
        and len(set(comparison['mismatching_fields'])) == len(comparison['mismatching_fields'])
        and all(type(x) is str and x in runtime.reader._STAMP_FIELDS for x in comparison['mismatching_fields']), 'packet')


def _first_denial(value):
    if value is None: return
    require(type(value) is dict and set(value) == {'rule', 'component', 'fields'}
        and type(value['rule']) is str and value['rule'] in _DENIAL_RULES
        and type(value['component']) is str and value['component'] in _COMPONENTS
        and type(value['fields']) is list and len(value['fields']) <= len(_DENIAL_FIELDS)
        and all(type(field) is str and field in _DENIAL_FIELDS for field in value['fields'])
        and len(set(value['fields'])) == len(value['fields']), 'packet')


def _packet(raw, head, remote, mapping, runtime):
    require(type(raw) is bytes and 0 < len(raw) <= MAX_PACKET and raw.endswith(b'\n'), 'packet')
    try: packet = json.loads(raw)
    except (ValueError, UnicodeError): raise CandidateObservationRefusal('packet') from None
    require(type(packet) is dict and canonical(packet) + b'\n' == raw and packet.get('schema') == SCHEMA
        and packet.get('head') == head and packet.get('remote') == remote
        and packet.get('protocol_sha256') == PROTOCOL_SHA256
        and canonical(packet.get('authority')) == canonical(authority()), 'packet')
    require('first_denial' in packet, 'packet'); _first_denial(packet['first_denial'])
    if packet.get('status') == 'closed_offline_candidates_only':
        hashes = ('code_mapping_sha256', 'candidate_sha256', 'row_inventory_sha256', 'native_replay_sha256')
        require(set(packet) == {'schema', 'status', 'head', 'remote', 'protocol_sha256', *hashes,
            'installed_dependencies', 'seam_attempts', 'first_denial', 'all_original_source_contexts_closed', 'all_code_windows_closed', 'authority', 'dated_class_coverage'}
            and all(type(packet[k]) is str and re.fullmatch('[0-9a-f]{64}', packet[k]) for k in hashes)
            and packet['code_mapping_sha256'] == mapping
            and packet['all_original_source_contexts_closed'] is True and packet['all_code_windows_closed'] is True
            and packet['first_denial'] is None
            and packet['seam_attempts'] == {k: 0 for k in ('network', 'credentials', 'capture', 'publication', 'mutation', 'subprocess', 'unrelated_read')}
            and all(type(v) is int for v in packet['seam_attempts'].values()), 'packet')
        coverage = packet['dated_class_coverage']
        try:
            runtime.coverage.validate_coverage_summary(coverage)
        except runtime.coverage.FirstRateDatedCoverageRefusal:
            raise CandidateObservationRefusal('packet') from None
        require(coverage['candidate_sha256'] == packet['candidate_sha256']
            and coverage['source_row_inventory_sha256'] == packet['row_inventory_sha256'], 'packet')
        deps = packet['installed_dependencies']
        require(type(deps) is dict and set(deps) == {'pandas', 'pandas_market_calendars'}
            and all(type(v) is dict and set(v) == {'version', 'path'}
                and type(v['version']) is str and re.fullmatch('[A-Za-z0-9._+-]{1,128}', v['version'])
                and type(v['path']) is str and 0 < len(v['path']) <= 4096 and v['path'].startswith('/')
                and v['path'].endswith('/' + name + '/__init__.py') for name, v in deps.items()), 'packet')
    else:
        require(packet.get('status') == 'incomplete' and set(packet) == {'schema', 'status', 'head', 'remote',
            'protocol_sha256', 'diagnostic', 'seam_attempts', 'first_denial', 'cleanup_failed', 'authority'}
            and type(packet['cleanup_failed']) is bool, 'packet')
        detail = packet['diagnostic']
        require(type(detail) is dict and set(detail) == {'stage', 'family', 'code', 'errno', 'original_comparison', 'source_authority', 'descendant_closure_unknown'}
            and detail['stage'] in _STAGES and detail['family'] in ('driver', 'original_reader', 'rows', 'candidate', 'native', 'unknown')
            and detail['source_authority'] is False and type(detail['descendant_closure_unknown']) is bool, 'packet')
        catalogue = {'driver': _CODES, 'original_reader': runtime.reader._CODES, 'rows': runtime.rows._CODES,
            'candidate': runtime.candidate._CODES, 'native': runtime.native_codes, 'unknown': ()}[detail['family']]
        require(detail['code'] is None or type(detail['code']) is str and detail['code'] in catalogue, 'packet')
        require(detail['errno'] is None or type(detail['errno']) is int and detail['errno'] in _ERRNOS, 'packet')
        comparison = detail['original_comparison']
        if comparison is not None:
            require(detail['family'] == 'original_reader', 'packet'); _comparison(comparison, runtime)
        require(type(packet['seam_attempts']) is dict and set(packet['seam_attempts']) <= set(runtime.counters)
            and all(type(v) is int and 0 <= v <= 2 ** 31 for v in packet['seam_attempts'].values()), 'packet')
    return packet


def _collect(process, clock):
    selector = selectors.DefaultSelector(); chunks = {'stdout': bytearray(), 'stderr': bytearray()}
    try:
        for name in chunks: selector.register(getattr(process, name), selectors.EVENT_READ, name)
        while selector.get_map():
            for key, unused in selector.select(timeout=min(.1, max(.001, clock.check()))):
                raw = os.read(key.fileobj.fileno(), 8192)
                if not raw: selector.unregister(key.fileobj); key.fileobj.close(); continue
                chunks[key.data].extend(raw)
                require(len(chunks[key.data]) <= (MAX_PACKET if key.data == 'stdout' else 4096), 'packet')
            clock.check()
        process.wait(timeout=max(.001, clock.check()))
        return bytes(chunks['stdout']), bytes(chunks['stderr'])
    except BaseException:
        if process.poll() is not None and selector.get_map(): _UNKNOWN[0] = True
        raise
    finally: selector.close()


def _stop_factory(coordinate_code):
    getframe = sys._getframe
    def stop(process):
        record = _OWNED[0]
        require(type(record) is tuple and record[0] is process and record[1].f_code is coordinate_code
            and record[1] is getframe(1) and record[1].f_globals is globals()
            and record[1].f_locals.get('process') is process, 'cleanup')
        if process.poll() is not None: return False
        require(type(process.pid) is int and process.pid > 0 and os.getpgid(process.pid) == os.getsid(process.pid) == process.pid, 'cleanup')
        os.killpg(process.pid, signal.SIGKILL)
        try: process.communicate(timeout=CLEANUP_SECONDS)
        except BaseException: _UNKNOWN[0] = True; raise
        return True
    return stop


def coordinate(head, remote):
    require(not _USED[0], 'spent'); _USED[0] = True
    clock = _Clock(CONTROLLER_SECONDS); runtime = None; process = None
    _PUBLICATION_CLOCK[0] = clock
    try:
        bodies, stamps, primitive = _bootstrap(head, remote, clock)
        runtime = _Runtime(bodies, primitive); _code_window(runtime, bodies, stamps, head, clock)
        held, interpreter = _runtime_read(runtime, clock)
        try:
            command = [PYTHON, '-I', '-B', str(ROOT / DRIVER), '--worker', head, remote]
            interpreter.audit()
            process = subprocess.Popen(command, cwd=ROOT, env=_environment(), stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True, close_fds=True)
            _OWNED[0] = process, sys._getframe()
            interpreter.audit()
            stdout, stderr = _collect(process, clock)
            require(stderr == b'', 'stderr'); require(process.stdout.closed and process.stderr.closed, 'EOF')
            mapping = digest(canonical({n: digest(b) for n, b in bodies.items()}))
            packet = _packet(stdout, head, remote, mapping, runtime)
            require(type(process.returncode) is int and process.returncode == (0 if packet['status'] == 'closed_offline_candidates_only' else 2), 'exit')
            if packet['status'] == 'incomplete':
                _WORKER_NEGATIVE[0] = canonical(packet), digest(stdout)
            _guard(head, remote, clock); _code_window(runtime, bodies, stamps, head, clock)
            interpreter.audit(); held.close(); held.after_close(); interpreter.after_close(); runtime.check(); clock.check()
        finally: held.close(sys.exc_info()[1])
        runtime.close(); runtime = None; interpreter.after_close(); clock.check()
        require(_UNKNOWN[0] is False, 'cleanup')
        return packet
    finally:
        primary = sys.exc_info()[1]; failure = None
        try:
            if process is not None and process.poll() is None: _stop_owned(process)
        except BaseException as error: failure = error
        finally:
            _OWNED[0] = None
            if runtime is not None:
                try: runtime.close()
                except BaseException as error:
                    if failure is None: failure = error
        if failure is not None:
            _UNKNOWN[0] = True
            if primary is None: raise failure  # Cleanup never replaces the original refusal.


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--worker', action='store_true'); parser.add_argument('head'); parser.add_argument('remote')
    args = parser.parse_args(argv)
    try: result = worker(args.head, args.remote) if args.worker else coordinate(args.head, args.remote)
    except BaseException as error:
        result = {'schema': SCHEMA, 'status': 'incomplete', 'head': args.head, 'remote': args.remote,
            'protocol_sha256': PROTOCOL_SHA256, 'diagnostic': _failure(error, {'stage': 'coordinator'}),
            'seam_attempts': {}, 'first_denial': None, 'cleanup_failed': _UNKNOWN[0] is not False, 'authority': authority()}
    original = _WORKER_NEGATIVE[0]
    if type(original) is tuple and len(original) == 2 and result['status'] == 'incomplete':
        # Only _packet-validated, actually terminated child negatives enter
        # this latch. The original raw packet itself is never forwarded.
        prior = json.loads(original[0])
        result['validated_worker_failure'] = {'original_packet_sha256': original[1],
            'diagnostic': prior['diagnostic'], 'cleanup_failed': prior['cleanup_failed'],
            'seam_attempts': prior['seam_attempts'], 'first_denial': prior['first_denial']}
    # Only a positive needs the deadline. An expired clock is latched, so gating
    # the refusal on it too would discard the reason for that refusal.
    clock = _PUBLICATION_CLOCK[0] if result['status'] == 'closed_offline_candidates_only' else None
    try:
        if clock is not None: clock.check()
        raw = canonical(result) + b'\n'
        if clock is not None: clock.check()
        sys.stdout.buffer.write(raw); sys.stdout.buffer.flush()
        if clock is not None: clock.check()
    except BaseException: return 2  # A printed positive plus nonzero exit is never accepted.
    return 0 if result['status'] == 'closed_offline_candidates_only' else 2


_COORDINATE_CODE = coordinate.__code__
_stop_owned = _stop_factory(_COORDINATE_CODE)
if __name__ == '__main__': raise SystemExit(main())
