"""Reconcile an already supplied chunked cache diagnostic, without native effects."""

from . import native_cache_delivery_chunked_probe_20261107 as chunked


class DeliveryAuditRefusal(ValueError):
    """The bounded report did not establish complete, consistent counts."""


def _refuse():
    raise DeliveryAuditRefusal("complete cache delivery evidence refused") from None


def _count(value, limit, *, minimum=0):
    if type(value) is not int or not minimum <= value <= limit:
        _refuse()
    return value


_ROLES = ("control", "target")
_DAY_MICROSECONDS = 86_400_000_000
_CLOSE_MICROSECONDS = 57_600_000_000  # Every fixed session closes at 16:00 New York.
_CHECK_MICROSECONDS = 57_660_000_000  # The cache check, and so the "before" bucket, ends at 16:01.
# A conditional bound only. With one callback per minute from 04:00 through
# 16:01 inclusive there are 330 minutes before the open and two slots at or
# after the close outside the regular 09:30–16:00 interval.
_MAX_NONREGULAR_MINUTES, _REGULAR_MINUTES = 332, 390
_BEFORE_CALLBACK_ASSUMPTION = "at most one callback per minute between 04:00 and 16:01 New York, inclusive"
_CELL_PREDICATES = (
    "configuration_verified", "cache_present", "typed_trade_bar", "exact_sid",
    "non_fill_forward", "minute_period", "same_session", "end_not_future",
    "end_equals_close", "cache_reference_unchanged", "configuration_unchanged",
    "cache_values_unchanged", "native_close_unchanged",
    "registered_security_unchanged", "slice_reference_unchanged", "freshness_canary",
)
_TYPED_BAR_PREDICATES = (
    "exact_sid", "non_fill_forward", "minute_period", "same_session",
    "end_not_future", "end_equals_close", "native_close_unchanged",
)
_CACHE_OFFSETS = ("now_minus_end_microseconds", "close_minus_end_microseconds")
_QUANTITY_TYPES = frozenset((
    "python_float", "python_int", "python_decimal", "python_fraction", "system_decimal", "unknown",
))
_REQUIRED_TRUE = (
    "input_canary_only", "non_order_diagnostic_exception", "bootstrap_attempted",
    "registration_before_open", "parent_hash_verified", "parent_schema_verified",
    "parent_sid_hash_verified", "terminal_custody_passed", "delivery_complete",
)
_REQUIRED_FALSE = (
    "initialize_private_effects", "on_data_entry_cap_reached", "on_data_disabled_skip_cap_reached",
)
_ZERO_COUNTERS = (
    "on_data_disabled_skips", "direct_order_calls", "history_calls",
    "direct_provider_calls", "cache_updates", "subscription_removals", "resource_cap_changes",
)


def _pair(values):
    if type(values) is not list or len(values) != 2:
        _refuse()
    return values


def _role_events(values, callbacks):
    if type(values) is not list or len(values) != 4:
        _refuse()
    counts = [_count(value, bound) for value, bound in zip(values[:2], callbacks)]
    endpoints = values[2:]
    for count, endpoint in zip(counts, endpoints):
        if count:
            _count(endpoint, _DAY_MICROSECONDS - 1)
        elif endpoint is not None:
            _refuse()
    if all(counts) and endpoints[0] > endpoints[1]:
        _refuse()
    return counts, endpoints


def _require_agreement(cell, role, events, endpoints):
    """The cache snapshot and the delivery counters observed the same day."""
    if endpoints[0] is not None and endpoints[0] > _CHECK_MICROSECONDS:
        _refuse()
    if not cell["typed_trade_bar"]:
        return
    cache_end = _CLOSE_MICROSECONDS - cell["close_minus_end_microseconds"]
    same_day = 0 <= cache_end < _DAY_MICROSECONDS
    if cell["same_session"] != same_day:
        _refuse()
    if role == "target":
        # A same-day cached bar must be one that was delivered; its callback can
        # follow the check. An earlier day's bar means none arrived before it.
        if same_day and cache_end not in endpoints or cache_end < 0 and events[0]:
            _refuse()


def _cache_canary(cell, role):
    if (type(cell) is not dict
            or set(cell) != {*_CELL_PREDICATES, *_CACHE_OFFSETS, "status", "quantity_type"}
            or cell["status"] != "bounded_cache_observation"
            or cell["configuration_verified"] is not True
            or type(cell["quantity_type"]) is not str
            or cell["quantity_type"] not in _QUANTITY_TYPES
            or any(type(cell[key]) is not bool for key in _CELL_PREDICATES)):
        _refuse()
    now_offset, close_offset = (cell[key] for key in _CACHE_OFFSETS)
    if cell["typed_trade_bar"]:
        if (not cell["cache_present"] or type(now_offset) is not int or type(close_offset) is not int
                or now_offset - close_offset != 60_000_000
                or cell["end_equals_close"] != (close_offset == 0)
                or cell["end_not_future"] != (now_offset >= 0)):
            _refuse()
    elif (any(offset is not None for offset in (now_offset, close_offset))
            or any(cell[key] for key in _TYPED_BAR_PREDICATES)):
        _refuse()
    fresh_endpoint = (cell["end_equals_close"] if role == "target" else
        now_offset is not None and 0 <= now_offset <= 60_000_000)
    required = (key for key in _CELL_PREDICATES if key not in ("end_equals_close", "freshness_canary"))
    # The native clock check is not independently observed here. A true
    # canary must be supported by the reported prerequisites, while a false
    # canary can reflect a clock check that failed even if those were true.
    if cell["freshness_canary"] and not (fresh_endpoint and all(cell[key] for key in required)):
        _refuse()
    return cell["freshness_canary"]


