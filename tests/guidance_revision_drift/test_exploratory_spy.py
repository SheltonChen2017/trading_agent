"""Invented matched-SPY orders and cash reconciliation."""
from datetime import timedelta
from decimal import Decimal

import pytest

from guidance_revision_drift.test_exploratory_execution import (
    DAYS, SEC, SOURCE, at, book, calendar, liquidity, market, submit,
)
from research.guidance_revision_drift.execution_contract import default_contract
from research.guidance_revision_drift.exploratory_execution import LocalCorporateAction
from research.guidance_revision_drift.exploratory_spy import MatchedSpyRunner
from research.guidance_revision_drift.input_contracts import InputError

D = Decimal
SPY = 'INVENTED-SPY'


def comparator(cash='10000'):
    return MatchedSpyRunner(calendar=calendar(),
        contract=default_contract(DAYS, calendar_source_sha256=SOURCE),
        settled_cash=D(cash), at=at(hour=9, minute=30), security_id=SPY)


def spy_market(**kwargs):
    return market(security=SPY, symbol='SPY', role='benchmark', **kwargs)


def spy_liquidity(day=DAYS[0], *, known=None):
    return liquidity(day, SPY, known=known)


def source_fill(*, side='buy', quantity=10, identity='ORDER1', submitted=at(), day=DAYS[0]):
    account = book(day=day, positions={SEC: quantity} if side == 'sell' else None)
    submit(account, identity=identity, side=side, quantity=quantity, limit='11' if side == 'buy' else None,
        when=submitted, day=day)
    return account.process(identity, market(day=day, minutes=(submitted.minute,)),
        callback_at=submitted + timedelta(minutes=1))


def test_matched_budget_uses_exact_fill_and_distinguishes_rounding_from_limit_release():
    runner = comparator()
    source = source_fill(quantity=23)
    spy = spy_market(price='51')
    order_id = runner.register_strategy_buy(source, market=spy, liquidity=spy_liquidity())
    assert runner.register_strategy_buy(source, market=None, liquidity=None) == order_id
    assert runner.process(spy, at=source.at) == ()
    fill, = runner.process(spy, at=at(minute=2))
    assert fill.quantity == 4
    assert fill.quote_source_sha256 != source.quote_source_sha256
    state = runner.snapshot()
    entry, = state['entries']
    assert D(entry['budget']) == source.notional + source.fee
    assert D(entry['admission_rounding']) == source.notional + source.fee - (4 * D('51.51') + D('1'))
    assert D(entry['released_price_reserve']) == 4 * (D('51.51') - fill.price)
    assert D(entry['idle_source_budget']) == D(entry['admission_rounding']) + D(entry['released_price_reserve'])
    assert entry['entry_timing_matched'] is entry['entry_budget_matched'] is True
    assert D(state['account']['settled_cash']) == D('10000') - fill.notional - fill.fee
    assert state['cash_transfers_between_sleeves'] is False
    assert not state['refusals']


def test_independent_cash_and_missing_quote_refuse_with_no_later_entry_retry():
    source = source_fill(quantity=23)
    spy = spy_market(price='51')
    for cash, evidence, reason in (
        ('50', spy, 'SPY_entry_independent_cash_below_source_budget'),
        ('10000', None, 'SPY_entry_input_refused'),
    ):
        runner = comparator(cash)
        assert runner.register_strategy_buy(source, market=evidence, liquidity=spy_liquidity()) is None
        assert runner.register_strategy_buy(source, market=spy, liquidity=spy_liquidity()) is None
        assert runner.process(spy, at=at(minute=2)) == ()
        state = runner.snapshot()
        assert state['entries'][0]['status'] == 'unmatched'
        assert reason in {row['reason'] for row in state['refusals']}
        assert D(state['account']['settled_cash']) == D(cash)


def test_partial_entry_cancel_records_residual_and_limits_future_exposure():
    runner = comparator()
    source = source_fill(quantity=23)
    spy = spy_market(price='51', volume=100)
    runner.register_strategy_buy(source, market=spy, liquidity=spy_liquidity())
    fill, = runner.process(spy, at=at(minute=2))
    assert fill.quantity == 1
    runner.cancel_entries(at(minute=2), reason='guidance_cancelled')
    assert runner.process(spy, at=at(minute=3)) == ()
    state = runner.snapshot()
    entry, = state['entries']
    assert D(entry['unfilled_limit_reserve']) == 3 * D('51.51')
    assert D(entry['idle_source_budget']) == D(entry['admission_rounding']) + D(entry['released_price_reserve']) + D(entry['unfilled_limit_reserve'])
    assert entry['entry_close_reason'] == 'guidance_cancelled'
    assert entry['entry_timing_matched'] is False
    assert state['account']['reserved_cash'] == '0'


