"""One Main-only, read-only diagnostic; no archive replay or Main/source admission.

The tool's actual terminal exit/EOF is an external prerequisite. The original
Main300s limit and every custody predicate remain unchanged. This single
process checks its prospective600s window at boundaries; Git/hdiutil retain
their existing finite waits. No hard interrupt of a filesystem syscall is
claimed. The fixed existing interpreter is pinned by the reused code holder;
its full stdlib/site-package binary closure is not attested here.
"""
import argparse
import ast
import hashlib
import json
import math
import os
from pathlib import Path
import stat
import subprocess
import sys
import time
from types import CodeType, FunctionType, ModuleType, TracebackType

ROOT = Path('/Users/sheltonchen/Documents/Codex/2026-09-03/f/trading_agent__short_interest')
DRIVER = 'scripts/inspect_short_interest_native_main_custody.py'
HELPER = 'scripts/inspect_short_interest_conservative_count_preflight.py'
MAIN = 'scripts/short_interest_native_main_receipt.py'
CARRIER = ROOT / 'artifacts/short_interest/private/custody_attribution/retained_main_receipt/outer-027dcdf095446930.private.json'
BASELINE_BYTES, BASELINE_SHA = 1690, '027dcdf095446930770777a537868896467bfd7d9f6608d2eec6c83ee3d20f41'
SCHEMA, MAX_SECONDS = 'si-native-main-custody-diagnostic-v1', 600
PROTOCOL_SHA256 = 'fa56959e81da2d5963414359b7c16f27cd99547b581a306805e8e6901395a45a'
FIELDS = ('dev', 'ino', 'uid', 'gid', 'mode', 'nlink', 'size', 'mtime_ns', 'ctime_ns')
_CLOCK, _USED, _CLEANUP_FAILED = None, False, False


class DiagnosticRefusal(ValueError): pass
def require(value, code):
    if not value: raise DiagnosticRefusal(code)
def canonical(value): return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False).encode()
def digest(raw): return hashlib.sha256(raw).hexdigest()
def authority():
    return {'read_only_Main_diagnostic_only': True, 'source_admitted': False, 'Main_capability_issued': False,
        'old_process_recreated': False, 'baseline_is_live_custody': False, 'ready_for_backtest': False,
        'provider_HTTP': 0, 'credential_reads': 0, 'new_claims': 0, 'new_STARTs': 0,
        'new_charged_bytes': 0, 'outcome_looks': 0, 'QC_or_Safari': False, 'qc_attempts': 0}
def policy():
    return {'schema': SCHEMA, 'root': str(ROOT), 'driver': DRIVER, 'helper': HELPER, 'Main': MAIN,
        'maximum_seconds': MAX_SECONDS, 'original_Main_seconds': 300, 'carrier': str(CARRIER),
        'original_stdout': [BASELINE_BYTES, BASELINE_SHA], 'code': 'unchanged_helper93_plus_held_newself_and_publicanchor',
        'runtime': 'unchanged_helper_fixed_venv_base_binary_pin_full_binary_closure_not_attested',
        'imports': 'verified_committed_RAM_Graph_only_Main_transitives_execute_no_archive_or_outer',
        'baseline': 'authenticated_original_stdout_arrays_only_never_current_Main_baseline_adoption',
        'projection': 'exact_original_require_caller_CodeType_globals_ASTspan_captured_snapshots_only_no_IO',
        'output': 'closed_predicate_and_FIELD_NAMES_only_no_values_paths_types_or_exception_text',
        'terminal': 'final_original_self_carrier_93_runtime_checks_clock_serialization_flush_then_external_actual_exit',
        'authority': authority()}
def registered(): require(digest(canonical(policy())) == PROTOCOL_SHA256 and MAX_SECONDS == 600, 'registration')


class _Clock:
    def __init__(self): self.begin = self.previous = time.monotonic()
    def check(self):
        now = time.monotonic()
        require(type(now) in (int, float) and math.isfinite(now) and 0 <= self.begin <= self.previous <= now, 'clock')
        require(now - self.begin <= MAX_SECONDS, 'deadline'); self.previous = now
        return MAX_SECONDS - (now - self.begin)
def _stamp(info):
    return (info.st_dev, info.st_ino, info.st_uid, info.st_gid, info.st_mode, info.st_nlink,
        info.st_size, info.st_mtime_ns, info.st_ctime_ns, getattr(info, 'st_flags', 0))
