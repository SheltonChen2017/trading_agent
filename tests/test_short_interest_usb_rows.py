"""Fresh original-byte row qualification uses fabricated inputs only."""
from __future__ import annotations

import copy
import base64
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
DRIVER = ROOT / 'scripts/qualify_short_interest_usb_rows.py'


def fresh(monkeypatch):
    name = '_si_usb_rows_driver_test'
    spec = importlib.util.spec_from_file_location(name, DRIVER)
    q = importlib.util.module_from_spec(spec); monkeypatch.setitem(sys.modules, name, q)
    spec.loader.exec_module(q)
    return q


def test_registered_policy_is_new_finite_local_only_and_no_legacy_namespace(monkeypatch):
    q = fresh(monkeypatch); q._registered(); p = q.policy()
    assert (p['worker_seconds'], p['controller_seconds']) == (3600, 3630)
    assert p['authority_id'] == 'SI-AUTH-20261107-01' and p['decision_id'] == 'SI-DEC-20261107-01'
    assert len(p['code_files']) == len(set(p['code_files'])) == 6
    assert p['authority']['owner_local_offline_only'] is True
    assert p['authority']['source_admitted'] is p['authority']['qc_authorized'] is False
    assert p['authority']['new_STARTs'] == p['authority']['new_charged_bytes'] == 0
    assert 'load_short_interest_usb_observation.py' not in repr(p)
    assert 'no_persistence' in p['attempt'] and 'no_retry' in p['attempt']


