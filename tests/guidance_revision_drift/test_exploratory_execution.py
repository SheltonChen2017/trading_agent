"""Invented observations only: local order/cash execution, never market outcomes."""
from __future__ import annotations

from dataclasses import replace
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal, localcontext
import json
import re
import unittest
from zoneinfo import ZoneInfo

from research.guidance_revision_drift.execution_contract import default_contract
from research.guidance_revision_drift.exploratory_execution import (
    ExploratoryExecutionError, LiquidityReference, LocalCorporateAction, LocalExecutionAdapter,
    MatchedSpyBudgetLedger,
)
from research.guidance_revision_drift.exploratory_market import (
    attach_first_rate_minutes, decode_alpaca_quote_pages,
)
from research.guidance_revision_drift.firstrate import parse_line, reconcile_records
from research.guidance_revision_drift.historical_market import instant_ns
from research.guidance_revision_drift.input_contracts import InputError
from research.guidance_revision_drift.research_reference import CalendarInput

NY = ZoneInfo('America/New_York')
D = Decimal
DAYS = (date(2024, 5, 24), date(2024, 5, 28), date(2024, 5, 29), date(2024, 5, 30))
SEC = 'INVENTED-SEC'
SOURCE = 'a' * 64


def at(day=DAYS[0], hour=10, minute=0, second=0):
    return datetime.combine(day, time(hour, minute, second), NY).astimezone(timezone.utc)


def stamp(value):
    return value.isoformat().replace('+00:00', 'Z')


def calendar(days=DAYS):
    return CalendarInput.from_dict({'schema': 'gdr.research-calendar.v1', 'calendar_id': 'INVENTED-EXECUTION-CALENDAR',
        'source_sha256': SOURCE, 'covered_from': days[0].isoformat(), 'covered_through': days[-1].isoformat(),
        'sessions': [{'date': day.isoformat(), 'open_utc': stamp(at(day, 9, 30)),
                      'close_utc': stamp(at(day, 16))} for day in days]})


def liquidity(day=DAYS[0], security=SEC, adv='10000000', known=None):
    return LiquidityReference(security, day, known or at(day, 9, 59), D(adv), SOURCE)


def book(*, day=DAYS[0], cash='10000', mode='base', sleeve='strategy', positions=None, settlement_days=DAYS):
    return LocalExecutionAdapter(calendar=calendar(),
        contract=default_contract(settlement_days, calendar_source_sha256=SOURCE),
        settled_cash=D(cash), at=at(day, 9, 30), mode=mode, sleeve=sleeve, positions=positions)


def market(*, day=DAYS[0], price='10', volume=10000, security=SEC, symbol='INVENTED',
           role='stock', minutes=(0, 1, 2), conditions=('R',), allow_unknown=False,
           quotes=None, calendar_input=None, capture_bounds=None):
    session = next(row for row in (calendar_input or calendar()).sessions if row.session_date == day)
    if quotes is None:
        quotes = [{'t': stamp(at(day, minute=minute, second=59)), 'bx': 'N', 'bp': price,
                   'bs': 100, 'ap': price, 'as': 100, 'ax': 'N', 'c': list(conditions), 'z': 'A'}
                  for minute in minutes]
    text = json.dumps({'symbol': symbol, 'quotes': quotes, 'next_page_token': None})
    # Invented exact provider number lexemes; never introduce binary floats.
    text = re.sub(r'"(bp|ap)": "(-?[0-9]+(?:\.[0-9]+)?)"', r'"\1": \2', text)
    raw = text.encode()
    paired = decode_alpaca_quote_pages((raw,), security_id=security, symbol=symbol, role=role,
        session=session, allow_unknown_conditions=allow_unknown,
        assumption_sha256='b' * 64 if allow_unknown else None,
        capture_start_ns=capture_bounds[0] if capture_bounds else instant_ns(session.open_utc),
        capture_end_ns=capture_bounds[1] if capture_bounds else instant_ns(session.close_utc))
    rows = [parse_line(f'{day.isoformat()} 10:{minute:02d}:00,{price},{price},{price},{price},{volume}'.encode(),
        source_id='INVENTED-RAW-MINUTES', member=f'{symbol}_full_1min_UNADJUSTED.txt',
        line_number=index + 1, symbol=symbol, kind='minute') for index, minute in enumerate(minutes)]
    return attach_first_rate_minutes(paired, reconcile_records(rows).accepted)


def submit(adapter, *, identity='ORDER1', side='buy', quantity=250, limit='11', day=DAYS[0],
           security=SEC, symbol='INVENTED', adv='10000000', when=None):
    return adapter.submit(order_id=identity, security_id=security, symbol=symbol, side=side,
        quantity=quantity, submitted_at=when or at(day), liquidity=liquidity(day, security, adv),
        limit=D(limit) if limit is not None else None)


