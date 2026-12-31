"""Prospective checks for the frozen R343 old-six result contract.

This entry point performs only supplied-statistic consistency checks. It does
not establish current QC identity or confer permission to use a one-use caller.
The original R348 parser and the spent protocol continue to use their own schema.
"""

from collections import Counter
from datetime import date
from decimal import Context, Decimal, localcontext
import json
import re

from scripts import arv2_r348_legacy_result as legacy


SCHEMA = "arv2-r348-legacy-six-result-validation-v2"
# The evaluation slice of the public, pinned 3466-session R343 axis. The
# caller's physical DATA guard independently authenticates the entire axis.
EVALUATION_SESSIONS_SHA256 = "b04e77679a95edb22e6c33a4e7548009f1956d49bad29f1bcb5505c0fe599919"
YEAR_TO_DATE_PERIOD_ID = "year_2026_to_date"
_SHARED_METRICS = (
    "first_observation_session", "last_observation_session", "cumulative_return",
    "maximum_drawdown", "annualized_volatility", "zero_rate_sharpe",
)
_FIXED_POINT = re.compile(r"[0-9]+(?:\.[0-9]+)?", re.ASCII)
Refused = legacy.Refused


def _validate_fee_rate(execution):
    amounts = (
        execution["modeled_fee_amount"],
        execution["actual_engine_fee_amount"],
        execution["total_filled_notional"],
    )
    # The producer emits nonnegative, fixed-point amount strings. Refuse
    # scientific notation as well as unbounded exponents before arithmetic.
    legacy.require(all(
        type(text) is str and len(text) <= 256 and _FIXED_POINT.fullmatch(text)
        for text in amounts
    ), "fees")
    modeled, actual, notional = map(Decimal, amounts)
    with localcontext(Context(prec=272)):
        expected = notional * Decimal("0.001")
        # Each lifecycle uses Decimal80, then the producer independently sums
        # positive notional and fees over up to 302 lifecycles at default
        # Decimal28. The aggregate may differ by a few last-place digits.
        allowance = expected * Decimal("1e-24")
        legacy.require(modeled == actual and abs(modeled - expected) <= allowance
                       and (notional > 0) == (execution["filled_order_count_sum"] > 0),
                       "fees")


def _validate_aggregate_consistency(aggregate):
    execution = aggregate["execution"]
    mean_error = Decimal(execution["mean_target_weight_l1_error"])
    max_error = Decimal(execution["maximum_target_weight_l1_error"])
    mean_gross = Decimal(aggregate["mean_gross_exposure"])
    max_gross = Decimal(aggregate["maximum_gross_exposure"])
    legacy.require(mean_error <= max_error and 0 <= mean_gross <= max_gross, "aggregate")

    fallback_counts = Counter()
    for row in aggregate["sleeve_diagnostics"]["rows"]:
        decisions, covered, uncovered = row[2:5]
        legacy.require(covered + uncovered == decisions and 0 <= Decimal(row[8]) <= decisions
                       and Decimal(row[9]) >= 0
                       and sum(row[11].values()) == decisions
                       and all(count <= decisions for count in row[10].values()), "aggregate")
        fallback_counts.update(row[11])
    legacy.require(dict(fallback_counts) == aggregate["fallback_counts"], "aggregate")


def _validate_years(diagnostics, periods, sessions):
    by_year = {}
    decision_counts = Counter()
    prior_week = None
    for session in sessions:
        by_year.setdefault(session[:4], []).append(session)
        week = date.fromisoformat(session).isocalendar()[:2]
        if week != prior_week:
            decision_counts[session[:4]] += 1
            prior_week = week

    prior_close = None
    for (year, year_sessions), row in zip(by_year.items(), diagnostics["annual_account_rows"], strict=True):
        legacy.require(row[:5] == [
            year, len(year_sessions), prior_close is not None,
            prior_close if prior_close is not None else year_sessions[0], year_sessions[-1],
        ], "diagnostics")
        prior_close = year_sessions[-1]

    legacy.require(all(
        row[2] == decision_counts[row[0]] for row in diagnostics["year_universe_rows"]
    ), "diagnostics")
    if periods is not None:
        ytd = next(row["account"] for row in periods if row["period_id"] == YEAR_TO_DATE_PERIOD_ID)
        # These fields come from the same sequence of 2026 NAV observations
        # and the same preceding year-end close in both reports.
        last_annual = diagnostics["annual_account_rows"][-1]
        legacy.require(last_annual[3:] == [ytd[key] for key in _SHARED_METRICS], "diagnostics")


def validate_statistics(statistics, *, candidate_record, evaluation_sessions):
    """Apply the original checks and validate additional producer identities."""
    legacy.require(type(statistics) is dict, "statistics")
    supplied = dict(statistics)
    legacy.require(type(evaluation_sessions) is tuple and len(evaluation_sessions) == 1451
                   and all(type(day) is str and len(day) == 10 for day in evaluation_sessions)
                   and legacy.pin(legacy.canonical(evaluation_sessions))["sha256"]
                   == EVALUATION_SESSIONS_SHA256, "axis")
    result = legacy.validate_statistics(
        supplied, candidate_record=candidate_record, evaluation_sessions=evaluation_sessions,
    )
    aggregate = json.loads(supplied[legacy.STATISTIC_NAMES[1]])
    _validate_aggregate_consistency(aggregate)
    if result["accepted"]:
        _validate_fee_rate(aggregate["execution"])
    diagnostics = json.loads(supplied[legacy.STATISTIC_NAMES[2]])
    _validate_years(diagnostics, result["periods"], evaluation_sessions)
    amended = {
        **result,
        "schema": SCHEMA,
        "validation": "supplied_statistic_consistency_with_fee_and_calendar_reconciliation",
    }
    legacy.require(len(legacy.canonical(amended)) <= 16 * 1024, "bound")
    return amended