@pytest.fixture
def world(monkeypatch, tmp_path):
    q = fresh(monkeypatch); events = []; ticks = [0]; readers = []; graphs = []
    monkeypatch.setattr(q.time, 'monotonic_ns', lambda: ticks[0])
    monkeypatch.setattr(q, 'ROOT', tmp_path); monkeypatch.setattr(q, 'USB', tmp_path / 'usb')
    source = {role: role.encode() for role in ('full', 'year', 'manifest', 'readme')}
    monkeypatch.setattr(q, 'INPUTS', tuple((key, key, len(raw), q.digest(raw)) for key, raw in source.items()))
    bodies = {name: ('fabricated-code:' + name).encode() for name in q.CODE_FILES}
    initial = {name: (index,) * 10 for index, name in enumerate(q.CODE_FILES, 1)}
    roles = {role: {'archive_sha256': q.digest(source[role]), 'member_count': 1, 'rows': 2,
        'structurally_clear_rows': 2, 'quarantined_rows': 0, 'empty_members': 0, 'row_reason_counts': {},
        'origin_disposition_sha256': 'e' * 64,
        'contribution_role': 'primary_full' if role == 'full' else 'comparison_year_only'} for role in ('full', 'year')}
    private = {'schema': q.MODEL_SCHEMA, 'policy_sha256': q.MODEL_POLICY_SHA256,
        'inspection_sha256': 'f' * 64, 'role_summaries': roles, 'primary_population_role': 'full',
        'year_rows_add_to_population': False, 'all_lexical_rows_visited': 4,
        'source_custody_observed_by_this_pure_model': False, 'authority': q._inventory_authority(),
        'pair_consistency': {'paired_member_mismatches': 0, 'year_is_exact_full_2026_token_multiset_subset': True}}
    private['row_inventory_sha256'] = q.digest(q.canonical(private))
    class Row:
        def canonical_bytes(self): return b'fabricated-private-row'
    class Inventory:
        def __init__(self): self.exhausted = False
        def iter_private_rows(self):
            events.append('model-enter')
            assert all(item.close_count == 0 for item in readers if item.role == 'source')
            yield Row(); yield Row(); self.exhausted = True; events.append('model-exhausted')
        def private_summary(self):
            assert self.exhausted
            return copy.deepcopy(private)
        @property
        def sha256(self): return q.digest(q.canonical(private))
    class Read:
        def __init__(self, path, maximum, clock, **kwargs):
            self.path = Path(path); self.clock = clock; self.close_count = 0; self.failed = False
            self.fds = [object()]
            relative = str(self.path.relative_to(tmp_path)) if self.path.is_relative_to(tmp_path) else None
            if relative in bodies:
                self.role = 'code'; self.raw = bodies[relative]; self.original = initial[relative]
            elif relative is not None and relative.startswith('usb/'):
                self.role = 'source'; self.raw = source[relative.split('/')[-1]]; self.original = (20,) * 10
            elif str(self.path) == q.PYTHON:
                self.role = 'runtime'; self.raw = b'runtime'; self.original = (30,) * 10
            else: raise AssertionError('unexpected fixture read')
            self.digest = q.digest(self.raw); readers.append(self); events.append('open-' + self.role)
        def audit(self):
            assert self.close_count == 0, 'audit of already-closed original'
            events.append('audit-' + self.role)
        def close(self):
            self.close_count += 1; events.append('close-' + self.role)
            assert self.close_count == 1, 'original Read.close is not idempotent'
            self.fds.clear()
        def after_close(self):
            assert self.close_count == 1
            events.append('after-' + self.role)
    class Graph:
        def __init__(self, unused):
            self.reader = SimpleNamespace(_Read=Read, _CODES={'original_file_stamp_changed'},
                _PHASES={'held_audit'}, _RELATIONS={'file_descriptor_after_bytes_vs_original'}, _STAMP_FIELDS={'ctime_ns'})
            self.model = SimpleNamespace(FirstRatePrivateRow=Row, build_registered_row_inventory=lambda **unused: Inventory(), _CODES={'changed'})
            self.close_count = 0; graphs.append(self)
        def check(self): events.append('graph-check')
        def close(self):
            self.close_count += 1; events.append('graph-close')
            assert self.close_count == 1
    def guard(clock, head, remote):
        clock.check(); events.append('Git-final-boundary')
    monkeypatch.setattr(q, '_Graph', Graph)
    monkeypatch.setattr(q, '_bootstrap', lambda *args: (dict(bodies), dict(initial)))
    monkeypatch.setattr(q, '_guard', guard)
    real_install_audit = q._install_audit
    monkeypatch.setattr(q, '_install_audit', lambda *args: {'failed': False, 'denials': 0})
    monkeypatch.setattr(q, 'PYTHON_BYTES', len(b'runtime')); monkeypatch.setattr(q, 'PYTHON_SHA256', q.digest(b'runtime'))
    h = SimpleNamespace(q=q, events=events, ticks=ticks, readers=readers, graphs=graphs,
        bodies=bodies, initial=initial, source=source, private=private, head='a' * 40, remote='b' * 40)
    h.real_install_audit = real_install_audit
    h.run = lambda: q.run_registered(h.head, h.remote, 'c' * 64)
    return h


def test_every_original_source_is_closed_exactly_once_before_a_positive(world):
    h = world; value = h.run(); packet = json.loads(value.private_packet())
    assert packet['all_original_source_contexts_closed'] is True
    assert all(item.close_count == 1 for item in h.readers)
    assert all(graph.close_count == 1 for graph in h.graphs)


def packet_for(h):
    q = h.q
    return q.canonical({'schema': q.SCHEMA + '-private', 'status': 'closed_offline_original_row_inventory_only',
        'runtime_head': h.head, 'matching_remote': h.remote, 'protocol_sha256': q.PROTOCOL_SHA256,
        'code_mapping_sha256': q.digest(q.canonical({key: q.digest(raw) for key, raw in h.bodies.items()})),
        'private_inventory': h.private, 'private_inventory_sha256': q.digest(q.canonical(h.private)),
        'source_original10_sha256': 'd' * 64, 'all_original_source_contexts_closed': True,
        'all_code_windows_closed': True, 'authority': q.authority()})


