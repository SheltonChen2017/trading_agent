"""Decision clock and published contract-date rules (plan 4.1 and 4.2)."""

from __future__ import annotations

from bisect import bisect_left, bisect_right
from dataclasses import dataclass
from datetime import date, timedelta

from . import spec


def month_index(year: int, month: int) -> int:
    return year * 12 + month - 1


def first_day(index: int) -> date:
    return date(index // 12, index % 12 + 1, 1)


class Sessions:
    """An ordered set of trading days with business-day arithmetic."""

    def __init__(self, days) -> None:
        self.days = sorted(set(days))
        if not self.days:
            raise ValueError("a calendar needs at least one session")

    def __contains__(self, day: date) -> bool:
        i = bisect_left(self.days, day)
        return i < len(self.days) and self.days[i] == day

    def _at(self, i: int) -> date:
        if not 0 <= i < len(self.days):
            raise LookupError("date rule reaches outside the known calendar")
        return self.days[i]

    def before(self, day: date, n: int) -> date:
        """The n-th session strictly before ``day``."""
        self._within(day)
        return self._at(bisect_left(self.days, day) - n)

    def _within(self, day: date) -> None:
        # Counting back from a day past the end would silently land too early.
        if day > self.days[-1] + timedelta(days=7):
            raise LookupError("date rule reaches outside the known calendar")

    def on_or_before(self, day: date) -> date:
        self._within(day)
        return self._at(bisect_right(self.days, day) - 1)

    def on_or_after(self, day: date) -> date:
        return self._at(bisect_left(self.days, day))

    def nth(self, month: int, n: int) -> date:
        """The n-th session of a month index, counting from 1."""
        return self._at(bisect_left(self.days, first_day(month)) + n - 1)

    def nth_last(self, month: int, n: int) -> date:
        """The n-th-last session of a month index, counting from 1."""
        return self.before(first_day(month + 1), n)

    def after(self, day: date, n: int) -> date:
        """The n-th session strictly after ``day``."""
        return self._at(bisect_right(self.days, day) + n - 1)


def root_sessions(bar_days, until: date) -> Sessions:
    """Weekdays with a bar, then plain weekdays to ``until``."""
    days = {d for d in bar_days if d.weekday() < 5}
    day = max(days) + timedelta(days=1)
    while day <= until:
        if day.weekday() < 5:
            days.add(day)
        day += timedelta(days=1)
    return Sessions(days)


def _weekday_of_month(month: int, weekday: int, n: int) -> date:
    first = first_day(month)
    return first + timedelta(days=(weekday - first.weekday()) % 7 + 7 * (n - 1))


BRENT_NEW_RULE = month_index(2016, 3)
COCOA_NEW_RULE = month_index(2022, 3)


def last_trade_date(root: str, m: int, s: Sessions) -> date:
    """Last trading day of the contract of ``root`` delivering in month ``m``."""
    if root == "CL":
        return s.before(s.on_or_before(first_day(m - 1) + timedelta(days=24)), 3)
    if root == "B":
        if m < BRENT_NEW_RULE:
            return s.before(s.on_or_before(first_day(m) - timedelta(days=15)), 1)
        last = s.nth_last(m - 2, 1)
        # The session before New Year's Day is replaced by the one before it.
        return s.before(last, 1) if (m - 2) % 12 == 11 else last
    if root == "NG":
        return s.nth_last(m - 1, 3)
    if root in ("HO", "RB", "SB"):
        return s.nth_last(m - 1, 1)
    if root in ("GC", "SI", "HG", "PL", "PA", "G"):
        return s.nth_last(m, 3)
    if root in ("ZC", "ZS", "ZW", "KE", "ZL", "ZM"):
        return s.before(first_day(m) + timedelta(days=14), 1)
    if root == "KC":
        return s.nth_last(m, 9)
    if root == "CC":
        return s.nth_last(m, 12)
    if root == "CT":
        return s.nth_last(m, 17)
    if root == "OJ":
        return s.nth_last(m, 15)
    if root in ("LE", "ZT", "ZF"):
        return s.nth_last(m, 1)
    if root == "HE":
        return s.nth(m, 10)
    if root in ("ZN", "US", "UB"):
        return s.nth_last(m, 8)
    if root.startswith("FGB"):
        return s.before(s.on_or_after(first_day(m) + timedelta(days=9)), 2)
    if spec.CLASS_OF[root] == "currency":
        return s.before(_weekday_of_month(m, 2, 3), 1 if root == "AD" else 2)
    if root == "NKD":
        return s.before(_weekday_of_month(m, 4, 2), 1)
    return s.on_or_before(_weekday_of_month(m, 4, 3))


_TWO_DAY = set("GC SI HG PL PA ZC ZS ZW KE ZL ZM LE ZT ZF ZN US UB".split())


def delivery_deadline(root: str, m: int, s: Sessions) -> date | None:
    """First day a long can be drawn into delivery, when that comes early."""
    if root == "KC":
        return s.before(s.nth(m, 1), 7)
    if root == "CT":
        return s.before(s.nth(m, 1), 5)
    if root == "CC":
        return s.before(s.nth(m, 6 if m >= COCOA_NEW_RULE else 1), 10)
    if root in _TWO_DAY:
        return s.before(s.nth(m, 1), 2)
    return None


def dates_allow(root: str, m: int, s: Sessions, next_decision: date, exit_day: date) -> bool:
    """Conditions 1 to 3 for a held contract."""
    if m <= month_index(next_decision.year, next_decision.month):
        return False
    if last_trade_date(root, m, s) < s.after(exit_day, spec.LAST_TRADE_BUFFER):
        return False
    deadline = delivery_deadline(root, m, s)
    return deadline is None or deadline >= s.after(exit_day, spec.DEADLINE_BUFFER)


@dataclass(frozen=True)
class Decision:
    day: date  # D
    trade: date  # E
    next_day: date  # the next decision
    exit: date  # X


def decision_clock(sessions: Sessions, first=spec.FIRST_HISTORY_MONTH, last=None) -> list[Decision]:
    """Every decision from month ``first`` to month ``last`` inclusive."""
    last = last or (spec.LAST_DECISION.year, spec.LAST_DECISION.month)
    n = spec.DECISION_FROM_MONTH_END
    days = [sessions.nth_last(m, n) for m in range(month_index(*first), month_index(*last) + 2)]
    return [
        Decision(d, sessions.after(d, 1), nxt, sessions.after(nxt, 1))
        for d, nxt in zip(days, days[1:])
    ]
