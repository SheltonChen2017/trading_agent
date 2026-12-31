"""Structural audit of the real archive for stop conditions D1 to D5.

Prints counts, coverage and dates only. It never prints a carry, signal, weight
or price change, and it never applies a weight to a later price.

    python -m research.cross_asset_carry.audit CONTRACTS.zip SPY_DAILY.zip OUTPUT_DIR

``OUTPUT_DIR`` receives picks.csv and weights.csv for the independent
comparison. They hold licensed-data derivatives: keep them outside the repository.
"""

from __future__ import annotations

import csv
import math
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from datetime import date
from pathlib import Path

import numpy as np

from . import archive, spec
from .dates import Sessions, dates_allow, decision_clock, last_trade_date, root_sessions
from .engine import Book, Market, build_book, contract_name

CALENDAR_END = date(2026, 12, 31)


def load_market(args: tuple[Path, str]) -> tuple[Market, date]:
    path, root = args
    contracts = archive.load_root(path, root)
    days = {d for frame in contracts.values() for d in frame.index}
    return Market(root, contracts, root_sessions(days, CALENDAR_END)), max(days)


def truncated(market: Market, day: date) -> Market:
    """The market as known at decision ``day``; calendars are published ahead."""
    contracts = {}
    for month, frame in market.contracts.items():
        known = frame[[d <= day for d in frame.index]].copy()
        if len(known):
            known.loc[[d == day for d in known.index], ["volume", "interest"]] = math.nan
            contracts[month] = known
    return Market(market.root, contracts, market.calendar)


def date_rule_mismatches(market: Market, archive_end: date) -> Counter:
    """Session distance from the published last trading day to the last bar."""
    gaps: Counter = Counter()
    days = market.calendar.days
    for month, frame in market.contracts.items():
        final = frame.index[-1]
        if final >= archive_end or frame.index[0] < date(2008, 1, 10) or final.weekday() > 4:
            continue
        rule = last_trade_date(market.root, month, market.calendar)
        if rule < archive_end:
            gaps[int(np.searchsorted(days, final)) - int(np.searchsorted(days, rule))] += 1
    return gaps


_SHARED: tuple = ()


def _share(*state) -> None:
    global _SHARED
    _SHARED = state


def leaks_later_data(j: int) -> bool:
    """True if removing what was unknown at decision ``j`` changes it (D5)."""
    markets, sessions, decisions, book = _SHARED
    known = {r: truncated(m, decisions[j].day) for r, m in markets.items()}
    # A market with no contracts yet cannot be built or picked.
    rebuilt = build_book({r: m for r, m in known.items() if m.contracts}, sessions, decisions[: j + 1])
    return rebuilt.weights(j) != book.weights(j) or any(
        repr(rebuilt.picks[r][j]) != repr(book.picks[r][j]) or repr(rebuilt.rows[r][j]) != repr(book.rows[r][j])
        for r in rebuilt.picks
    )


def write_tables(book: Book, folder: Path) -> None:
    with (folder / "picks.csv").open("w", newline="") as handle:
        out = csv.writer(handle)
        out.writerow("decision root held far price_date carry activity_volume listed".split())
        for root, picks in book.picks.items():
            for d, p, row in zip(book.decisions, picks, book.rows[root]):
                out.writerow([
                    d.day, root,
                    "" if p.held is None else contract_name(root, p.held),
                    "" if p.far is None else contract_name(root, p.far),
                    p.price_day or "", "" if math.isnan(p.carry) else repr(p.carry),
                    repr(p.volume), int(row.listed),
                ])
    with (folder / "weights.csv").open("w", newline="") as handle:
        out = csv.writer(handle)
        out.writerow("decision root signal vol eligible class_active capped weight".split())
        for j, d in enumerate(book.decisions):
            if d.day < spec.FIRST_DECISION:
                continue
            weights = book.weights(j)
            for root in book.rows:
                row, name = book.rows[root][j], spec.CLASS_OF[root]
                out.writerow([
                    d.day, root, "" if math.isnan(row.signal) else repr(row.signal),
                    "" if math.isnan(row.vol) else repr(row.vol), int(row.eligible),
                    int(name in book.scaled[j]), int(name in book.capped[j]), repr(weights.get(root, 0.0)),
                ])


