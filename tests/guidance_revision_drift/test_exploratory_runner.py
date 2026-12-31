"""Invented end-to-end order, quote, corporate-action and cash inputs."""
from __future__ import annotations

from dataclasses import FrozenInstanceError, replace
from datetime import date, timedelta
from decimal import Decimal
from unittest import TestCase
from unittest.mock import patch

from data.hashing import hash_bytes
from research.guidance_revision_drift.contracts import load_candidate
from research.guidance_revision_drift.execution_contract import default_contract
from research.guidance_revision_drift.exploratory_execution import LocalCorporateAction
from research.guidance_revision_drift.exploratory_guidance import PilotGuidance
from research.guidance_revision_drift.exploratory_market import ExploratorySessionMarket
from research.guidance_revision_drift.exploratory_runner import ExploratoryPilotRunner, PilotHalt
from research.guidance_revision_drift.historical_market import instant_ns
from research.guidance_revision_drift.input_contracts import InputError, canonical_bytes
from research.guidance_revision_drift.research_reference import ReferenceBook
from tests.guidance_revision_drift.test_exploratory_execution import SOURCE, at, calendar, market, stamp
from tests.guidance_revision_drift.test_exploratory_preparation import prepare
from tests.guidance_revision_drift.test_guidance_dataset import build, profile, scope

SEC, SPY, ISSUER = 'fixture-common', 'SPY-invented', 'fixture-issuer'


def weekdays(start, end):
    return tuple(start + timedelta(days=number) for number in range(1 + (end - start).days)
                 if (start + timedelta(days=number)).weekday() < 5)


def invent(*, with_stop=True, actions=True, reference_gap=False, lowered=False, terminal=False, halt_exit=False):
    sessions = weekdays(date(2024, 7, 1), date(2025, 12, 31))
    schedule = calendar(sessions)
    publication = date(2025, 2, 3)
    rows = [profile(), profile('fixture-d2', publication.isoformat(), 'fixture-d1',
        revenue={'lower': '105', 'upper': '115', 'kind': 'range'},
        eps={'lower': '1.2', 'upper': '2.2', 'kind': 'range'})]
    if lowered:
        rows.append(profile('fixture-d3', '2025-02-06', 'fixture-d2',
                            revenue={'lower': '103', 'upper': '113', 'kind': 'range'}))
    dataset = build(tuple(rows), scoped=scope(ids=tuple(row.to_dict()['profile_id'] for row in rows)))
    prep = canonical_bytes(prepare(dataset))
    entry, exit_at = date(2025, 2, 6), date(2025, 2, 7)
    now = '2024-06-20T18:00:00Z'
    dates = {'valid_from': '2024-07-01', 'valid_through': '2025-12-31',
             'published_at': now, 'received_at': now, 'validated_at': now}
    ref = {'security_id': SEC, 'issuer_id': ISSUER, 'symbol': 'INVENTED',
           'exchange': 'NYSE', 'instrument_type': 'COMMON_STOCK', 'primary': True,
           'sector': 'Technology', 'status': 'listed', 'listed_on': sessions[0].isoformat(), **dates}
    stocks = [ref]
    if reference_gap:
        stocks = [ref | {'valid_from': exit_at.isoformat()}]
    bars = []
    for day in sessions:
        if day < date(2024, 12, 1) or day > date(2025, 4, 1):
            continue
        for identity, price in ((SEC, '8' if day == entry and with_stop else '10'), (SPY, '20')):
            when = stamp(at(day, 16))
            bars.append({'security_id': identity, 'session_date': day.isoformat(), 'raw_close': price,
                         'volume': 10_000_000, 'published_at': when, 'received_at': when, 'validated_at': when})
    references = ReferenceBook.from_dict({'schema': 'gdr.research-reference.v1',
        'calendar_sha256': schedule.sha256, 'references': [*stocks, ref | {
            'security_id': SPY, 'issuer_id': 'fixture-spy', 'symbol': 'SPY',
            'instrument_type': 'ETF', 'sector': None}], 'daily_bars': bars})
    action_list, cash_clocks = (), ()
    if actions:
        payment = date(2025, 2, 10)
        action_list = (LocalCorporateAction('TEST-STOCK-DIV', SEC, 'INVENTED', 'dividend',
            at(exit_at, 9, 30), at(exit_at, 8), SOURCE, cash_per_share=Decimal('0.25'), payment_on=payment),
            LocalCorporateAction('TEST-SPY-DIV', SPY, 'SPY', 'dividend',
            at(exit_at, 9, 30), at(exit_at, 8), SOURCE, cash_per_share=Decimal('0.50'), payment_on=payment))
        cash_clocks = (at(payment, 9),)
    if terminal:
        action_list = (LocalCorporateAction('TEST-TERMINAL', SEC, 'INVENTED', 'terminal_cash',
            at(exit_at, 9, 30), at(exit_at, 8), SOURCE, cash_per_share=Decimal('11'),
            payment_on=date(2025, 2, 10)),)
    candidate = load_candidate()
    params = {'dataset_bytes': dataset.canonical_bytes, 'preparation_bytes': prep,
              'expected_preparation_sha256': hash_bytes(prep)}
    runner = ExploratoryPilotRunner(candidate, schedule, references, default_contract(
        sessions, calendar_source_sha256=SOURCE), **params, benchmark_security_id=SPY,
        actions=action_list, action_inventory_sha256=hash_bytes(canonical_bytes(
            {'actions': [item.projection() for item in action_list]})), cash_observations=cash_clocks, mode='base',
        halts=(PilotHalt(SEC, at(exit_at, 9, 30), None, SOURCE),) if halt_exit else ())
    return runner, schedule, entry, exit_at, candidate, params


