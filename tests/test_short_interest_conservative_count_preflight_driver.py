"""Fabricated composition/lifecycle regressions; never open actual source evidence."""
import copy
from contextlib import contextmanager
import io
import json
import os
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

import pytest

from scripts import inspect_short_interest_conservative_count_preflight as d

HEAD, REMOTE = 'a' * 40, 'b' * 40


@pytest.fixture(autouse=True)
def unspent(monkeypatch):
    monkeypatch.setattr(d, '_USED', False)
    monkeypatch.setattr(d, '_OWNED', [None])
    monkeypatch.setattr(d, '_PUBLICATION_CLOCK', [None])
    monkeypatch.setattr(d, '_TERMINATION_UNKNOWN', [False])
    monkeypatch.setattr(d, '_WORKER_NEGATIVE', [None])


def summary(mapping, profile=None):
    profile = d._profile(profile); selected = d._binding(profile)
    preflight = tuple(sorted((n, s) for n, s in mapping.items() if n != d.DRIVER))
    value = {'schema': 'si-closed-conservative-count-preflight-observation-v1' if profile is d.ORIGINAL_MAIN_V1 else 'si-closed-conservative-count-preflight-observation-v2',
        'status': 'closed_finite_source_free_observation', 'context_closure': 'Main_and_code_contexts_closed',
        'policy_sha256': selected[8], 'live_preflight_policy_sha256': selected[7],
        'basis_sha256': '3' * 64, 'plan_sha256': '4' * 64, 'Main_receipt_sha256': selected[5],
        'Main_projection_sha256': selected[6], 'Main_report_sha256': '7' * 64,
        'code_manifest_sha256': d.digest(d.canonical(preflight)),
        'code_identity_sha256': d.digest(d.canonical({'git_commit': HEAD,
            'files': [{'path': n, 'sha256': s} for n, s in preflight]})),
        'runtime_head': HEAD, 'actual_remote': REMOTE, 'authority': d._closed_authority()}
    return value if profile is d.ORIGINAL_MAIN_V1 else {**value, 'Main_profile': 'current-main-v2',
        'Main_creator_head': selected[4], 'Main_anchor_sha256': selected[3]}


def packet(mapping, profile=None):
    closed = summary(mapping, profile)
    return {'schema': d._schema(profile), 'status': 'closed_readonly_prerequisite', 'head': HEAD, 'remote': REMOTE,
        'protocol_sha256': d._protocol(profile), 'code_mapping_sha256': d.digest(d.canonical(mapping)),
        'closed_observation_sha256': d.digest(d.canonical(closed)), 'closed_observation': closed,
        'seam_attempts': dict.fromkeys(('network', 'credentials', 'capture', 'publication',
            'persistent_mutation', 'subprocess', 'unrelated_read'), 0), 'first_denied_rule': None, 'authority': d.authority()}


def test_registration_exact_repository_and_runtime_catalogue():
    from scripts import capture_short_interest_durable_counts as outer
    d.registered()
    assert set(d.CODE_FILES) == set(outer.conservative_preflight_code_paths()) | {d.DRIVER}
    assert len(d.CODE_FILES) == 93
    assert set(outer.archive_loader.code_paths()) <= set(d.CODE_FILES)
    assert d._exact(d._closed_authority(), outer.closed_conservative_preflight_authority())
    assert d.MAX_SECONDS == 2400 and outer.MAXIMUM_PREFLIGHT_SECONDS == 300
    assert outer.archive_loader.MAXIMUM_SECONDS == 1800
    assert d.RUNTIME_BYTES == 34640 and d.RUNTIME_SHA256.startswith('fdae91cd')
    assert d.PYTHON.endswith('/.venvs/trading_agent-py313/bin/python')
    assert 'binary_closure_not_attested' in d.policy()['runtime']


def fabricated_outer(mapping, events, fail_exit=False, mutate=None, profile=None):
    profile = d._profile(profile); main_token = object()
    token, basis, candidate = object(), object(), object()
    def archive(root, **kw):
        assert set(kw['complete_code_manifest']) == {'one.py'}
        events.append('archive_closed'); return token
    def freeze(value):
        assert value is token; events.append('basis'); return basis
    @contextmanager
    def preflight(value, pure, **kw):
        assert value is token and pure is basis
        assert kw.get('main_profile') is (main_token if profile is d.CURRENT_MAIN_V2 else None)
        assert set(kw['complete_code_manifest']) == {'one.py', 'two.py'}
        events.append('Main_enter')
        yield SimpleNamespace(public_summary=lambda: events.append('LIVE_only'))
        if fail_exit: raise RuntimeError('FABRICATED_CONTEXT_CLOSURE_FAILURE')
        events.append('Main_and_code_closed')
    def close(value):
        events.append('genuine_closed_factory')
        value = summary(mapping, profile)
        if mutate: mutate(value)
        return SimpleNamespace(public_summary=lambda: value)
    return SimpleNamespace(CURRENT_MAIN_V2=main_token, archive_loader=SimpleNamespace(code_paths=lambda: ('one.py',)),
        load_registered_closed_archive=archive, freeze_conservative_recovery_from_archive=freeze,
        prepare_conservative_count_preflight=preflight, freeze_closed_conservative_count_observation=close,
        conservative_preflight_code_paths=lambda: ('one.py', 'two.py'),
        closed_conservative_preflight_authority=d._closed_authority)


def test_direct_original_composition_order_and_no_operational_entrypoints():
    mapping = {'one.py': '1' * 64, 'two.py': '2' * 64, d.DRIVER: '3' * 64}; events = []
    outer = fabricated_outer(mapping, events)
    state = {'stage': 'registration'}
    result = d._compose(outer, HEAD, REMOTE, mapping, state)
    assert events == ['archive_closed', 'basis', 'Main_enter', 'LIVE_only', 'Main_and_code_closed', 'genuine_closed_factory']
    assert result['authority']['source_dispatch_authority'] is False
    assert state['stage'] == 'closed_factory'


def test_context_exit_failure_never_calls_closed_factory():
    mapping = {'one.py': '1' * 64, 'two.py': '2' * 64}; events = []
    with pytest.raises(RuntimeError, match='FABRICATED_CONTEXT'):
        d._compose(fabricated_outer(mapping, events, fail_exit=True), HEAD, REMOTE, mapping, {'stage': 'archive'})
    assert 'genuine_closed_factory' not in events


