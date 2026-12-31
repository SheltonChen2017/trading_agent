"""Fabricated source-format/native joins only; no USB, HTTP or outcomes."""
from __future__ import annotations

import ast
from collections import Counter
import copy
import hashlib
import importlib.abc
import importlib.machinery
import gc
import importlib.util
import json
from pathlib import Path
import socket
import sys
from urllib.parse import urlencode

import pytest

from data.hashing import canonical_json, hash_bytes
import research.short_interest_etf.native_dated_identity as identity
import research.short_interest_etf.native_dated_class_reference as classes
import research.short_interest_etf.native_population_class_matrix as matrices
import research.short_interest_etf.native_listed_venue_namespace as venues
from test_short_interest_firstrate_rows import prepared as row_fixture, archive, HEADER
from test_short_interest_native_dated_identity import page, row, NOW
from test_short_interest_native_population_class_matrix import fixture, bind, row as population_row
from test_short_interest_native_dated_class_reference import capture, result
from test_short_interest_sharadar_securities_master import archives, ticker


SOURCE = Path(__file__).resolve().parents[1] / "research/short_interest_etf/firstrate_native_candidates.py"
NEXT = 0


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def denied(*args, **kwargs): pytest.fail("network outside fabricated candidate model")
    monkeypatch.setattr(socket, "socket", denied)
    monkeypatch.setattr(socket, "getaddrinfo", denied)


def prepared(monkeypatch, *, full="2023-02-28,12,4,3\n", year="2023-02-28,12,4,3\n", label="SYN"):
    """The only alias seam is selected before binding this new RAM model."""
    global NEXT
    full_zip = archive(members=((label + "_short_interest.csv", HEADER + full),))
    year_zip = archive(members=((label + "_short_interest.csv", HEADER + year),))
    source_rows, blobs = row_fixture(monkeypatch, full=full_zip, year=year_zip)
    NEXT += 1; name = "_fabricated_firstrate_candidates_" + str(NEXT)
    spec = importlib.util.spec_from_file_location(name, SOURCE); q = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, name, q)
    code = SOURCE.read_text().replace("import research.short_interest_etf.firstrate_short_interest_rows as rows",
        "rows = sys.modules[" + repr(source_rows.__name__) + "]")
    exec(compile(code, str(SOURCE), "exec"), q.__dict__)
    return q, source_rows.build_registered_row_inventory(*blobs)


def native(*, dates=("2023-02-28",), entries=None, master_rows=None):
    master_rows = [ticker("SYN", "1")] if master_rows is None else master_rows
    original = archives({"tickers": master_rows, "actions": [], "descriptions": []})[0]
    index = identity.build_composite_native_index(original)
    reports = []
    for at in dates:
        records = [row()] if entries is None else entries[at] if type(entries) is dict else entries
        reports.append(identity.qualify_dated_identity((page(True, records, at=at), page(False, at=at)),
            index, query_date=at, started_at=NOW, retrieved_at=NOW))
    return tuple(reports), index, original


def class_reference(original, *, dates=("2023-02-28",), values=None):
    report, pages = fixture({1: [population_row("SYN", at) for at in dates]})
    matrix = matrices.freeze_native_population_class_matrix(bind(report), iter(pages))
    plan = classes.freeze_native_class_query_plan(matrix, mode="exact_cells")
    tickets = tuple(plan.iter_queries())
    values = [result("SYN")] * len(tickets) if values is None else values
    return classes.qualify_native_dated_class_reference(plan, original,
        (capture(ticket, value) for ticket, value in zip(tickets, values, strict=True)),
        retrieved_at="2026-10-14T02:01:00Z")


def execute(monkeypatch, *, source=None, entries=None, master_rows=None, count=False, values=None):
    q, rows = prepared(monkeypatch, **({} if source is None else source))
    dated, index, original = native(entries=entries, master_rows=master_rows)
    reference = class_reference(original, values=values) if count else None
    inventory = q.bind_first_rate_native_candidates(rows, dated, index, class_reference=reference)
    outputs = [json.loads(raw) for raw in inventory.iter_private_candidates()]
    return q, rows, inventory, outputs


