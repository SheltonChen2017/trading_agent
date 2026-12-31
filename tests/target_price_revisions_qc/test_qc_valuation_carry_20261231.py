"""Synthetic native execution hooks and one-session carry regression tests."""

from datetime import date, datetime, time, timedelta, timezone
from fractions import Fraction
from pathlib import Path
from types import ModuleType, SimpleNamespace as NS
from zoneinfo import ZoneInfo

import pytest

from research.target_price_revisions_qc import comparison_20261231_valuation_carry_render as render
from research.target_price_revisions_qc import comparison_20261107_sid_cash_single_base_bundle as old_bundle
from tests.target_price_revisions_qc import test_qc_comparison_20261107_sid_cash_single_base_bundle as old_tests


ROOT = Path(__file__).resolve().parents[2]
RUNTIME = ROOT / "research/target_price_revisions_qc/valuation_carry_20261231.py"
NY = ZoneInfo("America/New_York")
SESSIONS = ("2025-07-03", "2025-07-07", "2025-07-08")
PREVIOUS, DAY, NEXT = SESSIONS
SID = "TEST-SID"
UTC = timezone.utc


def clock(day, hour, minute=0):
    return datetime.combine(date.fromisoformat(day), time(hour, minute), NY).astimezone(UTC)


class TradeBar:
    def __init__(self, symbol, price, end, *, fill_forward=False):
        self.symbol, self.price, self.end_time = symbol, Fraction(price), end
        self.period = timedelta(minutes=1)
        self.time = end - self.period
        self.is_fill_forward = fill_forward
        self.open, self.volume = self.price, 7


class Order:
    def __init__(self, symbol):
        self.symbol = symbol


@pytest.fixture
def layer(monkeypatch):
    """Compile the exact helper under a fake parent and native API stubs."""
    off, core = ModuleType("comparison_20261028_algorithm"), ModuleType("extended_core")
    off.datetime, off.time, off.TradeBar, off.Order = datetime, time, TradeBar, Order
    off.SecurityType = NS(EQUITY="equity")
    off._CarryOpenFill = type("SyntheticManagedFillModel", (), {})
    core.VALUATIONS, core.NY = SESSIONS, NY
    core.CUTOFF_BY_DAY = {DAY: clock(PREVIOUS, 18).isoformat(), NEXT: clock(DAY, 18).isoformat()}
    core._clock, core.native_fraction = datetime.fromisoformat, Fraction
    core.sleeve_mark_hashes = lambda _, marks: ("mark tuple", tuple(marks))
    monkeypatch.setitem(__import__("sys").modules, off.__name__, off)
    monkeypatch.setitem(__import__("sys").modules, core.__name__, core)

    class Parent:
        def initialize(self):
            self.records, self.reasons, self.opens = [], [], []
            self.portfolio = NS(cash=100)
            self.transactions = NS(get_open_orders=lambda: self.opens)
            self.is_warming_up = False
            self._target_weights = self._targets = {}
            self._quantity_ledger = {SID: Fraction(5)}
            self._warning_ids, self._delisted_ids, self._context_symbols = set(), set(), {"context"}
            self._custody_since = {SID: clock(PREVIOUS, 9)}
            self._config = {"policy_sha256": "p", "calendar_sha256": "c",
                "source_template_closure_sha256": "s", "arm": "cap_off"}
            self._evidence = NS(_config_hash="h", require_binding=lambda: None)
            self.project_id, self.algorithm_id = 123, "a" * 32

        def at(self, day, *, hour=16, minute=1):
            self.time = clock(day, hour, minute).astimezone(NY)
            self.utc_time = self.time.astimezone(UTC)

        def _initialize_security(self, security):
            return "existing initializer"

        def _native_clock(self, value, zone):
            return (value if value.tzinfo else value.replace(tzinfo=ZoneInfo(zone))).astimezone(UTC)

        def _log_audit(self, kind, payload):
            self.records.append((kind, payload))

        def _mark_verification_summary(self):
            return {"mode": "strict", "decision_id": "fixture"}

        def _digest(self, items):
            return tuple(items)

        def _reason(self, reason):
            self.reasons.append(reason)

        def on_data(self, data):
            return data

    scope = {"_CARRY_PARENT": Parent}
    exec(compile(RUNTIME.read_bytes(), str(RUNTIME), "exec"), scope)
    result = scope["_ValuationCarryLayer"]()
    result.initialize()
    return result


