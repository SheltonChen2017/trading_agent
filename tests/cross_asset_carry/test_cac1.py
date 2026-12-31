"""CAC-1 on invented calendars, curves and prices. No market data is read."""

from __future__ import annotations

import ast
import math
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from research.cross_asset_carry import archive, audit, compare, engine, inference, ledger, spec
from research.cross_asset_carry.dates import (
    Decision,
    Sessions,
    dates_allow,
    decision_clock,
    delivery_deadline,
    last_trade_date,
    month_index,
)

HOLIDAYS = {
    date(2016, 1, 1), date(2016, 1, 18), date(2015, 12, 25), date(2015, 11, 26),
    date(2021, 11, 25), date(2021, 12, 24), date(2022, 1, 17), date(2022, 2, 21),
    date(2022, 4, 15), date(2024, 5, 27), date(2024, 6, 19), date(2024, 7, 4),
}


def weekdays(start: date, end: date, closed=HOLIDAYS) -> Sessions:
    n = (end - start).days + 1
    days = [start + timedelta(days=i) for i in range(n)]
    return Sessions(d for d in days if d.weekday() < 5 and d not in closed)


CAL = weekdays(date(2015, 6, 1), date(2025, 12, 31))


# --- dates ---------------------------------------------------------------


def test_decision_day_is_tenth_last_session_and_exit_is_next_trade_day() -> None:
    april = decision_clock(CAL, (2022, 4), (2022, 4))[0]
    assert april.day == date(2022, 4, 18) and april.trade == date(2022, 4, 19)
    may = decision_clock(CAL, (2024, 5), (2024, 5))[0]
    assert (may.trade, may.exit) == (date(2024, 5, 20), date(2024, 6, 17))


@pytest.mark.parametrize(("root", "month", "expected"), [
    ("B", (2016, 2), date(2016, 1, 14)),   # old Brent rule
    ("B", (2016, 3), date(2016, 1, 29)),   # first contract under the new rule
    ("B", (2024, 7), date(2024, 5, 31)),
    ("CL", (2024, 7), date(2024, 6, 20)),
    ("ES", (2024, 6), date(2024, 6, 21)),
    ("E6", (2024, 6), date(2024, 6, 17)),
    ("AD", (2024, 6), date(2024, 6, 18)),
])
def test_published_last_trading_days(root, month, expected) -> None:
    # 19 June is a CME session, unlike on the NYSE.
    cme = weekdays(date(2015, 6, 1), date(2025, 12, 31), HOLIDAYS - {date(2024, 6, 19)})
    assert last_trade_date(root, month_index(*month), cme) == expected


def test_cocoa_notice_rule_changes_with_march_2022_delivery() -> None:
    old = delivery_deadline("CC", month_index(2021, 12), CAL)
    assert old == CAL.before(date(2021, 12, 1), 10)
    new = delivery_deadline("CC", month_index(2022, 3), CAL)
    assert new == CAL.before(date(2022, 3, 1), 5)


def test_old_cocoa_notice_before_exit_is_refused_and_new_rule_is_allowed() -> None:
    october = decision_clock(CAL, (2021, 10), (2021, 10))[0]
    assert not dates_allow("CC", month_index(2021, 12), CAL, october.next_day, october.exit)
    january = decision_clock(CAL, (2022, 1), (2022, 1))[0]
    assert dates_allow("CC", month_index(2022, 3), CAL, january.next_day, january.exit)


def test_last_trade_buffer_counts_from_exit_and_includes_equality() -> None:
    may = decision_clock(CAL, (2024, 5), (2024, 5))[0]
    july = month_index(2024, 7)
    # Five sessions from entry but not from exit: the reviewer's WTI case.
    assert last_trade_date("CL", july, CAL) >= CAL.after(may.trade, 5)
    assert not dates_allow("CL", july, CAL, may.next_day, may.exit)
    last = last_trade_date("CL", july, CAL)
    assert dates_allow("CL", july, CAL, may.next_day, CAL.before(last, 5))
    assert not dates_allow("CL", july, CAL, may.next_day, CAL.before(last, 4))


@pytest.mark.parametrize("root", ["ES", "ZN", "CL", "E6", "KC"])
def test_dates_outside_the_calendar_fail_loudly(root) -> None:
    with pytest.raises(LookupError):
        last_trade_date(root, month_index(2030, 3), CAL)