class ExploratoryExecutionTests(unittest.TestCase):
    def test_submitted_order_and_caller_liquidity_are_detached_from_account_state(self):
        for target in ('supplied_liquidity', 'returned_order', 'replayed_order'):
            with self.subTest(target=target):
                adapter = book()
                supplied = liquidity()
                fields = dict(order_id='ORDER1', security_id=SEC, symbol='INVENTED', side='buy',
                    quantity=10, submitted_at=at(), liquidity=supplied, limit=D('11'))
                returned = adapter.submit(**fields)
                if target == 'replayed_order':
                    returned = adapter.submit(**fields)
                before = adapter.snapshot()
                if target == 'supplied_liquidity':
                    object.__setattr__(supplied, 'adv20_dollars', D('100000000000'))
                else:
                    object.__setattr__(returned, 'remaining', 1000)
                    object.__setattr__(returned.liquidity, 'adv20_dollars', D('100000000000'))
                self.assertEqual(adapter.snapshot(), before)
                self.assertEqual(adapter.process('ORDER1', market(), callback_at=at(minute=1)).quantity, 10)

    def test_cancellation_and_fill_returns_cannot_rewrite_account_history(self):
        for transition in ('request', 'request_retry', 'ack', 'ack_retry', 'fill'):
            with self.subTest(transition=transition):
                adapter = book()
                submit(adapter, quantity=10)
                if transition == 'fill':
                    returned = adapter.process('ORDER1', market(), callback_at=at(minute=1))
                else:
                    returned = adapter.request_cancel('ORDER1', at(second=1))
                    if transition == 'request_retry':
                        returned = adapter.request_cancel('ORDER1', at(second=1))
                    elif transition.startswith('ack'):
                        returned = adapter.acknowledge_cancel('ORDER1', at(second=2))
                        if transition == 'ack_retry':
                            returned = adapter.acknowledge_cancel('ORDER1', at(second=2))
                before = adapter.snapshot()
                if transition == 'fill':
                    object.__setattr__(returned, 'notional', D('0'))
                else:
                    object.__setattr__(returned, 'status', 'open')
                    object.__setattr__(returned, 'remaining', 1000)
                self.assertEqual(adapter.snapshot(), before)

    def test_matched_SPY_ledger_detaches_registered_fill_inputs(self):
        for target in ('strategy', 'benchmark'):
            with self.subTest(target=target):
                strategy = book()
                submit(strategy, quantity=100)
                source = strategy.process('ORDER1', market(), callback_at=at(minute=1))
                benchmark = book(sleeve='benchmark')
                submit(benchmark, identity='SPYBUY', security='SPY-SEC', symbol='SPY', quantity=100,
                    limit='6', when=at(minute=1))
                spy = benchmark.process('SPYBUY', market(security='SPY-SEC', symbol='SPY',
                    role='benchmark', price='5'), callback_at=at(minute=2))
                matched = MatchedSpyBudgetLedger()
                matched.register_strategy_buy(source)
                matched.record_spy_buy(source.fill_id, spy)
                original = replace(source if target == 'strategy' else spy)
                before = matched.snapshot()
                object.__setattr__(source if target == 'strategy' else spy, 'fee', D('3'))
                self.assertEqual(matched.snapshot(), before)
                if target == 'strategy':
                    matched.register_strategy_buy(original)
                    with self.assertRaisesRegex(ExploratoryExecutionError, 'conflicting_source_fill_budget_replay'):
                        matched.register_strategy_buy(source)
                else:
                    matched.record_spy_buy(source.fill_id, original)
                    with self.assertRaisesRegex(ExploratoryExecutionError, 'SPY_fill_reused_or_changed'):
                        matched.record_spy_buy(source.fill_id, spy)
                self.assertEqual(matched.snapshot(), before)

    def test_no_submission_quote_or_unclosed_minute_fill(self):
        adapter = book()
        submit(adapter)
        before = adapter.snapshot()
        for callback in (at(), at(second=30)):
            with self.subTest(callback=callback), self.assertRaises(InputError):
                adapter.process('ORDER1', market(), callback_at=callback)
            self.assertEqual(adapter.snapshot(), before)
        old_quote = [{'t': stamp(at()), 'bx': 'N', 'bp': '10', 'bs': 100,
                      'ap': '10', 'as': 100, 'ax': 'N', 'c': ['R'], 'z': 'A'}]
        with self.assertRaises(InputError):
            adapter.process('ORDER1', market(quotes=old_quote), callback_at=at(minute=1))
        self.assertEqual(adapter.snapshot(), before)

    def test_fresh_quote_cannot_fill_beyond_actual_capture_interval(self):
        adapter = book()
        submit(adapter, quantity=200)
        quote = {'t': stamp(at(minute=1)), 'bx': 'N', 'bp': '10', 'bs': 100,
                 'ap': '10', 'as': 100, 'ax': 'N', 'c': ['R'], 'z': 'A'}
        # A later FirstRate minute cannot extend the Alpaca capture interval.
        # The documented request end is inclusive; exact-end selection is
        # allowed, but a later minute/age-60s quote cannot extend coverage.
        observed = market(quotes=[quote], minutes=(0, 1),
            capture_bounds=(instant_ns(at(DAYS[0], 9, 59)), instant_ns(at(minute=1))))
        self.assertEqual(adapter.process('ORDER1', observed, callback_at=at(minute=1)).quantity, 100)
        before = adapter.snapshot()
        with self.assertRaisesRegex(InputError, 'capture'):
            adapter.process('ORDER1', observed, callback_at=at(minute=2))
        self.assertEqual(adapter.snapshot(), before)
        self.assertEqual(before['orders'][0]['remaining'], 100)

    def test_exact_base_stress_quote_side_impact_and_buy_limit(self):
        base, stress = book(), book(mode='stress')
        for adapter in (base, stress):
            submit(adapter, quantity=10, limit='10.01')
        fill = base.process('ORDER1', market(), callback_at=at(minute=1))
        self.assertEqual(fill.price, D('10.0050'))
        self.assertEqual(fill.fee, D('1'))
        self.assertIsNone(stress.process('ORDER1', market(), callback_at=at(minute=1)))
        self.assertEqual(stress.snapshot()['orders'][0]['remaining'], 10)
        selling = book(mode='stress', positions={SEC: 10})
        submit(selling, side='sell', quantity=10, limit=None)
        sale = selling.process('ORDER1', market(), callback_at=at(minute=1))
        self.assertEqual(sale.price, D('9.9850'))
        self.assertEqual(sale.fee, D('2'))

    def test_dollar_ADV_daily_cap_shared_between_orders_exact_whole_shares(self):
        adapter = book()
        submit(adapter, identity='A', quantity=50, adv='1000000')
        submit(adapter, identity='B', quantity=60, adv='1000000')
        first = adapter.process('A', market(), callback_at=at(minute=1))
        second = adapter.process('B', market(), callback_at=at(minute=1))
        self.assertEqual((first.quantity, second.quantity), (50, 49))
        self.assertEqual(first.notional + second.notional, D('990.495'))
        self.assertIsNone(adapter.process('B', market(), callback_at=at(minute=2)))
        self.assertEqual(adapter.snapshot()['positions'][SEC], 99)

    def test_one_percent_minute_cap_is_shared_not_reused_per_order(self):
        adapter = book()
        submit(adapter, identity='A', quantity=70)
        submit(adapter, identity='B', quantity=70)
        first = adapter.process('A', market(), callback_at=at(minute=1))
        second = adapter.process('B', market(), callback_at=at(minute=1))
        self.assertEqual((first.quantity, second.quantity), (70, 30))
        self.assertEqual(adapter.snapshot()['positions'][SEC], 100)

    def test_cumulative_fee_minimum_once_across_partials_and_callback_replay(self):
        adapter = book()
        submit(adapter, quantity=250)
        fills = [adapter.process('ORDER1', market(), callback_at=at(minute=i)) for i in (1, 2, 3)]
        self.assertEqual([fill.quantity for fill in fills], [100, 100, 50])
        self.assertEqual([fill.fee for fill in fills], [D('1'), D('0'), D('0.25')])
        state = adapter.snapshot()
        self.assertEqual(state['settled_cash'], '7497.5')
        self.assertEqual(state['reserved_cash'], '0')
        self.assertEqual(state['orders'][0]['status'], 'filled')
        self.assertIsNone(adapter.process('ORDER1', market(), callback_at=at(minute=1)))
        self.assertEqual(adapter.snapshot(), state)
        with self.assertRaisesRegex(ExploratoryExecutionError, 'conflicting_market_callback_replay'):
            adapter.process('ORDER1', market(price='11'), callback_at=at(minute=1))
        self.assertEqual(adapter.snapshot(), state)
        stress = book(mode='stress')
        submit(stress, quantity=500)
        observations = market(minutes=(0, 1, 2, 3, 4))
        stress_fees = [stress.process('ORDER1', observations, callback_at=at(minute=i)).fee for i in range(1, 6)]
        self.assertEqual(stress_fees, [D('2'), D('0'), D('0'), D('0'), D('0.5')])

    def test_cancel_request_can_race_fill_until_ack_partial_history_retained(self):
        adapter = book()
        submit(adapter)
        adapter.request_cancel('ORDER1', at(second=30))
        self.assertEqual(adapter.process('ORDER1', market(), callback_at=at(minute=1)).quantity, 100)
        adapter.acknowledge_cancel('ORDER1', at(minute=1))
        self.assertIsNone(adapter.process('ORDER1', market(), callback_at=at(minute=2)))
        state = adapter.snapshot()
        self.assertEqual(state['orders'][0]['status'], 'cancelled')
        self.assertEqual(state['orders'][0]['remaining'], 150)
        self.assertEqual(state['orders'][0]['filled_quantity'], 100)
        self.assertEqual(state['orders'][0]['fees_paid'], '1')
        self.assertEqual(state['reserved_cash'], '0')
        self.assertEqual(len(state['fills']), 1)
        adapter.request_cancel('ORDER1', at(second=30))
        adapter.acknowledge_cancel('ORDER1', at(minute=1))
        self.assertEqual(adapter.snapshot(), state)

    def test_pending_buy_reservations_and_sell_reservations_cannot_be_reused(self):
        adapter = book(cash='101', positions={SEC: 10})
        submit(adapter, identity='BUY', quantity=10, limit='10')
        with self.assertRaisesRegex(ExploratoryExecutionError, 'settled_cash'):
            submit(adapter, identity='BUY2', quantity=1, limit='10')
        submit(adapter, identity='SELL', side='sell', quantity=10, limit=None)
        with self.assertRaisesRegex(ExploratoryExecutionError, 'unreserved_position'):
            submit(adapter, identity='SELL2', side='sell', quantity=1, limit=None)
        adapter.request_cancel('SELL', at(second=1))
        with self.assertRaisesRegex(ExploratoryExecutionError, 'unreserved_position'):
            submit(adapter, identity='SELL2', side='sell', quantity=1, limit=None, when=at(second=1))
        adapter.acknowledge_cancel('SELL', at(second=2))
        submit(adapter, identity='SELL2', side='sell', quantity=1, limit=None, when=at(second=2))

    def test_t2_sale_proceeds_unspendable_until_supplied_settlement_observation(self):
        adapter = book(cash='0', positions={SEC: 50})
        submit(adapter, side='sell', quantity=50, limit=None)
        fill = adapter.process('ORDER1', market(), callback_at=at(minute=1))
        self.assertEqual(fill.settlement_on, DAYS[2])
        self.assertEqual(adapter.snapshot()['settled_cash'], '0')
        self.assertEqual(adapter.snapshot()['receivables'][0]['amount'], '498.75')
        adapter.advance_to(at(DAYS[1], 9, 30))
        self.assertEqual(adapter.snapshot()['settled_cash'], '0')
        before = adapter.snapshot()
        with self.assertRaisesRegex(ExploratoryExecutionError, 'settled_cash'):
            submit(adapter, identity='REUSE', day=DAYS[1], quantity=1, limit='10')
        self.assertEqual(adapter.snapshot(), before)
        adapter.advance_to(at(DAYS[2], 9, 30))
        self.assertEqual(adapter.snapshot()['settled_cash'], '498.75')
        self.assertTrue(adapter.snapshot()['receivables'][0]['released'])
        adapter.advance_to(at(DAYS[2], 10))
        self.assertEqual(adapter.snapshot()['settled_cash'], '498.75')

    def test_t1_cutover_and_missing_settlement_tail_refuse_without_partial_state(self):
        later = book(day=DAYS[1], positions={SEC: 10})
        submit(later, day=DAYS[1], side='sell', quantity=10, limit=None)
        fill = later.process('ORDER1', market(day=DAYS[1]), callback_at=at(DAYS[1], minute=1))
        self.assertEqual(fill.settlement_on, DAYS[2])
        short = book(settlement_days=DAYS[:2])
        submit(short, quantity=10)
        before = short.snapshot()
        with self.assertRaisesRegex(InputError, 'settlement_date_not_supplied'):
            short.process('ORDER1', market(), callback_at=at(minute=1))
        self.assertEqual(short.snapshot(), before)

    def test_tiny_sale_fee_shortfall_uses_cash_never_negative_receivable(self):
        empty = book(cash='0', positions={SEC: 1})
        submit(empty, side='sell', quantity=1, limit=None)
        before = empty.snapshot()
        with self.assertRaisesRegex(ExploratoryExecutionError, 'fee_shortfall'):
            empty.process('ORDER1', market(price='0.001'), callback_at=at(minute=1))
        self.assertEqual(empty.snapshot(), before)
        funded = book(cash='2', positions={SEC: 1})
        submit(funded, side='sell', quantity=1, limit=None)
        funded.process('ORDER1', market(price='0.001'), callback_at=at(minute=1))
        self.assertEqual(funded.snapshot()['settled_cash'], '1.0009995')
        self.assertEqual(funded.snapshot()['receivables'][0]['amount'], '0')

    def test_dividend_receivable_survives_flat_position_and_unknown_payment_date(self):
        adapter = book(cash='0')
        fields = dict(receivable_id='DIVIDEND1', security_id=SEC, kind='dividend',
            quantity=10, cash_per_share=D('0.5'), entitlement_date=DAYS[0],
            payment_on=None, known_at=at(DAYS[0], 9), observed_at=at(), source_sha256=SOURCE)
        adapter.register_cash_entitlement(**fields)
        adapter.advance_to(at(DAYS[3], 16))
        state = adapter.snapshot()
        self.assertEqual(state['positions'], {})
        self.assertEqual(state['settled_cash'], '0')
        self.assertEqual(state['receivables'][0]['amount'], '5')
        self.assertEqual(state['unknown_payment_date_receivables'], 1)
        self.assertEqual(state['unresolved_receivables'], 1)
        adapter.register_cash_entitlement(**fields)
        self.assertEqual(adapter.snapshot(), state)
        with self.assertRaisesRegex(ExploratoryExecutionError, 'conflicting_cash_entitlement_replay'):
            adapter.register_cash_entitlement(**(fields | {'payment_on': DAYS[3]}))
        self.assertEqual(adapter.snapshot(), state)

    def test_explicit_dividend_payment_not_ex_date_and_no_preknowledge_credit(self):
        adapter = book(cash='0')
        fields = dict(receivable_id='DIVIDEND1', security_id=SEC, kind='dividend',
            quantity=10, cash_per_share=D('0.5'), entitlement_date=DAYS[0],
            payment_on=DAYS[2], known_at=at(DAYS[0], 9), observed_at=at(), source_sha256=SOURCE)
        adapter.register_cash_entitlement(**fields)
        adapter.advance_to(at(DAYS[1], 16))
        self.assertEqual(adapter.snapshot()['settled_cash'], '0')
        adapter.advance_to(at(DAYS[2], 9, 30))
        self.assertEqual(adapter.snapshot()['settled_cash'], '5')
        before = adapter.snapshot()
        with self.assertRaisesRegex(ExploratoryExecutionError, 'known_clock_mismatch'):
            adapter.register_cash_entitlement(**(fields | {'receivable_id': 'FUTURE',
                'observed_at': at(DAYS[2], 10), 'known_at': at(DAYS[3], 10)}))
        self.assertEqual(adapter.snapshot(), before)

    def test_fill_and_external_cash_references_stay_distinct_without_blocking_fills(self):
        for side in ('buy', 'sell'):
            identity = 'BUY1' if side == 'buy' else 'SELL1'
            fields = dict(receivable_id=identity + '_F10', security_id=SEC, kind='dividend',
                quantity=10, cash_per_share=D('0.5'), entitlement_date=DAYS[0], payment_on=None,
                known_at=at(DAYS[0], 9), source_sha256=SOURCE)
            for first in ('external', 'fill'):
                with self.subTest(side=side, first=first):
                    adapter = book(positions={SEC: 10} if side == 'sell' else None)
                    if first == 'external':
                        adapter.register_cash_entitlement(**fields, observed_at=at())
                    submit(adapter, identity=identity, side=side, quantity=10,
                           limit='11' if side == 'buy' else None)
                    # GDR-CR79-001: the matching dividend ID refused this fill
                    # at every callback, leaving a sell permanently unfilled.
                    fill = adapter.process(identity, market(), callback_at=at(minute=1))
                    self.assertEqual((fill.quantity, fill.fill_id), (10, identity + '_F10'))
                    if first == 'fill':
                        adapter.register_cash_entitlement(**fields, observed_at=at(minute=1))
                    state = adapter.snapshot()
                    self.assertEqual(state['schema'], 'gdr.exploratory-local-execution.v2')
                    receipts = {row['kind']: row['receipt_id'] for row in state['receivables']}
                    self.assertEqual(receipts['dividend'], 'action/' + identity + '_F10')
                    self.assertEqual(receipts.get('sale'), 'fill/' + identity + '_F10' if side == 'sell' else None)
                    self.assertEqual(state['cash_movements'][0]['reference'], 'fill/' + identity + '_F10')
                    self.assertEqual(state['positions'][SEC], 10 if side == 'buy' else 0)

    def test_market_open_settlement_holiday_uses_contract_service_dates_not_NYSE_dates(self):
        days = (date(2025, 11, 10), date(2025, 11, 11), date(2025, 11, 12))
        trading = calendar(days)
        contract = default_contract((days[0], days[2]), calendar_source_sha256=SOURCE)
        for trade_day in days[:2]:
            with self.subTest(trade_day=trade_day):
                adapter = LocalExecutionAdapter(calendar=trading, contract=contract,
                    settled_cash=D('0'), at=at(trade_day, 9, 30), positions={SEC: 10})
                submit(adapter, day=trade_day, side='sell', quantity=10, limit=None)
                fill = adapter.process('ORDER1', market(day=trade_day, calendar_input=trading),
                                       callback_at=at(trade_day, minute=1))
                self.assertEqual(fill.settlement_on, days[2])
                if trade_day == days[0]:
                    adapter.advance_to(at(days[1], 9, 30))
                    self.assertEqual(adapter.snapshot()['settled_cash'], '0')
                adapter.advance_to(at(days[2], 9, 30))
                self.assertEqual(adapter.snapshot()['settled_cash'], '98.95')

    def test_sell_after_entry_cutoff_and_absent_future_quotes_remain_unresolved(self):
        adapter = book(positions={SEC: 200})
        submit(adapter, side='sell', quantity=200, limit=None)
        observed = market(minutes=(5,))
        fill = adapter.process('ORDER1', observed, callback_at=at(minute=6))
        self.assertEqual(fill.quantity, 100)
        state = adapter.snapshot()
        self.assertEqual(state['orders'][0]['status'], 'open')
        self.assertEqual(state['positions'][SEC], 100)
        self.assertEqual(state['open_order_ids'], ['ORDER1'])
        with self.assertRaises(InputError):
            adapter.process('ORDER1', observed, callback_at=at(minute=7))
        self.assertEqual(adapter.snapshot(), state)

    def test_future_or_changed_ADV_clock_and_invalid_amounts_refuse(self):
        adapter = book()
        with self.assertRaises(InputError):
            adapter.submit(order_id='BAD', security_id=SEC, symbol='INVENTED', side='buy',
                quantity=10, submitted_at=at(), liquidity=liquidity(known=at(minute=1)), limit=D('11'))
        submit(adapter, identity='A', quantity=10)
        with self.assertRaisesRegex(ExploratoryExecutionError, 'daily_liquidity_reference_changed'):
            submit(adapter, identity='B', quantity=10, adv='20000000')
        for value in (True, 1.5, -1):
            with self.subTest(value=value), self.assertRaises(InputError):
                submit(adapter, identity='INVALID', quantity=value)
        with self.assertRaises(InputError):
            LocalExecutionAdapter(calendar=calendar(), contract=default_contract(DAYS, calendar_source_sha256=SOURCE),
                settled_cash=10000.0, at=at())

    def test_latest_bad_quote_identity_and_market_role_never_fall_back(self):
        adapter = book()
        submit(adapter, quantity=10)
        quotes = [{'t': stamp(at(second=30)), 'bx': 'N', 'bp': '10', 'bs': 100,
                   'ap': '10', 'as': 100, 'ax': 'N', 'c': ['R'], 'z': 'A'},
                  {'t': stamp(at(second=59)), 'bx': 'N', 'bp': '11', 'bs': 100,
                   'ap': '10', 'as': 100, 'ax': 'N', 'c': ['R'], 'z': 'A'}]
        before = adapter.snapshot()
        with self.assertRaises(InputError):
            adapter.process('ORDER1', market(quotes=quotes), callback_at=at(minute=1))
        self.assertEqual(adapter.snapshot(), before)
        with self.assertRaisesRegex(ExploratoryExecutionError, 'identity_mismatch'):
            adapter.process('ORDER1', market(security='OTHER'), callback_at=at(minute=1))
        with self.assertRaisesRegex(ExploratoryExecutionError, 'sleeve_role_mismatch'):
            adapter.process('ORDER1', market(security='SPY-SEC', symbol='SPY', role='benchmark'), callback_at=at(minute=1))
        self.assertEqual(adapter.snapshot(), before)

    def test_unknown_condition_assumption_retained_and_gates_never_promoted(self):
        adapter = book()
        submit(adapter, quantity=10)
        fill = adapter.process('ORDER1', market(conditions=('?',), allow_unknown=True), callback_at=at(minute=1))
        self.assertTrue(fill.unknown_quote_condition_assumed)
        self.assertEqual(fill.condition_assumption_sha256, 'b' * 64)
        self.assertEqual(len(fill.quote_source_sha256), 64)
        for name in ('source_execution_qualified', 'point_in_time_data', 'native_execution_verified',
                     'complete_strategy_runner', 'matched_SPY_parity_verified', 'outcomes_evaluated',
                     'backtest_ready', 'qc_access_allowed', 'broker_orders_allowed'):
            self.assertIs(adapter.snapshot()[name], False)

    def test_decimal_context_cannot_round_share_cap_price_fee_or_cash(self):
        expected = book()
        submit(expected, quantity=250)
        expected.process('ORDER1', market(), callback_at=at(minute=1))
        with localcontext() as context:
            context.prec = 3
            actual = book()
            submit(actual, quantity=250)
            actual.process('ORDER1', market(), callback_at=at(minute=1))
        self.assertEqual(actual.snapshot(), expected.snapshot())

    def test_matched_SPY_uses_independent_fills_budget_and_visible_residual(self):
        strategy = book()
        submit(strategy, quantity=100)
        source = strategy.process('ORDER1', market(), callback_at=at(minute=1))
        matched = MatchedSpyBudgetLedger()
        matched.register_strategy_buy(source)
        self.assertEqual(matched.snapshot()['entries'][0]['status'], 'unmatched')
        benchmark = book(sleeve='benchmark')
        submit(benchmark, identity='SPYBUY', security='SPY-SEC', symbol='SPY', quantity=100,
               limit='6', when=at(minute=1))
        spy = benchmark.process('SPYBUY', market(security='SPY-SEC', symbol='SPY', role='benchmark', price='5'), callback_at=at(minute=2))
        matched.record_spy_buy(source.fill_id, spy)
        state = matched.snapshot()
        self.assertEqual(state['entries'][0]['budget'], '1001.5')
        self.assertEqual(state['entries'][0]['spent'], '501.25')
        self.assertEqual(state['entries'][0]['residual_cash_budget'], '500.25')
        self.assertFalse(state['matched_SPY_parity_verified'])
        self.assertFalse(state['matched_exit_schedule_implemented'])
        matched.register_strategy_buy(source)
        matched.record_spy_buy(source.fill_id, spy)
        self.assertEqual(matched.snapshot(), state)
        overspend = replace(spy, fill_id='OVERSPEND', quantity=300, notional=spy.price * 300)
        with self.assertRaisesRegex(ExploratoryExecutionError, 'exceeds_source_cash_budget'):
            matched.record_spy_buy(source.fill_id, overspend)
        self.assertEqual(matched.snapshot(), state)
        later_source = replace(source, fill_id='LATER_SOURCE', at=spy.at)
        matched.register_strategy_buy(later_source)
        with self.assertRaisesRegex(ExploratoryExecutionError, 'must_follow_source_fill'):
            matched.record_spy_buy(later_source.fill_id, replace(spy, fill_id='SAME_CLOCK_SPY'))


