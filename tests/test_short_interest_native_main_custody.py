"""Synthetic original-frame and lifecycle tests; no current Main/proof/carrier I/O."""
from contextlib import contextmanager
import io
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
from types import FunctionType, SimpleNamespace
from unittest.mock import patch

import pytest

from scripts import inspect_short_interest_native_main_custody as d
from scripts import short_interest_native_main_receipt as m

SOURCE = (d.ROOT / d.MAIN).read_bytes()
HEAD, REMOTE = 'a' * 40, 'b' * 40
FILE9 = (1, 2, os.getuid(), os.getgid(), 0o600, 1, 12, 1000, 2000)
DIR9 = (1, 3, os.getuid(), os.getgid(), 0o700, 2, 40, 3000, 4000)


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    monkeypatch.setattr(d, '_USED', False); monkeypatch.setattr(d, '_CLOCK', None)
    monkeypatch.setattr(d, '_CLEANUP_FAILED', False)


def info(values, flags=2, regular=True):
    dev, ino, uid, gid, mode, nlink, size, mt, ct = values
    return os.stat_result(((stat.S_IFREG if regular else stat.S_IFDIR) | mode, ino, dev, nlink, uid, gid, size, 0, mt / 1e9, ct / 1e9),
        {'st_mtime_ns': mt, 'st_ctime_ns': ct, 'st_flags': flags})


def baseline():
    anchor = {'receipt_native_full9_sha256': m.hash_payload(list(FILE9)),
        'receipt_directory_full9_sha256': m.hash_payload(list(DIR9))}
    return {'receipt': FILE9, 'receipt_directory': DIR9, 'anchor': anchor}


def receipt_failure(current=FILE9, directory=DIR9, function=None):
    base = baseline(); role = SimpleNamespace(fd=123, close=lambda: None)
    closed = SimpleNamespace(close=lambda: None, named=lambda: None, failed=False)
    clock = SimpleNamespace(check=lambda: 300, failed=False)
    # The fabricated clock must carry the original V1 birth profile, just as
    # the genuine loader clock does; no current proof or seal is adopted.
    m.p._bind_profile(clock, m.p.LOCAL_MAIN_V1)
    original = m._Loaded.__init__ if function is None else function
    value = object.__new__(m._Loaded)
    with patch.object(m, '_directory', lambda name: role), patch.object(m.os, 'stat', lambda *a, **kw: info(current)), \
            patch.object(m.os, 'fstat', lambda *a: info(directory, regular=False)):
        if function is not None:
            original = FunctionType(function.__code__, dict(vars(m)), closure=function.__closure__)
        try: original(value, HEAD, REMOTE, clock, closed, base['anchor'], closed)
        except m.NativeMainReceiptRefusal as error: return error, base
    raise AssertionError('fabricated original predicate did not refuse')


def test_registered_profiles_and_Main_original_limits():
    d.registered(); assert d.MAX_SECONDS == 600 and m.MAXIMUM_SECONDS == 300
    assert d.authority()['Main_capability_issued'] is False
    assert d.authority()['baseline_is_live_custody'] is False
    assert len(d._sites(SOURCE, m)) == 5


@pytest.mark.parametrize('index', range(9))
def test_initial_original_receipt_captured_each_field_name_without_IO(monkeypatch, index):
    current = list(FILE9); current[index] += 1
    error, base = receipt_failure(tuple(current))
    def forbidden(*a, **kw): raise AssertionError('projector filesystem access forbidden')
    with patch.object(os, 'stat', forbidden), patch.object(os, 'fstat', forbidden), patch('builtins.open', forbidden), patch.object(os, 'open', forbidden):
        result = d.project_failure(error, m, SOURCE, base)
    assert result == {'site': 'receipt_seals', 'failed_predicates': ['receipt_stat9_digest'],
        'field_names': {'receipt': [d.FIELDS[index]], 'receipt_directory': []}}


