"""Canonical producer objects over named fictional RAM sources only."""
from collections import Counter
from datetime import date, timedelta
import importlib.util
import io
import json
from pathlib import Path
import socket
import sys
import zipfile

import pytest

from data.hashing import canonical_json, hash_bytes, hash_payload
from research.short_interest_etf import native_dated_identity as identity
from research.short_interest_etf import sharadar_securities_master as master
from test_short_interest_native_dated_identity import page, row, COMPOSITE, NOW

SOURCE = Path(__file__).resolve().parents[1] / "research/short_interest_etf/native_identity_obligations.py"
ORIGINAL_DATE_SHA = "d6e722d910da972acfd5b91ae6147086e36cb99a522b634657d37f6a2781a7c0"
TOY_DATES = tuple((date(2023, 1, 1) + timedelta(days=ordinal)).isoformat() for ordinal in range(112))
_NEXT = 0


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def denied(*args, **kwargs): pytest.fail("Only fictional RAM producer sources are allowed")
    monkeypatch.setattr(socket, "socket", denied); monkeypatch.setattr(socket, "getaddrinfo", denied)


def archive(extra="", *, special=False):
    headers = "table,permaticker,ticker,exchange,isdelisted,category,figi,currency,location"
    records = f"stocks,1,SYN,XNYS,N,Domestic Common Stock Primary Class,{COMPOSITE},USD,US"
    if special:
        records += "\nsf1,9,FUND,XNYS,Y,Fund,,CAD,Canada"
        records += "\nstocks,2,DUP,XNAS,N,Domestic Common Stock,BBG000000003,USD,US"
        records += "\nstocks,2,DUP,XNAS,invalid,Domestic Common Stock,BBG000000004,,"
        records += "\nstocks,bad,RAW,XNYS,N,Unknown,not_figi,,"
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", zipfile.ZIP_STORED) as zipped:
        zipped.writestr("tickers.csv", headers + "\n" + records + "\n" + extra)
    return master.CapturedSharadarMasterArchive("tickers", output.getvalue(), master.request_sha256("download-tickers"))


def fresh(monkeypatch, *, registered_dates=False, before_birth=None):
    """Explicit TOY date-digest policy seam BEFORE model registration only."""
    global _NEXT
    _NEXT += 1; name = "_native_identity_obligations_toy_" + str(_NEXT)
    spec = importlib.util.spec_from_file_location(name, SOURCE); q = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, name, q)
    body = SOURCE.read_text()
    if not registered_dates: body = body.replace(ORIGINAL_DATE_SHA, hash_payload(list(TOY_DATES)))
    if before_birth is not None: body = before_birth(body, q)
    exec(compile(body, str(SOURCE), "exec"), q.__dict__)
    return q


def qualifications(index, *, dates=TOY_DATES, n=1, special=False, seen=None, error=None):
    for number, at in enumerate(dates):
        rows = [row(ticker="TOY" + str(ordinal)) for ordinal in range(n)]
        if special and number == 0:
            rows = [row(), row(ticker=" SYN ", active=False), row(ticker="NULL", cik=None,
                currency_name=None, primary_exchange=None), row(ticker="MALFORMED", cik=17,
                currency_name={"not": "text"}), row(ticker="OMITTED", base_currency_name="private_unretained"), 17]
        result = identity.qualify_dated_identity((page(True, rows, at=at), page(False, at=at)), index,
            query_date=at, started_at=NOW, retrieved_at=NOW)
        if seen is not None: seen[at] = result.to_bytes(), result.to_payload(), result
        yield result
        if error == number: raise RuntimeError("FICTIONAL_LATE_DATE_SCOPE_EXIT")


def components(*, captured=None, n=1, special=False, seen=None, events=None, error=None, index=None,
        expected=TOY_DATES, stream=None):
    events = [] if events is None else events
    captured = archive(special=special) if captured is None else captured
    events.append("master_enter")
    yield "original_tickers", captured
    events.append("identity_enter")
    index = identity.build_composite_native_index(captured) if index is None else index
    source = qualifications(index, n=n, special=special, seen=seen) if stream is None else stream
    yield "dated_identities", (index, expected, source)
    events.append("identity_exit")
    if error: raise RuntimeError("FICTIONAL_LATE_ORIGINAL_SOURCE_CLOSE")
    events.append("master_exit")


