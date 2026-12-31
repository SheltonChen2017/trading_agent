"""Contract picks, carry, signals and weights (plan 4.1 to 4.4 and 5).

Everything here uses data known at the decision. Later prices enter only as
trailing returns of a later decision's volatility window.
"""

from __future__ import annotations

import math
from bisect import bisect_left
from dataclasses import dataclass
from datetime import date

import numpy as np
import pandas as pd

from . import spec
from .dates import Decision, Sessions, dates_allow, month_index


@dataclass(frozen=True)
class Pick:
    held: int | None = None
    far: int | None = None
    price_day: date | None = None
    carry: float = math.nan
    volume: float = 0.0


def contract_name(root: str, month: int) -> str:
    return f"{root}{spec.MONTH_CODES[month % 12]}{month // 12 % 100:02d}"


def _valid(price: float) -> bool:
    return math.isfinite(price) and price > 0


class Market:
    """One root's eligible contracts, aligned to the NYSE sessions."""

    def __init__(self, root: str, contracts: dict[int, pd.DataFrame], calendar: Sessions) -> None:
        self.root, self.calendar = root, calendar
        months = spec.ELIGIBLE_MONTHS[root]
        start = spec.LISTED_FROM.get(root)
        self.contracts = {}
        for month in sorted(contracts):
            if spec.MONTH_CODES[month % 12] in months:
                frame = contracts[month]
                if start is not None:
                    frame = frame[[d >= start for d in frame.index]]
                if len(frame):
                    self.contracts[month] = frame
        self._days = {m: list(f.index) for m, f in self.contracts.items()}
        self._close = {m: dict(zip(f.index, f["close"].astype(float))) for m, f in self.contracts.items()}

    def close(self, month: int, day: date) -> float:
        price = self._close[month].get(day, math.nan)
        return price if _valid(price) else math.nan

    def activity(self, month: int, day: date, oldest: date) -> tuple[float, float]:
        """Volume and open interest of the last bar in [oldest, day)."""
        days = self._days[month]
        i = bisect_left(days, day) - 1
        if i < 0 or days[i] < oldest:
            return 0.0, 0.0
        row = self.contracts[month].iloc[i]
        volume, interest = float(row["volume"]), float(row["interest"])
        return (volume if math.isfinite(volume) else 0.0), (interest if math.isfinite(interest) else 0.0)


def pick(market: Market, decision: Decision, sessions: Sessions) -> Pick:
    """Held and far contract for one market at one decision."""
    if decision.day < market.calendar.days[0]:
        return Pick()  # the root had not started trading
    day, previous = decision.day, sessions.before(decision.day, 1)
    oldest = sessions.before(decision.day, 2)
    start = month_index(decision.next_day.year, decision.next_day.month) + 1
    # Calendar months, not files: an absent contract is never skipped over.
    listed = [
        m for m in range(start, start + 60)
        if spec.MONTH_CODES[m % 12] in spec.ELIGIBLE_MONTHS[market.root]
    ]
    held = next(
        m for m in listed
        if dates_allow(market.root, m, market.calendar, decision.next_day, decision.exit)
    )
    if held not in market.contracts:
        return Pick()
    volume, interest = market.activity(held, day, oldest)
    if not (volume > 0 and interest > 0):
        return Pick()
    if math.isnan(market.close(held, day)) and math.isnan(market.close(held, previous)):
        return Pick()
    after = [m for m in listed if held < m <= held + spec.FAR_MAX_MONTHS][: spec.FAR_CANDIDATES]
    commodity = spec.CLASS_OF[market.root] == "commodity"
    for price_day in (day, previous):
        near_price = market.close(held, price_day)
        if math.isnan(near_price):
            continue
        for far in after:
            if far not in market.contracts or math.isnan(market.close(far, price_day)):
                continue
            if commodity and not market.activity(far, day, oldest)[1] > 0:
                continue
            carry = math.log(near_price / market.close(far, price_day)) * 12 / (far - held)
            return Pick(held, far, price_day, carry, volume)
    return Pick(held, volume=volume)


def history(market: Market, decisions: list[Decision], picks: list[Pick], sessions: Sessions):
    """Daily returns of the contract picked at the time, and a missing flag."""
    position = {d: i for i, d in enumerate(sessions.days)}
    returns = np.zeros(len(sessions.days))
    missing = np.ones(len(sessions.days), dtype=bool)
    for decision, choice in zip(decisions, picks):
        if choice.held is None:
            continue
        last = math.nan
        for day in reversed([d for d in market._days[choice.held] if d <= decision.trade]):
            last = market.close(choice.held, day)
            if not math.isnan(last):
                break
        for i in range(position[decision.trade] + 1, position[decision.exit] + 1):
            price = market.close(choice.held, sessions.days[i])
            if math.isnan(price):
                continue
            if not math.isnan(last):
                returns[i], missing[i] = price / last - 1, False
            last = price
    return returns, missing


