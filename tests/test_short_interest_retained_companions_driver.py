"""Source-free fixed-scope, custody and process regressions."""
import copy
import errno
import io
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
from types import SimpleNamespace

import pytest

from scripts import inspect_short_interest_retained_companions as d

HEAD,REMOTE='a'*40,'b'*40

# Exact dormant child source from bounded proof50595, retained for review only.
# Do not execute/retry it without a later explicit Root authorization.
FD0_PROOF_50595=r'''
import os,fcntl,stat,time,json,sys,errno
fields=('dev','ino','uid','gid','mode','nlink','size','mtime_ns','ctime_ns','flags')
def stamp(s):return (s.st_dev,s.st_ino,s.st_uid,s.st_gid,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns,getattr(s,'st_flags',0))
def changed(a,b):return [name for name,x,y in zip(fields,stamp(a),stamp(b)) if x!=y]
stage='birth'
try:
 before=os.fstat(0);named=os.stat(os.devnull,follow_symlinks=False);access=fcntl.fcntl(0,fcntl.F_GETFL);descriptor=fcntl.fcntl(0,fcntl.F_GETFD)
 if not (stat.S_ISCHR(before.st_mode) and (before.st_dev,before.st_ino,before.st_rdev)==(named.st_dev,named.st_ino,named.st_rdev)
  and access&os.O_ACCMODE==os.O_RDWR):raise ValueError('fixed_birth_contract')
 stage='read';time.sleep(1.01);empty=os.read(0,1)==b'';middle=os.fstat(0)
 stage='write';time.sleep(1.01);os.write(0,b'FABRICATED_OWNED_SINK_SEMANTICS_PROOF');after=os.fstat(0)
 stage='closure'
 same=(after.st_dev,after.st_ino,after.st_rdev)==(before.st_dev,before.st_ino,before.st_rdev) and fcntl.fcntl(0,fcntl.F_GETFL)==access and fcntl.fcntl(0,fcntl.F_GETFD)==descriptor
 result={'status':'closed_source_free_kernel_observation','read_changed_field_names':changed(middle,before),
  'write_changed_field_names':changed(after,middle),'original_device_identity_access_descriptor_preserved':same,
  'read_returned_empty':empty,'source_requests':0}
except BaseException as error:
 number=OSError.errno.__get__(error,type(error)) if isinstance(error,OSError) else None
 result={'status':'incomplete','fixed_stage':stage,'errno':number if number in (errno.EBADF,errno.EACCES,errno.EPERM,errno.EIO) else None,
  'category':'fixed_birth_contract' if type(error) is ValueError and error.args==('fixed_birth_contract',) else 'local_operation_error','source_requests':0}
print(json.dumps(result,sort_keys=True));sys.exit(0 if result['status'].startswith('closed') else 2)
'''

# NEW DORMANT comprehensive helper, for Root/peer review BEFORE any execution.
# It has no pytest entry point and must not run without later authorization.
FD0_COMPREHENSIVE_PROOF_V1=r'''
import os,fcntl,stat,time,json,sys,errno,math
begin=previous=time.monotonic();clock_failed=False;stage='initialization';writer=None
observations=[];primary=None;cleanup_failure=None;writes_started=0;writes_completed=0;exact_writes=[]
fields=('dev','ino','uid','gid','mode','nlink','size','mtime_ns','ctime_ns','flags')
status_names=('O_APPEND','O_NONBLOCK','O_ASYNC','O_SYNC','O_DSYNC','O_FSYNC','O_SHLOCK','O_EXLOCK',
 'O_NOFOLLOW','O_DIRECTORY','O_NOCTTY','O_CREAT','O_TRUNC','O_EXCL','O_EVTONLY','O_SYMLINK','O_NOFOLLOW_ANY')
allowed_errno={getattr(errno,name) for name in ('EBADF','EACCES','EPERM','EIO','EINTR','ENXIO','ENODEV')}
def check():
 global previous,clock_failed
 now=time.monotonic()
 if clock_failed or not (math.isfinite(now) and 0<=begin<=previous<=now and now-begin<=8):
  clock_failed=True;raise ValueError('deadline')
 previous=now
def snapshot(fd):
 return (os.fstat(fd),fcntl.fcntl(fd,fcntl.F_GETFL),fcntl.fcntl(fd,fcntl.F_GETFD))
def stamp(s):return (s.st_dev,s.st_ino,s.st_uid,s.st_gid,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns,getattr(s,'st_flags',0))
def device(s):return (s.st_dev,s.st_ino,s.st_rdev)
def protection(s):return (s.st_uid,s.st_gid,s.st_mode,s.st_nlink,getattr(s,'st_flags',0))
def access_mode(value):
 mode=value&os.O_ACCMODE
 return 'O_RDONLY' if mode==os.O_RDONLY else 'O_WRONLY' if mode==os.O_WRONLY else 'O_RDWR' if mode==os.O_RDWR else 'unknown'
def compare(original,current):
 before,access,descriptor=original;after,new_access,new_descriptor=current
 delta=access^new_access;known=os.O_ACCMODE
 changed_flags=[]
 for name in status_names:
  flag=getattr(os,name,0);known|=flag
  if flag and delta&flag:changed_flags.append(name)
 return {'device_identity':device(after)==device(before),
  'character_type':stat.S_ISCHR(before.st_mode) and stat.S_ISCHR(after.st_mode),
  'protection':protection(after)==protection(before),'size':after.st_size==before.st_size,
  'timestamps':(after.st_mtime_ns,after.st_ctime_ns)==(before.st_mtime_ns,before.st_ctime_ns),
  'access_status':new_access==access,'descriptor_flags':new_descriptor==descriptor,
  'changed_field_names':[name for name,a,b in zip(fields,stamp(after),stamp(before)) if a!=b],
  'rdev_changed':after.st_rdev!=before.st_rdev,
  'access_mode_changed':access_mode(access)!=access_mode(new_access),
  'access_modes':[access_mode(access),access_mode(new_access)],
  'changed_status_flags':sorted(set(changed_flags)),'unknown_status_bits_changed':bool(delta&~known),
  'FD_CLOEXEC_changed':bool((descriptor^new_descriptor)&fcntl.FD_CLOEXEC),
  'unknown_descriptor_bits_changed':bool((descriptor^new_descriptor)&~fcntl.FD_CLOEXEC)}
def observe(label):
 check();current=snapshot(0);other=snapshot(writer);named=os.stat(os.devnull,follow_symlinks=False)
 observations.append({'boundary':label,'original_fd0':compare(original,current),'owned_writer':compare(writer_birth,other),
  'named_device_identity':device(named)==device(named_birth),
  'named_protection':protection(named)==protection(named_birth),
  'named_changed_field_names':[name for name,a,b in zip(fields,stamp(named),stamp(named_birth)) if a!=b],
  'fd0_named_device_concordant':device(current[0])==device(named),
  'writer_named_device_concordant':device(other[0])==device(named)})
 check()
def safe_error(error,at):
 number=OSError.errno.__get__(error,type(error)) if isinstance(error,OSError) else None
 return {'stage':at,'category':'deadline' if type(error) is ValueError and error.args==('deadline',)
  else 'fixed_contract' if type(error) is ValueError and error.args==('fixed_contract',) else 'local_operation_error',
  'errno':number if type(number) is int and number in allowed_errno else None}
try:
 check();initial=os.fstat(0);named=os.stat(os.devnull,follow_symlinks=False)
 if not (stat.S_ISCHR(initial.st_mode) and device(initial)==device(named)):raise ValueError('fixed_contract')
 # Open ONE separate owned sink writer before either original birth snapshot.
 writer=os.open(os.devnull,os.O_WRONLY|os.O_NOFOLLOW|getattr(os,'O_CLOEXEC',0))
 original=snapshot(0);writer_birth=snapshot(writer);named_birth=os.stat(os.devnull,follow_symlinks=False)
 if not (stat.S_ISCHR(original[0].st_mode) and stat.S_ISCHR(writer_birth[0].st_mode)
  and device(original[0])==device(writer_birth[0])==device(named_birth)
  and original[1]&os.O_ACCMODE==os.O_RDWR and writer_birth[1]&os.O_ACCMODE==os.O_WRONLY):raise ValueError('fixed_contract')
 stage='EOF_read';time.sleep(1.01);check();empty=os.read(0,1)==b'';observe(stage)
 stage='other_owned_writer';time.sleep(1.01);check();writes_started+=1;written=os.write(writer,b'F');writes_completed+=1;exact_writes.append(written==1)
 if written!=1:raise ValueError('fixed_contract')
 observe(stage)
 stage='original_fd0_write_LAST';time.sleep(1.01);check();writes_started+=1;written=os.write(0,b'F');writes_completed+=1;exact_writes.append(written==1)
 if written!=1:raise ValueError('fixed_contract')
 observe(stage)
 stage='closure';check()
except BaseException as error:primary=safe_error(error,stage)
finally:
 if writer is not None:
  try:
   os.close(writer);writer=None;check()
   current=snapshot(0);named=os.stat(os.devnull,follow_symlinks=False)
   observations.append({'boundary':'after_owned_writer_close','original_fd0':compare(original,current),
    'owned_writer_closed':True,'named_device_identity':device(named)==device(named_birth),
    'named_protection':protection(named)==protection(named_birth),
    'named_changed_field_names':[name for name,a,b in zip(fields,stamp(named),stamp(named_birth)) if a!=b],
    'fd0_named_device_concordant':device(current[0])==device(named)})
  except BaseException as error:cleanup_failure=safe_error(error,'owned_writer_close')
try:
 check()
 result={'schema':'si-source-free-owned-device-proof-v1','status':'closed_observation' if primary is None and cleanup_failure is None else 'incomplete',
  'observations':observations,'EOF_read_empty':empty if 'empty' in globals() else None,
  'first_failure':primary,'cleanup_failure':cleanup_failure,'maximum_fixed_writes':2,
  'write_calls_started':writes_started,'write_calls_completed':writes_completed,
  'exactly_one_byte_written':exact_writes,
  'source_authority':False,'new_source_requests':0,'new_claims':0}
 raw=json.dumps(result,sort_keys=True).encode()+b'\n';check();sys.stdout.buffer.write(raw);sys.stdout.buffer.flush();check()
except BaseException:sys.exit(2)
sys.exit(0 if result['status']=='closed_observation' else 2)
'''


@pytest.fixture(autouse=True)
def isolated(monkeypatch):
    for name,value in (('_USED',[False]),('_OWNED',[None]),('_UNKNOWN',[False]),('_NEGATIVE',[None]),('_PUBLICATION_CLOCK',[None]),('_GIT_UNKNOWN',[False])):
        monkeypatch.setattr(d,name,value)
    birth,state,event=d._lease_issuer()
    monkeypatch.setattr(d,'_lease_birth',birth);monkeypatch.setattr(d,'_lease_state',state);monkeypatch.setattr(d,'_lease_event',event)
    birth,state=d._stdin_issuer();monkeypatch.setattr(d,'_stdin_birth',birth);monkeypatch.setattr(d,'_stdin_state',state)


class Clock:
    def check(self):return 30


def info(*,mode=stat.S_IFREG|0o600,ino=12,size=3,flags=0,rdev=7):
    return SimpleNamespace(st_dev=1,st_ino=ino,st_uid=os.getuid(),st_gid=20,st_mode=mode,
        st_nlink=1,st_size=size,st_mtime_ns=100,st_ctime_ns=101,st_flags=flags,st_rdev=rdev)


def fake_stdin(monkeypatch):
    current=[info(mode=stat.S_IFCHR|0o666,size=0)]
    access=[os.O_RDWR];descriptor=[0]
    monkeypatch.setattr(d.os,'fstat',lambda fd:current[0] if fd==0 else (_ for _ in ()).throw(OSError(errno.EBADF,'unused')))
    monkeypatch.setattr(d.os,'stat',lambda *args,**kwargs:current[0])
    monkeypatch.setattr(d.fcntl,'fcntl',lambda fd,operation:access[0] if operation==d.fcntl.F_GETFL else descriptor[0])
    binding=d.StdinBinding()
    return binding,current,access,descriptor


def test_fixed_scope_and_false_authority_no_provider_or_input():
    d.registered()
    assert len(d.CODE_FILES)==68 and d.CODE_FILES==tuple(sorted(set(d.CODE_FILES)))
    assert d.MAX_SECONDS==7200 and d.CONTROLLER_SECONDS==7230 and d.MAX_FDS==384
    assert all(value is False for key,value in d.authority().items() if key.endswith('admitted') or key in
        ('simultaneous_source_custody','perpetual_source_stability','current_or_future_source_stability','QC_or_Safari'))
    assert all(not any(token in name for token in ('capture_short_interest_count_recovery','capture_short_interest_bounded_count_chunk','capture_short_interest_daily')) for name in d.CODE_FILES)
    assert d.policy()['master_source_lineage']['historical_execution_identity_attested_or_recovered'] is False
    assert len(d.RUNTIME_SHA256)==64 and d.policy()['ledger_policy_sha256']==d.MODEL_POLICY_SHA256


@pytest.mark.parametrize('mutation',('inode','flags','access','descriptor','closed'))
def test_original_stdin_drift_is_permanent_and_cannot_adopt_mutated_attributes(monkeypatch,mutation):
    binding,current,access,descriptor=fake_stdin(monkeypatch)
    original=current[0]
    if mutation=='inode':current[0]=info(mode=original.st_mode,ino=99,size=0)
    elif mutation=='flags':current[0]=info(mode=original.st_mode,size=0,flags=1)
    elif mutation=='access':access[0]=os.O_RDONLY
    elif mutation=='descriptor':descriptor[0]=1
    else:monkeypatch.setattr(d.os,'fstat',lambda fd:(_ for _ in ()).throw(OSError(errno.EBADF,'private text')))
    binding.original=d.stamp(current[0]);binding.access=access[0];binding.descriptor=descriptor[0]
    with pytest.raises((d.RetainedCompanionInspectionRefusal,OSError)):binding.check()
    current[0]=original;access[0]=os.O_RDWR;descriptor[0]=0
    monkeypatch.setattr(d.os,'fstat',lambda fd:current[0])
    binding.original=d.stamp(original);binding.access=os.O_RDWR;binding.descriptor=0;binding.failed=False
    with pytest.raises(d.RetainedCompanionInspectionRefusal,match='stdin'):binding.check()


def test_foreign_stdin_object_and_duplicate_birth_refuse(monkeypatch):
    binding,unused,access,descriptor=fake_stdin(monkeypatch)
    foreign=object.__new__(d.StdinBinding);foreign.__dict__.update(binding.__dict__)
    with pytest.raises(d.RetainedCompanionInspectionRefusal,match='stdin'):foreign.check()
    with pytest.raises(d.RetainedCompanionInspectionRefusal,match='stdin'):d.StdinBinding()