def observations(schedule, day, volume=100_000):
    items = []
    for security, symbol, role, price in ((SEC, 'INVENTED', 'stock', '10'), (SPY, 'SPY', 'benchmark', '20')):
        decision = {'t': stamp(at(day, 9, 59, 59)), 'bx': 'N', 'bp': price, 'bs': 100,
                    'ap': price, 'as': 100, 'ax': 'N', 'c': ['R'], 'z': 'A'}
        quotes = [decision, *(decision | {'t': stamp(at(day, minute=minute, second=59))}
                              for minute in range(4))]
        batch = market(day=day, price=price, volume=volume, security=security,
                       symbol=symbol, role=role, quotes=quotes, minutes=tuple(range(4)), calendar_input=schedule)
        items.append(ExploratorySessionMarket((batch.quote_batch,), batch.minute_rows))
    return tuple(items)


def reach_entry(runner, schedule, entry):
    for session in schedule.sessions:
        day = session.session_date
        if date(2025, 1, 1) <= day < entry:
            runner.step_session(day, ())


class ExploratoryRunnerTests(TestCase):
    def test_five_event_interface_binds_date_only_without_evaluating_arithmetic(self):
        runner, schedule, entry, _, candidate, params = invent()
        with patch('research.guidance_revision_drift.exploratory_guidance.evaluate_range_revisions',
                   side_effect=AssertionError('input binding evaluated financial arithmetic')):
            binding = PilotGuidance.bind(candidate, schedule, **params)
        event, = binding.disclosures
        self.assertEqual(event.entry_sessions[0], entry)
        self.assertIsNone(event.published_at)
        self.assertEqual(len(runner.snapshot()['event_execution_sessions'][event.profile_id]), 28)
        with self.assertRaisesRegex(InputError, 'identity'):
            PilotGuidance.bind(candidate, schedule, **(params | {'expected_preparation_sha256': '0' * 64}))

    def test_separate_causal_entries_exits_dividends_and_settlement(self):
        runner, schedule, entry, exit_at, _, _ = invent()
        reach_entry(runner, schedule, entry)
        runner.step_session(entry, observations(schedule, entry))
        before = runner.snapshot()
        sf, = before['strategy']['fills']
        bf, = before['benchmark']['account']['fills']
        self.assertEqual(sf['side'], 'buy')
        self.assertLess(sf['at'], bf['at'])
        self.assertEqual(Decimal(before['benchmark']['entries'][0]['budget']),
                         Decimal(sf['notional']) + Decimal(sf['fee']))
        runner.step_session(exit_at, observations(schedule, exit_at))
        accounts = runner.snapshot()
        for account in (accounts['strategy'], accounts['benchmark']['account']):
            self.assertEqual([fill['side'] for fill in account['fills']], ['buy', 'sell'])
            self.assertEqual(account['retained_position_count'], 0)
            self.assertEqual(account['unresolved_receivables'], 2)
            sale, = [item for item in account['receivables'] if 'fill/' in item['receipt_id']]
            self.assertEqual(sale['settlement_on'], '2025-02-10')
            self.assertFalse(sale['released'])
        monday = date(2025, 2, 10)
        runner.step_session(monday, observations(schedule, monday))
        self.assertEqual(runner.snapshot()['strategy']['unresolved_receivables'], 0)
        self.assertEqual(runner.snapshot()['benchmark']['account']['unresolved_receivables'], 0)

    def test_incomplete_prior_reference_never_moves_to_a_later_opportunity(self):
        runner, schedule, entry, exit_at, _, _ = invent(reference_gap=True)
        reach_entry(runner, schedule, entry)
        runner.step_session(entry, observations(schedule, entry))
        runner.step_session(exit_at, observations(schedule, exit_at))
        result = runner.snapshot()
        self.assertEqual(result['strategy']['orders'], [])
        self.assertIn('earlier_opportunity_evidence_incomplete', {item['reason'] for item in result['refusals']})

    def test_session_quote_index_includes_inclusive_end_and_refuses_chain_gap(self):
        _, schedule, entry, _, _, _ = invent()
        ordinary = market(day=entry, calendar_input=schedule)
        source = ordinary.quote_batch
        cutoff = instant_ns(at(entry, 10))
        empty_bytes = canonical_bytes({'symbol': source.symbol, 'quotes': None, 'next_page_token': None})
        empty = replace(source, raw_pages=(empty_bytes,), capture_end_ns=cutoff - 1)
        later = replace(source, capture_start_ns=cutoff)
        precise = ExploratorySessionMarket((empty, later), ordinary.minute_rows)
        self.assertEqual(precise.quote_at(at(entry, 10, 1)).timestamp_ns, instant_ns(at(entry, second=59)))
        with self.assertRaisesRegex(InputError, 'no observed'):
            precise.quote_at(at(entry))
        with self.assertRaisesRegex(InputError, 'gap or overlap'):
            ExploratorySessionMarket((empty, replace(later, capture_start_ns=cutoff + 1)), ordinary.minute_rows)
        with self.assertRaises(FrozenInstanceError):
            precise.sha256 = '0' * 64

    def test_missing_market_does_not_invent_fills_or_advance_out_of_order(self):
        runner, schedule, entry, exit_at, _, _ = invent()
        with self.assertRaisesRegex(InputError, 'chronological'):
            runner.step_session(exit_at, ())
        with self.assertRaisesRegex(InputError, 'incomplete'):
            runner.finish()
        reach_entry(runner, schedule, entry)
        runner.step_session(entry, ())
        result = runner.snapshot()
        self.assertEqual(result['strategy']['fills'], [])
        self.assertEqual(sum(item['reason'] == 'missing_pilot_session_market' for item in result['refusals']), 2)
        self.assertFalse(result['backtest_ready'])

    def test_later_comparable_lowering_triggers_next_cutoff_even_without_new_signal(self):
        runner, schedule, entry, friday, _, _ = invent(with_stop=False, actions=False, lowered=True)
        reach_entry(runner, schedule, entry)
        runner.step_session(entry, observations(schedule, entry))
        runner.step_session(friday, observations(schedule, friday))
        friday_record = runner.snapshot()
        self.assertEqual([row['side'] for row in friday_record['strategy']['fills']], ['buy'])
        self.assertEqual(friday_record['invalidated_profile_ids'], ['fixture-d2'])
        monday = date(2025, 2, 10)
        runner.step_session(monday, observations(schedule, monday))
        exit_record = runner.snapshot()
        self.assertEqual([row['side'] for row in exit_record['strategy']['fills']], ['buy', 'sell'])
        self.assertEqual(exit_record['benchmark']['source_exits'][0]['reason'], 'guidance_invalidation')

    def test_stock_terminal_cash_has_no_simulated_stock_sale_and_schedules_own_spy_unwind(self):
        runner, schedule, entry, friday, _, _ = invent(with_stop=False, actions=False, terminal=True)
        reach_entry(runner, schedule, entry)
        runner.step_session(entry, observations(schedule, entry))
        runner.step_session(friday, observations(schedule, friday))
        result = runner.snapshot()
        self.assertEqual([row['side'] for row in result['strategy']['fills']], ['buy'])
        self.assertEqual(result['strategy']['retained_position_count'], 0)
        claim, = result['strategy']['receivables']
        self.assertEqual(claim['receipt_id'], 'action/TEST-TERMINAL')
        self.assertFalse(claim['released'])
        source_exit, = result['benchmark']['source_exits']
        self.assertEqual(source_exit['kind'], 'source_corporate_terminal')
        self.assertIn('TEST-TERMINAL', str(source_exit))
        self.assertEqual([row['side'] for row in result['benchmark']['account']['fills']], ['buy', 'sell'])

    def test_known_halt_preserves_exposure_and_open_risk_exit(self):
        runner, schedule, entry, friday, _, _ = invent(halt_exit=True)
        reach_entry(runner, schedule, entry)
        runner.step_session(entry, observations(schedule, entry))
        runner.step_session(friday, observations(schedule, friday))
        result = runner.snapshot()
        self.assertEqual([row['side'] for row in result['strategy']['fills']], ['buy'])
        self.assertEqual(result['pending_strategy_exits'][SEC][0]['reason'], 'position_stop')
        self.assertEqual(len(result['strategy']['open_order_ids']), 1)
        self.assertIn('known_halt_blocks_execution_callback', {row['reason'] for row in result['refusals']})
        self.assertIsNone(result['halt_observations'][0]['end'])
