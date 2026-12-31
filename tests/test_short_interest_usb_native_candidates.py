"""Fabricated native/USB composition and owned-process tests; no real inputs."""
from contextlib import contextmanager
import ast
import copy
import io
import json
import os
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

import pytest

from research.short_interest_etf import firstrate_dated_class_coverage as coverage
from scripts import qualify_short_interest_usb_native_candidates as d

HEAD, REMOTE = 'a' * 40, 'b' * 40
SEAMS = ('network', 'credentials', 'capture', 'publication', 'mutation', 'subprocess', 'unrelated_read')


@pytest.fixture(autouse=True)
def unspent(monkeypatch):
    monkeypatch.setattr(d, '_USED', [False]); monkeypatch.setattr(d, '_OWNED', [None])
    monkeypatch.setattr(d, '_UNKNOWN', [False]); monkeypatch.setattr(d, '_PUBLICATION_CLOCK', [None])
    monkeypatch.setattr(d, '_WORKER_NEGATIVE', [None])
    # The worker's irreversible process-local seams are intercepted in tests.
    # Remember the original aliases so a fabricated hook test cannot affect
    # later child-process tests in the same pytest interpreter.
    monkeypatch.setattr(d.subprocess, 'Popen', d.subprocess.Popen)
    monkeypatch.setattr(d.subprocess, 'run', d.subprocess.run)


class Clock:
    def check(self): return 60


def catalogues():
    from scripts import inspect_short_interest_usb_archive as reader
    from research.short_interest_etf import firstrate_short_interest_rows as rows, firstrate_native_candidates as candidate
    from scripts.continue_short_interest_native_identity import _GuardedSourcePath
    return SimpleNamespace(reader=reader, rows=rows, candidate=candidate, coverage=coverage, counters=dict.fromkeys(SEAMS, 0),
        native_codes=frozenset(('native_contract',)), first_denial=None,
        native=SimpleNamespace(capture=SimpleNamespace(_GuardedSourcePath=_GuardedSourcePath)))


def coverage_packet(count=2, row_digest='2' * 64):
    role = {'rows': count, 'exact_dated_class_candidate_rows': count,
        'distinct_exact_dated_class_candidates': count, 'quarantined_USB_rows': 0,
        'dated_identity_unobserved_rows': 0, 'dated_identity_ambiguous_rows': 0, 'other_dated_identity_refused_rows': 0}
    return {'schema': 'si-firstrate-dated-class-coverage-v1',
        'scope': 'literal_label_exact_date_native_share_class_candidates_only',
        'role_summaries': {'full': role, 'year': dict.fromkeys(role, 0)},
        'source_rows_emitted': count, 'source_row_inventory_sha256': row_digest,
        'candidate_sha256': '1' * 64, 'authority': coverage.coverage_authority()}


def packet(mapping='c' * 64):
    return {'schema': d.SCHEMA, 'status': 'closed_offline_candidates_only', 'head': HEAD, 'remote': REMOTE,
        'protocol_sha256': d.PROTOCOL_SHA256, 'code_mapping_sha256': mapping, 'candidate_sha256': '1' * 64,
        'row_inventory_sha256': '2' * 64, 'native_replay_sha256': '3' * 64, 'dated_class_coverage': coverage_packet(),
        'installed_dependencies': {name: {'version': '1.2.3', 'path': '/fabricated/site-packages/' + name + '/__init__.py'}
            for name in ('pandas', 'pandas_market_calendars')}, 'seam_attempts': dict.fromkeys(SEAMS, 0),
        'first_denial':None,
        'all_original_source_contexts_closed': True, 'all_code_windows_closed': True, 'authority': d.authority()}


def test_fixed_profile_closure_and_offline_authority():
    d.registered()
    assert len(d.CODE_FILES) == 47 and d.CODE_FILES == tuple(sorted(set(d.CODE_FILES)))
    assert all(name in d.CODE_FILES for name in (d.DRIVER, d.PRIMITIVE, 'research/__init__.py', 'ml/__init__.py'))
    assert d.MAX_SECONDS == 7200 and d.CONTROLLER_SECONDS == 7230 and d.GRAPH_BATCH == 1024
    assert d.policy()['class_reference'].startswith('None_')
    assert 'not_complete_binary_attestation' in d.policy()['installed_dependencies']
    assert all(v is False if type(v) is bool else type(v) is int and v == 0 for k, v in d.authority().items()
        if k not in ('offline_candidate_observation_only', 'owner_local_only'))


@pytest.mark.parametrize('head,paths', d.HISTORICAL)
def test_historical_git_is_exact_head_path_product(head, paths):
    assert all(d._git_allowed(['show', head + ':' + path], HEAD) for path in paths)
    assert not d._git_allowed(['show', head + ':' + d.DRIVER], HEAD)
    assert not d._git_allowed(['show', 'f' * 40 + ':' + paths[0]], HEAD)


@pytest.mark.parametrize('args', [('fetch',), ('push',), ('ls-remote', 'origin', 'refs/heads/other'),
    ('show', HEAD + ':secrets'), ('merge-base', '--is-ancestor', HEAD, REMOTE),
    ('config', '--get', 'credential.helper')])
def test_unrelated_git_commands_never_authorized(args):
    assert not d._git_allowed(args, HEAD)


@pytest.mark.parametrize('values', [(1., .5), (1., float('nan')), (1., 4.)])
def test_clock_failure_is_permanent(monkeypatch, values):
    times = iter(values); monkeypatch.setattr(d.time, 'monotonic', lambda: next(times))
    clock = d._Clock(2)
    with pytest.raises(d.CandidateObservationRefusal, match='deadline'): clock.check()
    monkeypatch.setattr(d.time, 'monotonic', lambda: 1.5)
    with pytest.raises(d.CandidateObservationRefusal, match='deadline'): clock.check()


def fixture_runtime(events, *, exit_failure=False, summary_failure=False):
    class Qualified:
        def __init__(self, n): self.n=n
        def to_payload(self): return {'query_date':str(self.n)}
        def to_bytes(self): return b'FABRICATED'
    qualified = tuple(Qualified(i) for i in range(112))
    index = SimpleNamespace(_guard=lambda: events.append('index_guard'), metadata=lambda: {'native': 'original'})
    original = SimpleNamespace(_index=index, check=lambda: events.append('parent_check'))
    replayed = SimpleNamespace(_source=original, check=lambda: events.append('replay_check'),
        payload=lambda: {'parent_source': {'original_native_index': index.metadata(), 'dates': [str(i) for i in range(112)]}})
    @contextmanager
    def native(root, **kw):
        assert kw == {'runtime_head': HEAD, 'actual_remote': REMOTE}
        events.append('native_enter'); yield replayed, iter(qualified)
        events.append('native_exit')
        if exit_failure: raise RuntimeError('FABRICATED_LATE_CONTEXT_FAILURE')
    class Read:
        def __init__(self, path, size, clock, component=None):
            self.raw = b'FABRICATED'; self.digest = d.digest(self.raw)
    source = SimpleNamespace(private_summary=lambda: {'all_lexical_rows_visited': 2}, sha256='2' * 64)
    def bind(value, dates, native_index, *, class_reference):
        assert value is source and dates == qualified and native_index is index and class_reference is None
        events.append('binder_api')
        def private():
            events.append('private_summary')
            if summary_failure: raise RuntimeError('FABRICATED_CONSERVATION_FAILURE')
            return {'source_rows_emitted': 2, 'source_row_inventory_sha256': source.sha256}
        return SimpleNamespace(iter_private_candidates=lambda: (x for x in (b'FABRICATED_PRIVATE_ROW', b'OTHER_PRIVATE_ROW')),
            private_summary=private, sha256='1' * 64)
    def measure(candidate, *, boundary):
        iterator = candidate.iter_private_candidates(); count = 0
        try:
            for unused in iterator:
                boundary(count)
                count += 1
        finally:
            iterator.close()
        private = candidate.private_summary()
        if private['source_rows_emitted'] != count:
            raise d.CandidateObservationRefusal('conservation')
        return coverage_packet(count, private['source_row_inventory_sha256'])

    return SimpleNamespace(coverage=SimpleNamespace(measure_dated_class_coverage=measure),
        usb=SimpleNamespace(INPUTS=(('full', 'fabricated', 10, d.digest(b'FABRICATED')),)),
        reader=SimpleNamespace(_Read=Read), native=SimpleNamespace(load_batched_for_current_runtime=native),
        rows=SimpleNamespace(build_registered_row_inventory=lambda **blobs: source),
        candidate=SimpleNamespace(bind_first_rate_native_candidates=bind, MAX_IDENTITY_BYTES=100000,
            identity=SimpleNamespace(DatedIdentityQualification=Qualified)), check=lambda: events.append('graph'))