def test_stdin_only_character_timestamp_activity_is_recorded_never_rebased(monkeypatch):
    binding,current,access,descriptor=fake_stdin(monkeypatch);original=binding.original
    current[0].st_mtime_ns+=1;current[0].st_ctime_ns+=1
    binding.check()
    assert binding.original is original and binding.diagnostic() is None
    observed=binding.activity_observation();assert observed['fields']==['ctime_ns','mtime_ns']
    observed['fields'].clear();assert binding.activity_observation()['fields']==['ctime_ns','mtime_ns']


@pytest.mark.parametrize('field',('st_dev','st_ino','st_uid','st_gid','st_mode','st_nlink','st_size','st_flags','st_rdev'))
def test_stdin_device_meaningful_stat_predicates_all_still_latch(monkeypatch,field):
    binding,current,access,descriptor=fake_stdin(monkeypatch)
    original=getattr(current[0],field);setattr(current[0],field,original+1)
    with pytest.raises(d.RetainedCompanionInspectionRefusal,match='stdin'):binding.check()
    setattr(current[0],field,original);binding.failed=False
    with pytest.raises(d.RetainedCompanionInspectionRefusal,match='stdin'):binding.check()


def test_unknown_stdin_status_bit_change_still_refuses_exact_birth(monkeypatch):
    binding,current,access,descriptor=fake_stdin(monkeypatch);access[0]|=1<<30
    with pytest.raises(d.RetainedCompanionInspectionRefusal,match='stdin'):binding.check()
    assert binding.diagnostic()['fields']==['access']


def test_no_generic_or_other_lane_Git_operations():
    for command in (['checkout','main'],['fetch','origin'],['ls-remote','origin','refs/heads/other'],
            ['show',HEAD+':artifacts/private'],['status','--ignored'],['reset','--hard']):
        assert d.git_allowed(command,HEAD) is False
    assert d.git_allowed(['status','--porcelain=v2','--branch','--no-ahead-behind','--untracked-files=all'],HEAD)
    assert d.git_allowed(['ls-remote','--exit-code','origin',d.REF],HEAD)
    assert d.git_allowed(['show',d.HISTORICAL[2][0]+':'+d.HISTORICAL[2][1][0]],HEAD)


def negative():
    return {'schema':d.SCHEMA,'status':'incomplete','head':HEAD,'remote':REMOTE,'protocol_sha256':d.PROTOCOL_SHA256,
        'diagnostic':{'stage':'monthly','family':'driver','code':'source','errno':None,'stdin_comparison':None,'source_authority':False},
        'cleanup_failed':False,'seam_attempts':dict.fromkeys(d._SEAMS,0),'first_denial':None,'authority':d.authority()}


def packet_runtime():
    return SimpleNamespace(contracts=frozenset(('original_fixed_code',)),ledger_codes=frozenset(('bounds',)),dependencies={name:{'version':'1.0','path':'/fabricated/'+name}
        for name in ('pandas','pandas_market_calendars')})


def positive():
    return {'schema':d.SCHEMA,'status':'closed_offline_retained_observations_only','head':HEAD,'remote':REMOTE,
        'protocol_sha256':d.PROTOCOL_SHA256,'code_mapping_sha256':'c'*64,'ledger_provisional_sha256':'1'*64,
        'private_stream_sha256':'2'*64,'private_original_control_chain_sha256':'4'*64,
        'sequential_component_witness_sha256':'3'*64,'installed_dependencies':packet_runtime().dependencies,
        'descriptor_budget':{'maximum':384,'calculated_peak_including_headroom':310,'baseline_below_bound':4,'limit_raised':False},
        'seam_attempts':dict.fromkeys(d._SEAMS,0),'first_denial':None,'all_original_contexts_closed':True,'authority':d.authority()}


def test_packet_rejects_private_code_and_typed_authority_aliases():
    runtime=packet_runtime();value=negative()
    assert d._packet(d.canonical(value)+b'\n',HEAD,REMOTE,'c'*64,runtime)==value
    for mutation in ('code','authority','extra','family'):
        changed=copy.deepcopy(value)
        if mutation=='code':changed['diagnostic']['code']='FABRICATED_PRIVATE_ROW'
        elif mutation=='authority':changed['authority']['actual_input_admitted']=0
        elif mutation=='extra':changed['diagnostic']['private']='FABRICATED_PRIVATE_ROW'
        else:changed['diagnostic']['family']='unknown'
        with pytest.raises(d.RetainedCompanionInspectionRefusal,match='packet'):
            d._packet(d.canonical(changed)+b'\n',HEAD,REMOTE,'c'*64,runtime)


@pytest.mark.parametrize('mutation',('complete','descriptor','source_control','dependencies'))
def test_positive_packet_strict_types_original_dependencies_and_separate_control_chain(mutation):
    value=positive();assert d._packet(d.canonical(value)+b'\n',HEAD,REMOTE,'c'*64,packet_runtime())==value
    if mutation=='complete':value['all_original_contexts_closed']=1
    elif mutation=='descriptor':value['descriptor_budget']['limit_raised']=0
    elif mutation=='source_control':value['private_original_control_chain_sha256']='FABRICATED_PRIVATE_ROW'
    else:value['installed_dependencies']['pandas']['version']='FABRICATED_PRIVATE_ROW'
    with pytest.raises(d.RetainedCompanionInspectionRefusal,match='packet'):
        d._packet(d.canonical(value)+b'\n',HEAD,REMOTE,'c'*64,packet_runtime())


def test_exception_text_paths_and_dynamic_types_never_project():
    result=d.failure(RuntimeError('/private/FABRICATED_LICENSED_ROW'),{'stage':'monthly'})
    assert result=={'stage':'monthly','family':'unknown','code':None,'errno':None,'stdin_comparison':None,'source_authority':False}
    assert 'FABRICATED' not in d.canonical(result).decode()


def test_actual_entry_accepts_original_PosixPath_and_reaches_bootstrap(monkeypatch):
    class Reached(Exception):pass
    calls=[]
    def bootstrap(*args):calls.append(args);raise Reached()
    monkeypatch.setattr(d,'bootstrap',bootstrap)
    result=d.observe_registered(d.ROOT,runtime_head=HEAD,actual_remote=REMOTE)
    assert len(calls)==1 and result['status']=='incomplete' and result['diagnostic']['family']=='unknown'


def test_FD_profile_is_bounded_and_never_changes_RLIMIT(monkeypatch):
    monkeypatch.setattr(d.os,'listdir',lambda path:['0','1','2','3'])
    monkeypatch.setattr(d.resource,'getrlimit',lambda kind:(1024,1024))
    monkeypatch.setattr(d.resource,'setrlimit',lambda *args:pytest.fail('must not raise limit'))
    result=d.descriptor_preflight()
    assert result['maximum']==384 and result['calculated_peak_including_headroom']<=384
    assert result['limit_raised'] is False
    monkeypatch.setattr(d.resource,'getrlimit',lambda kind:(128,1024))
    with pytest.raises(d.RetainedCompanionInspectionRefusal,match='FD'):d.descriptor_preflight()


def test_Lifecycle_does_not_signal_exited_or_foreign_process(monkeypatch):
    calls=[];monkeypatch.setattr(d.os,'killpg',lambda *args:calls.append(args))
    process=SimpleNamespace(poll=lambda:0,pid=4)
    with pytest.raises(d.RetainedCompanionInspectionRefusal,match='cleanup'):d._stop_owned(process)
    assert calls==[]


def test_Lease_constructor_primary_survives_cleanup_failure(monkeypatch):
    primary=RuntimeError('FABRICATED_PRIVATE_PRIMARY')
    lease=object.__new__(d.Lease)
    lease.owner=SimpleNamespace(close=lambda:(_ for _ in ()).throw(OSError(errno.EIO,'private close')))
    lease.dirs={};lease.cleanup_failed=False
    monkeypatch.setattr(d,'_lease_event',lambda *args:None)
    lease.abort(primary=primary)
    assert lease.cleanup_failed is True
    with pytest.raises(d.RetainedCompanionInspectionRefusal,match='cleanup'):lease.abort()


def fake_lease(monkeypatch,*,driver=None,invocation=None):
    driver=d if driver is None else driver
    """Named toy catalogue+filesystem+HeldFiles seams, never production admission."""
    directory=driver.ROOT/'FABRICATED/master';claim=directory.parent/'budget-fabricatedriver.json'
    bodies={directory/'protocol.json':b'abc',claim:b'def'};parents={path.parent for path in bodies}
    metadata={path:info(ino=20+n,size=len(raw)) for n,(path,raw) in enumerate(bodies.items())}
    metadata.update({path:info(mode=stat.S_IFDIR|0o700,ino=40+n,size=0) for n,path in enumerate(parents)})
    descriptors={};next_fd=[10]
    def open_(path,*args,**kwargs):
        next_fd[0]+=1;descriptors[next_fd[0]]=metadata[Path(path)];return next_fd[0]
    monkeypatch.setattr(driver.Path,'resolve',lambda self,*args,**kwargs:self)
    monkeypatch.setattr(driver.Path,'lstat',lambda self:metadata[self])
    monkeypatch.setattr(driver.Path,'iterdir',lambda self:iter((directory/'protocol.json',)))
    monkeypatch.setattr(driver.os,'open',open_);monkeypatch.setattr(driver.os,'fstat',lambda fd:descriptors[fd])
    monkeypatch.setattr(driver.os,'close',lambda fd:descriptors.pop(fd))
    class Held:
        def __init__(self,paths,*,protected,boundary):self.closed=False
        def check(self):assert not self.closed
        def read(self,path,maximum):return bodies[path]
        def close(self):self.closed=True
    runtime=SimpleNamespace(clock=Clock(),check=lambda:None,custody=SimpleNamespace(HeldFiles=Held),
        catalogue={'master':(Path('FABRICATED/master'),frozenset(('protocol.json',)),'budget-fabricatedriver.json',64)},
        actions=SimpleNamespace(finalizer=SimpleNamespace(OUTPUT_NAME='offline-parts-v1',
            _protected_bytes=lambda path,maximum:bodies[path])))
    if invocation is not None:runtime.invocation=invocation;runtime.spec=invocation.spec
    lease=driver.Lease(runtime,('master',));return lease,bodies,metadata,descriptors


def test_original_lease_seal_and_postcontext_finish_with_named_toy_seams(monkeypatch):
    lease,bodies,metadata,descriptors=fake_lease(monkeypatch)
    lease.audit();lease.finish();lease.check(after=True)
    assert lease.done is True and lease.closed is True and len(lease.receipt)==64 and not descriptors


@pytest.mark.parametrize('field',('files','maximum','members','digests','anchor','owner','done','closed'))
def test_lease_attribute_or_map_adoption_is_refused_and_permanently_latched(monkeypatch,field):
    lease,bodies,metadata,descriptors=fake_lease(monkeypatch)
    original=getattr(lease,field)
    if field in ('files','maximum','members','digests'):
        changed=dict(original);changed[next(iter(changed))]='FABRICATED_REBASELINE';setattr(lease,field,changed)
    elif field in ('done','closed'):setattr(lease,field,True)
    else:setattr(lease,field,object())
    with pytest.raises(d.RetainedCompanionInspectionRefusal):lease.check()
    setattr(lease,field,original);lease.failed=False
    with pytest.raises(d.RetainedCompanionInspectionRefusal):lease.check()
    lease.abort(primary=RuntimeError('fabricated'))


def test_actual_lease_finish_preserves_earlier_primary_and_records_secondary_cleanup(monkeypatch):
    lease,bodies,metadata,descriptors=fake_lease(monkeypatch)
    primary=RuntimeError('FABRICATED_PRIMARY')
    monkeypatch.setattr(lease,'audit',lambda *args,**kwargs:(_ for _ in ()).throw(primary))
    monkeypatch.setattr(lease.owner,'close',lambda:(_ for _ in ()).throw(OSError(errno.EIO,'private cleanup')))
    with pytest.raises(RuntimeError) as caught:lease.finish()
    assert caught.value is primary and lease.cleanup_failed is True and descriptors=={}


def test_private_control_encoder_retains_verbatim_missing_reason_and_BOM():
    raw=b'\xef\xbb\xbf{ "missing_cases" : [{"case":"FABRICATED", "reason":"exact source reason"}] }\n'
    encoded=d._control_record('FABRICATED/protocol.private.json',raw)
    value=json.loads(encoded)
    assert value['raw_UTF8'].encode('utf-8')==raw and value['original_raw_sha256']==d.digest(raw)
    assert value['source_authority'] is False and 'exact source reason' in value['raw_UTF8']


def test_late_control_byte_change_is_permanent_even_if_original_bytes_return(monkeypatch):
    lease,bodies,metadata,descriptors=fake_lease(monkeypatch);path=next(iter(bodies));old=bodies[path]
    bodies[path]=b'BAD'
    with pytest.raises(d.RetainedCompanionInspectionRefusal,match='source'):lease.read(path)
    bodies[path]=old;lease.failed=False
    with pytest.raises(d.RetainedCompanionInspectionRefusal):lease.finish()
    assert descriptors=={}


def test_regular_source_file_timestamps_remain_full10_custody_invariants(monkeypatch):
    lease,bodies,metadata,descriptors=fake_lease(monkeypatch);path=next(iter(bodies))
    metadata[path].st_mtime_ns+=1;metadata[path].st_ctime_ns+=1
    with pytest.raises(d.RetainedCompanionInspectionRefusal,match='source'):lease.check()
    metadata[path].st_mtime_ns-=1;metadata[path].st_ctime_ns-=1;lease.failed=False
    with pytest.raises(d.RetainedCompanionInspectionRefusal):lease.check()
    lease.abort(primary=RuntimeError('fabricated'))


def test_worker_publication_uses_same_original_deadline_and_vetoes_late_flush(monkeypatch):
    made=[]
    class OriginalClock:
        def __init__(self,seconds):self.seconds=seconds;self.late=False;made.append(self)
        def check(self):
            if self.late:raise d.RetainedCompanionInspectionRefusal('deadline')
            return .001
    monkeypatch.setattr(d,'Clock',OriginalClock)
    def operation(*args,**kwargs):
        clock=OriginalClock(d.MAX_SECONDS);d._PUBLICATION_CLOCK[0]=clock;return positive()
    monkeypatch.setattr(d,'observe_registered',operation)
    output=io.BytesIO()
    class Output:
        def write(self,raw):return output.write(raw)
        def flush(self):d._PUBLICATION_CLOCK[0].late=True
    monkeypatch.setattr(d.sys,'stdout',SimpleNamespace(buffer=Output()))
    assert d.main(['--worker',HEAD,REMOTE])==2
    assert len(made)==1 and made[0].seconds==7200
    assert json.loads(output.getvalue())['authority']==d.authority()