def nav(day, raw, *, cash_residual="0", price=10):
    price = Fraction(price)
    return {"session": day, "nav": "150",
        "holdings": [{"security_id": SID, "quantity": Fraction(5), "value": 5 * price}],
        "raw_marks": [{"security_id": SID, "price": price, "mark_utc": raw.isoformat()}],
        "position_ledger_mismatches": 0, "holdings_value_residual": Fraction(0),
        "risk_within_unlevered_account": True,
        "cash_ledger_residual": cash_residual, "nav_ledger_residual": "0"}


def source(layer, *, source_day=PREVIOUS, fresh_price=10):
    layer.at(source_day)
    symbol = NS(id=SID)
    source_close = clock(source_day, 13 if source_day == PREVIOUS else 16)
    held, security = NS(symbol=symbol, quantity=5, holdings_value=5 * fresh_price), NS(
        symbol=symbol, price=fresh_price, exchange=NS(hours=NS(
            get_next_market_close=lambda start, _: clock(start.date().isoformat(), 16))))
    bar = TradeBar(symbol, fresh_price, source_close)
    layer._carry_register_fresh(held, security, bar, source_close)
    assert layer._carry_nav_mark(held, security, bar, layer.utc_time, source_day) == (source_close, fresh_price)
    layer._log_audit("NAV", nav(source_day, source_close, price=fresh_price))
    layer._prior_close_day = date.fromisoformat(source_day)
    layer._prior_close_nav = Fraction(150)
    return held, security, bar


@pytest.mark.parametrize("latest", ("stale", "absent", "fill_forward"))
def test_carry_retains_exact_previous_session_clock_and_never_chains(layer, latest):
    held, security, bar = source(layer)
    layer.at(DAY)
    current_close = clock(DAY, 16)
    latest = {"stale": bar, "absent": None, "fill_forward": TradeBar(
        held.symbol, 10, current_close, fill_forward=True)}[latest]
    assert layer._carry_capture(held, security, latest, current_close, layer.utc_time)
    assert layer._carry_nav_mark(held, security, latest, layer.utc_time, DAY) == (bar.end_time, 10)
    layer._log_audit("NAV", nav(DAY, bar.end_time))
    proof, recorded = layer.records[-2:]
    assert proof == ("NAV", {"record_type": "valuation_only_carry",
        "schema": "tpr-sid-cash-valuation-carry-v1", "session": DAY, "security_id": SID,
        "prior_session": PREVIOUS, "prior_mark_utc": bar.end_time.isoformat(), "price": Fraction(10),
        "project_id": 123, "job_id": "a" * 32, "config_sha256": "h",
        "policy_sha256": "p", "calendar_sha256": "c", "source_template_closure_sha256": "s"})
    assert recorded == ("NAV", nav(DAY, bar.end_time))
    assert layer._mark_verification_summary()["valuation_only_carry_count"] == 1
    assert layer._mark_verification_summary()["valuation_only_carry_sessions"] == 1
    assert security.price == 10 and held.quantity == 5
    layer._prior_close_day = date.fromisoformat(DAY)
    layer.at(NEXT)
    assert not layer._carry_capture(held, security, bar, clock(NEXT, 16), layer.utc_time)


@pytest.mark.parametrize("fault", ("future", "foreign", "price", "quantity", "custody", "opening_order",
    "warning", "action", "late_prior_action", "fill", "zero_fill", "submit", "basis"))
