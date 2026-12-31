"""Match modeled strategy fills to independent local SPY orders and cash."""
from __future__ import annotations

from dataclasses import asdict
from datetime import timedelta
from decimal import Decimal

from data.financial_primitives import (
    exact_decimal_add as add, exact_decimal_multiply as mul, exact_decimal_subtract as sub,
)
from data.hashing import hash_payload
from research.guidance_revision_drift.exploratory_execution import (
    ACTIVE, ZERO, LocalExecutionAdapter, LocalFill, MatchedSpyBudgetLedger, _clock,
    _floor, _project, _quantity,
)
from research.guidance_revision_drift.exploratory_market import ExploratoryMarketBatch, ExploratorySessionMarket
from research.guidance_revision_drift.input_contracts import InputError, identifier

_MINUTE = timedelta(minutes=1)
_ENTRY_LIMIT = Decimal('1.01')


class MatchedSpyRunner:
    """Per-source-fill SPY tranches over their own cash-account adapter.

    Source fills create obligations. Subsequent SPY market observations and
    cash independently determine which obligations can execute.
    """

    def __init__(self, *, calendar, contract, settled_cash, at, security_id, mode='base'):
        self.security_id = identifier(security_id)
        self.account = LocalExecutionAdapter(calendar=calendar, contract=contract,
            at=at, settled_cash=settled_cash, sleeve='benchmark', mode=mode)
        self._contract = type(contract)(contract.canonical_bytes)
        self._mode = mode
        self._calendar = type(calendar)(calendar.canonical_bytes)
        self._sessions = {session.session_date: session for session in self._calendar.sessions}
        self._ledger = MatchedSpyBudgetLedger()
        self._tranches = {}
        self._exits = {}
        self._active = {}
        self._order_starts = {}
        self._sources = {}
        self._source_exits = []
        self._refusals = []
        self._actions = []
        self._terminal = False
        self._action_blocked = False

    def _refuse(self, reason, at, reference, detail=None):
        self._refusals.append({'at': at, 'reference': reference, 'reason': reason, 'detail': detail})

    def _replay(self, key, fingerprint):
        if key not in self._sources:
            return False
        if self._sources[key] != fingerprint:
            raise InputError('conflicting matched SPY source replay')
        return True

    def _verify_market(self, market, at):
        if (type(market) not in (ExploratoryMarketBatch, ExploratorySessionMarket) or market.security_id != self.security_id
                or market.symbol != 'SPY' or market.role != 'benchmark'
                or market.session != self._sessions.get(at.date())):
            raise InputError('missing or mismatched independent SPY market observations')

    def _order(self, *, side, link, generation, quantity, at, liquidity, limit=None):
        order_id = 'SPY-' + hash_payload([side, link, generation])
        return self.account.submit(order_id=order_id, security_id=self.security_id, symbol='SPY',
            side=side, quantity=quantity, submitted_at=at, liquidity=liquidity, limit=limit)

    def _affordable(self, budget, limit):
        low, high = 0, min(10**12, _floor(budget, limit))
        while low < high:
            middle = (low + high + 1) // 2
            required = add(mul(Decimal(middle), limit), self._contract.commission(middle, self._mode))
            if required <= budget:
                low = middle
            else:
                high = middle - 1
        return low

    def register_strategy_buy(self, fill, *, market, liquidity):
        if type(fill) is not LocalFill or fill.sleeve != 'strategy' or fill.side != 'buy':
            raise InputError('modeled strategy buy fill required for SPY entry')
        fill = LocalFill(**asdict(fill))
        key = fill.fill_id
        if self._replay(key, (fill,)):
            return self._tranches[key]['order_id']
        self.account.advance_to(fill.at)
        self._ledger.register_strategy_buy(fill)
        self._sources[key] = (fill,)
        tranche = {'source_fill_id': key, 'source_security_id': fill.security_id,
            'source_fill_at': fill.at, 'budget': add(fill.notional, fill.fee),
            'allocated_budget': ZERO, 'order_id': None, 'admitted_shares': 0,
            'held_shares': 0, 'entry_spent': ZERO, 'limit': None, 'reserve': ZERO,
            'next_share_cost': None, 'admission_rounding': None,
            'first_opportunity_at': fill.at + _MINUTE, 'status': 'unmatched',
            'entry_timing_matched': False, 'entry_budget_matched': False,
            'idle_source_budget': add(fill.notional, fill.fee), 'entry_fill_ids': []}
        self._tranches[key] = tranche
        if self._terminal or self._action_blocked or tranche['first_opportunity_at'] > self._sessions[fill.at.date()].close_utc:
            self._refuse('SPY_entry_cannot_execute_in_source_session', fill.at, key)
            return None
        try:
            self._verify_market(market, fill.at)
            quote = market.quote_at(fill.at, entry_spread=True)
            limit = mul(quote.ask, _ENTRY_LIMIT)
            available = self.account.cash_available
            allocated = min(tranche['budget'], available)
            quantity = self._affordable(allocated, limit)
            fees = self._contract.commission(quantity, self._mode)
            reserve = add(mul(limit, Decimal(quantity)), fees)
            next_cost = (add(limit, sub(self._contract.commission(quantity + 1, self._mode), fees))
                         if quantity < 10**12 else None)
            tranche.update({'allocated_budget': allocated, 'limit': limit, 'reserve': reserve,
                'next_share_cost': next_cost, 'admission_rounding': sub(allocated, reserve),
                'entry_quote_timestamp_ns': quote.timestamp_ns,
                'entry_quote_source_sha256': quote.source_page_sha256,
                'entry_market_source_sha256': market.sha256})
            if allocated < tranche['budget']:
                self._refuse('SPY_entry_independent_cash_below_source_budget', fill.at, key)
            if not quantity:
                self._refuse('SPY_entry_rounded_to_zero', fill.at, key)
                return None
            order = self._order(side='buy', link=key, generation=0, quantity=quantity,
                at=fill.at, liquidity=liquidity, limit=limit)
        except InputError as exc:
            self._refuse('SPY_entry_input_refused', fill.at, key, str(exc))
            return None
        tranche.update({'order_id': order.order_id, 'admitted_shares': quantity, 'status': 'open'})
        self._active[order.order_id] = ('buy', key)
        self._order_starts[order.order_id] = fill.at
        return order.order_id

    def _entry_terminal(self, order, at, reason):
        key = self._active.pop(order.order_id)[1]
        del self._order_starts[order.order_id]
        tranche = self._tranches[key]
        committed = add(mul(tranche['limit'], Decimal(order.filled_quantity)), order.fees_paid)
        tranche.update({'status': order.status, 'entry_closed_at': at, 'entry_close_reason': reason,
            'unfilled_limit_reserve': sub(tranche['reserve'], committed),
            'released_price_reserve': sub(committed, tranche['entry_spent']),
            'idle_source_budget': sub(tranche['budget'], tranche['entry_spent']),
            'entry_budget_matched': (order.status == 'filled'
                and tranche['allocated_budget'] == tranche['budget']
                and tranche['next_share_cost'] is not None
                and ZERO <= tranche['admission_rounding'] < tranche['next_share_cost']
                and tranche['entry_spent'] <= committed),
            'entry_timing_matched': (
                order.status == 'filled' and at == tranche['first_opportunity_at'])})
        if order.status != 'filled':
            self._refuse('SPY_entry_unfilled_remainder_cancelled', at, key, reason)
        elif not tranche['entry_timing_matched']:
            self._refuse('SPY_entry_completed_after_first_opportunity', at, key)

    def _cancel(self, order_id, at):
        order = self.account.order(order_id)
        if order is None:
            raise InputError('missing order for matched SPY cancellation')
        if order.status in ACTIVE:
            if order.status == 'open':
                self.account.request_cancel(order_id, at)
            order = self.account.acknowledge_cancel(order_id, at)
        return order

    def cancel_entries(self, at, *, reason, source_security_id=None):
        self.account.advance_to(at)
        for order_id, (side, key) in tuple(self._active.items()):
            if side == 'buy' and (source_security_id is None
                    or self._tranches[key]['source_security_id'] == source_security_id):
                self._entry_terminal(self._cancel(order_id, at), at, reason)

    def _submit_exit(self, exit_id, obligation, at, liquidity):
        scheduled = obligation['eligible_to_submit_at']
        if (self._terminal or self._action_blocked or not obligation['remaining'] or obligation['active_order_id'] is not None
                or scheduled is None or at < scheduled):
            return
        session = self._sessions[at.date()]
        if scheduled.date() != at.date() and at < session.open_utc + 30 * _MINUTE:
            return
        if obligation.get('last_submission_attempt_at') == at:
            return
        obligation['last_submission_attempt_at'] = at
        if at + _MINUTE > session.close_utc:
            self._refuse('SPY_exit_requires_later_session', at, exit_id)
            return
        try:
            order = self._order(side='sell', link=exit_id, generation=len(obligation['order_ids']),
                quantity=obligation['remaining'], at=at, liquidity=liquidity)
        except InputError as exc:
            self._refuse('SPY_exit_submission_refused', at, exit_id, str(exc))
            return
        obligation['order_ids'].append(order.order_id)
        obligation['active_order_id'] = order.order_id
        self._active[order.order_id] = ('sell', exit_id)
        self._order_starts[order.order_id] = at

    def _register_exit(self, key, security_id, at, *, sold, held_before, liquidity, reason, scheduled):
        self.cancel_entries(at, reason=reason, source_security_id=security_id)
        for entry_id, tranche in self._tranches.items():
            if tranche['source_security_id'] != security_id:
                continue
            pending = sum(row['remaining'] for row in self._exits.values() if row['entry_id'] == entry_id)
            available = tranche['held_shares'] - pending
            if available < 0:
                raise InputError('matched SPY exit obligations exceed tranche holdings')
            quantity, rounding = divmod(available * sold, held_before)
            exit_id = hash_payload([key, entry_id])
            exit_row = {'source_id': key, 'entry_id': entry_id, 'at': at, 'reason': reason,
                'eligible_to_submit_at': scheduled,
                'first_opportunity_at': scheduled + _MINUTE if scheduled is not None else None,
                'source_sold': sold,
                'source_held_before': held_before, 'available_shares': available,
                'original_target_shares': quantity, 'remaining': quantity,
                'rounding_numerator': rounding, 'rounding_denominator': held_before,
                'active_order_id': None, 'order_ids': [], 'fills': [], 'continued_sessions': []}
            self._exits[exit_id] = exit_row
            self._submit_exit(exit_id, exit_row, at, liquidity)

    def register_strategy_sell(self, fill, *, held_before, liquidity, reason):
        if type(fill) is not LocalFill or fill.sleeve != 'strategy' or fill.side != 'sell':
            raise InputError('modeled strategy sell fill required for SPY exit')
        fill = LocalFill(**asdict(fill))
        _quantity(held_before)
        if held_before < fill.quantity or not isinstance(reason, str) or not reason:
            raise InputError('SPY proportional exit needs total prior source shares and reason')
        fingerprint = (fill, held_before, reason)
        if self._replay(fill.fill_id, fingerprint):
            return
        self._register_exit(fill.fill_id, fill.security_id, fill.at, sold=fill.quantity,
            held_before=held_before, liquidity=liquidity, reason=reason, scheduled=fill.at)
        self._sources[fill.fill_id] = fingerprint
        self._source_exits.append({'source_id': fill.fill_id, 'kind': 'modeled_strategy_fill',
            'source_fill': fill.projection(), 'held_before': held_before, 'reason': reason})

    def register_strategy_terminal(self, security_id, at, *, liquidity, action_id=None):
        """An authoritative source liquidation is a distinct non-fill event."""
        security_id = identifier(security_id)
        at = _clock(at)
        if action_id is not None:
            identifier(action_id)
        key = 'TERMINAL-' + hash_payload([security_id, at.isoformat()])
        event = (security_id, at, action_id)
        if self._replay(key, event):
            return
        try:
            scheduled = self._contract.terminal_spy_unwind_at(self._calendar, at)
        except InputError as exc:
            scheduled = None
            self._refuse('SPY_terminal_unwind_opportunity_missing', at, key, str(exc))
        self._register_exit(key, security_id, at, sold=1, held_before=1, liquidity=liquidity,
            reason='source_corporate_terminal', scheduled=scheduled)
        self._sources[key] = event
        self._source_exits.append({'source_id': key, 'kind': 'source_corporate_terminal',
            'source_security_id': security_id, 'action_id': action_id, 'at': at,
            'eligible_to_submit_at': scheduled})

    def _in_scope(self, side, key, source_fill_ids):
        if source_fill_ids is None:
            return True
        return (key if side == 'buy' else self._exits[key]['entry_id']) in source_fill_ids

    def process(self, market, *, at, liquidity=None, source_fill_ids=None):
        """Execute earlier SPY orders before strategy fills at this callback."""
        self.account.advance_to(at)
        if source_fill_ids is not None:
            source_fill_ids = frozenset(source_fill_ids)
        if liquidity is not None:
            self._schedule_open_exits(at, liquidity, source_fill_ids)
        fills = []
        # A shared SPY minute serves risk-reducing orders first, and then FIFO.
        active = sorted(self._active.items(), key=lambda item: item[1][0] != 'sell')
        for order_id, (side, key) in active:
            if not self._in_scope(side, key, source_fill_ids):
                continue
            order = self.account.order(order_id)
            if order is None:
                raise InputError('missing order for matched SPY callback')
            if order.session_date != at.date() or self._order_starts[order_id] >= at:
                continue
            try:
                self._verify_market(market, at)
                fill = self.account.process(order_id, market, callback_at=at)
            except InputError as exc:
                self._refuse('SPY_execution_callback_refused', at, order_id, str(exc))
                continue
            if fill is None:
                continue
            fills.append(fill)
            if side == 'buy':
                self._ledger.record_spy_buy(key, fill)
                tranche = self._tranches[key]
                tranche['held_shares'] += fill.quantity
                tranche['entry_spent'] = add(tranche['entry_spent'], add(fill.notional, fill.fee))
                tranche['idle_source_budget'] = sub(tranche['budget'], tranche['entry_spent'])
                tranche['entry_fill_ids'].append(fill.fill_id)
                current = self.account.order(order_id)
                if current.status == 'filled':
                    self._entry_terminal(current, at, 'filled')
            else:
                obligation = self._exits[key]
                obligation['fills'].append(fill.projection())
                obligation['remaining'] -= fill.quantity
                self._tranches[obligation['entry_id']]['held_shares'] -= fill.quantity
                if not obligation['remaining']:
                    obligation['active_order_id'] = None
                    del self._active[order_id]
                    del self._order_starts[order_id]
                    obligation['execution_timing_matched'] = at == obligation['first_opportunity_at']
                    if not obligation['execution_timing_matched']:
                        self._refuse('SPY_exit_completed_after_first_opportunity', at, key)
        self._verify_holdings()
        return tuple(fills)

    def start_session(self, at, *, liquidity, source_fill_ids=None):
        """Rebind remaining market sells with their original fee/order history."""
        self.account.advance_to(at)
        if source_fill_ids is not None:
            source_fill_ids = frozenset(source_fill_ids)
        for order_id, (side, key) in tuple(self._active.items()):
            order = self.account.order(order_id)
            if order is None:
                raise InputError('missing order for matched SPY session transition')
            if order.session_date == at.date():
                continue
            if side == 'buy':
                self._entry_terminal(self._cancel(order_id, at), at, 'entry_session_expired')
                continue
            if not self._in_scope(side, key, source_fill_ids):
                self._refuse('SPY_exit_remaining_outside_source_coverage', at, key)
                continue
            try:
                self.account.continue_sell(order_id, at=at, liquidity=liquidity)
            except InputError as exc:
                self._refuse('SPY_exit_session_continuation_refused', at, key, str(exc))
            else:
                self._order_starts[order_id] = at
                self._exits[key]['continued_sessions'].append({'at': at, 'order_id': order_id})
        self._schedule_open_exits(at, liquidity, source_fill_ids, record_scope=True)

    def _schedule_open_exits(self, at, liquidity, source_fill_ids, *, record_scope=False):
        for exit_id, obligation in self._exits.items():
            if self._in_scope('sell', exit_id, source_fill_ids):
                self._submit_exit(exit_id, obligation, at, liquidity)
            elif record_scope and obligation['remaining'] and obligation['active_order_id'] is None:
                self._refuse('SPY_exit_remaining_outside_source_coverage', at, exit_id)

    def close_session(self, at):
        self.cancel_entries(at, reason='entry_session_closed')
        for key, obligation in self._exits.items():
            if obligation['remaining']:
                self._refuse('SPY_exit_residual_carried', at, key,
                    {'shares': obligation['remaining'], 'next_session_may_execute': True})

    def _split_parts(self, numerator, denominator, at):
        _quantity(numerator)
        _quantity(denominator)
        quantities = {}
        for entry_id, tranche in self._tranches.items():
            quantities[(entry_id, None)] = tranche['held_shares']
        for exit_id, row in self._exits.items():
            if row['remaining']:
                quantities[(row['entry_id'], exit_id)] = row['remaining']
                quantities[(row['entry_id'], None)] -= row['remaining']
        adjusted = {}
        for key, shares in quantities.items():
            whole, fraction = divmod(shares * numerator, denominator)
            if shares < 0 or fraction or whole > 10**12:
                reason = 'SPY_split_fractional_or_unreconciled_matched_shares'
                self._refuse(reason, at, self.security_id)
                raise InputError(reason)
            adjusted[key] = whole
        return quantities, adjusted

    def prepare_split(self, at, *, numerator, denominator):
        """Validate exact tranche math and release orders before adapter action."""
        self._split_parts(numerator, denominator, at)
        self.cancel_entries(at, reason='SPY_split')
        for order_id, (side, key) in tuple(self._active.items()):
            if side == 'sell':
                self._cancel(order_id, at)
                self._exits[key]['active_order_id'] = None
                self._refuse('SPY_split_cancelled_sell_replacement_keeps_remaining_obligation', at, key)
                del self._active[order_id]
                del self._order_starts[order_id]

    def apply_split(self, numerator, denominator, at):
        """Reconcile exact transformed whole shares after effective adapter split."""
        self.account.advance_to(at)
        if any(row['kind'] == 'split' and row['at'] == at
                and (row['numerator'], row['denominator']) == (numerator, denominator) for row in self._actions):
            return
        evidence = self._retained_action(at, kind='split', status='applied')
        supplied_ratio = Decimal(evidence['evidence']['ratio'])
        supplied_numerator, supplied_denominator = supplied_ratio.as_integer_ratio()
        if (supplied_numerator * denominator != numerator * supplied_denominator or self._active):
            raise InputError('SPY split ratio or order reconciliation disagrees with adapter action')
        before, adjusted = self._split_parts(numerator, denominator, at)
        if sum(adjusted.values()) != self.account.position_quantity(self.security_id):
            raise InputError('effective SPY split shares do not reconcile')
        for tranche in self._tranches.values():
            tranche['held_shares'] = 0
        for (entry_id, exit_id), new in adjusted.items():
            self._tranches[entry_id]['held_shares'] += new
            if exit_id is not None:
                self._exits[exit_id]['remaining'] = new
        self._actions.append({'kind': 'split', 'at': at, 'numerator': numerator,
            'account_action_id': evidence['evidence']['action_id'],
            'denominator': denominator, 'shares_before': sum(before.values()),
            'shares_after': sum(adjusted.values()),
            'allocation': [{'entry_id': entry_id, 'exit_id': exit_id, 'before': old,
                'after': adjusted[(entry_id, exit_id)]} for (entry_id, exit_id), old in before.items()]})
        self._verify_holdings()

    def reconcile_unresolved_action(self, at, *, reason):
        """Retain unresolved benchmark holdings and stop using their share basis."""
        self._close_action_orders(at, reason)
        self._action_blocked = True
        self._actions.append({'kind': 'unresolved_share_basis', 'at': at, 'reason': reason})
        self._refuse('SPY_corporate_action_position_unresolved', at, self.security_id, reason)
        self._verify_holdings()

    def _close_action_orders(self, at, reason):
        self.account.advance_to(at)
        for order_id, (side, key) in tuple(self._active.items()):
            order = self.account.order(order_id)
            if order is None:
                raise InputError('corporate action did not retain benchmark order history')
            if order.status in ACTIVE:
                order = self._cancel(order_id, at)
            if side == 'buy':
                self._entry_terminal(order, at, reason)
            else:
                self._exits[key]['active_order_id'] = None
                del self._active[order_id]
                del self._order_starts[order_id]

    def _retained_action(self, at, *, kind, status):
        matches = [row for row in self.account.snapshot()['corporate_actions']
            if row['status'] == status and row['evidence']['security_id'] == self.security_id
            and row['evidence']['kind'] == kind and row['evidence']['observed_at'] == _project(at)]
        if len(matches) != 1:
            raise InputError('exact retained benchmark corporate action required')
        return matches[0]

    def reconcile_terminal(self, at):
        """Record that authoritative benchmark terminal cash ended exposure."""
        self.account.advance_to(at)
        evidence = self._retained_action(at, kind='terminal_cash', status='applied')
        if (self.account.position_quantity(self.security_id)
                or any(self.account.order(key).status in ACTIVE for key in self._active)):
            raise InputError('SPY terminal adapter action has not closed exposure')
        if self._terminal:
            return
        self._close_action_orders(at, 'SPY_corporate_terminal')
        self._terminal = True
        for obligation in self._exits.values():
            if obligation['remaining']:
                obligation['corporate_terminal_shares'] = obligation['remaining']
                obligation['remaining'] = 0
        for tranche in self._tranches.values():
            tranche['corporate_terminal_shares'] = tranche['held_shares']
            tranche['held_shares'] = 0
        self._actions.append({'kind': 'terminal_cash', 'at': at,
            'account_action_id': evidence['evidence']['action_id'],
            'entitled_quantity': evidence['entitled_quantity'],
            'cash_receipt_id': evidence['cash_receipt_id']})
        self._refuse('SPY_corporate_terminal_is_not_a_matched_sell', at, self.security_id)

    def _verify_holdings(self):
        if (sum(row['held_shares'] for row in self._tranches.values())
                != self.account.position_quantity(self.security_id)):
            raise InputError('matched SPY tranches do not reconcile to account shares')

    def snapshot(self):
        """Detach source, execution timing, cash and unmatched obligations."""
        self._verify_holdings()
        unmatched_shares = sum(row['remaining'] for row in self._exits.values())
        return _project({'schema': 'gdr.exploratory-matched-SPY-runner.v1',
            'entries': list(self._tranches.values()),
            'source_entry_budgets': self._ledger.snapshot(), 'source_exits': self._source_exits,
            'exits': [row | {'exit_id': key} for key, row in self._exits.items()],
            'refusals': self._refusals, 'actions': self._actions,
            'account': self.account.snapshot(),
            'unmatched_exit_shares': unmatched_shares,
            'cash_transfers_between_sleeves': False,
            'comparison_parity_blocked': bool(self._refusals or self._active or unmatched_shares),
            'matched_SPY_parity_verified': False,
            'outcomes_evaluated': False, 'backtest_ready': False, 'qc_access_allowed': False,
            'broker_orders_allowed': False})
