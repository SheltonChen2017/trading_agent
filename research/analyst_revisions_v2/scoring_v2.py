"""Outcome-free successor for effective breadth and clustered evidence."""
from __future__ import annotations

from collections import defaultdict
from decimal import Decimal
from typing import Iterable

from .formulas import (
    NUMERICAL_ZERO,
    EvidenceBreadth,
    FormulaError,
    IndependentContribution,
    _decimal,
    _stable_decimal_sum,
    analyst_decimal_context,
)

BREADTH_VERSION = "arv2-inverse-herfindahl-v2"


def effective_contributors(contributions: Iterable[object]) -> Decimal:
    """Evaluate inverse Herfindahl breadth using the existing precision policy."""
    with analyst_decimal_context():
        absolute = [
            abs(_decimal(value, f"contributions[{index}]"))
            for index, value in enumerate(contributions)
        ]
        total = _stable_decimal_sum(absolute)
        if total <= NUMERICAL_ZERO:
            return Decimal(0)
        positive = [value for value in absolute if value > 0]
        sum_squares = _stable_decimal_sum(value * value for value in positive)
        if not sum_squares.is_finite() or sum_squares <= 0:
            raise FormulaError("positive contribution mass produced no probability mass")
        result = (total * total) / sum_squares
        if not result.is_finite() or result <= 0:
            raise FormulaError("effective contributor result is not finite and positive")
        # For positive masses, the sum of squares is at most the square of
        # their sum, and Cauchy–Schwarz gives the opposite bound after
        # multiplying by the number of masses. Those exact inequalities
        # cannot be tested by comparing independently rounded intermediates.
        return max(Decimal(1), min(Decimal(len(positive)), result))


def independent_evidence_breadth(rows: Iterable[IndependentContribution]) -> EvidenceBreadth:
    """Retain the same per-institution and per-catalyst grouping as the v1 scorer."""
    with analyst_decimal_context():
        by_institution: dict[str, list[Decimal]] = defaultdict(list)
        by_catalyst: dict[str, list[Decimal]] = defaultdict(list)
        raw_event_count = 0
        for row in rows:
            if not isinstance(row, IndependentContribution):
                raise FormulaError("rows must contain IndependentContribution records")
            value = _decimal(row.value, "value")
            by_institution[row.institution_id].append(value)
            by_catalyst[row.common_event_id].append(value)
            raw_event_count += 1
        institution_n = effective_contributors(
            _stable_decimal_sum(by_institution[key]) for key in sorted(by_institution)
        )
        catalyst_n = effective_contributors(
            _stable_decimal_sum(by_catalyst[key]) for key in sorted(by_catalyst)
        )
        return EvidenceBreadth(
            institution_effective_n=institution_n,
            catalyst_effective_n=catalyst_n,
            independent_effective_n=min(institution_n, catalyst_n),
            raw_event_count=raw_event_count,
        )
