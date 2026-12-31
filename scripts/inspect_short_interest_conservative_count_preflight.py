"""One owned read-only count custody prerequisite; never production readmission.

The existing venv supplies pandas/pandas_market_calendars and their installed
dependencies. Their complete binary closure is NOT attested here. Repository
code is executed from registered, held, committed bytes under canonical names.
No saved packet reconstructs the original closed observation or an old process.
"""
from __future__ import annotations

import argparse
import ast
from contextlib import contextmanager
import errno
import hashlib
import importlib.abc
import importlib.machinery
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
from types import MappingProxyType

ROOT = Path('/Users/sheltonchen/Documents/Codex/2026-09-03/f/trading_agent__short_interest')
BRANCH = 'codex/strategy-short-interest'
REF = 'refs/heads/' + BRANCH
DRIVER = 'scripts/inspect_short_interest_conservative_count_preflight.py'
PYTHON = '/Users/sheltonchen/.venvs/trading_agent-py313/bin/python'
RUNTIME_REAL = '/opt/homebrew/Cellar/python@3.13/3.13.15/Frameworks/Python.framework/Versions/3.13/bin/python3.13'
RUNTIME_BYTES = 34640
RUNTIME_SHA256 = 'fdae91cd6e017f2053cd4e10457b6130e545597b12512ee4180c433ab9ba7dab'
PROOF_ROOT = '/Users/sheltonchen/Library/Application Support/CodexShortInterestCustody/native-supervision-main-20261103-v1'
ANCHOR_PATH = 'research/short_interest_etf/specs/native_main_receipt_anchor_20261103_v1.json'
ANCHOR_BYTES = 941
ANCHOR_SHA256 = '1c9d897107babae6c0054232a7611195f28640020e8c265d2a2f1c44d3886511'
ANCHOR_HEAD = 'a71d21b6a64b2a558ac32f93928dac35cb7e2d87'
CLOSED_POLICY = '18994544eb253291b7b273a87f421139b4f1cf9af478caba293062ab6b9f8189'
LIVE_POLICY = '4edb2b0f6e04c3d2c99d43c84494dbe5c2c9039bd9d522ea8184272f9edf1829'
MAIN_RECEIPT = '6295752e10b58d533ca7d69ad8b8a2598042d18365768f46d90ce939ab94849e'
MAIN_PROJECTION = '57e5e7bd8d32353be625b348f6f7a75fb12db18c6b4e2b157d71de9a6b639c4a'
CURRENT_PROOF_ROOT = '/Users/sheltonchen/Library/Application Support/CodexShortInterestCustodyEpoch20261107V2/native-supervision-main-20261107-v2'
CURRENT_ANCHOR_PATH = 'research/short_interest_etf/specs/native_main_receipt_anchor_20261107_v2.json'
CURRENT_ANCHOR_BYTES = 983
CURRENT_ANCHOR_SHA256 = '34d6af542bc7c625e4f98579b1450c778a568b327b9a2d0db5f61dccf8405e54'
CURRENT_ANCHOR_HEAD = 'a9dd0f27e14c052af444be0d0f88304ddf935994'
CURRENT_CLOSED_POLICY = 'edd46248e7a1e519aacdd42b02d051c1b8909f2d56689c431d1fdf97198a0c9f'
CURRENT_LIVE_POLICY = 'd3feeebb6faefb7fd3edb26451465c49ef251e88b3da5453b3ac06a045ff66f8'
CURRENT_MAIN_RECEIPT = '61277ebbf211090c2d25ab1bfe2442e70f317c9026f03f9ee1aca3f93a2868ba'
CURRENT_MAIN_PROJECTION = '498285dfb0f5bb970d8f38233f320356b7bc25307c1cc4e8c8dbff485d82f49e'
CURRENT_SCHEMA = 'si-conservative-count-custody-prerequisite-v4-current-main-v2'
CURRENT_PROTOCOL_SHA256 = 'be17dce427fb800778a79c26ce3933279bda0a1201fd601e344849f81a340700'
MAIN_CODE_FILES = ('data/__init__.py', 'data/hashing.py', 'scripts/short_interest_count_native_supervisor.py',
    'scripts/short_interest_count_process_supervisor.py', 'scripts/short_interest_isolated_custody_volume.py',
    'scripts/diagnose_short_interest_native_supervisor_startup.py', 'scripts/prove_short_interest_native_supervision.py',
    'scripts/short_interest_native_main_receipt.py')
