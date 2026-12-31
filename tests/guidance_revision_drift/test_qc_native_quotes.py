"""Invented native-shaped streams; these tests contain no QC market data."""
from copy import deepcopy
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from decimal import Decimal, localcontext
import hashlib
import json
import unittest
from unittest.mock import patch
from zoneinfo import ZoneInfo

from research.guidance_revision_drift.historical_market import instant_ns
from research.guidance_revision_drift.input_contracts import InputError, canonical_bytes
from research.guidance_revision_drift.qc_native_quotes import QcNativeQuoteBatch
from research.guidance_revision_drift import qc_native_quotes


NY = ZoneInfo("America/New_York")
DECISION = datetime(2025, 4, 4, 14, tzinfo=timezone.utc)
CALLBACK = DECISION + timedelta(minutes=1)


def native_tick(at, side="bid", price="9.99", size=100, exchange="Q", **changes):
    row = {"time_ny": at.astimezone(NY).isoformat(timespec="milliseconds"),
           "bid_price": price if side == "bid" else "0",
           "ask_price": price if side == "ask" else "0",
           "bid_size": size if side == "bid" else 0,
           "ask_size": size if side == "ask" else 0,
           "exchange": exchange, "sale_condition": "1", "suspicious": False,
           "is_fill_forward": False}
    row.update(changes)
    return row


def native_pair(at, bid="9.99", ask="10.01", exchange="Q"):
    return [native_tick(at, "bid", bid, exchange=exchange),
            native_tick(at, "ask", ask, exchange=exchange)]


def native_body():
    return {"schema": "gdr.qc-native-quotes.v1", "provider": "quantconnect",
            "data_type": "Tick.Quote", "security_id": "INVENTED-SECURITY",
            "symbol": "INVENTED", "role": "stock", "session_date": "2025-04-04",
            "session_open_utc": "2025-04-04T13:30:00Z",
            "session_close_utc": "2025-04-04T20:00:00Z", "normalization": "Raw",
            "fill_forward": False, "ticks_complete": True, "minutes_complete": True,
            "ticks": native_pair(DECISION - timedelta(seconds=1))
                     + native_pair(CALLBACK - timedelta(seconds=1)),
            "minutes": [{"time_ny": "2025-04-04T10:00:00.000-04:00",
                         "end_time_ny": "2025-04-04T10:01:00.000-04:00",
                         "open": "10", "high": "11", "low": "9", "close": "10.5",
                         "volume": 10000, "is_fill_forward": False}]}


def native_batch(body=None):
    return QcNativeQuoteBatch.from_bytes(canonical_bytes(native_body() if body is None else body))