def main(contracts: Path, spy: Path, folder: Path) -> int:
    archive.verify(contracts)
    print("D1 archive fingerprint matches")
    sessions = Sessions(archive.load_sessions(spy))
    decisions = decision_clock(sessions)
    sample = [j for j, d in enumerate(decisions) if d.day >= spec.FIRST_DECISION]
    assert len(sample) == spec.DECISIONS and decisions[sample[0]].day == spec.FIRST_DECISION
    assert decisions[-1].day == spec.LAST_DECISION
    print(f"D2 decisions {len(sample)}, last exit {decisions[-1].exit}")
    with ProcessPoolExecutor(4) as pool:
        loaded = list(pool.map(load_market, [(contracts, r) for r in spec.ROOTS]))
    markets = {m.root: m for m, _ in loaded}
    end = max(day for _, day in loaded)

    book = build_book(markets, sessions, decisions)
    write_tables(book, folder)
    used = {
        r: [j for j in sample if book.weights(j).get(r)] for r in markets
    }
    traded = [r for r in markets if used[r]]
    print(f"markets ever holding a position: {len(traded)}; never: {sorted(set(markets) - set(traded))}")
    for name, roots in spec.CLASSES.items():
        counts = [sum(book.rows[r][j].eligible for r in roots) for j in sample]
        active = sum(name in book.scaled[j] for j in sample)
        capped = sum(name in book.capped[j] for j in sample)
        print(f"  {name}: eligible per month min {min(counts)} median {int(np.median(counts))} "
              f"max {max(counts)}; active {active}/{len(sample)}; capped {capped}")
    print(f"months with a portfolio: {sum(bool(book.weights(j)) for j in sample)}/{len(sample)}")
    gross = [sum(map(abs, book.weights(j).values())) for j in sample]
    print(f"gross notional, times capital: median {np.median(gross):.1f}, max {max(gross):.1f}")

    print("D3 last bar minus published last trading day, in root sessions (0 omitted when all match)")
    for root, market in markets.items():
        gaps = date_rule_mismatches(market, end)
        if set(gaps) - {0}:
            print(f"  {root}: {dict(sorted(gaps.items()))}")
    broken = no_fill = no_volume = thin = legs = 0
    for root in traded:
        market = markets[root]
        for j in used[root]:
            d, held = decisions[j], book.picks[root][j].held
            broken += not dates_allow(root, held, market.calendar, d.next_day, d.exit)
            for day in (d.trade, d.exit):
                frame = market.contracts[held]
                volume = float(frame["volume"].get(day, 0))
                legs += 1
                thin += 0 < volume < spec.THIN_LOTS
                no_volume += not volume > 0
                if math.isnan(market.close(held, day)):
                    no_fill += 1
                    print(f"  D4 no close: {contract_name(root, held)} {day}")
    print(f"D3 held contracts breaking a date rule: {broken}; D4 entry and exit legs {legs}, "
          f"no close {no_fill}, no volume {no_volume}, thin {thin}")

    checked = sample[:: 12] + [sample[-1]]
    with ProcessPoolExecutor(4, initializer=_share, initargs=(markets, sessions, decisions, book)) as pool:
        leaks = sum(pool.map(leaks_later_data, checked))
    print(f"D5 decisions rebuilt without later data: {len(checked)}, changed: {leaks}")
    too_many = no_volume > spec.NO_VOLUME_MAX_SHARE * legs
    return int(bool(broken or no_fill or too_many or leaks))


if __name__ == "__main__":
    raise SystemExit(main(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])))