def fake_process(h, monkeypatch, *, code=0, stderr=b'', raw=None, closed=True, timeout=False):
    calls = []
    class Child:
        def __init__(self, command, **kwargs):
            self.command = command; self.kwargs = kwargs; self.returncode = None; self.killed = False
            self.pid = 98765
            self.stdout = SimpleNamespace(closed=closed); self.stderr = SimpleNamespace(closed=closed)
            calls.append(self)
        def communicate(self, timeout):
            if timeout is not None and not self.killed and fail_timeout:
                raise subprocess.TimeoutExpired(self.command, timeout)
            self.returncode = code
            return packet_for(h) if raw is None else raw, stderr
        def poll(self): return self.returncode
        def kill(self): self.killed = True
    fail_timeout = timeout
    monkeypatch.setattr(h.q.subprocess, 'Popen', Child)
    return calls


def test_controller_owns_wait_EOF_and_closes_the_original_runtime_once(world, monkeypatch):
    h = world; children = fake_process(h, monkeypatch)
    value = h.q.coordinate_registered(h.head, h.remote, 'c' * 64)
    assert value.public_summary()['status'] == 'closed_offline_original_row_inventory_only'
    assert len(children) == 1 and children[0].returncode == 0 and not children[0].killed
    assert children[0].kwargs['start_new_session'] is True
    assert all(item.close_count == 1 for item in h.readers)


def test_worker_serialization_and_flush_are_inside_the_original_deadline(world, monkeypatch):
    h = world; q = h.q
    # The fake opaque report retains the SAME original 300-second clock.
    class Output(io.BytesIO):
        def flush(self): h.ticks[0] = q.MAX_SECONDS * 10 ** 9 + 1
    output = Output(); monkeypatch.setattr(q.sys, 'stdout', SimpleNamespace(buffer=output))
    assert q.main(['--worker', h.head, h.remote, 'c' * 64]) == 2
    assert b'"code":"clock"' in output.getvalue()


def test_terminal_code_close_failure_attempts_every_original_close(world, monkeypatch):
    h = world; q = h.q; graph = q._Graph(h.bodies)
    original = graph.reader._Read.close
    def failing(self):
        original(self)
        if len([x for x in h.readers if x.close_count]) == 1: raise q.UsbRowsRefusal('cleanup')
    monkeypatch.setattr(graph.reader._Read, 'close', failing)
    with pytest.raises(q.UsbRowsRefusal, match='cleanup'):
        q._code_window(graph, q._Clock(300), h.bodies, h.initial)
    assert len(h.readers) == len(q.CODE_FILES)
    assert all(item.close_count == 1 for item in h.readers)


def test_foreign_caller_cannot_mint_a_claimed_closed_observation(world):
    h = world; q = h.q
    with pytest.raises(q.UsbRowsRefusal, match='factory'):
        q._issue(json.loads(packet_for(h)), q._Clock(q.MAX_SECONDS))


def test_mutating_public_issuer_code_alias_cannot_adopt_a_foreign_frame(world):
    h = world; q = h.q
    exec("def foreign_issuer(packet):\n clock=_Clock(MAX_SECONDS)\n graph=None\n return _issue(packet,clock)\n", q.__dict__)
    q._RUN_CODE = q.foreign_issuer.__code__
    with pytest.raises(q.UsbRowsRefusal, match='factory'):
        q.foreign_issuer(json.loads(packet_for(h)))
    assert not q._ISSUED


@pytest.mark.parametrize('change', ['schema', 'authority', 'bool_alias'])
def test_private_inventory_shape_and_false_authority_are_checked_by_controller(world, change):
    h = world; q = h.q; packet = json.loads(packet_for(h)); private = packet['private_inventory']
    if change == 'schema': private['schema'] = 'foreign'
    elif change == 'authority': private['authority']['source_admitted'] = True
    else: private['authority']['source_admitted'] = 0
    private['row_inventory_sha256'] = q.digest(q.canonical({key: value for key, value in private.items() if key != 'row_inventory_sha256'}))
    packet['private_inventory_sha256'] = q.digest(q.canonical(private))
    with pytest.raises(q.UsbRowsRefusal, match='packet'):
        q._packet(q.canonical(packet), h.head, h.remote)