class QcNativeQuoteTests(unittest.TestCase):
    def test_native_100ns_precision_is_preserved_without_rounding(self):
        body = native_body()
        body["ticks"] = native_pair(DECISION - timedelta(seconds=1))
        for tick in body["ticks"]:
            tick["time_ny"] = "2025-04-04T09:59:59.0001234-04:00"
        quote = native_batch(body).decision_quote(DECISION)
        expected = instant_ns(DECISION - timedelta(seconds=1)) + 123400
        self.assertEqual(quote.observed_time_ns, expected)
        self.assertEqual((quote.bid_updated_ns, quote.ask_updated_ns), (expected, expected))
        self.assertEqual(quote.observed_time_ns % 1000, 400)
        for invalid in ("2025-04-04T09:59:59.00012345-04:00",
                        "2025-04-04T09:59:59.000123456-04:00"):
            with self.subTest(invalid=invalid), self.assertRaises(InputError):
                native_batch(dict(body, ticks=[dict(tick, time_ny=invalid) for tick in body["ticks"]]))

    def test_one_native_tick_after_decision_is_not_rounded_into_cutoff(self):
        body = native_body()
        body["ticks"] = native_pair(DECISION - timedelta(seconds=1))
        future = native_pair(DECISION, bid="10", ask="10.02")
        for tick in future:
            tick["time_ny"] = "2025-04-04T10:00:00.0000001-04:00"
        body["ticks"] += future
        value = native_batch(body)
        self.assertEqual(value.decision_quote(DECISION).bid, Decimal("9.99"))
        self.assertEqual(value.quote_at(DECISION + timedelta(microseconds=1)).bid, Decimal("10"))

    def test_native_precision_keeps_exact_60_second_freshness_boundary(self):
        body = native_body()
        body["ticks"] = native_pair(DECISION - timedelta(seconds=60))
        self.assertEqual(native_batch(body).decision_quote(DECISION).bid, Decimal("9.99"))
        for tick in body["ticks"]:
            tick["time_ny"] = "2025-04-04T09:58:59.9999999-04:00"
        with self.assertRaisesRegex(InputError, "stale"):
            native_batch(body).decision_quote(DECISION)

    def test_distinct_100ns_events_within_one_millisecond_are_not_a_tie(self):
        body = native_body()
        body["ticks"] = [dict(tick, time_ny="2025-04-04T09:59:59.0000001-04:00")
                         for tick in native_pair(DECISION - timedelta(seconds=1))]
        body["ticks"].append(native_tick(DECISION, price="9.98",
                            time_ny="2025-04-04T09:59:59.0000002-04:00"))
        quote = native_batch(body).decision_quote(DECISION)
        self.assertEqual(quote.bid, Decimal("9.98"))
        self.assertEqual(quote.bid_updated_ns - quote.ask_updated_ns, 100)

    def test_exact_100ns_conflict_requires_a_strictly_later_refresh(self):
        body = native_body()
        body["ticks"] = [dict(tick, time_ny="2025-04-04T09:59:59.0000001-04:00")
                         for tick in native_pair(DECISION - timedelta(seconds=1))]
        body["ticks"].append(dict(body["ticks"][0], bid_price="9.98"))
        for ticks in (body["ticks"], list(reversed(body["ticks"]))):
            with self.subTest(reversed=ticks is not body["ticks"]), self.assertRaisesRegex(InputError, "ambiguous"):
                native_batch(dict(body, ticks=ticks)).decision_quote(DECISION)
        body["ticks"].append(native_tick(DECISION, price="9.98",
                            time_ny="2025-04-04T09:59:59.0000002-04:00"))
        self.assertEqual(native_batch(body).decision_quote(DECISION).bid, Decimal("9.98"))

    def test_actual_native_exchange_codes_are_strict_but_not_single_letter(self):
        for code in ("IEX", "MM", "MP", "SIAC", "BB", "Q", "P"):
            body = native_body()
            body["ticks"] = native_pair(DECISION, exchange=code)
            with self.subTest(code=code):
                quote = native_batch(body).decision_quote(DECISION)
                self.assertEqual((quote.bid_exchange, quote.ask_exchange), (code, code))
        for code in ("", "UNKNOWN", "FAKE", "ZZ", "E", "U", "V", "NASDAQ", "iex"):
            body = native_body()
            body["ticks"] = native_pair(DECISION, exchange=code)
            with self.subTest(code=code), self.assertRaises(InputError):
                native_batch(body)

    def test_input_bounds_and_declared_flags_are_not_measured_completeness(self):
        from research.guidance_revision_drift.qc_native_quotes import MAX_BYTES, MAX_TICKS
        body = native_body()
        body["ticks"] = [native_tick(DECISION)] * (MAX_TICKS + 1)
        with self.assertRaisesRegex(InputError, "bounded nonempty native tick"):
            native_batch(body)
        with self.assertRaises(InputError):
            QcNativeQuoteBatch.from_bytes(b" " * (MAX_BYTES + 1))
        body = native_body()
        body["ticks"][0]["is_fill_forward"] = True
        body["ticks"][0]["suspicious"] = True
        summary = native_batch(body).projection()
        self.assertEqual(summary["flagged_fill_forward_ticks"], 1)
        self.assertEqual(summary["flagged_suspicious_ticks"], 1)
        self.assertIs(summary["declared_fill_forward"], False)
        self.assertIs(summary["supplied_completeness_only"], True)

    def test_repeated_price_venue_tie_keeps_exact_best_price_under_low_context(self):
        body = native_body()
        body["ticks"] = native_pair(DECISION, bid="9.99002", ask="10.01", exchange="Q")
        body["ticks"] += native_pair(DECISION, bid="9.99001", ask="10.02", exchange="P")
        with localcontext() as context:
            context.prec = 2
            quote = native_batch(body).decision_quote(DECISION)
        self.assertEqual(quote.bid, Decimal("9.99002"))
        self.assertEqual(quote.bid_exchange, "Q")

    def test_unknown_exchange_labels_and_outside_session_submission_refuse(self):
        for label in ("UNKNOWN", "unknown", "NASDAQ", "q", "?", "0"):
            body = native_body()
            body["ticks"][0]["exchange"] = label
            with self.subTest(label=label), self.assertRaises(InputError):
                native_batch(body)
        with self.assertRaises(InputError):
            native_batch().subsequent_minute(submitted_at=DECISION - timedelta(hours=1), callback_at=CALLBACK)

    def test_forged_decision_clock_refuses_cleanly_before_conversion(self):
        value = native_batch()
        quote = value.decision_quote(DECISION)
        for clock in (-10**100, 10**100, "x", True, None, quote.as_of_ns + 1):
            with self.subTest(clock_type=type(clock).__name__), self.assertRaises(InputError):
                value.subsequent_minute(submitted_at=DECISION, callback_at=CALLBACK,
                    decision_quote=replace(quote, as_of_ns=clock))

    def test_direct_snapshots_reject_nonfinite_money_aliases_and_bad_identity(self):
        quote = native_batch().decision_quote(DECISION)
        for fields in ({"bid": Decimal("NaN")}, {"ask": Decimal("sNaN")},
                       {"bid": "9.99"}, {"bid_size": True}, {"ask_size": 0},
                       {"source_sha256": "bad"}, {"bid_exchange": "UNKNOWN"},
                       {"observed_time_ns": quote.as_of_ns + 1_000_000}):
            with self.subTest(fields=tuple(fields)), self.assertRaises(InputError):
                replace(quote, **fields)

    def test_native_side_clocks_and_completed_post_submission_volume(self):
        value = native_batch()
        decision = value.decision_quote(DECISION)
        sample = value.subsequent_minute(submitted_at=DECISION, callback_at=CALLBACK,
                                         decision_quote=decision)
        self.assertEqual((decision.bid, decision.ask), (Decimal("9.99"), Decimal("10.01")))
        self.assertEqual(decision.bid_updated_ns, instant_ns(DECISION - timedelta(seconds=1)))
        self.assertEqual(decision.ask_updated_ns, decision.bid_updated_ns)
        self.assertEqual(decision.as_of_ns, instant_ns(DECISION))
        self.assertEqual(sample.minute.start_timestamp_ns, instant_ns(DECISION))
        self.assertEqual(sample.minute.end_timestamp_ns, instant_ns(CALLBACK))
        self.assertEqual(sample.projection()["minute_participation_cap_shares"], 100)
        self.assertGreater(sample.quote.bid_updated_ns, instant_ns(DECISION))
        self.assertGreater(sample.quote.ask_updated_ns, instant_ns(DECISION))
        self.assertEqual((value.security_id, value.symbol, value.role),
                         ("INVENTED-SECURITY", "INVENTED", "stock"))

    def test_future_ticks_are_sliced_out_and_not_used_to_complete_a_side(self):
        body = native_body()
        body["ticks"] = [native_tick(DECISION - timedelta(seconds=1))]
        body["ticks"] += [native_tick(DECISION + timedelta(milliseconds=1), "ask", "10.01")]
        value = native_batch(body)
        with self.assertRaises(InputError):
            value.decision_quote(DECISION)
        self.assertEqual(value.quote_at(DECISION + timedelta(milliseconds=1)).ask, Decimal("10.01"))

    def test_independent_bid_and_ask_age_are_both_enforced(self):
        body = native_body()
        body["ticks"] = [native_tick(DECISION - timedelta(seconds=60), "bid")]
        body["ticks"] += [native_tick(DECISION, "ask", "10.01")]
        self.assertEqual(native_batch(body).decision_quote(DECISION).bid, Decimal("9.99"))
        body["ticks"][0]["time_ny"] = native_tick(DECISION - timedelta(seconds=60, milliseconds=1))["time_ny"]
        with self.assertRaises(InputError):
            native_batch(body).decision_quote(DECISION)

    def test_last_bad_size_or_price_never_reveals_an_older_valid_side(self):
        for change in ({"bid_price": "0", "bid_size": 100}, {"bid_size": 0},
                       {"bid_price": "-1"}, {"bid_price": "12"}):
            body = native_body()
            body["ticks"] = native_pair(DECISION - timedelta(seconds=1))
            body["ticks"].append(native_tick(DECISION, **change))
            with self.subTest(change=change), self.assertRaises(InputError):
                native_batch(body).decision_quote(DECISION)

    def test_unknown_flags_suspicious_and_fill_forward_poison_both_sides(self):
        for change in ({"sale_condition": "4"}, {"sale_condition": "3"},
                       {"sale_condition": "0"}, {"suspicious": True},
                       {"is_fill_forward": True}):
            body = native_body()
            body["ticks"] = native_pair(DECISION - timedelta(seconds=3))
            body["ticks"].append(native_tick(DECISION - timedelta(seconds=2), **change))
            body["ticks"].append(native_tick(DECISION - timedelta(seconds=1), "ask", "10.01"))
            with self.subTest(change=change), self.assertRaises(InputError):
                native_batch(body).decision_quote(DECISION)
            body["ticks"].append(native_tick(DECISION, "bid"))
            self.assertEqual(native_batch(body).decision_quote(DECISION).bid, Decimal("9.99"))

    def test_all_zero_unknown_side_invalidates_until_both_sides_refresh(self):
        body = native_body()
        body["ticks"] = native_pair(DECISION - timedelta(seconds=3))
        body["ticks"].append(native_tick(DECISION - timedelta(seconds=2), price="0", size=0))
        body["ticks"].append(native_tick(DECISION - timedelta(seconds=1), "ask", "10.01"))
        with self.assertRaises(InputError):
            native_batch(body).decision_quote(DECISION)
        body["ticks"].append(native_tick(DECISION))
        self.assertEqual(native_batch(body).decision_quote(DECISION).bid, Decimal("9.99"))

    def test_unused_zero_side_is_not_a_withdrawal(self):
        body = native_body()
        body["ticks"] = native_pair(DECISION - timedelta(seconds=1))
        body["ticks"].append(native_tick(DECISION, "bid", "10"))
        result = native_batch(body).decision_quote(DECISION)
        self.assertEqual(result.ask, Decimal("10.01"))
        self.assertEqual(result.ask_updated_ns, instant_ns(DECISION - timedelta(seconds=1)))

    def test_same_millisecond_independent_side_order_commutes(self):
        left = native_body()
        right = deepcopy(left)
        right["ticks"] = list(reversed(right["ticks"][:2])) + list(reversed(right["ticks"][2:]))
        lq = native_batch(left).decision_quote(DECISION)
        rq = native_batch(right).decision_quote(DECISION)
        self.assertEqual((lq.bid, lq.ask, lq.bid_updated_ns, lq.ask_updated_ns),
                         (rq.bid, rq.ask, rq.bid_updated_ns, rq.ask_updated_ns))

    def test_identical_duplicate_does_not_inflate_displayed_size_or_volume(self):
        body = native_body()
        body["ticks"].insert(1, deepcopy(body["ticks"][0]))
        body["minutes"].append(deepcopy(body["minutes"][0]))
        value = native_batch(body)
        self.assertEqual(value.decision_quote(DECISION).bid_size, 100)
        self.assertEqual(value.subsequent_minute(submitted_at=DECISION, callback_at=CALLBACK)
                         .projection()["minute_participation_cap_shares"], 100)

    def test_conflicting_same_side_tie_is_not_resolved_by_row_order(self):
        for change in ({"bid_price": "9.98"}, {"bid_size": 200},
                       {"sale_condition": "4"}, {"suspicious": True},
                       {"is_fill_forward": True}):
            body = native_body()
            body["ticks"] = native_pair(DECISION - timedelta(seconds=1))
            body["ticks"].append(dict(body["ticks"][0], **change))
            for rows in (body["ticks"], list(reversed(body["ticks"]))):
                with self.subTest(change=change), self.assertRaises(InputError):
                    native_batch(dict(body, ticks=rows)).decision_quote(DECISION)
            body["ticks"] += native_pair(DECISION)
            self.assertEqual(native_batch(body).decision_quote(DECISION).ask, Decimal("10.01"))

    def test_bad_same_millisecond_flag_cannot_be_rescued_by_regular_same_time_rows(self):
        body = native_body()
        body["ticks"] = [native_tick(DECISION, sale_condition="4")] + native_pair(DECISION)
        with self.assertRaises(InputError):
            native_batch(body).decision_quote(DECISION)

    def test_known_bad_or_stale_venue_is_not_dropped_to_reveal_a_nicer_quote(self):
        body = native_body()
        body["ticks"] = native_pair(DECISION - timedelta(seconds=61), exchange="P")
        body["ticks"] += native_pair(DECISION, exchange="Q")
        with self.assertRaises(InputError):
            native_batch(body).decision_quote(DECISION)
        body["ticks"] = native_pair(DECISION - timedelta(seconds=1), exchange="P")
        body["ticks"] += native_pair(DECISION, exchange="Q")
        body["ticks"].append(native_tick(DECISION, size=0, exchange="P"))
        with self.assertRaises(InputError):
            native_batch(body).decision_quote(DECISION)

    def test_observed_venue_best_sides_are_selected_without_summing_sizes(self):
        body = native_body()
        body["ticks"] = native_pair(DECISION - timedelta(seconds=1), bid="9.98", ask="10.01", exchange="P")
        body["ticks"] += native_pair(DECISION, bid="9.99", ask="10.02", exchange="Q")
        value = native_batch(body).decision_quote(DECISION)
        self.assertEqual((value.bid, value.ask), (Decimal("9.99"), Decimal("10.01")))
        self.assertEqual((value.bid_size, value.ask_size), (100, 100))
        self.assertIs(value.projection()["nbbo_verified"], False)

    def test_crossed_observed_best_pair_is_refused_without_healing(self):
        body = native_body()
        body["ticks"] = native_pair(DECISION, bid="10", ask="10.01", exchange="P")
        body["ticks"] += native_pair(DECISION, bid="10.02", ask="10.03", exchange="Q")
        with self.assertRaises(InputError):
            native_batch(body).decision_quote(DECISION)

    def test_spread_boundary_is_exact_and_context_independent(self):
        body = native_body()
        body["ticks"] = native_pair(DECISION, bid="399", ask="401")
        with localcontext() as context:
            context.prec = 2
            self.assertEqual(native_batch(body).decision_quote(DECISION).ask, Decimal("401"))
            body["ticks"][1]["ask_price"] = "401.00000000000000001"
            with self.assertRaises(InputError):
                native_batch(body).decision_quote(DECISION)
            self.assertEqual(native_batch(body).quote_at(DECISION).ask, Decimal("401.00000000000000001"))

    def test_both_execution_sides_must_follow_submission(self):
        body = native_body()
        body["ticks"] = native_pair(DECISION)
        body["ticks"].append(native_tick(CALLBACK - timedelta(seconds=1), "ask", "10.01"))
        value = native_batch(body)
        with self.assertRaises(InputError):
            value.subsequent_minute(submitted_at=DECISION, callback_at=CALLBACK,
                                    decision_quote=value.decision_quote(DECISION))
        body["ticks"].append(native_tick(CALLBACK, "bid"))
        self.assertEqual(native_batch(body).subsequent_minute(submitted_at=DECISION,
                         callback_at=CALLBACK).quote.bid_updated_ns, instant_ns(CALLBACK))

    def test_incomplete_and_pre_submission_volume_is_not_borrowed(self):
        value = native_batch()
        for submitted, callback in ((DECISION + timedelta(microseconds=1), CALLBACK),
                                    (DECISION, CALLBACK - timedelta(microseconds=1)),
                                    (DECISION, CALLBACK + timedelta(microseconds=1)),
                                    (DECISION, DECISION)):
            with self.subTest(submitted=submitted, callback=callback), self.assertRaises(InputError):
                value.subsequent_minute(submitted_at=submitted, callback_at=callback)

    def test_source_membership_and_decision_before_submission_are_required(self):
        value = native_batch()
        other = native_batch(dict(native_body(), security_id="INVENTED-OTHER"))
        with self.assertRaises(InputError):
            value.subsequent_minute(submitted_at=DECISION, callback_at=CALLBACK,
                                    decision_quote=other.decision_quote(DECISION))
        late = value.quote_at(CALLBACK - timedelta(seconds=1))
        with self.assertRaises(InputError):
            value.subsequent_minute(submitted_at=DECISION, callback_at=CALLBACK, decision_quote=late)

    def test_session_offset_native_precision_and_ordering_contracts_refuse(self):
        # Earlier millisecond-only refusal was obsolete: LEAN's Tick reader
        # retains fractional milliseconds. Reject finer than native100ns, not
        # valid submillisecond events; the positive precision tests pin this.
        for stamp in ("2025-04-04T09:59:59.000-05:00", "2025-04-04T09:59:59.000",
                      "2025-04-04T09:59:59.00000001-04:00", "2025-04-04T09:29:59.000-04:00"):
            body = native_body()
            body["ticks"][0]["time_ny"] = stamp
            with self.subTest(stamp=stamp), self.assertRaises(InputError):
                native_batch(body)
        body = native_body()
        body["ticks"] = body["ticks"][2:] + body["ticks"][:2]
        with self.assertRaises(InputError):
            native_batch(body)
        for at in (DECISION.replace(tzinfo=None), DECISION + timedelta(seconds=1),
                   DECISION + timedelta(days=1)):
            with self.subTest(at=at), self.assertRaises(InputError):
                native_batch().decision_quote(at)

    def test_winter_and_half_day_bounds_remain_explicit(self):
        body = native_body()
        body.update(session_date="2025-11-28", session_open_utc="2025-11-28T14:30:00Z",
                    session_close_utc="2025-11-28T18:00:00Z")
        decision = datetime(2025, 11, 28, 15, tzinfo=timezone.utc)
        body["ticks"] = native_pair(decision)
        body["minutes"][0].update(time_ny="2025-11-28T10:00:00.000-05:00",
                                  end_time_ny="2025-11-28T10:01:00.000-05:00")
        self.assertEqual(native_batch(body).decision_quote(decision).bid, Decimal("9.99"))
        body["ticks"] += native_pair(datetime(2025, 11, 28, 18, 0, 0, 1000, tzinfo=timezone.utc))
        with self.assertRaises(InputError):
            native_batch(body)

    def test_raw_completeness_and_explicit_benchmark_contracts(self):
        for field, invalid in (("normalization", "Adjusted"), ("fill_forward", True),
                               ("ticks_complete", False), ("minutes_complete", False),
                               ("ticks_complete", 1), ("fill_forward", 0),
                               ("provider", "massive"), ("data_type", "QuoteBar")):
            with self.subTest(field=field), self.assertRaises(InputError):
                native_batch(dict(native_body(), **{field: invalid}))
        value = native_batch(dict(native_body(), security_id="INVENTED-SPY", symbol="SPY", role="benchmark"))
        self.assertEqual(value.decision_quote(DECISION).ask, Decimal("10.01"))
        with self.assertRaises(InputError):
            native_batch(dict(native_body(), role="benchmark"))

    def test_paired_ticks_unknown_venue_unknown_fields_and_bad_types_refuse(self):
        for changes in ({"ask_price": "10.01", "ask_size": 100}, {"exchange": ""},
                        {"exchange": "not an exchange"}, {"bid_size": True},
                        {"bid_size": "100.5"}, {"suspicious": 0}, {"is_fill_forward": 0},
                        {"sale_condition": "not-hex"}, {"unknown": 1}):
            body = native_body()
            body["ticks"][0].update(changes)
            with self.subTest(changes=changes), self.assertRaises(InputError):
                native_batch(body)
        with self.assertRaises(InputError):
            native_batch(dict(native_body(), authority=True))
        for raw in (canonical_bytes(native_body()).replace(b'"9.99"', b'NaN'),
                    canonical_bytes(native_body()).replace(b'"9.99"', b'Infinity'),
                    canonical_bytes(native_body()).replace(b'"9.99"', b'true')):
            with self.assertRaises(InputError):
                QcNativeQuoteBatch.from_bytes(raw)

    def test_provider_numeric_lexemes_never_round_through_binary_float(self):
        raw = canonical_bytes(native_body()).replace(b'"9.99"', b'9.9900000000000000000000000001')
        value = QcNativeQuoteBatch.from_bytes(raw)
        self.assertEqual(value.decision_quote(DECISION).bid, Decimal("9.9900000000000000000000000001"))

    def test_bad_trade_minute_is_not_accepted_as_native_volume(self):
        for changes in ({"volume": "1.5"}, {"volume": -1}, {"volume": True},
                        {"is_fill_forward": True}, {"low": "12"},
                        {"end_time_ny": "2025-04-04T10:00:59.000-04:00"},
                        {"time_ny": "2025-04-04T10:00:00.001-04:00"}, {"unknown": 1}):
            body = native_body()
            body["minutes"][0].update(changes)
            with self.subTest(changes=changes), self.assertRaises(InputError):
                native_batch(body)
        body = native_body()
        body["minutes"].append(dict(body["minutes"][0], volume=20000))
        with self.assertRaises(InputError):
            native_batch(body)

    def test_detached_projections_do_not_assert_coverage_or_source_clock_inventions(self):
        body = native_body()
        value = native_batch(body)
        before = value.decision_quote(DECISION).projection()
        self.assertEqual(before["clock_kind"], "qc_native_event_time")
        detached = value.decision_quote(DECISION).projection()
        body["ticks"][0]["bid_price"] = "99"
        detached["bid"] = "99"
        self.assertEqual(value.decision_quote(DECISION).projection(), before)
        for key in ("coverage_verified", "nbbo_verified", "point_in_time_data",
                    "native_execution_evidence", "execution_authority"):
            self.assertIs(before[key], False)
        self.assertFalse(any("sip" in key or "participant" in key or "sequence" in key for key in before))
        self.assertEqual(value.sha256, QcNativeQuoteBatch.from_bytes(value.raw_bytes).sha256)