def test_exact_source_rows_preserved_full_primary_year_comparison_and_no_new_authority(monkeypatch):
    q, rows, value, outputs = execute(monkeypatch)
    assert len(outputs) == 2
    assert [p["contribution_role"] for p in outputs] == ["primary_full", "comparison_year_only"]
    assert all(p["first_rate_row"]["lexical_cells"] == ["2023-02-28", "12", "4", "3"] for p in outputs)
    assert all(p["native_candidate"]["provider_security_id"] == "sharadar:permaticker:1" for p in outputs)
    assert all(p["native_candidate"]["query_date"] == "2023-02-28" and p["historical_available_at"] is None for p in outputs)
    assert all(p["disposition"] == "exact_label_date_candidate_missing_count" for p in outputs)
    summary = value.private_summary()
    assert summary["source_rows_emitted"] == rows.private_summary()["all_lexical_rows_visited"] == 2
    assert summary["source_row_inventory_sha256"] == rows.sha256
    assert summary["full_primary_year_comparison_only"] is True
    assert summary["candidate_dispositions"] == {"exact_label_date_candidate_missing_count": 2}
    assert value.sha256 == hash_bytes(canonical_json(summary).encode())
    assert all(v is False if type(v) is bool else type(v) is int and v == 0 for k, v in summary["authority"].items()
        if k not in ("candidate_inventory_only", "owner_local_only"))
    assert not any(key in canonical_json(outputs).lower() for key in ('"s1"', '"ratio"', '"price"', '"return"'))
    with pytest.raises(q.FirstRateNativeCandidateRefusal, match="input"): value.require_actual_input()


def test_optional_genuine_same_date_class_count_retains_observation_without_division(monkeypatch):
    unused, unused_rows, value, outputs = execute(monkeypatch, count=True)
    assert all(p["disposition"] == "exact_label_date_and_count_candidate" for p in outputs)
    assert all(p["same_class_count_candidate"]["numerator"] == 123 and p["same_class_count_candidate"]["denominator"] == 1 for p in outputs)
    assert all(p["class_count_origins"] for p in outputs)
    assert value.private_summary()["native_input_pins"]["class_reference_sha256"] is not None


@pytest.mark.parametrize("changes,reason", [({"cik": None}, "positive_dated_CIK_missing_or_malformed"),
    ({"cik": "0000000000"}, "positive_dated_CIK_missing_or_malformed"),
    ({"currency_name": None}, "dated_USD_not_observed"), ({"currency_name": "USD"}, "dated_USD_not_observed"),
    ({"primary_exchange": "OTCM"}, "dated_primary_MIC_nonlisting_namespace"),
    ({"share_class_figi": None}, "dated_separate_composite_class_missing")])
def test_missing_identity_components_are_retained_with_explicit_local_disposition(monkeypatch, changes, reason):
    unused, unused_rows, value, outputs = execute(monkeypatch, entries=[row(**changes)])
    assert all(p["native_candidate"] is None and p["disposition"] == "candidate_refused" for p in outputs)
    assert all(reason in p["refusal_reasons"] for p in outputs)
    assert value.private_summary()["source_rows_emitted"] == 2


@pytest.mark.parametrize("peer", [row(), row(ticker=" SYN "), row(ticker="OTHER"),
    row(ticker="OTHER", composite_figi="BBG000000003")])
def test_every_identifiable_duplicate_or_class_conflict_peer_blocks_first_match(monkeypatch, peer):
    peer_master = ticker("OTHER", "2"); peer_master["figi"] = "BBG000000003"
    unused, unused_rows, value, outputs = execute(monkeypatch, entries=[row(), peer], master_rows=[ticker("SYN", "1"), peer_master])
    assert all(p["native_candidate"] is None for p in outputs)
    assert all(p["refusal_reasons"] for p in outputs)
    assert value.private_summary()["source_rows_emitted"] == 2