def test_a_late_final_cleanup_failure_cannot_leave_an_issued_positive(world, monkeypatch):
    h = world; q = h.q; close = q._OwnedReads.close; calls = {}
    def fail_second_source_close(self, primary=None):
        result = close(self, primary)
        if any(item.role == 'source' for item in self.items()):
            calls[id(self)] = calls.get(id(self), 0) + 1
            if calls[id(self)] == 2: raise q.UsbRowsRefusal('cleanup')
        return result
    monkeypatch.setattr(q._OwnedReads, 'close', fail_second_source_close)
    with pytest.raises(q.UsbRowsRefusal, match='cleanup'): h.run()
    assert not q._ISSUED


@pytest.mark.skipif(not hasattr(__import__('os'), 'killpg'), reason='owned POSIX worker group')
def test_timeout_signals_only_the_original_live_worker_group_and_waits(world, monkeypatch):
    h = world; q = h.q; children = fake_process(h, monkeypatch, timeout=True); signals = []
    monkeypatch.setattr(q.os, 'getpgid', lambda pid: pid)
    monkeypatch.setattr(q.os, 'getsid', lambda pid: pid)
    def killpg(pid, signal):
        signals.append((pid, signal)); children[0].killed = True
    monkeypatch.setattr(q.os, 'killpg', killpg)
    with pytest.raises(q.UsbRowsRefusal, match='timeout'):
        q.coordinate_registered(h.head, h.remote, 'c' * 64)
    assert signals == [(children[0].pid, 9)] and children[0].returncode == 0
    assert not q._ISSUED


@pytest.mark.skipif(not hasattr(__import__('os'), 'killpg'), reason='owned POSIX worker group')
def test_timeout_never_signals_an_already_exited_leader(world, monkeypatch):
    h = world; q = h.q; children = fake_process(h, monkeypatch, timeout=True)
    def ended(self): self.returncode = 0; return 0
    monkeypatch.setattr(q.subprocess.Popen, 'poll', ended)
    monkeypatch.setattr(q.os, 'killpg', lambda *args: pytest.fail('exited leader signalled'))
    with pytest.raises(q.UsbRowsRefusal, match='timeout') as failure:
        q.coordinate_registered(h.head, h.remote, 'c' * 64)
    assert q.failure_summary(failure.value)['owner_action_required_if_descendant_closure_unknown'] is True
    assert not q._ISSUED and not children[0].killed


@pytest.mark.parametrize('event', ['os.chmod', 'os.chown', 'os.chflags', 'os.utime', 'os.truncate',
    'os.remove', 'os.rename', 'os.mkdir', 'os.rmdir', 'os.link', 'os.symlink', 'os.setxattr', 'os.removexattr'])
def test_metadata_mutation_is_denied_before_action_and_permanently_counted(world, monkeypatch, event):
    h = world; q = h.q; hooks = []
    graph = q._Graph(h.bodies)
    # This test isolates the new audit policy; the real-composition test below uses unchanged _Read.
    graph.reader._Read.__init__.__code__
    monkeypatch.setattr(q.sys, 'addaudithook', hooks.append)
    state = h.real_install_audit(graph, q._Clock(1800), h.head, h.remote, 'c' * 64)
    with pytest.raises(q.UsbRowsRefusal, match='denied'): hooks[0](event, ('private-name-never-emitted',))
    assert state == {'failed': True, 'denials': 1}
    with pytest.raises(q.UsbRowsRefusal, match='denied'): q._audit_state(state)


def test_hostile_error_properties_and_nonstr_args_are_never_formatted(world):
    q = world.q
    class Hostile(OSError):
        @property
        def errno(self): raise AssertionError('overridden errno read')
        def __str__(self): raise AssertionError('formatted private error')
    result = q.failure_summary(Hostile(13, 'private-exception-value'))
    assert result['errno'] == 13 and result['code'] is None and result['family'] == 'local_os'
    assert 'private' not in q.canonical(result).decode()
    assert q.failure_summary(q.UsbRowsRefusal(['private-arg']))['code'] is None


