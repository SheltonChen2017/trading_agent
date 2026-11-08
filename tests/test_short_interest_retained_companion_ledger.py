"""Genuine canonical producers over fictional RAM sources; no source/custody I/O."""
from collections import Counter
import importlib.util
import json
from pathlib import Path
import socket
import sys

import pytest

from data.hashing import canonical_json, hash_bytes, hash_payload
from research.short_interest_etf import native_monthly_market_qualification as market
from research.short_interest_etf import terminal_original_evidence as originals
from test_short_interest_native_monthly_market_qualification import page, row
from test_short_interest_terminal_consideration import qualify as actions, action
from test_short_interest_terminal_original_evidence import document, NOW


SOURCE = Path(__file__).resolve().parents[1] / "research/short_interest_etf/retained_companion_ledger.py"
_NEXT = 0


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def denied(*args, **kwargs): pytest.fail("Only fictional source-format objects are permitted")
    monkeypatch.setattr(socket, "socket", denied); monkeypatch.setattr(socket, "getaddrinfo", denied)


def fresh(monkeypatch, *, before_birth=None):
    global _NEXT
    _NEXT += 1; name = "_retained_companion_ledger_fixture_" + str(_NEXT)
    spec = importlib.util.spec_from_file_location(name, SOURCE); q = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, name, q)
    body = SOURCE.read_text()
    if before_birth is not None: body = before_birth(body, q)
    exec(compile(body, str(SOURCE), "exec"), q.__dict__)
    return q


def fictional_panels(q, *, n=1, special=False, seen=None, count=None):
    """All112 genuinely qualified panels, generated lazily without retaining caps."""
    for number, (table, month) in enumerate(q._CATALOGUE):
        at = next(start for name, start, unused_end in market.inputs.MONTHS if name == month)
        records = [row("FAB" + str(i), table, at) for i in range(n)]
        raw = None
        if special and number == 0:
            records = [row("DUP", at=at), row("DUP", at=at, close=True),
                row("QUOTED", at=at, volume="1.00"), row("LEXICAL", at=at, volume="__NUMBER__"),
                row("ZERO", at=at, volume="__ZERO__")]
            raw = json.dumps({"count": len(records), "data": records}).replace('"__NUMBER__"', "1.00").replace('"__ZERO__"', "-0").encode()
        captured = page(records, table=table, month=month, attempt=number + 1, raw=raw)
        qualified = market.qualify_monthly_market_panel(table, month, (captured,), retrieved_at="2026-10-14T01:00:04Z")
        if seen is not None: seen[table, month] = captured.raw, qualified.to_payload()
        if count is not None: count.append(number)
        yield qualified


def component_stream(q, *, n=1, special=False, seen=None, events=None, error=None, original_documents=None):
    events = [] if events is None else events
    events.append("monthly_enter")
    yield "monthly", fictional_panels(q, n=n, special=special, seen=seen)
    events.append("monthly_exit")
    if error == "monthly_close": raise RuntimeError("FICTIONAL_LATE_MONTHLY_CLOSE")
    selected = actions(rows=[action(), action(), action(value="broken"), action(code="tickerchange")])
    events.append("actions_enter")
    yield "selected_terminal_actions", selected
    events.append("actions_exit")
    if error == "actions_close": raise RuntimeError("FICTIONAL_LATE_ACTIONS_CLOSE")
    evidence = originals.qualify_terminal_original_evidence((document(),) if original_documents is None else original_documents, retrieved_at=NOW)
    events.append("originals_enter")
    yield "named_terminal_originals", evidence
    events.append("originals_exit")
    if error == "originals_close": raise RuntimeError("FICTIONAL_LATE_ORIGINALS_CLOSE")


def completed(monkeypatch, **kwargs):
    q = fresh(monkeypatch); source = component_stream(q, **kwargs)
    value = q.bind_retained_companion_ledger(source)
    records = tuple(value.iter_private_records())
    return q, source, value, records


