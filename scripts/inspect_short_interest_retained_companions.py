"""One fixed retained-companion source ledger; no input or cash admission.

Components close sequentially. The final receipt joins finite observations,
without asserting simultaneous or perpetual source stability. No provider,
capture, publisher or caller payload is used.
"""
from __future__ import annotations
import argparse
import ast
from contextlib import contextmanager
import dis
import errno
import fcntl
import hashlib
import importlib
import json
import math
import os
from pathlib import Path
import re
import resource
import selectors
import signal
import stat
import subprocess
import sys
import time
from types import GeneratorType, MappingProxyType, ModuleType

ROOT=Path('/Users/sheltonchen/Documents/Codex/2026-09-03/f/trading_agent__short_interest')
BRANCH='codex/strategy-short-interest'
REF='refs/heads/'+BRANCH
DRIVER='scripts/inspect_short_interest_retained_companions.py'
MODEL='research/short_interest_etf/retained_companion_ledger.py'
PRIMITIVE='scripts/inspect_short_interest_conservative_count_preflight.py'
HELPER='scripts/qualify_short_interest_usb_native_candidates.py'
PYTHON='/Users/sheltonchen/.venvs/trading_agent-py313/bin/python'
RUNTIME_BASE='/opt/homebrew/Cellar/python@3.13/3.13.15/Frameworks/Python.framework/Versions/3.13/bin/python3.13'
RUNTIME_BYTES=34640
RUNTIME_SHA256='fdae91cd6e017f2053cd4e10457b6130e545597b12512ee4180c433ab9ba7dab'
MAX_SECONDS,CONTROLLER_SECONDS,CLEANUP_SECONDS=7200,7230,5
MAX_CODE,MAX_PACKET,MAX_FDS,FD_HEADROOM=8*1024**2,65536,384,64
CONTROL_NAMES=('protocol.private.json','started.json','completed.json','originals.private.json')
MAX_CONTROL_RAW,MAX_CONTROL_RECORD=128*1024**2,256*1024**2
SCHEMA='si-retained-companion-offline-observation-v1'
PROTOCOL_SHA256='c19651531d9634ce14677fdb1e0f48abb4b73cae7c76cf6c8824f297fe125f74'
CATALOGUE_SHA256='2bc320b686b0fce9c5dad19e7f63e8583e6f535c2553a140a49f618c25340a86'
MODEL_POLICY_SHA256='df87e09d684f36335488d0f67060342ec6e67ce3b7300daba7f620f85881723f'
_USED=[False]
_OWNED=[None]
_UNKNOWN=[False]
_NEGATIVE=[None]
_PUBLICATION_CLOCK=[None]
_CODES=frozenset('arguments registration root lane Git code imports runtime clock deadline denied scope source conservation witness packet exit stderr EOF timeout cleanup spent stdin FD'.split())
_STAGES=frozenset('bootstrap imports monthly master terminal ledger terminal_audit coordinator cleanup'.split())
_SEAMS=('network','credentials','capture','publication','mutation','subprocess','unrelated_read')
_RULES=frozenset('network mutation write_open read_unregistered relative_read Git_arguments stdin process metadata'.split())
_ROLES=frozenset('code runtime monthly master class disclosure originals process network mutation other'.split())
_FIELDS=frozenset('caller globals code callsite root owner flags fd name members bytes mode dev ino uid gid nlink size mtime_ns ctime_ns binding device access descriptor'.split())
_STAMP_FIELDS=('dev','ino','uid','gid','mode','nlink','size','mtime_ns','ctime_ns','flags')
_ERRNOS=frozenset(getattr(errno,name) for name in ('EACCES','EPERM','ENOENT','EIO','EBADF','ENOSPC','EROFS','ELOOP','EINTR','EMFILE'))


class RetainedCompanionInspectionRefusal(ValueError):
    pass


def require(value, code):
    if not value: raise RetainedCompanionInspectionRefusal(code)


def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()


def digest(raw): return hashlib.sha256(raw).hexdigest()


def authority():
    return {'offline_source_observations_only':True,'simultaneous_source_custody':False,
        'perpetual_source_stability':False,'current_or_future_source_stability':False,
        'source_fitness_admitted':False,'eligibility_admitted':False,'semantic_cash_admitted':False,
        'actual_input_admitted':False,'backtest_ready':False,'QC_or_Safari':False,
        'new_source_requests':0,'new_claims':0,'new_STARTs':0,'new_charged_bytes':0,
        'credential_reads':0,'outcome_looks':0,'qc_attempts':0}


def policy():
    return {'schema':SCHEMA,'root':str(ROOT),'branch':BRANCH,'code_files':list(CODE_FILES),
        'historical_code':[[head,list(names)] for head,names in HISTORICAL],
        'worker_seconds':MAX_SECONDS,'controller_seconds':CONTROLLER_SECONDS,'maximum_FDs':MAX_FDS,
        'runtime_pin':[PYTHON,RUNTIME_BASE,RUNTIME_BYTES,RUNTIME_SHA256,[3,13,15]],
        'FD_headroom':FD_HEADROOM,'code_bytes':MAX_CODE,'packet_bytes':MAX_PACKET,
        'source_catalogue_sha256':CATALOGUE_SHA256,'monthly_attempts':112,'monthly_panels':112,
        'ledger_policy_sha256':MODEL_POLICY_SHA256,
        'monthly_raw_bytes_ceiling':112*8*1024**2,'monthly_rows_ceiling':112*9999,
        'inherited_component_limits':{'master_archive_bytes':64*1024**2,'master_CSV_bytes':256*1024**2,
            'master_rows':{'tickers':200000,'actions':2000000,'descriptions':100000},
            'class_requests':30,'class_response_bytes':2*1024**2,'disclosure_requests':4,'disclosure_response_bytes':4*1024**2,
            'original_documents_maximum':2,'original_document_bytes':16*1024**2,
            'monthly_normalized_panel_bytes':256*1024**2,'ledger_component_bytes':128*1024**2,
            'private_record_bytes':256*1024**2,'ledger_records':40000000,'ledger_output_bytes':64*1024**3},
        'fabricated_calibration':{'full_panels':112,'N_rows_per_panel':[100,200],
            'source_rows':[11200,22400],'record_hashes':[11443,22643],'whole_input_hashes':[448,448],
            'elapsed_seconds':[18.825328874998377,30.25959595799941],
            'peak_traced_bytes':[56497395,56496942],
            'physical_source_Git_FD_metadata_costs_included':False,'actual_runtime_or_source_fitness_predicted':False},
        'source_sequence':['monthly112','selected_ACTIONS_DESCRIPTIONS','named_terminal_pilot'],
        'master_source_lineage':{'declared_writer_head':'a5ac4c22499e13f04776a8fa145fd3dba72bc383',
            'original_36_member_inventory_sha256':'af57bd5bcbfc435051946be51e6671e7de8f77b0c7739bddc23f89d0e8f48726',
            'external_spent_claim_sha256':'76170777b03b8a1e553777494ffa564c817975f5f4f0b15fffea0651066dcdbd',
            'historical_execution_identity_attested_or_recovered':False,
            'scope':'unchanged_reload_authenticates_retained_bytes_and_declared_head_not_missing_historical_execution_receipt'},
        'source_readers':'original_live_monthly_wrapper_original_actions_sources_original_terminal_source',
        'private_original_controls':list(CONTROL_NAMES)+['exact_original_external_spent_claim'],
        'control_chain_records':5,'maximum_control_raw_bytes':MAX_CONTROL_RAW,'maximum_control_record_bytes':MAX_CONTROL_RECORD,
        'control_semantics':'verbatim_missing_cases_and_original_control_bytes_no_absence_or_semantic_inference',
        'custody':'original_HeldFiles_plus_original_full10_name_bytes_and_directory_FDs_no_rebaseline',
        'witness':'original_generator_post_context_factory_only_no_caller_completion_flag',
        'Git_stdin':'same_original_controller_owned_DEVNULL_fd0_never_reopen_or_rebaseline',
        'stdin_device_identity':'original_dev_ino_rdev_character_type_fullmode_uid_gid_nlink_flags_size_and_exact_F_GETFL_F_GETFD',
        'stdin_device_time':'character_mtime_ctime_activity_recorded_against_original_birth_not_source_file_custody_invariants',
        'regular_file_custody':'UNCHANGED_generic_full10_for_every_source_code_claim_and_runtime_file',
        'runtime':'fixed_original_interpreter_bytes_and_invocation_binding_installed_dependencies_disclosed',
        'final_lane_barrier':'fresh_stateless_physical_Git_root_branch_HEAD_clean_status_tracking_and_actual_matching_remote_after_runtime_and_code_teardown',
        'publication':'hashes_and_false_authority_only_no_persistent_output_or_source_usability_conclusion',
        'authority':authority()}


def registered():
    require(CODE_FILES==tuple(sorted(set(CODE_FILES))) and len(CODE_FILES)==68
        and digest(canonical(policy()))==PROTOCOL_SHA256,'registration')


def environment():
    return {'PATH':'/usr/bin:/bin','GIT_OPTIONAL_LOCKS':'0','GIT_TERMINAL_PROMPT':'0',
        'GIT_CONFIG_NOSYSTEM':'1','PYTHONDONTWRITEBYTECODE':'1','LC_ALL':'C'}


def stamp(info):
    return (info.st_dev,info.st_ino,info.st_uid,info.st_gid,info.st_mode,info.st_nlink,
        info.st_size,info.st_mtime_ns,info.st_ctime_ns,getattr(info,'st_flags',0))


def git_allowed(arguments, head):
    args=tuple(arguments)
    if args in (('rev-parse','--show-toplevel'),('branch','--show-current'),('rev-parse','HEAD'),
            ('status','--porcelain'),('status','--porcelain=v1','-z','--untracked-files=all'),
            ('status','--porcelain=v1','--untracked-files=all'),
            ('status','--porcelain=v2','--branch','--no-ahead-behind','--untracked-files=all'),
            ('rev-parse','refs/remotes/origin/'+BRANCH),('ls-remote','origin',REF),
            ('ls-remote','--exit-code','origin',REF),
            ('ls-remote','--exit-code','--refs','origin',REF)): return True
    if len(args)==2 and args[0]=='show':
        commit,separator,name=args[1].partition(':')
        return bool(separator and (commit==head and name in CODE_FILES
            or any(commit==old and name in names for old,names in HISTORICAL)))
    return args==('merge-base','--is-ancestor','f61a40bf497747cffdda367d2a20c393383c8232',head)