OUTER = 'scripts.capture_short_interest_durable_counts'
MAX_SECONDS, CLEANUP_SECONDS, MAX_CODE, MAX_PACKET = 2400, 5, 8 * 1024 ** 2, 65536
SCHEMA = 'si-conservative-count-custody-prerequisite-v3'
PROTOCOL_SHA256 = '20225a0c2555965e4e6f9eeaebe8718b5a174a0dcb1b630b2cca13c91964dcad'
CODE_FILES = (
    'data/__init__.py',
    'data/exchange_calendar.py',
    'data/financial_primitives.py',
    'data/hashing.py',
    'ml/__init__.py',
    'ml/immutable_io.py',
    'research/__init__.py',
    'research/short_interest_etf/__init__.py',
    'research/short_interest_etf/availability.py',
    'research/short_interest_etf/contracts.py',
    'research/short_interest_etf/finra_source_qualification.py',
    'research/short_interest_etf/massive_action_supplement.py',
    'research/short_interest_etf/massive_class_denominator.py',
    'research/short_interest_etf/native_count_conservative_readmission.py',
    'research/short_interest_etf/native_count_epoch_ledger.py',
    'research/short_interest_etf/native_count_recovery_budget.py',
    'research/short_interest_etf/native_count_run13448_exposure.py',
    'research/short_interest_etf/native_dated_class_reference.py',
    'research/short_interest_etf/native_dated_identity.py',
    'research/short_interest_etf/native_grouped_market_source.py',
    'research/short_interest_etf/native_listed_venue_namespace.py',
    'research/short_interest_etf/native_parallel_count_contract.py',
    'research/short_interest_etf/native_population_class_matrix.py',
    'research/short_interest_etf/native_reported_anchor_cache.py',
    'research/short_interest_etf/native_reported_anchor_plan.py',
    'research/short_interest_etf/preregistration.py',
    'research/short_interest_etf/sharadar_actual_input_binding.py',
    'research/short_interest_etf/sharadar_companion_qualification.py',
    'research/short_interest_etf/sharadar_master_segments.py',
    'research/short_interest_etf/sharadar_native_master_index.py',
    'research/short_interest_etf/sharadar_native_observations.py',
    'research/short_interest_etf/sharadar_securities_master.py',
    'scripts/build_short_interest_native_master_offline.py',
    'scripts/capture_short_interest_bounded_count_chunk.py',
    'scripts/capture_short_interest_count_recovery.py',
    'scripts/capture_short_interest_durable_counts.py',
    'scripts/capture_short_interest_native_anchor_cache.py',
    'scripts/capture_short_interest_native_grouped_market.py',
    'scripts/capture_short_interest_native_identity.py',
    'scripts/capture_short_interest_native_parallel_counts.py',
    'scripts/capture_short_interest_native_population.py',
    'scripts/capture_short_interest_native_reported_count_round.py',
    'scripts/capture_short_interest_securities_master.py',
    'scripts/continue_short_interest_native_identity.py',
    'scripts/diagnose_short_interest_body_receipt_custody.py',
    'scripts/diagnose_short_interest_count_custody.py',
    'scripts/diagnose_short_interest_immutable_metadata.py',
    'scripts/diagnose_short_interest_isolated_immutable_metadata.py',
    'scripts/diagnose_short_interest_native_supervisor_startup.py',
    'scripts/diagnose_short_interest_new_metadata_custody.py',
    'scripts/finalize_short_interest_master_offline.py',
    'scripts/inspect_short_interest_conservative_count_preflight.py',
    'scripts/load_short_interest_count_epoch_ledger.py',
    'scripts/load_short_interest_native_class_matrix.py',
    'scripts/load_short_interest_native_identity_continuation.py',
    'scripts/preflight_short_interest_native_reported_anchors.py',
    'scripts/prove_short_interest_native_supervision.py',
    'scripts/qualify_finra_short_interest.py',
    'scripts/qualify_sharadar_companion.py',
    'scripts/qualify_short_interest_action_supplement.py',
    'scripts/read_short_interest_native_identity_continuation.py',
    'scripts/resolve_short_interest_count_run13448.py',
    'scripts/run_short_interest_body_receipt_offline.py',
    'scripts/run_short_interest_isolated_custody_offline.py',
    'scripts/short_interest_body_receipt_custody.py',
    'scripts/short_interest_body_receipt_monitor.py',
    'scripts/short_interest_body_receipt_volume.py',
    'scripts/short_interest_closed_count_chunk.py',
    'scripts/short_interest_count_checkpoint.py',
    'scripts/short_interest_count_control_custody.py',
    'scripts/short_interest_count_durable_budget.py',
    'scripts/short_interest_count_durable_transport.py',
    'scripts/short_interest_count_native_supervisor.py',
    'scripts/short_interest_count_negative_custody.py',
    'scripts/short_interest_count_process_supervisor.py',
    'scripts/short_interest_count_response_custody.py',
    'scripts/short_interest_count_response_volume.py',
    'scripts/short_interest_count_source_authority.py',
    'scripts/short_interest_count_transport_union.py',
    'scripts/short_interest_immutable_metadata.py',
    'scripts/short_interest_immutable_transition_diagnostics.py',
    'scripts/short_interest_isolated_custody_volume.py',
    'scripts/short_interest_keychain.py',
    'scripts/short_interest_lane_batch_guard.py',
    'scripts/short_interest_native_main_receipt.py',
    'scripts/short_interest_new_metadata_custody.py',
    'scripts/short_interest_recovery_diagnostics.py',
    'scripts/short_interest_recovery_transport.py',
    'scripts/short_interest_refused_count_snapshot.py',
    'scripts/short_interest_reported_anchor_cache.py',
    'scripts/short_interest_targeted_immutable_monitor.py',
    'scripts/stream_short_interest_native_identity_continuation.py',
    'scripts/verify_short_interest_native_identity_continuation.py',
)
_CODES = frozenset('arguments registration root lane Git code imports clock deadline denied packet exit stderr EOF cleanup timeout runtime upstream'.split())
_DENIED_RULES = frozenset(('command_shape', 'command_options', 'cwd', 'Git_operation', 'show_head',
    'show_path', 'ancestry_head', 'remote_form', 'status_form', 'rev_parse_form', 'show_form', 'ancestry_form',
    'audit_argv', 'audit_executable', 'audit_environment', 'direct_spawn',
    'network', 'credential_path', 'credential_reader', 'unrelated_read', 'write_open', 'metadata',
    'capture_entrypoint', 'publication_entrypoint', 'command_operation'))
_ERRNOS = {getattr(errno, name): name for name in ('EACCES', 'EPERM', 'ENOENT', 'EIO', 'EBADF', 'ENOSPC', 'EROFS', 'ELOOP', 'EINTR', 'EEXIST')}
_USED = False
_OWNED = [None]
_PUBLICATION_CLOCK = [None]
_TERMINATION_UNKNOWN = [False]
_WORKER_NEGATIVE = [None]


class PreflightRefusal(ValueError):
    pass


def require(condition, code):
    if not condition:
        raise PreflightRefusal(code)


class _PrerequisiteProfile:
    __slots__ = ()
    def __init__(self): raise PreflightRefusal('arguments')


ORIGINAL_MAIN_V1, CURRENT_MAIN_V2 = (object.__new__(_PrerequisiteProfile) for unused in range(2))


def _profile(profile=None):
    profile = ORIGINAL_MAIN_V1 if profile is None else profile
    require(profile is ORIGINAL_MAIN_V1 or profile is CURRENT_MAIN_V2, 'arguments')
    return profile


def _selected(function, *args, profile, **kwargs):
    return function(*args, **kwargs) if _profile(profile) is ORIGINAL_MAIN_V1 else function(*args, profile=profile, **kwargs)


def _binding(profile):
    if _profile(profile) is ORIGINAL_MAIN_V1:
        return (PROOF_ROOT, ANCHOR_PATH, ANCHOR_BYTES, ANCHOR_SHA256, ANCHOR_HEAD,
            MAIN_RECEIPT, MAIN_PROJECTION, LIVE_POLICY, CLOSED_POLICY)
    return (CURRENT_PROOF_ROOT, CURRENT_ANCHOR_PATH, CURRENT_ANCHOR_BYTES, CURRENT_ANCHOR_SHA256,
        CURRENT_ANCHOR_HEAD, CURRENT_MAIN_RECEIPT, CURRENT_MAIN_PROJECTION, CURRENT_LIVE_POLICY, CURRENT_CLOSED_POLICY)