def test_composition_holds_native_context_through_original_row_and_binder_exhaustion():
    events = []; runtime = fixture_runtime(events)
    owned = SimpleNamespace(add=lambda x: x); state = {'stage': 'source'}
    result = d._compose(runtime, HEAD, REMOTE, Clock(), state, owned)
    assert events.index('native_enter') < events.index('binder_api') < events.index('private_summary') < events.index('native_exit')
    assert set(result) == {'candidate_sha256', 'row_inventory_sha256', 'native_replay_sha256', 'dated_class_coverage'}
    assert b'FABRICATED_PRIVATE_ROW' not in d.canonical(result)
    assert state['stage'] == 'native_close'


@pytest.mark.parametrize('failure', ['exit_failure', 'summary_failure'])
def test_late_context_or_summary_failure_never_returns_observation(failure):
    events = []; runtime = fixture_runtime(events, **{failure: True})
    with pytest.raises(RuntimeError, match='FABRICATED_'):
        d._compose(runtime, HEAD, REMOTE, Clock(), {'stage': 'source'}, SimpleNamespace(add=lambda x: x))


@pytest.mark.parametrize('mutate', [
    lambda p: p['authority'].__setitem__('source_admitted', 0),
    lambda p: p.__setitem__('private_rows', ['FABRICATED_PRIVATE_ROW']),
    lambda p: p['seam_attempts'].__setitem__('network', False),
    lambda p: p['installed_dependencies']['pandas'].__setitem__('raw', 'FABRICATED_PRIVATE_ROW'),
    lambda p: p['installed_dependencies']['pandas'].__setitem__('version', 'PRIVATE DATA'),
    lambda p: p.__setitem__('all_original_source_contexts_closed', 1),
    lambda p: p.__setitem__('code_mapping_sha256', 'f' * 64),
    lambda p: p['dated_class_coverage'].__setitem__('candidate_sha256', 'f' * 64),
    lambda p: p['dated_class_coverage'].__setitem__('source_row_inventory_sha256', 'f' * 64),
    lambda p: p['dated_class_coverage']['authority'].__setitem__('recovery_reduction_authorized', True),
    lambda p: p['dated_class_coverage']['role_summaries']['full'].__setitem__('rows', True),
    lambda p: p['dated_class_coverage'].__setitem__('raw_rows', []),
])
def test_closed_packet_rejects_aliases_unknown_payloads_and_forged_mapping(mutate):
    value = packet(); mutate(value)
    with pytest.raises(d.CandidateObservationRefusal, match='packet'):
        d._packet(d.canonical(value) + b'\n', HEAD, REMOTE, 'c' * 64, catalogues())


def test_closed_packet_carries_only_fixed_operational_fields_and_private_aggregate():
    value = packet()
    assert d._packet(d.canonical(value) + b'\n', HEAD, REMOTE, 'c' * 64, catalogues()) == value
    assert not any(key in value for key in ('counts', 'rows', 'native_matches', 'usability'))


def negative():
    return {'schema': d.SCHEMA, 'status': 'incomplete', 'head': HEAD, 'remote': REMOTE,
        'protocol_sha256': d.PROTOCOL_SHA256, 'diagnostic': {'stage': 'binder', 'family': 'driver', 'code': 'model',
            'errno': None, 'original_comparison': None, 'source_authority': False, 'descendant_closure_unknown': False},
        'seam_attempts': {}, 'first_denial':None, 'cleanup_failed': False, 'authority': d.authority()}


@pytest.mark.parametrize('mutate', [
    lambda p: p['diagnostic'].__setitem__('code', 'FABRICATED_PRIVATE_SOURCE_ROW'),
    lambda p: p['diagnostic'].__setitem__('original_comparison', {'private': 'FABRICATED'}),
    lambda p: p['diagnostic'].__setitem__('descendant_closure_unknown', 0),
    lambda p: p['seam_attempts'].__setitem__('unexpected', 0),
    lambda p: p['seam_attempts'].__setitem__('network', False),
])
def test_negative_packet_never_forwards_arbitrary_exception_or_nested_payload(mutate):
    value = negative(); mutate(value)
    with pytest.raises(d.CandidateObservationRefusal, match='packet'):
        d._packet(d.canonical(value) + b'\n', HEAD, REMOTE, 'c' * 64, catalogues())


def test_unknown_exception_diagnostic_omits_text_paths_and_dynamic_type():
    error = RuntimeError('/private/FABRICATED_LICENSED_SOURCE_ROW')
    detail = d._failure(error, {'stage': 'native'})
    assert detail['family'] == 'unknown' and detail['code'] is None
    assert b'FABRICATED' not in d.canonical(detail)
    assert b'RuntimeError' not in d.canonical(detail)


def test_audit_denials_cover_metadata_network_unrelated_reads_and_keep_latch(monkeypatch):
    hooks = []; runtime = catalogues(); runtime.usb = SimpleNamespace(INPUTS=())
    runtime.denied = lambda kind: (_ for _ in ()).throw(d.CandidateObservationRefusal(kind))
    # The test records real hooks but does not install an irreversible audit hook in pytest.
    def denied(kind,*args): runtime.counters[kind] += 1; raise d.CandidateObservationRefusal('denied')
    runtime.denied = denied
    monkeypatch.setattr(d.sys, 'addaudithook', hooks.append)
    d._install_denials(runtime, HEAD, Clock()); hook = hooks[0]
    for event, args in [('os.utime', ('FABRICATED',)), ('socket.connect', (None,)),
            ('open', ('/private/unrelated', 'r', os.O_RDONLY)), ('os.chflags', ('FABRICATED',))]:
        with pytest.raises(d.CandidateObservationRefusal, match='denied'): hook(event, args)
    assert runtime.counters['mutation'] == 2 and runtime.counters['network'] == runtime.counters['unrelated_read'] == 1


def test_legacy_run_timeout_is_bounded_without_passing_timeout_to_Popen(monkeypatch):
    calls = []; hooks = []; runtime = catalogues(); runtime.usb = SimpleNamespace(INPUTS=())
    runtime.denied = lambda kind,*args: (_ for _ in ()).throw(d.CandidateObservationRefusal(kind))
    def popen(command, **kwargs):
        assert 'timeout' not in kwargs; calls.append(('Popen', command, kwargs)); return object()
    def run(command, **kwargs): calls.append(('run', command, kwargs)); return object()
    monkeypatch.setattr(d.subprocess, 'Popen', popen); monkeypatch.setattr(d.subprocess, 'run', run)
    monkeypatch.setattr(d.sys, 'addaudithook', hooks.append)
    d._install_denials(runtime, HEAD, Clock())
    d.subprocess.run(['git', 'status', '--porcelain'], cwd=d.ROOT, capture_output=True)
    d.subprocess.Popen(['git', 'status', '--porcelain'], cwd=d.ROOT)
    checked=[]
    facade=runtime.native.capture._GuardedSourcePath(d.ROOT,lambda:checked.append('guard'))
    d.subprocess.run(['git','show',d.HISTORICAL[0][0]+':'+d.HISTORICAL[0][1][0]],cwd=facade,capture_output=True)
    assert calls[0][2]['timeout'] == 20 and calls[0][2]['env'] == d._environment()
    assert calls[1][0] == 'Popen' and calls[1][2]['env'] == d._environment()
    assert checked==['guard'] and calls[2][2]['cwd']==d.ROOT