@pytest.mark.parametrize('mutate', [
    lambda value: value['authority'].__setitem__('source_dispatch_authority', 0),
    lambda value: value.__setitem__('extra', 'arbitrary'),
    lambda value: value.__setitem__('context_closure', 'provisional'),
    lambda value: value.__setitem__('runtime_head', REMOTE),
    lambda value: value.__setitem__('policy_sha256', '1' * 64),
    lambda value: value.__setitem__('live_preflight_policy_sha256', '2' * 64),
    lambda value: value.__setitem__('Main_receipt_sha256', '5' * 64),
    lambda value: value.__setitem__('Main_projection_sha256', '6' * 64),
])
def test_closed_result_rejects_typed_alias_extra_or_wrong_closure(mutate):
    mapping = {'one.py': '1' * 64, 'two.py': '2' * 64}
    with pytest.raises(d.PreflightRefusal, match='packet'):
        d._compose(fabricated_outer(mapping, [], mutate=mutate), HEAD, REMOTE, mapping, {'stage': 'basis'})


@pytest.mark.parametrize('mutate', [
    lambda value: value['authority'].__setitem__('source_dispatch_authority', 0),
    lambda value: value['seam_attempts'].__setitem__('network', False),
    lambda value: value.__setitem__('unknown', '/private/source'),
    lambda value: value.__setitem__('code_mapping_sha256', 'f' * 64),
    lambda value: value['closed_observation'].__setitem__('unknown', True),
    lambda value: value.__setitem__('first_denied_rule', 'Git_operation'),
    lambda value: value.__setitem__('first_denied_rule', '/private/arbitrary'),
])
def test_owned_packet_exact_schema_and_parent_mapping(mutate):
    mapping = {'one.py': '1' * 64, d.DRIVER: '2' * 64}; value = packet(mapping)
    mutate(value)
    with pytest.raises(d.PreflightRefusal, match='packet'):
        d._packet(d.canonical(value) + b'\n', HEAD, REMOTE, mapping)


def test_packet_accepts_only_exact_owned_mapping():
    mapping = {'one.py': '1' * 64, d.DRIVER: '2' * 64}; value = packet(mapping)
    assert d._packet(d.canonical(value) + b'\n', HEAD, REMOTE, mapping) == value


def test_original_real_Main_anchor_command_shapes_are_finitely_allowed():
    heads = frozenset((HEAD, REMOTE, d.ANCHOR_HEAD))
    assert d._git_allowed(('show', HEAD + ':' + d.ANCHOR_PATH), heads, HEAD)
    assert d._git_allowed(('merge-base', '--is-ancestor', d.ANCHOR_HEAD, HEAD), heads, HEAD)
    for path in d.MAIN_CODE_FILES:
        assert d._git_allowed(('show', d.ANCHOR_HEAD + ':' + path), heads, HEAD)
    assert not d._git_allowed(('show', REMOTE + ':' + d.ANCHOR_PATH), heads, HEAD)
    assert not d._git_allowed(('show', HEAD + ':research/short_interest_etf/specs/other.json'), heads, HEAD)
    assert not d._git_allowed(('ls-remote', 'origin'), heads, HEAD)
    assert d._git_allowed(('ls-remote', 'origin', d.REF), heads, HEAD)
    assert d._git_allowed(('ls-remote', '--refs', 'origin', d.REF), heads, HEAD)
    assert not d._git_allowed(('ls-remote', 'origin', 'refs/heads/other'), heads, HEAD)
    assert not d._git_allowed(('ls-remote', 'another-origin', d.REF), heads, HEAD)
    assert not d._git_allowed(('check-ignore', '/unregistered'), heads, HEAD)


def fabricated_command_seam(monkeypatch, profile=None):
    profile = d._profile(profile)
    """Original functions, fake process only; no Git/OS source command is run."""
    hooks, calls = [], []
    monkeypatch.setattr(sys, 'addaudithook', hooks.append)
    bodies = {name: (d.ROOT / name).read_bytes() for name in d.CODE_FILES}
    responses = dict(bodies)
    responses[d._binding(profile)[1]] = (d.ROOT / d._binding(profile)[1]).read_bytes()  # Public committed control, never proof data.
    class Process:
        def __init__(self, command, **kwargs):
            for hook in hooks: hook('subprocess.Popen', (command[0], command, kwargs.get('cwd'), kwargs.get('env')))
            calls.append(command)
            self.args, self.returncode, self.kwargs = command, 0, kwargs
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def poll(self): return self.returncode
        def communicate(self, input=None, timeout=None):
            args = self.args[7:] if self.args[0] == '/usr/bin/git' else self.args
            if args == ['rev-parse', '--show-toplevel']: raw = (str(d.ROOT) + '\n').encode()
            elif args == ['rev-parse', 'refs/remotes/origin/' + d.BRANCH]: raw = (REMOTE + '\n').encode()
            elif args == ['status', '--porcelain=v2', '--branch', '--no-ahead-behind', '--untracked-files=all']:
                raw = ('# branch.oid ' + HEAD + '\n# branch.head ' + d.BRANCH
                    + '\n# branch.upstream origin/' + d.BRANCH + '\n# branch.ab +? -?\n').encode()
            elif args and args[0] == 'ls-remote': raw = (REMOTE + '\t' + d.REF + '\n').encode()
            elif args and args[0] == 'show': raw = responses[args[1].split(':', 1)[1]]
            elif args == ['/usr/bin/hdiutil', 'info', '-plist']: raw = b'FABRICATED_NATIVE_INFO'
            else: raw = b''
            return (raw.decode(), '') if self.kwargs.get('text') else (raw, b'')
    monkeypatch.setattr(d.subprocess, 'Popen', Process)
    counters, denied, first_rule = d._install_denials(d._historical_heads(bodies, HEAD, REMOTE, profile=profile), HEAD, profile=profile)
    return counters, denied, first_rule, calls, hooks


def test_genuine_worker_guard_and_original_Main_prefix_reach_only_private_stop(monkeypatch):
    from scripts import short_interest_native_main_receipt as main
    counters, unused, first_rule, calls, unused_hooks = fabricated_command_seam(monkeypatch)
    before = len(main._AUTHENTICATED)
    main.p.worker._guard(HEAD, REMOTE)  # Whole original guard, not a catalogue-only assertion.
    assert [command[7:] for command in calls] == [
        ['rev-parse', '--show-toplevel'], ['status', '--porcelain=v2', '--branch', '--no-ahead-behind', '--untracked-files=all'],
        ['rev-parse', 'refs/remotes/origin/' + d.BRANCH], ['ls-remote', '--refs', 'origin', d.REF],
        ['rev-parse', '--show-toplevel'], ['status', '--porcelain=v2', '--branch', '--no-ahead-behind', '--untracked-files=all']]
    class StopBeforeProtectedProof(Exception): pass
    def stop(*args): raise StopBeforeProtectedProof()
    monkeypatch.setattr(main, '_Loaded', stop)
    with pytest.raises(StopBeforeProtectedProof):
        with main.load_registered(HEAD, REMOTE): pytest.fail('protected Main holder must not issue')
    assert len(calls) == 70  # Whole guard6 + genuine loader guard/anchor/ancestry/Code7 prefix64.
    assert any(command[7:] == ['show', HEAD + ':' + d.ANCHOR_PATH] for command in calls)
    assert any(command[7:] == ['merge-base', '--is-ancestor', d.ANCHOR_HEAD, HEAD] for command in calls)
    assert len(main._AUTHENTICATED) == before and first_rule() is None and not any(counters.values())