@pytest.mark.parametrize('mutation',('records','encoded_record_bytes','monthly_rows','monthly_raw_bytes','pages','panel','closure','typed'))
def test_own_stream_conservation_checks_model_summary_against_original_monthly_totals(mutation):
    panels=[{'table':'stocks' if n%2==0 else 'daily','month':str(n),'qualification_sha256':'a'*64} for n in range(112)]
    summary={'records':500,'encoded_record_bytes':10000,'monthly_rows':112,'monthly_raw_bytes':20000,
        'record_counts':{'monthly_raw_page':112},'monthly_panels':panels,'source_context_closure_attested':False}
    totals=(112,20000,tuple((entry['table'],entry['month'],entry['qualification_sha256']) for entry in panels))
    d._conserve_summary(summary,500,10000,totals)
    changed=copy.deepcopy(summary)
    if mutation in ('records','encoded_record_bytes','monthly_rows','monthly_raw_bytes'):changed[mutation]+=1
    elif mutation=='pages':changed['record_counts']['monthly_raw_page']=111
    elif mutation=='panel':changed['monthly_panels'][-1]['qualification_sha256']='b'*64
    elif mutation=='closure':changed['source_context_closure_attested']=0
    else:changed['records']=500.0
    with pytest.raises(d.RetainedCompanionInspectionRefusal,match='conservation'):d._conserve_summary(changed,500,10000,totals)


def kernel_script(case):
    return r'''
import sys,os,json,subprocess
from pathlib import Path
from types import ModuleType,MappingProxyType
root=Path(ROOT_LITERAL);path=root/'scripts/inspect_short_interest_retained_companions.py'
d=ModuleType('_retained_kernel_fixture');d.__file__=str(path);sys.modules[d.__name__]=d
exec(compile(path.read_bytes(),str(path),'exec'),d.__dict__)
bodies=MappingProxyType({name:(root/name).read_bytes() for name in d.CODE_FILES})
primitive=ModuleType('_retained_kernel_importer');exec(compile(bodies[d.PRIMITIVE],str(root/d.PRIMITIVE),'exec'),primitive.__dict__)
helper=ModuleType('_retained_kernel_helper');exec(compile(bodies[d.HELPER],str(root/d.HELPER),'exec'),helper.__dict__)
runtime=d.Runtime(bodies,primitive,helper,'a'*40,'b'*40,d.Clock(20))
stdin=d.StdinBinding();d.install_denials(runtime,stdin);case=CASE_LITERAL
try:
 if case=='green':
  raw=d.git(['rev-parse','HEAD'],'a'*40,runtime.clock)
  assert len(raw.strip())==40
 elif case=='lane':
  guarded=subprocess.Popen
  policy=dict(zip(guarded.__code__.co_freevars,(cell.cell_contents for cell in guarded.__closure__)))['command_policy']
  seen=[]
  def runner(at,command):
   policy(command,{'cwd':at});seen.append(tuple(command[1:]))
   # Explicit fabricated metadata/transport seam: no actual ls-remote/network.
   process=guarded(['/usr/bin/git','rev-parse','HEAD'],cwd=at,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
   stdout,stderr=process.communicate(timeout=5)
   assert process.returncode==0 and stderr==b''
   args=command[1:]
   if args==['rev-parse','--show-toplevel']:return (str(root)+'\n').encode()
   if args[:1]==['status']:return ('# branch.oid '+('a'*40)+'\n# branch.head '+d.BRANCH+'\n').encode()
   assert args==['ls-remote','--exit-code','origin',d.REF]
   return (('b'*40)+'\t'+d.REF+'\n').encode()
  lane=runtime.monthly.lane.LaneGuard(root,expected_head='a'*40,expected_remote='b'*40,runner=runner)
  result=lane.refresh().payload()
  assert result['actual_remote']=='b'*40 and ('ls-remote','--exit-code','origin',d.REF) in seen
  assert ('status','--porcelain=v2','--branch','--no-ahead-behind','--untracked-files=all') in seen
 elif case=='foreign_fd':
  a,b=os.pipe()
  try:os.fdopen(a,'rb')
  finally:
   for fd in (a,b):
    try:os.close(fd)
    except OSError:pass
 elif case=='foreign_Read':runtime.reader._Read(Path('/private/FABRICATED_UNREGISTERED'),3,runtime.clock)
 elif case=='wrong_argv':d.git(['checkout','FABRICATED'],'a'*40,runtime.clock)
 elif case=='wrong_stdin':subprocess.run(['/usr/bin/git','rev-parse','HEAD'],cwd=root,stdin=False,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
 else:raise AssertionError('case')
except d.RetainedCompanionInspectionRefusal:
 assert case not in ('green','lane')
 assert sum(runtime.counters.values())==1 or case=='wrong_argv' and sum(runtime.counters.values())==0
 print('bounded_fixed_refusal')
else:
 assert case in ('green','lane') and all(v==0 for v in runtime.counters.values())
 stdin.check();runtime.check();print('original_kernel_prefix_closed')
finally:runtime.close()
'''.replace('ROOT_LITERAL',repr(str(d.ROOT))).replace('CASE_LITERAL',repr(case))


@pytest.mark.parametrize('case',('green','lane','foreign_fd','foreign_Read','wrong_argv','wrong_stdin'))
def test_original_kernel_Git_pipes_and_original_LaneGuard_prefix_with_named_metadata_seam(case):
    script=kernel_script(case);compile(script,'<retained-kernel-fixture>','exec')
    result=subprocess.run([sys.executable,'-I','-B','-c',script],cwd=d.ROOT,stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=30)
    assert result.returncode==0,result.stderr.decode()
    assert result.stderr==b'' and result.stdout==(b'original_kernel_prefix_closed\n' if case in ('green','lane') else b'bounded_fixed_refusal\n')


def original_lease_script(base,case,*,reverse=False):
    prefix=kernel_script('green').split("runtime=d.Runtime(",1)[0]
    if reverse:
        prefix=prefix.replace("exec(compile(path.read_bytes(),str(path),'exec'),d.__dict__)",
            "raw=path.read_bytes().replace(b'                        lease.verify_open_fd(target,path,after=lease.closed)\\n',b'')\nexec(compile(raw,str(path),'exec'),d.__dict__)")
    body=r'''
from types import FunctionType
toy=Path(TMP_LITERAL).resolve();parent=toy/'component';directory=parent/'master'
parent.mkdir(mode=0o700);directory.mkdir(mode=0o700)
target=directory/'protocol.json';target.write_bytes(b'abc');target.chmod(0o600)
claim=parent/'budget-fabricated.json';claim.write_bytes(b'def');claim.chmod(0o600)
foreign=toy/'unregistered';foreign.write_bytes(b'ghi');foreign.chmod(0o600)
writer=os.open(target,os.O_WRONLY) if CASE_LITERAL=='late_bytes' else None
# Explicit PRE-BIRTH toy root/catalogue/policy pins. Original custody/readers
# remain genuine and never see actual protected source inputs in this test.
d.ROOT=toy
catalogue=MappingProxyType({'master':(Path('component/master'),frozenset(('protocol.json',)),'budget-fabricated.json',131072)})
d.source_catalogue=lambda runtime:catalogue
d.CATALOGUE_SHA256=d.digest(d.canonical(d.catalogue_payload(catalogue)))
runtime=d.Runtime(bodies,primitive,helper,'a'*40,'b'*40,d.Clock(20))
stdin=d.StdinBinding();d.install_denials(runtime,stdin);lease=None;case=CASE_LITERAL
try:
 lease=d.Lease(runtime,('master',));reader=runtime.actions.finalizer._protected_bytes
 if case=='green':
  assert reader(target,3)==b'abc';lease.finish();lease.check(after=True)
  assert lease.done is True and not lease.cleanup_failed and all(v==0 for v in runtime.counters.values())
  print('original_HeldFiles_protected_fdopen_and_postcontext_closed')
 elif case=='foreign_globals':
  clone=FunctionType(reader.__code__,dict(reader.__globals__),reader.__name__,reader.__defaults__,reader.__closure__)
  clone(target,3)
 elif case=='foreign_fd':
  fd=os.open(target,os.O_RDONLY|os.O_NOFOLLOW)
  try:os.fdopen(fd,'rb')
  finally:
   try:os.close(fd)
   except OSError:pass
 elif case=='unregistered':reader(foreign,3)
 elif case=='closed':
  lease.finish();reader(target,3)
 elif case=='late_bytes':
  os.lseek(writer,0,os.SEEK_SET);os.write(writer,b'BAD');reader(target,3)
 else:raise AssertionError('case')
except BaseException:
 if case=='green':raise
 if case=='late_bytes':
  assert lease is not None and lease.failed and sum(runtime.counters.values())==0
  os.lseek(writer,0,os.SEEK_SET);os.write(writer,b'abc');lease.failed=False
  try:lease.check()
  except d.RetainedCompanionInspectionRefusal:pass
  else:raise AssertionError('lost original latch')
 else:assert sum(runtime.counters.values())==1
 print('original_fixed_component_refused')
else:
 assert case=='green'
finally:
 if lease is not None and not lease.done:lease.abort(primary=RuntimeError('fabricated cleanup'))
 if writer is not None:os.close(writer)
 runtime.close()
'''.replace('TMP_LITERAL',repr(str(base))).replace('CASE_LITERAL',repr(case))
    return prefix+body


@pytest.mark.parametrize('case',('green','foreign_globals','foreign_fd','unregistered','closed','late_bytes'))
def test_original_HeldFiles_and_protected_fdopen_under_fixed_toy_lease(tmp_path,case):
    script=original_lease_script(tmp_path,case);compile(script,'<retained-original-lease>','exec')
    result=subprocess.run([sys.executable,'-I','-B','-c',script],cwd=d.ROOT,stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=30)
    assert result.returncode==0,result.stderr.decode()
    assert result.stderr==b'' and result.stdout==(b'original_HeldFiles_protected_fdopen_and_postcontext_closed\n'
        if case=='green' else b'original_fixed_component_refused\n')


def test_original_changed_fd_must_preserve_custody_primary_not_fallthrough(tmp_path):
    script=original_lease_script(tmp_path,'late_bytes',reverse=True);compile(script,'<retained-original-reversal>','exec')
    result=subprocess.run([sys.executable,'-I','-B','-c',script],cwd=d.ROOT,stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=30)
    assert result.returncode!=0 and b'AssertionError' in result.stderr


def original_runtime_script(base,case):
    prefix=kernel_script('green').split("runtime=d.Runtime(",1)[0]
    body=r'''
from types import SimpleNamespace,FunctionType
toy=Path(TMP_LITERAL).resolve();binary=toy/'fabricated-python';invocation=toy/'python'
payload=b'FABRICATED_INTERPRETER_BYTES_ONLY'
binary.write_bytes(payload);binary.chmod(0o600);invocation.symlink_to(binary)
# Explicit PRE-BIRTH fabricated interpreter identity pins. The unchanged
# runtime helper and original _Read execute, never actual interpreter mutation.
helper.PYTHON=str(invocation);helper.RUNTIME=str(binary);helper.RUNTIME_BYTES=len(payload);helper.RUNTIME_SHA256=d.digest(payload)
helper.sys=SimpleNamespace(executable=str(invocation),version_info=(3,13,15),exc_info=sys.exc_info,_getframe=sys._getframe)
d.PYTHON=helper.PYTHON;d.RUNTIME_BASE=helper.RUNTIME;d.RUNTIME_BYTES=helper.RUNTIME_BYTES;d.RUNTIME_SHA256=helper.RUNTIME_SHA256
runtime=d.Runtime(bodies,primitive,helper,'a'*40,'b'*40,d.Clock(20))
held,interpreter=helper._runtime_read(runtime,runtime.clock);runtime.interpreter=interpreter
stdin=d.StdinBinding();d.install_denials(runtime,stdin);case=CASE_LITERAL
try:
 held.close()
 if case=='green':
  held.after_close();interpreter.after_close();runtime.check()
  assert all(v==0 for v in runtime.counters.values())
  print('original_runtime_postclose_custody_closed')
 elif case=='direct':runtime.reader._Read(binary,len(payload),runtime.clock,minimum=0)
 elif case=='foreign_globals':
  fn=runtime.reader._Read.after_close
  clone=FunctionType(fn.__code__,dict(fn.__globals__),fn.__name__,fn.__defaults__,fn.__closure__)
  clone(interpreter.item)
 elif case=='wrong_maximum':
  interpreter.item.maximum+=1;interpreter.item.after_close()
 elif case=='wrong_clock':
  interpreter.item.clock=d.Clock(20);interpreter.item.after_close()
 else:raise AssertionError('case')
except BaseException:
 if case=='green':raise
 assert sum(runtime.counters.values())==1
 print('original_runtime_scope_refused')
finally:
 held.close(RuntimeError('fabricated cleanup'));runtime.close()
'''.replace('TMP_LITERAL',repr(str(base))).replace('CASE_LITERAL',repr(case))
    return prefix+body


@pytest.mark.parametrize('case',('green','direct','foreign_globals','wrong_maximum','wrong_clock'))
def test_original_runtime_after_close_only_reopens_same_original_bound_item(tmp_path,case):
    script=original_runtime_script(tmp_path,case);compile(script,'<retained-runtime-fixture>','exec')
    result=subprocess.run([sys.executable,'-I','-B','-c',script],cwd=d.ROOT,stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=30)
    assert result.returncode==0,result.stderr.decode()
    assert result.stderr==b'' and result.stdout==(b'original_runtime_postclose_custody_closed\n' if case=='green'
        else b'original_runtime_scope_refused\n')