class DatedExploratoryAccountingTests(unittest.TestCase):
    def action(self, identity, kind, *, day=DAYS[1], **facts):
        opening = at(day, 9, 30)
        fields = dict(action_id=identity, security_id=SEC, symbol='INVENTED',
            kind=kind, effective_at=opening, known_at=opening - timedelta(hours=1),
            source_sha256=SOURCE)
        return LocalCorporateAction(**(fields | facts))

    def test_dividend_and_split_use_opening_position_and_later_distinct_cash_dates(self):
        adapter = book(cash='0', positions={SEC: 10})
        dividend = self.action('PAY', 'dividend', cash_per_share=D('0.25'), payment_on=DAYS[3])
        split = self.action('SPLIT', 'split', day=DAYS[2], ratio=D('2'))
        receipt = adapter.apply_corporate_action(dividend, observed_at=dividend.effective_at)
        self.assertEqual((receipt['entitled_quantity'], receipt['cash_receipt_id']), (10, 'action/PAY'))
        receipt['evidence']['cash_per_share'] = D('7')
        original = adapter.apply_corporate_action(dividend, observed_at=dividend.effective_at)
        self.assertEqual(original['evidence']['cash_per_share'], D('0.25'))

        submit(adapter, side='sell', quantity=4, limit=None, day=DAYS[1])
        sale = adapter.process('ORDER1', market(day=DAYS[1]), callback_at=at(DAYS[1], minute=1))
        self.assertEqual((adapter.position_quantity(SEC), adapter.cash_available), (6, D('0')))
        # The opening dividend survives the later partial sale. No current holding or
        # unsettled sale cash supplies a different dividend basis.
        marked = adapter.mark_to_market({SEC: D('11')}, at=at(DAYS[1], 16))
        self.assertEqual(marked['unpaid_receivables'], '41.48')
        self.assertEqual(marked['nav'], '107.48')
        self.assertEqual(sale.settlement_on, DAYS[2])
        adjusted = adapter.apply_corporate_action(split, observed_at=split.effective_at)
        self.assertEqual((adjusted['quantity_before'], adjusted['quantity_after']), (6, 12))
        self.assertEqual(adapter.cash_available, D('38.98'))
        self.assertEqual(adapter.apply_corporate_action(dividend, observed_at=dividend.effective_at), original)
        adapter.observe_cash(at(DAYS[3], 8))
        self.assertEqual(adapter.cash_available, D('41.48'))
        self.assertEqual(adapter.snapshot()['receivables'][0]['quantity'], 10)

    def test_terminal_payout_closes_orders_and_has_no_guessed_payment_date(self):
        adapter = book(cash='0', positions={SEC: 10})
        submit(adapter, side='sell', quantity=10, limit=None)
        terminal = self.action('TERMINAL', 'terminal_cash', cash_per_share=D('6.5'))
        accepted = adapter.apply_corporate_action(terminal, observed_at=terminal.effective_at)
        self.assertEqual(accepted['cancelled_order_ids'], ['ORDER1'])
        self.assertEqual(accepted['quantity_after'], 0)
        self.assertEqual(adapter.order('ORDER1').status, 'cancelled')
        output = adapter.mark_to_market({}, at=at(DAYS[2], 16))
        self.assertEqual(output['settled_cash'], '0')
        self.assertEqual(output['nav'], '65')
        self.assertEqual(output['unknown_payment_date_receipt_ids'], ['action/TERMINAL'])
        with self.assertRaisesRegex(ExploratoryExecutionError, 'position_requires_reconciliation'):
            submit(adapter, identity='AFTER', day=DAYS[3], quantity=1)
        with self.assertRaisesRegex(ExploratoryExecutionError, 'conflicting_corporate_action_replay'):
            adapter.apply_corporate_action(replace(terminal, cash_per_share=D('7')),
                                           observed_at=terminal.effective_at)
        self.assertEqual(adapter.position_quantity(SEC), 0)

    def test_fractional_and_late_position_actions_block_new_orders_without_cash_or_share_changes(self):
        for kind, fields, reason in (
                ('split', {'ratio': D('0.5')}, 'fractional_or_out_of_bounds_split_quantity'),
                ('split', {}, 'split_ratio_unverified'),
                ('split', {'ratio': D('2'), 'cash_per_share': D('1')}, 'split_cash_in_lieu_requires_reconciliation'),
                ('terminal_cash', {'cash_per_share': D('20'), 'known_at': at(DAYS[1], 10)},
                 'late_action_requires_effective_entitlement_evidence'),
                ('noncash_merger', {}, 'unsupported_terminal_action_economics')):
            with self.subTest(kind=kind):
                adapter = book(positions={SEC: 3})
                action = self.action('ACTION', kind, **fields)
                observed = max(action.known_at, action.effective_at)
                output = adapter.apply_corporate_action(action, observed_at=observed)
                self.assertEqual((output['status'], output['reason']), ('unresolved', reason))
                self.assertEqual((adapter.position_quantity(SEC), adapter.cash_available), (3, D('10000')))
                self.assertIsNone(adapter.mark_to_market({SEC: D('11')}, at=at(DAYS[1], 16))['nav'])
                with self.assertRaisesRegex(ExploratoryExecutionError, 'position_requires_reconciliation'):
                    submit(adapter, day=DAYS[2], side='sell', quantity=1, limit=None)
                self.assertEqual(adapter.snapshot()['receivables'], [])

    def test_late_dividend_retains_unresolved_economics_and_permits_risk_sale(self):
        adapter = book(positions={SEC: 3})
        observed = at(DAYS[1], 10)
        action = self.action('LATE', 'dividend', known_at=observed, cash_per_share=D('10'))
        with self.assertRaisesRegex(ExploratoryExecutionError, 'not_yet_effective_or_known'):
            adapter.apply_corporate_action(action, observed_at=action.effective_at)
        marked = adapter.apply_corporate_action(action, observed_at=observed)
        self.assertEqual(marked['status'], 'unresolved')
        submit(adapter, day=DAYS[1], side='sell', quantity=3, limit=None)
        adapter.process('ORDER1', market(day=DAYS[1]), callback_at=at(DAYS[1], minute=1))
        output = adapter.mark_to_market({}, at=at(DAYS[1], 16))
        self.assertEqual(output['positions'], {})
        self.assertIsNone(output['nav'])
        self.assertEqual([row['kind'] for row in adapter.snapshot()['receivables']], ['sale'])

    def test_nonopening_action_observation_preserves_source_clock_and_unresolved_nav(self):
        adapter = book(positions={SEC: 3})
        effective = at(DAYS[1], 8)
        observation = at(DAYS[1], 9, 30)
        action = self.action('NONOPENING', 'dividend', effective_at=effective,
            known_at=effective, cash_per_share=D('4'))
        receipt = adapter.apply_corporate_action(action, observed_at=observation)
        self.assertEqual(receipt['reason'], 'nonopening_action_requires_effective_entitlement_evidence')
        self.assertEqual(receipt['evidence']['effective_at'], effective)
        marked = adapter.mark_to_market({SEC: D('10')}, at=at(DAYS[1], 16))
        self.assertEqual(marked['unpaid_receivables'], '0')
        self.assertIsNone(marked['nav'])

    def test_missing_position_mark_and_cash_service_only_observation_are_separate(self):
        service_day = date(2024, 5, 27)
        adapter = book(cash='0', positions={SEC: 10},
            settlement_days=(DAYS[0], service_day, *DAYS[1:]))
        submit(adapter, side='sell', quantity=6, limit=None)
        fill = adapter.process('ORDER1', market(), callback_at=at(minute=1))
        self.assertEqual(fill.settlement_on, DAYS[1])
        marked = adapter.mark_to_market({}, at=at(DAYS[0], 16))
        self.assertEqual(marked['unresolved_reasons'], ['missing_position_mark/' + SEC])
        self.assertIsNone(marked['nav'])
        adapter.register_cash_entitlement(receivable_id='DELAY', security_id=SEC, kind='dividend',
            quantity=10, cash_per_share=D('0.5'), entitlement_date=DAYS[0], payment_on=service_day,
            known_at=at(DAYS[0], 9), observed_at=at(DAYS[0], 16), source_sha256=SOURCE)
        before = adapter.snapshot()
        with self.assertRaisesRegex(ExploratoryExecutionError, 'supplied_settlement_service_date'):
            adapter.observe_cash(at(date(2024, 5, 26)))
        self.assertEqual(adapter.snapshot(), before)
        adapter.observe_cash(at(service_day))
        self.assertEqual(adapter.cash_available, D('5'))
        self.assertFalse(adapter.snapshot()['receivables'][0]['released'])
        with self.assertRaisesRegex(ExploratoryExecutionError, 'regular_session'):
            adapter.advance_to(at(service_day))
        adapter.advance_to(at(DAYS[1], 9, 30))
        self.assertEqual(adapter.cash_available, D('63.97'))

    def test_carried_sell_escalation_preserves_time_identity_commission_and_later_liquidity(self):
        adapter = book(cash='0', positions={SEC: 250})
        first = submit(adapter, side='sell', quantity=120, limit=None)
        one = adapter.process('ORDER1', market(), callback_at=at(minute=1))
        self.assertEqual((one.quantity, one.fee), (100, D('1')))
        submit(adapter, identity='OTHER_SELL', side='sell', quantity=50, limit=None, when=at(minute=1))
        with self.assertRaisesRegex(ExploratoryExecutionError, 'explicit_session_reconciliation'):
            adapter.process('ORDER1', market(day=DAYS[1]), callback_at=at(DAYS[1], minute=1))
        later = at(DAYS[1])
        reference = liquidity(DAYS[1])
        for requested, error in ((19, 'cannot_reduce'), (101, 'unreserved_position')):
            with self.subTest(requested=requested), self.assertRaisesRegex(ExploratoryExecutionError, error):
                adapter.continue_sell('ORDER1', at=later, liquidity=reference, remaining_quantity=requested)
        current = adapter.continue_sell('ORDER1', at=later, liquidity=reference, remaining_quantity=100)
        self.assertEqual((current.order_id, current.submitted_at, current.session_date,
                          current.filled_quantity, current.remaining, current.fees_paid),
                         (first.order_id, first.submitted_at, DAYS[1], 100, 100, D('1')))
        with self.assertRaisesRegex(ExploratoryExecutionError, 'conflicting_sell_continuation_replay'):
            adapter.continue_sell('ORDER1', at=later, liquidity=reference, remaining_quantity=99)
        self.assertEqual(submit(adapter, side='sell', quantity=120, limit=None), current)
        two = adapter.process('ORDER1', market(day=DAYS[1]), callback_at=at(DAYS[1], minute=1))
        self.assertEqual((two.quantity, two.fee, two.fill_id), (100, D('0'), 'ORDER1_F200'))
        self.assertEqual(adapter.position_quantity(SEC), 50)
        self.assertEqual(adapter.order('ORDER1').status, 'filled')
        self.assertEqual([row['prior_remaining'] for row in adapter.snapshot()['sell_continuations']], [20])