def test_partial_and_final_source_exits_preserve_unfilled_cross_session_sells_and_fees():
    runner = comparator()
    source = source_fill(quantity=45)
    spy = spy_market(price='51', minutes=tuple(range(8)))
    runner.register_strategy_buy(source, market=spy, liquidity=spy_liquidity())
    bought, = runner.process(spy, at=at(minute=2))
    assert bought.quantity == 8
    partial = source_fill(side='sell', quantity=22, identity='PARTIAL', submitted=at(minute=2))
    runner.register_strategy_sell(partial, held_before=45, liquidity=spy_liquidity(), reason='risk')
    # Immutable source for the first execution minute allows only two shares.
    narrow = spy_market(price='51', volume=200, minutes=(3,))
    sold, = runner.process(narrow, at=at(minute=4))
    assert sold.quantity == 2
    assert sold.fee == D('1')
    final = source_fill(side='sell', quantity=23, identity='FINAL', submitted=at(minute=3))
    runner.register_strategy_sell(final, held_before=23, liquidity=spy_liquidity(), reason='time')
    runner.close_session(at(hour=16))
    during = runner.snapshot()
    assert [row['original_target_shares'] for row in during['exits']] == [3, 5]
    assert [row['remaining'] for row in during['exits']] == [1, 5]
    assert [row['rounding_numerator'] for row in during['exits']] == [41, 0]
    second = DAYS[1]
    refs = spy_liquidity(second, known=at(second, hour=9, minute=30))
    runner.start_session(at(second, hour=9, minute=30), liquidity=refs, source_fill_ids=())
    assert runner.process(spy_market(day=second, price='51'), at=at(second, minute=1), source_fill_ids=()) == ()
    runner.start_session(at(second, minute=1), liquidity=refs, source_fill_ids=(source.fill_id,))
    remaining, full = runner.process(spy_market(day=second, price='51'), at=at(second, minute=2),
        source_fill_ids=(source.fill_id,))
    assert (remaining.quantity, remaining.order_id, remaining.fee) == (1, sold.order_id, D('0'))
    assert (full.quantity, full.fee) == (5, D('1'))
    end = runner.snapshot()
    assert end['account']['positions'][SPY] == 0 and end['unmatched_exit_shares'] == 0
    assert any(row['reason'] == 'SPY_exit_remaining_outside_source_coverage' for row in end['refusals'])
    assert all(row['execution_timing_matched'] is False for row in end['exits'])
    assert len(end['account']['receivables']) == 3


def test_terminal_stock_unwind_uses_strictly_next_contract_decision_without_source_fill():
    runner = comparator()
    source = source_fill(quantity=23)
    spy = spy_market(price='51', minutes=(0, 1, 2, 3))
    runner.register_strategy_buy(source, market=spy, liquidity=spy_liquidity())
    runner.process(spy, at=at(minute=2))
    second = DAYS[1]
    opens = at(second, hour=9, minute=30)
    refs = spy_liquidity(second, known=opens)
    runner.register_strategy_terminal(SEC, opens, liquidity=refs)
    runner.start_session(opens, liquidity=refs)
    assert not runner.snapshot()['exits'][0]['order_ids']
    fresh = spy_market(day=second, price='51')
    assert runner.process(fresh, at=at(second), liquidity=refs) == ()
    fill, = runner.process(fresh, at=at(second, minute=1), liquidity=refs)
    assert fill.quantity == 4 and fill.sleeve == 'benchmark'
    unwind, = runner.snapshot()['exits']
    assert unwind['reason'] == 'source_corporate_terminal'
    assert unwind['execution_timing_matched'] is True


def test_split_preserves_exact_share_basis_or_refuses_fractional_matched_lots():
    runner = comparator()
    source = source_fill(quantity=18)
    spy = spy_market(price='51')
    runner.register_strategy_buy(source, market=spy, liquidity=spy_liquidity())
    fill, = runner.process(spy, at=at(minute=2))
    assert fill.quantity == 3
    runner.close_session(at(hour=16))
    opens = at(DAYS[1], hour=9, minute=30)
    with pytest.raises(InputError, match='fractional'):
        runner.prepare_split(opens, numerator=1, denominator=2)
    assert runner.snapshot()['account']['positions'][SPY] == 3
    runner.prepare_split(opens, numerator=2, denominator=1)
    action = LocalCorporateAction('SPY-SPLIT', SPY, 'SPY', 'split', opens, opens, SOURCE, ratio=D('2'))
    result = runner.account.apply_corporate_action(action, observed_at=opens)
    assert result['status'] == 'applied'
    runner.apply_split(2, 1, opens)
    view = runner.snapshot()
    assert view['entries'][0]['held_shares'] == view['account']['positions'][SPY] == 6