def completed(monkeypatch, **kwargs):
    q = fresh(monkeypatch); source = components(**kwargs); value = q.bind_native_identity_obligations(source)
    records = tuple(value.iter_private_records())
    return q, source, value, records


def test_full112_genuine_producer_conservation_all_master_tables_and_refusals(monkeypatch):
    captured = archive(special=True); original = master._parsed(captured); seen, events = {}, []
    q, source, value, encoded = completed(monkeypatch, captured=captured, special=True, seen=seen, events=events)
    records = [json.loads(raw) for raw in encoded]; summary = value.provisional_summary()
    assert source.gi_frame is None and len(summary["dates"]) == len(seen) == 112
    assert events == ["master_enter", "identity_enter", "identity_exit", "master_exit"]
    assert next(item["producer_record"] for item in records if item["role"] == "original_tickers_header") == {key: item for key, item in original.items() if key != "rows"}
    retained = [item["producer_record"] for item in records if item["role"] == "original_tickers_row"]
    assert retained == original["rows"] and len(retained) == summary["master_rows"] == 5
    assert retained[1]["normalized"]["table"] == "sf1"
    assert all(item["refusal_reason"] == "duplicate_primary_key_all_copies_quarantined" for item in retained[2:4])
    for at, (unused_raw, producer, unused_object) in seen.items():
        scoped = [item for item in records if item["origin"].get("query_date") == at]
        assert next(item["producer_record"] for item in scoped if item["role"] == "dated_identity_header") == {key: item for key, item in producer.items() if key != "rows"}
        assert [item["producer_record"] for item in scoped if item["role"] == "dated_identity_row"] == producer["rows"]
    assert summary["dated_rows"] == sum(len(item[1]["rows"]) for item in seen.values())
    counts, chains = Counter(), {}; all_chain = hash_payload([q.SCHEMA, hash_payload(q.obligation_policy())])
    for raw in encoded:
        role = json.loads(raw)["role"]; counts[role] += 1
        chains[role] = hash_payload([chains.get(role, hash_payload([q.SCHEMA, role])), hash_bytes(raw)])
        all_chain = hash_payload([all_chain, hash_bytes(raw)])
    assert summary["record_counts"] == dict(counts) and summary["record_chains"] == chains
    assert summary["all_records_sha256"] == all_chain and summary["records"] == len(encoded)
    assert summary["encoded_record_bytes"] == sum(map(len, encoded))
    assert value.provisional_sha256 == hash_bytes(canonical_json(summary).encode())


def test_compact_null_omission_and_current_master_are_not_source_absence_or_admission(monkeypatch):
    q, unused_source, value, encoded = completed(monkeypatch, special=True)
    records = [json.loads(raw) for raw in encoded]
    master_rows = [item for item in records if item["role"] == "original_tickers_row"]
    assert all(item["observation"]["temporal_semantics"] == "current_master_assertions_not_backdated" for item in master_rows)
    selected = {item["producer_record"][2]: item for item in records if item["role"] == "dated_identity_row" and item["origin"]["query_date"] == TOY_DATES[0]}
    for label in ("NULL", "MALFORMED"):
        fields = selected[label]["observation"]["field_observations"]
        assert fields["cik"]["observation_status"] == "producer_null_unassessed"
        assert fields["currency_name"]["raw_token_state"] == "not_assessed_from_compact_qualification"
    assert "base_currency_name" not in q.identity.ROW_FIELDS
    assert "private_unretained" not in canonical_json(selected["OMITTED"])
    assert all(item["observation"]["class_count"] == "not_in_this_scope" for item in selected.values())
    assert all(item["observation"]["venue_namespace_assessment"]["source_admitted"] is False for item in selected.values())
    summary = value.provisional_summary()
    assert summary["source_context_closure_attested"] is summary["raw_optional_tokens_loaded"] is False
    assert all(item is False if type(item) is bool else type(item) is int and item == 0
        for name, item in summary["authority"].items() if name != "provisional_source_obligations_only")
    with pytest.raises(q.NativeIdentityObligationRefusal, match="input"): value.require_actual_input()
    with pytest.raises(q.NativeIdentityObligationRefusal): value.provisional_summary()


def test_unmodified_production_date_pin_rejects_toy112_even_if_sorted(monkeypatch):
    q = fresh(monkeypatch, registered_dates=True); source = components(); value = q.bind_native_identity_obligations(source)
    with pytest.raises(q.NativeIdentityObligationRefusal, match="dates"): list(value.iter_private_records())
    assert q.obligation_policy()["expected_dates_sha256"] == ORIGINAL_DATE_SHA
    source.close()