@pytest.mark.parametrize('which', ['directory', 'both'])
def test_original_directory_digest_independent_from_file_digest(which):
    directory = list(DIR9); directory[8] += 1
    current = list(FILE9); current[7] += which == 'both'
    error, base = receipt_failure(tuple(current), tuple(directory))
    result = d.project_failure(error, m, SOURCE, base)
    assert result['site'] == 'receipt_seals' and result['field_names']['receipt_directory'] == ['ctime_ns']
    assert result['failed_predicates'] == (['receipt_stat9_digest', 'receipt_directory_stat9_digest'] if which == 'both' else ['receipt_directory_stat9_digest'])


def test_foreign_globals_same_code_and_missing_or_fabricated_frames_stay_unknown():
    function = FunctionType(m._Loaded.__init__.__code__, dict(vars(m)), closure=m._Loaded.__init__.__closure__)
    current = list(FILE9); current[8] += 1
    error, base = receipt_failure(tuple(current), function=function)
    assert d.project_failure(error, m, SOURCE, base)['site'] == 'unsupported'
    assert d.project_failure(m.NativeMainReceiptRefusal('REFUSED: main_original'), m, SOURCE, base)['site'] == 'unsupported'
    try: m.require(False, 'main_original')
    except m.NativeMainReceiptRefusal as error:
        assert d.project_failure(error, m, SOURCE, base)['site'] == 'unsupported'
    assert d.project_failure(ValueError('PRIVATE_VALUE'), m, SOURCE, base)['site'] == 'unsupported'


def test_inconsistent_original_baseline_never_adopts_captured_current_stamp():
    current = list(FILE9); current[8] += 1
    error, base = receipt_failure(tuple(current)); base['receipt'] = tuple(current)
    assert d.project_failure(error, m, SOURCE, base)['site'] == 'inconsistent_retained_baseline'


@pytest.mark.parametrize('change,label', [('ctime_ns', 'ctime_ns'), ('flags', 'flags'), ('regular', 'regular'),
    ('uid', 'uid'), ('mode', 'mode'), ('nlink', 'nlink')])
def test_original_artifact_info_captured_fields_protection_and_flags(change, label):
    values = list(FILE9); flags, regular = 2, True
    if change in d.FIELDS: values[d.FIELDS.index(change)] += 1
    elif change == 'flags': flags = 0
    else: regular = False
    item = object.__new__(m._HeldArtifact)
    item._descriptor_raw = m.canonical_json({'schema': m.STAMP_SCHEMA, 'name': m.MAIN_RECEIPT,
        'bytes': FILE9[6], 'sha256': '1' * 64, 'native_full9': list(FILE9), 'original_flags': 2,
        'directory_native_full9': list(DIR9)})
    try: m._HeldArtifact._info(item, info(tuple(values), flags, regular))
    except m.NativeMainReceiptRefusal as error: result = d.project_failure(error, m, SOURCE, baseline())
    else: pytest.fail('original metadata predicate must refuse')
    assert result['site'] == 'artifact_metadata' and label in result['field_names']['receipt']
    assert 'PRIVATE_VALUE' not in d.canonical(result).decode()


def original_packet():
    anchor = {'schema': 'si-native-main-committed-anchor-v1', 'runtime_head': 'c' * 40,
        'protocol_sha256': m.PROTOCOL_SHA256, 'native_policy_sha256': m.p._policy_sha(m._profile()),
        'receipt_sha256': '1' * 64, 'receipt_native_full9_sha256': m.hash_payload(list(FILE9)),
        'receipt_directory_full9_sha256': m.hash_payload(list(DIR9)), 'receipt_original_flags': 2,
        'projection_sha256': '2' * 64, 'projection_native_full9_sha256': '3' * 64}
    packet = {'schema': 'si-native-main-observation-v1', 'status': 'closed_candidate_requires_outer_actual_exit_and_committed_anchor',
        'runtime_head': anchor['runtime_head'], 'actual_remote': REMOTE, 'operation': 'd' * 32,
        'protocol_sha256': anchor['protocol_sha256'], 'native_policy_sha256': anchor['native_policy_sha256'],
        'receipt_sha256': anchor['receipt_sha256'], 'receipt_native_full9_json': m.canonical_json(list(FILE9)),
        'receipt_native_full9_sha256': anchor['receipt_native_full9_sha256'], 'receipt_directory_full9_json': m.canonical_json(list(DIR9)),
        'receipt_directory_full9_sha256': anchor['receipt_directory_full9_sha256'], 'receipt_original_flags': 2,
        'receipt_bytes': FILE9[6], 'projection_sha256': anchor['projection_sha256'],
        'projection_native_full9_sha256': anchor['projection_native_full9_sha256'], 'actual_root_exit': 0, 'authority': m.authority()}
    return packet, anchor