def managed_tick_body(**changes):
    """Invented public serializer shape; no market values or native SID."""
    row = {"AskPrice": 0, "AskSize": 0, "BidPrice": 10, "BidSize": 100,
           "DataType": 2, "EndTime": "2025-04-04T09:59:59.1234567",
           "Exchange": "NASDAQ", "ExchangeCode": "Q", "IsFillForward": False,
           "LastPrice": 10, "Price": 10, "Quantity": 0, "SaleCondition": "1",
           "Suspicious": False,
           "Symbol": {"id": "INVENTED SID0001", "permtick": "INVENTED", "value": "INVENTED"},
           "TickType": 1, "Time": "2025-04-04T09:59:59.1234567", "Value": 10}
    row.update(changes)
    return row


def managed_raw(body=None):
    return json.dumps(managed_tick_body() if body is None else body,
                      separators=(",", ":"), allow_nan=False).encode()


def managed_projection(raw=None, **context):
    arguments = {"expected_native_sid": "INVENTED SID0001", "expected_symbol": "INVENTED",
                 "declared_time_zone": "America/New_York"}
    arguments.update(context)
    return qc_native_quotes.decode_managed_quote_tick_json(
        managed_raw() if raw is None else raw, **arguments)


class ManagedNativeTickJsonTests(unittest.TestCase):
    def test_managed_numeric_lexemes_and_seven_digit_time_remain_exact(self):
        raw = managed_raw()
        for key in ("BidPrice", "LastPrice", "Price", "Value"):
            raw = raw.replace(('"' + key + '":10,').encode(),
                              ('"' + key + '":9.990000000000000000000000001,').encode())
        # Value is last and therefore has a closing brace instead of a comma.
        raw = raw.replace(b'"Value":10}', b'"Value":9.990000000000000000000000001}')
        with localcontext() as context:
            context.prec = 2
            result = managed_projection(raw)
        self.assertEqual(result["tick"]["bid_price"], "9.990000000000000000000000001")
        self.assertEqual(result["tick"]["time_ny"], "2025-04-04T09:59:59.1234567-04:00")
        self.assertEqual(result["tick"]["bid_size"], 100)
        self.assertEqual(result["managed_json_sha256"], hashlib.sha256(raw).hexdigest())
        canonical_bytes(result)

    def test_managed_distinct_100ns_ticks_survive_existing_book(self):
        body = native_body()
        body["ticks"] = native_pair(DECISION - timedelta(seconds=1))
        for fraction, price in (("1234567", 10), ("1234568", 9)):
            stamp = "2025-04-04T09:59:59." + fraction
            raw = managed_raw(managed_tick_body(Time=stamp, EndTime=stamp,
                BidPrice=price, LastPrice=price, Price=price, Value=price))
            body["ticks"].append(managed_projection(raw)["tick"])
        value = native_batch(body).quote_at(DECISION)
        self.assertEqual(value.bid, Decimal("9"))
        self.assertEqual(value.bid_updated_ns % 1_000_000_000, 123456800)

    def test_managed_payload_and_expected_identity_are_bounded(self):
        for raw in (b"", b" " * 32769, "{}", b"[]", b"null", b"{", b"\xff"):
            with self.subTest(raw_type=type(raw).__name__), self.assertRaises(InputError):
                managed_projection(raw)
        for context in ({"expected_native_sid": "OTHER SID"}, {"expected_symbol": "OTHER"},
                        {"expected_native_sid": "x" * 129}, {"expected_native_sid": "bad\nSID"},
                        {"expected_symbol": True}, {"declared_time_zone": "UTC"}):
            with self.subTest(context=context), self.assertRaises(InputError):
                managed_projection(**context)

    def test_managed_full_and_symbol_field_inventory_is_frozen(self):
        for body in (dict(managed_tick_body(), Extra=1),
                     {key: value for key, value in managed_tick_body().items() if key != "Exchange"},
                     managed_tick_body(Symbol={"id": "INVENTED SID0001", "value": "INVENTED"}),
                     managed_tick_body(Symbol=dict(managed_tick_body()["Symbol"], Extra=1)),
                     managed_tick_body(Symbol=dict(managed_tick_body()["Symbol"], permtick=None)),
                     managed_tick_body(Symbol="INVENTED")):
            with self.subTest(body_fields=tuple(body)), self.assertRaises(InputError):
                managed_projection(managed_raw(body))
        duplicate = managed_raw().replace(b'"TickType":1,', b'"TickType":1,"TickType":1,')
        with self.assertRaisesRegex(InputError, "duplicate"):
            managed_projection(duplicate)
        for key in ("id", "value"):
            body = managed_tick_body()
            body["Symbol"][key] = "OTHER"
            with self.subTest(symbol_key=key), self.assertRaises(InputError):
                managed_projection(managed_raw(body))

    def test_managed_tick_and_data_enums_are_exact_integers(self):
        for key, bad in (("TickType", 0), ("TickType", True), ("TickType", "1"),
                         ("TickType", 1.0), ("DataType", 0), ("DataType", True),
                         ("DataType", 2.0), ("DataType", "2")):
            with self.subTest(key=key, bad=bad), self.assertRaises(InputError):
                managed_projection(managed_raw(managed_tick_body(**{key: bad})))

    def test_managed_time_requires_exact_equal_unspecified_native_clocks(self):
        for stamp in ("2025-04-04T09:59:59", "2025-04-04T09:59:59.123456",
                      "2025-04-04T09:59:59.12345678", "2025-04-04T09:59:59.1234567Z",
                      "2025-04-04T09:59:59.1234567-04:00", "2025-02-30T09:59:59.1234567",
                      "2025-03-09T02:30:00.1234567", "2025-11-02T01:30:00.1234567",
                      "9999-12-31T23:59:59.1234567"):
            with self.subTest(stamp=stamp), self.assertRaises(InputError):
                managed_projection(managed_raw(managed_tick_body(Time=stamp, EndTime=stamp)))
        with self.assertRaises(InputError):
            managed_projection(managed_raw(managed_tick_body(EndTime="2025-04-04T09:59:59.1234568")))
        winter = "2025-02-05T09:59:59.1234567"
        self.assertTrue(managed_projection(managed_raw(managed_tick_body(
            Time=winter, EndTime=winter)))["tick"]["time_ny"].endswith("-05:00"))

    def test_managed_money_types_sizes_and_aliases_refuse_bad_input(self):
        for key in ("BidPrice", "AskPrice", "BidSize", "AskSize", "Price", "LastPrice", "Value", "Quantity"):
            for bad in (True, "10", None, {}, []):
                with self.subTest(key=key, bad_type=type(bad).__name__), self.assertRaises(InputError):
                    managed_projection(managed_raw(managed_tick_body(**{key: bad})))
        for fields in ({"BidSize": 0.5}, {"BidSize": 10**12 + 1},
                       {"AskPrice": 11, "AskSize": 100}):
            with self.subTest(fields=fields), self.assertRaises(InputError):
                managed_projection(managed_raw(managed_tick_body(**fields)))
        for token in (b"NaN", b"1e999", b"Infinity"):
            raw = managed_raw().replace(b'"BidPrice":10,', b'"BidPrice":' + token + b',')
            with self.subTest(token=token), self.assertRaises(InputError):
                managed_projection(raw)
        result = managed_projection(managed_raw(managed_tick_body(Quantity=1, LastPrice=9, Price=8, Value=7)))
        self.assertEqual(result["tick"]["bid_price"], "10")

    def test_managed_flags_and_code_have_no_permissive_aliases(self):
        for fields in ({"Suspicious": 0}, {"IsFillForward": "false"}, {"SaleCondition": 1},
                       {"SaleCondition": ""}, {"SaleCondition": "0x1"},
                       {"SaleCondition": "100000000"}, {"ExchangeCode": "NASDAQ"},
                       {"ExchangeCode": "UNKNOWN"}, {"Exchange": None}):
            with self.subTest(fields=fields), self.assertRaises(InputError):
                managed_projection(managed_raw(managed_tick_body(**fields)))
        result = managed_projection(managed_raw(managed_tick_body(ExchangeCode="IEX", Exchange="IEX")))
        self.assertEqual(result["tick"]["exchange"], "IEX")

    def test_managed_adverse_latest_states_reach_existing_book_poisoning(self):
        for fields in ({"SaleCondition": "0"}, {"SaleCondition": "2000"},
                       {"Suspicious": True}, {"IsFillForward": True},
                       {"BidPrice": 0, "BidSize": 0, "LastPrice": 0, "Price": 0, "Value": 0}):
            stamp = "2025-04-04T09:59:58.1234567"
            result = managed_projection(managed_raw(managed_tick_body(Time=stamp, EndTime=stamp, **fields)))
            body = native_body()
            body["ticks"] = native_pair(DECISION - timedelta(seconds=3))
            body["ticks"] += [result["tick"], native_tick(DECISION - timedelta(seconds=1), "ask", "10.01")]
            with self.subTest(fields=fields), self.assertRaises(InputError):
                native_batch(body).decision_quote(DECISION)
            body["ticks"].append(native_tick(DECISION))
            self.assertEqual(native_batch(body).decision_quote(DECISION).bid, Decimal("9.99"))

    def test_managed_projection_hash_context_and_gates_are_not_source_proof(self):
        raw = managed_raw()
        before = managed_projection(raw)
        self.assertEqual(before["schema"], "gdr.qc-managed-quote-tick.v1")
        self.assertEqual(before["native_symbol"], "INVENTED")
        self.assertEqual(before["native_sid"], "INVENTED SID0001")
        self.assertEqual(before["declared_time_zone"], "America/New_York")
        for key in ("coverage_verified", "nbbo_verified", "point_in_time_data", "source_rights_verified",
                    "native_timezone_binding_verified", "native_execution_evidence", "backtest_ready"):
            self.assertIs(before[key], False)
        self.assertNotEqual(before["managed_json_sha256"], managed_projection(b" " + raw)["managed_json_sha256"])
        before["tick"]["bid_price"] = "999"
        self.assertEqual(managed_projection(raw)["tick"]["bid_price"], "10")