def test_full112_conservation_raw_tokens_exact_rationals_and_all_metadata(monkeypatch):
    seen, events = {}, []
    q, source, value, records = completed(monkeypatch, special=True, seen=seen, events=events)
    summary = value.provisional_summary(); decoded = tuple(json.loads(raw) for raw in records)
    assert source.gi_frame is None and len(seen) == len(summary["monthly_panels"]) == 112
    assert events == ["monthly_enter", "monthly_exit", "actions_enter", "actions_exit", "originals_enter", "originals_exit"]
    assert summary["monthly_rows"] == sum(len(payload["rows"]) for unused_raw, payload in seen.values())
    for context in summary["monthly_panels"]:
        key = context["table"], context["month"]; raw_page, producer = seen[key]
        selected = [record for record in decoded if record["origin"].get("table") == key[0] and record["origin"].get("month") == key[1]]
        header = next(record["producer_record"] for record in selected if record["role"] == "monthly_panel_header")
        assert header == {name: item for name, item in producer.items() if name != "rows"}
        assert next(record["producer_record"]["original_raw_UTF8"].encode() for record in selected if record["role"] == "monthly_raw_page") == raw_page
        assert [record["producer_record"] for record in selected if record["role"] in {"monthly_stocks_row", "monthly_daily_row"}] == producer["rows"]
    first = [record for record in decoded if record["origin"].get("table") == "stocks" and record["origin"].get("month") == "2022-01"]
    raw = next(record["producer_record"]["original_raw_UTF8"] for record in first if record["role"] == "monthly_raw_page")
    assert '"volume": "1.00"' in raw and '"volume": 1.00' in raw and '"volume": -0' in raw
    rows = [record["producer_record"] for record in first if record["role"] == "monthly_stocks_row"]
    assert all("all_identifiable_duplicate_peers_quarantined" in item["refusal_reasons"] and item["normalized"] is None for item in rows[:2])
    assert rows[2]["normalized"] is None and rows[3]["normalized"]["raw_volume"] == {"numerator": 3, "denominator": 2}
    assert rows[4]["normalized"]["raw_volume"] == {"numerator": 0, "denominator": 1}
    daily = next(record["producer_record"] for record in decoded if record["role"] == "monthly_daily_row")
    assert daily["normalized"]["issuer_market_cap_USD"] == {"numerator": 12000000, "denominator": 1}
    assert daily["normalized"]["same_class_shares"] is None
    assert all(value is False if type(value) is bool else type(value) is int and value == 0
        for key, value in summary["authority"].items() if key != "provisional_source_format_ledger_only")
    assert summary["source_context_closure_attested"] is False
    assert value.provisional_sha256 == hash_bytes(canonical_json(summary).encode())
    counts, chains = Counter(), {}; all_chain = hash_payload([q.SCHEMA, hash_payload(q.ledger_policy())])
    for raw in records:
        role = json.loads(raw)["role"]; counts[role] += 1
        chains[role] = hash_payload([chains.get(role, hash_payload([q.SCHEMA, role])), hash_bytes(raw)])
        all_chain = hash_payload([all_chain, hash_bytes(raw)])
    assert summary["record_counts"] == dict(counts) and summary["record_chains"] == chains
    assert summary["records"] == len(records) and summary["encoded_record_bytes"] == sum(map(len, records))
    assert summary["all_records_sha256"] == all_chain


def test_selected_actions_and_named_pilot_quotes_are_not_full_coverage_or_cash(monkeypatch):
    unused, unused_source, value, encoded = completed(monkeypatch)
    records = [json.loads(raw) for raw in encoded]
    header = next(item["producer_record"] for item in records if item["role"] == "selected_terminal_actions_header")
    selected = [item["producer_record"] for item in records if item["role"] == "selected_terminal_action"]
    assert header["sources"][0]["input_row_count"] == 4 and len(selected) == 3
    assert all(item["raw_cells"] and item["origin"] and item["dictionary_origins"] for item in selected)
    assert all(item["consideration_source_evidence"] is None and item["field_refusal_reasons"] for item in selected)
    assert all(item["payment_date"] is item["payment_timestamp"] is None and item["terminal_economics_admitted"] is False for item in selected)
    quotes = [item["producer_record"] for item in records if item["role"] == "original_quotation"]
    assert quotes and all(item["quote"]["text"] and item["cue"]["text"] for item in quotes)
    assert all(item["consideration_cash_per_share"] is item["eligible_share_class"] is item["payment_date"] is item["effective_cash_available_at"] is None for item in quotes)
    assert all(item["semantic_status"] == "unreviewed_source_language_not_economic_assertion" for item in quotes)
    missing = [item["producer_record"] for item in records if item["role"] == "missing_named_pilot_case"]
    assert missing == [{"case": "FRC", "captured_in_this_pilot_evidence": False, "full_study_coverage_claimed": False, "semantic_or_cash_absence_inferred": False}]
    assert value.provisional_summary()["selected_ACTIONS_only"] is value.provisional_summary()["named_originals_pilot_only"] is True