def git(arguments, head, clock):
    require(git_allowed(arguments,head),'Git');clock.check()
    result=subprocess.run(['/usr/bin/git','-c','credential.helper=','-c','core.fsmonitor=false',
        '-c','core.hooksPath=/dev/null',*arguments],cwd=ROOT,env=environment(),
        stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=False,timeout=max(.001,min(20,clock.check())))
    require(type(result.returncode) is int and result.returncode==0 and result.stderr==b''
        and type(result.stdout) is bytes and len(result.stdout)<=MAX_CODE,'Git')
    clock.check();return result.stdout


def guard(head, remote, clock):
    require(type(head) is str and re.fullmatch('[0-9a-f]{40}',head)
        and type(remote) is str and re.fullmatch('[0-9a-f]{40}',remote),'arguments')
    require(ROOT.resolve()==ROOT and Path.cwd().resolve()==ROOT,'root')
    require(git(['rev-parse','--show-toplevel'],head,clock).decode().strip()==str(ROOT)
        and git(['branch','--show-current'],head,clock).decode().strip()==BRANCH
        and git(['rev-parse','HEAD'],head,clock).decode().strip()==head
        and git(['status','--porcelain=v1','-z','--untracked-files=all'],head,clock)==b''
        and git(['rev-parse','refs/remotes/origin/'+BRANCH],head,clock).decode().strip()==remote
        and git(['ls-remote','--exit-code','--refs','origin',REF],head,clock).decode().split()==[remote,REF],'lane')


class Clock:
    def __init__(self,seconds):
        self.begin=self.previous=time.monotonic();self.seconds=seconds;self.failed=False
    def check(self):
        now=time.monotonic()
        if self.failed or not (type(now) in (int,float) and math.isfinite(now)
                and 0<=self.begin<=self.previous<=now and now-self.begin<=self.seconds):
            self.failed=True;raise RetainedCompanionInspectionRefusal('deadline')
        self.previous=now;return self.seconds-(now-self.begin)


def bootstrap(head,remote,clock):
    registered();guard(head,remote,clock);bodies={};stamps={}
    for name in CODE_FILES:
        clock.check();path=ROOT/name
        require(path.resolve()==path,'code')
        fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
        try:
            info=os.fstat(fd);original=stamp(info)
            require(stat.S_ISREG(info.st_mode) and info.st_uid==os.getuid() and info.st_nlink==1
                and not info.st_mode&0o022 and 0<=info.st_size<=MAX_CODE,'code')
            parts=[];size=0
            while True:
                part=os.read(fd,min(65536,MAX_CODE+1-size))
                if not part:break
                size+=len(part);require(size<=MAX_CODE,'code');parts.append(part)
            raw=b''.join(parts)
            require(size==info.st_size and stamp(os.fstat(fd))==stamp(path.lstat())==original
                and raw==git(['show',head+':'+name],head,clock),'code')
            require(stamp(os.fstat(fd))==stamp(path.lstat())==original,'code')
            bodies[name],stamps[name]=raw,original
        finally:os.close(fd)
    primitive=ModuleType('_retained_verified_byte_importer')
    exec(compile(bodies[PRIMITIVE],str(ROOT/PRIMITIVE),'exec'),primitive.__dict__)
    helper=ModuleType('_retained_verified_runtime_helper')
    exec(compile(bodies[HELPER],str(ROOT/HELPER),'exec'),helper.__dict__)
    return MappingProxyType(bodies),MappingProxyType(stamps),primitive,helper


class Runtime:
    def __init__(self,bodies,primitive,helper,head,remote,clock):
        self.bodies,self.helper,self.head,self.remote,self.clock=bodies,helper,head,remote,clock
        require(helper.PYTHON==PYTHON and helper.RUNTIME==RUNTIME_BASE and helper.RUNTIME_BYTES==RUNTIME_BYTES
            and helper.RUNTIME_SHA256==RUNTIME_SHA256,'runtime')
        self.loader=primitive._Graph(dict(bodies));sys.meta_path.insert(0,self.loader)
        self.closed=False;self.modules=[];self.counters=dict.fromkeys(_SEAMS,0);self.first_denial=None
        try:
            for attr,name in (('usb','scripts.qualify_short_interest_usb_rows'),
                    ('reader','scripts.inspect_short_interest_usb_archive'),
                    ('custody','scripts.capture_short_interest_native_anchor_cache'),
                    ('monthly','scripts.qualify_short_interest_native_monthly_market'),
                    ('snapshot','scripts.short_interest_monthly_market_snapshot'),
                    ('actions','scripts.qualify_short_interest_terminal_actions_offline'),
                    ('originals','scripts.qualify_short_interest_terminal_original_offline'),
                    ('model','research.short_interest_etf.retained_companion_ledger')):
                setattr(self,attr,importlib.import_module(name))
            for name in ('encodings.cp437','encodings.utf_8_sig'):importlib.import_module(name)
            self.modules=[(name,module) for name,module in tuple(sys.modules.items()) if name.split('.')[0] in self.loader.roots]
            mutable={'scripts.inspect_short_interest_usb_archive':('_STAMP_FAILURES','_READ_ORIGINS'),
                'research.short_interest_etf.retained_companion_ledger':('_ISSUED','_FAILED','_STARTED')}
            self.shapes=[(module,self.usb._shape(module,mutable.get(name,()))) for name,module in self.modules]
            self.shapes.extend((module,self.usb._shape(module)) for module in (primitive,helper))
            own=sys.modules.get(__name__)
            require(type(own) is ModuleType and own.__dict__ is globals(),'imports')
            self.shapes.append((own,self.usb._shape(own,('_OWNED','_UNKNOWN','_NEGATIVE'))))
            self.names=dict(self.loader.names);self.meta=tuple(sys.meta_path)
            self.methods=tuple((name,getattr(type(self.loader),name),getattr(type(self.loader),name).__code__)
                for name in ('__init__','find_spec','create_module','exec_module'))
            self.dependencies={name:{'version':str(importlib.import_module(name).__version__),
                'path':str(importlib.import_module(name).__file__)} for name in ('pandas','pandas_market_calendars')}
            self.meta=tuple(sys.meta_path);self.catalogue=source_catalogue(self);self.catalogue_anchor=self.catalogue
            self.catalogue_bytes=canonical(catalogue_payload(self.catalogue))
            require(digest(self.catalogue_bytes)==CATALOGUE_SHA256,'registration')
            require(digest(canonical(self.model.ledger_policy()))==MODEL_POLICY_SHA256,'registration')
            self.contracts=frozenset(node.value for raw in bodies.values() for node in ast.walk(ast.parse(raw))
                if isinstance(node,ast.Constant) and type(node.value) is str and re.fullmatch('[A-Za-z0-9_]{1,128}',node.value))
            self.errors=frozenset(value for unused,module in self.modules for value in module.__dict__.values()
                if isinstance(value,type) and value.__module__==module.__name__ and issubclass(value,ValueError))
            self.ledger_error=self.model.RetainedCompanionRefusal;self.ledger_codes=frozenset(self.model._CODES)
            self.check()
        except BaseException:self.close();raise
    def check(self):
        require(not self.closed and tuple(sys.meta_path)==self.meta and self.loader.names==self.names
            and set(self.loader.bodies)==set(self.bodies)
            and all(self.loader.bodies[name] is raw for name,raw in self.bodies.items())
            and self.catalogue is self.catalogue_anchor and canonical(catalogue_payload(self.catalogue))==self.catalogue_bytes
            and digest(self.catalogue_bytes)==CATALOGUE_SHA256
            and digest(canonical(self.model.ledger_policy()))==MODEL_POLICY_SHA256,'imports')
        for name,function,code in self.methods:
            require(getattr(type(self.loader),name) is function and function.__code__ is code,'imports')
        for name,module in self.modules:require(sys.modules.get(name) is module,'imports')
        for module,shape in self.shapes:self.usb._check_shape(module,shape)
        self.clock.check()
    def denied(self,kind,rule,role='other',fields=()):
        require(kind in _SEAMS and rule in _RULES and role in _ROLES and all(field in _FIELDS for field in fields),'registration')
        if self.first_denial is None:self.first_denial={'rule':rule,'role':role,'fields':list(fields)}
        self.counters[kind]+=1;raise RetainedCompanionInspectionRefusal('denied')
    def close(self):
        if self.closed:return
        self.closed=True
        if self.loader in sys.meta_path:sys.meta_path.remove(self.loader)
        modules=self.modules or [(name,module) for name,module in tuple(sys.modules.items()) if name.split('.')[0] in self.loader.roots]
        for name,module in reversed(modules):
            if sys.modules.get(name) is module:del sys.modules[name]


def source_catalogue(runtime):
    """Public frozen selectors only; this function never accesses a source."""
    f=runtime.actions.finalizer;o=runtime.originals.originals;t=o.terminal_reader
    controls=('protocol.private.json','started.json','completed.json')
    class_names={'protocol.json','started.json','completed.json','qualification.private.json'}
    class_names.update(f'attempt-{n:02d}.{suffix}' for n in range(1,31) for suffix in ('started.json','received.json','raw'))
    disclosure=set(controls)|{'evidence.private.json'}
    disclosure.update(f'attempt-{n:02d}.{suffix}' for n in range(1,5) for suffix in ('started.json','received.json','raw'))
    originals=set(controls)|{'originals.private.json'}
    originals.update(f'attempt-{n:02d}.{suffix}' for n in range(1,3) for suffix in ('started.json','received.json','raw'))
    rows={
        'monthly':(runtime.snapshot.DIRECTORY,frozenset(runtime.snapshot.expected_names()),
            'budget-'+runtime.snapshot.CLAIM_ID+'.json',8*1024**2),
        'master':(f.SOURCE,frozenset(f._source_names()),
            'budget-'+runtime.actions.master.PROTOCOL_SHA256+'.json',64*1024**2),
        'class':(t.CLASS_SOURCE,frozenset(class_names),t.class_reader._budget_name(),64*1024**2),
        'disclosure':(o.SOURCE,frozenset(disclosure),'budget-'+o.SOURCE_PROTOCOL_SHA256+'.json',64*1024**2),
        'originals':(runtime.originals.SOURCE,frozenset(originals),
            'budget-'+runtime.originals.SOURCE_PROTOCOL_SHA256+'.json',64*1024**2)}
    require(tuple(rows)==('monthly','master','class','disclosure','originals')
        and len(rows['monthly'][1])==452 and len(rows['master'][1])==36
        and len(rows['class'][1])==94 and len(rows['disclosure'][1])==16 and len(rows['originals'][1])==10,'registration')
    return MappingProxyType(rows)