def composition_script(n=1,case='green',*,calibrate=False):
    prefix=kernel_script('green').split("runtime=d.Runtime(",1)[0]
    fixture=r'''
import csv,io,zipfile,time,tracemalloc,hashlib
from collections import Counter
from contextlib import contextmanager
from types import SimpleNamespace,MappingProxyType
n=N_LITERAL;case=CASE_LITERAL;calibrate=CAL_LITERAL;metrics=ModuleType('__retained_fixture_metrics')
metrics.counts=Counter()
def spy(raw):
 frame=sys._getframe(1)
 if frame.f_globals.get('__name__')=='research.short_interest_etf.retained_companion_ledger':metrics.counts[frame.f_code.co_name]+=1
 return hashlib.sha256(raw).hexdigest()
metrics.spy=spy;sys.modules[metrics.__name__]=metrics
variant=dict(bodies)
variant[d.MODEL]=variant[d.MODEL].replace(b'from data.hashing import canonical_json, hash_bytes, hash_payload',
 b'from data.hashing import canonical_json, hash_payload\nfrom __retained_fixture_metrics import spy as hash_bytes')
bodies=MappingProxyType(variant)
events=[];phase={'bad_code':False,'controls':{}};namespace={}
def j(value):return d.canonical(value)+b'\n'
def raw_page(inputs,table,month):
 at=next(start for name,start,unused in inputs.MONTHS if name==month)
 rows=[]
 for number in range(n):
  row={'ticker':'FAB'+str(number),'date':at,'lastupdated':'2026-10-13'}
  row.update({'open':3,'high':4,'low':2,'close':3,'volume':1,'closeunadj':2} if table=='stocks' else {'marketcap':12})
  rows.append(row)
 return d.canonical({'count':len(rows),'data':rows})
def snapshot(op):
 protocol=op.inputs.market_input_protocol();files={};raw_meta={};panels=[];total_bytes=0
 for attempt,panel in enumerate(protocol['panels'],1):
  table,month=panel['table'],panel['month'];raw=raw_page(op.inputs,table,month)
  request=op.inputs.page_request(table,month,0);request_sha=op.hash_payload(request);prefix='attempt-'+str(attempt).zfill(5)
  began={'schema':'si-native-market-request-start-v1','attempt':attempt,'table':table,'month':month,'page':0,
   'request':request,'request_sha256':request_sha,'code_head':op.source.SOURCE_HEAD,'protocol_sha256':op.SOURCE_PROTOCOL_SHA256,'started_at':'2026-10-14T00:42:32Z'}
  receipt={'schema':'si-native-market-response-v1','attempt':attempt,'request_sha256':request_sha,'http_status':200,
   'content_type':'application/json','raw_path':prefix+'.raw','raw_sha256':d.digest(raw),'raw_bytes':len(raw),'received_at':'2026-10-14T00:42:32Z'}
  files[prefix+'.started.json']=j(began);files[prefix+'.received.json']=j(receipt);files[prefix+'.raw']=None
  raw_meta[prefix+'.raw']=(table,month,len(raw),d.digest(raw));total_bytes+=len(raw)
  files[prefix+'.refusals.private.json']=j({'schema':'si-native-market-page-refusals-v1','attempt':attempt,
   'request_sha256':request_sha,'raw_sha256':d.digest(raw),'refusals':[],'financial_values_normalized':False,'signal_or_return_computed':False})
  panels.append({'table':table,'month':month,'pages':[{'attempt':attempt,'request':request,'receipt':receipt,'row_count':n}],
   'malformed_refusals':[],'duplicate_groups':[]})
 inventory={'schema':'si-native-market-input-inventory-v1','code_head':op.source.SOURCE_HEAD,'protocol_sha256':op.SOURCE_PROTOCOL_SHA256,
  'retrieved_at':'2026-10-14T01:00:04Z','panels':panels,'total_raw_bytes':total_bytes,'total_raw_rows':112*n,'http_attempts':112,
  'source_only':True,'data_or_fitness_admitted':False,'financial_values_normalized':False,'signal_or_return_computed':False,
  'outcome_looks':0,'qc_attempts':0,'backtest_result_exists':False}
 inventory['report_sha256']=op.hash_payload(inventory)
 files['protocol.json']=j(protocol)
 files['started.json']=j({'schema':'si-native-market-input-start-v1','code_head':op.source.SOURCE_HEAD,'remote_head':op.source.SOURCE_REMOTE,
  'protocol_sha256':op.SOURCE_PROTOCOL_SHA256,'code_identity_sha256':op.source.CODE_IDENTITY_SHA256,'started_at':'2026-10-14T00:42:32Z',
  'maximum_requests':protocol['maximum_requests'],'outcome_looks':0,'qc_attempts':0})
 files['inventory.private.json']=j(inventory)
 files['completed.json']=j({'schema':'si-native-market-input-complete-v1','status':'private_market_source_capture_complete',
  'code_head':op.source.SOURCE_HEAD,'protocol_sha256':op.SOURCE_PROTOCOL_SHA256,'http_attempts':112,'private_report_sha256':inventory['report_sha256'],
  'completed_at':'2026-10-14T01:00:05Z','outcome_looks':0,'qc_attempts':0,'backtest_result_exists':False})
 claim=j({'schema':'si-native-market-input-budget-v1','claim_sha256':op.source.CLAIM_ID,'code_head':op.source.SOURCE_HEAD,
  'remote_head':op.source.SOURCE_REMOTE,'run_id':op.source.DIRECTORY.name,'protocol_sha256':op.SOURCE_PROTOCOL_SHA256,
  'maximum_requests':protocol['maximum_requests'],'started_at':'2026-10-14T00:42:32Z','restart_or_resume':False})
 if case=='extra':files['run.refused.json']=j({'status':'refused'})
 if case=='missing':files.pop('attempt-00112.raw')
 if case=='serialization':files['protocol.json']=files['protocol.json'].rstrip(b'\n')
 class Snapshot:
  def __init__(self):
   self.files=files;self.claim_raw=claim
   self.manifest_raw=d.canonical([{'name':name,'bytes':raw_meta[name][2] if body is None else len(body),
    'sha256':raw_meta[name][3] if body is None else d.digest(body)} for name,body in sorted(files.items())])
  @property
  def controls(self):return MappingProxyType({name:files[name] for name in op.source.CONTROL_PINS})
  def names(self):return tuple(sorted(files))
  def check(self):pass
  def full_check(self):pass
  def read(self,name,maximum):
   body=files[name]
   return raw_page(op.inputs,*raw_meta[name][:2]) if body is None else body
 return Snapshot()
def zip_archive(master,table,headers,rows):
 text=io.StringIO(newline='');writer=csv.writer(text);writer.writerow(headers);writer.writerows(rows);out=io.BytesIO()
 with zipfile.ZipFile(out,'w') as z:z.writestr(table+'.csv',text.getvalue())
 return master.CapturedSharadarMasterArchive(table,out.getvalue(),master.request_sha256('download-'+table))
real_import=d.importlib.import_module
def prebirth_import(name,*args,**kwargs):
 module=real_import(name,*args,**kwargs)
 if name!='research.short_interest_etf.retained_companion_ledger' or namespace:return module
 op=sys.modules['scripts.qualify_short_interest_native_monthly_market'];custody=sys.modules['scripts.capture_short_interest_native_anchor_cache']
 actions=sys.modules['scripts.qualify_short_interest_terminal_actions_offline'];originals=sys.modules['scripts.qualify_short_interest_terminal_original_offline']
 snap=snapshot(op);namespace.update(op=op,snap=snap,actions=actions,originals=originals)
 class CodeHeld:
  def __init__(self,paths,*,protected,boundary):self.boundary=boundary
  def __enter__(self):self.boundary();return self
  def __exit__(self,*args):self.boundary()
  def check(self):pass
  def read(self,path,maximum):return bodies[path.relative_to(root).as_posix()]
 def git_blob(at,args,guard):
  assert args[0]=='show' and args[1].startswith('a'*40+':');return bodies[args[1].partition(':')[2]]
 custody._git=git_blob
 op.custody=SimpleNamespace(HeldFiles=CodeHeld,_code_manifest=custody._code_manifest)
 def runner(at,command):
  if command[1:]==['rev-parse','--show-toplevel']:return (str(root)+'\n').encode()
  if command[1:2]==['status']:return ('# branch.oid '+('a'*40)+'\n# branch.head '+d.BRANCH+'\n').encode()
  assert command[1:]==['ls-remote','--exit-code','origin',d.REF]
  return (('b'*40)+'\t'+d.REF+'\n').encode()
 op.lane._run=runner
 @contextmanager
 def ram_snapshot(at,guard):
  events.append('monthly_enter');yield snap;events.append('monthly_exit')
  if case=='monthly_exit':raise RuntimeError('FABRICATED_LATE_SOURCE_EXIT')
 op.source.load_registered_snapshot=ram_snapshot
 a=zip_archive(actions.master,'actions',['date','action','ticker','name','value','contraticker','contraname'],
  [['2023-03-01','acquisitioncash','FAB','Fabricated target','12.50','BUY','Fabricated buyer']])
 desc=zip_archive(actions.master,'descriptions',['table','indicator','title','description','unittype','isprimarykey','isfilter'],
  [['actiontypes','acquisitioncash','Acquisition Cash','Amount of cash received per acquired share in USD.','USD/share','N','N']])
 def action_source(at):events.append('actions_source');return a,desc,'2026-10-14T01:00:04Z'
 actions._sources=action_source
 descriptor={'request_id':'original-TWTR','case':'TWTR','method':'GET','url':'https://www.sec.gov/Archives/edgar/data/1234567/original.htm',
  'headers':{'Accept':'text/html','User-Agent':'fabricated-only'},'issuer_CIK':'0001234567','filing_date':'2022-10-27',
  'accession_number':'0001234567-22-000001','source_row_origin':{'source_file_sha256':'a'*64}}
 raw=b'<p>Each share of Class A common stock may receive USD 12.50 per share upon surrender. Closing October 27, 2022.</p>'
 document=originals.evidence.CapturedTerminalOriginal(originals.canonical_json(descriptor),originals.hash_payload(descriptor),raw,d.digest(raw),
  '2026-10-14T01:00:04Z','text/html','b'*64,'c'*64)
 phase['controls']={name:j({'name':name,'missing_cases':[{'case':'FRC','reason':'FABRICATED_VERBATIM_REASON'}]}) for name in d.CONTROL_NAMES}
 phase['controls']['external_claim']=j({'spent':True,'restart':False})
 def original_source(at,*,head,remote):
  events.append('originals_source')
  if case=='control_tamper':phase['controls']['originals.private.json']+=b' '
  return (document,),'2026-10-14T01:00:04Z'
 originals._source=original_source
 return module
d.importlib.import_module=prebirth_import
class Lease:
 def __init__(self,runtime,roles,*,code=False,expected=None):
  self.runtime=runtime;self.roles=tuple(roles);self.code=code;self.done=False;self.closed=False;self.failed=False;self.cleanup_failed=False
  self.receipt=d.digest(d.canonical(list(roles)));self.original_controls=dict(phase['controls'])
  if not code:runtime.active_lease=self
 def check(self,**kwargs):self.runtime.check()
 def audit(self,**kwargs):self.runtime.check()
 def read(self,path):
  if self.code:
   if phase['bad_code']:raise d.RetainedCompanionInspectionRefusal('code')
   return bodies[path.relative_to(root).as_posix()]
  name=path.name if path.name in d.CONTROL_NAMES else 'external_claim';raw=phase['controls'][name]
  if raw!=self.original_controls[name]:raise d.RetainedCompanionInspectionRefusal('source')
  return raw
 def finish(self):
  if self.roles==('class','disclosure','originals') and case=='originals_exit':raise RuntimeError('FABRICATED_LATE_ORIGINALS_EXIT')
  self.closed=self.done=True;events.append('finish_'+('_'.join(self.roles)))
 def abort(self,**kwargs):self.closed=True
 def post_teardown(self):
  if phase['bad_code']:raise d.RetainedCompanionInspectionRefusal('code')
d.Lease=Lease
class Held:
 def close(self,*args):events.append('runtime_close')
 def after_close(self):
  events.append('runtime_after_close')
  if case=='runtime_exit':phase['bad_code']=True
class Interpreter:
 def audit(self):pass
 def after_close(self):events.append('interpreter_after_close')
helper._runtime_read=lambda runtime,clock:(Held(),Interpreter())
real_runtime=d.Runtime
class Runtime(real_runtime):
 def close(self):
  super().close()
  if case=='teardown':phase['bad_code']=True
d.Runtime=Runtime
d.bootstrap=lambda head,remote,clock:(bodies,MappingProxyType({}),primitive,helper)
d.git=lambda args,head,clock:bodies[args[1].partition(':')[2]] if args[0]=='show' else b''
d.guard=lambda *args:None
tracemalloc.start();begin=time.perf_counter()
result=d.observe_registered(root,runtime_head='a'*40,actual_remote='b'*40)
elapsed=time.perf_counter()-begin;peak=tracemalloc.get_traced_memory()[1];tracemalloc.stop()
if case=='green':
 assert result['status']=='closed_offline_retained_observations_only',result
 assert metrics.counts['_monthly_records']==448
 assert events.index('monthly_exit')<events.index('actions_source')<events.index('originals_source')
 assert events.index('runtime_after_close')<events.index('finish_code')
 assert result['authority']==d.authority() and all(v==0 for v in result['seam_attempts'].values())
 print(json.dumps({'status':'fabricated_full112_closed','rows_per_panel':n,'input_rows':112*n,'record_hashes':metrics.counts['_iterate'],
  'full_input_hashes':metrics.counts['_monthly_records'],'elapsed_seconds':elapsed,'peak_traced_bytes':peak,
  'physical_IO_included':False,'no_actual_source':True},sort_keys=True))
else:
 assert result['status']=='incomplete',result
 assert result['authority']==d.authority()
 print('full112_late_or_corrupt_source_refused')
'''.replace('N_LITERAL',repr(n)).replace('CASE_LITERAL',repr(case)).replace('CAL_LITERAL',repr(calibrate))
    return prefix+fixture


@pytest.mark.parametrize('case',('green','extra','missing','serialization','monthly_exit','originals_exit','control_tamper','runtime_exit','teardown'))
def test_full112_original_monthly_consumer_model_and_driver_with_named_RAM_boundaries(case):
    script=composition_script(case=case);compile(script,'<retained-full112>','exec')
    result=subprocess.run([sys.executable,'-I','-B','-c',script],cwd=d.ROOT,stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=90)
    assert result.returncode==0,result.stderr.decode()
    assert result.stderr==b''
    if case=='green':
        value=json.loads(result.stdout);assert value['status']=='fabricated_full112_closed' and value['input_rows']==112
    else:assert result.stdout==b'full112_late_or_corrupt_source_refused\n'


