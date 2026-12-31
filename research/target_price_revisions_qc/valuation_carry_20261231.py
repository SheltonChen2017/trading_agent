"""One-session carry for private NAV accounting, with exact RAW execution custody.

The renderer inserts the class into the single-inheritance LEAN candidate.
No saved price is written to the engine or passed to the order planner.
"""
from datetime import timedelta as _CarryDelta
from fractions import Fraction as _CarryFraction

import comparison_20261028_algorithm as _carry_off
import extended_core as _carry_core

_CARRY_SCHEMA = "tpr-sid-cash-valuation-carry-v1"
_CARRY_DEFERRED = "valuation_carry_deferred"
# Decimal cash after a fractional split differs from exact ledger cash by rounding dust.
_CARRY_DUST = _CarryFraction(1, 10**6)


def _carry_fail():
    raise ValueError("one-session valuation carry refused") from None


class _ValuationCarryLayer(_CARRY_PARENT):
    def initialize(self):
        self._carry_previous = dict(zip(_carry_core.VALUATIONS[1:], _carry_core.VALUATIONS))
        self._carry_latest_fresh, self._carry_pending, self._carry_touched = {}, {}, {}
        self._carry_fresh, self._carry_split_prices = {}, {}
        self._carry_latest_nav_utc = self._carry_day = None
        self._carry_basis_symbols = set()
        self._carry_count = self._carry_sessions = self._carry_deferred = 0
        return super().initialize()

    def _initialize_security(self, security):
        result = super()._initialize_security(security)
        if security.type == _carry_off.SecurityType.EQUITY and security.symbol not in self._context_symbols:
            security.set_fill_model(_carry_off._CarryOpenFill())
        return result

    def _mark_verification_summary(self):
        return {**super()._mark_verification_summary(),
            "valuation_only_carry_count": self._carry_count,
            "valuation_only_carry_sessions": self._carry_sessions,
            "deferred_stale_trades": self._carry_deferred}

    def _carry_record_exposure_change(self, sid, clock):
        day = clock.astimezone(_carry_core.NY).date().isoformat()
        if day == self._carry_day and sid in self._carry_basis_symbols:
            _carry_fail()  # A late event invalidates the already-recorded carry.
        prior = self._carry_touched.get(sid)
        if prior is None or clock > prior:
            self._carry_touched[sid] = clock

    def on_data(self, data):
        if not self.is_warming_up:
            for event in data.symbol_changed_events.values():
                sid = str(event.symbol.id)
                if not self._quantity_ledger.get(sid) and sid not in self._carry_latest_fresh:
                    continue
                clock = self._native_clock(self.utc_time, "UTC")
                self._carry_record_exposure_change(sid, clock)
                self._log_audit("COVERAGE", {"kind": "valuation_carry_basis_change",
                    "session": clock.astimezone(_carry_core.NY).date().isoformat(),
                    "security_id": sid, "utc": clock.isoformat()})
        return super().on_data(data)

    def _log_audit(self, kind, payload):
        if kind == "ACTION" and payload.get("action") == "split":
            # The ledger's own price for the fraction, so the replay can price that cash too.
            payload = {**payload, "cash_in_lieu_price": self._carry_split_prices.pop(payload["security_id"], None)}
        if ((kind == "ACTION" or kind == "ORDER" and "order_id" in payload
                or kind == "FILL") and "security_id" in payload):
            self._carry_record_exposure_change(payload["security_id"],
                self._native_clock(_carry_off.datetime.fromisoformat(payload["utc"]), "UTC"))
        if kind == "NAV" and "record_type" not in payload:
            self._carry_record_nav(payload)
        return super()._log_audit(kind, payload)

    def _carry_close(self, held, security):
        if security.symbol != held.symbol:
            _carry_fail()
        start = _carry_off.datetime.combine(self.time.date(), _carry_off.time())
        return self._native_clock(security.exchange.hours.get_next_market_close(start, False),
            "America/New_York")

    def _carry_register_fresh(self, held, security, last, observed):
        sid = str(held.symbol.id)
        if (sid in self._carry_fresh or sid in self._carry_pending
                or self._native_clock(last.time, "America/New_York") + _CarryDelta(minutes=1) != observed):
            _carry_fail()
        price = _carry_core.native_fraction(last.price)
        if price <= 0 or price != _carry_core.native_fraction(security.price):
            _carry_fail()
        self._carry_fresh[sid] = observed, price

    def _carry_capture(self, held, security, last, close, now):
        """Only a missing fresh mark may enter the bounded valuation rule."""
        current = now.astimezone(_carry_core.NY).date().isoformat()
        prior_day = self._carry_previous.get(current)
        sid = str(held.symbol.id)
        prior = self._carry_latest_fresh.get(sid)
        origin = self._carry_latest_nav_utc
        if (prior_day is None or prior is None or prior["session"] != prior_day or origin is None
                or self._prior_close_day is None or self._prior_close_day.isoformat() != prior_day
                or sid in self._carry_basis_symbols
                or sid in self._warning_ids or sid in self._delisted_ids
                or close.astimezone(_carry_core.NY).date().isoformat() != current
                or close > now or self.time.date().isoformat() != current):
            return False
        touched = self._carry_touched.get(sid)
        custody = self._custody_since.get(sid)
        mark = prior["clock"]
        if (touched is not None and touched >= origin or custody is None or custody > mark
                or mark.astimezone(_carry_core.NY).date().isoformat() != prior_day or mark > origin):
            return False
        quantity = _carry_core.native_fraction(held.quantity)
        price = prior["price"]
        if (quantity <= 0 or quantity.denominator != 1 or quantity != prior["quantity"]
                or quantity != self._quantity_ledger.get(sid) or price <= 0
                or price != _carry_core.native_fraction(security.price)
                or _carry_core.native_fraction(held.holdings_value) != quantity * price):
            return False

        if last is not None:
            if (not isinstance(last, _carry_off.TradeBar) or last.symbol != held.symbol
                    or last.period != _CarryDelta(minutes=1)
                    or type(last.is_fill_forward) is not bool
                    or price != _carry_core.native_fraction(last.price)):
                return False
            observed = self._native_clock(last.end_time, "America/New_York")
            if (observed > close or observed < mark
                    or observed.astimezone(_carry_core.NY).date().isoformat() not in (prior_day, current)
                    or self._native_clock(last.time, "America/New_York") + _CarryDelta(minutes=1) != observed
                    or not last.is_fill_forward and observed != mark):
                return False
        if not self._carry_no_order_for(held.symbol):
            return False
        self._carry_pending[sid] = prior
        return True

    def _carry_no_order_for(self, symbol):
        opened = list(self.transactions.get_open_orders())
        if len(opened) > 100000 or any(not isinstance(row, _carry_off.Order) for row in opened):
            _carry_fail()
        return all(row.symbol != symbol for row in opened)

    def _carry_nav_mark(self, held, security, last, now, day):
        sid = str(held.symbol.id)
        prior = self._carry_pending.get(sid)
        if prior is not None:
            if not self._carry_capture(held, security, last, self._carry_close(held, security), now):
                _carry_fail()
            return prior["clock"], prior["price"]
        if (not isinstance(last, _carry_off.TradeBar) or last.symbol != held.symbol
                or last.is_fill_forward is not False or last.period != _CarryDelta(minutes=1)):
            raise ValueError("held RAW native closing mark missing")
        clock = self._native_clock(last.end_time, "America/New_York")
        if clock > now or clock.astimezone(_carry_core.NY).date().isoformat() != day:
            raise ValueError("held RAW closing mark stale/future")
        price = _carry_core.native_fraction(security.price)
        if (price <= 0 or price != _carry_core.native_fraction(last.price)
                or self._carry_fresh.get(sid) != (clock, price)):
            raise ValueError("held RAW price/cache parity refused")
        return clock, price

    def _carry_record_nav(self, row):
        day = row["session"]
        prior_day = self._carry_previous.get(day)
        now = self._native_clock(self.utc_time, "UTC")
        holdings = {item["security_id"]: item for item in row["holdings"]}
        marks = {item["security_id"]: item for item in row["raw_marks"]}
        pending = self._carry_pending
        if (set(holdings) != set(marks) or set(pending) & set(self._carry_fresh)
                or set(pending) | set(self._carry_fresh) != set(marks)):
            _carry_fail()
        if pending and (row["position_ledger_mismatches"] != 0
                or row["holdings_value_residual"] != 0
                or _carry_core.native_fraction(row["cash_ledger_residual"]) > _CARRY_DUST
                or _carry_core.native_fraction(row["nav_ledger_residual"]) > _CARRY_DUST
                or row["risk_within_unlevered_account"] is not True):
            _carry_fail()
        for sid, prior in sorted(pending.items()):
            touched = self._carry_touched.get(sid)
            if (touched is not None and touched >= self._carry_latest_nav_utc
                    or prior["session"] != prior_day or marks[sid]["price"] != prior["price"]
                    or marks[sid]["mark_utc"] != prior["clock"].isoformat()
                    or holdings[sid]["quantity"] != prior["quantity"]):
                _carry_fail()
            self._evidence.require_binding()
            super()._log_audit("NAV", {"record_type": "valuation_only_carry", "schema": _CARRY_SCHEMA,
                "session": day, "security_id": sid, "prior_session": prior_day,
                "prior_mark_utc": prior["clock"].isoformat(), "price": prior["price"],
                "project_id": self.project_id, "job_id": self.algorithm_id,
                "config_sha256": self._evidence._config_hash, "policy_sha256": self._config["policy_sha256"],
                "calendar_sha256": self._config["calendar_sha256"],
                "source_template_closure_sha256": self._config["source_template_closure_sha256"]})
        self._carry_count += len(pending)
        self._carry_sessions += int(bool(pending))
        self._carry_day = day if pending else None
        self._carry_basis_symbols = set(pending)
        self._carry_latest_nav_utc = now
        # The next session can only borrow a fresh mark from this NAV. A
        # carried mark is deliberately dropped from the source map.
        self._carry_latest_fresh = {sid: {"session": day, "price": item["price"],
            "clock": _carry_off.datetime.fromisoformat(item["mark_utc"]),
            "quantity": holdings[sid]["quantity"]}
            for sid, item in marks.items() if sid not in pending}
        self._carry_pending, self._carry_fresh = {}, {}
        self._carry_touched = {sid: clock for sid, clock in self._carry_touched.items() if clock >= now}

    def _carry_defer_rebalance(self, day, holdings, coverage):
        prior_day = self._carry_previous.get(day)
        if self._carry_day is None or self._carry_day != prior_day:
            return False
        cutoff = _carry_core._clock(_carry_core.CUTOFF_BY_DAY[day]).astimezone(_carry_core.NY).date()
        if self._prior_close_day != cutoff or cutoff.isoformat() != prior_day:
            _carry_fail()
        coverage["prior_mark_inputs_sha256"] = self._digest([(sid, None) for sid in sorted(self._targets)])
        coverage["prior_mark_session"] = prior_day
        coverage["prior_mark_sleeve_sha256"] = _carry_core.sleeve_mark_hashes(coverage, {})
        self._log_audit("COVERAGE", coverage)
        sids = set(holdings) | {sid for sid, target in self._target_weights.items() if target > 0}
        deferred = [{"security_id": sid, "requested": None, "submitted": 0, "reason": _CARRY_DEFERRED}
            for sid in sorted(sids)]
        plan = {"session": day, "planned": deferred, "prior_nav": self._prior_close_nav,
            "settled_cash": _carry_core.native_fraction(self.portfolio.cash), "marks": {}}
        if self._config["arm"] != "cap_off":
            plan["zero_weight_selected_count"] = sum(value == 0 for value in self._target_weights.values())
        self._log_audit("ORDER", plan)
        self._carry_deferred += len(deferred)
        for _ in deferred:
            self._reason(_CARRY_DEFERRED)
        return True