@pytest.mark.parametrize('change', ['exit', 'exit_bool', 'stderr', 'EOF', 'packet'])
def test_controller_never_accepts_a_negative_process_or_packet(world, monkeypatch, change):
    h = world; q = h.q; options = {}
    if change == 'exit': options['code'] = 2
    elif change == 'exit_bool': options['code'] = False
    elif change == 'stderr': options['stderr'] = b'fabricated-private-stderr'
    elif change == 'EOF': options['closed'] = False
    else: options['raw'] = b'{}'
    children = fake_process(h, monkeypatch, **options)
    with pytest.raises(q.UsbRowsRefusal): q.coordinate_registered(h.head, h.remote, 'c' * 64)
    assert len(children) == 1 and not q._ISSUED


def test_coordinator_retains_the_workers_fixed_original_comparison(world, monkeypatch):
    h = world; q = h.q
    detail = {'phase': 'source', 'family': 'original_reader', 'code': 'original_file_stamp_changed',
        'errno': None, 'source_authority': False, 'owner_action_required_if_descendant_closure_unknown': False,
        'original_comparison': {'schema': 'si-usb-original-comparison-diagnostic-v1',
            'entered_phase': 'held_audit', 'role': 'full', 'code_ordinal': None, 'chain_ordinal': 4,
            'relation': 'file_descriptor_after_bytes_vs_original', 'mismatching_fields': ['ctime_ns']},
        'worker_failure': None}
    raw = q.canonical({'schema': q.SCHEMA + '-refusal', 'status': 'incomplete',
        'failure': detail, 'authority': q.authority()})
    fake_process(h, monkeypatch, code=2, raw=raw)
    with pytest.raises(q.UsbRowsRefusal) as failure: q.coordinate_registered(h.head, h.remote, 'c' * 64)
    projected = q.failure_summary(failure.value)
    assert projected['worker_failure'] == detail
    assert projected['worker_failure']['original_comparison']['mismatching_fields'] == ['ctime_ns']


def test_last_original_source_check_after_final_code_and_Git_vetoes_issue(world, monkeypatch):
    h = world; q = h.q; graph_class = q._Graph; original = graph_class(h.bodies).reader._Read.after_close
    def late_change(self):
        original(self)
        if self.role == 'source' and h.events.count('Git-final-boundary') == 2:
            raise q.UsbRowsRefusal('input')
    monkeypatch.setattr(graph_class(h.bodies).reader._Read, 'after_close', late_change)
    with pytest.raises(q.UsbRowsRefusal, match='input'): h.run()
    assert not q._ISSUED


@pytest.mark.skipif(not hasattr(__import__('os'), 'getuid'), reason='original POSIX comparison frame')
def test_original_reader_comparison_is_projected_before_cleanup_without_fresh_stat(monkeypatch, tmp_path):
    q = fresh(monkeypatch)
    graph = q._Graph({name: (ROOT / name).read_bytes() for name in q.CODE_FILES})
    target = tmp_path / 'fabricated-private-source'; target.write_bytes(b'fabricated-private-bytes')
    original = graph.reader._Read(target, 64, q._Clock(1800), component=('full', None))
    fstat = q.os.fstat
    def changed(fd):
        info = fstat(fd)
        if fd != original.fd: return info
        fields = {name: getattr(info, name) for name in dir(info) if name.startswith('st_')}
        fields['st_ctime_ns'] += 1
        return SimpleNamespace(**fields)
    caught = None
    try:
        with monkeypatch.context() as patch:
            patch.setattr(q.os, 'fstat', changed)
            with pytest.raises(graph.reader.UsbInspectionRefusal) as failure: original.audit()
            caught = failure.value; q._PHASE = 'source'; projected = q._capture_failure(caught, graph)
        assert projected['family'] == 'original_reader'
        assert projected['code'] == 'original_file_stamp_changed'
        assert projected['original_comparison']['mismatching_fields'] == ['ctime_ns']
        assert projected['original_comparison']['role'] == 'full'
        assert str(target) not in q.canonical(projected).decode()
        assert 'fabricated-private' not in q.canonical(projected).decode()
    finally:
        original.close(); graph.close()
    with monkeypatch.context() as patch:
        patch.setattr(q.os, 'stat', lambda *args, **kwargs: pytest.fail('fresh-stat historical diagnosis'))
        assert q.failure_summary(caught)['original_comparison'] == projected['original_comparison']