def controller_fixture(monkeypatch,*,value=None,late=None,child_code=None,closed=True,stderr=b'',live=False,driver=None,profile=None):
    driver=d if driver is None else driver
    events=[];state={'late':False,'alive':live};bodies={name:b'FABRICATED_CODE_BYTES' for name in (driver.CODE_FILES if profile is None else profile.code_files)}
    helper=SimpleNamespace()
    class Held:
        def close(self,*args):events.append('runtime_close')
        def after_close(self):
            events.append('runtime_after_close')
            if late=='runtime':state['late']=True
    class Interpreter:
        def audit(self):events.append('invocation_audit')
        def after_close(self):events.append('invocation_after_close')
    helper._runtime_read=lambda *args:(Held(),Interpreter())
    class Runtime:
        def __init__(self,*args,**kwargs):
            self.dependencies=packet_runtime().dependencies;self.contracts=packet_runtime().contracts
            self.ledger_codes=frozenset(('bounds',));self.ledger_error=type('LedgerError',(ValueError,),{})
            self.errors=frozenset();self.counters=dict.fromkeys(driver._SEAMS,0);self.first_denial=None
        def check(self):events.append('runtime_check')
        def close(self):
            events.append('module_close')
            if late=='teardown':state['late']=True
    class Code:
        def __init__(self,*args,**kwargs):self.cleanup_failed=False
        def check(self,*args,**kwargs):events.append('fabricated_code_check')
        def _check(self,*args,**kwargs):events.append('fabricated_code_check')
        def verify_open_fd(self,*args,**kwargs):events.append('fabricated_code_fd_check')
        def read(self,path):
            if state['late']:raise driver.RetainedCompanionInspectionRefusal('code')
            return bodies[path.relative_to(driver.ROOT).as_posix()]
        def audit(self):events.append('code_audit')
        def finish(self):events.append('code_finish')
        def abort(self,**kwargs):events.append('code_abort')
        def post_teardown(self):
            events.append('code_post_teardown')
            if state['late']:raise driver.RetainedCompanionInspectionRefusal('code')
    monkeypatch.setattr(driver,'bootstrap',lambda *args:(bodies,{},None,helper))
    monkeypatch.setattr(driver,'Runtime',Runtime);monkeypatch.setattr(driver,'Lease',Code)
    monkeypatch.setattr(driver,'guard',lambda *args:None)
    monkeypatch.setattr(driver,'git',lambda args,*unused:bodies[args[1].partition(':')[2]])
    value=negative() if value is None else copy.deepcopy(value)
    if value['status']!='incomplete':value['code_mapping_sha256']=driver.digest(driver.canonical({n:driver.digest(raw) for n,raw in bodies.items()}))
    process=SimpleNamespace(returncode=(2 if value['status']=='incomplete' else 0) if child_code is None else child_code,
        stdout=SimpleNamespace(closed=closed),stderr=SimpleNamespace(closed=closed),pid=42)
    process.poll=lambda:None if state['alive'] else process.returncode
    def communicate(timeout):
        events.append(('communicate',timeout));state['alive']=False;process.returncode=-9;return b'',b''
    process.communicate=communicate
    def popen(command,**kwargs):
        assert command[0]==driver.PYTHON and kwargs['stdin']==driver.subprocess.DEVNULL and kwargs['start_new_session'] is True
        events.append('dispatch');return process
    monkeypatch.setattr(driver.subprocess,'Popen',popen)
    def collect(*args):
        if live:raise driver.RetainedCompanionInspectionRefusal('timeout')
        return driver.canonical(value)+b'\n',stderr
    monkeypatch.setattr(driver,'_collect',collect)
    return events,process,value,state


def test_controller_requires_original_exit_and_bothEOF_before_negative_latch(monkeypatch):
    events,process,value,state=controller_fixture(monkeypatch,closed=False)
    with pytest.raises(d.RetainedCompanionInspectionRefusal,match='EOF'):d.coordinate(HEAD,REMOTE)
    assert d._NEGATIVE[0] is None


def test_controller_rejects_child_exit_mismatch_before_negative_latch(monkeypatch):
    events,process,value,state=controller_fixture(monkeypatch,child_code=0)
    with pytest.raises(d.RetainedCompanionInspectionRefusal,match='exit'):d.coordinate(HEAD,REMOTE)
    assert d._NEGATIVE[0] is None


@pytest.mark.parametrize('late',('runtime','teardown'))
def test_validated_original_negative_survives_late_controller_closure_failure(monkeypatch,late):
    events,process,value,state=controller_fixture(monkeypatch,late=late)
    output=io.BytesIO();monkeypatch.setattr(d.sys,'stdout',SimpleNamespace(buffer=output))
    assert d.main([HEAD,REMOTE])==2
    result=json.loads(output.getvalue());saved=result['validated_worker_failure']
    assert saved['diagnostic']==value['diagnostic'] and saved['original_packet_sha256']==d.digest(d.canonical(value)+b'\n')
    assert result['diagnostic']['code']=='code' and result['authority']==d.authority()


def test_controller_final_code_sweep_follows_original_runtime_postclose_and_module_teardown(monkeypatch):
    events,process,value,state=controller_fixture(monkeypatch,value=positive())
    result=d.coordinate(HEAD,REMOTE)
    assert result['status']=='closed_offline_retained_observations_only'
    assert events.index('runtime_after_close')<events.index('code_finish')<events.index('module_close')<events.index('code_post_teardown')
    assert events.count('runtime_close')==1 and d._OWNED[0] is None


def test_owned_live_group_cleanup_uses_only_original_dispatch_handle(monkeypatch):
    events,process,value,state=controller_fixture(monkeypatch,live=True)
    signals=[];monkeypatch.setattr(d.os,'getpgid',lambda pid:42);monkeypatch.setattr(d.os,'getsid',lambda pid:42)
    monkeypatch.setattr(d.os,'killpg',lambda pid,sig:signals.append((pid,sig)))
    with pytest.raises(d.RetainedCompanionInspectionRefusal,match='timeout'):d.coordinate(HEAD,REMOTE)
    assert signals==[(42,d.signal.SIGKILL)] and ('communicate',5) in events and not state['alive']
    assert d._OWNED[0] is None


def test_real_collector_observes_actual_wait_stderr_and_bothEOF():
    process=subprocess.Popen([sys.executable,'-I','-B','-c',"print('FABRICATED_ONLY')"],stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,stderr=subprocess.PIPE,start_new_session=True)
    calls=[];real_wait=process.wait
    def wait(*args,**kwargs):calls.append('wait');return real_wait(*args,**kwargs)
    process.wait=wait
    try:
        stdout,stderr=d._collect(process,d.Clock(5))
        assert stdout==b'FABRICATED_ONLY\n' and stderr==b'' and process.returncode==0
        assert calls and process.stdout.closed and process.stderr.closed
    finally:
        if process.poll() is None:process.kill();process.wait()


def test_genuine_other_owned_sink_writer_changes_activity_not_stdin_identity_or_original_birth():
    script=r'''
import sys,os,time,fcntl
from pathlib import Path
from types import ModuleType
path=Path(ROOT_LITERAL)/'scripts/inspect_short_interest_retained_companions.py'
d=ModuleType('_retained_device_contract_fixture');sys.modules[d.__name__]=d;exec(compile(path.read_bytes(),str(path),'exec'),d.__dict__)
writer=os.open(os.devnull,os.O_WRONLY|os.O_NOFOLLOW|getattr(os,'O_CLOEXEC',0))
try:
 binding=d.StdinBinding();original=(binding.original,binding.device,binding.access,binding.descriptor)
 time.sleep(1.01);assert os.write(writer,b'F')==1
 binding.check()
 assert (binding.original,binding.device,binding.access,binding.descriptor)==original
 assert binding.diagnostic() is None
 assert set(binding.activity_observation()['fields'])<=set(('mtime_ns','ctime_ns')) and binding.activity_observation()['fields']
 assert os.write(0,b'F')==1
 try:binding.check()
 except d.RetainedCompanionInspectionRefusal:pass
 else:raise AssertionError('exact original file status changed by own write must refuse')
 assert binding.diagnostic()['fields']==['access']
 binding.failed=False;binding.access=fcntl.fcntl(0,fcntl.F_GETFL)
 try:binding.check()
 except d.RetainedCompanionInspectionRefusal:pass
 else:raise AssertionError('original refusal must stay latched')
 print('prospective_device_contract_preserves_meaningful_birth_and_latch')
finally:os.close(writer)
'''.replace('ROOT_LITERAL',repr(str(d.ROOT)))
    compile(script,'<retained-device-contract>','exec')
    result=subprocess.run([sys.executable,'-I','-B','-c',script],stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=6)
    assert result.returncode==0,result.stderr.decode()
    assert result.stderr==b'' and result.stdout==b'prospective_device_contract_preserves_meaningful_birth_and_latch\n'


@pytest.mark.parametrize('n',(100,200))
def test_full112_streaming_N_and_2N_calibration_without_physical_source_IO(n):
    script=composition_script(n=n,calibrate=True);compile(script,'<retained-calibration>','exec')
    result=subprocess.run([sys.executable,'-I','-B','-c',script],cwd=d.ROOT,stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=180)
    assert result.returncode==0,result.stderr.decode()
    assert result.stderr==b''
    value=json.loads(result.stdout)
    assert value['status']=='fabricated_full112_closed' and value['input_rows']==112*n
    assert value['full_input_hashes']==448 and value['physical_IO_included'] is False and value['no_actual_source'] is True
    assert 0<value['elapsed_seconds']<180 and 0<value['peak_traced_bytes']<512*1024**2
    print('SYNTHETIC_CALIBRATION '+json.dumps(value,sort_keys=True))


@pytest.mark.parametrize('boundary',('runtime_close','post_teardown'))
def test_final_lane_guard_rejects_advancement_after_original_context_teardown(monkeypatch,boundary):
    """Advance only fabricated lane metadata; all original code bytes stay equal."""
    events,process,value,state=controller_fixture(monkeypatch,value=positive())
    owner=d.Runtime if boundary=='runtime_close' else d.Lease
    method='close' if boundary=='runtime_close' else 'post_teardown'
    original=getattr(owner,method)
    def close_original_then_advance(self):
        original(self)
        state['lane_advanced']=True
        events.append('fabricated_lane_advanced')
    monkeypatch.setattr(owner,method,close_original_then_advance)
    def final_lane_guard(head,remote,clock):
        assert (head,remote)==(HEAD,REMOTE)
        events.append('original_lane_guard')
        if state.get('lane_advanced'):
            raise d.RetainedCompanionInspectionRefusal('lane')
    monkeypatch.setattr(d,'guard',final_lane_guard)
    with pytest.raises(d.RetainedCompanionInspectionRefusal,match='lane'):
        d.coordinate(HEAD,REMOTE)
    assert state['lane_advanced'] is True
    assert events.index('original_lane_guard')<events.index('fabricated_lane_advanced')
    assert events.count('original_lane_guard')>=2 and process.returncode==0
    assert d._OWNED[0] is None


def fresh_native_driver(monkeypatch):
    """Fresh module birth only; no runtime profile/global state substitution."""
    from types import ModuleType
    module=ModuleType('_si_native_profile_fabricated_birth')
    module.__file__=str(d.ROOT/d.DRIVER)
    monkeypatch.setitem(sys.modules,module.__name__,module)
    exec(compile((d.ROOT/d.DRIVER).read_bytes(),module.__file__,'exec'),module.__dict__)
    # Prospective registration seam, before any invocation/source access.
    module.NATIVE_PROTOCOL_SHA256=module.digest(module.canonical(module.native_policy()))
    return module


def test_native_profile_keeps_exact_default_policy_and_disjoint_source_scope(monkeypatch):
    n=fresh_native_driver(monkeypatch);n.registered();n.registered_native(n.NATIVE_SPEC)
    assert n.digest(n.canonical(n.policy()))=='c19651531d9634ce14677fdb1e0f48abb4b73cae7c76cf6c8824f297fe125f74'
    assert len(n.CODE_FILES)==68 and len(n.NATIVE_SPEC.code_files)==69
    assert set(n.NATIVE_SPEC.code_files)-set(n.CODE_FILES)=={n.NATIVE_MODEL}
    assert tuple(len(paths) for head,paths in n.NATIVE_SPEC.historical)==(3,17,19)
    profile=n.native_policy()
    assert profile['semantic_qualifications_not_repeated']==['USB_rows','monthly_market','terminal_ACTIONS','terminal_originals','DAILY','count_recovery']
    assert 'all36' in profile['master_transport'] and 'only_TICKERS_fact_rows_consumed' in profile['master_transport']
    assert profile['effective_spec']['model']==n.NATIVE_MODEL
    assert n.NATIVE_PROFILE=='native-identity-obligations-v2'
    assert n.NATIVE_SCHEMA=='si-native-identity-obligations-offline-observation-v2'
    predecessor=profile['refused_predecessor']
    assert predecessor['profile']=='native-identity-obligations-v1'
    assert predecessor['protocol_sha256']=='7148ab55723bbb26c5d64ea553f150065421d1ab0edb05518c331c1c8de2f9af'
    assert predecessor['runtime_head']=='8056953053eb62d51f72263d8253f68cc19c2fef'
    assert predecessor['negative_sha256']=='b5fb0edcd1b246a9914d926baa984c9d1507eb81ac4dd8253bf82594ec9f035a'
    assert predecessor['historical_only'] is True and predecessor['executable_profile'] is False
    assert predecessor['actual_failed_frame_or_actor_attributed'] is False
    assert 'before_lifetime_return_false_for_other_domains' in profile['native_dispatch']


def test_refused_native_v1_has_no_executable_CLI_selector(monkeypatch):
    n=fresh_native_driver(monkeypatch)
    with pytest.raises(SystemExit) as failure:n.main(['--profile','native-identity-obligations-v1',HEAD,REMOTE])
    assert failure.value.code==2


def test_native_read_flags_accept_only_original_and_automatic_CLOEXEC():
    original=os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK
    assert d._native_read_flags(original)
    assert d._native_read_flags(original|getattr(os,'O_CLOEXEC',0))
    for extra in (os.O_WRONLY,os.O_RDWR,os.O_CREAT,os.O_APPEND,os.O_DIRECTORY,1<<29):
        assert not d._native_read_flags(original|extra)
    assert not d._native_read_flags(True)


@pytest.mark.parametrize('field',d._Spec._fields)
def test_every_effective_native_spec_field_is_bound_before_invocation(monkeypatch,field):
    n=fresh_native_driver(monkeypatch);original=n.NATIVE_SPEC;value=getattr(original,field)
    if type(value) is str:changed=value+'x'
    elif type(value) is int:changed=value+1
    else:changed=value[:-1]
    monkeypatch.setattr(n,'NATIVE_SPEC',original._replace(**{field:changed}))
    with pytest.raises(n.RetainedCompanionInspectionRefusal,match='registration'):n.registered_native(n.NATIVE_SPEC)


def test_native_invocations_have_fresh_issuers_and_do_not_consult_legacy_state(monkeypatch):
    n=fresh_native_driver(monkeypatch)
    first,second=n.Invocation(n.NATIVE_SPEC),n.Invocation(n.NATIVE_SPEC)
    assert first.lease_operations is not second.lease_operations
    assert first.stdin_operations is not second.stdin_operations
    assert first.native_scope_operations is not second.native_scope_operations
    n._USED[0]=True;n._UNKNOWN[0]=True;n._NEGATIVE[0]=(b'fabricated', '0'*64)
    first.check();first.start();second.check()
    assert first.negative is None and first.unknown is False and second.used is False
    first.used=False
    with pytest.raises(n.RetainedCompanionInspectionRefusal,match='spent'):first.start()


def test_native_invocation_original_birth_cannot_be_replaced_or_reflected(monkeypatch):
    n=fresh_native_driver(monkeypatch);operation=n.Invocation(n.NATIVE_SPEC)
    original=operation.lease_operations;birth=operation._birth
    operation.lease_operations=n._lease_issuer();operation._birth=(operation.spec,operation.lease_operations,operation.stdin_operations)
    with pytest.raises(n.RetainedCompanionInspectionRefusal):operation.check()
    operation.lease_operations=original;operation._birth=birth
    with pytest.raises(n.RetainedCompanionInspectionRefusal):operation.check()
    with pytest.raises(n.RetainedCompanionInspectionRefusal,match='witness'):n._invocation_state(operation)