def git_device_script(case, *, reverse=False):
    """Real original stdlib constructors; only Git lane metadata is read."""
    return r'''
import importlib.util,json,os,subprocess,sys
from pathlib import Path
from types import SimpleNamespace,FunctionType
path=Path(ROOT_LITERAL)/'scripts/qualify_short_interest_usb_native_candidates.py'
spec=importlib.util.spec_from_file_location('_device_fixture',path)
d=importlib.util.module_from_spec(spec);spec.loader.exec_module(d)
if REVERSE:
 raw=path.read_text().replace('            if git_stdin_device(path, mode, flags, sys._getframe(1)): return\n','')
 ns=dict(d.__dict__);exec(compile(raw,str(path),'exec'),ns);d._install_denials=ns['_install_denials']
original_popen=subprocess.Popen
counts={name:0 for name in ('network','credentials','capture','publication','mutation','subprocess','unrelated_read')}
diagnostic={}
def denied(kind,rule=None,component=None,fields=()):
 counts[kind]+=1;diagnostic.update(rule=rule,component=component,fields=list(fields))
 raise d.CandidateObservationRefusal('denied')
runtime=SimpleNamespace(counters=counts,denied=denied,
 native=SimpleNamespace(capture=SimpleNamespace(_GuardedSourcePath=type('Facade',(),{}))),
 reader=SimpleNamespace(_Read=type('Reader',(),{'__init__':lambda self:None})),usb=SimpleNamespace(INPUTS=()))
clock=d._Clock(10);d._install_denials(runtime,'a'*40,clock)
case=CASE_LITERAL
try:
 if case=='green':
  result=d._git(['rev-parse','HEAD'],'a'*40,clock)
  assert len(result.strip())==40
 elif case=='direct':os.open(os.devnull,os.O_RDWR)
 elif case=='wrong_flags':os.open(os.devnull,os.O_RDWR|os.O_APPEND)
 elif case=='foreign_caller':
  owner=object.__new__(original_popen);owner.returncode=0
  original_popen._get_devnull(owner)
 elif case=='foreign_globals':
  fn=original_popen._get_devnull
  original_popen._get_devnull=FunctionType(fn.__code__,dict(fn.__globals__),fn.__name__,fn.__defaults__,fn.__closure__)
  d._git(['rev-parse','HEAD'],'a'*40,clock)
 elif case=='foreign_code':
  def other(self):return os.open(os.devnull,os.O_RDWR)
  original_popen._get_devnull.__code__=other.__code__
  d._git(['rev-parse','HEAD'],'a'*40,clock)
 elif case=='foreign_wrapper_code':
  subprocess.Popen.__code__=subprocess.Popen.__code__.replace(co_name='FABRICATED_WRAPPER')
  d._git(['rev-parse','HEAD'],'a'*40,clock)
 elif case=='wrong_stdio':subprocess.Popen(['/usr/bin/git','rev-parse','HEAD'],cwd=d.ROOT,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
 elif case=='preexec':subprocess.Popen(['/usr/bin/git','rev-parse','HEAD'],cwd=d.ROOT,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,preexec_fn=lambda:None)
 elif case=='wrong_cwd':subprocess.Popen(['/usr/bin/git','rev-parse','HEAD'],cwd='/',stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
 elif case=='wrong_argv':subprocess.Popen(['/usr/bin/git','checkout','FABRICATED'],cwd=d.ROOT,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
 elif case=='unowned_environment':original_popen(['/usr/bin/git','rev-parse','HEAD'],cwd=d.ROOT,env={'FABRICATED':'private'},stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
 else:raise AssertionError('case')
except d.CandidateObservationRefusal:
 assert case!='green' or REVERSE
 expected='subprocess' if case in ('wrong_cwd','wrong_argv') else 'mutation'
 assert counts[expected]==1 and sum(counts.values())==1
 assert diagnostic==({'rule':'Git_arguments','component':'process','fields':['root']} if expected=='subprocess'
  else {'rule':'write_open','component':'mutation','fields':['flags']})
 print('fixed_private_safe_refusal')
else:
 assert case=='green' and not REVERSE and all(value==0 for value in counts.values())
 print('approved_original_git_device_closed')
'''.replace('ROOT_LITERAL',repr(str(d.ROOT))).replace('REVERSE',repr(reverse)).replace('CASE_LITERAL',repr(case))


@pytest.mark.parametrize('case',('green','direct','wrong_flags','foreign_caller','foreign_globals','foreign_code','foreign_wrapper_code','wrong_stdio','preexec','wrong_cwd','wrong_argv','unowned_environment'))
def test_original_Git_stdin_device_is_only_admitted_for_exact_owned_constructor(case):
    script=git_device_script(case);compile(script,'<fabricated-device>','exec')
    result=subprocess.run([sys.executable,'-I','-B','-c',script],stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=15)
    assert result.returncode==0,result.stderr.decode()
    assert result.stdout==(b'approved_original_git_device_closed\n' if case=='green' else b'fixed_private_safe_refusal\n')
    assert result.stderr==b''


def test_original_Git_stdin_device_omission_causally_refuses_before_launch():
    script=git_device_script('green',reverse=True);compile(script,'<fabricated-device-reversal>','exec')
    result=subprocess.run([sys.executable,'-I','-B','-c',script],stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=15)
    assert result.returncode==0,result.stderr.decode()
    assert result.stdout==b'fixed_private_safe_refusal\n' and result.stderr==b''


def test_bounded_real_pipe_collection_proves_wait_and_both_EOF():
    process = subprocess.Popen([sys.executable, '-I', '-B', '-c', "print('FABRICATED_RECEIPT')"],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True)
    stdout, stderr = d._collect(process, d._Clock(5))
    assert stdout == b'FABRICATED_RECEIPT\n' and stderr == b'' and process.returncode == 0
    assert process.stdout.closed and process.stderr.closed


def test_packet_overrun_is_bounded_and_owned_test_child_is_cleaned():
    process = subprocess.Popen([sys.executable, '-I', '-B', '-c', "import sys;sys.stdout.write('x'*1000000)"],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True)
    try:
        with pytest.raises(d.CandidateObservationRefusal, match='packet'): d._collect(process, d._Clock(5))
    finally:
        if process.poll() is None: os.killpg(process.pid, 9)
        process.communicate(timeout=5)


def test_mutable_coordinate_code_alias_cannot_adopt_a_foreign_frame(monkeypatch):
    process = SimpleNamespace(poll=lambda: None, pid=12345)
    frame = sys._getframe(); monkeypatch.setattr(d, '_COORDINATE_CODE', frame.f_code)
    d._OWNED[0] = process, frame
    monkeypatch.setattr(d.os, 'killpg', lambda *args: pytest.fail('foreign process signalled'))
    with pytest.raises(d.CandidateObservationRefusal, match='cleanup'): d._stop_owned(process)


def test_post_flush_deadline_nonzero_vetoes_printed_positive(monkeypatch):
    class Deadline:
        n = 0
        def check(self):
            self.n += 1
            if self.n == 3: raise d.CandidateObservationRefusal('deadline')
    monkeypatch.setattr(d, 'coordinate', lambda *args: packet())
    monkeypatch.setattr(d, '_PUBLICATION_CLOCK', [Deadline()])
    output = io.BytesIO(); monkeypatch.setattr(d.sys, 'stdout', SimpleNamespace(buffer=output))
    assert d.main([HEAD, REMOTE]) == 2
    assert json.loads(output.getvalue())['status'] == 'closed_offline_candidates_only'