class ReviewPinTests(unittest.TestCase):
    """Section-79 pins for boundaries the original methods left untested."""

    def refused(self, reason, body, call=None):
        with self.assertRaisesRegex(InputError, reason):
            value = native_batch(body)
            if call:
                call(value)

    def test_native_gates_are_all_false_on_every_projection(self):
        names = {"coverage_verified", "nbbo_verified", "point_in_time_data", "native_execution_evidence",
                 "execution_authority", "historical_availability_verified", "calendar_verified",
                 "reference_mapping_verified", "source_rights_verified", "backtest_ready"}
        value = native_batch()
        for projected in (value.projection(), value.decision_quote(DECISION).projection(), managed_projection(),
                          value.subsequent_minute(submitted_at=DECISION, callback_at=CALLBACK).projection()):
            self.assertEqual({name: projected[name] for name in names}, dict.fromkeys(names, False))

    def test_envelope_session_and_inventory_bounds_refuse(self):
        for reason, changes in (("schema required", {"schema": "gdr.other.v1"}), ("role required", {"role": "other"}),
                ("role required", {"role": 1}), ("session bounds", {"session_date": "2025-04-03"}),
                ("session bounds", {"session_open_utc": "2025-04-04T13:31:00Z"}),
                ("session bounds", {"session_close_utc": "2025-04-04T19:00:00Z"}),
                ("session bounds", {"session_close_utc": "2025-04-05T20:00:00Z"}),
                ("session bounds", {"session_date": "2025-04-05", "session_open_utc": "2025-04-05T13:30:00Z",
                                    "session_close_utc": "2025-04-05T20:00:00Z"}),
                ("tick projection", {"ticks": []}), ("tick projection", {"ticks": {}}),
                ("minute projection", {"minutes": []}), ("minute projection", {"minutes": {}})):
            with self.subTest(changes=changes):
                self.refused(reason, dict(native_body(), **changes))
        with patch.object(qc_native_quotes, "MAX_TICKS", 4):
            self.assertEqual(native_batch().projection()["tick_count"], 4)
        with patch.object(qc_native_quotes, "MAX_TICKS", 3):
            self.refused("tick projection", native_body())
        minute = native_body()["minutes"][0]
        self.assertEqual(native_batch(dict(native_body(), minutes=[minute] * 390)).projection()["minute_count"], 1)
        self.refused("minute projection", dict(native_body(), minutes=[minute] * 391))

    def test_session_edges_ticks_and_trade_minutes_are_inclusive_and_aligned(self):
        opening, closing = datetime(2025, 4, 4, 13, 30, tzinfo=timezone.utc), datetime(2025, 4, 4, 20, tzinfo=timezone.utc)
        body = native_body()
        body["ticks"] = native_pair(opening) + native_pair(closing)
        first, last = dict(body["minutes"][0]), dict(body["minutes"][0])
        first.update(time_ny="2025-04-04T09:30:00.000-04:00", end_time_ny="2025-04-04T09:31:00.000-04:00")
        last.update(time_ny="2025-04-04T15:59:00.000-04:00", end_time_ny="2025-04-04T16:00:00.000-04:00")
        body["minutes"] = [first, last]
        value = native_batch(body)
        self.assertEqual((value.quote_at(opening).as_of_ns, value.quote_at(closing).as_of_ns), (instant_ns(opening), instant_ns(closing)))
        for at in (opening - timedelta(microseconds=1), closing + timedelta(microseconds=1)):
            with self.subTest(at=at), self.assertRaisesRegex(InputError, "outside supplied"):
                value.quote_at(at)
        for start, end in (("09:29:00.000", "09:30:00.000"), ("16:00:00.000", "16:01:00.000"), ("10:00:00.500", "10:01:00.500")):
            changed = native_body()
            changed["minutes"][0].update(time_ny=f"2025-04-04T{start}-04:00", end_time_ny=f"2025-04-04T{end}-04:00")
            with self.subTest(start=start):
                self.refused("trade minute required", changed)
        for prices, accepted in ((dict(open="9", high="11", low="9", close="11"), True), (dict(open="8", high="11", low="9", close="10"), False),
                                 (dict(open="10", high="11", low="9", close="8"), False), (dict(open="12", high="11", low="9", close="10"), False),
                                 (dict(open="10", high="11", low="9", close="12"), False), (dict(open="10", high="10", low="10", close="10"), True)):
            changed = native_body()
            changed["minutes"][0].update(prices)
            with self.subTest(prices=prices):
                if accepted:
                    self.assertEqual(native_batch(changed).projection()["minute_count"], 1)
                else:
                    self.refused("OHLC", changed)

    def test_one_sided_rows_and_sizes_and_flags_are_strict(self):
        for changes in ({"ask_price": "10.01"}, {"ask_size": 1}, {"bid_price": "0", "ask_price": "10.01"},
                        {"bid_size": 0, "ask_size": 1}):
            body = native_body()
            body["ticks"][0].update(changes)
            with self.subTest(changes=changes):
                self.refused("one-sided", body)
        for changes in ({"bid_size": 10**12 + 1}, {"bid_size": "x"}, {"sale_condition": 1}):
            body = native_body()
            body["ticks"][0].update(changes)
            with self.subTest(changes=changes), self.assertRaises(InputError):
                native_batch(body)
        body = native_body()
        body["ticks"][0]["bid_size"] = 10**12
        self.assertEqual(native_batch(body).decision_quote(DECISION).bid_size, 10**12)
        for name, side, changes in (("size without price", "bid", {"bid_price": "0"}), ("price without size", "bid", {"bid_size": 0}),
                                    ("ask size without price", "ask", {"ask_price": "0"}), ("ask price without size", "ask", {"ask_size": 0}),
                                    ("negative", "bid", {"bid_price": "-1"})):
            body = native_body()
            body["ticks"] = native_pair(DECISION - timedelta(seconds=1)) + [native_tick(DECISION, side, "10", **changes)]
            with self.subTest(name=name):
                self.refused("nonpositive or has zero size", body, lambda value: value.quote_at(DECISION))

    def test_any_stale_crossed_or_unseen_venue_blocks_the_observed_book(self):
        fresh = native_pair(DECISION, bid="9.99", ask="10.01")
        stale = native_pair(DECISION - timedelta(seconds=61), bid="9.90", ask="10.10", exchange="P")
        self.refused("side is stale", dict(native_body(), ticks=stale + fresh), lambda value: value.quote_at(DECISION))
        crossed = native_pair(DECISION, bid="10.02", ask="10.01", exchange="P")
        self.refused("venue is crossed", dict(native_body(), ticks=fresh + crossed), lambda value: value.quote_at(DECISION))
        self.refused("no native quote", dict(native_body(), ticks=native_pair(CALLBACK)), lambda value: value.quote_at(DECISION))
        locked = dict(native_body(), ticks=native_pair(DECISION, bid="10", ask="10") + native_pair(DECISION, bid="9", ask="11", exchange="P"))
        self.assertEqual(native_batch(locked).quote_at(DECISION).ask, Decimal("10"))
        across = dict(native_body(), ticks=native_pair(DECISION, bid="9", ask="10") + native_pair(DECISION, bid="10", ask="11", exchange="P"))
        self.assertEqual(native_batch(across).quote_at(DECISION).bid, Decimal("10"))
        with self.assertRaisesRegex(InputError, "entry spread option"):
            native_batch().quote_at(DECISION, entry_spread=1)

    def test_public_snapshot_clocks_sizes_and_order_are_bounded(self):
        quote = native_batch().decision_quote(DECISION)
        for changes in ({"bid": Decimal("11")}, {"as_of_ns": quote.as_of_ns + 1}, {"observed_time_ns": quote.observed_time_ns + 1},
                        {"bid_updated_ns": quote.bid_updated_ns - 60_000_000_000}, {"ask_size": 10**12 + 1},
                        {"bid_updated_ns": -100}, {"as_of_ns": 253402300800000000000}):
            with self.subTest(changes=changes), self.assertRaises(InputError):
                replace(quote, **changes)
        for changes in ({"bid": quote.ask}, {"bid_size": 1}, {"ask_size": 10**12}, {"bid_updated_ns": quote.as_of_ns - 60_000_000_000},
                        dict.fromkeys(("as_of_ns", "observed_time_ns", "bid_updated_ns", "ask_updated_ns"), 0)):
            self.assertEqual(replace(quote, **changes).symbol, "INVENTED")
        tampered = native_batch()
        object.__setattr__(tampered, "raw_bytes", b"{}")
        with self.assertRaises(InputError):
            tampered.sha256

    def test_execution_requires_order_exact_decision_and_minute_fresh_sides(self):
        value = native_batch()
        for callback in (DECISION, DECISION - timedelta(minutes=1)):
            with self.subTest(callback=callback), self.assertRaisesRegex(InputError, "must follow submission"):
                value.subsequent_minute(submitted_at=DECISION, callback_at=callback)
        with self.assertRaisesRegex(InputError, "exact native decision quote"):
            value.subsequent_minute(submitted_at=DECISION, callback_at=CALLBACK, decision_quote=object())
        tampered = value.decision_quote(DECISION)
        object.__setattr__(tampered, "bid", 9.99)
        with self.assertRaisesRegex(InputError, "exact native Decimal price"):
            value.subsequent_minute(submitted_at=DECISION, callback_at=CALLBACK, decision_quote=tampered)
        with self.assertRaisesRegex(InputError, "does not belong"):
            value.subsequent_minute(submitted_at=DECISION, callback_at=CALLBACK, decision_quote=value.quote_at(DECISION + timedelta(seconds=1)))
        body = native_body()
        body["minutes"][0].update(time_ny="2025-04-04T10:01:00.000-04:00", end_time_ny="2025-04-04T10:02:00.000-04:00")
        second = CALLBACK + timedelta(minutes=1)
        body["ticks"] = native_pair(CALLBACK)
        call = dict(submitted_at=DECISION + timedelta(seconds=30), callback_at=second)
        self.assertEqual(native_batch(body).subsequent_minute(**call).minute.volume, 10000)
        with self.assertRaisesRegex(InputError, "outside supplied regular session"):
            value.subsequent_minute(submitted_at=datetime(2025, 4, 4, 13, 29, tzinfo=timezone.utc), callback_at=CALLBACK)
        with self.assertRaisesRegex(InputError, "offset"):
            native_batch(dict(native_body(), ticks=[dict(native_tick(DECISION), time_ny="2025-04-04T10:59:59.000-03:00")]))

    def test_managed_identity_name_zone_and_dst_contracts_refuse(self):
        for context in ({"expected_symbol": "bad id"}, {"expected_native_sid": None}, {"expected_native_sid": "A" * 129},
                        {"expected_native_sid": "INVENTED SID0001 "}, {"expected_native_sid": "bad/sid"}, {"declared_time_zone": None}):
            with self.subTest(context=context), self.assertRaises(InputError):
                managed_projection(**context)
        longest = "A" * 128
        body = managed_tick_body()
        body["Symbol"]["id"] = longest
        self.assertEqual(managed_projection(managed_raw(body), expected_native_sid=longest)["native_sid"], longest)
        for sid in ("A" * 129, "INVENTED SID0001 ", "bad/sid"):
            body["Symbol"]["id"] = sid
            with self.subTest(matching_sid=sid[:8]), self.assertRaisesRegex(InputError, "exact native SID"):
                managed_projection(managed_raw(body), expected_native_sid=sid)
        for name, accepted in (("", False), ("N", True), ("A" * 128, True), ("A" * 129, False), ("\x1f", False), (" ~", True), ("\x7f", False)):
            raw = managed_raw(managed_tick_body(Exchange=name))
            with self.subTest(name=name[:3]):
                if accepted:
                    self.assertEqual(managed_projection(raw)["tick"]["exchange"], "Q")
                else:
                    with self.assertRaisesRegex(InputError, "display name"):
                        managed_projection(raw)
        for stamp in ("2025-03-09T02:30:00.0000000", "2025-11-02T01:30:00.0000000"):
            with self.subTest(stamp=stamp), self.assertRaisesRegex(InputError, "ambiguous or nonexistent"):
                managed_projection(managed_raw(managed_tick_body(Time=stamp, EndTime=stamp)))
        for changes in ({"BidPrice": 0, "BidSize": 1, "AskPrice": 1}, {"BidPrice": 1, "BidSize": 0, "AskPrice": 0, "AskSize": 1},
                        {"BidPrice": 0, "BidSize": 1, "AskPrice": 0, "AskSize": 1}, {"BidPrice": 1, "BidSize": 0, "AskPrice": 1}):
            with self.subTest(changes=changes), self.assertRaisesRegex(InputError, "one-sided"):
                managed_projection(managed_raw(managed_tick_body(**changes)))


if __name__ == "__main__":
    unittest.main()