def _schema(profile): return SCHEMA if _profile(profile) is ORIGINAL_MAIN_V1 else CURRENT_SCHEMA


def _protocol(profile): return PROTOCOL_SHA256 if _profile(profile) is ORIGINAL_MAIN_V1 else CURRENT_PROTOCOL_SHA256



def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False).encode()


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def _exact(value, expected):
    if type(value) is not type(expected): return False
    if type(expected) is dict:
        return set(value) == set(expected) and all(type(k) is str and _exact(value[k], v) for k, v in expected.items())
    if type(expected) in (list, tuple):
        return len(value) == len(expected) and all(_exact(a, b) for a, b in zip(value, expected))
    return value == expected


def authority():
    return {'finite_source_free_prerequisite_only': True, 'source_dispatch_authority': False,
        'source_admitted': False, 'denominator_admitted': False, 'actual_input_admitted': False,
        'ready_for_backtest': False, 'storage_creation_authority': False, 'budget_release_authority': False,
        'old_actuals_known': False, 'provider_HTTP': 0, 'credential_reads': 0, 'new_claims': 0,
        'new_STARTs': 0, 'new_charged_bytes': 0, 'outcome_looks': 0, 'QC_or_Safari': False, 'qc_attempts': 0}


def _closed_authority():
    return {'finite_source_free_observation_only': True, 'pending_USB_qualification': True,
        'source_dispatch_authority': False, 'credential_authority': False, 'claim_authority': False,
        'storage_creation_authority': False, 'budget_reservation_authority': False,
        'budget_release_authority': False, 'future_filesystem_custody_claimed': False,
        'actual_future_process_EXIT0_attested': False, 'old_process_recreated': False,
        'source_admitted': False, 'denominator_admitted': False, 'ready_for_backtest': False,
        'provider_HTTP': 0, 'credential_reads': 0, 'new_claims': 0, 'new_STARTs': 0,
        'new_charged_bytes': 0, 'outcome_looks': 0, 'qc_attempts': 0, 'QC_or_Safari': False}


def policy(profile=None):
    profile = _profile(profile)
    value = {'schema': SCHEMA, 'root': str(ROOT), 'branch': BRANCH, 'ref': REF,
        'code_files': list(CODE_FILES), 'python': PYTHON,
        'base_runtime': [RUNTIME_REAL, RUNTIME_BYTES, RUNTIME_SHA256, [3, 13, 15]], 'maximum_seconds': MAX_SECONDS,
        'cleanup_seconds': CLEANUP_SECONDS, 'maximum_packet_bytes': MAX_PACKET,
        'repository_execution': 'original_held_current_equals_committed_bytes_canonical_names_no_pyc',
        'runtime': 'existing_venv_installed_pandas_and_pandas_market_calendars_binary_closure_not_attested',
        'archive': 'original58_closed_then_one_genuine_conservative9_basis',
        'Main': 'existing_original_receipt_projection_config_and_same_mounted_proof_only_no_sudo_or_creation',
        'Main_read_root': PROOF_ROOT,
        'Main_anchor': [ANCHOR_PATH, ANCHOR_BYTES, ANCHOR_SHA256, ANCHOR_HEAD, list(MAIN_CODE_FILES)],
        'original_bindings': [CLOSED_POLICY, LIVE_POLICY, MAIN_RECEIPT, MAIN_PROJECTION],
        'closure': 'original_preflight_terminal_after_Main_code_exits_then_original_closed_factory',
        'child': 'one_fixed_command_original_owned_session_wait0_both_EOF_stderr0',
        'cleanup': 'only_original_still_live_verified_group_no_arbitrary_descendant_absence_claim',
        'seams': 'provider_DNS_credentials_capture_publication_and_persistent_mutations_denied',
        'first_denial': 'closed_literal_first_rule_latched_independently_of_untouched_original_failure',
        'denied_rule_catalogue': sorted(_DENIED_RULES),
        'optionless_remote': ['ls-remote', 'origin', REF],
        'native_guard_remote': ['ls-remote', '--refs', 'origin', REF],
        'authority': authority()}
    if profile is ORIGINAL_MAIN_V1: return value
    selected = _binding(profile)
    return {**value, 'schema': _schema(profile), 'Main_profile': 'current-main-v2',
        'Main_read_root': selected[0], 'Main_anchor': [*selected[1:5], list(MAIN_CODE_FILES)],
        'original_bindings': [selected[8], selected[7], selected[5], selected[6]]}


def registered(profile=None):
    require(CODE_FILES == tuple(sorted(set(CODE_FILES))) and DRIVER in CODE_FILES
        and len(CODE_FILES) == 93 and digest(canonical(policy(profile))) == _protocol(profile), 'registration')


class _Clock:
    def __init__(self, seconds=MAX_SECONDS):
        self.begin = self.previous = time.monotonic()
        self.seconds = seconds
    def check(self):
        now = time.monotonic()
        require(type(now) in (float, int) and math.isfinite(now)
            and 0 <= self.begin <= self.previous <= now, 'clock')
        require(now - self.begin <= self.seconds, 'deadline')
        self.previous = now
        return self.seconds - (now - self.begin)


def _environment():
    return {'PATH': '/usr/bin:/bin', 'LC_ALL': 'C', 'GIT_OPTIONAL_LOCKS': '0',
        'GIT_TERMINAL_PROMPT': '0', 'GIT_CONFIG_NOSYSTEM': '1', 'PYTHONDONTWRITEBYTECODE': '1'}


def _git(args, clock):
    clock.check()
    result = subprocess.run(['/usr/bin/git', '-c', 'credential.helper=', '-c', 'core.fsmonitor=false',
        '-c', 'core.hooksPath=/dev/null', *args], cwd=ROOT, env=_environment(),
        stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        timeout=min(30, max(.001, clock.check())), check=False)
    require(result.returncode == 0 and result.stderr == b'' and len(result.stdout) <= MAX_CODE, 'Git')
    clock.check()
    return result.stdout