def test_original_byte_import_primitive_keeps_real_package_identity_and_postimport_graph():
    # A fresh interpreter is required: the primitive deliberately refuses any
    # occupied project namespace. Only public repository code is read here.
    code = """
from pathlib import Path
import importlib.util,sys
from types import ModuleType, MappingProxyType
root=Path(ROOT_LITERAL);path=root/'scripts/qualify_short_interest_usb_native_candidates.py'
spec=importlib.util.spec_from_file_location('_fabricated_native_driver',path);d=importlib.util.module_from_spec(spec);spec.loader.exec_module(d)
bodies=MappingProxyType({name:(root/name).read_bytes() for name in d.CODE_FILES})
primitive=ModuleType('_fabricated_native_primitive');exec(compile(bodies[d.PRIMITIVE],str(root/d.PRIMITIVE),'exec'),primitive.__dict__)
runtime=d._Runtime(bodies,primitive)
try:
 runtime.check()
 assert len(runtime.modules)==46
 assert runtime.coverage.candidates is runtime.candidate
 assert runtime.rows.FirstRateRowInventory is runtime.candidate.rows.FirstRateRowInventory
 assert set(runtime.dependencies)=={'pandas','pandas_market_calendars'}
 assert 'encodings.cp437' in sys.modules and 'encodings.utf_8_sig' in sys.modules
 old=tuple(sys.meta_path);sys.meta_path.append(object())
 try:
  try:runtime.check()
  except d.CandidateObservationRefusal:pass
  else:raise AssertionError('postimport mutation accepted')
 finally:sys.meta_path[:]=old
 runtime.check()
 print('canonical_original_bytes_and_types_only')
finally:runtime.close()
assert not any(name.split('.')[0] in ('data','ml','research','scripts') for name in sys.modules)
""".replace('ROOT_LITERAL', repr(str(d.ROOT)))
    result = subprocess.run([sys.executable, '-I', '-B', '-c', code], stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=20)
    assert result.returncode == 0, result.stderr.decode()
    assert result.stdout == b'canonical_original_bytes_and_types_only\n' and result.stderr == b''


def worker_harness(monkeypatch, *, late_source=False, late_runtime=False):
    events = []; runtime = catalogues()
    runtime.reader_failure = (runtime.reader.UsbInspectionRefusal, runtime.reader._CODES,
        runtime.reader.comparison_diagnostic, runtime.reader.comparison_diagnostic.__code__)
    runtime.native_errors = frozenset()
    runtime.relative=SimpleNamespace(final=lambda:events.append('native_closed'))
    class Owned:
        def __init__(self, name): self.name=name; self.failed=False; self.closed=False
        def items(self): return ()
        def close(self, primary=None):
            if self.closed:return
            self.closed=True;events.append(self.name+'_closed')
        def after_close(self):
            events.append(self.name+'_after_close')
            if late_source and self.name=='source':
                self.failed=True;raise RuntimeError('FABRICATED_POST_CLOSE_FAILURE')
    source, interpreter = Owned('source'), Owned('interpreter')
    runtime.usb = SimpleNamespace(_OwnedReads=lambda:source)
    runtime.dependencies = packet()['installed_dependencies'];runtime.check=lambda:events.append('graph')
    runtime.closed=False
    def close():
        if runtime.closed:return
        runtime.closed=True;events.append('runtime_closed')
        if late_runtime:raise RuntimeError('FABRICATED_RUNTIME_CLEANUP_FAILURE')
    runtime.close=close
    monkeypatch.setattr(d,'_bootstrap',lambda *args: ({'fixture.py':b'fixture'}, {}, object()))
    monkeypatch.setattr(d,'_Runtime',lambda *args:runtime)
    monkeypatch.setattr(d,'_code_window',lambda *args:events.append('code_window'))
    monkeypatch.setattr(d,'_runtime_read',lambda *args:(interpreter,SimpleNamespace(audit=lambda:events.append('interpreter_audit'),
        after_close=lambda:events.append('invocation_after_close'))))
    monkeypatch.setattr(d,'_install_denials',lambda *args:runtime.counters)
    monkeypatch.setattr(d, '_compose', lambda *args: {'candidate_sha256': '1' * 64,
        'row_inventory_sha256': '2' * 64, 'native_replay_sha256': '3' * 64, 'dated_class_coverage': coverage_packet()})
    monkeypatch.setattr(d,'_guard',lambda *args:events.append('Git'))
    return runtime,events


@pytest.mark.parametrize('failure',['late_source','late_runtime'])
def test_worker_late_cleanup_failure_overrides_positive_and_closes_other_owners(monkeypatch,failure):
    runtime,events=worker_harness(monkeypatch,**{failure:True})
    value=d.worker(HEAD,REMOTE)
    assert value['status']=='incomplete'
    assert value['cleanup_failed'] is True
    assert 'interpreter_closed' in events and 'source_closed' in events and 'runtime_closed' in events
    assert value['diagnostic']['code'] is None and b'FABRICATED_' not in d.canonical(value)


def test_worker_complete_control_flow_is_source_only_and_one_shot(monkeypatch):
    runtime,events=worker_harness(monkeypatch)
    value=d.worker(HEAD,REMOTE)
    assert value['status']=='closed_offline_candidates_only' and value['authority']==d.authority()
    assert events.index('source_closed')<events.index('runtime_closed')
    assert events.index('interpreter_closed')<events.index('runtime_closed')
    with pytest.raises(d.CandidateObservationRefusal,match='spent'):d.worker(HEAD,REMOTE)


@pytest.mark.parametrize('already_exited',[False,True])
def test_original_coordinator_timeout_signals_only_its_live_original_session(monkeypatch,already_exited):
    runtime,events=worker_harness(monkeypatch);original_popen=subprocess.Popen;original_killpg=os.killpg
    processes=[];signals=[]
    def popen(command,**kwargs):
        assert command==[d.PYTHON,'-I','-B',str(d.ROOT/d.DRIVER),'--worker',HEAD,REMOTE]
        source='pass' if already_exited else 'import time;time.sleep(30)'
        process=original_popen([sys.executable,'-I','-B','-c',source],**kwargs)
        processes.append(process);return process
    def timeout(process,clock):
        if already_exited:process.communicate(timeout=5)
        raise d.CandidateObservationRefusal('timeout')
    def killpg(pid,sig):signals.append((pid,sig));return original_killpg(pid,sig)
    monkeypatch.setattr(d.subprocess,'Popen',popen);monkeypatch.setattr(d,'_collect',timeout)
    monkeypatch.setattr(d.os,'killpg',killpg)
    try:
        with pytest.raises(d.CandidateObservationRefusal,match='timeout'):d.coordinate(HEAD,REMOTE)
        process=processes[0]
        assert process.returncode is not None and process.stdout.closed and process.stderr.closed
        assert signals==([] if already_exited else [(process.pid,9)])
        assert 'interpreter_closed' in events and 'runtime_closed' in events
    finally:
        for process in processes:
            if process.poll() is None:original_killpg(process.pid,9)
            process.communicate(timeout=5)


def invocation_fixture(monkeypatch):
    import stat
    state={'target':d.RUNTIME,'ino':42,'checks':0};events=[]
    def info():
        return SimpleNamespace(st_dev=1,st_ino=state['ino'],st_uid=os.getuid(),st_gid=os.getgid(),
            st_mode=stat.S_IFLNK|0o777,st_nlink=1,st_size=20,st_mtime_ns=1,st_ctime_ns=2,st_flags=0)
    class InvocationPath:
        def lstat(self):state['checks']+=1;return info()
        def resolve(self,strict=False):assert strict is True;return state['target']
    invocation=InvocationPath()
    def path(value):return invocation if value==d.PYTHON else str(value)
    monkeypatch.setattr(d,'Path',path)
    monkeypatch.setattr(d.sys,'executable',d.PYTHON)
    class Base:
        raw=b'FIXED_BASE';digest=d.RUNTIME_SHA256
        def audit(self):events.append('base_audit')
        def close(self):events.append('base_close')
        def after_close(self):events.append('base_after_close')
    base=Base();monkeypatch.setattr(d,'RUNTIME_BYTES',len(base.raw))
    from scripts import qualify_short_interest_usb_rows as old
    runtime=SimpleNamespace(usb=SimpleNamespace(_OwnedReads=old._OwnedReads),reader=SimpleNamespace(_Read=lambda *a,**k:base))
    return state,events,runtime