def test_carry_refuses_ambiguous_price_share_or_order_custody(layer, fault):
    held, security, bar = source(layer)
    layer.at(DAY)
    close = clock(DAY, 16)
    if fault == "future":
        bar = TradeBar(held.symbol, 10, close + timedelta(minutes=1))
    elif fault == "foreign":
        bar = TradeBar(NS(id="foreign"), 10, bar.end_time)
    elif fault == "price":
        security.price = 11
    elif fault == "quantity":
        layer._quantity_ledger[SID] = Fraction(4)
    elif fault == "custody":
        layer._custody_since[SID] = clock(DAY, 9)
    elif fault == "opening_order":
        layer.opens.append(Order(held.symbol))
    elif fault == "warning":
        layer._warning_ids.add(SID)
    elif fault == "basis":
        layer.on_data(NS(symbol_changed_events={SID: NS(symbol=held.symbol)}))
        assert layer.records[-1][1]["kind"] == "valuation_carry_basis_change"
    else:
        event = {"security_id": SID, "utc": (clock(PREVIOUS, 17) if fault == "late_prior_action"
            else clock(DAY, 10)).isoformat(), "order_id": 1, "quantity": 1 if fault == "fill" else 0}
        layer._log_audit("ORDER" if fault == "submit" else "FILL" if fault.endswith("fill") else "ACTION", event)
    assert not layer._carry_capture(held, security, bar, close, layer.utc_time)


def test_carry_rechecks_nav_and_late_same_session_event_custody(layer):
    held, security, bar = source(layer)
    layer.at(DAY)
    assert layer._carry_capture(held, security, bar, clock(DAY, 16), layer.utc_time)
    security.price = 11
    with pytest.raises(ValueError, match="one-session valuation carry refused"):
        layer._carry_nav_mark(held, security, bar, layer.utc_time, DAY)
    security.price = 10
    with pytest.raises(ValueError, match="one-session valuation carry refused"):
        layer._log_audit("NAV", nav(DAY, bar.end_time, cash_residual="0.01"))
    layer._log_audit("NAV", nav(DAY, bar.end_time))
    with pytest.raises(ValueError, match="one-session valuation carry refused"):
        layer._log_audit("ACTION", {"security_id": SID, "utc": clock(DAY, 17).isoformat()})


def test_repeated_close_read_must_match_exact_fresh_capture(layer):
    layer.at(PREVIOUS)
    symbol = NS(id=SID)
    held, security = NS(symbol=symbol), NS(price=10)
    bar = TradeBar(symbol, 10, clock(PREVIOUS, 13))
    layer._carry_register_fresh(held, security, bar, bar.end_time)
    security.price, bar.price = 11, Fraction(11)
    with pytest.raises(ValueError, match="held RAW price/cache parity refused"):
        layer._carry_nav_mark(held, security, bar, layer.utc_time, PREVIOUS)


@pytest.mark.parametrize("arm", old_bundle.ARMS)
def test_any_carried_nav_defers_whole_rebalance_without_prices_or_orders(layer, arm):
    held, security, bar = source(layer)
    layer._config["arm"] = arm
    layer.at(DAY)
    assert layer._carry_capture(held, security, bar, clock(DAY, 16), layer.utc_time)
    layer._log_audit("NAV", nav(DAY, bar.end_time))
    layer.at(NEXT, hour=9, minute=20)
    layer._prior_close_day = date.fromisoformat(DAY)
    layer._target_weights = layer._targets = {"A": Fraction(1, 10), "ZERO": Fraction(0)}
    assert layer._carry_defer_rebalance(NEXT, {SID: 5}, {})
    receipt = layer.records[-1][1]
    assert receipt["marks"] == {}
    assert receipt["prior_nav"] == 150
    assert receipt["planned"] == [{"security_id": sid, "requested": None, "submitted": 0,
                                  "reason": "valuation_carry_deferred"} for sid in ("A", SID)]
    assert ("zero_weight_selected_count" in receipt) is (arm != "cap_off")
    assert layer._mark_verification_summary()["deferred_stale_trades"] == 2
    assert layer._target_weights == {"A": Fraction(1, 10), "ZERO": Fraction(0)}


def test_custom_fill_model_preserves_initializer_and_skips_context(layer):
    installed = []
    create = lambda symbol, kind: NS(symbol=symbol, type=kind, set_fill_model=installed.append)
    for symbol, kind in (("test", "equity"), ("context", "equity"), ("cash", "other")):
        assert layer._initialize_security(create(symbol, kind)) == "existing initializer"
    assert [type(model).__name__ for model in installed] == ["SyntheticManagedFillModel"]