# --- contract picks ------------------------------------------------------


def frame(days, close, volume=1000.0, interest=1000.0) -> pd.DataFrame:
    close = np.broadcast_to(np.asarray(close, dtype=float), len(days)).copy()
    return pd.DataFrame({"close": close, "volume": float(volume), "interest": float(interest)}, index=list(days))


SPAN = [d for d in CAL.days if date(2021, 12, 1) <= d <= date(2022, 12, 30)]
APRIL = decision_clock(CAL, (2022, 4), (2022, 4))[0]
M = {name: month_index(2022, n) for name, n in zip("JUN JUL AUG SEP DEC".split(), (6, 7, 8, 9, 12))}


def market(root="CL", **closes) -> engine.Market:
    return engine.Market(root, {M[k]: frame(SPAN, v) for k, v in closes.items()}, CAL)


def test_carry_sign_and_annualization() -> None:
    # June 2022 WTI stops trading too soon after the May exit, so July is held.
    got = engine.pick(market(JUL=80, AUG=79), APRIL, CAL)
    assert (got.held, got.far) == (M["JUL"], M["AUG"])
    assert got.carry == pytest.approx(math.log(80 / 79) * 12)
    assert engine.pick(market(JUL=79, AUG=80), APRIL, CAL).carry < 0


def test_inactive_nearest_contract_is_not_replaced_by_a_later_one() -> None:
    m = market(JUL=80, AUG=79, SEP=78)
    m.contracts[M["JUL"]].loc[CAL.before(APRIL.day, 1), "volume"] = 0
    assert engine.pick(m, APRIL, CAL).held is None
    assert engine.pick(market(AUG=79, SEP=78), APRIL, CAL).held is None


def test_activity_dated_on_the_decision_day_is_ignored() -> None:
    m = market(JUL=80, AUG=79)
    m.contracts[M["JUL"]].loc[APRIL.day, ["volume", "interest"]] = 0
    assert engine.pick(m, APRIL, CAL).volume == 1000


def test_prices_share_one_date_when_the_exchange_was_closed() -> None:
    previous = CAL.before(APRIL.day, 1)
    near, far = frame(SPAN, 80), frame(SPAN, 79)
    near.loc[previous, "close"], far.loc[previous, "close"] = 90, 88
    m = engine.Market("CL", {M["JUL"]: near, M["AUG"]: far.drop(APRIL.day)}, CAL)
    got = engine.pick(m, APRIL, CAL)
    assert got.price_day == previous
    assert got.carry == pytest.approx(math.log(90 / 88) * 12)


@pytest.mark.parametrize("bad", [0.0, -37.63, math.nan, math.inf])
def test_unusable_closes_are_missing_not_prices(bad) -> None:
    far = frame(SPAN, 79)
    far["close"] = bad
    m = engine.Market("CL", {M["JUL"]: frame(SPAN, 80), M["AUG"]: far, M["SEP"]: frame(SPAN, 78)}, CAL)
    got = engine.pick(m, APRIL, CAL)
    assert got.far == M["SEP"] and got.carry == pytest.approx(math.log(80 / 78) * 6)


def test_far_open_interest_is_required_for_commodities_only() -> None:
    far = frame(SPAN, 79, interest=0)
    m = engine.Market("CL", {M["JUL"]: frame(SPAN, 80), M["AUG"]: far}, CAL)
    assert math.isnan(engine.pick(m, APRIL, CAL).carry)
    m = engine.Market("ES", {M["JUN"]: frame(SPAN, 80), M["SEP"]: far}, CAL)
    assert engine.pick(m, APRIL, CAL).far == M["SEP"]


def test_far_contract_stops_at_two_listed_months() -> None:
    m = engine.Market("CL", {M["JUL"]: frame(SPAN, 80), month_index(2022, 10): frame(SPAN, 78)}, CAL)
    assert engine.pick(m, APRIL, CAL).far is None


def test_russell_before_the_cme_listing_is_dropped() -> None:
    days = [d for d in CAL.days if date(2017, 6, 1) <= d <= date(2017, 9, 1)]
    m = engine.Market("RTY", {month_index(2017, 9): frame(days, 1400)}, CAL)
    assert min(m.contracts[month_index(2017, 9)].index) == date(2017, 7, 10)


# --- signals, sizing -----------------------------------------------------