@pytest.mark.parametrize('change',['target','name'])
def test_invocation_binding_rejects_name_or_target_change_when_original_base_is_unchanged(monkeypatch,change):
    state,events,runtime=invocation_fixture(monkeypatch)
    held,binding=d._runtime_read(runtime,Clock());original=dict(state)
    binding.audit()
    if change=='target':state['target']='/fabricated/foreign_python'
    else:state['ino']+=1
    with pytest.raises(d.CandidateObservationRefusal,match='runtime'):binding.audit()
    state.update(original)
    with pytest.raises(d.CandidateObservationRefusal,match='runtime'):binding.after_close()
    assert events.count('base_audit')>=2 and 'base_after_close' not in events
    held.close()


def test_invocation_change_during_dispatch_vetoes_even_a_closed_fake_child(monkeypatch):
    state,events,runtime=invocation_fixture(monkeypatch)
    held,binding=d._runtime_read(runtime,Clock())
    fake,control=worker_harness(monkeypatch)
    monkeypatch.setattr(d,'_runtime_read',lambda *args:(held,binding))
    process=SimpleNamespace(returncode=0,poll=lambda:0)
    def dispatch(*args,**kwargs):state['target']='/fabricated/foreign_python';return process
    monkeypatch.setattr(d.subprocess,'Popen',dispatch)
    monkeypatch.setattr(d,'_collect',lambda *args:pytest.fail('changed invocation reached collection'))
    with pytest.raises(d.CandidateObservationRefusal,match='runtime'):d.coordinate(HEAD,REMOTE)
    assert 'runtime_closed' in control


def test_validated_original_worker_negative_survives_late_controller_cleanup_failure(monkeypatch):
    runtime,events=worker_harness(monkeypatch,late_runtime=True)
    process=SimpleNamespace(returncode=2,stdout=SimpleNamespace(closed=True),stderr=SimpleNamespace(closed=True),poll=lambda:2)
    monkeypatch.setattr(d.subprocess,'Popen',lambda *args,**kwargs:process)
    raw=d.canonical(negative())+b'\n'
    monkeypatch.setattr(d,'_collect',lambda *args:(raw,b''))
    output=io.BytesIO();monkeypatch.setattr(d.sys,'stdout',SimpleNamespace(buffer=output))
    assert d.main([HEAD,REMOTE])==2
    value=json.loads(output.getvalue());saved=value['validated_worker_failure']
    assert saved['original_packet_sha256']==d.digest(raw)
    assert saved['diagnostic']==negative()['diagnostic']
    assert value['diagnostic']['stage']=='coordinator' and value['diagnostic']['family']=='unknown'
    assert b'FABRICATED_RUNTIME_CLEANUP_FAILURE' not in output.getvalue()


def test_unvalidated_or_nonterminated_worker_payload_is_never_latched(monkeypatch):
    runtime,events=worker_harness(monkeypatch)
    process=SimpleNamespace(returncode=0,stdout=SimpleNamespace(closed=True),stderr=SimpleNamespace(closed=True),poll=lambda:0)
    monkeypatch.setattr(d.subprocess,'Popen',lambda *args,**kwargs:process)
    monkeypatch.setattr(d,'_collect',lambda *args:(d.canonical(negative())+b'\n',b''))
    with pytest.raises(d.CandidateObservationRefusal,match='exit'):d.coordinate(HEAD,REMOTE)
    assert d._WORKER_NEGATIVE[0] is None


def relative_native_script(tmp_path, case='green', reverse=False):
    # The registered native parent/control replay is a named toy seam. All
    # directory constructors, ReadOnlyCustody wrappers, read_owned_source,
    # code/globals/callsites and actual relative dir-FD syscalls are original.
    code=r'''
import ast,importlib.util,json,os,sys
from pathlib import Path
from types import ModuleType,MappingProxyType
root=Path(ROOT_LITERAL);fake=Path(TMP_LITERAL);case=CASE_LITERAL
path=root/'scripts/qualify_short_interest_usb_native_candidates.py'
spec=importlib.util.spec_from_file_location('_relative_native_driver',path);d=importlib.util.module_from_spec(spec);spec.loader.exec_module(d)
bodies={name:(root/name).read_bytes() for name in d.CODE_FILES}
def assign(raw,name,value):
 text=raw.decode();tree=ast.parse(text);node=next(n for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id==name for t in n.targets))
 lines=text.splitlines(True);lines[node.lineno-1:node.end_lineno]=[name+' = '+repr(value)+'\n'];return ''.join(lines).encode()
bodies['scripts/load_short_interest_native_identity_continuation.py']=assign(bodies['scripts/load_short_interest_native_identity_continuation.py'],'FILE_COUNT',1)
fixture=r"""
from contextlib import contextmanager as _toy_context
from types import SimpleNamespace as _toy_namespace,FunctionType as _toy_function
_toy_case=CASE_LITERAL
@_toy_context
def load_batched_for_current_runtime(root,*,runtime_head,actual_remote):
 local=lambda:None
 state={'completed_reports':[{'report_path':'date-%03d.qualified.private.json'%i} for i in range(1,45)],
  'source_inventory_sha256':'a'*64,'failed_request_sha256':'b'*64,'failed_start_bytes_sha256':'c'*64}
 source=object.__new__(capture.ParentIdentity)
 metadata=stream.canonical_json(state);partial=();index=_toy_namespace(metadata=lambda:{})
 anchor=(metadata,partial,index)
 for key,value in (('_metadata',metadata),('_partial',partial),('_index',index),('_anchor',anchor),('_anchor_identity',anchor)):
  object.__setattr__(source,key,value)
 directory=root/base.CHILD
 if _toy_case=='wrong_root':directory=directory.parent/'wrong-child'
 with ReadOnlyCustody(directory,local) as child,ReadOnlyCustody(root/capture.SOURCE,local) as original:
  names=child.names()
  if _toy_case=='wrong_caller':base.read_owned_source(child._anchor[0],'protocol.private.json',65536)
  elif _toy_case=='foreign_globals':
   foreign=_toy_function(base.read_owned_source.__code__,dict(base.read_owned_source.__globals__))
   foreign(child._anchor[0],'protocol.private.json',65536,parent=False)
  elif _toy_case=='wrong_name':child.read('unknown.private.json',65536)
  elif _toy_case=='late_drift':
   old=capture.os.stat;target=directory
   def changed(path,*args,**kwargs):
    value=old(path,*args,**kwargs)
    if path==target:
     return _toy_namespace(**{name:(getattr(value,name)+1 if name=='st_ino' else getattr(value,name)) for name in
      ('st_mode','st_uid','st_dev','st_ino')})
    return value
   capture.os.stat=changed
   try:child.read('protocol.private.json',base.maximum('protocol.private.json'))
   finally:capture.os.stat=old
  else:
   assert child.read('protocol.private.json',base.maximum('protocol.private.json'))==b'FABRICATED'
   budget='budget-'+stream.hash_payload({key:state[key] for key in ('source_inventory_sha256','failed_request_sha256','failed_start_bytes_sha256')}
    |{'purpose':'single_explicit_native_identity_manual_continuation'})+'.json'
   assert child.read(budget,65536,parent=True)==b'FABRICATED'
   assert original.read('date-001.qualified.private.json',capture.identity.MAXIMUM_DATE_REPORT_BYTES)==b'FABRICATED'
  yield None
"""
bodies['scripts/read_short_interest_native_identity_continuation.py']+=fixture.encode()
primitive=ModuleType('_relative_primitive');exec(compile(bodies[d.PRIMITIVE],str(root/d.PRIMITIVE),'exec'),primitive.__dict__)
d.ROOT=fake
runtime=d._Runtime(MappingProxyType(bodies),primitive)
child=fake/runtime.native.base.CHILD;original=fake/runtime.native.capture.SOURCE
for directory in (child.parent,child,original.parent,original,child.parent/'wrong-child',fake/'wrong-fd'):
 directory.mkdir(parents=True,exist_ok=True);directory.chmod(0o700)
state={'source_inventory_sha256':'a'*64,'failed_request_sha256':'b'*64,'failed_start_bytes_sha256':'c'*64,
 'purpose':'single_explicit_native_identity_manual_continuation'}
budget='budget-'+d.digest(d.canonical(state))+'.json'
for member_path in (child/'protocol.private.json',child.parent/budget,original/'date-001.qualified.private.json'):
 member_path.write_bytes(b'FABRICATED');member_path.chmod(0o600)
wrongfd=os.open(fake/'wrong-fd',os.O_RDONLY|os.O_DIRECTORY)
head,remote='a'*40,'b'*40
def spy(event,args):
 if event!='open' or case not in ('wrong_flags','wrong_fd'):return
 frame=sys._getframe(1)
 if case=='wrong_flags' and frame.f_code is runtime.relative.ctor.__code__ and args[0]==child.name:
  runtime.relative.admit(args[0],args[2]|os.O_NONBLOCK,frame)
 if case=='wrong_fd' and frame.f_code is runtime.relative.read.__code__:
  frame.f_locals['directory_fd']=wrongfd
sys.addaudithook(spy)
if REVERSE_LITERAL:
 original_policy=d._install_denials
 source=path.read_text().replace('return relative.admit(path, flags, sys._getframe(1))',"denied('unrelated_read', 'read_unregistered', 'other_read', ('root',))")
 ns=dict(d.__dict__);exec(compile(source,str(path),'exec'),ns);ns['ROOT']=fake;d._install_denials=ns['_install_denials']
try:
 counters=d._install_denials(runtime,head,d._Clock(20),remote)
 error=None
 try:
  with runtime.native.load_batched_for_current_runtime(fake,runtime_head=head,actual_remote=remote):pass
 except BaseException as value:error=value
 if case=='green':
  assert error is None,d.canonical({'failure':d._failure(error,{'stage':'native'},runtime),'first_denial':runtime.first_denial}).decode()
  runtime.relative.final();assert all(value==0 for value in counters.values()) and runtime.first_denial is None
 else:
  assert error is not None
  if case=='late_drift':
   detail=d._failure(error,{'stage':'native'},runtime)
   assert detail['family']=='native' and detail['code']=='owned_output_directory_inode_changed',d.canonical({'failure':detail,'first_denial':runtime.first_denial}).decode()
  else:
   assert type(error) is d.CandidateObservationRefusal and runtime.first_denial is not None,d.canonical({'failure':d._failure(error,{'stage':'native'},runtime),'first_denial':runtime.first_denial}).decode()
   assert counters['unrelated_read']==1
 print('bounded_original_native_relative_'+case)
finally:
 os.close(wrongfd);runtime.close()
'''
    return code.replace('ROOT_LITERAL',repr(str(d.ROOT))).replace('TMP_LITERAL',repr(str(tmp_path)))\
        .replace('CASE_LITERAL',repr(case)).replace('REVERSE_LITERAL',repr(reverse))