def _guard(head, remote, clock):
    require(type(head) is str and type(remote) is str
        and re.fullmatch('[0-9a-f]{40}', head) and re.fullmatch('[0-9a-f]{40}', remote), 'arguments')
    require(ROOT.resolve() == ROOT and Path.cwd().resolve() == ROOT, 'root')
    require(_git(['rev-parse', '--show-toplevel'], clock) == (str(ROOT) + '\n').encode()
        and _git(['branch', '--show-current'], clock) == (BRANCH + '\n').encode()
        and _git(['rev-parse', 'HEAD'], clock) == (head + '\n').encode()
        and _git(['status', '--porcelain=v1', '--untracked-files=all'], clock) == b''
        and _git(['rev-parse', 'refs/remotes/origin/' + BRANCH], clock) == (remote + '\n').encode()
        and _git(['ls-remote', '--exit-code', '--refs', 'origin', REF], clock) == (remote + '\t' + REF + '\n').encode(), 'lane')


def _stamp(info):
    return (info.st_dev, info.st_ino, info.st_uid, info.st_gid, info.st_mode,
        info.st_nlink, info.st_size, info.st_mtime_ns, info.st_ctime_ns, getattr(info, 'st_flags', 0))


class _Code:
    """Original nofollow code descriptors; all working bytes must equal Git."""
    def __init__(self, head, clock, *, profile=None):
        self.profile = _profile(profile); binding = _binding(self.profile)
        self.rows, self.head, self.clock, self.closed = {}, head, clock, False
        try:
            for name in (*CODE_FILES, binding[1]):
                path = ROOT / name
                require(path.resolve() == path, 'code')
                fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
                info = os.fstat(fd)
                self.rows[name] = fd, _stamp(info), b''
                require(stat.S_ISREG(info.st_mode) and info.st_uid == os.getuid()
                    and info.st_nlink == 1 and not stat.S_IMODE(info.st_mode) & 0o022
                    and 0 <= info.st_size <= MAX_CODE, 'code')
                raw = os.read(fd, MAX_CODE + 1)
                require(raw == _git(['show', head + ':' + name], clock), 'code')
                if name == binding[1]:
                    require(len(raw) == binding[2] and digest(raw) == binding[3]
                        and json.loads(raw)['runtime_head'] == binding[4], 'code')
                self.rows[name] = fd, _stamp(info), raw
            self.audit()
        except BaseException:
            try: self.close()
            except BaseException: pass
            raise
    def audit(self):
        require(not self.closed, 'code')
        for name, (fd, original, raw) in self.rows.items():
            self.clock.check()
            path = ROOT / name
            require(path.resolve() == path and _stamp(os.fstat(fd)) == _stamp(path.lstat()) == original, 'code')
            os.lseek(fd, 0, os.SEEK_SET)
            require(os.read(fd, MAX_CODE + 1) == raw == _git(['show', self.head + ':' + name], self.clock), 'code')
            require(_stamp(os.fstat(fd)) == _stamp(path.lstat()) == original, 'code')
    def close(self):
        if self.closed: return
        self.closed = True
        first = None
        for fd, unused, raw in self.rows.values():
            try: os.close(fd)
            except OSError as error:
                if first is None: first = error
        if first is not None: raise first
    def after_close(self):
        require(self.closed, 'cleanup')
        for name, (unused, original, raw) in self.rows.items():
            path = ROOT / name
            require(path.resolve() == path and _stamp(path.lstat()) == original, 'code')
        self.clock.check()