def catalogue_payload(catalogue):
    return [[role,str(directory),sorted(names),claim,maximum] for role,(directory,names,claim,maximum) in catalogue.items()]


def _source_limit(role,name,maximum):
    if role=='monthly':return maximum
    if name in ('protocol.json','protocol.private.json'):return 131072
    if name in ('qualification.private.json','evidence.private.json','originals.private.json'):return 64*1024**2
    if not name.endswith('.raw'):return 65536
    if role=='master':return 64*1024**2 if name in ('attempt-08.raw','attempt-10.raw','attempt-12.raw') else 131072 if name in ('attempt-04.raw','attempt-05.raw','attempt-06.raw') else 65536
    return {'class':2,'disclosure':4,'originals':16}[role]*1024**2


class Lease:
    """One fixed component's original files; no returned type gains custody."""
    def __init__(self,runtime,roles,*,code=False,expected=None):
        self.runtime,self.roles,self.code=runtime,tuple(roles),code
        self.owner=None;self.dirs={};self.files={};self.closed=False;self.done=False;self.failed=False;self.cleanup_failed=False
        self.members={};self.digests={};self.maximum={};self.anchor=None
        try:
            paths=[]
            if code:
                require(self.roles==('code',) and expected is not None,'scope')
                paths=[ROOT/name for name in CODE_FILES]
                self.maximum={path:MAX_CODE for path in paths}
            else:
                require(self.roles in (('monthly',),('master',),('class','disclosure','originals')),'scope')
                for role in self.roles:
                    relative,possible,claim,maximum=runtime.catalogue[role];directory=ROOT/relative
                    names=frozenset(path.name for path in directory.iterdir())
                    ignored={runtime.actions.finalizer.OUTPUT_NAME} if role=='master' else set()
                    actual=names-ignored
                    require(actual<=possible and actual and (actual==possible if role in ('monthly','master','disclosure') else True),'scope')
                    if role=='class':
                        require(possible-{f'attempt-{n:02d}.raw' for n in range(1,31)}<=actual,'scope')
                    if role=='originals':require({'protocol.private.json','started.json','completed.json','originals.private.json'}<=actual,'scope')
                    self.members[directory]=names
                    for name in sorted(actual):
                        path=directory/name;paths.append(path);self.maximum[path]=_source_limit(role,name,maximum)
                    path=directory.parent/claim;paths.append(path);self.maximum[path]=65536
            require(len(paths)==len(set(paths)) and 1<=len(paths)<= (453 if self.roles==('monthly',) else 256),'FD')
            for path in paths:
                require(path.is_absolute() and path.resolve()==path,'source' if not code else 'code')
                for directory in (path.parent,):
                    if directory in self.dirs:continue
                    info=directory.lstat()
                    require(stat.S_ISDIR(info.st_mode) and info.st_uid==os.getuid()
                        and (not info.st_mode&0o022 if code else stat.S_IMODE(info.st_mode)==0o700),'source')
                    fd=os.open(directory,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
                    self.dirs[directory]=(fd,stamp(info))
                    require(stamp(os.fstat(fd))==stamp(info),'source')
                info=path.lstat()
                require(stat.S_ISREG(info.st_mode) and info.st_uid==os.getuid() and info.st_nlink==1
                    and (not info.st_mode&0o022 if code else stat.S_IMODE(info.st_mode)==0o600)
                    and 0<=info.st_size<=self.maximum[path],'source')
                self.files[path]=stamp(info)
            if self.roles!=('monthly',):
                self.owner=runtime.custody.HeldFiles(tuple(paths),protected=not code,boundary=self.boundary)
            self.anchor=(tuple(self.files.items()),tuple(self.dirs.items()),tuple(self.maximum.items()),tuple(self.members.items()))
            _lease_birth(self)
            if not code:runtime.active_lease=self
            self.check()
            for path in paths:
                raw=self.read(path);self.digests[path]=digest(raw)
                if code:require(raw==expected[0][path.relative_to(ROOT).as_posix()]
                    and self.files[path]==expected[1][path.relative_to(ROOT).as_posix()],'code')
            _lease_event(self,'seal');self.check()
        except BaseException as error:
            self.failed=True;self.abort(primary=error);raise
    def boundary(self):
        self.runtime.check();self.runtime.clock.check()
    def _names(self):
        for directory,names in self.members.items():
            require(frozenset(path.name for path in directory.iterdir())==names,'scope')
    def check(self,*,after=False,full=True):
        try:self._check(after=after,full=full)
        except BaseException:
            self.failed=True;_lease_event(self,'fail');raise
    def _check(self,*,after=False,full=True):
        state=_lease_state(self)
        require(not self.failed and not state['failed'] and self.closed is state['closed']
            and self.done is state['done'] and (not self.closed or after),'source')
        require(self.runtime is state['runtime'] and self.roles is state['roles'] and self.code is state['code']
            and self.owner is state['owner'] and self.anchor is state['anchor']
            and tuple(self.files.items())==state['files'] and tuple(self.maximum.items())==state['maximum']
            and tuple(self.members.items())==state['members']
            and tuple((p,(None if state['dirs_closed'] else fd,original)) for p,(fd,original) in state['dirs'])==tuple(self.dirs.items())
            and (state['digests'] is None or tuple(self.digests.items())==state['digests'])
            and (not self.done or self.receipt==state['receipt']),'source')
        self.boundary()
        if full and self.owner is not None and not self.closed:self.owner.check()
        for directory,(fd,original) in self.dirs.items():
            require(directory.resolve()==directory and stamp(directory.lstat())==original
                and (fd is None and after or fd is not None and stamp(os.fstat(fd))==original),'source')
        if full:
            for path,original in self.files.items():require(stamp(path.lstat())==original,'source')
            self._names()
        self.boundary()
    def read(self,path,*,after=False):
        try:return self._read(path,after=after)
        except BaseException:
            self.failed=True;_lease_event(self,'fail');raise
    def _read(self,path,*,after=False):
        require(path in self.files,'scope');self.check(after=after,full=False)
        require(stamp(path.lstat())==self.files[path],'source')
        if self.owner is not None and not self.closed:
            raw=self.owner.read(path,self.maximum[path])
        else:
            raw=self.runtime.actions.finalizer._protected_bytes(path,self.maximum[path]) if not self.code else self._code_read(path)
        self.check(after=after,full=False);require(stamp(path.lstat())==self.files[path],'source')
        if path in self.digests:require(digest(raw)==self.digests[path],'source')
        return raw
    def _code_read(self,path):
        fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
        try:
            require(stamp(os.fstat(fd))==self.files[path],'code');chunks=[];length=0
            while True:
                part=os.read(fd,min(65536,self.maximum[path]+1-length))
                if not part:break
                chunks.append(part);length+=len(part);require(length<=self.maximum[path],'code')
            require(stamp(os.fstat(fd))==self.files[path] and length==self.files[path][6],'code')
            return b''.join(chunks)
        finally:os.close(fd)
    def audit(self,*,after=False):
        self.check(after=after)
        for path in self.files:self.read(path,after=after)
        self.check(after=after)
    def verify_open_fd(self,path,fd,*,after=False):
        try:
            self.check(after=after,full=True)
            require(path in self.files and stamp(os.fstat(fd))==self.files[path]
                and stamp(path.lstat())==self.files[path],'source')
        except BaseException:
            self.failed=True;_lease_event(self,'fail');raise
    def finish(self):
        primary=None
        try:
            require(not self.closed and not self.done,'source')
            self.audit()
            if self.owner is not None:self.owner.close()
            self.closed=True;_lease_event(self,'close');self.audit(after=True)
            for fd,original in self.dirs.values():os.close(fd)
            self.dirs={path:(None,original) for path,(fd,original) in self.dirs.items()}
            _lease_event(self,'dirs_close')
            self.check(after=True)
            self.receipt=digest(canonical({'roles':list(self.roles),
                'files':[[str(path.relative_to(ROOT)),list(self.files[path]),self.digests[path]] for path in self.files],
                'directories':[[str(path.relative_to(ROOT)),list(original)] for path,(fd,original) in self.dirs.items()],
                'names':[[str(path.relative_to(ROOT)),sorted(names)] for path,names in self.members.items()]}))
            self.done=True;_lease_event(self,'done')
        except BaseException as error:primary=error;self.failed=True;raise
        finally:
            if primary is not None:self.abort(primary=primary)
    def abort(self,*,primary=None):
        _lease_event(self,'fail')
        errors=[]
        if self.owner is not None:
            try:self.owner.close()
            except BaseException as error:errors.append(error)
        for fd,unused in self.dirs.values():
            if fd is not None:
                try:os.close(fd)
                except OSError as error:errors.append(error)
        self.dirs={path:(None,original) for path,(fd,original) in self.dirs.items()}
        self.closed=True
        if errors:
            self.cleanup_failed=True
            if primary is None:raise RetainedCompanionInspectionRefusal('cleanup')
    def post_teardown(self):
        """Compare ORIGINAL code observations without reentering closed contexts."""
        state=_lease_state(self)
        require(self.code is state['code'] is True and state['done'] and not state['failed'] and self.done is True
            and self.receipt==state['receipt'] and tuple(self.files.items())==state['files']
            and tuple(self.maximum.items())==state['maximum'] and tuple(self.digests.items())==state['digests'],'code')
        for path,(unused,original) in state['dirs']:require(stamp(path.lstat())==original,'code')
        for path,original in state['files']:
            self.runtime.clock.check();require(stamp(path.lstat())==original,'code')
            require(digest(self._code_read(path))==dict(state['digests'])[path] and stamp(path.lstat())==original,'code')
        self.runtime.clock.check()


def _lease_issuer():
    """Four bounded leases, with original issuance kept outside caller maps."""
    issued={};namespace=globals()
    codes={name:getattr(Lease,name).__code__ for name in ('__init__','check','_check','read','verify_open_fd','finish','abort','post_teardown')}
    def caller(names):
        frame=sys._getframe(2)
        require(frame.f_globals is namespace and frame.f_code in tuple(codes[name] for name in names),'witness')
        return frame
    def birth(value):
        caller(('__init__',));require(type(value) is Lease and id(value) not in issued and len(issued)<4,'witness')
        issued[id(value)]=(value,{'runtime':value.runtime,'roles':value.roles,'code':value.code,'owner':value.owner,
            'anchor':value.anchor,'files':tuple(value.files.items()),'dirs':tuple(value.dirs.items()),
            'maximum':tuple(value.maximum.items()),'members':tuple(value.members.items()),'digests':None,
            'closed':False,'dirs_closed':False,'done':False,'failed':False,'receipt':None})
    def get(value):
        caller(('_check','post_teardown'));entry=issued.get(id(value));require(entry is not None and entry[0] is value,'witness');return entry[1]
    def event(value,event):
        frame=caller(('__init__','check','read','verify_open_fd','finish','abort'));entry=issued.get(id(value))
        if entry is None:
            require(event=='fail' and frame.f_code is codes['abort'],'witness');return
        require(entry[0] is value,'witness');state=entry[1]
        if event=='seal':
            require(frame.f_code is codes['__init__'] and state['digests'] is None and not state['failed'],'witness')
            state['digests']=tuple(value.digests.items())
        elif event=='close':
            require(frame.f_code is codes['finish'] and not state['closed'] and not state['failed'],'witness');state['closed']=True
        elif event=='done':
            require(frame.f_code is codes['finish'] and state['closed'] and not state['done'] and not state['failed'],'witness')
            state['done']=True;state['receipt']=value.receipt
        elif event=='dirs_close':
            require(frame.f_code is codes['finish'] and state['closed'] and not state['dirs_closed'] and not state['failed'],'witness')
            state['dirs_closed']=True
        elif event=='fail':state['failed']=True
        else:require(False,'witness')
    return birth,get,event


_lease_birth,_lease_state,_lease_event=_lease_issuer()


class StdinBinding:
    """The original controller-owned stdin device, never reopened or adopted."""
    def __init__(self):
        self.failed=False
        info=os.fstat(0);named=os.stat(os.devnull,follow_symlinks=False)
        require(stat.S_ISCHR(info.st_mode) and stat.S_ISCHR(named.st_mode)
            and (info.st_dev,info.st_ino,info.st_rdev)==(named.st_dev,named.st_ino,named.st_rdev),'stdin')
        self.original=stamp(info);self.device=info.st_rdev
        self.access=fcntl.fcntl(0,fcntl.F_GETFL);self.descriptor=fcntl.fcntl(0,fcntl.F_GETFD)
        require(self.access&os.O_ACCMODE==os.O_RDWR,'stdin')
        _stdin_birth(self)
        self.check()
    def check(self):
        state=_stdin_state(self)
        fields=[]
        try:
            require(not self.failed and not state['failed'],'stdin')
            born_stamp,born_device,born_access,born_descriptor=state['birth']
            if (self.original,self.device,self.access,self.descriptor)!=state['birth']:fields.append('binding')
            require(not fields,'stdin')
            observed_stamp=stamp(os.fstat(0));observed_device=os.fstat(0).st_rdev
            observed_access=fcntl.fcntl(0,fcntl.F_GETFL);observed_descriptor=fcntl.fcntl(0,fcntl.F_GETFD)
            fields.extend(_stdin_device_mismatches(observed_stamp,born_stamp))
            activity=tuple(name for index,name in enumerate(_STAMP_FIELDS) if index in (7,8) and observed_stamp[index]!=born_stamp[index])
            state['timestamp_activity']=tuple(sorted(set(state['timestamp_activity'])|set(activity)))
            if observed_device!=born_device:fields.append('device')
            if observed_access!=born_access:fields.append('access')
            if observed_descriptor!=born_descriptor:fields.append('descriptor')
            require(not fields,'stdin')
        except BaseException as error:
            if state['comparison'] is None and (fields or isinstance(error,OSError)):
                state['comparison']=tuple(fields) if fields else ('fd',)
            self.failed=True;state['failed']=True;raise
    def diagnostic(self):
        state=_stdin_state(self);fields=state['comparison']
        require(fields is None or type(fields) is tuple and all(field in _FIELDS for field in fields),'stdin')
        return None if fields is None else {'role':'process','fields':list(fields)}
    def activity_observation(self):
        state=_stdin_state(self)
        return {'role':'process','fields':list(state['timestamp_activity']),'original_observation_retained':True}


def _stdin_device_mismatches(observed,original):
    """ONLY the already-verified stdin character device; never source files."""
    require(type(observed) is tuple and type(original) is tuple and len(observed)==len(original)==10,'stdin')
    return tuple(name for index,(name,actual,born) in enumerate(zip(_STAMP_FIELDS,observed,original))
        if index not in (7,8) and actual!=born)


def _stdin_issuer():
    issued={};namespace=globals();birth_code=StdinBinding.__init__.__code__;check_code=StdinBinding.check.__code__;diagnostic_code=StdinBinding.diagnostic.__code__;activity_code=StdinBinding.activity_observation.__code__
    def birth(value):
        frame=sys._getframe(1)
        require(frame.f_code is birth_code and frame.f_globals is namespace
            and type(value) is StdinBinding and not issued,'stdin')
        issued[id(value)]=(value,{'birth':(value.original,value.device,value.access,value.descriptor),'failed':False,'comparison':None,'timestamp_activity':()})
    def state(value):
        frame=sys._getframe(1);entry=issued.get(id(value))
        require(frame.f_code in (check_code,diagnostic_code,activity_code) and frame.f_globals is namespace
            and entry is not None and entry[0] is value,'stdin')
        return entry[1]
    return birth,state


_stdin_birth,_stdin_state=_stdin_issuer()


def _relative_callsite(function,raw,class_name,name):
    tree=ast.parse(raw);cls=next(node for node in tree.body if isinstance(node,ast.ClassDef) and node.name==class_name)
    fn=next(node for node in cls.body if isinstance(node,ast.FunctionDef) and node.name==name)
    selected=[node for node in ast.walk(fn) if isinstance(node,ast.Call) and isinstance(node.func,ast.Attribute)
        and node.func.attr=='open' and any(key.arg=='dir_fd' for key in node.keywords)]
    require(len(selected)==1,'registration');target=selected[0]
    items=list(dis.get_instructions(function,show_caches=True))
    positions=[n for n,item in enumerate(items) if item.opname in ('CALL','CALL_KW')
        and item.positions.lineno==target.lineno and item.positions.col_offset==target.col_offset]
    require(len(positions)==1,'registration');index=positions[0];offsets=[items[index].offset]
    for item in items[index+1:]:
        if item.opname!='CACHE':break
        offsets.append(item.offset)
    return tuple(offsets)


def _reader_callsites(runtime):
    tree=ast.parse(runtime.bodies['scripts/inspect_short_interest_usb_archive.py'])
    cls=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='_Read');result=[]
    for name in ('__init__','after_close'):
        fn=next(n for n in cls.body if isinstance(n,ast.FunctionDef) and n.name==name)
        nodes=[n for n in ast.walk(fn) if isinstance(n,ast.Call) and
            (isinstance(n.func,ast.Attribute) and n.func.attr=='open' if name=='__init__'
                else isinstance(n.func,ast.Name) and n.func.id=='_Read')]
        require(len(nodes)==(3 if name=='__init__' else 1),'registration')
        instructions=list(dis.get_instructions(getattr(runtime.reader._Read,name),show_caches=True));offsets=[]
        for index,item in enumerate(instructions):
            if item.opname not in ('CALL','CALL_KW') or not any(item.positions.lineno==node.lineno
                    and item.positions.col_offset==node.col_offset for node in nodes):continue
            offsets.append(item.offset)
            for following in instructions[index+1:]:
                if following.opname!='CACHE':break
                offsets.append(following.offset)
        result.append(tuple(offsets))
    return tuple(result)