def fake_native_scope(monkeypatch,*,empty_catalogue=False,root=None):
    """Original new scope with PRE-BIRTH toy relative-owner/component seams."""
    from scripts import read_short_interest_native_identity_continuation as native
    from scripts import qualify_short_interest_terminal_actions_offline as actions
    from scripts import qualify_short_interest_usb_native_candidates as helper
    n=fresh_native_driver(monkeypatch)
    if root is not None:n.ROOT=Path(root);n.NATIVE_PROTOCOL_SHA256=n.digest(n.canonical(n.native_policy()))
    operation=n.Invocation(n.NATIVE_SPEC)
    relative=SimpleNamespace(records={},check_code=lambda:None,final=lambda:None,
        functions=((native.capture._OwnedOutput.__init__,native.capture._OwnedOutput.__init__.__code__,native.capture.__dict__),),
        _frame=lambda *args:False)
    if empty_catalogue:
        original=n.native_catalogue_payload
        monkeypatch.setattr(n,'native_catalogue_payload',lambda:{**original(),'original_members':0,'child_members':0})
    bodies={name:(d.ROOT/name).read_bytes() for name in ('scripts/continue_short_interest_native_identity.py',
        'scripts/finalize_short_interest_master_offline.py','scripts/build_short_interest_native_master_offline.py')}
    runtime=SimpleNamespace(invocation=operation,spec=n.NATIVE_SPEC,native=native,actions=actions,master=actions.master,bodies=bodies,
        helper=SimpleNamespace(_NativeRelativeReads=lambda *args:relative,_callsite=helper._callsite),head=HEAD,remote=REMOTE,clock=Clock())
    scope=n.NativeSourceScope(runtime);runtime.native_scope=scope
    exec('def _toy_original_component(runtime,state):\n scope=runtime.native_scope\n scope.activate(sys._getframe())\n yield scope.check()\n yield scope.check()\n',n.__dict__)
    n._NATIVE_COMPONENT_CODE=n._toy_original_component.__code__
    state={};iterator=n._toy_original_component(runtime,state);state['generator']=iterator
    assert next(iterator) is None
    return n,operation,runtime,scope,iterator


def test_native_scope_public_checks_return_no_private_state(monkeypatch):
    n,operation,runtime,scope,iterator=fake_native_scope(monkeypatch)
    assert scope.check() is None
    with pytest.raises(n.RetainedCompanionInspectionRefusal,match='witness'):scope._state()
    with pytest.raises(n.RetainedCompanionInspectionRefusal):scope.check()
    iterator.close()


def test_native_scope_reflected_issuer_and_restore_cannot_clear_failure(monkeypatch):
    n,operation,runtime,scope,iterator=fake_native_scope(monkeypatch)
    with pytest.raises(n.RetainedCompanionInspectionRefusal,match='witness'):operation.native_scope_operations[1](scope)
    with pytest.raises(n.RetainedCompanionInspectionRefusal):scope.check()
    iterator.close()


def test_native_scope_original_issuer_and_runtime_replacement_latches(monkeypatch):
    n,operation,runtime,scope,iterator=fake_native_scope(monkeypatch)
    scope.runtime=SimpleNamespace(invocation=operation)
    with pytest.raises(n.RetainedCompanionInspectionRefusal):scope.check()
    scope.runtime=runtime
    with pytest.raises(n.RetainedCompanionInspectionRefusal):scope.check()
    iterator.close()


def test_native_scope_uses_only_genuine_guarded_path_and_part_name(monkeypatch):
    n,operation,runtime,scope,iterator=fake_native_scope(monkeypatch);seen=[]
    facade=runtime.native.capture._GuardedSourcePath(n.ROOT,lambda:seen.append('original_guard'))
    assert scope.original_path(facade)==n.ROOT and seen==['original_guard']
    part=n.ROOT/runtime.actions.finalizer.SOURCE/runtime.actions.finalizer.OUTPUT_NAME/'part-001.private'
    assert scope.limit(part)==32*1024**2
    class ForeignPath:
        def __fspath__(self):return str(n.ROOT)
    with pytest.raises(n.RetainedCompanionInspectionRefusal,match='scope'):scope.original_path(ForeignPath())
    with pytest.raises(n.RetainedCompanionInspectionRefusal):scope.check()
    iterator.close()


def test_native_scope_original_finish_closes_internal_read_permission_permanently(monkeypatch):
    n,operation,runtime,scope,iterator=fake_native_scope(monkeypatch,empty_catalogue=True)
    # Named zero-member toy catalogue/relative-owner seam; no actual source proof.
    assert len(scope.finish())==64
    calls=[];monkeypatch.setattr(n.os,'open',lambda *args,**kwargs:calls.append(args))
    with pytest.raises(n.RetainedCompanionInspectionRefusal):scope._digest_file(n.ROOT/'unregistered')
    assert calls==[]
    with pytest.raises(n.RetainedCompanionInspectionRefusal):scope.check()
    iterator.close()


def test_native_publication_clock_is_the_private_original_and_cannot_be_replaced(monkeypatch):
    n=fresh_native_driver(monkeypatch);operation=n.Invocation(n.NATIVE_SPEC)
    monkeypatch.setattr(n,'bootstrap',lambda *args:(_ for _ in ()).throw(RuntimeError('FABRICATED_BOOTSTRAP_ONLY')))
    value=n._observe_native(n.ROOT,HEAD,REMOTE,operation)
    assert value['status']=='incomplete'
    original=operation.publication_clock;assert type(original) is n.Clock
    operation.publication_clock=n.Clock(n.MAX_SECONDS)
    with pytest.raises(n.RetainedCompanionInspectionRefusal,match='registration'):operation.check()
    operation.publication_clock=original
    with pytest.raises(n.RetainedCompanionInspectionRefusal):operation.check()


def native_positive(n):
    value=positive();value['schema']=n.NATIVE_SCHEMA;value['protocol_sha256']=n.NATIVE_PROTOCOL_SHA256
    value['status']='closed_offline_native_identity_obligations_only'
    value['native_source_observation_sha256']=value.pop('private_original_control_chain_sha256')
    return value


def test_native_packet_schema_does_not_accept_default_profile_or_typed_aliases(monkeypatch):
    n=fresh_native_driver(monkeypatch);value=native_positive(n);runtime=packet_runtime()
    assert n._packet(n.canonical(value)+b'\n',HEAD,REMOTE,value['code_mapping_sha256'],runtime,n.NATIVE_SPEC)==value
    old=positive()
    with pytest.raises(n.RetainedCompanionInspectionRefusal,match='packet'):
        n._packet(n.canonical(old)+b'\n',HEAD,REMOTE,old['code_mapping_sha256'],runtime,n.NATIVE_SPEC)
    value['authority']['offline_source_observations_only']=1
    with pytest.raises(n.RetainedCompanionInspectionRefusal,match='packet'):
        n._packet(n.canonical(value)+b'\n',HEAD,REMOTE,value['code_mapping_sha256'],runtime,n.NATIVE_SPEC)


def native_negative(n):
    value=negative();value['schema']=n.NATIVE_SCHEMA;value['protocol_sha256']=n.NATIVE_PROTOCOL_SHA256
    return value


@pytest.mark.parametrize('boundary',('child_exit','bothEOF','stderr','runtime','teardown','final_lane','live_timeout'))
def test_native_controller_owns_exit_EOF_original_negative_and_final_closure(monkeypatch,boundary):
    n=fresh_native_driver(monkeypatch)
    value=native_negative(n) if boundary in ('runtime','teardown') else native_positive(n)
    events,process,value,state=controller_fixture(monkeypatch,driver=n,profile=n.NATIVE_SPEC,value=value,
        child_code=2 if boundary=='child_exit' else None,closed=boundary!='bothEOF',
        stderr=b'FABRICATED_STDERR' if boundary=='stderr' else b'',
        late=boundary if boundary in ('runtime','teardown') else None,live=boundary=='live_timeout')
    signals=[]
    monkeypatch.setattr(n.os,'getpgid',lambda pid:42);monkeypatch.setattr(n.os,'getsid',lambda pid:42)
    monkeypatch.setattr(n.os,'killpg',lambda pid,sig:signals.append((pid,sig)))
    if boundary=='final_lane':
        original=n.Runtime.close
        def close_then_advance(self):original(self);state['lane_advanced']=True
        monkeypatch.setattr(n.Runtime,'close',close_then_advance)
        def guard(*args):
            if state.get('lane_advanced'):raise n.RetainedCompanionInspectionRefusal('lane')
        monkeypatch.setattr(n,'guard',guard)
    output=io.BytesIO();monkeypatch.setattr(n.sys,'stdout',SimpleNamespace(buffer=output))
    assert n.main(['--profile',n.NATIVE_PROFILE,HEAD,REMOTE])==2
    packet=json.loads(output.getvalue());assert packet['schema']==n.NATIVE_SCHEMA and packet['status']=='incomplete'
    if boundary in ('runtime','teardown'):
        assert packet['validated_worker_failure']['original_packet_sha256']==n.digest(n.canonical(value)+b'\n')
        assert packet['validated_worker_failure']['diagnostic']==value['diagnostic']
    else:assert 'validated_worker_failure' not in packet
    assert signals==([(42,n.signal.SIGKILL)] if boundary=='live_timeout' else [])
    assert n._NEGATIVE[0] is None and n._OWNED[0] is None and n._PUBLICATION_CLOCK[0] is None


def test_native_controller_positive_uses_same_fresh_profile_and_postteardown_lane_guard(monkeypatch):
    n=fresh_native_driver(monkeypatch)
    events,process,value,state=controller_fixture(monkeypatch,driver=n,profile=n.NATIVE_SPEC,value=native_positive(n))
    calls=[];monkeypatch.setattr(n,'guard',lambda head,remote,clock,spec:calls.append(spec))
    result=n.coordinate_native_identity_obligations(HEAD,REMOTE)
    assert result['status']=='closed_offline_native_identity_obligations_only' and calls==[n.NATIVE_SPEC,n.NATIVE_SPEC]
    assert events.index('runtime_after_close')<events.index('code_finish')<events.index('module_close')<events.index('code_post_teardown')
    assert process.returncode==0 and n._OWNED[0] is None


def native_original_prefix_script(root,case):
    """Real original protectedbytes/facade; fictional catalogue/parser/Git transport."""
    return r'''
import sys,json
from pathlib import Path
from types import SimpleNamespace
sys.path[:0]=[REPO_ROOT,REPO_TESTS]
import pytest
import test_short_interest_retained_companions_driver as t
mp=pytest.MonkeyPatch();case=CASE;root=Path(TOY_ROOT)
n,operation,runtime,scope,iterator=t.fake_native_scope(mp,root=root,empty_catalogue=case=='postclose')
from scripts import capture_short_interest_native_anchor_cache as custody
from scripts import short_interest_monthly_market_snapshot as snapshot
from scripts import inspect_short_interest_usb_archive as reader
from scripts import qualify_short_interest_usb_rows as usb
from scripts import qualify_short_interest_usb_native_candidates as helper
runtime.bodies={name:(t.d.ROOT/name).read_bytes() for name in n.NATIVE_SPEC.code_files}
runtime.custody=custody;runtime.snapshot=snapshot;runtime.reader=reader;runtime.usb=usb
runtime.helper.RUNTIME=helper.RUNTIME;runtime.helper.RUNTIME_BYTES=helper.RUNTIME_BYTES
runtime.catalogue=n.source_catalogue(runtime);runtime.counters=dict.fromkeys(n._SEAMS,0);runtime.first_denial=None
runtime.denied=n.Runtime.denied.__get__(runtime);runtime.check=lambda:runtime.clock.check()
seen=[];transport=[]
facade=runtime.native.capture._GuardedSourcePath(root,lambda:seen.append('original_guard'))
class StopAfterOriginalRead(Exception):pass
def parser(raw):
 assert raw==b'FICTIONAL_ORIGINAL_INDEX_BYTES'
 raise StopAfterOriginalRead()
mp.setattr(runtime.native.capture.native_builder.segments.MasterReportIndex,'from_bytes',parser)
def fake_original_transport(command,**kwargs):
 assert command[:1]==['/usr/bin/git'] and kwargs['cwd']==root and kwargs['env']==n.environment()
 transport.append(tuple(command))
 return SimpleNamespace(returncode=0,stdout=b'FIXED_FICTIONAL_HISTORY_BYTES',stderr=b'')
mp.setattr(n.subprocess,'run',fake_original_transport)
binding=n.StdinBinding(invocation=operation);runtime.stdin=binding
target=root/runtime.actions.finalizer.SOURCE/runtime.actions.finalizer.OUTPUT_NAME/'index.private.json'
fixed_open_comparisons=[]
def fixed_open_diagnostic(event,args):
 if event!='open' or args[0]!=str(target):return
 frame=sys._getframe(1);flags=args[2];expected=n.os.O_RDONLY|n.os.O_NOFOLLOW|n.os.O_NONBLOCK
 protected=frame.f_code is scope.protected_pin[1] and frame.f_globals is scope.protected_pin[2]
 fixed_open_comparisons.append({'component':'protected' if protected else 'other',
  'flags_exact':flags==expected,'flags_owned_cloexec_only':flags==expected|getattr(n.os,'O_CLOEXEC',0),
  'original_direct_caller':scope.original_caller(frame.f_back) if protected else False})
n.sys.addaudithook(fixed_open_diagnostic)
n.install_denials(runtime,binding)
if case in ('protected','postclose'):
 try:runtime.native.capture.native_builder._source_index(facade,'2026-10-12T06:00:00Z')
 except StopAfterOriginalRead:pass
 except n.RetainedCompanionInspectionRefusal:
  print(json.dumps({'fixed_open_comparisons':fixed_open_comparisons,'first_denial':runtime.first_denial}),file=sys.stderr)
  raise
 else:raise AssertionError('original_parser_boundary_not_reached')
 assert runtime.counters==dict.fromkeys(n._SEAMS,0) and seen
 if case=='postclose':
  assert len(scope.finish())==64
  try:scope._digest_file(target)
  except n.RetainedCompanionInspectionRefusal:pass
  else:raise AssertionError('expired_scope_reopened')
elif case=='historical':
 value=runtime.native.capture.native_builder._historical_finalizer_identity(facade)
 assert len(value)==64 and len(transport)==3 and seen and all(v==0 for v in runtime.counters.values())
elif case=='foreign_reader':
 try:runtime.actions.finalizer._protected_bytes(facade/runtime.actions.finalizer.SOURCE/runtime.actions.finalizer.OUTPUT_NAME/'index.private.json',1024**2)
 except n.RetainedCompanionInspectionRefusal:pass
 else:raise AssertionError('foreign_protected_caller_accepted')
 assert runtime.counters['unrelated_read']==1 and not transport
elif case=='foreign_cwd':
 try:n.subprocess.run(['git','show','ab169b34f8763af7bd529ba98dbe151b5aa46e6c:data/hashing.py'],cwd=facade,capture_output=True,check=False)
 except n.RetainedCompanionInspectionRefusal:pass
 else:raise AssertionError('foreign_facade_cwd_accepted')
 assert runtime.counters['subprocess']==1 and not transport
else:raise AssertionError('fixed_case')
iterator.close()
print('genuine_original_native_prefix_verified')
'''.replace('REPO_ROOT',repr(str(d.ROOT))).replace('REPO_TESTS',repr(str(d.ROOT/'tests'))).replace('CASE',repr(case)).replace('TOY_ROOT',repr(str(root)))