class _Graph(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    def __init__(self, bodies):
        require(type(bodies) is dict and all(type(name) is str and type(raw) is bytes for name, raw in bodies.items()), 'imports')
        self.bodies = MappingProxyType(dict(bodies))
        self.names = {name[:-3].replace('/', '.'): name for name in bodies if not name.endswith('/__init__.py')}
        self.names.update({name[:-12].replace('/', '.'): name for name in bodies if name.endswith('/__init__.py')})
        self.roots = frozenset(('data', 'ml', 'research', 'scripts'))
        require(not any(name.split('.')[0] in self.roots for name in sys.modules), 'imports')
    def find_spec(self, fullname, path=None, target=None):
        if fullname.split('.')[0] not in self.roots: return None
        if fullname == 'scripts':
            spec = importlib.machinery.ModuleSpec(fullname, None, is_package=True)
            spec.submodule_search_locations = []
            return spec
        require(fullname in self.names, 'imports')
        name = self.names[fullname]
        return importlib.machinery.ModuleSpec(fullname, self, origin=str(ROOT / name), is_package=name.endswith('/__init__.py'))
    def create_module(self, spec): return None
    def exec_module(self, module):
        name = self.names[module.__name__]
        module.__file__ = str(ROOT / name)
        if name.endswith('/__init__.py'): module.__path__ = []
        exec(compile(self.bodies[name], module.__file__, 'exec', dont_inherit=True), module.__dict__)


def _historical_heads(bodies, head, remote, *, profile=None):
    heads = {head, remote, _binding(profile)[4]}
    for raw in bodies.values():
        for node in ast.walk(ast.parse(raw)):
            if isinstance(node, ast.Constant) and type(node.value) is str and re.fullmatch('[0-9a-f]{40}', node.value):
                heads.add(node.value)
    return frozenset(heads)


def _git_allowed(args, heads, current_head, *, profile=None):
    return _git_denied_rule(args, heads, current_head, profile=profile) is None


def _git_denied_rule(args, heads, current_head, *, profile=None):
    profile = _profile(profile); selected = _binding(profile)
    args = tuple(args)
    fixed = {('rev-parse', '--show-toplevel'), ('branch', '--show-current'), ('rev-parse', 'HEAD'),
        ('rev-parse', 'refs/remotes/origin/' + BRANCH), ('status', '--porcelain'),
        ('status', '--porcelain=v1', '--untracked-files=all'),
        ('status', '--porcelain=v2', '--branch', '--no-ahead-behind', '--untracked-files=all'),
        ('ls-remote', '--exit-code', '--refs', 'origin', REF), ('ls-remote', '--exit-code', 'origin', REF),
        ('ls-remote', 'origin', REF), ('ls-remote', '--refs', 'origin', REF)}
    if args in fixed: return None
    if args and args[0] == 'show' and len(args) != 2: return 'show_form'
    if len(args) == 2 and args[0] == 'show':
        commit, separator, path = args[1].partition(':')
        if not separator: return 'show_path'
        if commit == ANCHOR_HEAD: return None if path in MAIN_CODE_FILES else 'show_path'
        if commit == CURRENT_ANCHOR_HEAD:
            return None if profile is CURRENT_MAIN_V2 and path in MAIN_CODE_FILES else 'show_head'
        if path in {ANCHOR_PATH, CURRENT_ANCHOR_PATH}:
            if path != selected[1]: return 'show_path'
            return None if commit == current_head else 'show_head'
        if commit not in heads: return 'show_head'
        return None if path in CODE_FILES else 'show_path'
    if len(args) == 4 and args[:2] == ('merge-base', '--is-ancestor'):
        return None if args[2] in heads and args[3] in heads else 'ancestry_head'
    if args and args[0] in {'ls-remote', 'status', 'rev-parse', 'merge-base'}:
        return {'ls-remote': 'remote_form', 'status': 'status_form', 'rev-parse': 'rev_parse_form',
            'merge-base': 'ancestry_form'}[args[0]]
    return 'Git_operation'


def _install_denials(heads, current_head, *, profile=None):
    profile = _profile(profile)
    counters = {name: 0 for name in ('network', 'credentials', 'capture', 'publication', 'persistent_mutation', 'subprocess', 'unrelated_read')}
    first_rule = None
    def first_denied_rule(): return first_rule
    def denied(kind, rule):
        nonlocal first_rule
        require(type(rule) is str and rule in _DENIED_RULES, 'registration')
        if first_rule is None: first_rule = rule
        counters[kind] += 1
        raise PreflightRefusal('denied')
    def command_policy(command, cwd):
        if type(command) not in (list, tuple) or not command or not all(type(x) is str for x in command): denied('subprocess', 'command_shape')
        values = list(command)
        while len(values) > 2 and values[1] == '-c' and values[2] in ('credential.helper=', 'core.fsmonitor=false', 'core.hooksPath=/dev/null'):
            del values[1:3]
        if cwd not in (ROOT, str(ROOT)): denied('subprocess', 'cwd')
        if values[0] in ('git', '/usr/bin/git'):
            rule = _selected(_git_denied_rule, values[1:], heads, current_head, profile=profile)
            if rule is not None: denied('subprocess', rule)
            return ['/usr/bin/git', '-c', 'credential.helper=', '-c', 'core.fsmonitor=false',
                '-c', 'core.hooksPath=/dev/null', *values[1:]]
        if values == ['/usr/bin/hdiutil', 'info', '-plist']: return values
        denied('subprocess', 'command_operation')
    # Canonical Main binds the Popen class and its actual wait/poll methods
    # when imported. Keep that type while mediating constructor calls.
    original_init = subprocess.Popen.__init__
    def guarded_init(self, command, *args, **kwargs):
        if args or kwargs.get('shell', False) or kwargs.get('executable') is not None: denied('subprocess', 'command_options')
        approved = command_policy(command, kwargs.get('cwd'))
        # This replaces explicit legacy environments too; no config file is edited.
        kwargs['env'] = _environment()
        original_init(self, approved, **kwargs)
    def hook(event, args):
        if event.startswith('socket.') and event not in ('socket.gethostname',): denied('network', 'network')
        if event == 'open':
            path, mode, flags = args
            if type(path) is bytes: path = os.fsdecode(path)  # A bytes path is the same read.
            if type(path) is str and '/Library/Keychains/' in path: denied('credentials', 'credential_path')
            # The registered Main mount is beneath PROOF_ROOT, never a USB root.
            if type(path) is str and path.startswith('/Volumes/'): denied('unrelated_read', 'unrelated_read')
            if (type(flags) is int and flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND)
                    or type(mode) is str and any(x in mode for x in 'wax+')) and path != os.devnull:
                denied('persistent_mutation', 'write_open')
        if event in {'os.remove', 'os.rename', 'os.rmdir', 'os.mkdir', 'os.chmod', 'os.chown', 'os.chflags',
                'os.utime', 'os.truncate', 'os.link', 'os.symlink', 'os.setxattr', 'os.removexattr'}: denied('persistent_mutation', 'metadata')
        if event in {'os.system', 'os.exec', 'os.posix_spawn', 'pty.spawn'}: denied('subprocess', 'direct_spawn')
        if event == 'subprocess.Popen':
            executable, command, cwd, env = args
            approved = command_policy(command, cwd)
            if command != approved: denied('subprocess', 'audit_argv')
            if executable != approved[0]: denied('subprocess', 'audit_executable')
            if not _exact(env, _environment()): denied('subprocess', 'audit_environment')
    subprocess.Popen.__init__ = guarded_init
    sys.addaudithook(hook)
    return counters, denied, first_denied_rule


def _block_calls(denied, modules=None):
    """No original readonly constructor or custody reader is replaced."""
    modules = sys.modules if modules is None else modules
    def block(kind):
        rule = {'credentials': 'credential_reader', 'capture': 'capture_entrypoint', 'publication': 'publication_entrypoint'}[kind]
        return lambda *args, **kwargs: denied(kind, rule)
    for name, module in tuple(modules.items()):
        if not name.startswith(('scripts.', 'research.short_interest_etf.')): continue
        for attr in ('read_named_keychain', '_validate_keychain', '_read_credentials', 'read_credentials', '_read_key'):
            if hasattr(module, attr): setattr(module, attr, block('credentials'))
        if name.startswith('scripts.capture_'):
            for attr in ('run_registered', 'main', '_run_cli', 'capture_chunk', '_capture_chunk', '_prepare_registered_source_lease'):
                if hasattr(module, attr): setattr(module, attr, block('capture'))
    owner = modules['scripts.continue_short_interest_native_identity']._OwnedOutput
    owner.publish = block('publication')
    modules['scripts.short_interest_count_response_volume'].prepare_registered_volume = block('capture')
    modules['scripts.short_interest_count_durable_budget'].open_durable_count_budget = block('capture')