@pytest.mark.parametrize('case',['green','wrong_caller','foreign_globals','wrong_name','wrong_flags','wrong_fd','wrong_root','late_drift'])
def test_original_native_relative_fd_policy_and_wrong_bindings(tmp_path,case):
    result=subprocess.run([sys.executable,'-I','-B','-c',relative_native_script(tmp_path,case)],
        stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=25)
    assert result.returncode==0,result.stderr.decode()
    assert result.stdout==('bounded_original_native_relative_'+case+'\n').encode() and result.stderr==b''


def test_original_native_relative_omission_is_causally_red_without_source_data(tmp_path):
    result=subprocess.run([sys.executable,'-I','-B','-c',relative_native_script(tmp_path,'green',reverse=True)],
        stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=25)
    assert result.returncode!=0 and b'AssertionError' in result.stderr


def test_v2_first_denial_is_fixed_private_and_never_replaced():
    value=SimpleNamespace(first_denial=None,counters=dict.fromkeys(SEAMS,0))
    with pytest.raises(d.CandidateObservationRefusal,match='denied'):
        d._Runtime.denied(value,'unrelated_read','native_caller','native_relative',('caller','globals'))
    first=copy.deepcopy(value.first_denial)
    with pytest.raises(d.CandidateObservationRefusal,match='denied'):
        d._Runtime.denied(value,'unrelated_read','native_member','native_child_member',('name',))
    assert value.first_denial==first and value.counters['unrelated_read']==2
    d._first_denial(value.first_denial)


@pytest.mark.parametrize('value',[{'rule':'/private/raw','component':'other_read','fields':[]},
    {'rule':'native_member','component':'native_child_member','fields':['RAW_PRIVATE_VALUE']},
    {'rule':'native_member','component':'native_child_member','fields':[{'raw':'private'}]},
    {'rule':'native_member','component':'native_child_member','fields':['name'],'value':'private'}])
def test_v2_first_denial_cannot_forward_paths_values_or_extra_nested_data(value):
    with pytest.raises(d.CandidateObservationRefusal,match='packet'):d._first_denial(value)