def test_ticker_reuse_binds_only_each_exact_date_native_identity_not_current_name(monkeypatch):
    q, rows = prepared(monkeypatch, full="2023-02-28,12,4,3\n2023-05-15,9,3,3\n", year="")
    second = ticker("OTHER", "2"); second["figi"] = "BBG000000003"
    dates = ("2023-02-28", "2023-05-15")
    dated, index, unused = native(dates=dates, entries={dates[0]: [row()], dates[1]: [row(composite_figi="BBG000000003", share_class_figi="BBG000000004")]},
        master_rows=[ticker("SYN", "1"), second])
    value = q.bind_first_rate_native_candidates(rows, dated, index)
    output = [json.loads(raw) for raw in value.iter_private_candidates()]
    assert [p["native_candidate"]["provider_security_id"] for p in output] == ["sharadar:permaticker:1", "sharadar:permaticker:2"]
    assert value.private_summary()["source_rows_emitted"] == 2


def test_no_date_backfill_or_symbol_rewriting(monkeypatch):
    unused, unused_rows, unused_value, output = execute(monkeypatch, source={"label": "SYN-A", "full": "2023-02-27,12,4,3\n", "year": ""})
    assert output[0]["native_candidate"] is None
    assert "exact_dated_label_identity_unobserved" in output[0]["refusal_reasons"]


def test_quarantined_and_malformed_duplicate_source_rows_keep_exact_tokens_and_origins(monkeypatch):
    unused, rows, value, output = execute(monkeypatch, source={"full": "2023-02-28,12,4,3\n2023-02-28,broken,4,3\nBAD,9,3,3\n", "year": ""})
    assert len(output) == 3 and all(p["native_candidate"] is None for p in output)
    assert [p["first_rate_row"]["lexical_cells"][1] for p in output] == ["12", "broken", "9"]
    assert len({p["first_rate_row"]["origin"]["row_ordinal"] for p in output}) == 3
    assert all(set(p["first_rate_row"]["quarantine_reasons"]) <= set(p["refusal_reasons"]) for p in output)
    assert value.private_summary()["source_rows_emitted"] == rows.private_summary()["all_lexical_rows_visited"] == 3


def test_class_mismatch_and_wrong_date_are_missing_count_not_global_failure(monkeypatch):
    unused, unused_rows, value, output = execute(monkeypatch, count=True, values=[result("SYN", share_class_figi="BBG000000009")])
    assert all(p["native_candidate"] is not None and p["same_class_count_candidate"] is None for p in output)
    assert all(p["disposition"] == "exact_label_date_candidate_missing_count" for p in output)
    assert value.private_summary()["source_rows_emitted"] == 2


@pytest.mark.parametrize("phase", ["before", "partial", "closed"])
def test_only_genuine_binder_and_source_exhaustion_complete_and_failure_latches(monkeypatch, phase):
    q, rows = prepared(monkeypatch); dated, index, unused = native()
    value = q.bind_first_rate_native_candidates(rows, dated, index)
    if phase != "before":
        it = value.iter_private_candidates(); next(it)
        if phase == "closed": it.close()
    with pytest.raises(q.FirstRateNativeCandidateRefusal): value.private_summary()
    q._ISSUED[id(value)][2]["failed"] = False
    with pytest.raises(q.FirstRateNativeCandidateRefusal, match="latched"): value.iter_private_candidates()


def test_external_source_drain_cannot_forge_complete_binder_conservation(monkeypatch):
    q, rows = prepared(monkeypatch, full="2023-02-28,12,4,3\n2023-03-15,9,3,3\n", year="")
    dated, index, unused = native(); value = q.bind_first_rate_native_candidates(rows, dated, index)
    it = value.iter_private_candidates(); next(it)
    list(q._ISSUED[id(value)][2]["source_iterator"])
    with pytest.raises(q.FirstRateNativeCandidateRefusal, match="conservation"): list(it)
    with pytest.raises(q.FirstRateNativeCandidateRefusal, match="latched"): value.private_summary()


def test_skipping_only_year_comparison_rows_still_refuses_source_conservation(monkeypatch):
    q, rows = prepared(monkeypatch); dated, index, unused = native()
    value = q.bind_first_rate_native_candidates(rows, dated, index)
    it = value.iter_private_candidates(); first = json.loads(next(it))
    assert first["contribution_role"] == "primary_full"
    source = q._ISSUED[id(value)][2]["source_iterator"]
    next(source)
    with pytest.raises(StopIteration): next(source)
    with pytest.raises(q.FirstRateNativeCandidateRefusal, match="conservation"): list(it)