_COMPOSITION_CHILD = r'''
import ast,builtins,hashlib,importlib.util,io,json,os,sys,time,types,zipfile
from pathlib import Path
real,root,mode=Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3]
def sha(x):return hashlib.sha256(x).hexdigest()
def can(x):return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
def load(alias,raw,path,importer=None):
 m=types.ModuleType(alias);m.__file__=str(path);sys.modules[alias]=m
 if importer:m.__dict__['__builtins__']={**vars(builtins),'__import__':importer}
 exec(compile(raw,str(path),'exec'),m.__dict__);return m
driver='scripts/qualify_short_interest_usb_rows.py'
original=(real/driver).read_bytes();q=load('_rows_original_driver',original,real/driver)
if mode=='timeout':
 import signal
 bodies={name:(real/name).read_bytes() for name in q.CODE_FILES};graph=q._Graph(bodies);head='a'*40
 class Short(q._Clock):
  def check(self):return .5
 audit=q._install_audit(graph,(clock:=Short(1800)),head,head,sha(original))
 q._git_command=lambda arguments,unused:['/bin/sleep','20']
 q._SPAWN[0]=None;began=time.monotonic()
 try:q._git(clock,head,'rev-parse','HEAD')
 except q.UsbRowsRefusal as error:code=error.args[0]
 elapsed=time.monotonic()-began;state=dict(audit)
 # The exemption is exact: neither a direct kill nor another process passes.
 blocked=0
 for call in (lambda:os.kill(os.getpid(),0),lambda:os.kill(1,9)):
  try:call()
  except q.UsbRowsRefusal:blocked+=1
 print(json.dumps({'code':code,'bounded':elapsed<10,'unknown':q._TERMINATION_UNKNOWN[0],'audit':state,'blocked':blocked,'source_requests':0}));raise SystemExit(0)
if mode=='Git':
 bodies={name:(real/name).read_bytes() for name in q.CODE_FILES};graph=q._Graph(bodies)
 clock=q._Clock(1800);head=sys.argv[4]
 audit=q._install_audit(graph,clock,head,head,sha(original))
 assert q._git(clock,head,'rev-parse','HEAD').strip().decode()==head
 q._audit_state(audit);graph.check();graph.close()
 print(json.dumps({'original_RO_Popen_Git_pipe':True,'source_requests':0}));raise SystemExit(0)
root.mkdir();usb=root/'usb';usb.mkdir()
output=io.BytesIO()
with zipfile.ZipFile(output,'w',compression=zipfile.ZIP_DEFLATED) as z:
 for member in range(100):
  content='settlement_date,short_interest,avg_daily_share_volume,days_to_cover\n'
  from datetime import date,timedelta
  for number in range(50):
   content+=(date(2026,1,1)+timedelta(days=number)).isoformat()+',1000,2000,0.5\n'
  z.writestr('T%04d_short_interest.csv'%member,content)
full=output.getvalue();year=full;readme=b'fabricated-only'
manifest=can({'fundamentals/Short_Interest/'+name:{'ok':True,'bytes':len(raw),'md5':hashlib.md5(raw).hexdigest()}
 for name,raw in [('Full_Dataset',full),('2026_data_only',year),('Read_Me_Documentation',readme)]})
sources={'full':full,'year':year,'manifest':manifest,'readme':readme}
inputs=tuple((role,role,len(raw),sha(raw)) for role,raw in sources.items())
pins={role:(len(raw),sha(raw)) for role,raw in sources.items()}
def transform(raw,changes):
 tree=ast.parse(raw)
 for node in tree.body:
  if isinstance(node,ast.Assign) and len(node.targets)==1 and isinstance(node.targets[0],ast.Name) and node.targets[0].id in changes:
   node.value=ast.parse(changes[node.targets[0].id],mode='eval').body
 return (ast.unparse(ast.fix_missing_locations(tree))+'\n').encode()
bodies={name:(real/name).read_bytes() for name in q.CODE_FILES}
bodies[q.INSPECTION]=transform(bodies[q.INSPECTION],{'_PINS':repr(pins)})
# This fixture owns only its synthetic source tree. Use that tree as the
# reader's root while retaining full stamps and relative descriptor checks.
reader_raw=bodies[q.READER].decode()
for original,fabricated,count in (
    ('os.open("/", os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)',
     'os.open(ROOT, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)',1),
    ('self.path.parts[1:-1]', 'self.path.relative_to(ROOT).parts[:-1]',1),
    ('os.stat("/", follow_symlinks=False)', 'os.stat(ROOT, follow_symlinks=False)',2),
    ('current = Path("/")', 'current = ROOT',1),
):
 assert reader_raw.count(original)==count
 reader_raw=reader_raw.replace(original,fabricated)
bodies[q.READER]=transform(reader_raw.encode(),{'ROOT':'Path('+repr(str(root))+')','USB':'Path('+repr(str(usb))+')','INPUTS':repr(inputs)})
bodies[q.MODEL]=transform(bodies[q.MODEL],{'PINS':repr(tuple((role,len(raw),sha(raw)) for role,raw in sources.items()))})
hashing=load('_rows_toy_hashing',bodies['data/hashing.py'],root/'data/hashing.py')
data=types.ModuleType('_rows_toy_data');data.hashing=hashing
research=types.ModuleType('_rows_toy_research');research.short_interest_etf=types.ModuleType('_rows_toy_etf')
orig_import=builtins.__import__
def importer(name,globals=None,locals=None,fromlist=(),level=0):
 if name=='data.hashing':return hashing if fromlist else data
 if name=='research.short_interest_etf.firstrate_short_interest_inspection':return research
 return orig_import(name,globals,locals,fromlist,level)
inspection=load('_rows_toy_inspection',bodies[q.INSPECTION],root/q.INSPECTION,importer)
research.short_interest_etf.firstrate_short_interest_inspection=inspection
model=load('_rows_toy_model',bodies[q.MODEL],root/q.MODEL,importer)
model_sha=sha(can(model.row_inventory_policy()))
changes={'ROOT':'Path('+repr(str(root))+')','USB':'Path('+repr(str(usb))+')','INPUTS':repr(inputs),'MODEL_POLICY_SHA256':repr(model_sha)}
candidate=transform(bodies[driver],changes);temporary=load('_rows_toy_policy',candidate,root/driver)
changes['PROTOCOL_SHA256']=repr(sha(can(temporary.policy())))
bodies[driver]=transform(bodies[driver],changes)
for name,raw in bodies.items():
 p=root/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(raw)
for role,raw in sources.items():(usb/role).write_bytes(raw)
q=load('_rows_toy_actual',bodies[driver],root/driver);os.chdir(root)
real_run=q.subprocess.run
def fixed_git(command,**kwargs):
 assert command[:7]==['/usr/bin/git','-c','credential.helper=','-c','core.fsmonitor=false','-c','core.hooksPath=/dev/null']
 args=command[7:];head='a'*40;remote='b'*40
 if args==['rev-parse','--show-toplevel']:raw=str(root).encode()+b'\n'
 elif args==['branch','--show-current']:raw=q.BRANCH.encode()+b'\n'
 elif args==['rev-parse','HEAD']:raw=head.encode()+b'\n'
 elif args==['status','--porcelain=v1','-z','--untracked-files=all']:raw=b''
 elif args==['rev-parse','refs/remotes/origin/'+q.BRANCH]:raw=remote.encode()+b'\n'
 elif args==['ls-remote','--exit-code','--refs','origin',q.REF]:raw=(remote+'\t'+q.REF+'\n').encode()
 elif len(args)==2 and args[0]=='show' and args[1].startswith(head+':'):raw=bodies[args[1][41:]]
 else:raise AssertionError('unregistered toy Git')
 return types.SimpleNamespace(returncode=0,stdout=raw,stderr=b'')
q.subprocess.run=fixed_git
start=time.monotonic();value=q.run_registered('a'*40,'b'*40,sha(bodies[driver]))
elapsed=time.monotonic()-start;packet=json.loads(value.private_packet());public=value.public_summary()
assert packet['private_inventory']['all_lexical_rows_visited']==10000
assert packet['all_original_source_contexts_closed'] is True and packet['all_code_windows_closed'] is True
assert not packet['authority']['source_admitted'] and not public['authority']['ready_for_backtest']
assert b'T0000_short_interest.csv' not in can(public) and b'settlement_date' not in can(public)
print(json.dumps({'genuine_fabricated_graph_and_Read':True,'rows':10000,'elapsed_ms':round(elapsed*1000),'source_requests':0}))
'''