def test_original_quote_overflow_remains_explicit(monkeypatch):
    source = document(raw=(b"USD 1 per share. " * 150), media="text/plain")
    unused_q, unused_source, unused_value, encoded = completed(monkeypatch, original_documents=(source,))
    cues = [json.loads(raw)["producer_record"] for raw in encoded if json.loads(raw)["role"] == "original_cue_inventory"]
    row = next(item for item in cues if item["category"] == "consideration_language")
    assert row["total_cues"] == 150 and row["quoted_cues"] == 128 and row["unquoted_cues"] == 22


@pytest.mark.parametrize("phase", ["before", "partial", "close"])
def test_summary_never_accepts_partial_or_early_closed_iteration(monkeypatch, phase):
    q = fresh(monkeypatch); source = component_stream(q); value = q.bind_retained_companion_ledger(source)
    iterator = value.iter_private_records()
    if phase != "before": next(iterator)
    if phase == "close": iterator.close()
    with pytest.raises(q.RetainedCompanionRefusal): value.provisional_summary()
    with pytest.raises(q.RetainedCompanionRefusal): value.iter_private_records()
    source.close()


@pytest.mark.parametrize("scope", ["components", "monthly"])
def test_external_drain_cannot_issue_provisional_exhaustion(monkeypatch, scope):
    q = fresh(monkeypatch); source = component_stream(q); value = q.bind_retained_companion_ledger(source)
    iterator = value.iter_private_records(); next(iterator)
    if scope == "monthly":
        monthly_iterator = iterator.gi_frame.f_locals["records"].gi_frame.f_locals["stream"]
        list(monthly_iterator)
    else: list(source)
    with pytest.raises(q.RetainedCompanionRefusal): list(iterator)
    with pytest.raises(q.RetainedCompanionRefusal): value.provisional_summary()
    source.close()


@pytest.mark.parametrize("scope", ["components", "monthly"])
def test_already_started_generators_are_rejected(monkeypatch, scope):
    q = fresh(monkeypatch)
    if scope == "components":
        source = component_stream(q); next(source)
        with pytest.raises(q.RetainedCompanionRefusal): q.bind_retained_companion_ledger(source)
    else:
        inner = fictional_panels(q); next(inner)
        def stream(): yield "monthly", inner
        source = stream(); value = q.bind_retained_companion_ledger(source)
        with pytest.raises(q.RetainedCompanionRefusal): list(value.iter_private_records())
        inner.close()
    source.close()


@pytest.mark.parametrize("phase", ["monthly_close", "actions_close", "originals_close"])
def test_original_late_context_error_prevents_provisional_report(monkeypatch, phase):
    q = fresh(monkeypatch); source = component_stream(q, error=phase); value = q.bind_retained_companion_ledger(source)
    with pytest.raises(RuntimeError, match="FICTIONAL_LATE"): list(value.iter_private_records())
    with pytest.raises(q.RetainedCompanionRefusal): value.provisional_summary()


@pytest.mark.parametrize("mutation", ["registry_clear", "registry_replace", "counter", "watch_adopt", "panels", "chain"])
def test_runtime_mirror_or_reflected_state_mutation_permanently_latches(monkeypatch, mutation):
    q = fresh(monkeypatch); source = component_stream(q); value = q.bind_retained_companion_ledger(source)
    iterator = value.iter_private_records()
    while json.loads(next(iterator))["role"] != "monthly_stocks_row": pass
    original = q._ISSUED[id(value)]; state = iterator.gi_frame.f_locals["state"]
    assert type(original[2]) is object  # No public mutable runtime state.
    if mutation == "registry_clear": q._ISSUED.clear()
    elif mutation == "registry_replace": q._ISSUED[id(value)] = tuple(list(original))
    elif mutation == "counter": state["monthly_rows"] = 0
    elif mutation == "watch_adopt": state["watches"] = dict(state["watches"])
    elif mutation == "panels": state["panels"].append(b"{}")
    else: state["chains"].clear()
    with pytest.raises(q.RetainedCompanionRefusal): next(iterator)
    q._ISSUED[id(value)] = original; q._FAILED.clear(); q._STARTED.clear(); state["failed"] = False
    with pytest.raises(q.RetainedCompanionRefusal): value.provisional_summary()
    replacement = component_stream(q)
    with pytest.raises(q.RetainedCompanionRefusal): q.bind_retained_companion_ledger(replacement)
    replacement.close(); source.close()