def install_denials(runtime,stdin):
    """Exact finite code/source catalogue; no pathname-prefix read exception."""
    denied=runtime.denied;original_popen,original_run=subprocess.Popen,subprocess.run
    constructor=getattr(original_popen,'__init__',None)
    constructor_code=getattr(constructor,'__code__',None);constructor_globals=getattr(constructor,'__globals__',None)
    active_git=[None]
    execute=getattr(original_popen,'_execute_child',None)
    execute_code=getattr(execute,'__code__',None);execute_globals=getattr(execute,'__globals__',None)
    constructor_offsets=[]
    if constructor_code is not None:
        instructions=list(dis.get_instructions(constructor,show_caches=True))
        for index,item in enumerate(instructions):
            if item.opname!='LOAD_ATTR' or item.argval!='open':continue
            called=next((i for i in range(index+1,len(instructions)) if instructions[i].opname in ('CALL','CALL_KW')),None)
            if called is None:continue
            constructor_offsets.append(instructions[called].offset)
            for following in instructions[called+1:]:
                if following.opname!='CACHE':break
                constructor_offsets.append(following.offset)
    protected=runtime.actions.finalizer._protected_bytes
    protected_code,protected_globals=protected.__code__,protected.__globals__
    fdopen=os.fdopen;fdopen_code,fdopen_globals=fdopen.__code__,fdopen.__globals__
    protected_tree=ast.parse(runtime.bodies['scripts/qualify_short_interest_action_supplement.py'])
    protected_fn=next(n for n in protected_tree.body if isinstance(n,ast.FunctionDef) and n.name=='_protected_bytes')
    protected_call=next(n for n in ast.walk(protected_fn) if isinstance(n,ast.Call)
        and isinstance(n.func,ast.Attribute) and n.func.attr=='fdopen')
    protected_offsets=[];instructions=list(dis.get_instructions(protected,show_caches=True))
    for index,item in enumerate(instructions):
        if item.opname not in ('CALL','CALL_KW') or item.positions.lineno!=protected_call.lineno or item.positions.col_offset!=protected_call.col_offset:continue
        protected_offsets.append(item.offset)
        for following in instructions[index+1:]:
            if following.opname!='CACHE':break
            protected_offsets.append(following.offset)
    reader_init=runtime.reader._Read.__init__;reader_after=runtime.reader._Read.after_close
    reader_pins=(reader_init.__code__,reader_after.__code__,runtime.reader.__dict__)
    reader_offsets=_reader_callsites(runtime)
    allowed={str(ROOT/name):('code',MAX_CODE) for name in CODE_FILES}
    for role,(relative,names,claim,maximum) in runtime.catalogue.items():
        directory=ROOT/relative
        allowed.update({str(directory/name):(role,maximum) for name in names})
        allowed[str(directory.parent/claim)]=(role,65536)
    allowed[runtime.helper.RUNTIME]=('runtime',runtime.helper.RUNTIME_BYTES)
    directories={str(Path(name).parent) for name in allowed}
    methods=[(runtime.custody.HeldFiles.__init__,'scripts/capture_short_interest_native_anchor_cache.py','HeldFiles','__init__'),
        (runtime.snapshot._MonthlySnapshot.__init__,'scripts/short_interest_monthly_market_snapshot.py','_MonthlySnapshot','__init__'),
        (runtime.snapshot._MonthlySnapshot.read,'scripts/short_interest_monthly_market_snapshot.py','_MonthlySnapshot','read')]
    pins=[(function,function.__code__,function.__globals__,_relative_callsite(function,runtime.bodies[path],cls,name))
        for function,path,cls,name in methods]
    def relative(path,flags,frame):
        if (type(path) is not str or flags not in (os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,
                os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK|getattr(os,'O_CLOEXEC',0))):return False
        for ordinal,(function,code,namespace,offsets) in enumerate(pins):
            if frame.f_code is not code or frame.f_globals is not namespace or frame.f_lasti not in offsets:continue
            if function.__code__ is not code:return False
            local=frame.f_locals
            if ordinal==0:
                paths=local.get('paths');target=local.get('path');parents=local.get('directories');parent=local.get('parent')
                if (type(paths) is not tuple or not 1<=len(paths)<=256 or not isinstance(target,Path)
                        or str(target) not in allowed or target.name!=path or type(parent) is not int
                        or type(parents) is not list or not 0<=parent<len(parents)
                        or any(str(item) not in allowed for item in paths)
                        or type(local.get('self')) is not runtime.custody.HeldFiles):return False
                directory,fd,born=parents[parent]
                if directory!=target.parent:return False
                info=os.fstat(fd)
                return (info.st_dev,info.st_ino,info.st_uid,stat.S_IMODE(info.st_mode))==born
            owner=local.get('self')
            if (type(owner) is not runtime.snapshot._MonthlySnapshot or owner._closed is not False
                    or owner._root!=ROOT or owner._directory!=ROOT/runtime.snapshot.DIRECTORY):return False
            target=owner._claim if ordinal==1 else owner._directory/path
            if str(target) not in allowed or target.name!=path:return False
            if ordinal==2 and (path not in owner._files or local.get('name')!=path):return False
            directory=target.parent
            if directory not in owner._dirs:return False
            fd,born=owner._dirs[directory]
            return runtime.snapshot._directory_stamp(os.fstat(fd),closed=directory==owner._directory)==born
        return False
    def command_policy(command,kwargs):
        if (type(command) not in (list,tuple) or not command or not all(type(item) is str for item in command)
                or kwargs.get('shell') or kwargs.get('executable') is not None or kwargs.get('preexec_fn') is not None
                or kwargs.get('pass_fds',())!=() or kwargs.get('close_fds',True) is not True):
            denied('subprocess','Git_arguments','process',('caller',))
        values=list(command)
        while len(values)>2 and values[1]=='-c' and values[2] in ('credential.helper=','core.fsmonitor=false','core.hooksPath=/dev/null'):del values[1:3]
        if (kwargs.get('cwd') not in (ROOT,str(ROOT)) or values[0] not in ('git','/usr/bin/git')
                or not git_allowed(values[1:],runtime.head)):
            denied('subprocess','Git_arguments','process',('root',))
        return ['/usr/bin/git','-c','credential.helper=','-c','core.fsmonitor=false','-c','core.hooksPath=/dev/null',*values[1:]]
    def popen(command,*args,**kwargs):
        if args:denied('subprocess','Git_arguments','process',('caller',))
        approved=command_policy(command,kwargs)
        if (not (kwargs.get('stdin') is None or type(kwargs.get('stdin')) is int and kwargs['stdin']==0)
                or type(kwargs.get('stdout')) is not int or kwargs['stdout']!=subprocess.PIPE
                or type(kwargs.get('stderr')) is not int or kwargs['stderr']!=subprocess.PIPE
                or kwargs.get('env') not in (None,environment())):
            denied('subprocess','Git_arguments','process',('fd',))
        stdin.check();runtime.clock.check()
        kwargs.update(cwd=ROOT,env=environment(),stdin=0,close_fds=True)
        require(active_git[0] is None,'spent')
        ticket={'command':approved,'frozen':tuple(approved),'environment':kwargs['env'],'frame':sys._getframe(),'owner':None}
        active_git[0]=ticket
        try:return original_popen(approved,**kwargs)
        finally:active_git[0]=None;stdin.check();runtime.clock.check()
    popen_code=popen.__code__
    def run(command,*args,**kwargs):
        if args:denied('subprocess','Git_arguments','process',('caller',))
        approved=command_policy(command,kwargs)
        kwargs.update(cwd=ROOT,env=environment(),timeout=max(.001,min(20,runtime.clock.check(),kwargs.get('timeout',20))))
        return original_run(approved,**kwargs)
    def hook(event,args):
        if event.startswith('socket.') and event!='socket.gethostname':denied('network','network','network')
        if event in ('os.system','os.exec','os.posix_spawn','os.fork','os.forkpty','pty.spawn'):denied('subprocess','process','process')
        if event in ('os.chmod','os.chown','os.chflags','os.utime','os.truncate','os.remove','os.rename','os.mkdir',
                'os.rmdir','os.link','os.symlink','os.setxattr','os.removexattr'):denied('mutation','metadata','mutation')
        if event=='subprocess.Popen':
            executable,command,cwd,env=args;approved=command_policy(command,{'cwd':cwd})
            frame=sys._getframe(1)
            if (active_git[0] is None or active_git[0]['owner'] is None
                    or frame.f_code is not execute_code or frame.f_globals is not execute_globals
                    or frame.f_locals.get('self') is not active_git[0]['owner']
                    or getattr(original_popen,'_execute_child',None) is not execute or execute.__code__ is not execute_code
                    or executable!=approved[0] or command!=approved or env!=environment()):denied('subprocess','Git_arguments','process',('caller',))
            stdin.check()
        if event=='open':
            path,mode,flags=args
            if type(flags) is not int or flags&(os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND):denied('mutation','write_open','mutation',('flags',))
            frame=sys._getframe(1)
            if type(path) is int:
                ticket=active_git[0]
                if (ticket is not None and frame.f_code is constructor_code and frame.f_globals is constructor_globals
                        and frame.f_lasti in constructor_offsets
                        and getattr(original_popen,'__init__',None) is constructor and constructor.__code__ is constructor_code
                        and frame.f_back is ticket['frame'] and frame.f_back.f_code is popen_code
                        and popen.__code__ is popen_code and frame.f_back.f_globals is globals()):
                    local=frame.f_locals;owner=local.get('self')
                    if (type(owner) is original_popen and path in (local.get('c2pread'),local.get('errread'))
                            and path>2 and stat.S_ISFIFO(os.fstat(path).st_mode)
                            and local.get('args') is ticket['command'] and tuple(ticket['command'])==ticket['frozen']
                            and local.get('cwd')==ROOT and local.get('env') is ticket['environment']
                            and ticket['environment']==environment() and local.get('stdin')==0
                            and local.get('stdout')==local.get('stderr')==subprocess.PIPE
                            and local.get('shell') is False and local.get('executable') is None
                            and local.get('preexec_fn') is None and local.get('pass_fds')==()
                            and ticket['owner'] in (None,owner)):
                        ticket['owner']=owner;stdin.check();return
                source=frame.f_back
                if (frame.f_code is fdopen_code and frame.f_globals is fdopen_globals and os.fdopen is fdopen
                        and fdopen.__code__ is fdopen_code and frame.f_locals.get('fd')==path
                        and frame.f_locals.get('mode')=='rb' and source is not None
                        and source.f_code is protected_code and source.f_globals is protected_globals
                        and source.f_lasti in protected_offsets and protected.__code__ is protected_code):
                    target=source.f_locals.get('path');lease=getattr(runtime,'active_lease',None)
                    if (type(lease) is Lease and lease.done is False and type(target) is type(ROOT) and str(target) in allowed
                            and path==source.f_locals.get('fd') and target in lease.files
                            and type(source.f_locals.get('maximum')) is int
                            and lease.files[target][6]<=source.f_locals['maximum']<=lease.maximum[target]):
                        lease.check(after=lease.closed,full=False)
                        if stamp(os.fstat(path))==lease.files[target] and stamp(target.lstat())==lease.files[target]:return
                        lease.verify_open_fd(target,path,after=lease.closed)
                denied('unrelated_read','read_unregistered','other',('fd',))
            if type(path) not in (str,bytes):denied('unrelated_read','read_unregistered','other',('root',))
            path=os.fsdecode(path)
            if '/Library/Keychains/' in path:denied('credentials','read_unregistered','other',('root',))
            if path in allowed or path in directories:return
            if not os.path.isabs(path) and relative(path,flags,frame):return
            if (frame.f_code is reader_pins[0] and frame.f_globals is reader_pins[2]
                    and frame.f_lasti in reader_offsets[0]
                    and reader_init.__code__ is reader_pins[0] and frame.f_back is not None
                    and frame.f_back.f_code is reader_pins[1] and frame.f_back.f_globals is reader_pins[2]
                    and frame.f_back.f_lasti in reader_offsets[1]
                    and reader_after.__code__ is reader_pins[1]):
                original=getattr(getattr(runtime,'interpreter',None),'item',None);local=frame.f_locals
                if (original is not None and frame.f_back.f_locals.get('self') is original
                        and original.path==Path(runtime.helper.RUNTIME) and original.maximum==runtime.helper.RUNTIME_BYTES
                        and local.get('clock') is original.clock is runtime.clock
                        and local.get('component')==original.component
                        and local.get('path')==original.path and local.get('maximum')==original.maximum
                        and local.get('minimum')==0 and local.get('_reopen') is True):
                    expected_parts=original.path.parts
                    if path=='/' or path in expected_parts[1:]:return
            denied('unrelated_read','relative_read' if not os.path.isabs(path) else 'read_unregistered','other',('caller',))
    subprocess.Popen=popen;subprocess.run=run;sys.addaudithook(hook)
    return runtime.counters