class ReviewPinTests(unittest.TestCase):
    """Section-79 pins for boundaries the original methods left untested."""

    def refused(self, reason, call, adapter=None):
        before = adapter.snapshot() if adapter else None
        with self.assertRaisesRegex(InputError, reason):
            call()
        if adapter:
            self.assertEqual(adapter.snapshot(), before)

    def test_execution_clocks_are_aware_UTC_in_session_and_never_rewind(self):
        adapter = book()
        for value in (at().replace(tzinfo=None), at().astimezone(NY), '2024-05-24T14:00:00Z'):
            self.refused('aware_UTC', lambda: adapter.advance_to(value), adapter)
        for value in (at(DAYS[0], 9, 29, 59), at(DAYS[0], 16, 0, 1), at(date(2024, 5, 27))):
            self.refused('regular_session', lambda: adapter.advance_to(value), adapter)
        adapter.advance_to(at(DAYS[0], 16))
        self.refused('cannot_rewind', lambda: adapter.advance_to(at(DAYS[0], 15, 59, 59)), adapter)
        self.refused('cannot_rewind', lambda: submit(adapter), adapter)
        self.refused('regular_session', lambda: book(day=date(2024, 5, 27)))

    def test_liquidity_reference_fields_are_each_checked(self):
        good = liquidity()
        for reason, changes in (('identifier', {'security_id': 'bad id'}),
                ('liquidity_session', {'session_date': at()}), ('liquidity_session', {'session_date': date(2026, 9, 1)}),
                ('aware_UTC', {'known_at': at().replace(tzinfo=None)}), ('decimal|numeric|positive', {'adv20_dollars': D('0')}),
                ('exact_Decimal', {'adv20_dollars': 5}), ('SHA256', {'source_sha256': 'bad'})):
            with self.subTest(changes=changes), self.assertRaises(InputError):
                replace(good, **changes)
        self.assertEqual(replace(good, session_date=date(2026, 8, 31)).session_date, date(2026, 8, 31))

    def test_modeled_fill_fields_must_reconcile(self):
        adapter = book()
        submit(adapter, quantity=10)
        good = adapter.process('ORDER1', market(), callback_at=at(minute=1))
        bad_clock = 'observation_or_settlement_clock'
        for reason, changes in (('identifier', {'fill_id': 'bad id'}), ('sleeve_and_side', {'sleeve': 'other'}),
                ('sleeve_and_side', {'side': 'short'}), ('whole_share', {'quantity': 0}), ('whole_share', {'quantity': True}),
                ('whole_share', {'quantity': 10.0}), ('exact_Decimal', {'price': 10.0}), ('', {'price': D('-1'), 'notional': D('-10')}),
                ('', {'price': D('0'), 'notional': D('0')}), ('exact_Decimal', {'notional': 100.05}), ('', {'fee': D('-1')}),
                ('notional_does_not', {'notional': D('100')}), ('aware_UTC', {'at': at(minute=1).replace(tzinfo=None)}),
                (bad_clock, {'settlement_on': date(2024, 5, 23)}), (bad_clock, {'settlement_on': '2024-05-29'}),
                (bad_clock, {'quote_timestamp_ns': True}), (bad_clock, {'quote_timestamp_ns': good.minute_start_ns - 1}),
                (bad_clock, {'quote_timestamp_ns': good.minute_end_ns + 1}), (bad_clock, {'minute_end_ns': good.minute_end_ns + 1}),
                ('SHA256', {'minute_source_sha256': 'bad'}), ('assumption_flag', {'unknown_quote_condition_assumed': 1}),
                ('SHA256', {'condition_assumption_sha256': 'bad'}),
                ('assumption_anchor', {'unknown_quote_condition_assumed': True})):
            with self.subTest(changes=changes):
                self.refused(reason, lambda: replace(good, **changes))
        for changes in ({'quote_timestamp_ns': good.minute_start_ns}, {'quote_timestamp_ns': good.minute_end_ns},
                        {'settlement_on': DAYS[0]}, {'quantity': 10**12, 'notional': good.price * 10**12}):
            self.assertEqual(replace(good, **changes).fill_id, good.fill_id)
        self.assertEqual({name: value for name, value in good.projection().items() if type(value) is bool},
            {'unknown_quote_condition_assumed': False, 'modeled_execution': True, 'source_execution_qualified': False,
             'point_in_time_data': False, 'native_execution_verified': False, 'broker_execution': False})

    def test_adapter_construction_refuses_each_wrong_input(self):
        good = dict(calendar=calendar(), contract=default_contract(DAYS, calendar_source_sha256=SOURCE),
                    settled_cash=D('10'), at=at())
        for reason, changes in (('calendar_and_execution_contract', {'calendar': None}),
                ('calendar_and_execution_contract', {'contract': None}), ('sleeve_and_cost_mode', {'sleeve': 'other'}),
                ('sleeve_and_cost_mode', {'sleeve': None}), ('sleeve_and_cost_mode', {'mode': 'free'}),
                ('sleeve_and_cost_mode', {'mode': None}), ('position_inventory', {'positions': [SEC]}),
                ('identifier', {'positions': {'bad id': 1}}), ('whole_share', {'positions': {SEC: -1}}),
                ('whole_share', {'positions': {SEC: 1.0}}), ('regular_session', {'at': at(DAYS[0], 8)}),
                ('', {'settled_cash': D('-1')})):
            with self.subTest(changes=list(changes)):
                self.refused(reason, lambda: LocalExecutionAdapter(**{**good, **changes}))
        state = LocalExecutionAdapter(**good, positions={SEC: 0}).snapshot()
        self.assertEqual((state['positions'], state['retained_position_count']), ({SEC: 0}, 0))

    def test_cash_entitlement_fields_and_date_edges(self):
        adapter = book(cash='0')
        good = dict(receivable_id='DIV', security_id=SEC, kind='dividend', quantity=10, cash_per_share=D('0.5'),
            entitlement_date=DAYS[0], payment_on=DAYS[0], known_at=at(), observed_at=at(), source_sha256=SOURCE)
        mismatch = 'date_or_known_clock'
        for reason, changes in (('identifier', {'receivable_id': 'bad id'}), ('identifier', {'security_id': 'bad id'}),
                ('SHA256', {'source_sha256': 'bad'}), ('whole_share', {'quantity': 0}), ('', {'cash_per_share': D('0')}),
                ('entitlement_kind', {'kind': 'coupon'}), ('entitlement_kind', {'kind': 1}),
                ('aware_UTC', {'known_at': at().replace(tzinfo=None)}), ('aware_UTC', {'observed_at': at().astimezone(NY)}),
                (mismatch, {'entitlement_date': DAYS[1], 'payment_on': DAYS[1]}), (mismatch, {'entitlement_date': at()}),
                (mismatch, {'known_at': at(second=1)}), (mismatch, {'payment_on': date(2024, 5, 23)}),
                (mismatch, {'payment_on': '2024-05-24'})):
            with self.subTest(changes=changes):
                self.refused(reason, lambda: adapter.register_cash_entitlement(**{**good, **changes}), adapter)
        # Known at the observation and already payable: credited exactly once.
        adapter.register_cash_entitlement(**good)
        adapter.advance_to(at(second=1))
        state = adapter.snapshot()
        self.assertEqual((state['settled_cash'], state['at']), ('5', stamp(at(second=1))))
        self.assertEqual(state['cash_movements'], [{'kind': 'modeled_settlement', 'reference': 'action/DIV',
                                                   'at': stamp(at()), 'amount': '5'}])
        self.refused('cannot_rewind', lambda: adapter.register_cash_entitlement(**{**good, 'receivable_id': 'LATE'}), adapter)

    def test_order_fields_identity_and_liquidity_are_each_checked(self):
        adapter = book(positions={SEC: 10, 'OTHER': 5})
        good = dict(order_id='ORDER1', security_id=SEC, symbol='INVENTED', side='buy', quantity=1,
                    submitted_at=at(), liquidity=liquidity(), limit=D('11'))
        for reason, changes in (('identifier', {'order_id': 'bad id'}), ('order_identity', {'order_id': 'A' * 97}),
                ('order_side', {'side': 'short'}), ('order_side', {'side': None}), ('whole_share', {'quantity': 0}),
                ('exact_liquidity', {'liquidity': None}), ('known_clock', {'liquidity': liquidity(security='OTHER')}),
                ('known_clock', {'liquidity': liquidity(DAYS[1], known=at(DAYS[0], 9))}), ('', {'limit': D('0')}),
                ('', {'side': 'sell', 'limit': D('-1')}), ('buy_limit', {'limit': None})):
            with self.subTest(changes=list(changes)):
                self.refused(reason, lambda: adapter.submit(**{**good, **changes}), adapter)
        adapter.submit(**{**good, 'order_id': 'A' * 96, 'liquidity': liquidity(known=at())})
        self.refused('order_identity_replay', lambda: adapter.submit(**{**good, 'order_id': 'A' * 96, 'quantity': 2,
            'liquidity': liquidity(known=at())}), adapter)
        spy = book(sleeve='benchmark')
        self.refused('identify_SPY', lambda: spy.submit(**good), spy)
        # A working sell reserves only its own security.
        shares = book(positions={SEC: 10, 'OTHER': 5})
        submit(shares, identity='S1', side='sell', quantity=10, limit=None)
        self.assertEqual(submit(shares, identity='S2', side='sell', quantity=5, limit=None, security='OTHER').quantity, 5)

    def test_cancel_transitions_refuse_unknown_changed_and_finished_orders(self):
        adapter = book()
        submit(adapter, quantity=10)
        self.refused('unknown_cancel_order', lambda: adapter.request_cancel('NONE', at()), adapter)
        self.refused('ack_without_request', lambda: adapter.acknowledge_cancel('ORDER1', at()), adapter)
        self.refused('aware_UTC', lambda: adapter.request_cancel('ORDER1', None), adapter)
        adapter.request_cancel('ORDER1', at(second=1))
        self.assertEqual(adapter.snapshot()['at'], stamp(at(second=1)))
        self.refused('cancel_request_replay', lambda: adapter.request_cancel('ORDER1', at(second=2)), adapter)
        self.refused('aware_UTC', lambda: adapter.acknowledge_cancel('ORDER1', None), adapter)
        adapter.acknowledge_cancel('ORDER1', at(second=3))
        self.assertEqual(adapter.snapshot()['at'], stamp(at(second=3)))
        self.refused('cancel_ack_replay', lambda: adapter.acknowledge_cancel('ORDER1', at(second=4)), adapter)
        filled = book()
        submit(filled, quantity=10)
        filled.process('ORDER1', market(), callback_at=at(minute=1))
        self.refused('requires_active_order', lambda: filled.request_cancel('ORDER1', at(minute=1)), filled)

    def test_processing_refuses_wrong_market_order_session_and_changed_minute(self):
        adapter = book()
        submit(adapter, quantity=10)
        self.refused('exact_exploratory_market', lambda: adapter.process('ORDER1', None, callback_at=at(minute=1)), adapter)
        self.refused('unknown_execution_order', lambda: adapter.process('NONE', market(), callback_at=at(minute=1)), adapter)
        self.refused('aware_UTC', lambda: adapter.process('ORDER1', market(), callback_at=None), adapter)
        self.refused('identity_mismatch', lambda: adapter.process('ORDER1', market(symbol='OTHER'), callback_at=at(minute=1)), adapter)
        self.refused('calendar_or_sleeve', lambda: adapter.process('ORDER1', market(day=DAYS[1]), callback_at=at(minute=1)), adapter)
        self.refused('explicit_session_reconciliation', lambda: adapter.process('ORDER1', market(day=DAYS[1]),
            callback_at=at(DAYS[1], minute=1)), adapter)
        submit(adapter, identity='ORDER2', quantity=10)
        adapter.process('ORDER1', market(), callback_at=at(minute=1))
        self.refused('minute_replay', lambda: adapter.process('ORDER2', market(volume=20000), callback_at=at(minute=1)), adapter)

    def test_limits_admit_equality_and_record_each_capacity_or_price_refusal(self):
        for side, limit, filled in (('buy', '10.005', True), ('buy', '10.0049', False),
                                    ('sell', '9.995', True), ('sell', '9.9951', False)):
            with self.subTest(side=side, limit=limit):
                adapter = book(positions={SEC: 10} if side == 'sell' else None)
                submit(adapter, side=side, quantity=10, limit=limit)
                self.assertEqual(adapter.process('ORDER1', market(), callback_at=at(minute=1)) is not None, filled)
                self.assertEqual(adapter.snapshot()['refusals'], [] if filled else
                    [{'order_id': 'ORDER1', 'at': stamp(at(minute=1)), 'reason': 'adverse_price_outside_limit'}])
        thin = book()
        submit(thin, quantity=10)
        self.assertIsNone(thin.process('ORDER1', market(volume=99), callback_at=at(minute=1)))
        self.assertEqual(thin.snapshot()['refusals'], [{'order_id': 'ORDER1', 'at': stamp(at(minute=1)),
            'reason': 'whole_share_participation_capacity_exhausted'}])

    def test_cash_movements_and_closed_gates_are_exact(self):
        adapter = book(positions={SEC: 10})
        submit(adapter, identity='B', quantity=10)
        submit(adapter, identity='S', side='sell', quantity=10, limit=None)
        for identity in ('B', 'S'):
            adapter.process(identity, market(), callback_at=at(minute=1))
        adapter.advance_to(at(DAYS[2], 9, 30))
        state = adapter.snapshot()
        self.assertEqual([(row['kind'], row['reference'], row['amount']) for row in state['cash_movements']],
            [('buy_fill', 'fill/B_F10', '-101.05'), ('sell_fill', 'fill/S_F10', '0'), ('modeled_settlement', 'fill/S_F10', '98.95')])
        self.assertEqual({name for name, value in state.items() if value is not False and type(value) is bool}, set())
        self.assertEqual(sum(type(value) is bool for value in state.values()), 14)
        self.assertEqual((state['unresolved_receivables'], state['retained_position_count']), (0, 1))

    def test_matched_ledger_accepts_only_the_right_fills_and_an_exact_budget(self):
        strategy = book(positions={SEC: 10})
        submit(strategy, quantity=100)
        submit(strategy, identity='SELL', side='sell', quantity=10, limit=None)
        source = strategy.process('ORDER1', market(volume=20000), callback_at=at(minute=1))
        sale = strategy.process('SELL', market(volume=20000), callback_at=at(minute=1))
        benchmark = book(sleeve='benchmark')
        submit(benchmark, identity='SPYBUY', security='SPY-SEC', symbol='SPY', quantity=100, limit='6', when=at(minute=1))
        spy = benchmark.process('SPYBUY', market(security='SPY-SEC', symbol='SPY', role='benchmark', price='5'), callback_at=at(minute=2))
        ledger = MatchedSpyBudgetLedger()
        for wrong in (None, sale, spy, replace(source, sleeve='benchmark')):
            self.refused('strategy_buy_fill_required', lambda: ledger.register_strategy_buy(wrong), ledger)
        ledger.register_strategy_buy(source)
        self.refused('unknown_matched_source', lambda: ledger.record_spy_buy('NONE', spy), ledger)
        for wrong in (None, source, replace(spy, side='sell'), replace(spy, symbol='QQQ'), replace(spy, sleeve='strategy')):
            self.refused('SPY_buy_fill_required', lambda: ledger.record_spy_buy(source.fill_id, wrong), ledger)
        exact = replace(spy, fee=source.notional + source.fee - spy.notional)
        ledger.record_spy_buy(source.fill_id, exact)
        entry = ledger.snapshot()['entries'][0]
        self.assertEqual((entry['residual_cash_budget'], entry['spy_fill_ids'], entry['spy_quantity']), ('0', [spy.fill_id], 100))
        self.assertEqual({name for name, value in ledger.snapshot().items() if type(value) is bool and value}, set())
        self.assertEqual(sum(type(value) is bool for value in ledger.snapshot().values()), 7)


if __name__ == '__main__':
    unittest.main()