def test_payload_type_forgery_completion_flag_and_private_lookup_cannot_mint(monkeypatch):
    q = fresh(monkeypatch)
    with pytest.raises(q.RetainedCompanionRefusal): q.RetainedCompanionLedger()
    class Fake:
        def to_payload(self): pytest.fail("No untyped payload getter")
    def panels(): yield Fake()
    def components(): yield "monthly", panels()
    source = components(); value = q.bind_retained_companion_ledger(source)
    with pytest.raises(q.RetainedCompanionRefusal): q._lookup_completion(value)
    with pytest.raises(q.RetainedCompanionRefusal): q._access(value)
    with pytest.raises(q.RetainedCompanionRefusal): list(value.iter_private_records())
    source.close()


@pytest.mark.parametrize("binding", ["_require", "_registered", "producer_method"])
def test_original_boundary_and_producer_mutation_never_revives(monkeypatch, binding):
    q = fresh(monkeypatch); source = component_stream(q); value = q.bind_retained_companion_ledger(source)
    if binding == "producer_method": monkeypatch.setattr(market.MonthlyMarketQualification, "to_bytes", lambda self: b"{}")
    else: monkeypatch.setattr(q, binding, lambda *args: None)
    with pytest.raises(q.RetainedCompanionRefusal, match="changed"): value.iter_private_records()
    source.close()


def test_actual_input_always_refuses_even_after_full_provisional_completion(monkeypatch):
    q, unused_source, value, unused_records = completed(monkeypatch)
    with pytest.raises(q.RetainedCompanionRefusal, match="input"): value.require_actual_input()
    with pytest.raises(q.RetainedCompanionRefusal): value.provisional_summary()


@pytest.mark.parametrize("n", [2, 4])
def test_fullshape_resource_hash_work_is_linear_not_perrow_corpus_rehash(monkeypatch, n):
    counts = Counter(); namespace = {}
    def spy(raw):
        frame = sys._getframe(1)
        if namespace.get("model") is not None and frame.f_globals is namespace["model"].__dict__: counts[frame.f_code.co_name] += 1
        return hash_bytes(raw)
    def before(body, q):
        q._HASH_SPY = spy
        return body.replace("from data.hashing import canonical_json, hash_bytes, hash_payload", "from data.hashing import canonical_json, hash_payload\nhash_bytes = _HASH_SPY")
    q = fresh(monkeypatch, before_birth=before); namespace["model"] = q
    source = component_stream(q, n=n); value = q.bind_retained_companion_ledger(source)
    encoded = tuple(value.iter_private_records()); summary = value.provisional_summary()
    assert summary["monthly_rows"] == 112 * n
    assert counts["_monthly_records"] == 112 * 4  # One initial/final panel and raw-page check, independent of N.
    assert counts["_iterate"] == len(encoded) == summary["records"]  # Each emitted byte record hashed once.
    assert counts["_consideration_records"] == counts["_original_records"] == 1



def test_original_raw_BOM_HTML_is_exact_while_producer_suppression_remains_unchanged(monkeypatch):
    raw = b"\xef\xbb\xbf<html><script>paid $99 per share</script><p>USD 12.50 per share, conditional on surrender.</p></html>"
    captured = document(raw=raw)
    expected = originals.qualify_terminal_original_evidence((captured,), retrieved_at=NOW).to_payload()["documents"][0]
    unused_q, unused_source, unused_value, encoded = completed(monkeypatch, original_documents=(captured,))
    records = [json.loads(value) for value in encoded]
    original = next(item["producer_record"] for item in records if item["role"] == "original_raw_document")
    assert original["original_raw_UTF8"].encode("utf-8") == raw
    assert original["capture"]["raw_sha256"] == hash_bytes(raw)
    normalized = next(item["producer_record"] for item in records if item["role"] == "original_document")
    assert normalized == {key: item for key, item in expected.items() if key not in {"assertions", "cue_inventory"}}
    assert "$99" not in normalized["normalized_text"]