def test_v2_reversal_original_Main_prefix_refuses_before_anchor_without_erasing_primary(monkeypatch):
    from scripts import short_interest_native_main_receipt as main
    original = d._git_denied_rule
    def v2(args, heads, current):
        if tuple(args) == ('ls-remote', '--refs', 'origin', d.REF): return 'Git_operation'
        return original(args, heads, current)
    monkeypatch.setattr(d, '_git_denied_rule', v2)
    counters, unused, first_rule, calls, unused_hooks = fabricated_command_seam(monkeypatch)
    def forbidden(*a): pytest.fail('V2 denial must precede even public anchor loading')
    monkeypatch.setattr(main, '_anchor', forbidden)
    with pytest.raises(d.PreflightRefusal) as caught:
        with main.load_registered(HEAD, REMOTE): pytest.fail('must refuse')
    assert len(calls) == 3 and counters['subprocess'] == 1
    assert all(v == 0 for k, v in counters.items() if k != 'subprocess') and first_rule() == 'Git_operation'
    assert d._failure(caught.value, {'stage': 'Main_preflight'}) == {'stage': 'Main_preflight',
        'fixed_diagnostic': {'category': 'local_contract_refusal', 'contract_code': 'denied', 'errno_name': None}}


def test_genuine_Main_validate_close_and_original_association_command_with_synthetic_roles(monkeypatch):
    from scripts import short_interest_native_main_receipt as main
    counters, unused, first_rule, calls, unused_hooks = fabricated_command_seam(monkeypatch)
    events = []
    class Role:
        failed = False
        def audit(self, **kw): events.append('audit')
        def close(self): events.append('close')
        def named(self): events.append('named')
    class Reader(Role):
        image, mount, attach_entities, device = Path('/SYNTHETIC_IMAGE'), Path('/SYNTHETIC_MOUNT'), (), 'synthetic-device'
        def native_audit(self): events.append('synthetic_native_audit')
        def current_association(self, clock):
            return main.p._OriginalRead.current_association(self, clock)  # Original command path; synthetic association only.
    monkeypatch.setattr(main.p, '_association', lambda *a: 'synthetic-device')
    loaded = object.__new__(main._Loaded)
    main._Latched.__init__(loaded)
    loaded.closed, loaded.clock = False, main._Deadline()
    loaded.code = main.p._Code7(HEAD, REMOTE, loaded.clock)  # Genuine public-code custody, fake Git metadata.
    loaded.reader = Reader()
    for name in ('config', 'anchor_holder', 'main_file', 'root_file', 'main_directory', 'root_directory', 'config_directory'):
        setattr(loaded, name, Role())
    loaded.receipt = loaded.body = {'root_context_snapshot_sha256': '1' * 64, 'native_inventory_sha256': '2' * 64}
    assert loaded.validate() is True
    loaded.close()
    assert loaded.closed is True and 'synthetic_native_audit' in events
    assert ['/usr/bin/hdiutil', 'info', '-plist'] in calls
    for name in d.MAIN_CODE_FILES:
        main.p._git(['show', d.ANCHOR_HEAD + ':' + name])  # Historical8 loop uses the same original helper.
        assert calls[-1][7:] == ['show', d.ANCHOR_HEAD + ':' + name]
    assert first_rule() is None and not any(counters.values())


@pytest.mark.parametrize('args,rule', [
    (('ls-remote', '--heads', 'origin', d.REF), 'remote_form'),
    (('ls-remote', '--refs', 'origin', 'refs/heads/other'), 'remote_form'),
    (('status', '--porcelain=v2'), 'status_form'),
    (('rev-parse', '--abbrev-ref', 'HEAD'), 'rev_parse_form'),
    (('show', '--stat', HEAD), 'show_form'),
    (('merge-base', '--fork-point', HEAD), 'ancestry_form'),
])
def test_v3_unregistered_Git_forms_have_fixed_classified_denial(args, rule):
    heads = frozenset((HEAD, REMOTE, d.ANCHOR_HEAD))
    assert d._git_denied_rule(args, heads, HEAD) == rule
    assert not d._git_allowed(args, heads, HEAD)


def test_genuine_original_optionless_matching_remote_guard_is_accepted(monkeypatch):
    from scripts import qualify_sharadar_companion as sharadar
    counters, unused, first_rule, calls, unused_hooks = fabricated_command_seam(monkeypatch)
    assert sharadar.REMOTE_REF == d.REF
    sharadar._guard_remote(d.ROOT, REMOTE)  # Unmodified original function and finra._git.
    assert calls[-1][-3:] == ['ls-remote', 'origin', d.REF]
    assert calls[-1][:7] == ['/usr/bin/git', '-c', 'credential.helper=', '-c', 'core.fsmonitor=false', '-c', 'core.hooksPath=/dev/null']
    assert first_rule() is None and not any(counters.values())


def test_v1_reversal_reproduces_original_unknown_primary_and_subprocess_only_denial(monkeypatch):
    from scripts import qualify_sharadar_companion as sharadar
    from scripts import load_short_interest_count_epoch_ledger as loader
    from scripts import capture_short_interest_durable_counts as outer
    original_rule = d._git_denied_rule
    def old_rule(args, heads, head):
        if tuple(args) == ('ls-remote', 'origin', d.REF): return 'Git_operation'
        return original_rule(args, heads, head)
    monkeypatch.setattr(d, '_git_denied_rule', old_rule)
    counters, unused, first_rule, calls, hooks = fabricated_command_seam(monkeypatch)
    with pytest.raises(d.PreflightRefusal) as failure:
        sharadar._guard_remote(d.ROOT, REMOTE)
    assert calls == [] and counters['subprocess'] == 1
    assert all(value == 0 for name, value in counters.items() if name != 'subprocess')
    wrapped = loader._StageFailure('saved_cache_loading', failure.value, seal=loader._SEAL)
    original = loader.failure_summary(wrapped)
    assert original['stage'] == 'saved_cache_loading' and original['category'] == 'unknown_local_error'
    assert original['held_field_observation'] is None
    diagnostic = d._failure(wrapped, {'stage': 'archive'}, outer)
    assert diagnostic['fixed_diagnostic'] == original
    assert first_rule() == 'Git_operation'
    # A later unrelated failure never replaces the independent first predicate.
    with pytest.raises(d.PreflightRefusal): hooks[0]('os.utime', ('UNUSED', None, None, -1))
    assert first_rule() == 'Git_operation'
    value = {'schema': d.SCHEMA, 'status': 'refused_readonly_prerequisite', 'head': HEAD, 'remote': REMOTE,
        'protocol_sha256': d.PROTOCOL_SHA256, 'diagnostic': diagnostic, 'cleanup_failed': False,
        'seam_attempts': counters, 'first_denied_rule': first_rule(), 'authority': d.authority()}
    assert d._packet(d.canonical(value) + b'\n', HEAD, REMOTE, {})['first_denied_rule'] == 'Git_operation'