def _compose(outer, head, remote, manifest, state, *, profile=None):
    profile = _profile(profile)
    state['stage'] = 'archive'
    token = outer.load_registered_closed_archive(ROOT, runtime_head=head, actual_remote=remote,
        complete_code_manifest={name: manifest[name] for name in outer.archive_loader.code_paths()})
    state['stage'] = 'basis'
    basis = outer.freeze_conservative_recovery_from_archive(token)
    state['stage'] = 'Main_preflight'
    selection = {} if profile is ORIGINAL_MAIN_V1 else {'main_profile': outer.CURRENT_MAIN_V2}
    with outer.prepare_conservative_count_preflight(token, basis, **selection, root=ROOT,
            runtime_head=head, actual_remote=remote,
            complete_code_manifest={name: manifest[name] for name in outer.conservative_preflight_code_paths()}) as candidate:
        candidate.public_summary()
    state['stage'] = 'closed_factory'
    closed = outer.freeze_closed_conservative_count_observation(candidate)
    summary = closed.public_summary()
    require(_exact(outer.closed_conservative_preflight_authority(), _closed_authority()), 'registration')
    _closed_summary(summary, head, remote, profile=profile)
    return summary


def _closed_summary(summary, head, remote, *, profile=None):
    profile = _profile(profile); selected = _binding(profile)
    tags = set() if profile is ORIGINAL_MAIN_V1 else {'Main_profile', 'Main_creator_head', 'Main_anchor_sha256'}
    hashes = {'policy_sha256', 'live_preflight_policy_sha256', 'basis_sha256', 'plan_sha256',
        'Main_receipt_sha256', 'Main_projection_sha256', 'Main_report_sha256', 'code_identity_sha256', 'code_manifest_sha256'}
    require(type(summary) is dict and set(summary) == hashes | tags | {'schema', 'status', 'context_closure', 'runtime_head', 'actual_remote', 'authority'}
        and all(type(summary[name]) is str and re.fullmatch('[0-9a-f]{64}', summary[name]) for name in hashes)
        and summary['schema'] == ('si-closed-conservative-count-preflight-observation-v1' if profile is ORIGINAL_MAIN_V1 else 'si-closed-conservative-count-preflight-observation-v2')
        and summary['status'] == 'closed_finite_source_free_observation'
        and summary['context_closure'] == 'Main_and_code_contexts_closed'
        and summary['runtime_head'] == head and summary['actual_remote'] == remote
        and summary['policy_sha256'] == selected[8] and summary['live_preflight_policy_sha256'] == selected[7]
        and summary['Main_receipt_sha256'] == selected[5] and summary['Main_projection_sha256'] == selected[6]
        and (profile is ORIGINAL_MAIN_V1 or summary['Main_profile'] == 'current-main-v2'
            and summary['Main_creator_head'] == selected[4] and summary['Main_anchor_sha256'] == selected[3])
        and _exact(summary['authority'], _closed_authority()), 'packet')


def _failure(error, state, outer=None):
    fixed = {'category': 'unknown_local_error', 'contract_code': None,
        'errno_name': _ERRNOS.get(OSError.errno.__get__(error, OSError)) if isinstance(error, OSError) else None}
    args = BaseException.args.__get__(error, BaseException)
    if type(error) is PreflightRefusal and len(args) == 1 and type(args[0]) is str and args[0] in _CODES:
        fixed.update(category='local_contract_refusal', contract_code=args[0])
    elif outer is not None:
        families = ((outer.archive_loader, ('CountEpochLoaderRefusal', '_StageFailure')),
            (outer.native_main, ('NativeMainReceiptRefusal',)), (outer.native_main.p, ('SupervisionRefusal',)),
            (outer.conservative, ('ConservativeReadmissionRefusal',)), (outer, ('DurableCountCaptureRefusal',)),
            (outer.transport, ('CountTransportRefusal',)), (outer.controls, ('CountControlRefusal',)),
            (outer.responses, ('CountResponseRefusal',)), (outer.storage, ('CountResponseVolumeRefusal',)),
            (outer.reader, ('ClosedCountChunkRefusal',)), (outer.accounting, ('DurableCountBudgetRefusal',)),
            (outer.negative, ('NegativePreservationRefusal',)), (outer.transport_union, ('CountTransportUnionRefusal',)),
            (outer.checkpoints, ('CountCheckpointRefusal',)), (outer.source_scope, ('CountSourceAuthorityRefusal',)))
        for module, names in families:
            if any(type(error) is getattr(module, name, None) for name in names):
                # Original functions project fixed fields; never format the exception.
                summary = getattr(module, 'failure_summary', None)
                if callable(summary): fixed = summary(error)
                break
        else:
            fixed = outer.transport.failure_summary(error)
        if 'category' not in fixed:
            fixed = {'category': 'local_contract_refusal' if fixed.get('contract_code') or fixed.get('upstream_contract_code') else 'unknown_local_error', **fixed}
    return {'stage': state['stage'], 'fixed_diagnostic': fixed}


def worker(head, remote, *, profile=None):
    global _USED
    profile = _profile(profile)
    require(not _USED, 'arguments'); _USED = True
    state, code, outer, graph = {'stage': 'registration'}, None, None, None
    counters = {}
    first_denied_rule = lambda: None
    clock = _Clock()
    _PUBLICATION_CLOCK[0] = clock
    try:
        _selected(registered, profile=profile); _guard(head, remote, clock)
        state['stage'] = 'committed_code'
        code = _selected(_Code, head, clock, profile=profile); bodies = {name: row[2] for name, row in code.rows.items() if name in CODE_FILES}
        mapping = {name: digest(raw) for name, raw in bodies.items()}
        counters, denied, first_denied_rule = _selected(_install_denials, _historical_heads(bodies, head, remote, profile=profile), head, profile=profile)
        graph = _Graph(bodies); sys.meta_path.insert(0, graph)
        state['stage'] = 'canonical_imports'
        outer = __import__(OUTER, fromlist=['_unused'])
        require(set(outer.conservative_preflight_code_paths()) == set(CODE_FILES) - {DRIVER}, 'imports')
        _block_calls(denied)
        summary = _selected(_compose, outer, head, remote, mapping, state, profile=profile)
        state['stage'] = 'terminal_code'
        code.audit(); _guard(head, remote, clock)
        code.close(); code.after_close(); code = None
        clock.check(); require(all(x == 0 for x in counters.values()) and first_denied_rule() is None, 'denied')
        return {'schema': _schema(profile), 'status': 'closed_readonly_prerequisite', 'head': head, 'remote': remote,
            'protocol_sha256': _protocol(profile), 'code_mapping_sha256': digest(canonical(mapping)),
            'closed_observation_sha256': digest(canonical(summary)), 'closed_observation': summary,
            'seam_attempts': counters, 'first_denied_rule': first_denied_rule(), 'authority': authority()}
    except BaseException as error:
        diagnostic = _failure(error, state, outer)
        # Preserve the primary fixed cause even if local FD cleanup also refuses.
        cleanup = False
        if code is not None:
            try: code.close()
            except BaseException: cleanup = True
        value = {'schema': _schema(profile), 'status': 'refused_readonly_prerequisite', 'head': head, 'remote': remote,
            'protocol_sha256': _protocol(profile), 'diagnostic': diagnostic,
            'cleanup_failed': cleanup, 'seam_attempts': counters,
            'first_denied_rule': first_denied_rule(), 'authority': authority()}
        _WORKER_NEGATIVE[0] = value
        return value