def descriptor_preflight():
    """No RLIMIT change: reserve all fixed peak handles plus observed baseline."""
    baseline_fds=tuple(sorted(int(name) for name in os.listdir('/dev/fd') if re.fullmatch('[0-9]+',name)))
    baseline=len(baseline_fds)
    soft,hard=resource.getrlimit(resource.RLIMIT_NOFILE)
    require(baseline<=FD_HEADROOM and all(fd<MAX_FDS for fd in baseline_fds),'FD')
    component_peak=max(54+8+4+2,37+4+1,123+12+1)
    peak=68+12+component_peak+18+8+baseline+FD_HEADROOM
    require(peak<=MAX_FDS and (soft==resource.RLIM_INFINITY or soft>=MAX_FDS),'FD')
    return {'maximum':MAX_FDS,'calculated_peak_including_headroom':peak,'baseline_below_bound':baseline,
        'limit_raised':False}


def _component_witness(lease,state,witnesses):
    frame=sys._getframe(1)
    require(frame.f_code is _COMPONENT_CODE and frame.f_globals is globals()
        and type(state.get('generator')) is GeneratorType and state['generator'].gi_frame is frame
        and frame.f_locals.get('lease') is lease and type(lease) is Lease and lease.done is True
        and lease.closed is True and lease.failed is False and lease.cleanup_failed is False,'witness')
    lease.check(after=True)
    require(len(witnesses)<3 and lease.roles== (('monthly',),('master',),('class','disclosure','originals'))[len(witnesses)],'witness')
    controls=state.get('source_controls') if len(witnesses)==2 else None
    require(len(witnesses)!=2 or type(controls) is tuple and len(controls)==4
        and controls[1]==5 and type(controls[1]) is int and controls[2]<=MAX_CONTROL_RAW,'witness')
    lineage=policy()['master_source_lineage'] if lease.roles==('master',) else None
    witnesses.append((lease.roles,lease.receipt,controls,lineage))