@pytest.mark.parametrize('case,expected', [('show_head', 'show_head'), ('show_path', 'show_path'),
    ('ancestry_head', 'ancestry_head'), ('cwd', 'cwd'), ('audit_environment', 'audit_environment')])
def test_fixed_first_denied_rule_identifies_predicate_without_command_values(monkeypatch, case, expected):
    counters, unused, first_rule, calls, hooks = fabricated_command_seam(monkeypatch)
    with pytest.raises(d.PreflightRefusal):
        if case == 'show_head': d.subprocess.Popen(['git', 'show', 'f' * 40 + ':data/hashing.py'], cwd=d.ROOT)
        elif case == 'show_path': d.subprocess.Popen(['git', 'show', HEAD + ':arbitrary/path.py'], cwd=d.ROOT)
        elif case == 'ancestry_head': d.subprocess.Popen(['git', 'merge-base', '--is-ancestor', 'f' * 40, HEAD], cwd=d.ROOT)
        elif case == 'cwd': d.subprocess.Popen(['git', 'rev-parse', 'HEAD'], cwd='/')
        else:
            command = ['/usr/bin/git', '-c', 'credential.helper=', '-c', 'core.fsmonitor=false',
                '-c', 'core.hooksPath=/dev/null', 'rev-parse', 'HEAD']
            hooks[0]('subprocess.Popen', (command[0], command, d.ROOT, {}))
    assert calls == [] and counters['subprocess'] == 1 and first_rule() == expected
    with pytest.raises(d.PreflightRefusal): hooks[0]('socket.connect', (None, None))
    assert first_rule() == expected
    assert d.canonical({'first_denied_rule': first_rule()}) == ('{"first_denied_rule":"' + expected + '"}').encode()


@pytest.mark.parametrize('rule', [None, 0, '/arbitrary/private/path'])
def test_negative_packet_refuses_missing_nonliteral_or_aliased_denial_rule(rule):
    value = {'schema': d.SCHEMA, 'status': 'refused_readonly_prerequisite', 'head': HEAD, 'remote': REMOTE,
        'protocol_sha256': d.PROTOCOL_SHA256, 'diagnostic': {'stage': 'archive', 'fixed_diagnostic':
            {'category': 'unknown_local_error', 'contract_code': None, 'errno_name': None}}, 'cleanup_failed': False,
        'seam_attempts': {'subprocess': 1}, 'first_denied_rule': rule, 'authority': d.authority()}
    with pytest.raises(d.PreflightRefusal, match='packet'):
        d._packet(d.canonical(value) + b'\n', HEAD, REMOTE, {})


def test_original_cache_prefix_stops_before_protected_custody_and_catalogue_commands_match(monkeypatch):
    from scripts import capture_short_interest_native_anchor_cache as cache
    counters, unused, first_rule, calls, unused_hooks = fabricated_command_seam(monkeypatch)
    events = []
    class Guard:
        def __init__(self, *a, **kw): pass
        def refresh(self): events.append('refresh')
        def check(self): events.append('check')
    class StopBeforeProtectedCustody(Exception): pass
    def stop(*args, **kwargs): raise StopBeforeProtectedCustody()
    monkeypatch.setattr(cache, '_require_capture_platform', lambda: None)
    monkeypatch.setattr(cache.lane, 'LaneGuard', Guard)
    monkeypatch.setattr(cache.capture, '_OwnedOutput', stop)
    with pytest.raises(StopBeforeProtectedCustody):
        with cache.load_registered_cache(d.ROOT, runtime_head=HEAD, actual_remote=REMOTE, for_counts=True):
            pytest.fail('private custody must not be entered')
    ancestors = (cache.contract.KNOWN['identity_capture_head'], cache.REGISTERED_CREATOR_HEAD)
    assert [command[7:] for command in calls] == [['merge-base', '--is-ancestor', old, HEAD] for old in ancestors]
    guard = Guard()
    for name in cache.WRITER_CODE_FILES:
        cache._git(d.ROOT, ['show', cache.REGISTERED_CREATOR_HEAD + ':' + name], guard)
    for name in cache.COUNT_CODE_FILES:
        cache._git(d.ROOT, ['show', HEAD + ':' + name], guard)
    assert set(cache.WRITER_CODE_FILES) <= set(d.CODE_FILES)
    assert set(cache.COUNT_CODE_FILES) <= set(d.CODE_FILES)
    assert all(name.endswith('.py') for name in cache.WRITER_CODE_FILES)
    assert len(calls) == 2 + len(cache.WRITER_CODE_FILES) + len(cache.COUNT_CODE_FILES)
    assert first_rule() is None and not any(counters.values())


@pytest.mark.parametrize('profile_name', ['ORIGINAL_MAIN_V1', 'CURRENT_MAIN_V2'])
def test_readonly_canonical_main_import_keeps_original_process_type(profile_name):
    # Exercise the real byte graph after installing irreversible worker denials.
    # The isolated process never enters a source, mount or subprocess launch.
    code = '''
from pathlib import Path
from types import ModuleType
import subprocess
import sys

root = Path(ROOT_LITERAL)
path = root / 'scripts/inspect_short_interest_conservative_count_preflight.py'
driver = ModuleType('_isolated_readonly_preflight')
driver.__file__ = str(path)
exec(compile(path.read_bytes(), str(path), 'exec'), driver.__dict__)
profile = getattr(driver, PROFILE_LITERAL)
head, remote = 'a' * 40, 'b' * 40
bodies = {name: (root / name).read_bytes() for name in driver.CODE_FILES}
original_type = subprocess.Popen
poll, wait = original_type.poll, original_type.wait
counters, denied, first_denial = driver._install_denials(
    driver._historical_heads(bodies, head, remote, profile=profile), head, profile=profile)
sys.meta_path.insert(0, driver._Graph(bodies))
outer = __import__(driver.OUTER, fromlist=['_unused'])
native_main = outer.native_main
assert native_main._COUNT_POPEN_TYPE is subprocess.Popen is original_type
assert (original_type.poll, original_type.wait) == (poll, wait)
assert set(outer.conservative_preflight_code_paths()) == set(driver.CODE_FILES) - {driver.DRIVER}
driver._block_calls(denied)
assert first_denial() is None and all(count == 0 for count in counters.values())
try:
    subprocess.Popen(['/usr/bin/hdiutil', 'attach', 'fictional'], cwd=root)
except driver.PreflightRefusal as error:
    assert error.args == ('denied',) and first_denial() == 'command_operation'
else:
    raise AssertionError('unapproved launch accepted')
'''.replace('ROOT_LITERAL', repr(str(d.ROOT))).replace('PROFILE_LITERAL', repr(profile_name))
    result = subprocess.run([sys.executable, '-I', '-B', '-c', code], cwd=d.ROOT,
                            capture_output=True, timeout=20)
    assert result.returncode == 0, result.stderr.decode()[-2500:]