def _stop_live_group(process, clock):
    """Only this still-live owned Popen leader; never adopt another process."""
    row = _OWNED[0]
    require(type(row) is tuple and len(row) == 4 and row[0] is process
        and row[1].f_code is coordinate.__code__ and row[1].f_globals is globals()
        and row[1].f_locals.get('process') is process and row[1].f_locals.get('command') is row[2], 'cleanup')
    if process.poll() is not None: return False
    clock.check()
    require(type(process.pid) is int and process.pid > 0 and os.getpgid(process.pid) == process.pid, 'cleanup')
    if process.poll() is not None: return False
    os.killpg(process.pid, signal.SIGTERM)
    try: process.wait(timeout=max(.001, min(CLEANUP_SECONDS / 2, clock.check())))
    except subprocess.TimeoutExpired:
        if process.poll() is None and os.getpgid(process.pid) == process.pid:
            os.killpg(process.pid, signal.SIGKILL)
        try: process.wait(timeout=max(.001, clock.check()))
        except subprocess.TimeoutExpired: raise PreflightRefusal('timeout') from None
    return True


def _collect(process, clock):
    selector = selectors.DefaultSelector(); chunks = {name: bytearray() for name in ('stdout', 'stderr')}
    try:
        for name in chunks: selector.register(getattr(process, name), selectors.EVENT_READ, name)
        while selector.get_map():
            require(clock.check() > CLEANUP_SECONDS, 'timeout')
            for key, unused in selector.select(timeout=min(.1, max(.001, clock.check()))):
                raw = os.read(key.fileobj.fileno(), 8192)
                if not raw:
                    selector.unregister(key.fileobj); key.fileobj.close(); continue
                chunks[key.data].extend(raw)
                require(len(chunks[key.data]) <= (MAX_PACKET if key.data == 'stdout' else 4096), 'packet')
            clock.check()
        remaining = clock.check()
        require(remaining > CLEANUP_SECONDS, 'timeout')
        try: process.wait(timeout=max(.001, remaining - CLEANUP_SECONDS))
        except subprocess.TimeoutExpired: raise PreflightRefusal('timeout') from None
        return bytes(chunks['stdout']), bytes(chunks['stderr'])
    finally: selector.close()


def _diagnostic_shape(value):
    require(type(value) is dict and set(value) == {'stage', 'fixed_diagnostic'}
        and type(value['stage']) is str and value['stage'] in {'registration', 'committed_code', 'canonical_imports',
            'archive', 'basis', 'Main_preflight', 'closed_factory', 'terminal_code', 'coordinator'}, 'packet')
    fields = value['fixed_diagnostic']
    require(type(fields) is dict and {'category', 'contract_code', 'errno_name'} <= set(fields)
        and set(fields) <= {'stage', 'category', 'contract_code', 'errno_name', 'native_contract_code',
            'upstream_contract_code', 'mismatching_fields', 'held_field_observation', 'component',
            'comparison_relation', 'creation_manifest_sha256'}, 'packet')
    for name, item in fields.items():
        if name == 'held_field_observation':
            if item is None: continue
            require(type(item) is dict and set(item) == {'component', 'mismatch_fields', 'observation'}
                and item['observation'] == 'original_failed_stat_result_only'
                and type(item['component']) is str and re.fullmatch('[A-Za-z0-9_]{1,128}', item['component']), 'packet')
            name, item = 'mismatching_fields', item['mismatch_fields']
        if name == 'mismatching_fields':
            require(type(item) is list and len(item) <= 16 and all(type(x) is str
                and x in {'dev', 'ino', 'uid', 'gid', 'mode', 'fullmode', 'permissions', 'type', 'regular',
                    'nlink', 'size', 'mtime_ns', 'ctime_ns', 'flags', 'rdev'} for x in item), 'packet')
        elif name == 'creation_manifest_sha256' and item is not None:
            require(type(item) is str and re.fullmatch('[0-9a-f]{64}', item), 'packet')
        elif item is not None:
            require(type(item) is str and re.fullmatch('[A-Za-z0-9_]{1,128}', item), 'packet')


def _packet(raw, head, remote, mapping, *, profile=None):
    profile = _profile(profile)
    require(type(raw) is bytes and 0 < len(raw) <= MAX_PACKET and raw.endswith(b'\n'), 'packet')
    try: value = json.loads(raw)
    except (ValueError, UnicodeError): raise PreflightRefusal('packet') from None
    require(type(value) is dict and canonical(value) + b'\n' == raw and value.get('schema') == _schema(profile)
        and value.get('head') == head and value.get('remote') == remote
        and value.get('protocol_sha256') == _protocol(profile) and _exact(value.get('authority'), authority()), 'packet')
    require(value.get('status') in ('closed_readonly_prerequisite', 'refused_readonly_prerequisite'), 'packet')
    base = {'schema', 'status', 'head', 'remote', 'protocol_sha256', 'seam_attempts', 'first_denied_rule', 'authority'}
    require(value.get('first_denied_rule') is None or type(value.get('first_denied_rule')) is str
        and value['first_denied_rule'] in _DENIED_RULES, 'packet')
    seams = {name: 0 for name in ('network', 'credentials', 'capture', 'publication', 'persistent_mutation', 'subprocess', 'unrelated_read')}
    require(type(value['seam_attempts']) is dict and set(value['seam_attempts']) <= set(seams)
        and all(type(v) is int and 0 <= v <= 2 ** 31 for v in value['seam_attempts'].values()), 'packet')
    if value['status'] == 'closed_readonly_prerequisite':
        require(set(value) == base | {'code_mapping_sha256', 'closed_observation_sha256', 'closed_observation'}
            and _exact(value['seam_attempts'], seams)
            and value['first_denied_rule'] is None
            and value['code_mapping_sha256'] == digest(canonical(mapping))
            and value['closed_observation_sha256'] == digest(canonical(value['closed_observation'])), 'packet')
        _closed_summary(value['closed_observation'], head, remote, profile=profile)
        preflight = tuple(sorted((name, sha) for name, sha in mapping.items() if name != DRIVER))
        require(value['closed_observation']['code_manifest_sha256'] == digest(canonical(preflight))
            and value['closed_observation']['code_identity_sha256'] == digest(canonical({'git_commit': head,
                'files': [{'path': n, 'sha256': s} for n, s in preflight]})), 'packet')
    else:
        require(set(value) == base | {'diagnostic', 'cleanup_failed'} and type(value['cleanup_failed']) is bool, 'packet')
        require((value['first_denied_rule'] is None) == (not any(value['seam_attempts'].values())), 'packet')
        _diagnostic_shape(value['diagnostic'])
    return value