def test_genuine_canonical_factories_original_Read_and_streaming_binder_with_fabricated_files(tmp_path):
    # Only the old native directory-replay boundary is explicitly substituted:
    # its replacement yields genuine canonical dated qualifications and index.
    # The four physical files, unchanged original _Read, canonical row factory,
    # native factories, streaming binder, source close checks and RAM graph are
    # real. No production source, USB path, saved summary or raw-caller cast is used.
    code = r'''
import ast,hashlib,importlib.util,io,json,os,sys,zipfile
from pathlib import Path
from types import ModuleType,MappingProxyType
root=Path(ROOT_LITERAL);tmp=Path(TMP_LITERAL)
path=root/'scripts/qualify_short_interest_usb_native_candidates.py'
spec=importlib.util.spec_from_file_location('_fabricated_native_driver',path);d=importlib.util.module_from_spec(spec);spec.loader.exec_module(d)
header='settlement_date,short_interest,avg_daily_share_volume,days_to_cover\n'
from datetime import date,timedelta
dates=tuple((date(2022,1,15)+timedelta(days=14*i)).isoformat() for i in range(112))
def zipped(content):
 out=io.BytesIO()
 with zipfile.ZipFile(out,'w',zipfile.ZIP_STORED) as z:
  item=zipfile.ZipInfo('FABRICATED_short_interest.csv',(2020,1,1,0,0,0));item.create_system=3;item.external_attr=0o600<<16
  z.writestr(item,content)
 return out.getvalue()
full=zipped(header+''.join(at+',12,4,3\n' for at in dates))
year=zipped(header+''.join(at+',12,4,3\n' for at in dates if at.startswith('2026-')))
readme=b'FABRICATED ONLY\n'
blobs={'full':full,'year':year,'readme':readme}
blobs['manifest']=d.canonical({'fundamentals/Short_Interest/'+name:{'ok':True,'bytes':len(raw),'md5':hashlib.md5(raw).hexdigest()}
 for name,raw in (('Full_Dataset',full),('2026_data_only',year),('Read_Me_Documentation',readme))})
pins=tuple((role,len(blobs[role]),d.digest(blobs[role])) for role in ('full','year','manifest','readme'))
inputs=tuple((role,role+'.fixture',len(blobs[role]),d.digest(blobs[role])) for role in ('full','year','manifest','readme'))
for role,name,size,sha in inputs:
 p=tmp/name;p.write_bytes(blobs[role]);p.chmod(0o600)
bodies={name:(root/name).read_bytes() for name in d.CODE_FILES}
def assign(raw,name,value):
 text=raw.decode();tree=ast.parse(text);node=next(n for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id==name for t in n.targets))
 lines=text.splitlines(True);lines[node.lineno-1:node.end_lineno]=[name+' = '+repr(value)+'\n'];return ''.join(lines).encode()
bodies['research/short_interest_etf/firstrate_short_interest_inspection.py']=assign(bodies['research/short_interest_etf/firstrate_short_interest_inspection.py'],'_PINS',{role:(size,sha) for role,size,sha in pins})
bodies['research/short_interest_etf/firstrate_short_interest_rows.py']=assign(bodies['research/short_interest_etf/firstrate_short_interest_rows.py'],'PINS',pins)
bodies['scripts/qualify_short_interest_usb_rows.py']=assign(bodies['scripts/qualify_short_interest_usb_rows.py'],'INPUTS',inputs)
native_fixture=r"""
from contextlib import contextmanager as _fixture_contextmanager
from types import SimpleNamespace as _fixture_namespace
import io as _fixture_io,zipfile as _fixture_zip,urllib.parse as _fixture_url
_fixture_closed=_fixture_namespace(value=False)
@_fixture_contextmanager
def load_batched_for_current_runtime(root,*,runtime_head,actual_remote):
 dates=FIXTURE_DATES
 out=_fixture_io.BytesIO()
 with _fixture_zip.ZipFile(out,'w',_fixture_zip.ZIP_STORED) as z:
  z.writestr('tickers.csv','table,permaticker,ticker,exchange,isdelisted,category,figi\nstocks,1,FABRICATED,XNYS,N,Domestic Common Stock Primary Class,BBG000000001\n')
 i=capture.identity
 archive=i.master.CapturedSharadarMasterArchive('tickers',out.getvalue(),i.master.request_sha256('download-tickers'))
 index=i.build_composite_native_index(archive)
 item={'ticker':'FABRICATED','composite_figi':'BBG000000001','share_class_figi':'BBG000000002','locale':'us','market':'stocks','type':'CS','active':True,'primary_exchange':'XNYS','currency_name':'usd','cik':'0000000001'}
 reports=[];now='2026-10-14T01:00:00Z'
 for at in dates:
  pages=[]
  for active in (True,False):
   url=i.ENDPOINT+'?'+_fixture_url.urlencode(i.request_descriptor(at,active)['params'])
   raw=stream.canonical_json({'status':'OK','results':[item] if active else []}).encode()
   pages.append(i.CapturedDatedIdentityPage(at,active,1,url,raw,now,now,200,'application/json'))
  reports.append(i.qualify_dated_identity(tuple(pages),index,query_date=at,started_at=now,retrieved_at=now))
 source=_fixture_namespace(_index=index,check=lambda:None)
 metadata={'parent_source':{'original_native_index':index.metadata(),'dates':list(dates)}}
 replay=_fixture_namespace(_source=source,check=lambda:None,payload=lambda:metadata)
 yield replay,iter(reports)
 _fixture_closed.value=True
""".replace('FIXTURE_DATES',repr(dates))
bodies['scripts/read_short_interest_native_identity_continuation.py']+=native_fixture.encode()
# This fixture owns only its synthetic source files. Anchor the reader at that
# tree so unrelated activity in shared ancestors such as /private/tmp cannot
# change a pinned directory stamp. Full stamps and descriptor checks remain.
reader_name='scripts/inspect_short_interest_usb_archive.py';reader_raw=bodies[reader_name].decode()
for original,fabricated,count in (
    ('os.open("/", os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)','os.open('+repr(str(tmp))+', os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)',1),
    ('self.path.parts[1:-1]','self.path.relative_to(Path('+repr(str(tmp))+')).parts[:-1]',1),
    ('os.stat("/", follow_symlinks=False)','os.stat('+repr(str(tmp))+', follow_symlinks=False)',2),
    ('current = Path("/")','current = Path('+repr(str(tmp))+')',1)):
 assert reader_raw.count(original)==count
 reader_raw=reader_raw.replace(original,fabricated)
bodies[reader_name]=reader_raw.encode()
primitive=ModuleType('_fixture_primitive');exec(compile(bodies[d.PRIMITIVE],str(root/d.PRIMITIVE),'exec'),primitive.__dict__)
runtime=d._Runtime(MappingProxyType(bodies),primitive);owned=runtime.usb._OwnedReads();d.USB=tmp
try:
 counters=d._install_denials(runtime,'a'*40,d._Clock(20))
 result=d._compose(runtime,'a'*40,'b'*40,d._Clock(20),{'stage':'source'},owned)
 assert runtime.native._fixture_closed.value is True
 assert all(len(result[key])==64 for key in ('candidate_sha256','row_inventory_sha256','native_replay_sha256'))
 coverage=result['dated_class_coverage']
 assert coverage['candidate_sha256']==result['candidate_sha256']
 assert coverage['role_summaries']['full']['rows']==112
 assert coverage['role_summaries']['full']['exact_dated_class_candidate_rows']==112
 assert coverage['role_summaries']['year']['rows']==sum(at.startswith('2026-') for at in dates)
 assert coverage['authority']['recovery_reduction_authorized'] is False
 source=next(iter(runtime.rows._INVENTORIES.values()))[0]
 candidate=next(iter(runtime.candidate._ISSUED.values()))[0]
 summary=candidate.private_summary()
 assert summary['source_rows_emitted']==source.private_summary()['all_lexical_rows_visited']
 assert summary['authority']['actual_input_execution_admitted'] is False
 assert summary['full_primary_year_comparison_only'] is True
 for item in owned.items():item.audit()
 owned.close();owned.after_close();runtime.check()
 assert all(value==0 for value in counters.values())
 print('genuine_fabricated_read_canonical_factories_and_binder_closed')
finally:
 owned.close();runtime.close()
'''.replace('ROOT_LITERAL', repr(str(d.ROOT))).replace('TMP_LITERAL', repr(str(tmp_path)))
    result = subprocess.run([sys.executable, '-I', '-B', '-c', code], stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30)
    assert result.returncode == 0, result.stderr.decode()
    assert result.stdout == b'genuine_fabricated_read_canonical_factories_and_binder_closed\n' and result.stderr == b''


@pytest.mark.parametrize('fault,code',[('source_pin','source'),('dates','source'),('index','source'),
    ('row_count','conservation'),('candidate_count','conservation'),('inventory','conservation')])
def test_composition_refuses_each_original_disagreement(fault,code):
    events=[];runtime=fixture_runtime(events)
    if fault=='source_pin':runtime.usb.INPUTS=(('full','fabricated',10,'0'*64),)
    elif fault in ('dates','index'):
        original=runtime.native.load_batched_for_current_runtime
        @contextmanager
        def changed(root,**kw):
            with original(root,**kw) as (replayed,dates):
                parent=dict(replayed.payload()['parent_source'])
                if fault=='dates':parent['dates']=['changed',*parent['dates'][1:]]
                else:parent['original_native_index']={'native':'changed'}
                replayed.payload=lambda:{'parent_source':parent};yield replayed,dates
        runtime.native.load_batched_for_current_runtime=changed
    else:
        bind=runtime.candidate.bind_first_rate_native_candidates
        def altered(*args,**kwargs):
            value=bind(*args,**kwargs);summary=value.private_summary
            patch={'row_count':{'source_rows_emitted':3},'inventory':{'source_row_inventory_sha256':'9'*64}}.get(fault,{})
            value.private_summary=lambda:{**summary(),**patch}
            if fault=='candidate_count':value.iter_private_candidates=lambda:(x for x in (b'ONLY_ONE',))
            return value
        runtime.candidate.bind_first_rate_native_candidates=altered
    with pytest.raises(d.CandidateObservationRefusal,match='^'+code+'$'):
        d._compose(runtime,HEAD,REMOTE,Clock(),{'stage':'source'},SimpleNamespace(add=lambda x:x))