def test_audit_denies_mutations_sources_credentials_and_enforces_safe_legacy_Git(monkeypatch):
    hooks, spawned = [], []
    monkeypatch.setattr(sys, 'addaudithook', hooks.append)
    class RecordingProcess:
        def __init__(self, command, **kwargs):
            spawned.append((command, kwargs))
    monkeypatch.setattr(d.subprocess, 'Popen', RecordingProcess)
    counters, denied, first_rule = d._install_denials(frozenset((HEAD, REMOTE, d.ANCHOR_HEAD)), HEAD)
    d.subprocess.Popen(['git', 'show', HEAD + ':' + d.ANCHOR_PATH], cwd=d.ROOT,
        env={'PATH': '/usr/bin:/bin', 'PYTHONPATH': str(d.ROOT)})
    command, kw = spawned[0]
    assert command[:7] == ['/usr/bin/git', '-c', 'credential.helper=', '-c', 'core.fsmonitor=false', '-c', 'core.hooksPath=/dev/null']
    assert kw['env'] == d._environment()
    hooks[0]('subprocess.Popen', (command[0], command, d.ROOT, kw['env']))
    hooks[0]('open', (d.PROOF_ROOT + '/domain/mount/proof/run.completed.provisional.json', 'r', 0))
    assert not any(counters.values())
    assert first_rule() is None
    for event, args in [('open', ('/tmp/owned-diagnostic', 'w', 1)), ('os.utime', ('/tmp/owned-diagnostic', None, None, -1)),
            ('socket.connect', (None, None)), ('open', ('/Users/test/Library/Keychains/login.keychain-db', 'r', 0)),
            ('open', ('/Volumes/SANDISK/archive.zip', 'r', 0)), ('open', (b'/Volumes/SANDISK/archive.zip', 'r', 0)),
            ('open', (b'/Users/test/Library/Keychains/login.keychain-db', 'r', 0))]:
        with pytest.raises(d.PreflightRefusal, match='denied'): hooks[0](event, args)
    assert counters['persistent_mutation'] == 2 and counters['network'] == 1
    assert counters['credentials'] == counters['unrelated_read'] == 2
    assert first_rule() == 'write_open'  # Later independent refusals cannot overwrite the first rule.
    with pytest.raises(d.PreflightRefusal): d.subprocess.Popen(['/usr/bin/hdiutil', 'attach', 'x'], cwd=d.ROOT)


def test_credential_aliases_and_publication_denied_readonly_constructor_preserved(monkeypatch):
    events = []
    owner = type('FabricatedOwnedOutput', (), {'publish': lambda *a: events.append('BAD'), '__init__': lambda self: events.append('readonly_constructor')})
    modules = {
        'scripts.continue_short_interest_native_identity': SimpleNamespace(_OwnedOutput=owner),
        'scripts.qualify_finra_short_interest': SimpleNamespace(_read_credentials=lambda *a: events.append('BAD')),
        'scripts.qualify_sharadar_companion': SimpleNamespace(_read_key=lambda *a: events.append('BAD')),
        'scripts.short_interest_count_response_volume': SimpleNamespace(prepare_registered_volume=lambda: None),
        'scripts.short_interest_count_durable_budget': SimpleNamespace(open_durable_count_budget=lambda: None),
    }
    def denied(kind, rule): events.append(kind); raise d.PreflightRefusal('denied')
    d._block_calls(denied, modules)
    item = owner()
    for fn in (item.publish, modules['scripts.qualify_finra_short_interest']._read_credentials,
            modules['scripts.qualify_sharadar_companion']._read_key):
        with pytest.raises(d.PreflightRefusal): fn()
    assert events == ['readonly_constructor', 'publication', 'credentials', 'credentials']


def test_original_upstream_diagnostic_and_errno_are_not_arbitrary_exception_text():
    from scripts import capture_short_interest_durable_counts as outer
    error = outer.conservative.ConservativeReadmissionRefusal('REFUSED: conservative_basis_changed')
    result = d._failure(error, {'stage': 'basis'}, outer)
    assert result['fixed_diagnostic'] == outer.conservative.failure_summary(error)
    class HostileError(Exception):
        @property
        def errno(self): raise AssertionError('dynamic property forbidden')
        def __str__(self): raise AssertionError('exception formatting forbidden')
    result = d._failure(HostileError('PRIVATE_TEXT'), {'stage': 'archive'}, outer)
    assert 'PRIVATE_TEXT' not in d.canonical(result).decode()


def test_genuine_native_projector_negative_survives_packet_roundtrip():
    from scripts import capture_short_interest_durable_counts as outer
    error = outer.native_main.p.SupervisionRefusal('REFUSED: supervision_original')
    original = outer.native_main.p.failure_summary(error)
    assert 'category' not in original
    diagnostic = d._failure(error, {'stage': 'Main_preflight'}, outer)
    assert all(diagnostic['fixed_diagnostic'][key] == value for key, value in original.items())
    value = {'schema': d.SCHEMA, 'status': 'refused_readonly_prerequisite', 'head': HEAD, 'remote': REMOTE,
        'protocol_sha256': d.PROTOCOL_SHA256, 'diagnostic': diagnostic, 'cleanup_failed': False,
        'seam_attempts': {}, 'first_denied_rule': None, 'authority': d.authority()}
    result = d._packet(d.canonical(value) + b'\n', HEAD, REMOTE, {})
    assert result['diagnostic']['fixed_diagnostic']['contract_code'] == 'supervision_original'