@pytest.mark.parametrize('case',('protected','historical','foreign_reader','foreign_cwd','postclose'))
def test_native_genuine_guarded_original_read_and_historical_Git_prefix(tmp_path,case):
    root=tmp_path/'fictional-native-root';root.mkdir(mode=0o700)
    directory=root/'artifacts/short_interest/sharadar_securities_master/sharadar-master-20261012T055800Z/offline-parts-v1'
    directory.mkdir(mode=0o700,parents=True)
    # Every source ancestor in this explicitly fictional catalogue is protected.
    for parent in directory.parents:
        if parent==tmp_path:break
        parent.chmod(0o700)
    target=directory/'index.private.json';target.write_bytes(b'FICTIONAL_ORIGINAL_INDEX_BYTES');target.chmod(0o600)
    script=native_original_prefix_script(root,case);compile(script,'<genuine-native-prefix>','exec')
    result=subprocess.run([sys.executable,'-I','-B','-c',script],cwd=d.ROOT,stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=20)
    assert result.returncode==0,result.stderr.decode()
    assert result.stderr==b'' and result.stdout==b'genuine_original_native_prefix_verified\n'


def test_native_real_69_file_canonical_runtime_initializes_without_source_access():
    script=r'''
from pathlib import Path
from types import ModuleType,MappingProxyType
import sys
root=Path(REPO_ROOT);name='_native_real_canonical_runtime'
n=ModuleType(name);n.__file__=str(root/'scripts/inspect_short_interest_retained_companions.py');sys.modules[name]=n
exec(compile(Path(n.__file__).read_bytes(),n.__file__,'exec'),n.__dict__)
n.NATIVE_PROTOCOL_SHA256=n.digest(n.canonical(n.native_policy()))
n.registered();n.registered_native(n.NATIVE_SPEC)
bodies=MappingProxyType({name:(root/name).read_bytes() for name in n.NATIVE_SPEC.code_files})
primitive=ModuleType('_native_fixture_verified_importer');exec(compile(bodies[n.PRIMITIVE],str(root/n.PRIMITIVE),'exec'),primitive.__dict__)
helper=ModuleType('_native_fixture_stateless_helper');exec(compile(bodies[n.HELPER],str(root/n.HELPER),'exec'),helper.__dict__)
operation=n.Invocation(n.NATIVE_SPEC)
runtime=n.Runtime(bodies,primitive,helper,HEAD,REMOTE,n.Clock(30),invocation=operation)
try:
 runtime.check()
 assert runtime.model.obligation_policy() and runtime.spec is n.NATIVE_SPEC
 assert runtime.catalogue.keys()=={'master'} and runtime.counters==dict.fromkeys(n._SEAMS,0)
 assert len(runtime.bodies)==69
finally:runtime.close()
assert operation.publication_clock is None and n._USED==[False] and n._NEGATIVE==[None]
print('real_69_canonical_runtime_profile_initialized_no_sources')
'''.replace('REPO_ROOT',repr(str(d.ROOT))).replace('HEAD',repr(HEAD)).replace('REMOTE',repr(REMOTE))
    compile(script,'<native-real-runtime>','exec')
    result=subprocess.run([sys.executable,'-I','-B','-c',script],cwd=d.ROOT,stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=30)
    assert result.returncode==0,result.stderr.decode()
    assert result.stderr==b'' and result.stdout==b'real_69_canonical_runtime_profile_initialized_no_sources\n'


def native_wire_fixture(monkeypatch,*,case='green',nrows=1,calibration=False):
    """Genuine stream+producers/model; explicit fictional replay/custody boundaries."""
    from contextlib import contextmanager
    import test_short_interest_native_identity_obligations as lib
    from scripts import stream_short_interest_native_identity_continuation as stream
    n=fresh_native_driver(monkeypatch);hash_counts={'whole_dates':0,'records':0}
    def before_birth(body,module):
        def counted(raw):
            if b'"schema":"si-native-identity-obligations-v1-record"' in raw:hash_counts['records']+=1
            elif b'"schema":"si-native-dated-identity-qualified-date-v1"' in raw:hash_counts['whole_dates']+=1
            return lib.hash_bytes(raw)
        module._TOY_HASH=counted
        return body.replace('from data.hashing import canonical_json, hash_bytes, hash_payload',
            'from data.hashing import canonical_json, hash_payload\nhash_bytes = _TOY_HASH')
    q=lib.fresh(monkeypatch,before_birth=before_birth if calibration else None);captured=lib.archive()
    n._FICTIONAL_HASH_COUNTS=hash_counts
    index=lib.identity.build_composite_native_index(captured);events=[];state={'late':False}
    original_catalogue=n.native_catalogue_payload;toy_sha=lib.hash_payload(list(lib.TOY_DATES))
    monkeypatch.setattr(n,'native_catalogue_payload',lambda:{**original_catalogue(),'expected_dates_sha256':toy_sha})
    monkeypatch.setattr(n,'NATIVE_SPEC',n.NATIVE_SPEC._replace(model_policy_sha256=lib.hash_payload(q.obligation_policy()),
        catalogue_sha256=n.digest(n.canonical(n.native_catalogue_payload()))))
    n.NATIVE_PROTOCOL_SHA256=n.digest(n.canonical(n.native_policy()))
    entries=[]
    def raw_for(at):return next(lib.qualifications(index,dates=(at,),n=nrows)).to_bytes()
    for ordinal,at in enumerate(lib.TOY_DATES,1):
        raw=raw_for(at);entries.append({'query_date':at,'report_path':f'date-{ordinal:03d}.qualified.private.json',
            'report_bytes_sha256':n.digest(raw),'report_bytes':len(raw),'page_count':2,'retrieved_at':lib.NOW})
    entry_lookup={entry['report_path']:entry for entry in entries}
    expected_index=index if case!='index_mismatch' else lib.identity.build_composite_native_index(lib.archive(extra='stocks,8,OTHER,XNYS,N,Domestic Common Stock,BBG000000008,USD,US\n'))
    parent={'dates':list(lib.TOY_DATES),'original_native_index':expected_index.metadata(),
        'source_started_at':lib.NOW,'source_refused_at':lib.NOW,'source_rows':44*nrows}
    if case=='dates_mismatch':parent['dates']=parent['dates'][::-1]
    payload={'parent_source':parent,'old_reports':entries[:44],'new_reports':entries[44:],
        'child_started_at':lib.NOW,'child_completed_at':lib.NOW,'new_rows':68*nrows+(case=='conservation')}
    source=SimpleNamespace(_index=expected_index,check=lambda:events.append('fictional_parent_check'))
    replayed=object.__new__(stream.base.replay.CompletedIdentityReplay)
    read=lambda name:raw_for(entry_lookup[name]['query_date'])
    anchor=(lib.canonical_json(payload),source,read)
    for name,value in (('_metadata',anchor[0]),('_source',source),('_read',read),('_anchor',anchor),('_identity',anchor)):
        object.__setattr__(replayed,name,value)
    class FictionalSourceError(ValueError):pass
    @contextmanager
    def fictional_original_replay_context(root,**kwargs):
        events.append('fictional_native_enter')
        dates=stream.iter_qualified_dates(replayed,read_original=read,guard=lambda:events.append('fictional_source_guard'))
        try:yield replayed,dates
        finally:
            events.append('fictional_native_exit')
            if case in ('source_exit','cleanup'):raise FictionalSourceError('fixture_original_source')
    class Scope:
        def activate(self,frame):events.append('fictional_scope_enter')
        def finish(self):events.append('fictional_scope_close');return '1'*64
    class Held:
        def close(self,*args):events.append('fictional_runtime_close')
        def after_close(self):
            events.append('fictional_runtime_after_close')
            if case=='runtime':state['late']=True
    class Interpreter:
        def audit(self):events.append('fictional_interpreter_audit')
        def after_close(self):events.append('fictional_interpreter_after_close')
    helper=SimpleNamespace(_runtime_read=lambda *args:(Held(),Interpreter()))
    bodies={name:b'NAMED_FICTIONAL_CODE_BOUNDARY' for name in n.NATIVE_SPEC.code_files}
    class Runtime:
        def __init__(self,*args,invocation):
            self.spec=invocation.spec;self.invocation=invocation;self.head=HEAD;self.remote=REMOTE;self.clock=args[5]
            self.model=q;self.identity=lib.identity;self.master=lib.master;self.native_scope=Scope()
            self.native=SimpleNamespace(load_batched_for_current_runtime=fictional_original_replay_context,stream=stream)
            self.actions=SimpleNamespace(finalizer=SimpleNamespace(_reload=lambda root:((captured,None,None),lib.NOW)))
            self.counters=dict.fromkeys(n._SEAMS,0);self.first_denial=None;self.dependencies=packet_runtime().dependencies
            self.ledger_error=q.NativeIdentityObligationRefusal;self.ledger_codes=q._CODES
            self.errors=frozenset((FictionalSourceError,));self.contracts=frozenset(('fixture_original_source',));self.closed=False
        def check(self):assert not self.closed;events.append('fictional_runtime_check');self.clock.check()
        def close(self):
            if self.closed:return
            self.closed=True;events.append('fictional_module_close')
            if case in ('teardown','final_lane'):state['late']=True
    class Code:
        def __init__(self,*args,**kwargs):self.cleanup_failed=False;self.done=False;self.closed=False;self.failed=False;self.receipt='2'*64
        def check(self,*args,**kwargs):pass
        def _check(self,*args,**kwargs):pass
        def verify_open_fd(self,*args,**kwargs):pass
        def read(self,path):
            events.append('fictional_code_read')
            if state['late']:raise n.RetainedCompanionInspectionRefusal('code')
            return bodies[path.relative_to(n.ROOT).as_posix()]
        def audit(self):events.append('fictional_code_audit')
        def finish(self):self.done=True;self.closed=True;events.append('fictional_lease_close')
        def abort(self,**kwargs):self.cleanup_failed=case=='cleanup';events.append('fictional_lease_abort')
        def post_teardown(self):
            events.append('fictional_post_teardown')
            if case=='teardown':raise n.RetainedCompanionInspectionRefusal('code')
    class Stdin:
        def __init__(self,**kwargs):pass
        def check(self):pass
        def diagnostic(self):return None
        def activity_observation(self):return None
    monkeypatch.setattr(n,'bootstrap',lambda *args:(bodies,{},None,helper))
    monkeypatch.setattr(n,'Runtime',Runtime);monkeypatch.setattr(n,'Lease',Code);monkeypatch.setattr(n,'StdinBinding',Stdin)
    monkeypatch.setattr(n,'install_denials',lambda runtime,stdin:runtime.counters)
    monkeypatch.setattr(n,'descriptor_preflight',lambda *args:{'maximum':384,'calculated_peak_including_headroom':371,'baseline_below_bound':4,'limit_raised':False})
    monkeypatch.setattr(n,'git',lambda args,*unused:bodies[args[1].partition(':')[2]])
    def guard(*args):
        events.append('fictional_lane_guard')
        if case=='final_lane' and state['late']:raise n.RetainedCompanionInspectionRefusal('lane')
    monkeypatch.setattr(n,'guard',guard)
    return n,events


@pytest.mark.parametrize('case',('green','index_mismatch','dates_mismatch','conservation','source_exit','cleanup','runtime','teardown','final_lane'))
def test_native112_original_stream_model_and_wire_with_explicit_RAM_boundaries(monkeypatch,case):
    n,events=native_wire_fixture(monkeypatch,case=case)
    packet=n.observe_native_identity_obligations_registered(n.ROOT,runtime_head=HEAD,actual_remote=REMOTE)
    if case=='green':
        assert packet['status']=='closed_offline_native_identity_obligations_only'
        assert events.index('fictional_native_exit')<events.index('fictional_scope_close')<events.index('fictional_module_close')
        assert all(value==0 for value in packet['seam_attempts'].values())
    else:
        assert packet['status']=='incomplete'
        if case=='cleanup':assert packet['cleanup_failed'] is True and packet['diagnostic']['code']=='fixture_original_source'
        if case=='conservation':assert packet['diagnostic']['code']=='conservation'
    assert packet['authority']==n.authority() and n._USED==[False] and n._PUBLICATION_CLOCK==[None]


def test_native_worker_positive_bytes_do_not_survive_late_original_clock_flush(monkeypatch):
    n,events=native_wire_fixture(monkeypatch);made=[]
    class OriginalClock:
        def __init__(self,seconds):self.seconds=seconds;self.late=False;made.append(self)
        def check(self):
            if self.late:raise n.RetainedCompanionInspectionRefusal('deadline')
            return 30
    monkeypatch.setattr(n,'Clock',OriginalClock)
    output=io.BytesIO()
    class Output:
        def write(self,raw):return output.write(raw)
        def flush(self):made[0].late=True
    monkeypatch.setattr(n.sys,'stdout',SimpleNamespace(buffer=Output()))
    assert n.main(['--profile',n.NATIVE_PROFILE,'--worker',HEAD,REMOTE])==2
    packet=json.loads(output.getvalue());assert packet['status']=='closed_offline_native_identity_obligations_only'
    assert len(made)==1 and made[0].seconds==7200


@pytest.mark.parametrize('nrows',(100,200))
def test_native_full112_driver_batching_calibration_no_physical_source_IO(monkeypatch,nrows):
    import time,tracemalloc
    tracemalloc.start();started=time.monotonic()
    n,events=native_wire_fixture(monkeypatch,nrows=nrows,calibration=True)
    packet=n.observe_native_identity_obligations_registered(n.ROOT,runtime_head=HEAD,actual_remote=REMOTE)
    elapsed=time.monotonic()-started;unused_current,peak=tracemalloc.get_traced_memory();tracemalloc.stop()
    assert packet['status']=='closed_offline_native_identity_obligations_only'
    counts=n._FICTIONAL_HASH_COUNTS
    assert counts['whole_dates']==224 and counts['records']==4+112+112*nrows
    assert events.count('fictional_runtime_check')==counts['records']//1024+2
    assert events.count('fictional_code_read')==69
    print(' NATIVE_DRIVER_RAM_CALIBRATION '+json.dumps({'rows_per_date':nrows,'dated_rows':112*nrows,
        'records':counts['records'],'new_model_whole_date_hashes':counts['whole_dates'],
        'new_model_record_hashes':counts['records'],'added_runtime_shape_checks':events.count('fictional_runtime_check'),
        'added_final_code_loop_reads':events.count('fictional_code_read'),
        'original_stream_guard_calls':events.count('fictional_source_guard'),'seconds':round(elapsed,4),
        'traced_peak_bytes':peak,'physical_source_Git_FD_costs_included':False,'actual_runtime_predicted':False},sort_keys=True))