def test_history_never_books_the_gap_between_contracts() -> None:
    clock = decision_clock(CAL, (2022, 4), (2022, 5))
    m = market(JUL=100, AUG=300, SEP=300, DEC=300)
    picks = [engine.Pick(M["JUL"]), engine.Pick(M["SEP"])]
    returns, missing = engine.history(m, clock, picks, CAL)
    held = slice(CAL.days.index(clock[0].trade) + 1, CAL.days.index(clock[1].exit) + 1)
    assert not returns[held].any() and not missing[held].any()
    assert missing[: held.start].all()


def test_missing_close_is_a_zero_then_a_multi_day_return() -> None:
    near = frame(SPAN, 100)
    first, gap, after = (CAL.after(APRIL.trade, n) for n in (1, 2, 3))
    near.loc[[d >= after for d in near.index], "close"] = 110
    m = engine.Market("CL", {M["JUL"]: near.drop(gap)}, CAL)
    returns, missing = engine.history(m, [APRIL], [engine.Pick(M["JUL"])], CAL)
    i = CAL.days.index(first)
    assert list(missing[i: i + 3]) == [False, True, False]
    assert returns[i: i + 3] == pytest.approx([0, 0, 0.10])


def rows_for(root, carries, volumes, seed=0):
    clock = decision_clock(CAL, (2020, 1), (2021, 12))[-len(carries):]
    picks = [engine.Pick(1, 2, d.day, c, v) for d, c, v in zip(clock, carries, volumes)]
    returns = np.random.default_rng(seed).normal(0, 0.01, len(CAL.days))
    return engine.market_rows(root, clock, picks, returns, np.zeros(len(returns), bool), CAL), returns, clock


def test_signal_is_a_twelve_month_average_with_ten_required() -> None:
    carry = [0.0] * 3 + [0.12] * 11 + [0.24]
    rows, *_ = rows_for("CL", carry, [9000] * 15)
    assert rows[-1].signal == pytest.approx((0.12 * 11 + 0.24) / 12)
    gaps = [math.nan, math.nan] + [0.1] * 10
    assert rows_for("CL", gaps, [9000] * 12)[0][-1].signal == pytest.approx(0.1)
    assert not rows_for("CL", [math.nan] * 3 + [0.1] * 9, [9000] * 12)[0][-1].eligible
    assert not rows_for("CL", [0.1] * 11 + [math.nan], [9000] * 12)[0][-1].eligible


def test_only_bond_signals_are_divided_by_volatility() -> None:
    bond, returns, clock = rows_for("ZN", [0.1] * 12, [9000] * 12)
    end = CAL.days.index(clock[-1].day) + 1
    vol = returns[end - 60: end].std(ddof=1) * math.sqrt(252)
    assert bond[-1].vol == pytest.approx(vol)
    assert bond[-1].signal == pytest.approx(0.1 / vol)
    assert rows_for("CL", [0.1] * 12, [9000] * 12)[0][-1].signal == pytest.approx(0.1)


def test_monthly_list_uses_only_the_trailing_median() -> None:
    late = rows_for("CL", [0.1] * 24, [0] * 12 + [9000] * 12)[0]
    assert not late[11].listed and late[-1].listed
    assert rows_for("CL", [0.1] * 12, [5000] * 12)[0][-1].listed
    assert not rows_for("CL", [0.1] * 12, [4999] * 12)[0][-1].listed


def test_class_weights_rank_scale_and_net_exposure() -> None:
    signals = np.array([0.1, 0.2, 0.3, 0.4])
    vols = np.array([0.10, 0.10, 0.20, 0.20])
    window = np.random.default_rng(1).normal(0, 0.005, (252, 4))
    weights, capped = engine.class_weights(signals, vols, window)
    raw = np.array([-15, -5, 2.5, 7.5])
    assert weights / weights[-1] == pytest.approx(raw / raw[-1])
    assert (weights * vols).sum() == pytest.approx(0) and weights.sum() < 0  # the reviewer's net short
    assert (window @ weights).std(ddof=1) * math.sqrt(252) == pytest.approx(0.10)
    assert not capped