class _Hold:
    def __init__(self, path, clock, private=False, expected_size=None):
        self.path, self.clock, self.fd, self.closed = path, clock, None, False
        try:
            clock.check(); require(path.resolve() == path, 'carrier_or_code')
            self.fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
            info = os.fstat(self.fd); self.original = _stamp(info)
            require(stat.S_ISREG(info.st_mode) and info.st_uid == os.getuid() and info.st_nlink == 1
                and not stat.S_IMODE(info.st_mode) & 0o022 and (not private or stat.S_IMODE(info.st_mode) == 0o600)
                and 0 <= info.st_size <= 8 * 1024 ** 2
                and (expected_size is None or info.st_size == expected_size), 'carrier_or_code')
            self.raw = os.read(self.fd, info.st_size + 1); require(len(self.raw) == info.st_size, 'carrier_or_code'); self.audit()
        except BaseException:
            if self.fd is not None:
                try: os.close(self.fd)
                except BaseException:
                    global _CLEANUP_FAILED
                    _CLEANUP_FAILED = True
                finally: self.fd = None; self.closed = True
            raise
    def audit(self):
        self.clock.check(); require(not self.closed and self.path.resolve() == self.path
            and _stamp(os.fstat(self.fd)) == _stamp(self.path.lstat()) == self.original, 'carrier_or_code')
        os.lseek(self.fd, 0, os.SEEK_SET); require(os.read(self.fd, len(self.raw) + 1) == self.raw, 'carrier_or_code')
        require(_stamp(os.fstat(self.fd)) == _stamp(self.path.lstat()) == self.original, 'carrier_or_code')
    def close(self):
        if not self.closed:
            self.closed = True; fd, self.fd = self.fd, None
            if fd is not None: os.close(fd)
    def after_close(self):
        self.clock.check(); require(self.closed and self.path.resolve() == self.path
            and _stamp(self.path.lstat()) == self.original, 'carrier_or_code')
def _git(args, clock):
    clock.check()
    result = subprocess.run(['/usr/bin/git', '-c', 'credential.helper=', '-c', 'core.fsmonitor=false',
        '-c', 'core.hooksPath=/dev/null', *args], cwd=ROOT, env={'PATH': '/usr/bin:/bin', 'LC_ALL': 'C',
        'GIT_OPTIONAL_LOCKS': '0', 'GIT_TERMINAL_PROMPT': '0', 'GIT_CONFIG_NOSYSTEM': '1'},
        stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=min(30, max(.001, clock.check())), check=False)
    require(result.returncode == 0 and result.stderr == b'' and len(result.stdout) <= 8 * 1024 ** 2, 'Git'); clock.check()
    return result.stdout
def _verify_execution(raw):
    for code in compile(raw, str(ROOT / DRIVER), 'exec', dont_inherit=True).co_consts:
        if not isinstance(code, CodeType): continue
        value = globals().get(code.co_name)
        if isinstance(value, FunctionType): require(value.__code__ == code and value.__globals__ is globals(), 'execution')
        elif isinstance(value, type):
            for method in code.co_consts:
                if isinstance(method, CodeType):
                    require(getattr(value, method.co_name).__code__ == method
                        and getattr(value, method.co_name).__globals__ is globals(), 'execution')


def _nine(value):
    require(type(value) in (list, tuple) and len(value) == 9 and all(type(x) is int and x >= 0 for x in value), 'baseline')
    return tuple(value)
def _baseline(raw, anchor, main):
    require(type(raw) is bytes and len(raw) == BASELINE_BYTES and digest(raw) == BASELINE_SHA == anchor['outer_stdout_sha256'], 'baseline')
    packet = main._json(raw, wire=True)
    keys = {'schema', 'status', 'runtime_head', 'actual_remote', 'operation', 'protocol_sha256', 'native_policy_sha256',
        'receipt_sha256', 'receipt_native_full9_json', 'receipt_native_full9_sha256', 'receipt_directory_full9_json',
        'receipt_directory_full9_sha256', 'receipt_original_flags', 'receipt_bytes', 'projection_sha256',
        'projection_native_full9_sha256', 'actual_root_exit', 'authority'}
    require(set(packet) == keys and packet['schema'] == 'si-native-main-observation-v1'
        and packet['status'] == 'closed_candidate_requires_outer_actual_exit_and_committed_anchor'
        and packet['runtime_head'] == anchor['runtime_head'] and packet['protocol_sha256'] == main.PROTOCOL_SHA256
        and packet['native_policy_sha256'] == anchor['native_policy_sha256']
        and type(packet['actual_root_exit']) is int and packet['actual_root_exit'] == 0
        and main._exact(packet['authority'], main.authority()), 'baseline')
    for name in ('receipt_sha256', 'receipt_native_full9_sha256', 'receipt_directory_full9_sha256',
            'receipt_original_flags', 'projection_sha256', 'projection_native_full9_sha256'):
        require(main._exact(packet[name], anchor[name]), 'baseline')
    file9, dir9 = (_nine(json.loads(packet[name])) for name in ('receipt_native_full9_json', 'receipt_directory_full9_json'))
    require(main.hash_payload(list(file9)) == anchor['receipt_native_full9_sha256']
        and main.hash_payload(list(dir9)) == anchor['receipt_directory_full9_sha256']
        and type(packet['receipt_bytes']) is int and packet['receipt_bytes'] == file9[6], 'baseline')
    return {'receipt': file9, 'receipt_directory': dir9, 'anchor': anchor}