@pytest.mark.parametrize("kind", ["short", "duplicate", "reordered", "extra_panel", "extra_component"])
def test_exact_fixed_panel_and_component_order_cannot_be_shortened_or_extended(monkeypatch, kind):
    q = fresh(monkeypatch)
    def selected_panels():
        original = fictional_panels(q)
        if kind == "duplicate":
            first = next(original); yield first; yield first
        elif kind == "reordered":
            first, second = next(original), next(original); yield second; yield first
        else:
            for number, item in enumerate(original):
                if kind == "short" and number == 111: break
                yield item
            if kind == "extra_panel":
                yield next(fictional_panels(q))
        original.close()
    def components():
        yield "monthly", selected_panels()
        yield "selected_terminal_actions", actions()
        yield "named_terminal_originals", originals.qualify_terminal_original_evidence((document(),), retrieved_at=NOW)
        if kind == "extra_component": yield "extra", None
    source = components(); value = q.bind_retained_companion_ledger(source)
    with pytest.raises(q.RetainedCompanionRefusal): list(value.iter_private_records())
    with pytest.raises(q.RetainedCompanionRefusal): value.provisional_summary()
    source.close()


@pytest.mark.parametrize("limit", ["MAX_MONTHLY_ROWS", "MAX_MONTHLY_RAW_BYTES", "MAX_PANEL_BYTES", "MAX_COMPONENT_BYTES", "MAX_RECORD_BYTES", "MAX_RECORDS", "MAX_OUTPUT_BYTES"])
def test_finite_resource_limits_are_frozen_before_birth_and_never_extended(monkeypatch, limit):
    def before(body, unused_q):
        import ast
        tree = ast.parse(body)
        for node in tree.body:
            if isinstance(node, ast.Assign) and any(isinstance(item, ast.Name) and item.id == limit for item in node.targets):
                node.value = ast.Constant(1 if not isinstance(node.targets[0], ast.Tuple) else 1)
            elif isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Tuple):
                names = [item.id for item in node.targets[0].elts]
                if limit in names:
                    values = list(node.value.elts); values[names.index(limit)] = ast.Constant(0 if limit == "MAX_MONTHLY_ROWS" else 1)
                    node.value = ast.Tuple(elts=values, ctx=ast.Load())
        return ast.unparse(ast.fix_missing_locations(tree))
    q = fresh(monkeypatch, before_birth=before); source = component_stream(q)
    value = q.bind_retained_companion_ledger(source)
    with pytest.raises(q.RetainedCompanionRefusal, match="bounds"): list(value.iter_private_records())
    with pytest.raises(q.RetainedCompanionRefusal): value.provisional_summary()
    source.close()


@pytest.mark.parametrize("phase", ["monthly", "actions", "originals"])
def test_detached_snapshot_mutation_is_rejected_at_original_phase_boundary(monkeypatch, phase):
    q = fresh(monkeypatch); source = component_stream(q); value = q.bind_retained_companion_ledger(source)
    iterator = value.iter_private_records()
    role = {"monthly": "monthly_panel_header", "actions": "selected_terminal_actions_header", "originals": "named_terminal_originals_header"}[phase]
    while json.loads(next(iterator))["role"] != role: pass
    helper = iterator.gi_frame.f_locals["records"]
    payload = helper.gi_frame.f_locals["payload"]
    if phase == "monthly": payload["lastupdated_semantic"] = "invented_availability"
    elif phase == "actions": payload["terminal_events"][0]["payment_date"] = "2020-01-01"
    else: payload["documents"][0]["assertions"][0]["effective_cash_available_at"] = "2020-01-01"
    with pytest.raises(q.RetainedCompanionRefusal, match="changed"): list(iterator)
    with pytest.raises(q.RetainedCompanionRefusal): value.provisional_summary()
    source.close()