def authenticate_fixture(monkeypatch, packet, anchor):
    raw = (m.canonical_json(packet) + '\n').encode()
    monkeypatch.setattr(d, 'BASELINE_BYTES', len(raw)); monkeypatch.setattr(d, 'BASELINE_SHA', d.digest(raw))
    anchor['outer_stdout_sha256'] = d.digest(raw)
    return raw


def test_original_stdout_content_not_live_capability_or_new_baseline(monkeypatch):
    packet, anchor = original_packet(); raw = authenticate_fixture(monkeypatch, packet, anchor)
    result = d._baseline(raw, anchor, m)
    assert result['receipt'] == FILE9 and result['receipt_directory'] == DIR9
    assert type(result) is dict and not isinstance(result, m.AuthenticatedDurableMainReceipt)
    with pytest.raises(d.DiagnosticRefusal): d._baseline(raw[:-1] + b' ', anchor, m)


@pytest.mark.parametrize('mutate', [lambda p: p.update(extra='PRIVATE_VALUE'),
    lambda p: p['authority'].update(source_admitted=0), lambda p: p.update(actual_root_exit=False),
    lambda p: p.update(receipt_original_flags=True), lambda p: p.update(receipt_native_full9_json='[true,2,3,4,5,6,7,8,9]'),
    lambda p: p.update(receipt_directory_full9_json='[1,2]'), lambda p: p.update(receipt_bytes=True)])
def test_authenticated_but_malformed_original_wire_is_refused(monkeypatch, mutate):
    packet, anchor = original_packet(); mutate(packet); raw = authenticate_fixture(monkeypatch, packet, anchor)
    with pytest.raises((d.DiagnosticRefusal, m.NativeMainReceiptRefusal)): d._baseline(raw, anchor, m)


def test_Hold_original_FD_name_bytes_after_close_and_partial_close_primary(tmp_path, monkeypatch):
    path = tmp_path / 'carrier'; path.write_bytes(b'FABRICATED'); path.chmod(0o600)
    item = d._Hold(path, d._Clock(), private=True); item.audit(); item.close(); item.after_close()
    path.write_bytes(b'changed')
    with pytest.raises(d.DiagnosticRefusal): item.after_close()
    path.chmod(0o644)
    def bad_close(fd): raise OSError('PRIVATE_CLOSE_ERROR')
    with patch.object(d.os, 'close', bad_close):
        with pytest.raises(d.DiagnosticRefusal, match='carrier_or_code'): d._Hold(path, d._Clock(), private=True)
    assert d._CLEANUP_FAILED is True


def test_fixed_carrier_size_refuses_before_body_read(tmp_path):
    path = tmp_path / 'wrong-size'; path.write_bytes(b'TOO_LONG'); path.chmod(0o600)
    with patch.object(d.os, 'read', side_effect=AssertionError('unexpected body read')):
        with pytest.raises(d.DiagnosticRefusal, match='carrier_or_code'):
            d._Hold(path, d._Clock(), private=True, expected_size=2)