def _sites(source, main):
    tree = ast.parse(source); result = []
    for owner, name, function, labels in (( '_Loaded', '__init__', main._Loaded.__init__, ('receipt_seals', 'projection_binding')),
            ('_HeldArtifact', '_info', main._HeldArtifact._info, ('artifact_metadata',)),
            (None, '_originals', main._originals, ('inventory_binding',)), (None, '_config', main._config, ('config_binding',))):
        body = tree.body if owner is None else next(x for x in tree.body if isinstance(x, ast.ClassDef) and x.name == owner).body
        node = next(x for x in body if isinstance(x, ast.FunctionDef) and x.name == name)
        calls = sorted((x for x in ast.walk(node) if isinstance(x, ast.Call) and isinstance(x.func, ast.Name)
            and x.func.id == 'require' and len(x.args) == 2 and isinstance(x.args[1], ast.Constant)
            and x.args[1].value == 'main_original'), key=lambda x: x.lineno)
        require(len(calls) == len(labels) and function.__globals__ is vars(main), 'site_registration')
        result.extend((function.__code__, x.lineno, x.end_lineno, label) for x, label in zip(calls, labels))
    return result
def _projection(site='unsupported', predicates=(), fields=None):
    return {'site': site, 'failed_predicates': list(predicates), 'field_names': {} if fields is None else fields}
def project_failure(error, main, source, baseline):
    """No stat/open/read or exception formatting: genuine captured snapshots only."""
    try:
        if type(error) is not main.NativeMainReceiptRefusal or BaseException.args.__get__(error) != ('REFUSED: main_original',): return _projection()
        trace = BaseException.__traceback__.__get__(error); frames = []; seen = set()
        while trace is not None:
            if type(trace) is not TracebackType or id(trace) in seen or len(frames) >= 128: return _projection()
            seen.add(id(trace)); frames.append((trace.tb_frame, trace.tb_lineno)); trace = trace.tb_next
        sites = _sites(source, main)
        for (frame, line), (required, unused) in zip(frames, frames[1:]):
            if frame.f_globals is not vars(main): continue
            if (required.f_code is not main.require.__code__ or required.f_globals is not vars(main)
                    or required.f_locals.get('code') != 'main_original'): continue
            for code, first, last, site in sites:
                if frame.f_code is code and first <= line <= last: return _project_snapshot(site, frame.f_locals, main, baseline)
    except BaseException: return _projection('inconsistent_retained_baseline')
    return _projection()