def test_native_added_digest_keeps_original_read_failure_and_separate_close_failure(monkeypatch):
    n=fresh_native_driver(monkeypatch);primary=ValueError('FICTIONAL_ORIGINAL_READ');secondary=OSError(errno.EIO,'FICTIONAL_CLOSE')
    path=n.ROOT/'fictional-unit-path';observed=info();state={'files':{path:(n.stamp(observed),1024,None)}}
    runtime=SimpleNamespace(native_cleanup_failed=False)
    fake=SimpleNamespace(runtime=runtime,_checked_state=lambda:state)
    original=next(cell.cell_contents for cell in n.NativeSourceScope._digest_file.__closure__
        if getattr(cell.cell_contents,'__code__',None) is n._NATIVE_DIGEST_CODE)
    monkeypatch.setattr(n.os,'open',lambda *args,**kwargs:41)
    monkeypatch.setattr(n.os,'fstat',lambda fd:observed)
    monkeypatch.setattr(n.Path,'lstat',lambda self:observed)
    monkeypatch.setattr(n.os,'read',lambda *args:(_ for _ in ()).throw(primary))
    monkeypatch.setattr(n.os,'close',lambda fd:(_ for _ in ()).throw(secondary))
    with pytest.raises(ValueError) as caught:original(fake,path)
    assert caught.value is primary and runtime.native_cleanup_failed is True


@pytest.mark.parametrize('mutation',('runtime_deleted','runtime_replaced','issuer_replaced'))
def test_native_lease_cleanup_uses_original_invocation_after_public_provenance_tamper(monkeypatch,mutation):
    n=fresh_native_driver(monkeypatch);operation=n.Invocation(n.NATIVE_SPEC)
    lease,bodies,metadata,descriptors=fake_lease(monkeypatch,driver=n,invocation=operation)
    runtime=lease.runtime;dirs=dict(lease.dirs);original_operations=operation.lease_operations
    if mutation=='runtime_deleted':del lease.runtime
    elif mutation=='runtime_replaced':lease.runtime=SimpleNamespace()
    else:
        operation.lease_operations=n._lease_issuer()
        with pytest.raises(n.RetainedCompanionInspectionRefusal):operation.check()
    lease.abort(primary=RuntimeError('FICTIONAL_PRIMARY'))
    assert descriptors=={} and lease.closed is True
    lease.runtime=runtime;lease.dirs=dirs;lease.closed=False;lease.failed=False;operation.lease_operations=original_operations
    monkeypatch.setattr(n.os,'fstat',lambda *args:pytest.fail('private failure latch must precede all FD checks'))
    with pytest.raises(n.RetainedCompanionInspectionRefusal):lease.check()


def finished_native_scope_runtime_script(base,case,*,reverse=False):
    """Original runtime reader plus a genuinely closed zero-member toy scope."""
    prefix=kernel_script('green').split('runtime=d.Runtime(',1)[0]
    prefix=prefix.replace('for name in d.CODE_FILES','for name in d.NATIVE_SPEC.code_files')
    if reverse:
        # Named PRE-BIRTH RAM-only reversal of domain-before-lifetime ordering.
        # The original on-disk production code/readers/anchors are untouched.
        prefix=prefix.replace("exec(compile(path.read_bytes(),str(path),'exec'),d.__dict__)",
            "raw=path.read_bytes();needle=b'    def admit_absolute(self,path,flags,frame):\\n';assert raw.count(needle)==1\n"
            "raw=raw.replace(needle,needle+b'        self._checked_state()\\n',1)\nexec(compile(raw,str(path),'exec'),d.__dict__)")
    body=r'''
from types import SimpleNamespace
toy=Path(TMP_LITERAL).resolve();binary=toy/'fabricated-python';invocation=toy/'python';foreign=toy/'late-native.json'
payload=b'FABRICATED_INTERPRETER_BYTES_ONLY'
binary.write_bytes(payload);binary.chmod(0o600);invocation.symlink_to(binary)
foreign.write_bytes(b'FICTIONAL_UNREGISTERED_SOURCE');foreign.chmod(0o600)
native_parts=toy/'artifacts/short_interest/sharadar_securities_master/sharadar-master-20261012T055800Z/offline-parts-v1'
native_parts.mkdir(mode=0o700,parents=True)
for parent in native_parts.parents:
 if parent==toy:break
 parent.chmod(0o700)
native_index=native_parts/'index.private.json';native_index.write_bytes(b'FICTIONAL_CLOSED_SOURCE_NEVER_READ');native_index.chmod(0o600)
# Named PRE-BIRTH tiny-interpreter and zero-source/relative-owner boundaries.
# No real native1519/2619, provider, or original source document is read here.
helper.PYTHON=str(invocation);helper.RUNTIME=str(binary);helper.RUNTIME_BYTES=len(payload);helper.RUNTIME_SHA256=d.digest(payload)
helper.sys=SimpleNamespace(executable=str(invocation),version_info=(3,13,15),exc_info=sys.exc_info,_getframe=sys._getframe)
d.PYTHON=helper.PYTHON;d.RUNTIME_BASE=helper.RUNTIME;d.RUNTIME_BYTES=helper.RUNTIME_BYTES;d.RUNTIME_SHA256=helper.RUNTIME_SHA256
original_catalogue=d.native_catalogue_payload
def zero_source_catalogue():return {**original_catalogue(),'original_members':0,'child_members':0}
d.native_catalogue_payload=zero_source_catalogue
d.NATIVE_SPEC=d.NATIVE_SPEC._replace(catalogue_sha256=d.digest(d.canonical(zero_source_catalogue())))
d.NATIVE_PROTOCOL_SHA256=d.digest(d.canonical(d.native_policy()))
OriginalRelative=helper._NativeRelativeReads
class ZeroSourceRelativeBoundary(OriginalRelative):
 def final(self):
  assert not self.records
  self.finished=True
helper._NativeRelativeReads=ZeroSourceRelativeBoundary
exec('def _fixture_empty_original_component(runtime,state):\n runtime.native_scope.activate(sys._getframe())\n yield None\n state["scope_receipt"]=runtime.native_scope.finish()\n',d.__dict__)
d._NATIVE_COMPONENT_CODE=d._fixture_empty_original_component.__code__
operation=d.Invocation(d.NATIVE_SPEC)
runtime=d.Runtime(bodies,primitive,helper,'a'*40,'b'*40,d.Clock(20),invocation=operation)
held,interpreter=helper._runtime_read(runtime,runtime.clock);runtime.interpreter=interpreter
original_stamp=interpreter.item.original;original_bytes=interpreter.item.raw;original_digest=interpreter.item.digest
component_state={};component=d._fixture_empty_original_component(runtime,component_state);component_state['generator']=component
assert next(component) is None
try:next(component)
except StopIteration:pass
else:raise AssertionError('toy_original_component_not_exhausted')
assert component.gi_frame is None and len(component_state['scope_receipt'])==64
binding=d.StdinBinding(invocation=operation);runtime.stdin=binding;d.install_denials(runtime,binding)
case=CASE_LITERAL;status=0;observation={}
try:
 held.close()
 if case=='runtime_reopen':
  held.after_close();interpreter.after_close();runtime.check()
  assert interpreter.item.original==original_stamp and interpreter.item.raw==original_bytes and interpreter.item.digest==original_digest
  assert runtime.counters==dict.fromkeys(d._SEAMS,0) and runtime.first_denial is None
  observation={'status':'original_runtime_reopen_after_closed_native_scope_passed','original_anchor_unchanged':True}
 elif case=='native_refusal':
  try:runtime.native.capture.native_builder._source_index(toy,'2026-10-12T06:00:00Z')
  except d.RetainedCompanionInspectionRefusal as error:
   assert BaseException.args.__get__(error,BaseException)==('source',)
  else:raise AssertionError('closed_native_scope_admitted_source')
  assert runtime.counters==dict.fromkeys(d._SEAMS,0) and runtime.first_denial is None
  try:runtime.native_scope._digest_file(native_index)
  except d.RetainedCompanionInspectionRefusal:pass
  else:raise AssertionError('closed_native_failure_latch_lost')
  observation={'status':'closed_native_source_still_refused'}
 elif case=='foreign_refusal':
  try:runtime.reader._Read(foreign,1024,runtime.clock,minimum=0)
  except d.RetainedCompanionInspectionRefusal:pass
  else:raise AssertionError('foreign_runtime_scope_admitted')
  assert runtime.counters['unrelated_read']==1 and runtime.first_denial is not None
  observation={'status':'foreign_runtime_scope_still_refused'}
 else:raise AssertionError('fixed_case')
except d.RetainedCompanionInspectionRefusal as error:
 status=2
 observation={'status':'incomplete','diagnostic':d.failure(error,{'stage':'terminal_audit'},runtime),
  'first_denial':runtime.first_denial,'seam_attempts':runtime.counters,
  'original_anchor_unchanged':interpreter.item.original==original_stamp and interpreter.item.raw==original_bytes and interpreter.item.digest==original_digest}
finally:
 held.close(RuntimeError('fabricated_cleanup_primary'));runtime.close()
print(json.dumps(observation,sort_keys=True));sys.exit(status)
'''.replace('TMP_LITERAL',repr(str(base))).replace('CASE_LITERAL',repr(case))
    return prefix+body


@pytest.mark.parametrize('case',('runtime_reopen','native_refusal','foreign_refusal'))
def test_original_runtime_reopen_after_genuinely_finished_native_scope(tmp_path,case):
    script=finished_native_scope_runtime_script(tmp_path,case);compile(script,'<finished-native-runtime>','exec')
    result=subprocess.run([sys.executable,'-I','-B','-c',script],cwd=d.ROOT,stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=30)
    assert result.stderr==b'',result.stderr.decode()
    assert result.returncode==0,result.stdout.decode()
    value=json.loads(result.stdout)
    if case=='runtime_reopen':assert value=={'status':'original_runtime_reopen_after_closed_native_scope_passed','original_anchor_unchanged':True}
    elif case=='native_refusal':assert value['status']=='closed_native_source_still_refused'
    else:assert value['status']=='foreign_runtime_scope_still_refused'


def test_ram_domain_order_reversal_reproduces_closed_scope_runtime_refusal(tmp_path):
    script=finished_native_scope_runtime_script(tmp_path,'runtime_reopen',reverse=True)
    compile(script,'<finished-native-runtime-reversal>','exec')
    result=subprocess.run([sys.executable,'-I','-B','-c',script],cwd=d.ROOT,stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=30)
    assert result.returncode==2 and result.stderr==b''
    value=json.loads(result.stdout)
    assert value['status']=='incomplete' and value['diagnostic']['stage']=='terminal_audit'
    assert value['diagnostic']['family']=='driver' and value['diagnostic']['code']=='source'
    assert value['first_denial'] is None and value['seam_attempts']==dict.fromkeys(d._SEAMS,0)
    assert value['original_anchor_unchanged'] is True


@pytest.mark.parametrize('native',[False,True])
@pytest.mark.parametrize('role',['worker','coordinator'])
def test_expired_deadline_publishes_a_refusal_and_never_a_positive(monkeypatch,native,role):
    n=fresh_native_driver(monkeypatch) if native else d
    entry=('_observe_native' if role=='worker' else '_coordinate_native') if native else ('observe_registered' if role=='worker' else 'coordinate')
    clock=n.Clock(1);clock.failed=True
    for late in (None,native_positive(n) if native else positive()):
        def expired(*args,**kwargs):
            if native:
                operation=args[-1];operation.publication_clock=clock
            else:n._PUBLICATION_CLOCK[0]=clock
            if late is not None:return late
            raise n.RetainedCompanionInspectionRefusal('deadline')
        monkeypatch.setattr(n,entry,expired);output=io.BytesIO();monkeypatch.setattr(n.sys,'stdout',SimpleNamespace(buffer=output))
        assert n.main([*(['--profile',n.NATIVE_PROFILE] if native else []),*(['--worker'] if role=='worker' else []),HEAD,REMOTE])==2
        if late is not None:assert output.getvalue()==b''
        else:
            value=json.loads(output.getvalue());assert value['status']=='incomplete' and value['diagnostic']['code']=='deadline'


@pytest.mark.parametrize('native',[False,True])
def test_secondary_cleanup_failure_is_reported_beside_the_primary(monkeypatch,native):
    n=fresh_native_driver(monkeypatch) if native else d
    controller_fixture(monkeypatch,driver=n,profile=n.NATIVE_SPEC if native else None,
        value=native_positive(n) if native else positive(),stderr=b'FABRICATED_STDERR')
    def abort(self,**kwargs):self.cleanup_failed=True
    monkeypatch.setattr(n.Lease,'abort',abort)
    output=io.BytesIO();monkeypatch.setattr(n.sys,'stdout',SimpleNamespace(buffer=output))
    assert n.main([*(['--profile',n.NATIVE_PROFILE] if native else []),HEAD,REMOTE])==2
    value=json.loads(output.getvalue())
    assert value['diagnostic']['code']=='EOF' and value['cleanup_failed'] is True


def test_git_timeout_is_classified_and_reported_as_unfinished_cleanup(monkeypatch):
    def slow(command,**kwargs):raise subprocess.TimeoutExpired(command,kwargs['timeout'])
    monkeypatch.setattr(d.subprocess,'run',slow)
    with pytest.raises(d.RetainedCompanionInspectionRefusal,match='^Git$'):d.git(['rev-parse','HEAD'],HEAD,Clock())
    assert d._GIT_UNKNOWN==[True] and d._UNKNOWN==[False]


@pytest.mark.parametrize('raised,code',[('runtime','runtime'),('PRIVATE_TEXT','runtime')])
def test_borrowed_interpreter_refusal_keeps_a_fixed_driver_code(raised,code):
    class Foreign(ValueError):pass
    def refuse(*args):raise Foreign(raised)
    helper=SimpleNamespace(CandidateObservationRefusal=Foreign,_runtime_read=refuse)
    with pytest.raises(d.RetainedCompanionInspectionRefusal,match='^'+code+'$') as caught:d._runtime_read(helper,None,Clock())
    assert d.failure(caught.value,{'stage':'imports'})['family']=='driver'