def _control_record(relative,raw):
    """Private bytes only; this detached encoder grants no custody authority."""
    require(type(relative) is str and type(raw) is bytes and len(raw)<=MAX_CONTROL_RAW,'source')
    text=raw.decode('utf-8');require(text.encode('utf-8')==raw,'source')
    record=canonical({'schema':'si-retained-original-control-bytes-v1','original_relative_path':relative,
        'raw_UTF8':text,'original_raw_bytes':len(raw),'original_raw_sha256':digest(raw),
        'scope':'verbatim_original_controls_not_semantic_absence_or_cash_admission','source_authority':False})
    require(len(record)<=MAX_CONTROL_RECORD,'source');return record


def _source_controls(runtime,lease,state):
    frame=sys._getframe(1)
    require(frame.f_code is _COMPONENT_CODE and frame.f_globals is globals()
        and state['generator'].gi_frame is frame and frame.f_locals.get('lease') is lease
        and lease.roles==('class','disclosure','originals') and runtime.active_lease is lease,'witness')
    lease.check();directory=ROOT/runtime.originals.SOURCE
    paths=tuple(directory/name for name in CONTROL_NAMES)+(directory.parent/runtime.catalogue['originals'][2],)
    chain=hashlib.sha256();raw_bytes=0;encoded_bytes=0
    for path in paths:
        raw=lease.read(path);raw_bytes+=len(raw);require(raw_bytes<=MAX_CONTROL_RAW,'source')
        record=_control_record(path.relative_to(ROOT).as_posix(),raw);encoded_bytes+=len(record)
        chain.update(len(record).to_bytes(8,'big'));chain.update(record)
    lease.check();return chain.hexdigest(),len(paths),raw_bytes,encoded_bytes


def _components(runtime,state,witnesses):
    lease=None;inner=None;primary=None
    try:
        state['stage']='monthly';lease=Lease(runtime,('monthly',))
        manifest={name:digest(runtime.bodies[name]) for name in runtime.monthly.code_paths()}
        with runtime.monthly.qualify_registered(ROOT,runtime_head=runtime.head,
                actual_remote=runtime.remote,complete_code_manifest=manifest) as qualified:
            original=qualified.to_payload()
            require(type(original['original_attempts']) is int and original['original_attempts']==112
                and type(original['panels']) is list and len(original['panels'])==112
                and all(entry['after'][0]==entry['before'][0]+1 for entry in original['panels'])
                and type(original['original_raw_rows']) is int and 0<=original['original_raw_rows']<=112*9999
                and type(original['original_raw_bytes']) is int and 0<=original['original_raw_bytes']<=112*8*1024**2,'source')
            original_hash=digest(qualified.to_bytes());inner=qualified.iter_panels()
            state['monthly_totals']=(original['original_raw_rows'],original['original_raw_bytes'],
                tuple((entry['table'],entry['month'],entry['qualification_sha256']) for entry in original['panels']))
            require(type(inner) is GeneratorType,'source')
            yield ('monthly',inner)
            require(inner.gi_frame is None and digest(qualified.to_bytes())==original_hash,'conservation')
            qualified._guard(full=True);lease.audit()
        inner=None;lease.finish();_component_witness(lease,state,witnesses);lease=None;runtime.active_lease=None
        state['stage']='master';lease=Lease(runtime,('master',))
        actions,descriptions,anchor=runtime.actions._sources(ROOT)
        report=runtime.actions.consideration.qualify_sharadar_terminal_consideration(actions,descriptions,retrieved_at=anchor)
        yield ('selected_terminal_actions',report)
        report.to_payload();lease.audit();lease.finish();_component_witness(lease,state,witnesses)
        lease=None;runtime.active_lease=None;del actions,descriptions,report
        state['stage']='terminal';lease=Lease(runtime,('class','disclosure','originals'))
        documents,anchor=runtime.originals._source(ROOT,head=runtime.head,remote=runtime.remote)
        state['source_controls']=_source_controls(runtime,lease,state)
        report=runtime.originals.evidence.qualify_terminal_original_evidence(documents,retrieved_at=anchor)
        yield ('named_terminal_originals',report)
        report.to_payload();lease.audit();lease.finish();_component_witness(lease,state,witnesses)
        lease=None;runtime.active_lease=None;del documents,report
        runtime.check();runtime.clock.check()
    except BaseException as error:
        primary=error;state['component_failure']=failure(error,state,runtime);raise
    finally:
        if inner is not None:
            try:inner.close()
            except BaseException:
                state['cleanup_failed']=True
                if primary is None:raise
        if lease is not None:
            lease.abort(primary=primary)
            state['cleanup_failed']=state.get('cleanup_failed',False) or lease.cleanup_failed


_COMPONENT_CODE=_components.__code__


def _conserve_summary(provisional,count,total,monthly_totals):
    expected_rows,expected_bytes,expected_panels=monthly_totals
    require(type(provisional) is dict and type(provisional.get('records')) is int and provisional['records']==count
        and type(provisional.get('encoded_record_bytes')) is int and provisional['encoded_record_bytes']==total
        and type(provisional.get('monthly_rows')) is int and provisional['monthly_rows']==expected_rows
        and type(provisional.get('monthly_raw_bytes')) is int and provisional['monthly_raw_bytes']==expected_bytes
        and type(provisional.get('record_counts')) is dict and type(provisional['record_counts'].get('monthly_raw_page')) is int
        and provisional['record_counts']['monthly_raw_page']==112
        and type(provisional.get('monthly_panels')) is list and len(provisional['monthly_panels'])==112
        and tuple((entry['table'],entry['month'],entry['qualification_sha256']) for entry in provisional['monthly_panels'])==expected_panels
        and provisional.get('source_context_closure_attested') is False,'conservation')


def observe_registered(root,*,runtime_head,actual_remote):
    """Only this fixed source operation; callers cannot supply observations."""
    require(root==ROOT and type(root) is type(ROOT) and not _USED[0],'arguments');_USED[0]=True
    clock=Clock(MAX_SECONDS);_PUBLICATION_CLOCK[0]=clock
    state={'stage':'bootstrap'};runtime=None;code=None;held=None;interpreter=None
    original_failure=None;cleanup_failed=False;witnesses=[];summary=None
    try:
        bodies,stamps,primitive,helper=bootstrap(runtime_head,actual_remote,clock)
        state['stage']='imports';runtime=Runtime(bodies,primitive,helper,runtime_head,actual_remote,clock)
        descriptors=descriptor_preflight()
        code=Lease(runtime,('code',),code=True,expected=(bodies,stamps))
        held,interpreter=helper._runtime_read(runtime,clock);runtime.interpreter=interpreter
        stdin=StdinBinding();runtime.stdin=stdin;install_denials(runtime,stdin)
        state['generator']=_components(runtime,state,witnesses)
        ledger=runtime.model.bind_retained_companion_ledger(state['generator'])
        count=0;total=0;stream=hashlib.sha256();iterator=ledger.iter_private_records()
        try:
            for raw in iterator:
                require(type(raw) is bytes and len(raw)<=runtime.model.MAX_RECORD_BYTES,'conservation')
                count+=1;total+=len(raw)
                require(count<=runtime.model.MAX_RECORDS and total<=runtime.model.MAX_OUTPUT_BYTES,'conservation')
                stream.update(len(raw).to_bytes(8,'big'));stream.update(raw)
                if count%1024==0:runtime.check();clock.check()
        finally:iterator.close()
        provisional=ledger.provisional_summary()
        _conserve_summary(provisional,count,total,state['monthly_totals'])
        require(state['generator'].gi_frame is None and len(witnesses)==3,'witness')
        state['stage']='terminal_audit';runtime.check();stdin.check()
        interpreter.audit();held.close();held.after_close();interpreter.after_close()
        runtime.check();stdin.check();clock.check();held=None
        for name in CODE_FILES:require(code.read(ROOT/name)==git(['show',runtime_head+':'+name],runtime_head,clock),'code')
        code.audit();guard(runtime_head,actual_remote,clock);stdin.check();code.finish()
        require(all(value==0 for value in runtime.counters.values()),'denied')
        summary={'schema':SCHEMA,'status':'closed_offline_retained_observations_only','head':runtime_head,'remote':actual_remote,
            'protocol_sha256':PROTOCOL_SHA256,'code_mapping_sha256':digest(canonical({n:digest(b) for n,b in bodies.items()})),
            'ledger_provisional_sha256':ledger.provisional_sha256,'private_stream_sha256':stream.hexdigest(),
            'private_original_control_chain_sha256':state['source_controls'][0],
            'sequential_component_witness_sha256':digest(canonical(witnesses)),
            'installed_dependencies':runtime.dependencies,'descriptor_budget':descriptors,
            'seam_attempts':runtime.counters,'first_denial':None,'all_original_contexts_closed':True,'authority':authority()}
        runtime.close();code.post_teardown();runtime=None;code=None
        guard(runtime_head,actual_remote,clock);clock.check()
        return summary
    except BaseException as error:
        original_failure=state.get('component_failure') or failure(error,state,runtime)
    finally:
        primary=sys.exc_info()[1]
        if state.get('generator') is not None:
            try:state['generator'].close()
            except BaseException:cleanup_failed=True
        if code is not None:
            try:code.abort(primary=primary or original_failure)
            except BaseException:cleanup_failed=True
            cleanup_failed=cleanup_failed or code.cleanup_failed
        if held is not None:
            try:held.close(primary or original_failure)
            except BaseException:cleanup_failed=True
        if runtime is not None:
            try:runtime.close()
            except BaseException:cleanup_failed=True
    require(original_failure is not None,'cleanup')
    cleanup_failed=cleanup_failed or state.get('cleanup_failed',False)
    return {'schema':SCHEMA,'status':'incomplete','head':runtime_head,'remote':actual_remote,
        'protocol_sha256':PROTOCOL_SHA256,'diagnostic':original_failure,'cleanup_failed':cleanup_failed,
        'seam_attempts':dict.fromkeys(_SEAMS,0) if runtime is None else runtime.counters,
        'first_denial':None if runtime is None else runtime.first_denial,'authority':authority()}