def _project_snapshot(site, local, main, baseline):
    anchor = baseline['anchor']
    if site == 'receipt_seals':
        require(type(local.get('self')) is main._Loaded and main._exact(local['anchor'], anchor), 'snapshot')
        fields, failed = {}, []
        for role, key, pin in (('receipt', 'original', 'receipt_native_full9_sha256'),
                ('receipt_directory', 'directory_original', 'receipt_directory_full9_sha256')):
            actual, original = _nine(local[key]), _nine(baseline[role])
            require(main.hash_payload(list(original)) == anchor[pin], 'baseline')
            if main.hash_payload(list(actual)) != anchor[pin]: failed.append(role + '_stat9_digest')
            fields[role] = [name for name, a, b in zip(FIELDS, actual, original) if a != b]
        require(bool(failed), 'snapshot'); return _projection(site, failed, fields)
    if site == 'artifact_metadata':
        item, info = local['self'], local['info']; require(type(item) is main._HeldArtifact and type(info) is os.stat_result, 'snapshot')
        desc = json.loads(object.__getattribute__(item, '_descriptor_raw')); main._descriptor(desc, desc['name'])
        require(desc['name'] in (main.MAIN_RECEIPT, main.ROOT_PROJECTION), 'snapshot')
        actual, original = _nine(main.p._stamp(info)), _nine(desc['native_full9'])
        fields = [name for name, a, b in zip(FIELDS, actual, original) if a != b]; failed = []
        for name, condition in (('regular', stat.S_ISREG(info.st_mode)), ('uid', info.st_uid == os.getuid()),
                ('mode', stat.S_IMODE(info.st_mode) == 0o600), ('nlink', info.st_nlink == 1),
                ('stat9', actual == original), ('flags', main.p._file_flags(info) == desc['original_flags'])):
            if not condition:
                failed.append('artifact_' + name)
                if name != 'stat9' and name not in fields: fields.append(name)
        role = 'receipt' if desc['name'] == main.MAIN_RECEIPT else 'projection'
        require(bool(failed), 'snapshot'); return _projection(site, failed, {role: fields})
    if site == 'projection_binding':
        item = local['self']; require(type(item) is main._Loaded and main._exact(local['anchor'], anchor), 'snapshot')
        attrs = object.__getattribute__(item, '__dict__'); require(type(attrs) is dict, 'snapshot')
        root_file, receipt = attrs['root_file'], attrs['receipt']
        require(type(root_file) is main._HeldArtifact and type(receipt) is dict and type(receipt['root_projection']) is dict, 'snapshot')
        raw = object.__getattribute__(root_file, '__dict__')['raw']; require(type(raw) is bytes, 'snapshot')
        failed, fields = [], []
        if main.hash_bytes(raw) != anchor['projection_sha256']: failed.append('projection_body_digest'); fields.append('sha256')
        if main.hash_payload(list(_nine(receipt['root_projection']['native_full9']))) != anchor['projection_native_full9_sha256']:
            failed.append('projection_descriptor_stat9_digest'); fields.append('native_full9')
        require(bool(failed), 'snapshot'); return _projection(site, failed, {'projection_descriptor': fields})
    if site == 'inventory_binding':
        body, reader = local['body'], local['reader']
        require(type(body) is dict and type(body['inventory']) is dict and type(reader) is main.p._OriginalRead, 'snapshot')
        marker = object.__getattribute__(reader, '__dict__')['marker']; require(type(marker) is dict, 'snapshot')
        pairs = (('sha256', 'inventory_sha256'), ('native_full9', 'inventory_original_stamp'),
            ('original_flags', 'inventory_original_flags'), ('bytes', 'inventory_bytes'))
        fields = [a for a, b in pairs if not main._exact(body['inventory'][a], marker[b])]
        require(bool(fields), 'snapshot'); return _projection(site, ('inventory_descriptor_consistency',), {'inventory': fields})
    if site == 'config_binding':
        require(type(local['body']) is dict and type(local['inputs']) is main.p._Inputs, 'snapshot')
        return _projection(site, ('config_identity7_digest',), {'config': ['config_identity7_sha256']})
    return _projection()


def _fixed(error, main, helper=None):
    args = BaseException.args.__get__(error)
    if type(error) is DiagnosticRefusal:
        codes = {'registration', 'clock', 'deadline', 'carrier_or_code', 'Git', 'execution', 'baseline',
            'site_registration', 'snapshot', 'spent', 'root', 'arguments', 'code', 'denied'}
        return {'category': 'local_contract_refusal', 'contract_code': args[0] if len(args) == 1 and type(args[0]) is str and args[0] in codes else None}
    if helper is not None and type(error) is helper.PreflightRefusal:
        return helper._failure(error, {'stage': 'Main_only'})['fixed_diagnostic']
    if main is not None:
        try: return main.failure_summary(error)
        except BaseException:
            code = 'main_original' if type(error) is main.NativeMainReceiptRefusal and args == ('REFUSED: main_original',) else None
            return {'category': 'local_contract_refusal' if code else 'unknown_local_error', 'contract_code': code}
    return {'category': 'unknown_local_error', 'contract_code': None}