def test_projection_maps_are_immutable_and_genuine_streaming_does_not_retain_rows(monkeypatch):
    q, rows = prepared(monkeypatch, full="2023-02-28,12,4,3\n" * 200, year="")
    dated, index, unused = native(); value = q.bind_first_rate_native_candidates(rows, dated, index)
    native_map, class_map = value._anchor[4]
    with pytest.raises(TypeError): native_map[("2023-02-28", "SYN")] = ()
    with pytest.raises(TypeError): class_map[("2023-02-28", "SYN")] = ()
    maximum = count = 0
    for raw in value.iter_private_candidates():
        assert type(raw) is bytes
        count += 1; gc.collect()
        maximum = max(maximum, len(q.rows._ROWS))
    assert count == 200 and maximum <= 2
    assert value.private_summary()["source_rows_emitted"] == 200


def test_foreign_generator_and_manual_completion_cannot_mint_terminal_report(monkeypatch):
    q, rows = prepared(monkeypatch); dated, index, unused = native()
    value = q.bind_first_rate_native_candidates(rows, dated, index)
    state = q._ISSUED[id(value)][2]
    with pytest.raises(q.FirstRateNativeCandidateRefusal, match="factory"):
        q._store_completion(value, state, b"{}", sys._getframe())
    value.iter_private_candidates()
    with pytest.raises(q.FirstRateNativeCandidateRefusal, match="factory"): next(q._iterate(value, state))
    with pytest.raises(q.FirstRateNativeCandidateRefusal, match="latched"): value.private_summary()


def test_completed_summary_mirror_and_payload_mutation_do_not_change_birth_authority(monkeypatch):
    q, rows = prepared(monkeypatch); dated, index, unused = native(); value = q.bind_first_rate_native_candidates(rows, dated, index)
    list(value.iter_private_candidates()); payload = value.private_summary(); payload["authority"]["source_admitted"] = True
    assert value.private_summary()["authority"]["source_admitted"] is False
    issued = q._COMPLETIONS[id(value)]; forged = (issued[0], issued[1], canonical_json(payload).encode())
    q._COMPLETIONS[id(value)] = q._ISSUED[id(value)][2]["completion"] = forged
    with pytest.raises(q.FirstRateNativeCandidateRefusal, match="incomplete"): value.private_summary()


@pytest.mark.parametrize("change", ["factory", "copied", "require", "registration", "native_method"])
def test_factory_and_registered_inputs_cannot_be_replaced_after_binding(monkeypatch, change):
    q, rows = prepared(monkeypatch); dated, index, unused = native(); value = q.bind_first_rate_native_candidates(rows, dated, index)
    if change == "factory":
        with pytest.raises(q.FirstRateNativeCandidateRefusal, match="factory"): q.FirstRateNativeCandidateInventory()
        return
    if change == "copied":
        with pytest.raises(q.FirstRateNativeCandidateRefusal): copy.copy(value).iter_private_candidates()
        return
    if change == "require": monkeypatch.setattr(q, "_require", lambda *args: None)
    elif change == "registration": monkeypatch.setattr(q, "_registered", lambda: None)
    else: monkeypatch.setattr(identity.CompositeNativeIndex, "lookup", lambda *args: ())
    with pytest.raises(q.FirstRateNativeCandidateRefusal, match="changed"): value.iter_private_candidates()


def test_untyped_inputs_and_foreign_row_namespace_rejected_before_payload_access(monkeypatch):
    q, rows = prepared(monkeypatch); dated, index, unused = native()
    class Fake:
        def to_payload(self): pytest.fail("untyped source read")
    for args in ((Fake(), dated, index), (rows, list(dated), index), (rows, dated, Fake())):
        with pytest.raises(q.FirstRateNativeCandidateRefusal, match="types"): q.bind_first_rate_native_candidates(*args)
    import research.short_interest_etf.firstrate_native_candidates as production
    with pytest.raises(production.FirstRateNativeCandidateRefusal, match="types"):
        production.bind_first_rate_native_candidates(rows, dated, index)