@dataclass(frozen=True)
class Row:
    signal: float
    vol: float
    listed: bool
    eligible: bool


def market_rows(root: str, decisions, picks, returns, missing, sessions: Sessions) -> list[Row]:
    """Signal, volatility and eligibility at every decision."""
    position = {d: i for i, d in enumerate(sessions.days)}
    carry = np.array([p.carry for p in picks])
    volume = np.array([p.volume if p.held is not None else 0.0 for p in picks])
    rows = []
    for j, decision in enumerate(decisions):
        end = position[decision.day] + 1
        window = carry[max(0, j - spec.SIGNAL_MONTHS + 1): j + 1]
        known = window[~np.isnan(window)]
        signal = float(known.mean()) if len(known) >= spec.SIGNAL_MIN and not np.isnan(carry[j]) else math.nan
        vol = math.nan
        if end >= spec.VOL_SESSIONS:
            recent = slice(end - spec.VOL_SESSIONS, end)
            if (~missing[recent]).sum() >= spec.VOL_MIN:
                vol = float(returns[recent].std(ddof=1) * math.sqrt(252))
        listed = (
            j + 1 >= spec.SIGNAL_MONTHS
            and float(np.median(volume[j - spec.SIGNAL_MONTHS + 1: j + 1])) >= spec.LIST_MIN_VOLUME
        )
        enough = end >= spec.CLASS_SESSIONS and (~missing[end - spec.CLASS_SESSIONS: end]).sum() >= spec.CLASS_MIN
        if spec.CLASS_OF[root] == "bond":
            signal = signal / vol if vol >= spec.VOL_FLOOR else math.nan
        eligible = bool(listed and enough and math.isfinite(signal) and vol >= spec.VOL_FLOOR)
        rows.append(Row(signal, vol, listed, eligible))
    return rows


def class_weights(signals: np.ndarray, vols: np.ndarray, window: np.ndarray):
    """Scaled weights of one class before classes are combined.

    ``window`` is sessions by markets. Returns ``(weights, capped)``, or ``None``
    when the class is inactive.
    """
    n = len(signals)
    if n < spec.MIN_MARKETS or np.all(signals == signals[0]):
        return None
    score = pd.Series(signals).rank(method="average").to_numpy() - (n + 1) / 2
    raw = score / vols
    deviation = float((window @ raw).std(ddof=1) * math.sqrt(252))
    if not math.isfinite(deviation) or deviation <= 0:
        return None
    weights = raw * spec.CLASS_VOL / deviation
    gross = float(np.abs(weights).sum())
    if gross > spec.CLASS_GROSS_CAP:
        return weights * spec.CLASS_GROSS_CAP / gross, True
    return weights, False


def combine(by_class: dict[str, dict[str, float]], minimum: int = spec.MIN_CLASSES) -> dict[str, float]:
    """Equal weight across active classes, or nothing if too few are active."""
    if len(by_class) < minimum:
        return {}
    return {root: w / len(by_class) for weights in by_class.values() for root, w in weights.items()}


@dataclass
class Book:
    """Everything decided for the whole sample. Contains no outcome."""

    sessions: Sessions
    decisions: list[Decision]
    picks: dict[str, list[Pick]]
    rows: dict[str, list[Row]]
    scaled: list[dict[str, dict[str, float]]]  # per decision, per active class
    capped: list[set[str]]

    def weights(self, j: int) -> dict[str, float]:
        return combine(self.scaled[j])


def build_book(markets: dict[str, Market], sessions: Sessions, decisions: list[Decision]) -> Book:
    picks = {r: [pick(m, d, sessions) for d in decisions] for r, m in markets.items()}
    series = {r: history(m, decisions, picks[r], sessions) for r, m in markets.items()}
    rows = {r: market_rows(r, decisions, picks[r], *series[r], sessions) for r in markets}
    position = {d: i for i, d in enumerate(sessions.days)}
    scaled, capped = [], []
    for j, decision in enumerate(decisions):
        end = position[decision.day] + 1
        active, hit = {}, set()
        for name, roots in spec.CLASSES.items():
            chosen = [r for r in roots if r in rows and rows[r][j].eligible]
            if not chosen:
                continue
            result = class_weights(
                np.array([rows[r][j].signal for r in chosen]),
                np.array([rows[r][j].vol for r in chosen]),
                np.column_stack([series[r][0][end - spec.CLASS_SESSIONS: end] for r in chosen]),
            )
            if result is not None:
                active[name] = dict(zip(chosen, result[0].tolist()))
                if result[1]:
                    hit.add(name)
        scaled.append(active)
        capped.append(hit)
    return Book(sessions, decisions, picks, rows, scaled, capped)