@pytest.mark.parametrize('fail_source,fail_cleanup', [(False, False), (True, True)])
def test_fabricated_worker_zero_seams_and_primary_failure_preserved(monkeypatch, fail_source, fail_cleanup):
    mapping = {'one.py': d.digest(b'# fabricated\n'), 'two.py': d.digest(b'# fabricated\n'), d.DRIVER: d.digest(b'# fabricated\n')}
    events = []; outer = fabricated_outer(mapping, events)
    if fail_source:
        def refuse(*a, **kw): raise d.PreflightRefusal('upstream')
        outer.load_registered_closed_archive = refuse
    class Code:
        def __init__(self, *a): self.rows = {name: (None, None, b'# fabricated\n') for name in mapping}
        def audit(self): events.append('final_code')
        def close(self):
            events.append('code_close')
            if fail_cleanup: raise d.PreflightRefusal('cleanup')
        def after_close(self): events.append('after_close')
    monkeypatch.setattr(d, 'registered', lambda: None)
    monkeypatch.setattr(d, '_guard', lambda *a: None)
    monkeypatch.setattr(d, 'CODE_FILES', tuple(sorted(mapping)))
    monkeypatch.setattr(d, '_Code', Code)
    monkeypatch.setattr(d, '_Graph', lambda bodies: object())
    monkeypatch.setattr(sys, 'meta_path', [])
    monkeypatch.setattr(d, '_install_denials', lambda *a: (dict.fromkeys(packet(mapping)['seam_attempts'], 0), lambda *a: None, lambda: None))
    monkeypatch.setattr(d, '_block_calls', lambda *a: events.append('source_seams_denied'))
    import builtins
    original_import = builtins.__import__
    monkeypatch.setattr(builtins, '__import__', lambda name, *a, **kw: outer if name == d.OUTER else original_import(name, *a, **kw))
    value = d.worker(HEAD, REMOTE)
    assert not any(value['seam_attempts'].values())
    if fail_source:
        assert value['status'] == 'refused_readonly_prerequisite' and value['cleanup_failed'] is True
        assert value['diagnostic']['stage'] == 'archive'
        assert value['diagnostic']['fixed_diagnostic']['contract_code'] == 'upstream'
        assert d._WORKER_NEGATIVE[0] is value
    else:
        assert value['status'] == 'closed_readonly_prerequisite'
        assert events[-3:] == ['final_code', 'code_close', 'after_close']


def fake_coordinate(monkeypatch, *, cleanup_error=False, returncode=0, stderr=b'', profile=None):
    profile = d._profile(profile)
    mapping = {'one.py': '1' * 64, d.DRIVER: '2' * 64}
    monkeypatch.setattr(d, 'registered', lambda **kw: None)
    monkeypatch.setattr(d, '_guard', lambda *a: None)
    @contextmanager
    def context(*args, **kw):
        yield mapping
        if cleanup_error: raise d.PreflightRefusal('cleanup')
    monkeypatch.setattr(d, '_driver_context', context)
    class Process:
        def __init__(self, command, **kwargs):
            self.args, self.pid = command, 12345
            self.stdout, self.stderr = io.BytesIO(), io.BytesIO()
            self.returncode = returncode
        def poll(self): return self.returncode
    monkeypatch.setattr(d.subprocess, 'Popen', Process)
    def collect(process, clock):
        process.stdout.close(); process.stderr.close()
        return d.canonical(packet(mapping, profile)) + b'\n', stderr
    monkeypatch.setattr(d, '_collect', collect)
    return mapping


def test_coordinator_requires_own_wait_EOF_stderr_and_late_context_exit(monkeypatch):
    fake_coordinate(monkeypatch)
    result = d.coordinate(HEAD, REMOTE)
    assert result['actual_child_exit'] == 0 and result['both_pipe_EOF'] is True
    assert d._OWNED[0] is None


@pytest.mark.parametrize('kind', ('late_cleanup', 'stderr', 'wrong_exit'))
def test_coordinator_never_releases_positive_after_late_failure(monkeypatch, kind):
    fake_coordinate(monkeypatch, cleanup_error=kind == 'late_cleanup',
        returncode=2 if kind == 'wrong_exit' else 0, stderr=b'PRIVATE' if kind == 'stderr' else b'')
    with pytest.raises(d.PreflightRefusal): d.coordinate(HEAD, REMOTE)


def test_post_serialization_deadline_vetoes_positive(monkeypatch):
    fake_coordinate(monkeypatch)
    tick = [0.]
    monkeypatch.setattr(d.time, 'monotonic', lambda: tick[0])
    original = d.canonical
    def serialize(value):
        raw = original(value)
        if type(value) is dict and value.get('schema') == d.SCHEMA + '-owned-terminal': tick[0] = 2401.
        return raw
    monkeypatch.setattr(d, 'canonical', serialize)
    with pytest.raises(d.PreflightRefusal, match='deadline'): d.coordinate(HEAD, REMOTE)


def test_timeout_cleanup_does_not_signal_an_exited_leader(monkeypatch):
    fake_coordinate(monkeypatch)
    signalled = []
    monkeypatch.setattr(d.os, 'killpg', lambda *a: signalled.append(a))
    def timeout(process, clock):
        process.returncode = 0
        raise d.PreflightRefusal('timeout')
    monkeypatch.setattr(d, '_collect', timeout)
    with pytest.raises(d.PreflightRefusal, match='timeout'): d.coordinate(HEAD, REMOTE)
    assert signalled == []


def test_original_live_group_timeout_cleanup_waits_then_closes_pipes(monkeypatch):
    fake_coordinate(monkeypatch)
    events = []
    original = d.subprocess.Popen
    class Live(original):
        def __init__(self, *a, **kw): super().__init__(*a, **kw); self.returncode = None
        def wait(self, timeout): events.append('wait'); self.returncode = -15; return -15
    monkeypatch.setattr(d.subprocess, 'Popen', Live)
    monkeypatch.setattr(d.os, 'getpgid', lambda pid: pid)
    monkeypatch.setattr(d.os, 'killpg', lambda pid, sig: events.append(('signal', pid, sig)))
    monkeypatch.setattr(d, '_collect', lambda *a: (_ for _ in ()).throw(d.PreflightRefusal('timeout')))
    with pytest.raises(d.PreflightRefusal, match='timeout'): d.coordinate(HEAD, REMOTE)
    assert events[0][0] == 'signal' and events[1] == 'wait'
    with pytest.raises(d.PreflightRefusal, match='cleanup'):
        d._stop_live_group(Live([], cwd=d.ROOT), d._Clock())


def test_reserved_original_five_seconds_permit_TERM_then_KILL_and_final_join(monkeypatch):
    fake_coordinate(monkeypatch)
    tick, events = [0.], []
    monkeypatch.setattr(d.time, 'monotonic', lambda: tick[0])
    original = d.subprocess.Popen
    class Live(original):
        def __init__(self, *a, **kw): super().__init__(*a, **kw); self.returncode = None; self.waits = 0
        def wait(self, timeout):
            self.waits += 1; events.append(('wait', timeout))
            if self.waits == 1:
                tick[0] = 2397.5
                raise subprocess.TimeoutExpired(self.args, timeout)
            self.returncode = -9; return -9
    monkeypatch.setattr(d.subprocess, 'Popen', Live)
    monkeypatch.setattr(d.os, 'getpgid', lambda pid: pid)
    monkeypatch.setattr(d.os, 'killpg', lambda pid, sig: events.append(('signal', sig)))
    def timeout(*args): tick[0] = 2395.; raise d.PreflightRefusal('timeout')
    monkeypatch.setattr(d, '_collect', timeout)
    with pytest.raises(d.PreflightRefusal, match='timeout'): d.coordinate(HEAD, REMOTE)
    assert events == [('signal', d.signal.SIGTERM), ('wait', 2.5), ('signal', d.signal.SIGKILL), ('wait', 2.5)]
    assert d._TERMINATION_UNKNOWN[0] is False and d._OWNED[0] is None


