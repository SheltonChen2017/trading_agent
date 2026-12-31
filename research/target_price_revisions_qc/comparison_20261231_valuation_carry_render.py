"""Static source overlay for the approved one-session valuation carry."""

import ast

_MAX_CLOUD_BYTES = 60000
_MAIN = "main.py"
_OFF = "comparison_20261028_algorithm.py"
_MULTI = "comparison_20261028_multi_algorithm.py"
_EXECUTION = "extended_algorithm_successor.py"
_CORE = "extended_core.py"


class CarryRenderRefusal(ValueError):
    """Refusal of a changed predecessor source shape."""


def _fail():
    raise CarryRenderRefusal("valuation carry source overlay refused") from None


def _replace(text, old, new):
    if text.count(old) != 1:
        _fail()
    return text.replace(old, new, 1)


def _data(text):
    raw = text.encode("ascii")
    if not 0 < len(raw) <= _MAX_CLOUD_BYTES:
        _fail()
    ast.parse(text)
    return raw


def _without_comment_lines(text):
    """Drop whole-line comments only; the parsed program must stay identical."""
    slim = "\n".join(line for line in text.split("\n") if not line.lstrip().startswith("#"))
    if ast.dump(ast.parse(slim)) != ast.dump(ast.parse(text)):
        _fail()
    return slim


_SPLIT_CASH = "                    self._cash_ledger += remainder * price\n"
_DIGEST_STATE = '        self._sid_cash_state = {"guard_calls": 0, "masked_decisions": 0,\n'
_DIGEST_ID = """        sid = _sid_cash_id(sid)
        try:
"""
_DIGEST_SYMBOL = """        sid = _sid_cash_id(str(symbol.id))
        try:
"""
_KNOWN_DIGEST = """        if sid in self._sid_cash_digests:
            return self._sid_cash_digests[sid]
        try:
"""
_DIGEST_RESULT = "        return _sid_cash_text_digest(sid)\n"
_NEW_DIGEST_RESULT = """        self._sid_cash_digests[sid] = _sid_cash_text_digest(sid)
        return self._sid_cash_digests[sid]
"""
_END = """    def on_end_of_algorithm(self):
        self._sid_cash_native_history()
"""
_NEW_END = """    def _sid_cash_retain_refused_journal(self):
        try:
            self._log_audit("COVERAGE", {"kind": "sid_cash_native_history_refused"})
            pointer = self._evidence.export(self.object_store)
            self.log("CMP28_REFUSED_EVIDENCE_INDEX " + _carry_core.exact_json(pointer))
        except Exception:
            pass

    def on_end_of_algorithm(self):
        try:
            self._sid_cash_native_history()
        except Exception:
            self._sid_cash_retain_refused_journal()
            raise
"""


def _terminal_and_digest_hooks(text):
    """Keep a refused run's journal, and hash each fixed native identity once."""
    text = _replace(text, _DIGEST_STATE, "        self._sid_cash_digests = {}\n" + _DIGEST_STATE)
    for old in (_DIGEST_ID, _DIGEST_SYMBOL):
        text = _replace(text, old, old.replace("        try:\n", _KNOWN_DIGEST))
    text = _replace(text, _DIGEST_RESULT, _NEW_DIGEST_RESULT)
    return _replace(text, _END, _NEW_END)


def _main(raw, runtime, *, arm):
    module, cls = ("comparison_20261028_algorithm", "ComparisonOffAlgorithm") if arm == "cap_off" else (
        "comparison_20261028_multi_algorithm", "ComparisonMultiAlgorithm")
    text = raw.decode("ascii")
    anchor = f"import {module} as candidate\n\nclass _ResourceRecoveryLayer(candidate.{cls}):"
    alias = "class _ValuationCarryLayer(_CARRY_PARENT):"
    if runtime.count(alias) != 1:
        _fail()
    runtime = runtime.replace(alias, f"class _ValuationCarryLayer(candidate.{cls}):", 1)
    replacement = f"import {module} as candidate\n\n" + runtime.rstrip() + (
        "\n\n\nclass _ResourceRecoveryLayer(_ValuationCarryLayer):")
    text = _replace(text, anchor, replacement)
    text = _replace(text, "\ndel _ResourceRecoveryLayer\n", "\ndel _ResourceRecoveryLayer, _ValuationCarryLayer\n")
    return _without_comment_lines(_terminal_and_digest_hooks(text))


_OLD_DAILY = '''                    last = security.get_last_data()
                    if not isinstance(last, TradeBar) or last.is_fill_forward is not False or last.period != timedelta(minutes=1):
                        raise MarkCorroborationRefused("not_real_minute_trade_bar")
                    session_start = datetime.combine(self.time.date(),time())
                    close = self._native_clock(security.exchange.hours.get_next_market_close(session_start,False),"America/New_York")
                    observed = self._native_clock(last.end_time,"America/New_York")
                    now = self._native_clock(self.utc_time,"UTC")
                    if (observed.astimezone(NY).date() != self.time.date() or close.astimezone(NY).date() != self.time.date()
                            or observed > close or close > now):
                        raise MarkCorroborationRefused("minute_or_native_close_wrong_day_or_future")
'''