def inspect_registered(head, remote):
    global _CLOCK, _USED
    require(not _USED, 'spent'); _USED = True; clock = _CLOCK = _Clock()
    holds, helper, main, graph, primary, observation, post_failed = [], None, None, None, None, None, False
    result = {'schema': SCHEMA, 'protocol_sha256': PROTOCOL_SHA256, 'authority': authority(),
        'head': None, 'remote': None, 'code_mapping_sha256': None, 'retained_baseline_sha256': None}
    counters, first_rule, named_code = {}, lambda: None, {}
    try:
        registered(); require(ROOT.resolve() == ROOT and Path.cwd().resolve() == ROOT, 'root')
        require(len(head) == len(remote) == 40 and all(c in '0123456789abcdef' for c in head + remote), 'arguments')
        require(_git(['rev-parse', '--show-toplevel'], clock) == (str(ROOT) + '\n').encode(), 'root')
        for name in (DRIVER, HELPER):
            item = _Hold(ROOT / name, clock); holds.append(item)
            require(item.raw == _git(['show', head + ':' + name], clock), 'code')
        _verify_execution(holds[0].raw)
        helper = ModuleType('_si_Main_custody_primitives'); exec(compile(holds[1].raw, str(ROOT / HELPER), 'exec'), vars(helper))
        helper.registered(); helper._guard(head, remote, clock)
        result.update(head=head, remote=remote)
        with helper._driver_context(head, clock) as mapping:
            result['code_mapping_sha256'] = digest(canonical({**mapping, DRIVER: digest(holds[0].raw)}))
            counters, unused_denied, first_rule = helper._install_denials(frozenset((head, remote, helper.ANCHOR_HEAD)), head)
            bodies = {name: helper._git(['show', head + ':' + name], clock) for name in helper.CODE_FILES}
            require(set(bodies) == set(mapping) and all(digest(raw) == mapping[name] for name, raw in bodies.items()), 'code')
            graph = helper._Graph(bodies); sys.meta_path.insert(0, graph)
            main = __import__('scripts.short_interest_native_main_receipt', fromlist=['_unused'])
            anchor = json.loads(helper._git(['show', head + ':' + helper.ANCHOR_PATH], clock))
            item = _Hold(CARRIER, clock, private=True, expected_size=BASELINE_BYTES); holds.append(item); baseline = _baseline(item.raw, anchor, main)
            result['retained_baseline_sha256'] = BASELINE_SHA
            try:
                with main.load_registered(head, remote) as receipt: observation = digest(canonical(receipt.public_summary()))
            except BaseException as error:
                primary = error; result['failure'] = _fixed(error, main, helper)
                result['projection'] = project_failure(error, main, bodies[MAIN], baseline)
            helper._guard(head, remote, clock)
            for item in holds: item.audit()
            named_code = {name: _stamp((ROOT / name).lstat()) for name in helper.CODE_FILES}
            require(not any(counters.values()) and first_rule() is None, 'denied')
    except BaseException as error:
        if primary is None:
            primary = error
            result['failure'] = _fixed(error, main, helper)
            result['projection'] = _projection()
        else: post_failed = True; result['postcheck_failure'] = _fixed(error, main, helper)
    finally:
        for item in reversed(holds):
            try: item.close(); item.after_close()
            except BaseException as error:
                post_failed = True; result['postcheck_failure'] = _fixed(error, main, helper)
        if graph is not None and graph in sys.meta_path: sys.meta_path.remove(graph)
    try:
        if helper is not None:
            helper._guard(head, remote, clock)  # After helper93/runtime/self/carrier contexts close.
            for name, original in named_code.items(): require(_stamp((ROOT / name).lstat()) == original, 'code')
        for item in holds: item.after_close()
    except BaseException as error:
        post_failed = True; result['postcheck_failure'] = _fixed(error, main, helper)
    try: clock.check()
    except BaseException as error:
        post_failed = True; result['postcheck_failure'] = _fixed(error, main, helper)
    post_failed = post_failed or _CLEANUP_FAILED
    result.update(status='diagnostic_refused' if primary is not None or post_failed else 'diagnostic_contexts_closed_requires_actual_exit0',
        postcheck_failed=post_failed, first_denied_rule=first_rule(), seam_attempts=counters)
    if observation is not None: result['held_Main_report_sha256'] = observation
    return result
def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__); parser.add_argument('head'); parser.add_argument('remote'); args = parser.parse_args(argv)
    value = None
    try:
        value = inspect_registered(args.head, args.remote); raw = canonical(value); require(_CLOCK is not None, 'clock'); _CLOCK.check()
        sys.stdout.write(raw.decode() + '\n'); sys.stdout.flush(); _CLOCK.check()
        return 0 if value['status'] == 'diagnostic_contexts_closed_requires_actual_exit0' else 2
    except BaseException:
        result = dict(value) if type(value) is dict else {'schema': SCHEMA, 'authority': authority()}
        result.update(status='diagnostic_incomplete', postcheck_failed=True)
        print(canonical(result).decode(), flush=True); return 2
if __name__ == '__main__': raise SystemExit(main())