@pytest.mark.skipif(not hasattr(__import__('os'), 'getuid'), reason='original full10 readonly reader is POSIX-only')
@pytest.mark.parametrize('mode', ['rows', 'Git'])
def test_genuine_isolated_RAM_graph_original_reader_model_and_permanent_audit(tmp_path, mode):
    head = subprocess.check_output(['/usr/bin/git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    result = subprocess.run([sys.executable, '-I', '-S', '-B', '-c', _COMPOSITION_CHILD,
        str(ROOT), str(tmp_path / 'fabricated-root'), mode, head], cwd=ROOT,
        stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False,
        timeout=45, env={'PATH': '/usr/bin:/bin', 'PYTHONDONTWRITEBYTECODE': '1'})
    assert result.returncode == 0, result.stderr.decode()
    assert result.stderr == b''
    observed = json.loads(result.stdout)
    assert observed['source_requests'] == 0
    if mode == 'rows':
        assert observed['genuine_fabricated_graph_and_Read'] is True and observed['rows'] == 10000
    else: assert observed['original_RO_Popen_Git_pipe'] is True


@pytest.mark.skipif(not hasattr(__import__('os'), 'getuid'), reason='POSIX audit hook and process signals')
def test_git_timeout_is_enforced_while_the_permanent_audit_hook_is_installed(tmp_path):
    result = subprocess.run([sys.executable, '-I', '-S', '-B', '-c', _COMPOSITION_CHILD,
        str(ROOT), str(tmp_path / 'unused'), 'timeout', 'a' * 40], cwd=ROOT,
        stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False,
        timeout=45, env={'PATH': '/usr/bin:/bin', 'PYTHONDONTWRITEBYTECODE': '1'})
    assert result.returncode == 0, result.stderr.decode()
    assert json.loads(result.stdout) == {'code': 'Git', 'bounded': True, 'unknown': True,
        'audit': {'failed': False, 'denials': 0}, 'blocked': 2, 'source_requests': 0}


@pytest.mark.parametrize('drift', ['bytes', 'stamp'])
def test_code_window_refuses_drift_from_the_bootstrap_observation(world, drift):
    h = world; q = h.q; bodies, initial = dict(h.bodies), dict(h.initial); name = q.CODE_FILES[-1]
    graph = q._Graph(h.bodies); q._code_window(graph, q._Clock(300), bodies, initial)
    if drift == 'bytes': bodies[name] += b'#'
    else: initial[name] = (99,) * 10
    with pytest.raises(q.UsbRowsRefusal, match='code'): q._code_window(graph, q._Clock(300), bodies, initial)
    assert all(item.close_count == 1 for item in h.readers)


@pytest.mark.parametrize('field', ['size', 'sha'])
def test_source_that_differs_from_its_registered_pin_is_never_a_positive(world, monkeypatch, field):
    h = world; q = h.q; role, name, size, sha = q.INPUTS[0]
    changed = (role, name, size + 1, sha) if field == 'size' else (role, name, size, '0' * 64)
    monkeypatch.setattr(q, 'INPUTS', (changed, *q.INPUTS[1:]))
    with pytest.raises(q.UsbRowsRefusal, match='input'): h.run()
    assert not q._ISSUED