def test_reordered_duplicate_dates_and_exceeded_bound_refuse(monkeypatch):
    q, rows = prepared(monkeypatch); dated, index, unused = native(dates=("2023-02-28", "2023-05-15"))
    for dates in (dated[::-1], (dated[0], dated[0])):
        with pytest.raises(q.FirstRateNativeCandidateRefusal, match="native"): q.bind_first_rate_native_candidates(rows, dates, index)
    with pytest.raises(q.FirstRateNativeCandidateRefusal, match="types"):
        q.bind_first_rate_native_candidates(rows, (dated[0],) * (q.MAX_IDENTITY_DATES + 1), index)


def test_original_venue_globals_cannot_change_OTC_source_candidate_after_registration(monkeypatch):
    q, rows = prepared(monkeypatch)
    dated, index, unused = native(entries=[row(primary_exchange="OTCM")])
    policy_sha = hash_bytes(canonical_json(q.candidate_policy()).encode())
    monkeypatch.setattr(venues, "NONLISTING", venues.NONLISTING - {"OTCM"})
    monkeypatch.setattr(venues, "VENUES", venues.VENUES + (("OTCM", "Fabricated", "2000-01-01", "fabricated"),))
    assert hash_bytes(canonical_json(q.candidate_policy()).encode()) == policy_sha
    with pytest.raises(q.FirstRateNativeCandidateRefusal, match="changed"): q._registered()
    with pytest.raises(q.FirstRateNativeCandidateRefusal, match="changed"):
        q.bind_first_rate_native_candidates(rows, dated, index)


@pytest.mark.parametrize("binding", ["ROW_FIELDS", "_authority", "identity_policy", "venue_policy"])
def test_upstream_policy_and_row_schema_bindings_cannot_drift_after_registration(monkeypatch, binding):
    q, rows = prepared(monkeypatch); dated, index, unused = native()
    if binding == "ROW_FIELDS": monkeypatch.setattr(identity, binding, tuple(reversed(identity.ROW_FIELDS)))
    elif binding == "_authority": monkeypatch.setattr(identity, binding, lambda: {"source_admitted": True})
    elif binding == "identity_policy": monkeypatch.setattr(identity, binding, lambda: {})
    else: monkeypatch.setattr(venues, binding, lambda: {})
    with pytest.raises(q.FirstRateNativeCandidateRefusal, match="changed"):
        q.bind_first_rate_native_candidates(rows, dated, index)