_NEW_DAILY = '''                    last = security.get_last_data()
                    session_start = datetime.combine(self.time.date(),time())
                    close = self._native_clock(security.exchange.hours.get_next_market_close(session_start,False),"America/New_York")
                    now = self._native_clock(self.utc_time,"UTC")
                    if (last is None or isinstance(last, TradeBar) and last.is_fill_forward is True):
                        if self._carry_capture(held,security,last,close,now):
                            continue
                        raise MarkCorroborationRefused("not_real_minute_trade_bar")
                    if not isinstance(last, TradeBar) or last.is_fill_forward is not False or last.period != timedelta(minutes=1):
                        raise MarkCorroborationRefused("not_real_minute_trade_bar")
                    if last.symbol != held.symbol:
                        raise MarkCorroborationRefused("native_raw_config_unproven")
                    observed = self._native_clock(last.end_time,"America/New_York")
                    if (observed.astimezone(NY).date() != self.time.date() or close.astimezone(NY).date() != self.time.date()
                            or observed > close or close > now):
                        if (observed.astimezone(NY).date() < self.time.date()
                                and self._carry_capture(held,security,last,close,now)):
                            continue
                        raise MarkCorroborationRefused("minute_or_native_close_wrong_day_or_future")
'''

_OLD_NAV = '''            if not isinstance(last, TradeBar):
                raise ValueError("held RAW native closing mark missing")
            mark_clock = self._native_clock(last.end_time, "America/New_York")
            if mark_clock > now or mark_clock.astimezone(NY).date().isoformat() != day:
                raise ValueError("held RAW closing mark stale/future")
            price = native_fraction(security.price)
            if price <= 0 or price != native_fraction(last.price):
                raise ValueError("held RAW price/cache parity refused")
'''

_OLD_HOLDINGS = '''            holdings[sid] = int(quantity)
        marks = {}
'''
_NEW_HOLDINGS = '''            holdings[sid] = int(quantity)
        if self._carry_defer_rebalance(day, holdings, coverage):
            return
        marks = {}
'''

_OLD_PRIOR = '''        bars = list(self.history[TradeBar](symbol, 3, Resolution.DAILY,
            data_normalization_mode=DataNormalizationMode.RAW))
        bars = [bar for bar in bars if bar.end_time < self.time
'''

_NEW_PRIOR = '''        bars = list(self.history[TradeBar](symbol, 3, Resolution.DAILY,
            fill_forward=False, extended_market_hours=False, data_normalization_mode=DataNormalizationMode.RAW))
        if len(bars) > 3 or any(not isinstance(bar, TradeBar) or bar.symbol != symbol
                or bar.is_fill_forward is not False for bar in bars):
            raise ValueError("prior RAW history representation refused")
        bars = [bar for bar in bars if bar.end_time < self.time
'''


_OPEN_FILL = """
class _CarryOpenFill(EquityFillModel):
    def market_on_open_fill(self, asset, order):
        # Use the same typed native cache as the minute EquityFillModel.
        local = asset.local_time
        bar = asset.cache.get_data(TradeBar)
        utc = Extensions.convert_to_utc(local, asset.exchange.time_zone)
        if (not isinstance(bar, TradeBar) or bar.symbol != asset.symbol or bar.symbol != order.symbol
                or bar.is_fill_forward is not False or bar.period != timedelta(minutes=1)
                or bar.time + bar.period != bar.end_time or bar.end_time != local
                or bar.open <= 0 or bar.volume <= 0
                or order.time > Extensions.convert_to_utc(bar.time, asset.exchange.time_zone)):
            return OrderEvent(order, utc, OrderFee.ZERO)
        return super().market_on_open_fill(asset, order)
"""


def _without_stock_fill_forward(source, *, label):
    resolution = "        self.universe_settings.resolution = Resolution.MINUTE\n"
    source = _replace(source, resolution, resolution + "        self.universe_settings.fill_forward = False\n")
    source = _replace(source, f'Resolution.MINUTE, extended_market_hours={label} == "SPY",',
        f'Resolution.MINUTE, fill_forward={label} == "SPY", extended_market_hours={label} == "SPY",')
    return source


def render(files, *, arm, runtime_raw):
    """Apply the fixed carry and execution hooks to the predecessor source."""
    try:
        if (arm not in ("cap_off", "cap_tilt_50", "cap_tilt_100", "cap_tilt_200", "pure_tpr")
                or type(files) is not dict or type(runtime_raw) is not bytes):
            _fail()
        result = dict(files)
        result[_MAIN] = _data(_main(files[_MAIN], runtime_raw.decode("ascii"), arm=arm))
        off = _without_stock_fill_forward(files[_OFF].decode("ascii"), label="sleeve")
        off = _replace(off, _OLD_DAILY, _NEW_DAILY)
        off = _replace(off, "class ComparisonOffAlgorithm(", _OPEN_FILL.strip() + "\n\n\nclass ComparisonOffAlgorithm(")
        proof = "                        self._corroborate_raw_daily_close(held,security,last,close,observed,now)\n"
        result[_OFF] = _data(_replace(off, proof, proof +
            "                    self._carry_register_fresh(held,security,last,observed)\n"))
        execution = _replace(files[_EXECUTION].decode("ascii"), _OLD_NAV,
            "            mark_clock, price = self._carry_nav_mark(held, security, last, now, day)\n")
        execution = _without_stock_fill_forward(execution, label="etf")
        execution = _replace(execution, "self.add_security(symbol, Resolution.MINUTE, fill_forward=True,",
            "self.add_security(symbol, Resolution.MINUTE, fill_forward=symbol == clock,")
        execution = _replace(execution, _OLD_PRIOR, _NEW_PRIOR)
        result[_EXECUTION] = _data(_replace(execution, _OLD_HOLDINGS, _NEW_HOLDINGS))
        result[_CORE] = _data(_replace(files[_CORE].decode("ascii"), _SPLIT_CASH,
            _SPLIT_CASH + "                    self._carry_split_prices[key[0]] = price\n"))
        if arm != "cap_off":
            multi = _without_stock_fill_forward(files[_MULTI].decode("ascii"), label="sleeve")
            result[_MULTI] = _data(_replace(multi, _OLD_HOLDINGS, _NEW_HOLDINGS))
        return result
    except (KeyError, AttributeError, UnicodeError, SyntaxError):
        _fail()