def test_class_refusals_ties_and_cap() -> None:
    vols, window = np.full(4, 0.1), np.random.default_rng(1).normal(0, 0.005, (252, 4))
    assert engine.class_weights(np.ones(4), vols, window) is None
    assert engine.class_weights(np.arange(3.0), vols[:3], window[:, :3]) is None
    assert engine.class_weights(np.arange(4.0), vols, np.zeros((252, 4))) is None
    tied, _ = engine.class_weights(np.array([1.0, 1, 2, 3]), vols, window)
    assert tied[0] == tied[1]
    weights, capped = engine.class_weights(np.arange(4.0), vols, window / 1000)
    assert capped and np.abs(weights).sum() == pytest.approx(spec.CLASS_GROSS_CAP)


def test_combination_divides_by_active_classes_and_can_go_flat() -> None:
    three = {"bond": {"ZN": 3.0}, "equity": {"ES": -3.0}, "currency": {"E6": 1.5}}
    assert engine.combine(three) == {"ZN": 1.0, "ES": -1.0, "E6": 0.5}
    two = {k: three[k] for k in ("bond", "equity")}
    assert engine.combine(two) == {}
    assert engine.combine(two, minimum=2) == {"ZN": 1.5, "ES": -1.5}


# --- ledger --------------------------------------------------------------

D0, D1, D2 = date(2024, 1, 19), date(2024, 2, 16), date(2024, 3, 18)


def tape(**bars) -> ledger.SyntheticTape:
    days = (D0, D1, D2)
    return ledger.SyntheticTape({
        (name, day): bar if isinstance(bar, tuple) else (bar, 1000.0)
        for name, values in bars.items() for day, bar in zip(days, values)
    })


def cost(price, tick=0.25):
    return max(tick + 0.0001 * price, 0.00015 * price)


def test_round_trip_profit_and_costs_by_hand() -> None:
    result = ledger.run_ledger([(D0, [ledger.Target("ES", "A", 0.5)])], D1, tape(A=[5000, 5100]))
    units = 0.5 / 5000
    after = 1 - units * cost(5000) + units * 100 - units * cost(5100)
    assert result.returns == pytest.approx([after - 1])
    assert [leg.units for leg in result.legs] == pytest.approx([units, -units])


def test_roll_is_two_legs_and_books_no_price_gap() -> None:
    schedule = [(D0, [ledger.Target("ES", "A", 1.0)]), (D1, [ledger.Target("ES", "B", 1.0)])]
    result = ledger.run_ledger(schedule, D2, tape(A=[100, 100, 100], B=[200, 200, 200]))
    assert [leg.contract for leg in result.legs] == ["A", "A", "B", "B"]
    assert result.returns[0] == pytest.approx(-cost(100) / 100)
    assert sum(result.returns) < 0


def test_same_contract_trades_the_difference_including_sign_change() -> None:
    schedule = [(D0, [ledger.Target("ES", "A", 1.0)]), (D1, [ledger.Target("ES", "A", -1.0)])]
    result = ledger.run_ledger(schedule, D2, tape(A=[100, 100, 100]))
    account = 1 - cost(100) / 100
    assert [leg.units for leg in result.legs] == pytest.approx([0.01, -0.01 - account / 100, account / 100])


def test_flat_month_pays_to_close_the_old_position() -> None:
    schedule = [(D0, [ledger.Target("ES", "A", 1.0)]), (D1, [])]
    result = ledger.run_ledger(schedule, D2, tape(A=[100, 100, 100]))
    assert result.returns[1] < 0 and len(result.legs) == 2


def test_short_gains_when_price_falls_and_negative_exit_is_allowed() -> None:
    result = ledger.run_ledger([(D0, [ledger.Target("CL", "A", -0.1)])], D1, tape(A=[20.0, -37.63]))
    assert result.returns[0] == pytest.approx(0.1 * 57.63 / 20, rel=0.01)


def test_cost_multiples_for_thin_and_untraded_legs() -> None:
    normal = ledger.leg_cost("ES", D0, 1, 100, 500)
    assert ledger.leg_cost("ES", D0, 1, 100, 499) == pytest.approx(3 * normal)
    assert ledger.leg_cost("ES", D0, 1, 100, 0) == pytest.approx(10 * normal)
    assert ledger.leg_cost("ES", D0, -1, 100, 500, 2) == pytest.approx(2 * normal)