@pytest.mark.parametrize("kind", ["reordered", "short", "duplicate", "extra", "foreign_index"])
def test_exact_date_catalogue_and_original_index_cannot_be_substituted(monkeypatch, kind):
    q = fresh(monkeypatch); captured = archive(); index = identity.build_composite_native_index(captured)
    dates = TOY_DATES[::-1] if kind == "reordered" else TOY_DATES
    if kind == "foreign_index": index = identity.build_composite_native_index(archive("stocks,3,OTHER,XNAS,N,Domestic Common Stock,BBG000000008,USD,US\n"))
    def selected():
        original = qualifications(index)
        try:
            for ordinal, item in enumerate(original):
                if kind == "short" and ordinal == 111: break
                yield item
                if kind == "duplicate" and ordinal == 0: yield item
            if kind == "extra": yield next(qualifications(index))
        finally: original.close()
    source = components(captured=captured, index=index, expected=dates, stream=selected())
    value = q.bind_native_identity_obligations(source); observed = []
    with pytest.raises(q.NativeIdentityObligationRefusal):
        for raw in value.iter_private_records(): observed.append(json.loads(raw))
    if kind == "foreign_index":
        assert any(item["role"] == "original_tickers_row" for item in observed)
        assert any(item["role"] == "original_reader_index_row" for item in observed)
    with pytest.raises(q.NativeIdentityObligationRefusal): value.provisional_summary()
    source.close()


@pytest.mark.parametrize("error", ["date", "component"])
def test_late_original_generator_errors_veto_provisional(monkeypatch, error):
    q = fresh(monkeypatch); captured = archive(); index = identity.build_composite_native_index(captured)
    stream = qualifications(index, error=111) if error == "date" else qualifications(index)
    source = components(captured=captured, index=index, stream=stream, error=error == "component")
    value = q.bind_native_identity_obligations(source)
    with pytest.raises(RuntimeError): list(value.iter_private_records())
    with pytest.raises(q.NativeIdentityObligationRefusal): value.provisional_summary()
    source.close()


@pytest.mark.parametrize("operation", ["early_summary", "early_close", "second_iterator", "external_components", "external_dates"])
def test_partial_or_external_drains_latch_permanently(monkeypatch, operation):
    q = fresh(monkeypatch); captured = archive(); index = identity.build_composite_native_index(captured)
    dates = qualifications(index); source = components(captured=captured, index=index, stream=dates)
    value = q.bind_native_identity_obligations(source); own = value.iter_private_records(); next(own)
    if operation == "early_summary":
        with pytest.raises(q.NativeIdentityObligationRefusal): value.provisional_summary()
    elif operation == "early_close": own.close()
    elif operation == "second_iterator":
        with pytest.raises(q.NativeIdentityObligationRefusal): value.iter_private_records()
    elif operation == "external_components": next(source)
    else:
        while dates.gi_frame is not None and not dates.gi_suspended: next(own)
        next(dates)
    with pytest.raises(q.NativeIdentityObligationRefusal):
        list(own); value.provisional_summary()
    own.close(); source.close(); dates.close()


@pytest.mark.parametrize("name", ["_ISSUED", "_FAILED", "_STARTED"])
def test_registry_clear_cannot_reset_private_issuance_or_failure(monkeypatch, name):
    q = fresh(monkeypatch); source = components(); value = q.bind_native_identity_obligations(source)
    own = value.iter_private_records(); next(own)
    with pytest.raises(q.NativeIdentityObligationRefusal): value.provisional_summary()
    getattr(q, name).clear()
    with pytest.raises(q.NativeIdentityObligationRefusal): list(own)
    with pytest.raises(q.NativeIdentityObligationRefusal): q.bind_native_identity_obligations(components())
    own.close(); source.close()