def audit_report(lines, *, expected_operation_id, expected_head, expected_job_id):
    """Return reconciled event counts and freshness metadata from supplied frames.

    This audit checks internal consistency and the fixed study scope. It does
    not establish where the frames came from or confer any financial admission.
    Zero target events are zero TradeBars at ``on_data``. The producer counted
    callbacks without measuring distinct regular-session minutes. The conditional
    lower bound applies only under the stated callback assumption. Quote bars
    were never counted. The order, History and provider counters are constants.
    """
    try:
        framed = chunked.reassemble_report(lines, expected_operation_id=expected_operation_id,
            expected_head=expected_head, expected_job_id=expected_job_id)
    except chunked.ParentCacheRefusal:
        _refuse()
    report = framed["report"]
    observations, delivery = report.get("sessions"), report.get("delivery")
    if (report.get("status") != "complete_cache_observations"
            or report.get("terminal_summary") != "complete_cache_observations"
            or report.get("close_summary") != "bounded_snapshot_recorded"
            or report.get("delivery_counts_status") != "measured_events_only"
            or any(report.get(key) is not True for key in _REQUIRED_TRUE)
            or any(report.get(key) is not False for key in _REQUIRED_FALSE)
            or any(key not in report or report[key] is not None for key in
                   ("first_failure_stage", "first_failure_code", "first_failure_category"))
            or type(observations) is not dict or set(observations) != set(chunked.SESSIONS)
            or type(delivery) is not dict or set(delivery) != set(chunked.SESSIONS)):
        _refuse()
    for key in _ZERO_COUNTERS:
        _count(report.get(key), 0)
    for key, expected in (("parent_contains_calls", 1), ("parent_read_calls", 1),
                          ("object_store_calls", 2), ("close_checks", len(chunked.SESSIONS))):
        _count(report.get(key), expected, minimum=expected)
    slices = _count(report.get("delivered_slices"), 6000)
    bars = _count(report.get("delivered_bar_rows"), 12000)
    entries = _count(report.get("on_data_entries"), chunked.prior.ON_DATA_ENTRY_MAX)
    preopen_empty = _count(report.get("preopen_empty_slices"), 400)
    canaries = _count(report.get("target_close_canary_days"), len(chunked.SESSIONS))
    result_sessions = {}
    counted_slices = counted_bars = counted_canaries = 0
    for day in chunked.SESSIONS:
        day_delivery, day_cache = delivery[day], observations[day]
        if (type(day_delivery) is not dict or set(day_delivery) != {*_ROLES, "callbacks"}
                or type(day_cache) is not dict or set(day_cache) != set(_ROLES)):
            _refuse()
        callbacks = [_count(value, 6000, minimum=1) for value in _pair(day_delivery["callbacks"])]
        counted_slices += sum(callbacks)
        compatible = callbacks[0] <= _MAX_NONREGULAR_MINUTES + _REGULAR_MINUTES
        conditional_bound = max(0, callbacks[0] - _MAX_NONREGULAR_MINUTES) if compatible else None
        result_day = {"callbacks": callbacks,
            "conditional_regular_session_callbacks_lower_bound": conditional_bound}
        for role in _ROLES:
            events, endpoints = _role_events(day_delivery[role], callbacks)
            if day == chunked.SESSIONS[0] and role == "control" and not events[0]:
                _refuse()  # The successful bootstrap itself delivers a control bar.
            fresh = _cache_canary(day_cache[role], role)
            _require_agreement(day_cache[role], role, events, endpoints)
            counted_bars += sum(events)
            if role == "target":
                counted_canaries += fresh
            result_day.update({f"{role}_events": events, f"{role}_last_end_microseconds": endpoints,
                f"{role}_close_canary": fresh})
        result_sessions[day] = result_day
    if (counted_slices != slices or counted_bars != bars or entries != slices + preopen_empty
            or counted_canaries != canaries):
        _refuse()
    return {"schema": "tpr-cache-delivery-audit-v2", "operation_id": expected_operation_id,
        "root_head": expected_head, "actual_job_id": expected_job_id,
        "whole_report_bytes": framed["whole_report_bytes"],
        "whole_report_sha256": framed["whole_report_sha256"],
        "sessions": result_sessions, "delivered_slices": slices, "delivered_bar_rows": bars,
        "target_close_canary_days": canaries, "delivery_counts_reconciled": True,
        "financial_metrics": None, "provider_wide_absence_proven": False,
        "quote_bar_absence_proven": False, "regular_session_callback_coverage_measured": False,
        "conditional_regular_session_callback_assumption": _BEFORE_CALLBACK_ASSUMPTION,
        **{flag: False for flag in chunked.ACCEPTANCE_FLAGS}}