def test_missing_close_untraded_legs_and_ruin_stop_the_run() -> None:
    target = [(D0, [ledger.Target("ES", "A", 1.0)])]
    with pytest.raises(ledger.FillStop, match="no fill"):
        ledger.run_ledger(target, D1, tape(A=[100]))
    with pytest.raises(ledger.FillStop, match="no volume"):
        ledger.run_ledger(target, D1, tape(A=[(100, 0.0), 100]))
    with pytest.raises(ledger.FillStop, match="exhausted"):
        ledger.run_ledger(target, D1, tape(A=[100, -1]))


def test_historical_ticks_switch_on_the_effective_date() -> None:
    for root, (old, new, start) in spec.TICK_CHANGES.items():
        assert spec.tick(root, start - timedelta(days=1)) == old > new == spec.tick(root, start)
    assert all(spec.tick(root, D0) > 0 for root in spec.ROOTS)


def test_ledger_refuses_everything_but_the_synthetic_tape() -> None:
    class Disguised(ledger.SyntheticTape):
        pass

    for source in (Disguised({}), {}, None, engine.Market("ES", {}, CAL)):
        with pytest.raises(ledger.OutcomeLocked):
            ledger.run_ledger([], D1, source)


def test_no_module_that_reads_data_can_reach_the_ledger() -> None:
    folder = Path(spec.__file__).parent
    for path in folder.glob("*.py"):
        if path.name in ("ledger.py", "inference.py"):
            continue
        for node in ast.walk(ast.parse(path.read_text())):
            names = []
            if isinstance(node, ast.ImportFrom):
                names = [node.module or "", *(a.name for a in node.names)]
            elif isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            assert not any(n.split(".")[-1] in ("ledger", "inference") for n in names), path.name


# --- statistics ----------------------------------------------------------

PINNED_P = 0.0018999050047497626


def test_p_value_boundary() -> None:
    assert inference.p_from_hits(249) <= spec.ALPHA < inference.p_from_hits(250)


def test_bootstrap_matches_a_slow_rebuild_and_a_pinned_fixture() -> None:
    n, draws = 180, 40
    rng = np.random.Generator(np.random.PCG64(20261231))
    starts, u = rng.integers(0, n, size=(draws, n)), rng.random((draws, n))
    slow = []
    for b in range(draws):
        row = [int(starts[b, 0])]
        for k in range(1, n):
            row.append(int(starts[b, k]) if u[b, k] < 1 / 6 else (row[-1] + 1) % n)
        slow.append(row)
    assert (inference.bootstrap_indices(n, draws) == np.array(slow)).all()
    x = np.sin(np.arange(n)) / 100 + 0.001
    assert inference.bootstrap_p(x) == inference.bootstrap_p(-x) == PINNED_P




def test_statistics_refuse_bad_input() -> None:
    with pytest.raises(ValueError):
        inference.bootstrap_p([0.1] * 179)
    with pytest.raises(ValueError):
        inference.bootstrap_p([0.1] * 179 + [math.nan])
    assert math.isnan(inference.sharpe([0.01] * 180))