def failure(error,state,runtime=None):
    family,code='unknown',None;args=BaseException.args.__get__(error,BaseException)
    if type(error) is RetainedCompanionInspectionRefusal:
        family='driver'
        if len(args)==1 and type(args[0]) is str and args[0] in _CODES:code=args[0]
    elif runtime is not None and type(error) is runtime.ledger_error:
        family='ledger'
        if len(args)==1 and type(args[0]) is str and args[0].removeprefix('REFUSED: ') in runtime.ledger_codes:
            code=args[0].removeprefix('REFUSED: ')
    elif runtime is not None and type(error) in runtime.errors:
        family='original_source'
        if len(args)==1 and type(args[0]) is str and args[0].removeprefix('REFUSED: ') in runtime.contracts:
            code=args[0].removeprefix('REFUSED: ')
    number=OSError.errno.__get__(error,type(error)) if isinstance(error,OSError) else None
    stdin_comparison=None
    if runtime is not None and family=='driver' and code=='stdin' and type(getattr(runtime,'stdin',None)) is StdinBinding:
        stdin_comparison=runtime.stdin.diagnostic()
    return {'stage':state['stage'] if state.get('stage') in _STAGES else 'bootstrap','family':family,'code':code,
        'errno':number if type(number) is int and number in _ERRNOS else None,'stdin_comparison':stdin_comparison,'source_authority':False}


def _collect(process,clock):
    selector=selectors.DefaultSelector();parts={'stdout':bytearray(),'stderr':bytearray()}
    try:
        for name in parts:selector.register(getattr(process,name),selectors.EVENT_READ,name)
        while selector.get_map():
            for key,unused in selector.select(timeout=max(.001,min(.1,clock.check()))):
                raw=os.read(key.fileobj.fileno(),8192)
                if not raw:selector.unregister(key.fileobj);key.fileobj.close();continue
                parts[key.data].extend(raw);require(len(parts[key.data])<=(MAX_PACKET if key.data=='stdout' else 4096),'packet')
            clock.check()
        process.wait(timeout=max(.001,clock.check()))
        return bytes(parts['stdout']),bytes(parts['stderr'])
    except BaseException:
        if process.poll() is not None and selector.get_map():_UNKNOWN[0]=True
        raise
    finally:selector.close()


def _stop_factory(coordinate_code):
    getframe=sys._getframe;namespace=globals()
    def stop(process):
        record=_OWNED[0];frame=getframe(1)
        require(type(record) is tuple and record[0] is process and record[1] is frame
            and frame.f_code is coordinate_code and frame.f_globals is namespace
            and frame.f_locals.get('process') is process,'cleanup')
        if process.poll() is not None:return
        require(type(process.pid) is int and process.pid>0 and os.getpgid(process.pid)==os.getsid(process.pid)==process.pid,'cleanup')
        os.killpg(process.pid,signal.SIGKILL)
        try:process.communicate(timeout=CLEANUP_SECONDS)
        except BaseException:_UNKNOWN[0]=True;raise
    return stop


def _packet(raw,head,remote,mapping,runtime):
    require(type(raw) is bytes and 0<len(raw)<=MAX_PACKET and raw.endswith(b'\n'),'packet')
    def pairs(items):
        result={}
        for key,value in items:require(key not in result,'packet');result[key]=value
        return result
    try:packet=json.loads(raw,object_pairs_hook=pairs,parse_constant=lambda unused:require(False,'packet'))
    except (ValueError,UnicodeError,RecursionError):raise RetainedCompanionInspectionRefusal('packet') from None
    require(type(packet) is dict and canonical(packet)+b'\n'==raw and packet.get('schema')==SCHEMA
        and packet.get('head')==head and packet.get('remote')==remote and packet.get('protocol_sha256')==PROTOCOL_SHA256
        and type(packet.get('authority')) is dict and canonical(packet['authority'])==canonical(authority()),'packet')
    require(type(packet.get('seam_attempts')) is dict and set(packet['seam_attempts'])==set(_SEAMS)
        and all(type(v) is int and v>=0 for v in packet['seam_attempts'].values()),'packet')
    first=packet.get('first_denial')
    require(first is None or type(first) is dict and set(first)=={'rule','role','fields'}
        and first['rule'] in _RULES and first['role'] in _ROLES and type(first['fields']) is list
        and all(type(v) is str and v in _FIELDS for v in first['fields']),'packet')
    if packet.get('status')=='incomplete':
        require(set(packet)=={'schema','status','head','remote','protocol_sha256','diagnostic','cleanup_failed','seam_attempts','first_denial','authority'}
            and type(packet['cleanup_failed']) is bool,'packet')
        value=packet['diagnostic'];require(type(value) is dict and set(value)=={'stage','family','code','errno','stdin_comparison','source_authority'}
            and value['stage'] in _STAGES and value['family'] in ('driver','ledger','original_source','unknown')
            and (value['code'] is None or type(value['code']) is str
                and value['code'] in (_CODES if value['family']=='driver' else runtime.ledger_codes if value['family']=='ledger'
                    else runtime.contracts if value['family']=='original_source' else ()))
            and (value['errno'] is None or type(value['errno']) is int and value['errno'] in _ERRNOS)
            and value['source_authority'] is False,'packet')
        comparison=value['stdin_comparison']
        require(comparison is None or type(comparison) is dict and set(comparison)=={'role','fields'}
            and comparison['role']=='process' and type(comparison['fields']) is list
            and all(type(field) is str and field in _FIELDS for field in comparison['fields'])
            and value['family']=='driver' and value['code']=='stdin','packet')
    else:
        require(packet.get('status')=='closed_offline_retained_observations_only'
            and set(packet)=={'schema','status','head','remote','protocol_sha256','code_mapping_sha256','ledger_provisional_sha256',
                'private_original_control_chain_sha256',
                'private_stream_sha256','sequential_component_witness_sha256','installed_dependencies','descriptor_budget',
                'seam_attempts','first_denial','all_original_contexts_closed','authority'}
            and packet['code_mapping_sha256']==mapping and packet['all_original_contexts_closed'] is True
            and first is None and all(v==0 for v in packet['seam_attempts'].values()),'packet')
        for name in ('ledger_provisional_sha256','private_stream_sha256','sequential_component_witness_sha256','private_original_control_chain_sha256'):
            require(type(packet[name]) is str and re.fullmatch('[0-9a-f]{64}',packet[name]),'packet')
        require(type(packet['installed_dependencies']) is dict
            and canonical(packet['installed_dependencies'])==canonical(runtime.dependencies),'packet')
        for value in packet['installed_dependencies'].values():
            require(type(value) is dict and set(value)=={'version','path'}
                and all(type(item) is str and 0<len(item)<=4096 for item in value.values()),'packet')
        value=packet['descriptor_budget'];require(type(value) is dict and set(value)=={'maximum','calculated_peak_including_headroom','baseline_below_bound','limit_raised'}
            and value['maximum']==MAX_FDS and type(value['maximum']) is int
            and type(value['calculated_peak_including_headroom']) is int and 0<value['calculated_peak_including_headroom']<=MAX_FDS
            and type(value['baseline_below_bound']) is int and 0<=value['baseline_below_bound']<=FD_HEADROOM and value['limit_raised'] is False,'packet')
    return packet


def coordinate(head,remote):
    require(not _USED[0],'spent');_USED[0]=True
    clock=Clock(CONTROLLER_SECONDS);_PUBLICATION_CLOCK[0]=clock
    runtime=None;code=None;held=None;interpreter=None;process=None;primary=None;packet=None
    try:
        bodies,stamps,primitive,helper=bootstrap(head,remote,clock)
        runtime=Runtime(bodies,primitive,helper,head,remote,clock);descriptor_preflight()
        code=Lease(runtime,('code',),code=True,expected=(bodies,stamps))
        held,interpreter=helper._runtime_read(runtime,clock);interpreter.audit()
        process=subprocess.Popen([PYTHON,'-I','-B',str(ROOT/DRIVER),'--worker',head,remote],cwd=ROOT,env=environment(),
            stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,start_new_session=True,close_fds=True)
        _OWNED[0]=(process,sys._getframe());interpreter.audit()
        stdout,stderr=_collect(process,clock)
        require(stderr==b'' and process.stdout.closed and process.stderr.closed,'EOF')
        mapping=digest(canonical({n:digest(b) for n,b in bodies.items()}));packet=_packet(stdout,head,remote,mapping,runtime)
        require(type(process.returncode) is int and process.returncode==(0 if packet['status']=='closed_offline_retained_observations_only' else 2),'exit')
        if packet['status']=='incomplete':_NEGATIVE[0]=(canonical(packet),digest(stdout))
        interpreter.audit();held.close();held.after_close();interpreter.after_close();runtime.check();held=None
        for name in CODE_FILES:require(code.read(ROOT/name)==git(['show',head+':'+name],head,clock),'code')
        code.audit();guard(head,remote,clock);code.finish()
        runtime.close();code.post_teardown();runtime=None;code=None
        guard(head,remote,clock)
        clock.check();require(not _UNKNOWN[0],'cleanup')
        return packet
    except BaseException as error:primary=error;raise
    finally:
        cleanup_error=None
        if process is not None and process.poll() is None:
            try:_stop_owned(process)
            except BaseException as error:_UNKNOWN[0]=True;cleanup_error=error
        _OWNED[0]=None
        for operation in ((lambda:code.abort(primary=primary)) if code is not None else None,
                (lambda:held.close(primary)) if held is not None else None,
                runtime.close if runtime is not None else None):
            if operation is None:continue
            try:operation()
            except BaseException as error:
                if cleanup_error is None:cleanup_error=error
        if cleanup_error is not None and primary is None:raise cleanup_error


