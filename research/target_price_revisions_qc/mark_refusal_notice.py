"""Read the closing-price refusal that a failed job already carries in its error.

QuantConnect returns the job error HTML-escaped, so a plain search for the
notice's JSON fields finds nothing. This offline reader decodes the bounded
pointer and says what its clock predicates establish. It returns no security,
key, hash or price, reads no file and grants no result or admission.
"""
import html
import json
import re

from . import comparison_20261028_mark_read as mark_read

TAG = 'CMP28_MARK_REFUSAL '
MAX_ERROR_CHARS = 65536
WRONG_DAY = 'minute_or_native_close_wrong_day_or_future'
STALE = 'no_same_session_minute_bar'
OTHER = 'other_refusal'


class NoticeRefusal(ValueError):
    """Fixed body-free refusal; the supplied error text is never repeated."""


def _fail():
    raise NoticeRefusal('mark refusal notice refused') from None


def _pairs(items):
    result = {}
    for key, value in items:
        if key in result:
            _fail()
        result[key] = value
    return result


def read_notice(error_text, *, expected_project_id, expected_job_id):
    """Decode the one refusal of exactly this job from its supplied error text.

    ``no_same_session_minute_bar`` means the held security's latest real minute
    bar ended before the refused session's date. It does not say why.
    """
    if (type(error_text) is not str or not 0 < len(error_text) <= MAX_ERROR_CHARS
            or type(expected_project_id) is not int or expected_project_id <= 0
            or type(expected_job_id) is not str or re.fullmatch('[0-9a-f]{32}', expected_job_id) is None):
        _fail()
    text = html.unescape(error_text)
    decoder, pointers, offset = json.JSONDecoder(object_pairs_hook=_pairs), [], text.find(TAG)
    try:
        while offset >= 0:
            pointer, offset = decoder.raw_decode(text, offset + len(TAG))
            pointers.append(pointer)
            offset = text.find(TAG, offset)
        if not pointers or any(pointer != pointers[0] for pointer in pointers):
            _fail()
        pointer = pointers[0]
        mark_read._closed(pointer, mark_read.V2_POINTER_KEYS)
        predicates = mark_read._predicates(pointer['predicates'])
        if (pointer['schema'] != 'tpr-cmp28-mark-refusal-pointer-v2'
                or pointer['reason_code'] not in mark_read.V2_REASONS
                or pointer['valuation_verification_mode'] != mark_read.V2_MODE
                or type(pointer['key']) is not str
                or not pointer['key'].endswith(f'/{expected_project_id}/{expected_job_id}/mark-refusal.json')):
            _fail()
    except (ValueError, TypeError, RecursionError):
        _fail()
    stale = (pointer['reason_code'] == WRONG_DAY and predicates['expected_date_equals_algorithm']
        and not predicates['observed_date_equals_session'] and predicates['observed_relation'] == 'before')
    return {'schema': 'tpr-mark-refusal-notice-v1', 'project_id': expected_project_id,
        'job_id': expected_job_id, 'reason_code': pointer['reason_code'], 'predicates': predicates,
        'refusal_class': STALE if stale else OTHER,
        'engine_clocks': sorted(set(re.findall(r'\b20\d\d-\d\d-\d\d 16:01:00\b', text))),
        'witness_verified': pointer['status'] == 'verified' and pointer['readback_verified'] is True,
        'cause_established': False, 'financial_metrics': None, 'strategy_accepted': False}