def test_executed_self_code_and_original_function_globals_are_bound(monkeypatch):
    raw = (d.ROOT / d.DRIVER).read_bytes(); d._verify_execution(raw)
    monkeypatch.setattr(d, 'policy', FunctionType(d.policy.__code__, dict(vars(d))))
    with pytest.raises(d.DiagnosticRefusal, match='execution'): d._verify_execution(raw)


@pytest.mark.parametrize('value', [float('nan'), 601.])
def test_original_clock_never_accepts_nonfinite_or_late_boundary(monkeypatch, value):
    tick = [0.]; monkeypatch.setattr(d.time, 'monotonic', lambda: tick[0]); clock = d._Clock(); tick[0] = value
    with pytest.raises(d.DiagnosticRefusal): clock.check()


def fake_inspection(monkeypatch, *, source_error=None, late=False, denial=None, bad_body=False, late_named=False):
    events = []; source = SOURCE; mapping = {d.MAIN: d.digest(source)}
    class Holder:
        def __init__(self, path, *a, **kw): self.path = path; self.raw = b'' if str(path).endswith(d.HELPER) else b'CODE'; self.names = 0; events.append('hold')
        def audit(self): events.append('audit')
        def close(self): events.append('close')
        def after_close(self):
            events.append('after_close'); self.names += 1
            if late_named and self.path == d.ROOT / d.DRIVER and self.names == 2: raise d.DiagnosticRefusal('carrier_or_code')
    class FakeRefusal(ValueError): pass
    @contextmanager
    def code_context(*args):
        events.append('code_enter'); yield mapping; events.append('code_exit')
        if late: raise FakeRefusal('late')
    @contextmanager
    def main_context(*args):
        events.append('Main')
        if source_error is not None: raise source_error
        yield SimpleNamespace(public_summary=lambda: {'source_admitted': False}); events.append('Main_exit')
    class Graph:
        def __init__(self, bodies): pass
        def find_spec(self, *a): return None
    helper = SimpleNamespace(registered=lambda: None, _guard=lambda *a: events.append('guard'), _driver_context=code_context,
        _install_denials=lambda *a: ({'subprocess': int(denial is not None)}, None, lambda: denial), CODE_FILES=(d.MAIN,),
        ANCHOR_HEAD='c' * 40, ANCHOR_PATH='public-anchor.json', _Graph=Graph,
        _git=lambda args, clock: (b'# CHANGED' if bad_body else source) if args[1].endswith(d.MAIN) else b'{}', PreflightRefusal=FakeRefusal,
        _failure=lambda error, state: {'fixed_diagnostic': {'contract_code': 'code', 'category': 'local_contract_refusal'}})
    monkeypatch.setattr(d, 'registered', lambda: None); monkeypatch.setattr(d, '_Hold', Holder)
    monkeypatch.setattr(d, '_verify_execution', lambda *a: None)
    monkeypatch.setattr(d, '_git', lambda args, clock: (str(d.ROOT) + '\n').encode() if args[0] == 'rev-parse' else (b'' if args[1].endswith(d.HELPER) else b'CODE'))
    monkeypatch.setattr(d, 'ModuleType', lambda name: helper)
    monkeypatch.setattr(d, '_baseline', lambda *a: baseline())
    monkeypatch.setattr(m, 'load_registered', main_context)
    return events


def test_synthetic_Main_only_inspection_closes_all_contexts_without_archive_or_capability(monkeypatch):
    events = fake_inspection(monkeypatch)
    value = d.inspect_registered(HEAD, REMOTE)
    assert value['status'] == 'diagnostic_contexts_closed_requires_actual_exit0'
    assert events.index('Main_exit') < events.index('code_exit') < max(i for i, name in enumerate(events) if name == 'guard')
    assert value['authority']['source_admitted'] is False and value['authority']['Main_capability_issued'] is False
    assert value['head'] == HEAD and value['remote'] == REMOTE and value['code_mapping_sha256']


