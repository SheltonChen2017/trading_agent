"""Local order model for the bounded exploratory guidance pilot.

No provider, QC, broker or executable command-line interface. Inputs are
supplied explicitly. The two sleeves share clocks and signal-fill references,
with independent reservations, holdings, prices, fees and settled cash.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from fractions import Fraction

from data.financial_primitives import (
    exact_decimal_add as add, exact_decimal_multiply as mul,
    exact_decimal_subtract as sub, exact_decimal_sum as total,
)
from data.hashing import hash_bytes
from research.guidance_revision_drift.contracts import Candidate
from research.guidance_revision_drift.execution_contract import ExecutionContract
from research.guidance_revision_drift.exploratory_execution import (
    ACTIVE, ExploratoryExecutionError, LiquidityReference, LocalCorporateAction, LocalExecutionAdapter,
)
from research.guidance_revision_drift.exploratory_guidance import PilotGuidance
from research.guidance_revision_drift.exploratory_market import ExploratorySessionMarket
from research.guidance_revision_drift.exploratory_spy import MatchedSpyRunner
from research.guidance_revision_drift.input_contracts import InputError, amount, canonical_bytes, day, digest, identifier, utc
from research.guidance_revision_drift.order_planning import _affordable
from research.guidance_revision_drift.research_reference import CalendarInput, NY, ReferenceBook

ZERO = Decimal(0)
INITIAL_CASH = Decimal(100_000)
PRIORITY = {'program_drawdown': 1, 'position_stop': 2, 'guidance_invalidation': 3, 'time': 4, 'trim': 5}
MINUTE = timedelta(minutes=1)


def _clock(session: date, hour: int, minute: int = 0) -> datetime:
    return datetime.combine(session, time(hour, minute), NY).astimezone(timezone.utc)


def _floor(left: Decimal, right: Decimal) -> int:
    value = Fraction(left) / Fraction(right)
    return value.numerator // value.denominator


@dataclass(frozen=True, slots=True)
class PilotHalt:
    security_id: str
    start: datetime
    end: datetime | None
    source_sha256: str


@dataclass(slots=True)
class _Position:
    profile_id: str
    issuer_id: str
    entry_session: date
    entry_notional: Decimal
    entry_basis_shares: int


@dataclass(frozen=True, slots=True)
class _Exit:
    on: date
    reason: str
    quantity: int | None


class ExploratoryPilotRunner:
    """Process calendar sessions once in order; incomplete exposures remain visible."""

    def __init__(self, candidate: Candidate, calendar: CalendarInput, references: ReferenceBook,
                 contract: ExecutionContract, *, dataset_bytes: bytes, preparation_bytes: bytes,
                 expected_preparation_sha256: str, benchmark_security_id: str,
                 actions: tuple[LocalCorporateAction, ...], action_inventory_sha256: str,
                 cash_observations: tuple[datetime, ...], mode: str,
                 halts: tuple[PilotHalt, ...] = ()):
        if type(references) is not ReferenceBook or type(contract) is not ExecutionContract:
            raise InputError('exact exploratory reference and execution contracts required')
        self.guidance = PilotGuidance.bind(candidate, calendar, dataset_bytes=dataset_bytes,
                                           preparation_bytes=preparation_bytes,
                                           expected_preparation_sha256=expected_preparation_sha256)
        self.calendar = CalendarInput(calendar.canonical_bytes)
        self.references = ReferenceBook(references.canonical_bytes)
        self.contract = ExecutionContract(contract.canonical_bytes)
        self._reference_rows = self.references.to_dict()
        if self._reference_rows['calendar_sha256'] != self.guidance.calendar_sha256:
            raise InputError('pilot reference calendar mismatch')
        self.spy = identifier(benchmark_security_id)
        self._events = {item.profile_id: item for item in self.guidance.disclosures}
        if not 1 <= len(self._events) <= 5 or any(event.security_id == self.spy for event in self._events.values()):
            raise InputError('bounded pilot disclosure and distinct SPY scope required')
        sessions = self.calendar.sessions
        self._index = {session.session_date: index for index, session in enumerate(sessions)}
        self._slices = {}
        for item in self._events.values():
            start = self._index[item.entry_sessions[0]]
            tail = start + 27  # three entry opportunities, 20-session exit, five carry days
            if tail >= len(sessions) or sessions[tail].session_date > self.guidance.end:
                raise InputError('pilot requires every core and bounded tail calendar session')
            self._slices[item.profile_id] = frozenset(row.session_date for row in sessions[start:tail + 1])
        envelope = self.calendar.to_dict()
        if (day(envelope['covered_through']) < self.guidance.end
                or day(envelope['covered_from']) > self.guidance.start):
            raise InputError('calendar does not cover the full exploratory valuation horizon')
        self._sessions = tuple(row for row in sessions if self.guidance.start <= row.session_date <= self.guidance.end)
        self._calendar_sessions = sessions
        self._position = {}
        self._order_events, self._order_exits, self._buy_order, self._sell_order = {}, {}, {}, {}
        self._spy_events = {}
        self._pending, self._considered, self._uncertain_entry = {}, set(), set()
        self._outside_window_exits = set()
        self._controls_seen, self._invalidated = set(), {}
        self._refusals, self._valuation, self._market_sources = [], [], []
        self._high_water = INITIAL_CASH
        self._stopped = self._unresolved_close = False
        self._cursor = self._cash_cursor = 0
        self._last_result = None
        self._broken = False
        self._mode = mode
        first = self._sessions[0].open_utc
        self._actions = self._bind_actions(actions, action_inventory_sha256)
        self._action_inventory_sha256 = action_inventory_sha256
        self._cash_observations = self._bind_cash(cash_observations, first)
        self._halts = self._bind_halts(halts)
        self.strategy = LocalExecutionAdapter(calendar=self.calendar, contract=self.contract,
                                              settled_cash=INITIAL_CASH, at=first, mode=mode)
        self.benchmark = MatchedSpyRunner(calendar=self.calendar, contract=self.contract,
                                         settled_cash=INITIAL_CASH, at=first,
                                         security_id=self.spy, mode=mode)

    def _bind_actions(self, actions, expected_sha):
        if type(actions) is not tuple or len(actions) > 1024:
            raise InputError('bounded local action inventory required')
        known = {item.security_id for item in self._events.values()} | {self.spy}
        exact, seen, groups = [], set(), {}
        for item in actions:
            if type(item) is not LocalCorporateAction or item.security_id not in known or item.action_id in seen:
                raise InputError('unique action and scoped security required')
            item.__post_init__()
            if not self.guidance.start <= item.effective_at.astimezone(NY).date() <= self.guidance.end:
                raise InputError('action outside the declared exploratory date scope')
            seen.add(item.action_id)
            exact.append(item.projection())
            groups.setdefault((item.security_id, item.effective_at), []).append(item)
        if hash_bytes(canonical_bytes({'actions': exact})) != expected_sha:
            raise InputError('corporate action inventory hash mismatch')
        out = {}
        for (_, effective), group in groups.items():
            if len(group) > 1 and any(item.kind != 'dividend' for item in group):
                raise InputError('ambiguous same-open action share basis requires ordered source evidence')
            for item in group:
                target = max(item.effective_at, item.known_at, self._sessions[0].open_utc)
                for session in self._sessions:
                    if session.close_utc >= target:
                        out.setdefault(max(target, session.open_utc), []).append(deepcopy(item))
                        break
                else:
                    self._refusals.append({'at': None, 'reference': item.action_id,
                                            'reason': 'action_evidence_unavailable_inside_pilot'})
        return out

    def _bind_cash(self, values, first):
        if type(values) is not tuple or len(values) > 1024:
            raise InputError('bounded explicit cash service observations required')
        allowed = set(self.contract.to_dict()['settlement_business_days'])
        result, previous = [], None
        for value in values:
            if (type(value) is not datetime or value.utcoffset() != timedelta()
                    or value < first or value.astimezone(NY).date() > self.guidance.end
                    or value.astimezone(NY).date().isoformat() not in allowed
                    or (previous is not None and value <= previous)):
                raise InputError('ordered explicit cash service clock outside the supplied contract')
            result.append(value)
            previous = value
        return tuple(result)

    def _bind_halts(self, halts):
        if type(halts) is not tuple or len(halts) > 512:
            raise InputError('bounded supplied halt evidence required')
        known = {item.security_id for item in self._events.values()} | {self.spy}
        result = []
        for halt in halts:
            if (type(halt) is not PilotHalt or halt.security_id not in known
                    or type(halt.start) is not datetime or halt.start.utcoffset() != timedelta()
                    or not self.guidance.start <= halt.start.astimezone(NY).date() <= self.guidance.end
                    or (halt.end is not None and (type(halt.end) is not datetime
                        or halt.end.utcoffset() != timedelta() or halt.end <= halt.start
                        or halt.end.astimezone(NY).date() > self.guidance.end))):
                raise InputError('invalid scoped halt observation')
            digest(halt.source_sha256)
            result.append(deepcopy(halt))
        return tuple(result)

    def _halted(self, security, at, *, since=None):
        return any(halt.start <= at and (halt.end is None or (since or at) < halt.end)
                   for halt in self._halts if halt.security_id == security)

    def _record(self, at, reference, reason):
        self._refusals.append({'at': at.isoformat(), 'reference': reference, 'reason': str(reason)})

    def _cash_through(self, at):
        while self._cash_cursor < len(self._cash_observations):
            value = self._cash_observations[self._cash_cursor]
            if value > at:
                break
            self.strategy.observe_cash(value)
            self.benchmark.account.observe_cash(value)
            self._cash_cursor += 1

    def _liquidity(self, security, today):
        role = 'benchmark' if security == self.spy else 'stock'
        row = self.references.eligibility(self.calendar, security, today, role=role)
        proof = LiquidityReference(security, today, utc(row['cutoff']), amount(row['adv20']),
                                   row['reference_sha256']) if row['adv20'] not in (None, '0') else None
        return row, proof

    def _scoped(self, profile_id, today):
        return today in self._slices[profile_id]

    def _market_inventory(self, session, markets):
        if type(markets) is not tuple:
            raise InputError('explicit session market inventory required')
        allowed = {item.security_id for item in self._events.values()
                   if self._scoped(item.profile_id, session.session_date)}
        if allowed:
            allowed.add(self.spy)
        result = {}
        for market in markets:
            if (type(market) is not ExploratorySessionMarket or market.session != session
                    or market.security_id not in allowed or market.security_id in result
                    or (market.assumption_sha256 is not None
                        and market.assumption_sha256 != self.guidance.quote_condition_overlay_sha256)):
                raise InputError('market does not match bounded pilot session, identity or assumption')
            result[market.security_id] = market
        for identity in sorted(allowed - set(result)):
            self._record(session.open_utc, identity, 'missing_pilot_session_market')
        return result

    def _next_date(self, today):
        idx = self._index[today] + 1
        return self._calendar_sessions[idx].session_date if idx < len(self._calendar_sessions) else None

    def _schedule(self, security, on, reason, quantity, at):
        event = self._position[security].profile_id
        if on is None or not self._scoped(event, on):
            key = (self._position[security].profile_id, reason)
            if key not in self._outside_window_exits:
                self._outside_window_exits.add(key)
                self._record(at, security, reason + '_outside_pilot_exit_tail')
            if on is None:
                return
        previous = self._pending.setdefault(security, {}).get(reason)
        if previous is not None:
            on = min(on, previous.on)
            quantity = None if quantity is None or previous.quantity is None else max(quantity, previous.quantity)
        self._pending[security][reason] = _Exit(on, reason, quantity)

    def _schedule_invalidation(self, security, control, at):
        # The first cutoff at or after modeled source availability controls
        # this exit. Date-only input never receives a fabricated source clock.
        start = self._index[at.astimezone(NY).date()]
        for session in self._calendar_sessions[start:]:
            today = session.session_date
            if _clock(today, 10) >= at and control.available_by(self.calendar.cutoff(today)):
                self._schedule(security, today, 'guidance_invalidation', None, at)
                return
        self._record(at, security, 'guidance_invalidation_outside_pilot_exit_tail')

    def _controls(self, at):
        acknowledgements = []
        for control in self.guidance.controls:
            key = (control.profile_sha256, control.target_profile_id)
            if key in self._controls_seen or not control.available_by(at):
                continue
            self._controls_seen.add(key)
            if not control.invalidates(self._events[control.target_profile_id]):
                continue
            self._invalidated.setdefault(control.target_profile_id, control)
            for security, order_id in self._buy_order.items():
                if self._order_events[order_id] == control.target_profile_id:
                    order = self.strategy.order(order_id)
                    if order.status == 'open':
                        self.strategy.request_cancel(order_id, at)
                        acknowledgements.append(order_id)
            for security, position in self._position.items():
                if position.profile_id == control.target_profile_id:
                    self._schedule_invalidation(security, control, at)
        return acknowledgements

    def _actions_at(self, at):
        for action in self._actions.get(at, ()):
            account = self.benchmark.account if action.security_id == self.spy else self.strategy
            spy_split = action.security_id == self.spy and action.kind == 'split'
            try:
                valid_split = action.ratio is not None and action.cash_per_share is None
                if spy_split and valid_split and action.known_at <= action.effective_at == at:
                    numerator, denominator = action.ratio.as_integer_ratio()
                    self.benchmark.prepare_split(at, numerator=numerator, denominator=denominator)
                elif action.kind == 'split' and valid_split and action.known_at <= action.effective_at == at:
                    self._cancel_for_split(action.security_id, at)
                result = account.apply_corporate_action(action, observed_at=at)
                if result['status'] != 'applied':
                    self._record(at, action.action_id, result['reason'])
                    if action.security_id == self.spy and action.kind != 'dividend':
                        self.benchmark.reconcile_unresolved_action(at, reason=result['reason'])
                    continue
                if spy_split:
                    self.benchmark.apply_split(numerator, denominator, at)
                elif action.security_id == self.spy and action.kind == 'terminal_cash':
                    self.benchmark.reconcile_terminal(at)
                elif action.kind == 'split' and action.security_id in self._position:
                    self._rebase_position(action, at)
                elif action.kind == 'terminal_cash' and action.security_id in self._position:
                    self._position.pop(action.security_id)
                    self._pending.pop(action.security_id, None)
                    self.benchmark.register_strategy_terminal(action.security_id, at, liquidity=None,
                                                              action_id=action.action_id)
            except InputError as err:
                self._record(at, action.action_id, err)
                if action.kind != 'dividend':
                    # A split/calculation disagreement must not permit an ordinary
                    # marker to treat the ambiguous shares as valued or tradable.
                    self._broken = True
                    raise

    def _cancel_for_split(self, security, at):
        order_id = self._sell_order.get(security)
        if order_id is None:
            return
        if self.strategy.order(order_id).status == 'open':
            self.strategy.request_cancel(order_id, at)
            self.strategy.acknowledge_cancel(order_id, at)
            self._record(at, order_id, 'pre_split_sell_cancelled_for_share_basis_reconciliation')

    def _rebase_position(self, action, at):
        position = self._position[action.security_id]
        shares = mul(Decimal(position.entry_basis_shares), action.ratio)
        if shares != int(shares):
            raise InputError('split adjusted entry cost requires exact share basis')
        position.entry_basis_shares = int(shares)
        for reason, request in self._pending.get(action.security_id, {}).items():
            if request.quantity is not None:
                quantity = mul(Decimal(request.quantity), action.ratio)
                # Risk trims are recomputed at the next close if fractional.
                if quantity != int(quantity):
                    self._record(at, action.action_id, 'fractional_split_trim_intent_unresolved')
                    quantity = ZERO
                self._pending[action.security_id][reason] = _Exit(request.on, reason, int(quantity))

    def _opening_exits(self, at, today, expectations, liquidity, markets):
        for security, position in sorted(self._position.items()):
            due = [item for item in self._pending.get(security, {}).values() if item.on <= today]
            if not due or not self._scoped(position.profile_id, today):
                continue
            highest = min(due, key=lambda item: PRIORITY[item.reason])
            held = self.strategy.position_quantity(security)
            remaining = min(held, max(held if item.quantity is None else item.quantity for item in due))
            if not remaining:
                continue
            row, bound, market = expectations.get(security), liquidity.get(security), markets.get(security)
            if (row is None or bound is None or market is None or row['issuer_id'] != position.issuer_id
                    or row['symbol'] != market.symbol or 'security_not_listed' in row['reasons']):
                self._record(at, security, 'exit_waits_for_dated_identity_market_and_liquidity')
                continue
            order_id = self._sell_order.get(security)
            order = self.strategy.order(order_id) if order_id else None
            try:
                if order is not None and order.status in ACTIVE:
                    if order.symbol != market.symbol:
                        raise ExploratoryExecutionError('carried_exit_symbol_requires_reconciliation')
                    self.strategy.continue_sell(order_id, at=at, liquidity=bound,
                                                remaining_quantity=max(remaining, order.remaining))
                else:
                    order_id = self._order_id('EXIT')
                    self.strategy.submit(order_id=order_id, security_id=security, symbol=market.symbol,
                                         side='sell', quantity=remaining, submitted_at=at, liquidity=bound)
                    self._sell_order[security] = order_id
                self._order_exits[order_id] = highest.reason
            except ExploratoryExecutionError as err:
                self._record(at, order_id, err)

    def _entry_capacity(self, markets, expectations, at):
        marks, sectors, gross = {}, {}, ZERO
        for security, held in self.strategy.positions.items():
            if not held:
                continue
            market, reference = markets.get(security), expectations.get(security)
            position = self._position[security]
            try:
                if (market is None or reference is None or reference['sector'] is None
                        or reference['issuer_id'] != position.issuer_id or reference['symbol'] != market.symbol):
                    raise InputError('missing held security valuation or sector at decision')
                quote = market.quote_at(at)
                marks[security] = mul(add(quote.bid, quote.ask), Decimal('0.5'))
            except InputError as err:
                self._record(at, security, err)
                return None
            value = mul(marks[security], Decimal(held))
            sector = reference['sector']
            sectors[sector] = add(sectors.get(sector, ZERO), value)
            gross = add(gross, value)
        nav = self.strategy.mark_to_market(marks, at=at)['nav']
        return None if nav is None else (amount(nav), gross, sectors)

    def _entries(self, at, today, markets, expectations, liquidity, spy_market):
        cutoff = self.calendar.cutoff(today)
        ranked = []
        for event in self._events.values():
            if event.profile_id in self._considered or today not in event.entry_sessions:
                continue
            if not event.available_by(cutoff):
                if today == event.entry_sessions[-1]:
                    self._considered.add(event.profile_id)
                    self._record(at, event.profile_id, 'stale_event')
                continue
            closer = any(other.issuer_id == event.issuer_id and other.date_label == event.date_label
                         and other.published_at == event.published_at and other.fiscal_end < event.fiscal_end
                         and other.available_by(cutoff) for other in self._events.values())
            if closer:
                self._considered.add(event.profile_id)
                self._record(at, event.profile_id, 'same_disclosure_has_nearer_fiscal_year')
                continue
            reference = expectations.get(event.security_id)
            if reference is None or not reference['eligible']:
                if reference is None or any(reason.startswith(('missing_', 'ambiguous_', 'insufficient_'))
                                            or 'unavailable' in reason for reason in reference['reasons']):
                    self._uncertain_entry.add(event.profile_id)
                for reason in (reference['reasons'] if reference else ('missing_entry_reference',)):
                    self._record(at, event.profile_id, reason)
                if today == event.entry_sessions[-1]:
                    self._considered.add(event.profile_id)
                continue
            self._considered.add(event.profile_id)
            if event.profile_id in self._uncertain_entry:
                self._record(at, event.profile_id, 'earlier_opportunity_evidence_incomplete')
                continue
            if reference['issuer_id'] != event.issuer_id:
                self._record(at, event.profile_id, 'guidance_reference_issuer_mismatch')
                continue
            result = event.evaluate()
            if not result.passes_arithmetic:
                for reason in result.refusal_reasons:
                    self._record(at, event.profile_id, reason)
                continue
            ranked.append((event, result))
        ranked.sort(key=lambda item: (
            -Fraction(item[1].current_revenue_midpoint) / Fraction(item[1].previous_revenue_midpoint),
            -Fraction(item[1].current_eps_midpoint) / Fraction(item[1].previous_eps_midpoint),
            item[0].security_id, item[0].fiscal_end, item[0].profile_id))
        capacity = self._entry_capacity(markets, expectations, at) if ranked and not self._stopped else None
        pending_issuers = {row.issuer_id for row in self._position.values()}
        spy_risk = self.benchmark.account.snapshot() if ranked else None
        for event, _ in ranked:
            security, market = event.security_id, markets.get(event.security_id)
            row = expectations[security]
            try:
                if (event.profile_id in self._invalidated or self._stopped or self._unresolved_close
                        or capacity is None):
                    raise InputError('entry_disabled_by_control_or_valuation')
                if (any(item.quantity != 0 for security, intents in self._pending.items()
                        if security in self._position for item in intents.values())
                        or any(self.strategy.order(order_id).status in ACTIVE
                               for order_id in self._sell_order.values())):
                    raise InputError('exits_or_trims_pending')
                if event.issuer_id in pending_issuers:
                    raise InputError('issuer_already_held_or_pending')
                if (spy_risk['terminal_security_ids']
                        or any(action['status'] == 'unresolved' for action in spy_risk['corporate_actions'])):
                    raise InputError('SPY_action_evidence_blocks_new_exposure')
                if self._halted(security, at) or self._halted(self.spy, at):
                    raise InputError('known_halt_blocks_paired_entry')
                if market is None or market.symbol != row['symbol'] or spy_market is None or self.spy not in liquidity:
                    raise InputError('missing_paired_decision_market_or_SPY_liquidity')
                if not expectations[self.spy]['eligible']:
                    raise InputError('benchmark_reference_not_eligible')
                quote = market.decision_quote(at)
                spy_market.decision_quote(at)
                nav, gross, sectors = capacity
                sector = row['sector']
                limit = mul(quote.ask, Decimal('1.01'))
                bound = liquidity[security]
                position_budget = min(mul(nav, Decimal('0.05')), Decimal(5000),
                                      mul(bound.adv20_dollars, Decimal('0.001')),
                                      sub(mul(nav, Decimal('0.50')), gross),
                                      sub(mul(nav, Decimal('0.15')), sectors.get(sector, ZERO)))
                shares = min(_floor(max(ZERO, position_budget), limit),
                             _affordable(self.strategy.cash_available, limit, self._mode))
                if not shares:
                    raise InputError('zero_whole_shares_under_unchanged_caps')
                order_id = self._order_id('ENTRY')
                self.strategy.submit(order_id=order_id, security_id=security, symbol=market.symbol,
                                     side='buy', quantity=shares, submitted_at=at, liquidity=bound, limit=limit)
                self._order_events[order_id] = event.profile_id
                self._buy_order[security] = order_id
                pending_issuers.add(event.issuer_id)
                notional = mul(limit, Decimal(shares))
                sectors[sector] = add(sectors.get(sector, ZERO), notional)
                capacity = (nav, add(gross, notional), sectors)
            except InputError as err:
                self._record(at, event.profile_id, err)

    def _order_id(self, prefix):
        return f'{prefix}-{len(self._order_events) + len(self._order_exits) + 1}'

    def _active_spy(self, today):
        return tuple(fill_id for fill_id, event in self._spy_events.items() if self._scoped(event, today))

    def _fills(self, at, today, markets, spy_market, spy_liquidity):
        spy_executable = None if self._halted(self.spy, at, since=at - MINUTE) else spy_market
        self.benchmark.process(spy_executable, at=at, liquidity=spy_liquidity, source_fill_ids=self._active_spy(today))
        for order_ids in (self._sell_order, self._buy_order):
            for security, order_id in sorted(order_ids.items()):
                order = self.strategy.order(order_id)
                market = markets.get(security)
                if (market is None or order.status not in ACTIVE or order.session_date != today
                        or order.submitted_at >= at):
                    continue
                if self._halted(security, at, since=at - MINUTE):
                    self._record(at, order_id, 'known_halt_blocks_execution_callback')
                    continue
                held_before = self.strategy.position_quantity(security)
                try:
                    fill = self.strategy.process(order_id, market, callback_at=at)
                except InputError as err:
                    self._record(at, order_id, err)
                    continue
                if fill is None:
                    continue
                if fill.side == 'buy':
                    self._strategy_buy(fill, today, spy_executable, spy_liquidity)
                else:
                    self._strategy_sell(fill, held_before, spy_liquidity)

    def _strategy_buy(self, fill, today, spy_market, spy_liquidity):
        event = self._events[self._order_events[fill.order_id]]
        position = self._position.setdefault(fill.security_id, _Position(
            event.profile_id, event.issuer_id, today, ZERO, 0))
        position.entry_notional = add(position.entry_notional, fill.notional)
        position.entry_basis_shares += fill.quantity
        self._spy_events[fill.fill_id] = event.profile_id
        self.benchmark.register_strategy_buy(fill, market=spy_market, liquidity=spy_liquidity)
        if position.profile_id in self._invalidated:
            self._schedule_invalidation(fill.security_id, self._invalidated[position.profile_id], fill.at)

    def _strategy_sell(self, fill, held_before, spy_liquidity):
        reason = self._order_exits[fill.order_id]
        for code, request in self._pending.get(fill.security_id, {}).items():
            if request.quantity is not None:
                self._pending[fill.security_id][code] = _Exit(request.on, code, max(0, request.quantity - fill.quantity))
        if held_before == fill.quantity:
            self._position.pop(fill.security_id)
            self._pending.pop(fill.security_id, None)
        self.benchmark.register_strategy_sell(fill, held_before=held_before, liquidity=spy_liquidity, reason=reason)

    def _daily_mark(self, security, session, observation):
        rows = [row for row in self._reference_rows['daily_bars']
                if row['security_id'] == security and day(row['session_date']) == session.session_date
                and session.close_utc <= utc(row['published_at']) <= observation
                and utc(row['validated_at']) <= observation]
        if len(rows) != 1 or rows[0]['raw_close'] is None:
            return None
        close = amount(rows[0]['raw_close'])
        return close if close > ZERO else None

    def _closing(self, session, expectations):
        today = session.session_date
        close, observation = session.close_utc, _clock(today, 18)
        marks = {}
        for security, position in self._position.items():
            reference = expectations.get(security)
            mapped = (reference is not None and reference['issuer_id'] == position.issuer_id
                      and reference['symbol'] is not None)
            marks[security] = self._daily_mark(security, session, observation) if mapped else None
        spy_reference = expectations.get(self.spy)
        benchmark_marks = {self.spy: self._daily_mark(self.spy, session, observation)
                           if spy_reference is not None and spy_reference['symbol'] == 'SPY' else None}
        strategy = self.strategy.mark_to_market(marks, at=close)
        benchmark = self.benchmark.account.mark_to_market(benchmark_marks, at=close)
        self._valuation.append({'date': today.isoformat(), 'observation': observation.isoformat(),
                                'effective_account_clock': close.isoformat(),
                                'strategy': strategy, 'benchmark': benchmark})
        nav = None if strategy['nav'] is None else amount(strategy['nav'])
        self._unresolved_close = nav is None or benchmark['nav'] is None
        if self._unresolved_close:
            self._record(observation, today.isoformat(), 'daily_close_valuation_incomplete')
        if nav is not None:
            self._high_water = max(self._high_water, nav)
            self._stopped = self._stopped or nav <= mul(self._high_water, Decimal('0.85'))
        gross = mul(nav, Decimal('0.50')) if nav is not None else ZERO
        sectors = {}
        next_day = self._next_date(today)
        for security, position in sorted(self._position.items()):
            shares = self.strategy.position_quantity(security)
            value = strategy['positions'][security]
            mark = marks[security] if value['value'] is not None else None
            stop = (mark is not None and mul(mark, Decimal(position.entry_basis_shares))
                    <= mul(position.entry_notional, Decimal('0.90')))
            reason = ('program_drawdown' if self._stopped else 'position_stop' if stop else 'time'
                      if self._index[today] + 1 >= self._index[position.entry_session] + 20 else None)
            if reason is not None:
                self._schedule(security, next_day, reason, None, observation)
            if (reason or any(item.quantity is None for item in self._pending.get(security, {}).values())
                    or nav is None or mark is None):
                continue
            reference = expectations.get(security)
            if reference is None or reference['sector'] is None or reference['issuer_id'] != position.issuer_id:
                self._record(observation, security, 'dated_sector_missing_for_risk_trim')
                continue
            sector = reference['sector']
            room = sectors.get(sector, mul(nav, Decimal('0.15')))
            target = max(ZERO, min(mul(nav, Decimal('0.05')), room, gross))
            retain = min(shares, _floor(target, mark))
            used = mul(mark, Decimal(retain))
            gross, sectors[sector] = sub(gross, used), sub(room, used)
            if retain < shares:
                self._schedule(security, next_day, 'trim', shares - retain, observation)

    def _run_session(self, session, markets):
        today = session.session_date
        decision, cancellation = _clock(today, 10), _clock(today, 10, 5)
        expectations, liquidity = {}, {}
        required = set(markets) | set(self._position) | {item.security_id for item in self._events.values()
                                                         if today in item.entry_sessions}
        in_pilot_slice = any(self._scoped(event.profile_id, today) for event in self._events.values())
        if in_pilot_slice or self.benchmark.account.position_quantity(self.spy):
            required.add(self.spy)
        for security in sorted(required):
            row, proof = self._liquidity(security, today)
            expectations[security] = row
            if proof is not None:
                liquidity[security] = proof
        spy_market = markets.get(self.spy)
        spy_liquidity = liquidity.get(self.spy)
        if spy_market is not None and expectations[self.spy]['symbol'] != spy_market.symbol:
            self._record(session.open_utc, self.spy, 'benchmark_dated_identity_mismatch')
            spy_market = spy_liquidity = None

        clocks = {session.open_utc, decision, cancellation, session.close_utc}
        if markets or self._position or self.benchmark.account.position_quantity(self.spy):
            cursor = session.open_utc + MINUTE
            while cursor <= session.close_utc:
                clocks.add(cursor)
                cursor += MINUTE
        clocks.update(at for at in self._actions if session.open_utc <= at <= session.close_utc)
        clocks.update(row.published_at for row in self.guidance.controls
                      if row.published_at is not None and session.open_utc < row.published_at <= session.close_utc)
        for at in sorted(clocks):
            self._cash_through(at)
            self.strategy.advance_to(at)
            self._actions_at(at)
            cancels = self._controls(at)
            on_minute = not (at - session.open_utc) % MINUTE
            if at == decision:
                self.benchmark.start_session(at, liquidity=spy_liquidity, source_fill_ids=self._active_spy(today))
                self._opening_exits(at, today, expectations, liquidity, markets)
                self._entries(at, today, markets, expectations, liquidity, spy_market)
            if at == cancellation:
                for order_id in self._buy_order.values():
                    if self.strategy.order(order_id).status == 'open':
                        self.strategy.request_cancel(order_id, at)
                        cancels.append(order_id)
            if on_minute and at > session.open_utc:
                self._fills(at, today, markets, spy_market, spy_liquidity)
            for order_id in cancels:
                self.strategy.acknowledge_cancel(order_id, at)
        self.benchmark.close_session(session.close_utc)
        self._closing(session, expectations)

    def step_session(self, session_date: date, markets: tuple[ExploratorySessionMarket, ...]):
        if self._broken or self._cursor >= len(self._sessions):
            raise InputError('pilot session dispatch closed')
        session = self._sessions[self._cursor]
        if type(session_date) is not date or session_date != session.session_date:
            raise InputError('pilot sessions require continuous chronological dispatch')
        inventory = self._market_inventory(session, markets)
        self._market_sources.append({'date': session_date.isoformat(),
                                     'sessions': {key: row.sha256 for key, row in sorted(inventory.items())}})
        try:
            self._run_session(session, inventory)
        except Exception:
            self._broken = True
            raise
        self._cursor += 1

    def finish(self):
        """Value retained accounts through scope end and preserve residual obligations."""
        if self._broken or self._cursor != len(self._sessions):
            raise InputError('pilot session dispatch incomplete or failed')
        if self._last_result is None:
            self._cash_through(_clock(self.guidance.end, 23, 59))
            self._last_result = self.snapshot()
        return deepcopy(self._last_result)

    def snapshot(self):
        strategy, benchmark = self.strategy.snapshot(), self.benchmark.snapshot()
        remaining = bool(strategy['retained_position_count'] or strategy['unresolved_receivables']
                         or strategy['open_order_ids'] or benchmark['unmatched_exit_shares']
                         or benchmark['account']['retained_position_count']
                         or benchmark['account']['unresolved_receivables']
                         or benchmark['account']['open_order_ids'])
        event_coverage = {key: tuple(day.isoformat() for day in sorted(days)) for key, days in self._slices.items()}
        return deepcopy({
            'schema': 'gdr.exploratory-pilot-runner.v1',
            'scope': 'supplied_event_exploratory_model',
            'modeled_date_range': (self.guidance.start.isoformat(), self.guidance.end.isoformat()),
            'preparation_sha256': self.guidance.preparation_sha256,
            'guidance_dataset_sha256': self.guidance.dataset_sha256,
            'calendar_sha256': self.guidance.calendar_sha256,
            'reference_sha256': self.references.sha256,
            'execution_contract_sha256': self.contract.sha256,
            'corporate_action_inventory_sha256': self._action_inventory_sha256,
            'cash_observation_sha256': hash_bytes(canonical_bytes(
                {'clocks': [clock.isoformat() for clock in self._cash_observations]})),
            'event_execution_sessions': event_coverage,
            'market_source_sessions': self._market_sources,
            'first_cash_at': self._sessions[0].open_utc.isoformat(),
            'sessions_processed': self._cursor,
            'sessions_remaining': len(self._sessions) - self._cursor,
            'failed_session_dispatch': self._broken,
            'considered_profile_ids': sorted(self._considered),
            'invalidated_profile_ids': sorted(self._invalidated),
            'pending_strategy_exits': {security: [
                {'date': item.on.isoformat(), 'reason': item.reason, 'quantity': item.quantity}
                for item in sorted(intents.values(), key=lambda value: (value.on, PRIORITY[value.reason]))
                if item.quantity != 0] for security, intents in sorted(self._pending.items())},
            'guidance_evidence_gaps': self.guidance.unresolved,
            'refusals': self._refusals,
            'close_valuation': self._valuation,
            'program_drawdown_stopped': self._stopped,
            'strategy': strategy,
            'benchmark': benchmark,
            'residual_position_order_or_receivable': remaining,
            'full_lifecycle_evidence_verified': False,
            'halt_observations': [{'security_id': item.security_id, 'start': item.start.isoformat(),
                                   'end': None if item.end is None else item.end.isoformat(),
                                   'source_sha256': item.source_sha256} for item in self._halts],
            'historical_halt_status_verified': False,
            'matched_SPY_parity_verified': False,
            'idle_cash_yield': '0',
            'point_in_time_data': False,
            'historical_availability_verified': False,
            'source_execution_qualified': False,
            'native_execution_verified': False,
            'backtest_ready': False,
            'qc_access_allowed': False,
            'broker_orders_allowed': False,
        })
