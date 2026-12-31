"""Order ledger (plan 4.5). Locked to synthetic prices until CAC-2."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import date

from . import spec


class OutcomeLocked(RuntimeError):
    """Raised for any price source that is not a synthetic tape."""


class FillStop(RuntimeError):
    """A fill rule is broken, or the account is exhausted (condition D4)."""


@dataclass(frozen=True)
class SyntheticTape:
    """Invented closes and volumes: ``{(contract, day): (close, volume)}``."""

    bars: dict[tuple[str, date], tuple[float, float]]

    def fill(self, contract: str, day: date) -> tuple[float, float]:
        close, volume = self.bars.get((contract, day), (math.nan, 0.0))
        if not math.isfinite(close):
            raise FillStop(f"no fill for {contract} on {day}")
        return close, volume


@dataclass(frozen=True)
class Target:
    root: str
    contract: str
    weight: float


@dataclass(frozen=True)
class Leg:
    day: date
    contract: str
    units: float
    price: float
    cost: float
    volume: float


@dataclass
class Result:
    returns: list[float]
    legs: list[Leg] = field(default_factory=list)


def leg_cost(root: str, day: date, units: float, price: float, volume: float, multiple: float = 1.0) -> float:
    size = abs(price)
    per_unit = max(spec.tick(root, day) + spec.BASIS_POINT * size, spec.MIN_COST * size)
    if not volume > 0:
        per_unit *= spec.NO_VOLUME_MULTIPLE
    elif volume < spec.THIN_LOTS:
        per_unit *= spec.THIN_MULTIPLE
    return abs(units) * per_unit * multiple


def run_ledger(
    schedule: list[tuple[date, list[Target]]],
    final_exit: date,
    tape: SyntheticTape,
    cost_multiple: float = 1.0,
) -> Result:
    """Simulate the schedule and return one net return per decision.

    ``schedule`` is ``[(trade day, targets)]``. The outcome lock is an exact type
    check, so a subclass or look-alike wrapping real prices is refused too.
    """
    if type(tape) is not SyntheticTape:
        raise OutcomeLocked("the ledger accepts synthetic prices only until CAC-2 is authorized")
    account = 1.0
    held: dict[str, tuple[str, float, float]] = {}  # contract: root, units, last price
    opening: list[float] = []
    result = Result([])

    def mark(day: date) -> dict[str, tuple[float, float]]:
        nonlocal account
        fills = {}
        for contract, (_, units, last) in held.items():
            fills[contract] = tape.fill(contract, day)
            account += units * (fills[contract][0] - last)
        if not math.isfinite(account) or account <= 0:
            raise FillStop(f"account exhausted on {day}")
        return fills

    def trade(day: date, goal: dict[str, tuple[str, float]], fills) -> None:
        nonlocal account, held
        for contract in sorted(set(held) | set(goal)):
            root = held[contract][0] if contract in held else goal[contract][0]
            units = goal.get(contract, (root, 0.0))[1] - (held[contract][1] if contract in held else 0.0)
            if units != 0:
                price, volume = fills[contract]
                cost = leg_cost(root, day, units, price, volume, cost_multiple)
                account -= cost
                result.legs.append(Leg(day, contract, units, price, cost, volume))
        held = {c: (root, units, fills[c][0]) for c, (root, units) in goal.items()}

    for day, targets in schedule:
        fills = mark(day)
        opening.append(account)
        goal = {}
        for target in targets:
            if target.weight == 0:
                continue
            if target.contract in goal:
                raise ValueError(f"two targets for {target.contract}")
            fills.setdefault(target.contract, None)
            if fills[target.contract] is None:
                fills[target.contract] = tape.fill(target.contract, day)
            price = fills[target.contract][0]
            if price <= 0:
                raise FillStop(f"cannot size {target.contract} at {price}")
            goal[target.contract] = (target.root, target.weight * account / price)
        trade(day, goal, fills)
        if account <= 0:
            raise FillStop(f"account exhausted on {day}")
    fills = mark(final_exit)
    trade(final_exit, {}, fills)
    unfilled = sum(not leg.volume > 0 for leg in result.legs)
    if unfilled > spec.NO_VOLUME_MAX_SHARE * len(result.legs):
        raise FillStop(f"{unfilled} of {len(result.legs)} legs had no volume")
    opening.append(account)
    result.returns = [b / a - 1 for a, b in zip(opening, opening[1:])]
    return result