@pytest.mark.parametrize('late,denial', [(True, None), (False, 'remote_form')])
def test_original_Main_primary_survives_late_code_or_denial_projection(monkeypatch, late, denial):
    current = list(FILE9); current[8] += 1; error, unused = receipt_failure(tuple(current))
    fake_inspection(monkeypatch, source_error=error, late=late, denial=denial)
    value = d.inspect_registered(HEAD, REMOTE)
    assert value['status'] == 'diagnostic_refused' and value['failure']['contract_code'] == 'main_original'
    assert value['projection']['field_names']['receipt'] == ['ctime_ns']
    assert value['postcheck_failed'] is True and value['first_denied_rule'] == denial
    assert type(value['postcheck_failure']) is dict  # The later failure keeps its own fixed diagnostic.


def test_different_Git_RAM_body_refuses_before_canonical_execution_or_Main(monkeypatch):
    events = fake_inspection(monkeypatch, bad_body=True)
    result = d.inspect_registered(HEAD, REMOTE)
    assert result['status'] == 'diagnostic_refused' and result['failure']['contract_code'] == 'code'
    assert 'Main' not in events


def test_late_named_self_change_after_all_closes_vetoes_positive(monkeypatch):
    fake_inspection(monkeypatch, late_named=True)
    result = d.inspect_registered(HEAD, REMOTE)
    assert result['status'] == 'diagnostic_refused' and result['postcheck_failed'] is True
    assert result['postcheck_failure']['contract_code'] == 'carrier_or_code'


def test_failed_projector_keeps_original_Main_primary(monkeypatch):
    current = list(FILE9); current[8] += 1; error, unused = receipt_failure(tuple(current))
    fake_inspection(monkeypatch, source_error=error)
    monkeypatch.setattr(d, '_project_snapshot', lambda *a: (_ for _ in ()).throw(RuntimeError('PRIVATE_VALUE')))
    result = d.inspect_registered(HEAD, REMOTE)
    assert result['failure']['contract_code'] == 'main_original'
    assert result['projection']['site'] == 'inconsistent_retained_baseline'
    assert 'PRIVATE_VALUE' not in d.canonical(result).decode()


def test_flush_deadline_keeps_original_refusal_and_vetoes_terminal_success(monkeypatch):
    tick = [0.]; monkeypatch.setattr(d.time, 'monotonic', lambda: tick[0]); d._CLOCK = d._Clock()
    value = {'status': 'diagnostic_refused', 'failure': {'contract_code': 'main_original'}, 'projection': d._projection('receipt_seals')}
    monkeypatch.setattr(d, 'inspect_registered', lambda *a: value)
    class Output(io.StringIO):
        def flush(self): tick[0] = 601.
    output = Output(); monkeypatch.setattr(sys, 'stdout', output)
    assert d.main([HEAD, REMOTE]) == 2
    final = json.loads(output.getvalue().splitlines()[-1])
    assert final['status'] == 'diagnostic_incomplete' and final['failure']['contract_code'] == 'main_original'


def test_fresh_isolated_canonical_Main_import_and_registration_without_controls():
    code = '''from pathlib import Path
from types import ModuleType
import sys
root=Path(%r)
helper=ModuleType('isolated_count_primitives')
exec(compile((root/%r).read_bytes(),str(root/%r),'exec'),vars(helper))
bodies={name:(root/name).read_bytes() for name in helper.CODE_FILES}
graph=helper._Graph(bodies);sys.meta_path.insert(0,graph)
main=__import__('scripts.short_interest_native_main_receipt',fromlist=['unused'])
main.registered()
assert set(main.code_paths()) <= set(bodies) and 'data/__init__.py' in bodies
print('canonical_Main_registered_no_controls')
''' % (str(d.ROOT), d.HELPER, d.HELPER)
    result = subprocess.run(['/Users/sheltonchen/.venvs/trading_agent-py313/bin/python', '-I', '-B', '-c', code],
        cwd=d.ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30)
    assert result.returncode == 0 and result.stderr == b'' and result.stdout == b'canonical_Main_registered_no_controls\n'