def sample_days():
    return [date(2010 + (7 + i) // 12, (7 + i) % 12 + 1, 18) for i in range(180)]


def good():
    return np.random.default_rng(5).normal(0.01, 0.02, 180)


def judge(base=None, stressed=None, **dropped):
    base = good() if base is None else base
    without = {name: dropped.get(name, base) for name in spec.CLASSES}
    return inference.verdict(sample_days(), base, base if stressed is None else stressed, without)


def test_verdicts_need_every_gate_and_never_rescue_the_primary() -> None:
    assert judge()["verdict"] == "PASS"
    assert judge(-good())["verdict"] == "FAIL"  # significant but negative
    weak = good() - good().mean() + 0.0001
    assert judge(weak, stressed=good())["verdict"] == "FAIL"
    assert judge(stressed=-good())["gates"]["G3"] is False
    assert judge(stressed=-good())["verdict"] == "FAIL, FRAGILE"
    assert judge(bond=-good())["verdict"] == "FAIL, FRAGILE"
    late = good()
    late[:26] += 0.2
    late[26:] -= late[26:].mean()
    assert judge(late)["gates"]["G2"] is False


def test_verdict_checks_its_inputs() -> None:
    with pytest.raises(ValueError):
        inference.verdict(sample_days(), good(), good(), {"bond": good()})
    with pytest.raises(ValueError):
        inference.verdict(sample_days()[::-1], good(), good(), {c: good() for c in spec.CLASSES})


# --- whole pipeline and the audit tools ----------------------------------


def synthetic_markets():
    """Sixteen invented markets, four per class, with random walks."""
    rng = np.random.default_rng(3)
    days = [d for d in CAL.days if date(2017, 1, 2) <= d <= date(2020, 12, 31)]
    chosen = "CL ZC GC LE ZN ZF US FGBL E6 J1 B6 A6 ES NQ FESX FTUK".split()
    markets = {}
    for root in chosen:
        path = 100 * np.exp(np.cumsum(rng.normal(0, 0.01, len(days))))
        slope = rng.normal(0, 0.005)
        contracts = {
            m: frame(days, path * math.exp(-slope * (m - month_index(2017, 1))), 20_000)
            for m in range(month_index(2017, 1), month_index(2021, 12))
            if spec.MONTH_CODES[m % 12] in spec.ELIGIBLE_MONTHS[root]
        }
        markets[root] = engine.Market(root, contracts, CAL)
    return markets


@pytest.fixture(scope="module")
def built():
    markets = synthetic_markets()
    clock = decision_clock(CAL, (2017, 2), (2020, 6))
    return markets, clock, engine.build_book(markets, CAL, clock)


def test_pipeline_ranks_known_curves_and_reaches_the_ledger(built) -> None:
    markets, clock, book = built
    weights = book.weights(len(clock) - 1)
    assert set(weights) == set(markets)
    for roots in spec.CLASSES.values():
        ranked = sorted((r for r in roots if r in weights), key=lambda r: book.rows[r][-1].signal)
        assert weights[ranked[0]] < 0 < weights[ranked[-1]]
    j = len(clock) - 2
    schedule = [
        (clock[i].trade, [
            ledger.Target(r, engine.contract_name(r, book.picks[r][i].held), w)
            for r, w in book.weights(i).items()
        ])
        for i in (j, j + 1)
    ]
    invented = ledger.SyntheticTape({
        (engine.contract_name(r, m), d): (float(f.at[d, "close"]), 20_000.0)
        for r, mk in markets.items() for m, f in mk.contracts.items()
        for d in (clock[j].trade, clock[j].exit, clock[j + 1].exit)
    })
    result = ledger.run_ledger(schedule, clock[j + 1].exit, invented)
    assert len(result.returns) == 2 and all(map(math.isfinite, result.returns))


def test_removing_later_data_changes_nothing(built) -> None:
    markets, clock, book = built
    for j in (20, len(clock) - 1):
        audit._share(markets, CAL, clock, book)
        assert audit.leaks_later_data(j) is False
    # The check must be able to fail: disturb the full build and look again.
    audit._share(markets, CAL, clock, engine.Book(
        book.sessions, book.decisions, book.picks, book.rows, [{} for _ in clock], book.capped))
    assert audit.leaks_later_data(20) is True


def test_truncation_hides_later_prices_and_same_day_activity() -> None:
    known = audit.truncated(market(JUL=80, AUG=79), APRIL.day).contracts[M["JUL"]]
    assert max(known.index) == APRIL.day and known.at[APRIL.day, "close"] == 80
    assert known.loc[APRIL.day, ["volume", "interest"]].isna().all()
    assert known["volume"].iloc[-2] == 1000


def test_archive_fingerprint_is_enforced(tmp_path) -> None:
    other = tmp_path / "x.zip"
    other.write_bytes(b"not the archive")
    with pytest.raises(archive.ArchiveMismatch):
        archive.verify(other)


def test_comparison_finds_each_kind_of_difference() -> None:
    a = pd.DataFrame({"decision": ["d", "d"], "root": ["ES", "CL"], "held": ["A", None], "carry": ["0.1", None]})
    assert not any(compare.differences(a, a.copy(), ["held"], ["carry"]).values())
    b = a.assign(held=["B", None], carry=["0.1000001", None])
    assert compare.differences(a, b, ["held"], ["carry"]) == {"rows": 0, "held": 1, "carry": 1}
    assert compare.differences(a, a.iloc[:1], ["held"], ["carry"])["rows"] == 1


def test_market_inventory_matches_the_plan() -> None:
    assert [len(v) for v in spec.CLASSES.values()] == [23, 10, 10, 9]
    assert len(spec.ROOTS) == 52 and set(spec.ELIGIBLE_MONTHS) == set(spec.ROOTS)
    assert not {"YM", "FDAX", "GF"} & set(spec.ROOTS)