def test_post_EOF_original_wait_keeps_the_cleanup_reservation(monkeypatch):
    monkeypatch.setattr(d.time, 'monotonic', lambda: 0.)
    pipes = [os.pipe(), os.pipe()]
    for unused, writer in pipes: os.close(writer)
    waits = []
    process = SimpleNamespace(stdout=os.fdopen(pipes[0][0], 'rb', buffering=0),
        stderr=os.fdopen(pipes[1][0], 'rb', buffering=0), wait=lambda timeout: waits.append(timeout))
    assert d._collect(process, d._Clock()) == (b'', b'')
    assert waits == [2395.]


def test_Code_accepts_original_empty_package_initializer_and_detects_late_change(tmp_path, monkeypatch):
    monkeypatch.setattr(d, 'ROOT', tmp_path)
    monkeypatch.setattr(d, 'CODE_FILES', ('empty/__init__.py',))
    monkeypatch.setattr(d, 'ANCHOR_PATH', 'anchor.json')
    (tmp_path / 'empty').mkdir(); (tmp_path / 'empty/__init__.py').write_bytes(b'')
    raw = b'{"runtime_head":"' + d.ANCHOR_HEAD.encode() + b'"}'
    (tmp_path / 'anchor.json').write_bytes(raw)
    monkeypatch.setattr(d, 'ANCHOR_BYTES', len(raw)); monkeypatch.setattr(d, 'ANCHOR_SHA256', d.digest(raw))
    monkeypatch.setattr(d, '_git', lambda args, clock: (tmp_path / args[1].split(':', 1)[1]).read_bytes())
    code = d._Code(HEAD, d._Clock()); code.audit(); code.close(); code.after_close()
    (tmp_path / 'empty/__init__.py').write_bytes(b'# changed')
    with pytest.raises(d.PreflightRefusal, match='code'): code.after_close()


def test_runtime_original_symlink_target_bytes_and_hash_are_required(tmp_path, monkeypatch):
    runtime = tmp_path / 'base-python'; runtime.write_bytes(b'FABRICATED_RUNTIME')
    invocation = tmp_path / 'venv-python'; invocation.symlink_to(runtime)
    events = []
    class Code:
        rows = {d.DRIVER: (None, None, b'# fabricated')}
        def __init__(self, *a): pass
        def audit(self): events.append('audit')
        def close(self): events.append('close')
        def after_close(self): events.append('after_close')
    monkeypatch.setattr(d, '_Code', Code)
    monkeypatch.setattr(d, 'PYTHON', str(invocation)); monkeypatch.setattr(sys, 'executable', str(invocation))
    monkeypatch.setattr(d, 'RUNTIME_REAL', str(runtime)); monkeypatch.setattr(d, 'RUNTIME_BYTES', runtime.stat().st_size)
    monkeypatch.setattr(d, 'RUNTIME_SHA256', d.digest(runtime.read_bytes()))
    with d._driver_context(HEAD, d._Clock()) as mapping: assert d.DRIVER in mapping
    assert events[-2:] == ['close', 'after_close']
    monkeypatch.setattr(d, 'RUNTIME_SHA256', '0' * 64)
    with pytest.raises(d.PreflightRefusal, match='runtime'):
        with d._driver_context(HEAD, d._Clock()): pytest.fail('wrong runtime hash admitted')


def test_collect_requires_both_real_anonymous_pipe_EOF_and_wait(monkeypatch):
    pipes = [os.pipe(), os.pipe()]
    os.write(pipes[0][1], b'FABRICATED'); os.close(pipes[0][1]); os.close(pipes[1][1])
    class Process:
        stdout = os.fdopen(pipes[0][0], 'rb', buffering=0)
        stderr = os.fdopen(pipes[1][0], 'rb', buffering=0)
        def wait(self, timeout):
            assert self.stdout.closed and self.stderr.closed
            self.returncode = 0
    process = Process()
    assert d._collect(process, d._Clock()) == (b'FABRICATED', b'')
    assert process.returncode == 0


def test_collect_bounds_anonymous_pipe_output_before_acceptance(monkeypatch):
    monkeypatch.setattr(d, 'MAX_PACKET', 4)
    pipes = [os.pipe(), os.pipe()]
    os.write(pipes[0][1], b'12345'); os.close(pipes[0][1]); os.close(pipes[1][1])
    process = SimpleNamespace(stdout=os.fdopen(pipes[0][0], 'rb', buffering=0),
        stderr=os.fdopen(pipes[1][0], 'rb', buffering=0))
    try:
        with pytest.raises(d.PreflightRefusal, match='packet'): d._collect(process, d._Clock())
    finally:
        process.stdout.close(); process.stderr.close()


def test_flush_deadline_nonzero_exit_vetoes_a_written_positive(monkeypatch):
    tick = [0.]
    monkeypatch.setattr(d.time, 'monotonic', lambda: tick[0])
    d._PUBLICATION_CLOCK[0] = d._Clock()
    monkeypatch.setattr(d, 'coordinate', lambda *a: {'status': 'closed_readonly_prerequisite'})
    class Output(io.StringIO):
        def flush(self): tick[0] = 2401.
    output = Output(); monkeypatch.setattr(sys, 'stdout', output)
    assert d.main([HEAD, REMOTE]) == 2
    lines = [json.loads(line) for line in output.getvalue().splitlines()]
    assert lines[0]['status'] == 'closed_readonly_prerequisite'
    assert lines[-1]['status'] == 'incomplete' and lines[-1]['diagnostic']['fixed_diagnostic']['contract_code'] == 'deadline'



def test_current_main_registration_has_separate_fixed_antecedents_without_old_policy_changes():
    from scripts import capture_short_interest_durable_counts as outer
    assert d.digest(d.canonical(d.policy())) == '20225a0c2555965e4e6f9eeaebe8718b5a174a0dcb1b630b2cca13c91964dcad'
    d.registered(d.CURRENT_MAIN_V2)
    current = d.policy(d.CURRENT_MAIN_V2)
    assert current['Main_anchor'] == [d.CURRENT_ANCHOR_PATH, 983, d.CURRENT_ANCHOR_SHA256, d.CURRENT_ANCHOR_HEAD, list(d.MAIN_CODE_FILES)]
    assert current['original_bindings'] == [outer.CURRENT_CLOSED_CONSERVATIVE_PREFLIGHT_SHA256,
        outer.CURRENT_CONSERVATIVE_PREFLIGHT_SHA256, outer.CURRENT_MAIN_RECEIPT, outer.CURRENT_MAIN_PROJECTION]
    assert current['maximum_seconds'] == 2400 and outer.MAXIMUM_PREFLIGHT_SECONDS == 300
    assert len(d.CODE_FILES) == 93 and current['authority'] == d.authority()