@pytest.mark.parametrize(
    "fault",
    (None, "missing", "stale", "future", "wrong_sid", "forward", "daily", "broken_clock",
     "mid_bar_order", "zero_open", "zero_volume"),
)
def test_moo_gate_only_delegates_a_real_current_trade_bar(fault):
    now = clock(DAY, 9, 31).astimezone(NY)
    sym = NS(id=SID)
    bar = TradeBar(sym, 10, now)
    bar = {
        "missing": lambda: None,
        "stale": lambda: TradeBar(sym, 10, now - timedelta(minutes=1)),
        "future": lambda: TradeBar(sym, 10, now + timedelta(minutes=1)),
        "wrong_sid": lambda: TradeBar(NS(id="foreign"), 10, now),
        "forward": lambda: TradeBar(sym, 10, now, fill_forward=True),
    }.get(fault, lambda: bar)()
    if fault == "daily":
        bar.period = timedelta(days=1)
    elif fault == "broken_clock":
        bar.time -= timedelta(seconds=2)
    elif fault == "zero_open":
        bar.open = 0
    elif fault == "zero_volume":
        bar.volume = 0
    order_clock = clock(DAY, 9, 20) if fault != "mid_bar_order" else clock(DAY, 9, 30) + timedelta(seconds=1)
    order = NS(symbol=sym, time=order_clock)

    class EquityFillModel:
        def market_on_open_fill(self, asset, submitted):
            delegated.append((asset, submitted))
            return "unchanged native fill"

    def typed_cache(expected_type):
        assert expected_type is TradeBar
        return bar

    asset = NS(symbol=sym, local_time=now, cache=NS(get_data=typed_cache), exchange=NS(time_zone=NY))
    scope = {"TradeBar": TradeBar, "EquityFillModel": EquityFillModel, "OrderFee": NS(ZERO=0),
        "OrderEvent": lambda order, utc, fee: ("no fill", order, utc, fee), "timedelta": timedelta,
        "Extensions": NS(convert_to_utc=lambda value, _: value.astimezone(UTC))}
    delegated = []
    exec(compile(render._OPEN_FILL, "<rendered Python EquityFillModel>", "exec"), scope)
    result = scope["_CarryOpenFill"]().market_on_open_fill(asset, order)
    if fault is None:
        assert result == "unchanged native fill"
        assert delegated == [(asset, order)]
    else:
        assert result == ("no fill", order, now.astimezone(UTC), 0)
        assert delegated == []


@pytest.mark.parametrize("arm", old_bundle.ARMS)
def test_static_carry_overlays_exist_in_all_five_frozen_outputs(arm):
    sources = {name: (ROOT / name).read_bytes() for name in old_bundle.REQUIRED_SOURCES}
    files, _ = old_tests.build(sources, arm)
    result = render.render(files, arm=arm, runtime_raw=RUNTIME.read_bytes())
    changed = {"main.py", "extended_algorithm_successor.py", "comparison_20261028_algorithm.py"}
    if arm != "cap_off":
        changed.add("comparison_20261028_multi_algorithm.py")
    assert set(result) == set(files)
    assert {name for name in result if result[name] != files[name]} == changed
    assert b"class _ResourceRecoveryLayer(_ValuationCarryLayer):" in result["main.py"]
    assert b"set_fill_model(_carry_off._CarryOpenFill())" in result["main.py"]
    off = result["comparison_20261028_algorithm.py"]
    assert b"self._carry_register_fresh(held,security,last,observed)" in off
    assert b"def market_on_open_fill(self, asset, order):" in off
    assert b"self.universe_settings.fill_forward = False" in off
    assert b'fill_forward=sleeve == "SPY", extended_market_hours=sleeve == "SPY"' in off
    execution = result["extended_algorithm_successor.py"]
    assert b"fill_forward=False, extended_market_hours=False" in execution
    assert b"fill_forward=symbol == clock" in execution
    assert b"self._carry_nav_mark(held, security, last, now, day)" in execution
    driver = execution if arm == "cap_off" else result["comparison_20261028_multi_algorithm.py"]
    assert b"if self._carry_defer_rebalance(day, holdings, coverage):" in driver
    assert b"self.universe_settings.fill_forward = False" in driver
    for name in changed:
        assert 0 < len(result[name]) <= 60000
        compile(result[name], name, "exec")