def coordinate(head, remote, *, profile=None):
    global _USED
    profile = _profile(profile)
    require(not _USED, 'arguments'); _USED = True
    clock = _Clock(); process = None
    _PUBLICATION_CLOCK[0] = clock
    _selected(registered, profile=profile); _guard(head, remote, clock)
    with _selected(_driver_context, head, clock, profile=profile) as mapping:
        try:
            command = [PYTHON, '-I', '-B', str(ROOT / DRIVER), '--worker', head, remote]
            if profile is CURRENT_MAIN_V2: command += ['--profile', 'current-main-v2']
            process = subprocess.Popen(command, cwd=ROOT, env=_environment(), stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True, close_fds=True)
            _OWNED[0] = process, sys._getframe(), command, object()
            stdout, stderr = _collect(process, clock)
            require(stderr == b'', 'stderr')
            require(process.stdout.closed and process.stderr.closed, 'EOF')
            packet = _packet(stdout, head, remote, mapping, profile=profile)
            require(type(process.returncode) is int and process.returncode == (0 if packet['status'] == 'closed_readonly_prerequisite' else 2), 'exit')
            if packet['status'] == 'refused_readonly_prerequisite': _WORKER_NEGATIVE[0] = packet
            _guard(head, remote, clock); clock.check()
            result = {'schema': _schema(profile) + '-owned-terminal', 'status': packet['status'],
                'actual_child_exit': process.returncode, 'both_pipe_EOF': True, 'stderr_bytes': 0,
                'original_worker_packet_sha256': digest(stdout), 'worker': packet, 'authority': authority()}
        finally:
            if process is not None:
                try:
                    if process.poll() is None: _stop_live_group(process, clock)
                    require(process.poll() is not None, 'cleanup')
                    for pipe in (process.stdout, process.stderr):
                        if pipe is not None and not pipe.closed: pipe.close()
                except BaseException:
                    _TERMINATION_UNKNOWN[0] = True
                    raise
            _OWNED[0] = None
    clock.check()
    raw = canonical(result)
    clock.check()  # Serialization is included, never publish a stale positive.
    require(len(raw) <= MAX_PACKET, 'packet')
    return result


@contextmanager
def _driver_context(head, clock, *, profile=None):
    code = _selected(_Code, head, clock, profile=_profile(profile))
    primary, fd = None, None
    try:
        require(sys.version_info[:3] == (3, 13, 15) and sys.executable == PYTHON, 'runtime')
        invocation = _stamp(Path(PYTHON).lstat())
        runtime = Path(PYTHON).resolve(strict=True)
        require(str(runtime) == RUNTIME_REAL, 'runtime')
        fd = os.open(runtime, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        info = os.fstat(fd); pin = _stamp(info)
        require(stat.S_ISREG(info.st_mode) and info.st_uid in (0, os.getuid())
            and not stat.S_IMODE(info.st_mode) & 0o022 and info.st_size == RUNTIME_BYTES
            and digest(os.read(fd, RUNTIME_BYTES + 1)) == RUNTIME_SHA256, 'runtime')
        yield {name: digest(row[2]) for name, row in code.rows.items() if name in CODE_FILES}
        code.audit()
        os.lseek(fd, 0, os.SEEK_SET)
        require(Path(PYTHON).resolve(strict=True) == runtime
            and _stamp(Path(PYTHON).lstat()) == invocation
            and _stamp(os.fstat(fd)) == _stamp(runtime.stat()) == pin
            and digest(os.read(fd, RUNTIME_BYTES + 1)) == RUNTIME_SHA256, 'runtime')
    except BaseException as error:
        primary = error
        raise
    finally:
        try:
            if fd is not None: os.close(fd)
            code.close(); code.after_close()
            if primary is None:
                require(_stamp(runtime.stat()) == pin and _stamp(Path(PYTHON).lstat()) == invocation, 'runtime')
        except BaseException:
            if primary is None: raise


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--worker', action='store_true')
    parser.add_argument('--profile', choices=('current-main-v2',))
    parser.add_argument('head'); parser.add_argument('remote')
    args = parser.parse_args(argv)
    profile = ORIGINAL_MAIN_V1 if args.profile is None else CURRENT_MAIN_V2
    try:
        value = _selected(worker if args.worker else coordinate, args.head, args.remote, profile=profile)
        raw = canonical(value)
        clock = _PUBLICATION_CLOCK[0]
        require(type(clock) is _Clock, 'clock'); clock.check()
        sys.stdout.write(raw.decode() + '\n'); sys.stdout.flush()
        clock.check()  # Nonzero terminal exit vetoes any packet whose flush exceeded the window.
        return 0 if value['status'] == 'closed_readonly_prerequisite' else 2
    except BaseException as error:
        value = {'schema': _schema(profile) + '-owned-terminal', 'status': 'incomplete',
            'diagnostic': _failure(error, {'stage': 'coordinator'}),
            'termination_unknown': _TERMINATION_UNKNOWN[0], 'authority': authority()}
        if _WORKER_NEGATIVE[0] is not None: value['prior_original_worker_refusal'] = _WORKER_NEGATIVE[0]
        print(canonical(value).decode(), flush=True)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
