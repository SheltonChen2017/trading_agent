"""Offline decoding of the refusal notice a failed job carries in its error."""
import copy
import html
import json
from pathlib import Path

import pytest

from research.target_price_revisions_qc import mark_refusal_notice as m

PROJECT, JOB = 123, 'a'*32
STALE = {'observed_equals_expected': False, 'expected_date_equals_algorithm': True,
    'observed_date_equals_session': False, 'observed_relation': 'before'}


def pointer(**changes):
    value = {'schema': 'tpr-cmp28-mark-refusal-pointer-v2', 'status': 'verified',
        'key': f'tpr-cmp28/evidence/study/operation/{"c"*64}/attempt-2/{PROJECT}/{JOB}/mark-refusal.json',
        'bytes': 1379, 'expected_sha256': 'b'*64, 'verified_sha256': 'b'*64,
        'readback_verified': True, 'data_type': 'trade_bar', 'predicates': dict(STALE),
        'reason_code': m.WRONG_DAY, 'valuation_verification_mode': m.mark_read.V2_MODE}
    value.update(copy.deepcopy(changes))
    return value


def error(value, *, escaped=True, repeat=1):
    notice = 'CMP28_MARK_REFUSAL ' + json.dumps(value, sort_keys=True, separators=(',', ':'))
    text = '2023-09-26 16:01:00 Runtime Error: ' + ' '.join([notice]*repeat) + '\n  at _reject_mark'
    return html.escape(text) if escaped else text


def read(text, *, project=PROJECT, job=JOB):
    return m.read_notice(text, expected_project_id=project, expected_job_id=job)


@pytest.mark.parametrize('escaped', [True, False])
@pytest.mark.parametrize('repeat', [1, 2])
def test_stale_bar_is_identified_from_escaped_or_plain_error(escaped, repeat):
    out = read(error(pointer(), escaped=escaped, repeat=repeat))
    assert out['refusal_class'] == 'no_same_session_minute_bar'
    assert out['predicates'] == STALE and out['engine_clocks'] == ['2023-09-26 16:01:00']
    assert out['witness_verified'] is True and out['cause_established'] is False
    assert out['financial_metrics'] is None and out['strategy_accepted'] is False
    assert 'key' not in out and 'b'*64 not in json.dumps(out)


@pytest.mark.parametrize('changes', [
    {'predicates': {**STALE, 'observed_relation': 'after'}},
    {'predicates': {**STALE, 'observed_date_equals_session': True}},
    {'predicates': {**STALE, 'expected_date_equals_algorithm': False}},
    {'reason_code': 'daily_price_or_volume_mismatch'}])
def test_only_the_complete_stale_pattern_gets_the_stale_label(changes):
    assert read(error(pointer(**changes)))['refusal_class'] == 'other_refusal'


def test_unverified_witness_is_reported_as_unverified():
    assert read(error(pointer(status='publication_failed', readback_verified=False, verified_sha256=None)))['witness_verified'] is False


@pytest.mark.parametrize('changes', [
    {'bytes': -1}, {'bytes': True}, {'bytes': 4097},
    {'verified_sha256': 'c'*64}, {'expected_sha256': 'invalid'},
    {'status': 'unknown'}, {'data_type': 'quote_bar'},
    {'status': 'readback_mismatch'}, {'readback_verified': False},
    {'predicates': {**STALE, 'observed_equals_expected': True}},
    {'key': f'foreign/{PROJECT}/{JOB}/mark-refusal.json'},
])
def test_inconsistent_witness_or_clock_metadata_refuses(changes):
    with pytest.raises(m.NoticeRefusal, match='^mark refusal notice refused$'):
        read(error(pointer(**changes)))


def test_failed_publication_has_no_verified_digest():
    out = read(error(pointer(status='readback_mismatch', readback_verified=False,
        verified_sha256=None)))
    assert out['witness_verified'] is False


def test_repeated_notice_requires_matching_exact_json_types():
    with pytest.raises(m.NoticeRefusal, match='^mark refusal notice refused$'):
        read(error(pointer()) + error(pointer(readback_verified=1)))


@pytest.mark.parametrize('changes', [
    {'predicates': {}}, {'predicates': {**STALE, 'observed_date_equals_session': None}},
    {'predicates': {**STALE, 'observed_relation': 'earlier'}}, {'reason_code': 'invented'},
    {'schema': 'tpr-cmp28-mark-refusal-pointer-v1'}, {'valuation_verification_mode': 'other'},
    {'key': None}, {'extra': 1}])
def test_incomplete_or_foreign_pointer_refuses_without_echo(changes):
    with pytest.raises(m.NoticeRefusal, match='^mark refusal notice refused$') as caught:
        read(error(pointer(**changes)))
    assert caught.value.__cause__ is None


@pytest.mark.parametrize('text', ['', 'Runtime Error', 'CMP28_MARK_REFUSAL ', 'CMP28_MARK_REFUSAL {', None,
    'CMP28_MARK_REFUSAL {"schema":1,"schema":1}', 'x'*(m.MAX_ERROR_CHARS+1),
    'CMP28_MARK_REFUSAL ' + '['*20000])
def test_absent_malformed_duplicate_or_oversized_text_refuses(text):
    with pytest.raises(m.NoticeRefusal):
        read(text)


def test_conflicting_notices_and_another_job_or_project_refuse():
    with pytest.raises(m.NoticeRefusal):
        read(error(pointer()) + error(pointer(reason_code='valuation_clock')))
    for change in ({'job': 'd'*32}, {'project': 124}, {'project': True}):
        with pytest.raises(m.NoticeRefusal):
            read(error(pointer()), **change)


def test_tag_and_schema_match_the_exact_producer():
    source = (Path(m.__file__).parent / 'comparison_20261028_algorithm.py').read_text()
    assert f'notice = "{m.TAG}" + json.dumps(' in source
    assert '"tpr-cmp28-mark-refusal-pointer-v2"' in source and f'"{m.WRONG_DAY}"' in source