@pytest.mark.parametrize("kind", ["archive", "producer", "state", "counter", "watches"])
def test_originals_and_private_state_cannot_be_replaced_between_yields(monkeypatch, kind):
    q = fresh(monkeypatch); captured = archive(); source = components(captured=captured)
    value = q.bind_native_identity_obligations(source); own = value.iter_private_records(); next(own)
    if kind == "archive": object.__setattr__(captured, "raw", bytes(bytearray(captured.raw)))
    elif kind == "producer": monkeypatch.setattr(identity, "qualify_dated_identity", lambda *args, **kwargs: None)
    else:
        state = own.gi_frame.f_locals["state"]
        if kind == "state": own.gi_frame.f_locals["state"] = dict(state)
        elif kind == "counter": state["total"] = 0
        else: state["watches"].clear()
    with pytest.raises(q.NativeIdentityObligationRefusal): list(own)
    with pytest.raises(q.NativeIdentityObligationRefusal): value.provisional_summary()
    own.close(); source.close()


@pytest.mark.parametrize("kind", ["payload", "fake_index", "fake_qualification", "nonfresh"])
def test_raw_payload_and_forged_or_started_inputs_refuse(monkeypatch, kind):
    q = fresh(monkeypatch); captured = archive(); index = identity.build_composite_native_index(captured)
    if kind == "payload": source = ["caller_json_not_capability"]
    elif kind == "fake_index": source = components(captured=captured, index=object.__new__(identity.CompositeNativeIndex))
    elif kind == "fake_qualification":
        def fake(): yield object.__new__(identity.DatedIdentityQualification)
        source = components(captured=captured, index=index, stream=fake())
    else: source = components(); next(source)
    with pytest.raises((q.NativeIdentityObligationRefusal, identity.NativeDatedIdentityError, AttributeError)):
        value = q.bind_native_identity_obligations(source); list(value.iter_private_records())
    if hasattr(source, "close"): source.close()


@pytest.mark.parametrize("limit", ["MAX_MASTER_REPORT_BYTES", "MAX_DATE_BYTES", "MAX_DATED_ROWS", "MAX_DATED_BYTES", "MAX_RECORD_BYTES", "MAX_RECORDS", "MAX_OUTPUT_BYTES"])
def test_finite_offline_limits_are_frozen_before_birth(monkeypatch, limit):
    def before(body, unused_module):
        import ast
        tree = ast.parse(body)
        for node in tree.body:
            if isinstance(node, ast.Assign) and len(node.targets) == 1:
                target = node.targets[0]
                if isinstance(target, ast.Name) and target.id == limit: node.value = ast.Constant(1)
                elif isinstance(target, ast.Tuple):
                    names = [item.id for item in target.elts]
                    if limit in names:
                        values = list(node.value.elts); values[names.index(limit)] = ast.Constant(1)
                        node.value = ast.Tuple(elts=values, ctx=ast.Load())
        return ast.unparse(ast.fix_missing_locations(tree))
    q = fresh(monkeypatch, before_birth=before); source = components(n=2)
    value = q.bind_native_identity_obligations(source)
    with pytest.raises(q.NativeIdentityObligationRefusal, match="bounds"): list(value.iter_private_records())
    source.close()


@pytest.mark.parametrize("n", [1, 3])
def test_new_model_whole_date_hash_work_does_not_scale_per_row(monkeypatch, n):
    observed = Counter()
    def before(body, module):
        def counted(raw): observed[raw] += 1; return hash_bytes(raw)
        module._TOY_HASH = counted
        return body.replace("from data.hashing import canonical_json, hash_bytes, hash_payload", "from data.hashing import canonical_json, hash_payload\nhash_bytes = _TOY_HASH")
    q = fresh(monkeypatch, before_birth=before); seen = {}; source = components(n=n, seen=seen)
    value = q.bind_native_identity_obligations(source); encoded = tuple(value.iter_private_records())
    assert len(seen) == 112 and value.provisional_summary()["dated_rows"] == 112 * n
    assert all(observed[raw] == 2 for raw, unused_payload, unused_cap in seen.values())
    assert sum(observed[raw] for raw, unused_payload, unused_cap in seen.values()) == 224
    assert all(observed[raw] == 1 for raw in encoded)


def test_genuine_all_null_quarantine_is_conserved_without_relation_fact(monkeypatch):
    unused_q, unused_source, value, encoded = completed(monkeypatch, special=True)
    refused = [json.loads(raw) for raw in encoded if json.loads(raw)["role"] == "dated_identity_row"
        and "source_row_not_object" in json.loads(raw)["producer_record"][-1]]
    assert len(refused) == 1 and refused[0]["producer_record"][2:6] == [None, None, None, None]
    assert refused[0]["observation"]["relation_status"] == "relation_refused"
    assert refused[0]["observation"]["source_row_disposition"] == "ambiguous_or_refused"
    assert value.provisional_summary()["dated_rows"] == 117