@pytest.mark.parametrize('role',['worker','coordinator'])
def test_expired_deadline_still_publishes_the_refusal(monkeypatch,role):
    class Expired:
        def check(self):raise d.CandidateObservationRefusal('deadline')
    def expired(*args):d._PUBLICATION_CLOCK[0]=Expired();raise d.CandidateObservationRefusal('deadline')
    monkeypatch.setattr(d,'worker' if role=='worker' else 'coordinate',expired)
    if role=='coordinator':monkeypatch.setattr(d,'_WORKER_NEGATIVE',[(d.canonical(negative()),'e'*64)])
    output=io.BytesIO();monkeypatch.setattr(d.sys,'stdout',SimpleNamespace(buffer=output))
    assert d.main([*(['--worker'] if role=='worker' else []),HEAD,REMOTE])==2
    value=json.loads(output.getvalue())
    assert value['status']=='incomplete' and value['diagnostic']['code']=='deadline'
    if role=='coordinator':assert value['validated_worker_failure']['original_packet_sha256']=='e'*64


def test_expired_deadline_never_publishes_a_positive(monkeypatch):
    class Expired:
        def check(self):raise d.CandidateObservationRefusal('deadline')
    def late(*args):d._PUBLICATION_CLOCK[0]=Expired();return packet()
    monkeypatch.setattr(d,'worker',late);output=io.BytesIO();monkeypatch.setattr(d.sys,'stdout',SimpleNamespace(buffer=output))
    assert d.main(['--worker',HEAD,REMOTE])==2 and output.getvalue()==b''


def test_git_timeout_is_classified_and_marks_closure_unknown(monkeypatch):
    def slow(command,**kwargs):raise subprocess.TimeoutExpired(command,kwargs['timeout'])
    monkeypatch.setattr(d.subprocess,'run',slow)
    with pytest.raises(d.CandidateObservationRefusal,match='^Git$'):d._git(['rev-parse','HEAD'],HEAD,Clock())
    assert d._UNKNOWN==[True]


def test_cleanup_failure_never_replaces_the_original_refusal(monkeypatch):
    runtime,events=worker_harness(monkeypatch,late_runtime=True)
    process=SimpleNamespace(returncode=2,stdout=SimpleNamespace(closed=True),stderr=SimpleNamespace(closed=True),poll=lambda:2)
    monkeypatch.setattr(d.subprocess,'Popen',lambda *args,**kwargs:process)
    monkeypatch.setattr(d,'_collect',lambda *args:(b'',b'FABRICATED_STDERR'))
    output=io.BytesIO();monkeypatch.setattr(d.sys,'stdout',SimpleNamespace(buffer=output))
    assert d.main([HEAD,REMOTE])==2
    value=json.loads(output.getvalue())
    assert value['diagnostic']['code']=='stderr' and value['cleanup_failed'] is True


def test_native_root_prefix_rejects_parent_traversal():
    code=r"""
import sys
from types import SimpleNamespace
from scripts import qualify_short_interest_usb_native_candidates as d
from tests.test_short_interest_usb_native_candidates import catalogues,Clock
hooks=[];d.sys=SimpleNamespace(**{**vars(sys),'addaudithook':hooks.append})
runtime=catalogues();runtime.usb=SimpleNamespace(INPUTS=())
def denied(kind,*unused):runtime.counters[kind]+=1;raise d.CandidateObservationRefusal('denied')
runtime.denied=denied
counters=d._install_denials(runtime,'a'*40,Clock());root=str(d.ROOT/d.NATIVE_ROOTS[0])
hooks[0]('open',(root+'/child.json','r',0))
for path in (root+'/../../../.git/config',root+'/./child.json'):
 try:hooks[0]('open',(path,'r',0))
 except Exception as error:assert error.args==('denied',),error
 else:raise AssertionError(path)
print(counters['unrelated_read'])
"""
    result=subprocess.run([sys.executable,'-B','-c',code],cwd=d.ROOT,capture_output=True,timeout=60,
        env={**os.environ,'PYTHONPATH':str(d.ROOT)})
    assert result.returncode==0,result.stderr.decode()[-900:]
    assert result.stdout==b'2\n'


@pytest.mark.parametrize("phase, entry", [
    ("code_preflight", "_code_window"),
    ("runtime_preflight", "_runtime_read"),
])
def test_preflight_custody_refusal_distinguishes_code_and_runtime(monkeypatch, phase, entry):
    runtime, events = worker_harness(monkeypatch)

    def refuse(*args):
        raise runtime.reader.UsbInspectionRefusal("original_directory_changed")

    monkeypatch.setattr(d, entry, refuse)
    packet = d.worker(HEAD, REMOTE)
    assert packet["status"] == "incomplete"
    assert packet["diagnostic"]["stage"] == phase
    assert packet["diagnostic"]["code"] == "original_directory_changed"
    assert packet["seam_attempts"] == {}
    assert "runtime_closed" in events
    assert d._packet(d.canonical(packet) + b"\n", HEAD, REMOTE, None, runtime) == packet


@pytest.fixture
def original_code_window(tmp_path, monkeypatch):
    from scripts import inspect_short_interest_usb_archive as reader
    from scripts.qualify_short_interest_usb_rows import _OwnedReads

    root = tmp_path.resolve() / 'Documents' / 'lane'
    root.mkdir(parents=True)
    names = ('first.py', 'second.py')
    bodies = {name: (name + '\n').encode() for name in names}
    for name in names:
        (root / name).write_bytes(bodies[name])
    stamps = {name: d._stamp((root / name).stat()) for name in names}
    runtime = SimpleNamespace(reader=reader, usb=SimpleNamespace(_OwnedReads=_OwnedReads),
        check=lambda: None)
    monkeypatch.setattr(d, 'ROOT', root)
    monkeypatch.setattr(d, 'CODE_FILES', names)

    def touch_documents():
        doc = root.parent
        original = doc.stat()
        os.utime(doc, ns=(original.st_atime_ns, original.st_mtime_ns - 2_000_000_000))

    return runtime, bodies, stamps, touch_documents


def test_commit_lookups_finish_before_original_code_window(original_code_window, monkeypatch):
    runtime, bodies, stamps, touch_documents = original_code_window
    lookups = []

    def committed(args, head, clock):
        assert args[0] == 'show' and head == HEAD
        commit, name = args[1].split(':')
        assert commit == HEAD
        lookups.append(name)
        touch_documents()
        return bodies[name]

    monkeypatch.setattr(d, '_git', committed)
    d._code_window(runtime, bodies, stamps, HEAD, Clock())
    assert lookups == list(bodies)


def test_document_stamp_drift_inside_original_code_window_still_refuses(original_code_window, monkeypatch):
    runtime, bodies, stamps, touch_documents = original_code_window
    monkeypatch.setattr(d, '_git', lambda args, head, clock: bodies[args[1].split(':')[1]])
    runtime.check = touch_documents
    with pytest.raises(runtime.reader.UsbInspectionRefusal, match='original_directory_changed'):
        d._code_window(runtime, bodies, stamps, HEAD, Clock())


@pytest.mark.parametrize('mismatch', ['commit_bytes', 'original_stamp'])
def test_code_window_refuses_changed_commit_bytes_or_bootstrap_stamp(original_code_window, monkeypatch, mismatch):
    runtime, bodies, stamps, unused_touch = original_code_window
    original = 'first.py'
    if mismatch == 'original_stamp':
        old = stamps[original]
        stamps[original] = (*old[:7], old[7] - 2_000_000_000, *old[8:])

    def committed(args, head, clock):
        name = args[1].split(':')[1]
        return b'other bytes' if name == original and mismatch == 'commit_bytes' else bodies[name]

    monkeypatch.setattr(d, '_git', committed)
    with pytest.raises(d.CandidateObservationRefusal, match='^code$'):
        d._code_window(runtime, bodies, stamps, HEAD, Clock())