def test_current_main_direct_composition_passes_only_original_opaque_outer_selector():
    mapping = {'one.py': '1' * 64, 'two.py': '2' * 64}; events = []
    outer = fabricated_outer(mapping, events, profile=d.CURRENT_MAIN_V2)
    result = d._compose(outer, HEAD, REMOTE, mapping, {}, profile=d.CURRENT_MAIN_V2)
    assert result['Main_profile'] == 'current-main-v2'
    assert events == ['archive_closed', 'basis', 'Main_enter', 'LIVE_only', 'Main_and_code_closed', 'genuine_closed_factory']
    assert result['authority']['source_dispatch_authority'] is False


@pytest.mark.parametrize('mutation', [
    lambda value: value.__setitem__('Main_profile', 'original-main-v1'),
    lambda value: value.__setitem__('Main_creator_head', d.ANCHOR_HEAD),
    lambda value: value.__setitem__('Main_anchor_sha256', d.ANCHOR_SHA256),
    lambda value: value.__setitem__('Main_receipt_sha256', d.MAIN_RECEIPT),
    lambda value: value.__setitem__('Main_projection_sha256', d.MAIN_PROJECTION),
])
def test_current_main_original_summary_rejects_cross_epoch_values(mutation):
    mapping = {'one.py': '1' * 64, 'two.py': '2' * 64}
    outer = fabricated_outer(mapping, [], profile=d.CURRENT_MAIN_V2, mutate=mutation)
    with pytest.raises(d.PreflightRefusal, match='packet'):
        d._compose(outer, HEAD, REMOTE, mapping, {}, profile=d.CURRENT_MAIN_V2)


def test_current_main_Git_has_exact_selected_public_anchor_creator_eight_files_only():
    profile = d.CURRENT_MAIN_V2; heads = frozenset((HEAD, REMOTE, d.ANCHOR_HEAD, d.CURRENT_ANCHOR_HEAD))
    assert d._git_allowed(('show', HEAD + ':' + d.CURRENT_ANCHOR_PATH), heads, HEAD, profile=profile)
    assert not d._git_allowed(('show', HEAD + ':' + d.ANCHOR_PATH), heads, HEAD, profile=profile)
    assert not d._git_allowed(('show', REMOTE + ':' + d.CURRENT_ANCHOR_PATH), heads, HEAD, profile=profile)
    for name in d.MAIN_CODE_FILES:
        assert d._git_allowed(('show', d.CURRENT_ANCHOR_HEAD + ':' + name), heads, HEAD, profile=profile)
    assert not d._git_allowed(('show', d.CURRENT_ANCHOR_HEAD + ':scripts/capture_short_interest_durable_counts.py'), heads, HEAD, profile=profile)
    assert not d._git_allowed(('show', d.CURRENT_ANCHOR_HEAD + ':' + d.MAIN_CODE_FILES[0]), heads, HEAD)
    assert not d._git_allowed(('ls-remote', 'origin', 'refs/heads/unrelated'), heads, HEAD, profile=profile)
    assert not d._git_allowed(('check-ignore', 'anything'), heads, HEAD, profile=profile)


def test_current_main_genuine_guard_anchor_code_prefix_stops_before_any_protected_reader(monkeypatch):
    from scripts import short_interest_native_main_receipt as main
    counters, unused, first_rule, calls, unused_hooks = fabricated_command_seam(monkeypatch, d.CURRENT_MAIN_V2)
    class StopBeforeProtectedProof(Exception): pass
    def stop(*args): raise StopBeforeProtectedProof()
    monkeypatch.setattr(main, '_Loaded', stop)
    before = len(main._AUTHENTICATED)
    with pytest.raises(StopBeforeProtectedProof):
        with main.load_registered(HEAD, REMOTE, profile=main.p.LOCAL_MAIN_CURRENT_V2): pytest.fail('no actual proof reader')
    assert any(command[7:] == ['show', HEAD + ':' + d.CURRENT_ANCHOR_PATH] for command in calls)
    assert any(command[7:] == ['merge-base', '--is-ancestor', d.CURRENT_ANCHOR_HEAD, HEAD] for command in calls)
    assert len(main._AUTHENTICATED) == before and first_rule() is None and not any(counters.values())


@pytest.mark.parametrize('profile', [d.ORIGINAL_MAIN_V1, d.CURRENT_MAIN_V2])
def test_current_main_packet_never_crosscasts_between_same_head_and_mapping(profile):
    mapping = {'one.py': '1' * 64, d.DRIVER: '2' * 64}; value = packet(mapping, profile)
    assert d._packet(d.canonical(value) + b'\n', HEAD, REMOTE, mapping, profile=profile) == value
    other = d.CURRENT_MAIN_V2 if profile is d.ORIGINAL_MAIN_V1 else d.ORIGINAL_MAIN_V1
    with pytest.raises(d.PreflightRefusal, match='packet'):
        d._packet(d.canonical(value) + b'\n', HEAD, REMOTE, mapping, profile=other)


@pytest.mark.parametrize('failure', [None, 'stderr', 'exit', 'postclose'])
def test_current_main_owned_coordinator_has_exact_child_selection_and_final_vetoes(monkeypatch, failure):
    fake_coordinate(monkeypatch, profile=d.CURRENT_MAIN_V2, stderr=b'fixed' if failure == 'stderr' else b'',
        returncode=2 if failure == 'exit' else 0, cleanup_error=failure == 'postclose')
    if failure is None:
        result = d.coordinate(HEAD, REMOTE, profile=d.CURRENT_MAIN_V2)
        assert result['worker']['schema'] == d.CURRENT_SCHEMA and result['actual_child_exit'] == 0
    else:
        with pytest.raises(d.PreflightRefusal): d.coordinate(HEAD, REMOTE, profile=d.CURRENT_MAIN_V2)


def test_current_main_CLI_passes_fixed_selector_without_changing_default(monkeypatch, capsys):
    calls = []
    def coordinate(head, remote, *, profile):
        calls.append(profile); d._PUBLICATION_CLOCK[0] = d._Clock()
        return {'status': 'refused_readonly_prerequisite', 'authority': d.authority()}
    monkeypatch.setattr(d, 'coordinate', coordinate)
    assert d.main([HEAD, REMOTE, '--profile', 'current-main-v2']) == 2
    assert calls == [d.CURRENT_MAIN_V2] and d._profile() is d.ORIGINAL_MAIN_V1
    capsys.readouterr()