class _IndependentCandidateGraph(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    """Fresh private repository graph; only named toy pins differ before birth.

    No sealed module, producer or minted inventory is patched. The old variant
    changes only _identity_index before execution, checked against its exact
    C7 AST. Hash instrumentation is installed before any candidate registration.
    """
    def __init__(self, prefix, pins, *, old):
        self.prefix, self.pins, self.old = prefix, pins, old
        self.candidate, self.targets, self.calls = None, {}, Counter()
    def find_spec(self, fullname, path=None, target=None):
        if fullname == self.prefix:
            return importlib.machinery.ModuleSpec(fullname, self, is_package=True)
        if not fullname.startswith(self.prefix + "."): return None
        name = fullname[len(self.prefix) + 1:]
        assert name.split(".")[0] in {"data", "research"}
        base = SOURCE.parents[2] / name.replace(".", "/")
        package = base.is_dir(); source = base / "__init__.py" if package else base.with_suffix(".py")
        assert source.is_file(), "Every private repository dependency has original public bytes"
        spec = importlib.machinery.ModuleSpec(fullname, self, origin=str(source), is_package=package)
        spec.loader_state = source
        return spec
    def create_module(self, spec): return None
    def exec_module(self, module):
        if module.__name__ == self.prefix: return
        source = module.__spec__.loader_state; body = source.read_text()
        if source == SOURCE and self.old:
            new = "        dates.append(at); qualification_sha256 = hash_bytes(raw)\n        snapshots.append((qualified, raw, qualification_sha256))"
            old = "        dates.append(at); snapshots.append((qualified, raw, hash_bytes(raw)))"
            assert body.count(new) == body.count('"source_qualification_sha256": qualification_sha256') == 1
            body = body.replace(new, old).replace('"source_qualification_sha256": qualification_sha256',
                '"source_qualification_sha256": hash_bytes(raw)')
            function = next(n for n in ast.parse(body).body if isinstance(n, ast.FunctionDef) and n.name == "_identity_index")
            assert hash_bytes(ast.dump(function, include_attributes=False).encode()) == "7a38fae6a65818a966522c38eacf3e12200bc6a86a153518e525212c4e41654f"
        tree = ast.parse(body)
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.level == 0 and node.module.split(".")[0] in {"data", "research"}:
                node.module = self.prefix + "." + node.module
            elif isinstance(node, ast.Import):
                for item in node.names:
                    if item.name.split(".")[0] in {"data", "research"}:
                        assert item.asname is not None
                        item.name = self.prefix + "." + item.name
            if isinstance(node, ast.Assign):
                names = {item.id for item in node.targets if isinstance(item, ast.Name)}
                if source.name == "firstrate_short_interest_rows.py" and "PINS" in names:
                    node.value = ast.parse(repr(self.pins), mode="eval").body
                elif source.name == "firstrate_short_interest_inspection.py" and "_PINS" in names:
                    node.value = ast.parse(repr({role: (size, sha) for role, size, sha in self.pins}), mode="eval").body
        exec(compile(ast.fix_missing_locations(tree), str(source), "exec"), module.__dict__)
        if module.__name__ == self.prefix + ".data.hashing":
            original = module.hash_bytes
            def spy(raw):
                target = self.targets.get(id(raw)); frame = sys._getframe(1)
                if target is not None and raw is target[0] and self.candidate is not None and frame.f_globals is self.candidate.__dict__:
                    self.calls[target[1], frame.f_code.co_name] += 1
                return original(raw)
            module.hash_bytes = spy  # BEFORE dependent modules or their registrations exist.
    def load(self, suffix):
        return importlib.import_module(self.prefix + "." + suffix)
    def __enter__(self):
        sys.meta_path.insert(0, self)
        return self
    def __exit__(self, *args):
        sys.meta_path.remove(self)
        for name in tuple(sys.modules):
            if name == self.prefix or name.startswith(self.prefix + "."): sys.modules.pop(name)


def _performance_inputs(n):
    """Deterministic fictional wire bytes, reused only as immutable inputs."""
    from test_short_interest_sharadar_securities_master import archive_bytes, csv_bytes
    dates = ("2023-02-28", "2023-03-15")
    labels = tuple("S" + str(i).zfill(3) for i in range(n))
    native_rows, master_rows = [], []
    for i, label in enumerate(labels):
        composite, share_class = "BBG" + str(i + 1).zfill(9), "BBG" + str(i + 10001).zfill(9)
        native_rows.append(row(ticker=label, composite_figi=composite, share_class_figi=share_class, cik=str(i + 1).zfill(10)))
        entry = ticker(label, str(i + 1)); entry["figi"] = composite; master_rows.append(entry)
    native_rows[1]["currency_name"] = "USD"
    native_rows[2]["primary_exchange"] = "OTCM"
    native_rows[3]["share_class_figi"] = None
    native_rows[-1] = dict(native_rows[0])  # Preserve all identifiable duplicate peers.
    full_members, year_members = [], []
    for i, label in enumerate(labels):
        full = "".join(at + ",12,4,3\n" for at in dates)
        if i == 2: full += dates[0] + ",broken,4,3\n"
        if i == 3: full += "BAD,9,3,3\n"
        full_members.append((label + "_short_interest.csv", HEADER + full))
        year_members.append((label + "_short_interest.csv", HEADER + dates[0] + (",13,4,3\n" if i == 4 else ",12,4,3\n")))
    full, year = archive(members=full_members), archive(members=year_members)
    readme = b"FABRICATED READ ME ONLY\n"
    manifest = canonical_json({"fundamentals/Short_Interest/" + name: {"ok": True, "bytes": len(raw),
        "md5": hashlib.md5(raw).hexdigest()} for name, raw in (("Full_Dataset", full),
        ("2026_data_only", year), ("Read_Me_Documentation", readme))}).encode()
    blobs = full, year, manifest, readme
    pins = tuple((role, len(raw), hash_bytes(raw)) for role, raw in zip(("full", "year", "manifest", "readme"), blobs))
    master = archive_bytes("tickers", csv_bytes("tickers", master_rows))
    return dates, native_rows, blobs, pins, master


def _run_performance_graph(graph, inputs):
    dates, entries, blobs, unused_pins, master_raw = inputs
    q = graph.load("research.short_interest_etf.firstrate_native_candidates"); graph.candidate = q
    original = q.identity.master.CapturedSharadarMasterArchive("tickers", master_raw,
        q.identity.master.request_sha256("download-tickers"))
    native_index = q.identity.build_composite_native_index(original)
    qualified = []
    for at in dates:
        captures = tuple(q.identity.CapturedDatedIdentityPage(at, active, 1,
            q.identity.ENDPOINT + "?" + urlencode(q.identity.request_descriptor(at, active)["params"]),
            canonical_json({"status": "OK", "results": entries if active else []}).encode(),
            NOW, NOW, 200, "application/json") for active in (True, False))
        qualified.append(q.identity.qualify_dated_identity(captures, native_index,
            query_date=at, started_at=NOW, retrieved_at=NOW))
    qualified = tuple(qualified)
    graph.targets = {id(value.to_bytes()): (value.to_bytes(), at) for value, at in zip(qualified, dates)}
    source = q.rows.build_registered_row_inventory(*blobs)  # Fresh original per independent graph.
    candidate = q.bind_first_rate_native_candidates(source, qualified, native_index)
    construction = dict(graph.calls)
    emitted = tuple(candidate.iter_private_candidates())
    return {"candidate_bytes": emitted, "candidate_summary_bytes": canonical_json(candidate.private_summary()).encode(),
        "source_summary_bytes": canonical_json(source.private_summary()).encode(),
        "candidate_sha256": candidate.sha256, "source_sha256": source.sha256,
        "identity_projection": tuple(candidate._anchor[4][0].items()),
        "input_pins": (candidate._anchor[6], tuple((raw, sha) for unused, raw, sha in candidate._anchor[5][0])),
        "policy_bytes": canonical_json(q.candidate_policy()).encode(), "construction_calls": construction,
        "all_calls": dict(graph.calls), "classes": (type(source), type(qualified[0]), type(native_index))}


@pytest.mark.parametrize("n", [8, 16])
def test_immutable_qualification_digest_is_once_per_date_without_any_output_or_check_change(n):
    inputs = _performance_inputs(n); pins = inputs[3]
    with _IndependentCandidateGraph("_old_candidate_digest_" + str(n), pins, old=True) as before:
        old = _run_performance_graph(before, inputs)
    with _IndependentCandidateGraph("_new_candidate_digest_" + str(n), pins, old=False) as after:
        new = _run_performance_graph(after, inputs)
    for key in ("candidate_bytes", "candidate_summary_bytes", "source_summary_bytes", "candidate_sha256",
            "source_sha256", "identity_projection", "input_pins", "policy_bytes"):
        assert old[key] == new[key], key  # Includes EVERY origin, disposition, quarantine and conservation chain.
    assert all(a is not b for a, b in zip(old["classes"], new["classes"]))
    for at in inputs[0]:
        assert old["construction_calls"][at, "_identity_index"] == n + 1
        assert new["construction_calls"][at, "_identity_index"] == 1
        assert old["all_calls"][at, "_check_inputs"] == new["all_calls"][at, "_check_inputs"] == 1
    payloads = [json.loads(raw) for raw in new["candidate_bytes"]]
    assert any(value["disposition"] == "candidate_refused" for value in payloads)
    assert any(value["disposition"] == "exact_label_date_candidate_missing_count" for value in payloads)
    assert any(value["first_rate_row"]["quarantine_reasons"] for value in payloads)