def test_wrong_genuine_date_master_preserves_both_scopes_but_vetoes_join(monkeypatch):
    q = fresh(monkeypatch); captured = archive(); index = identity.build_composite_native_index(captured)
    foreign = identity.build_composite_native_index(archive("sf1,8,OTHER,XNAS,N,Fund,,CAD,Canada\n"))
    source = components(captured=captured, index=index, stream=qualifications(foreign))
    value = q.bind_native_identity_obligations(source); observed = []
    with pytest.raises(q.NativeIdentityObligationRefusal, match="master_link"):
        for raw in value.iter_private_records(): observed.append(json.loads(raw))
    assert any(item["role"] == "original_tickers_row" for item in observed)
    dated = [item for item in observed if item["role"] == "dated_identity_row"]
    assert dated and dated[0]["observation"]["relation_status"] == "relation_refused"
    assert next(item for item in observed if item["role"] == "dated_identity_header")["observation"]["same_master_pins"] is False
    with pytest.raises(q.NativeIdentityObligationRefusal): value.provisional_summary()
    source.close()


@pytest.mark.parametrize("replacement", [False, 1, -1])
def test_mutated_master_row_link_cannot_alias_boolean_or_other_original_row(monkeypatch, replacement):
    q = fresh(monkeypatch); captured = archive(); index = identity.build_composite_native_index(captured)
    def changed():
        for original in qualifications(index):
            payload = original.to_payload(); payload["rows"][0][15] = replacement
            raw = canonical_json(payload).encode(); anchor = (raw,)
            object.__setattr__(original, "_bytes", raw); object.__setattr__(original, "_anchor", anchor); object.__setattr__(original, "_identity", anchor)
            yield original
    source = components(captured=captured, index=index, stream=changed()); value = q.bind_native_identity_obligations(source)
    with pytest.raises(q.NativeIdentityObligationRefusal): list(value.iter_private_records())
    with pytest.raises(q.NativeIdentityObligationRefusal): value.provisional_summary()
    source.close()


def test_detached_date_snapshot_mutation_cannot_mint_provisional(monkeypatch):
    q = fresh(monkeypatch); source = components(); value = q.bind_native_identity_obligations(source); own = value.iter_private_records()
    while True:
        raw = next(own)
        if json.loads(raw)["role"] == "dated_identity_header": break
    dated = own.gi_frame.f_locals["records"]
    dated.gi_frame.f_locals["payload"]["rows"][0][12] = "0000000099"
    with pytest.raises(q.NativeIdentityObligationRefusal, match="changed"): list(own)
    with pytest.raises(q.NativeIdentityObligationRefusal): value.provisional_summary()
    own.close(); source.close()


@pytest.mark.parametrize("n", [100, 200])
def test_bounded_full112_streaming_calibration_no_source_IO(monkeypatch, n):
    import time
    import tracemalloc
    counters = Counter()
    def before(body, module):
        def counted(raw):
            if b'"schema":"si-native-identity-obligations-v1-record"' in raw: counters["record_hashes"] += 1
            elif b'"schema":"si-native-dated-identity-qualified-date-v1"' in raw: counters["whole_date_hashes"] += 1
            return hash_bytes(raw)
        module._TOY_HASH = counted
        return body.replace("from data.hashing import canonical_json, hash_bytes, hash_payload", "from data.hashing import canonical_json, hash_payload\nhash_bytes = _TOY_HASH")
    q = fresh(monkeypatch, before_birth=before); source = components(n=n); value = q.bind_native_identity_obligations(source)
    tracemalloc.start(); started = time.monotonic(); records = 0
    for unused_raw in value.iter_private_records(): records += 1
    elapsed = time.monotonic() - started; unused_current, peak = tracemalloc.get_traced_memory(); tracemalloc.stop()
    summary = value.provisional_summary()
    assert summary["dated_rows"] == 112 * n and records == summary["records"]
    assert counters["whole_date_hashes"] == 224 and counters["record_hashes"] == records
    print(" RAM_CALIBRATION " + json.dumps({"rows_per_date": n, "dated_rows": summary["dated_rows"],
        "records": records, "new_model_whole_date_hashes": counters["whole_date_hashes"],
        "new_model_record_hashes": counters["record_hashes"], "seconds": round(elapsed, 4), "traced_peak_bytes": peak}, sort_keys=True))