_stop_owned=_stop_factory(coordinate.__code__)


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--worker',action='store_true')
    parser.add_argument('head');parser.add_argument('remote');args=parser.parse_args(argv)
    try:
        packet=observe_registered(ROOT,runtime_head=args.head,actual_remote=args.remote) if args.worker else coordinate(args.head,args.remote)
    except BaseException as error:
        packet={'schema':SCHEMA,'status':'incomplete','head':args.head,'remote':args.remote,'protocol_sha256':PROTOCOL_SHA256,
            'diagnostic':failure(error,{'stage':'coordinator'}),'cleanup_failed':_UNKNOWN[0] is not False,
            'seam_attempts':dict.fromkeys(_SEAMS,0),'first_denial':None,'authority':authority()}
        if _NEGATIVE[0] is not None:
            original_raw,sha=_NEGATIVE[0];original=json.loads(original_raw);packet['validated_worker_failure']={'diagnostic':original['diagnostic'],
                'cleanup_failed':original['cleanup_failed'],'seam_attempts':original['seam_attempts'],
                'first_denial':original['first_denial'],'original_packet_sha256':sha}
    clock=_PUBLICATION_CLOCK[0]
    try:
        require(type(clock) is Clock,'clock');clock.check()
        raw=canonical(packet)+b'\n';require(len(raw)<=MAX_PACKET,'packet')
        clock.check();sys.stdout.buffer.write(raw);sys.stdout.buffer.flush();clock.check()
    except BaseException:return 2
    return 0 if packet['status']=='closed_offline_retained_observations_only' else 2
CODE_FILES=('data/__init__.py', 'data/exchange_calendar.py', 'data/financial_primitives.py', 'data/hashing.py', 'ml/__init__.py', 'ml/immutable_io.py', 'research/__init__.py', 'research/short_interest_etf/__init__.py', 'research/short_interest_etf/availability.py', 'research/short_interest_etf/contracts.py', 'research/short_interest_etf/finra_source_qualification.py', 'research/short_interest_etf/massive_action_supplement.py', 'research/short_interest_etf/massive_class_denominator.py', 'research/short_interest_etf/native_dated_class_reference.py', 'research/short_interest_etf/native_dated_identity.py', 'research/short_interest_etf/native_grouped_market_source.py', 'research/short_interest_etf/native_listed_venue_namespace.py', 'research/short_interest_etf/native_market_input_protocol.py', 'research/short_interest_etf/native_monthly_market_qualification.py', 'research/short_interest_etf/native_parallel_count_contract.py', 'research/short_interest_etf/native_population_class_matrix.py', 'research/short_interest_etf/native_reported_anchor_cache.py', 'research/short_interest_etf/native_reported_anchor_plan.py', 'research/short_interest_etf/preregistration.py', 'research/short_interest_etf/retained_companion_ledger.py', 'research/short_interest_etf/sharadar_actual_input_binding.py', 'research/short_interest_etf/sharadar_companion_qualification.py', 'research/short_interest_etf/sharadar_master_segments.py', 'research/short_interest_etf/sharadar_native_master_index.py', 'research/short_interest_etf/sharadar_native_observations.py', 'research/short_interest_etf/sharadar_securities_master.py', 'research/short_interest_etf/sharadar_terminal_consideration.py', 'research/short_interest_etf/terminal_disclosure_evidence.py', 'research/short_interest_etf/terminal_original_evidence.py', 'scripts/build_short_interest_native_master_offline.py', 'scripts/capture_short_interest_native_anchor_cache.py', 'scripts/capture_short_interest_native_grouped_market.py', 'scripts/capture_short_interest_native_identity.py', 'scripts/capture_short_interest_native_parallel_counts.py', 'scripts/capture_short_interest_native_population.py', 'scripts/capture_short_interest_native_reported_count_round.py', 'scripts/capture_short_interest_securities_master.py', 'scripts/continue_short_interest_native_identity.py', 'scripts/finalize_short_interest_master_offline.py', 'scripts/inspect_short_interest_conservative_count_preflight.py', 'scripts/inspect_short_interest_retained_companions.py', 'scripts/inspect_short_interest_usb_archive.py', 'scripts/load_short_interest_native_class_matrix.py', 'scripts/load_short_interest_native_identity_continuation.py', 'scripts/preflight_short_interest_native_reported_anchors.py', 'scripts/qualify_finra_short_interest.py', 'scripts/qualify_sharadar_companion.py', 'scripts/qualify_short_interest_action_supplement.py', 'scripts/qualify_short_interest_class_denominator.py', 'scripts/qualify_short_interest_native_monthly_market.py', 'scripts/qualify_short_interest_terminal_actions_offline.py', 'scripts/qualify_short_interest_terminal_disclosure.py', 'scripts/qualify_short_interest_terminal_original_offline.py', 'scripts/qualify_short_interest_usb_native_candidates.py', 'scripts/qualify_short_interest_usb_rows.py', 'scripts/read_short_interest_native_identity_continuation.py', 'scripts/short_interest_keychain.py', 'scripts/short_interest_lane_batch_guard.py', 'scripts/short_interest_monthly_market_snapshot.py', 'scripts/short_interest_reported_anchor_cache.py', 'scripts/stream_short_interest_native_identity_continuation.py', 'scripts/verify_short_interest_native_identity_continuation.py', 'scripts/verify_short_interest_terminal_originals.py')
HISTORICAL=(('f61a40bf497747cffdda367d2a20c393383c8232', ('data/hashing.py', 'ml/immutable_io.py', 'scripts/qualify_finra_short_interest.py', 'scripts/qualify_sharadar_companion.py', 'scripts/qualify_short_interest_action_supplement.py', 'scripts/short_interest_keychain.py', 'research/short_interest_etf/native_market_input_protocol.py', 'scripts/capture_short_interest_native_market_inputs.py')), ('4539682f1aff52fc0166c30f23dfeaa6197b72db', ('data/hashing.py', 'ml/immutable_io.py', 'research/short_interest_etf/contracts.py', 'research/short_interest_etf/finra_source_qualification.py', 'research/short_interest_etf/massive_action_supplement.py', 'research/short_interest_etf/massive_class_denominator.py', 'research/short_interest_etf/sharadar_actual_input_binding.py', 'research/short_interest_etf/sharadar_companion_qualification.py', 'research/short_interest_etf/sharadar_securities_master.py', 'research/short_interest_etf/sharadar_master_segments.py', 'research/short_interest_etf/sharadar_native_master_index.py', 'research/short_interest_etf/sharadar_native_observations.py', 'scripts/qualify_finra_short_interest.py', 'scripts/qualify_sharadar_companion.py', 'scripts/qualify_short_interest_action_supplement.py', 'scripts/capture_short_interest_securities_master.py', 'scripts/finalize_short_interest_master_offline.py', 'scripts/build_short_interest_native_master_offline.py', 'scripts/qualify_short_interest_class_denominator.py')), ('da3edc513cb64cc758388546a57c82cd3f295437', ('data/hashing.py', 'ml/immutable_io.py', 'research/short_interest_etf/contracts.py', 'research/short_interest_etf/finra_source_qualification.py', 'research/short_interest_etf/massive_action_supplement.py', 'research/short_interest_etf/massive_class_denominator.py', 'research/short_interest_etf/sharadar_actual_input_binding.py', 'research/short_interest_etf/sharadar_companion_qualification.py', 'research/short_interest_etf/sharadar_securities_master.py', 'research/short_interest_etf/sharadar_master_segments.py', 'research/short_interest_etf/sharadar_native_master_index.py', 'research/short_interest_etf/sharadar_native_observations.py', 'scripts/qualify_finra_short_interest.py', 'scripts/qualify_sharadar_companion.py', 'scripts/qualify_short_interest_action_supplement.py', 'scripts/capture_short_interest_securities_master.py', 'scripts/finalize_short_interest_master_offline.py', 'scripts/build_short_interest_native_master_offline.py', 'scripts/qualify_short_interest_class_denominator.py', 'research/short_interest_etf/terminal_disclosure_evidence.py', 'scripts/qualify_short_interest_terminal_disclosure.py')), ('9e05c7f1c3184afeca0a1748a3335da4a37483c6', ('data/hashing.py', 'ml/immutable_io.py', 'research/short_interest_etf/contracts.py', 'research/short_interest_etf/finra_source_qualification.py', 'research/short_interest_etf/massive_action_supplement.py', 'research/short_interest_etf/massive_class_denominator.py', 'research/short_interest_etf/sharadar_actual_input_binding.py', 'research/short_interest_etf/sharadar_companion_qualification.py', 'research/short_interest_etf/sharadar_securities_master.py', 'research/short_interest_etf/sharadar_master_segments.py', 'research/short_interest_etf/sharadar_native_master_index.py', 'research/short_interest_etf/sharadar_native_observations.py', 'scripts/qualify_finra_short_interest.py', 'scripts/qualify_sharadar_companion.py', 'scripts/qualify_short_interest_action_supplement.py', 'scripts/capture_short_interest_securities_master.py', 'scripts/finalize_short_interest_master_offline.py', 'scripts/build_short_interest_native_master_offline.py', 'scripts/qualify_short_interest_class_denominator.py', 'research/short_interest_etf/terminal_disclosure_evidence.py', 'scripts/qualify_short_interest_terminal_disclosure.py', 'scripts/verify_short_interest_terminal_originals.py')))

if __name__=='__main__':
    raise SystemExit(main())