def test_continuous_market_and_cash_terminal_receivable_stay_in_benchmark():
    from research.guidance_revision_drift.exploratory_market import ExploratorySessionMarket

    runner = comparator()
    source = source_fill(quantity=23)
    batch = spy_market(price='51', minutes=(0, 1, 2))
    spy = ExploratorySessionMarket((batch.quote_batch,), batch.minute_rows)
    runner.register_strategy_buy(source, market=spy, liquidity=spy_liquidity())
    bought, = runner.process(spy, at=at(minute=2))
    assert bought.quantity == 4
    second = DAYS[1]
    opens = at(second, hour=9, minute=30)
    action = LocalCorporateAction('SPY-TERMINAL', SPY, 'SPY', 'terminal_cash',
        opens, opens, SOURCE, cash_per_share=D('53'), payment_on=None)
    result = runner.account.apply_corporate_action(action, observed_at=opens)
    runner.reconcile_terminal(opens)
    state = runner.snapshot()
    assert result['entitled_quantity'] == 4
    assert state['entries'][0]['corporate_terminal_shares'] == 4
    assert state['account']['receivables'][0]['amount'] == '212'
    assert state['account']['receivables'][0]['settlement_on'] is None
    assert D(state['account']['settled_cash']) == D('10000') - bought.notional - bought.fee
    assert state['account']['positions'].get(SPY, 0) == 0
    assert state['comparison_parity_blocked'] is True


def test_unresolved_spy_terminal_retains_real_share_basis_and_unfilled_obligation():
    runner = comparator()
    source = source_fill(quantity=23)
    spy = spy_market(price='51', minutes=tuple(range(8)))
    runner.register_strategy_buy(source, market=spy, liquidity=spy_liquidity())
    runner.process(spy, at=at(minute=2))
    sold = source_fill(side='sell', quantity=23, identity='FINAL', submitted=at(minute=2))
    runner.register_strategy_sell(sold, held_before=23, liquidity=spy_liquidity(), reason='risk')
    runner.close_session(at(hour=16))
    second = DAYS[1]
    opens = at(second, hour=9, minute=30)
    action = LocalCorporateAction('UNRESOLVED-SPY', SPY, 'SPY', 'noncash_merger', opens, opens, SOURCE)
    result = runner.account.apply_corporate_action(action, observed_at=opens)
    assert result['status'] == 'unresolved' and result['cancelled_order_ids']
    runner.reconcile_unresolved_action(opens, reason=result['reason'])
    refs = spy_liquidity(second, known=opens)
    runner.start_session(at(second), liquidity=refs)
    assert runner.process(spy_market(day=second, price='51'), at=at(second, minute=1), liquidity=refs) == ()
    state = runner.snapshot()
    assert (state['account']['positions'][SPY], state['unmatched_exit_shares']) == (4, 4)
    assert not state['account']['open_order_ids']
    assert state['comparison_parity_blocked'] is True


def test_unscheduled_prior_exit_waits_for_later_session_ten_oclock_intent():
    runner = comparator()
    source = source_fill(quantity=23)
    spy = spy_market(price='51', minutes=tuple(range(5)))
    runner.register_strategy_buy(source, market=spy, liquidity=spy_liquidity())
    runner.process(spy, at=at(minute=2))
    sold = source_fill(side='sell', quantity=23, identity='FINAL', submitted=at(minute=2))
    runner.register_strategy_sell(sold, held_before=23, liquidity=None, reason='risk')
    runner.close_session(at(hour=16))
    second = DAYS[1]
    opens = at(second, hour=9, minute=30)
    refs = spy_liquidity(second, known=opens)
    assert runner.process(None, at=opens + timedelta(minutes=1), liquidity=refs) == ()
    assert not runner.snapshot()['account']['open_order_ids']
    runner.start_session(at(second), liquidity=refs)
    assert runner.snapshot()['account']['open_order_ids']
    filled, = runner.process(spy_market(day=second, price='51'), at=at(second, minute=1), liquidity=refs)
    assert filled.quantity == 4
