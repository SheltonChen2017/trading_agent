"""Fabricated source-format archives only; no actual USB, rows or rights."""
import ast
import copy
from datetime import date, timedelta
from fractions import Fraction
import gc
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import socket
import sys
import zipfile

import pytest

from data.hashing import canonical_json, hash_bytes, hash_payload
import research.short_interest_etf.firstrate_short_interest_inspection as inspection


SOURCE = Path(__file__).resolve().parents[1] / "research/short_interest_etf/firstrate_short_interest_rows.py"
HEADER = ",".join(inspection.HEADER) + "\n"
YEAR = "2026-01-30,12,4,3\n"
FULL = "2025-12-31,9,3,3\n" + YEAR
_NEXT = 0


def archive(rows=YEAR, *, members=None):
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w") as zipped:
        for name, body in members or (("FABRICATED_short_interest.csv", HEADER + rows),):
            info = zipfile.ZipInfo(name, date_time=(2020, 1, 1, 0, 0, 0))
            info.create_system = 3; info.compress_type = zipfile.ZIP_STORED; info.external_attr = 0o600 << 16
            zipped.writestr(info, body)
    return output.getvalue()


def prepared(monkeypatch, *, full=None, year=None):
    """Explicit toy pin substitution in a RAM-only model; production pins stay fixed."""
    global _NEXT
    full = archive(FULL) if full is None else full; year = archive(YEAR) if year is None else year
    readme = b"FABRICATED LOCAL DOCUMENTATION\n"
    manifest = canonical_json({"fundamentals/Short_Interest/" + name: {"ok": True,
        "bytes": len(raw), "md5": hashlib.md5(raw).hexdigest()} for name, raw in
        (("Full_Dataset", full), ("2026_data_only", year), ("Read_Me_Documentation", readme))}).encode()
    blobs = full, year, manifest, readme
    pins = tuple((role, len(raw), hash_bytes(raw)) for role, raw in zip(("full", "year", "manifest", "readme"), blobs))
    monkeypatch.setattr(inspection, "_PINS", {role: (size, sha) for role, size, sha in pins})
    source = SOURCE.read_text(); tree = ast.parse(source)
    assignment = next(node for node in tree.body if isinstance(node, ast.Assign)
        and any(isinstance(target, ast.Name) and target.id == "PINS" for target in node.targets))
    lines = source.splitlines(True); lines[assignment.lineno-1:assignment.end_lineno] = ["PINS = " + repr(pins) + "\n"]
    _NEXT += 1; name = "_fabricated_firstrate_rows_" + str(_NEXT)
    spec = importlib.util.spec_from_file_location(name, SOURCE); module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, name, module)
    exec(compile("".join(lines), str(SOURCE), "exec"), module.__dict__)
    return module, blobs


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def denied(*args, **kwargs): pytest.fail("network outside fabricated row model")
    monkeypatch.setattr(socket, "socket", denied); monkeypatch.setattr(socket, "getaddrinfo", denied)


def test_registered_production_pins_and_local_only_policy_remain_explicit():
    spec = importlib.util.spec_from_file_location("_production_rows_policy", SOURCE)
    q = importlib.util.module_from_spec(spec); sys.modules[spec.name] = q
    try: spec.loader.exec_module(q)
    finally: sys.modules.pop(spec.name, None)
    p = q.row_inventory_policy()
    assert p["registered_pins"]["full"]["bytes"] == 34319601
    assert p["license_document_required_for_this_local_stage"] is False
    assert p["authorization_basis"] == "SI-AUTH-20261107-01_owner_directed_local_only"
    assert p["authority"]["vendor_terms_verified"] is p["authority"]["qc_authorized"] is False
    assert all(v is False if type(v) is bool else type(v) is int and v == 0
        for k, v in p["authority"].items() if k not in ("row_inventory_only", "owner_local_only"))
    p["authority"]["source_admitted"] = True
    assert q.row_inventory_policy()["authority"]["source_admitted"] is False


def test_exact_lexical_origins_fractions_and_year_comparison_never_double_count(monkeypatch):
    q, blobs = prepared(monkeypatch, full=archive("2026-01-30,12,0.50,2.500\n"), year=archive("2026-01-30,12,0.50,2.500\n"))
    value = q.build_registered_row_inventory(*blobs); rows = list(value.iter_private_rows())
    assert len(rows) == 2
    for role, row in zip(("full", "year"), rows):
        p = row.private_payload(); archive_sha = hash_bytes(blobs[0 if role == "full" else 1])
        tokens = ["2026-01-30", "12", "0.50", "2.500"]
        assert row.exact_values == (Fraction(12), Fraction(1, 2), Fraction(5, 2))
        assert p["origin"]["token_sha256"] == hash_payload(tokens)
        assert p["origin"]["original_row_sha256"] == hash_payload([archive_sha, "FABRICATED_short_interest.csv", 0, hash_payload(tokens)])
        assert p["lexical_cells"] == tokens and p["origin"]["row_ordinal"] == 0
        assert p["historical_available_at"] is None and p["source_admitted"] is False
        assert p["contribution_role"] == ("primary_full" if role == "full" else "comparison_year_only")
        assert "FABRICATED" not in repr(row) and "0.50" not in repr(row)
    s = value.private_summary()
    assert s["all_lexical_rows_visited"] == 2 and s["role_summaries"]["full"]["rows"] == 1
    assert s["year_rows_add_to_population"] is False and s["primary_population_role"] == "full"
    assert value.sha256 == hash_bytes(canonical_json(s).encode())
    s["authority"]["source_admitted"] = True
    assert value.private_summary()["authority"]["source_admitted"] is False
    assert "FABRICATED" not in repr(value)


def test_invalid_identifiable_duplicate_quarantines_every_peer_before_yield(monkeypatch):
    rows = YEAR + "2026-01-30,BROKEN,4,3,EXTRA\n"
    q, blobs = prepared(monkeypatch, full=archive(rows), year=archive(rows))
    value = q.build_registered_row_inventory(*blobs)
    materialized = [row.private_payload() for row in value.iter_private_rows()]
    assert all("duplicate_settlement_all_peers" in row["quarantine_reasons"] for row in materialized)
    assert materialized[1]["lexical_cells"][1] == "BROKEN"
    assert set(materialized[1]["quarantine_reasons"]) == {"duplicate_settlement_all_peers", "row_width", "short_interest_numeric"}
    assert value.private_summary()["role_summaries"]["full"]["quarantined_rows"] == 2


def test_date_stripping_is_only_for_refusal_not_positive_repair(monkeypatch):
    full = YEAR + " 2026-01-30 ,12,4,3\n"
    q, blobs = prepared(monkeypatch, full=archive(full), year=archive(YEAR))
    rows = [row.private_payload() for row in q.build_registered_row_inventory(*blobs).iter_private_rows()]
    assert rows[1]["settlement_date_candidate"] is None
    assert rows[1]["lexical_cells"][0] == " 2026-01-30 "
    assert all("duplicate_settlement_all_peers" in row["quarantine_reasons"] for row in rows[:2])
    assert "settlement_date" in rows[1]["quarantine_reasons"]


@pytest.mark.parametrize("si,volume,dtc,reason", [("1.5", "3", "0.5", "short_interest_nonintegral"),
    ("NaN", "3", "1", "short_interest_numeric"), ("1", "Infinity", "1", "avg_daily_share_volume_numeric"),
    ("1", "3", "1e100", "days_to_cover_numeric")])
def test_numeric_refusals_preserve_original_tokens(monkeypatch, si, volume, dtc, reason):
    rows = f"2026-01-30,{si},{volume},{dtc}\n"; q, blobs = prepared(monkeypatch, full=archive(rows), year=archive(rows))
    value = q.build_registered_row_inventory(*blobs); records = list(value.iter_private_rows())
    assert all(reason in row.private_payload()["quarantine_reasons"] for row in records)
    assert records[0].private_payload()["lexical_cells"][1:] == [si, volume, dtc]
    assert value.private_summary()["authority"]["source_admitted"] is False


def test_reported_DTC_is_not_recomputed_even_at_zero_volume(monkeypatch):
    rows = "2026-01-30,12,0,77.25\n"; q, blobs = prepared(monkeypatch, full=archive(rows), year=archive(rows))
    value = q.build_registered_row_inventory(*blobs); items = list(value.iter_private_rows())
    assert items[0].exact_values == (Fraction(12), Fraction(0), Fraction(309, 4))
    assert items[0].private_payload()["quarantine_reasons"] == []


def test_constructor_copy_and_reflected_inventory_capsule_cannot_mint(monkeypatch):
    q, blobs = prepared(monkeypatch); value = q.build_registered_row_inventory(*blobs)
    with pytest.raises(q.FirstRateRowsRefusal, match="factory"): q.FirstRateRowInventory()
    with pytest.raises(q.FirstRateRowsRefusal, match="factory"): q.FirstRatePrivateRow()
    for foreign in (copy.copy(value), object.__new__(q.FirstRateRowInventory)):
        object.__setattr__(foreign, "_anchor", value._anchor); object.__setattr__(foreign, "_identity", value._identity)
        with pytest.raises(q.FirstRateRowsRefusal, match="factory"): foreign.iter_private_rows()
    assert len(list(value.iter_private_rows())) == 3


def test_private_row_copy_and_detached_payload_cannot_change_the_original(monkeypatch):
    q, blobs = prepared(monkeypatch); value = q.build_registered_row_inventory(*blobs); it = value.iter_private_rows(); row = next(it)
    payload = row.private_payload(); payload["lexical_cells"][1] = "999"
    assert row.private_payload()["lexical_cells"][1] == "9"
    with pytest.raises(q.FirstRateRowsRefusal, match="changed"): copy.copy(row).private_payload()
    list(it); assert value.private_summary()["all_lexical_rows_visited"] == 3


@pytest.mark.parametrize("phase", ["before_start", "partial", "after_close"])
def test_partial_or_closed_iterator_never_mints_summary_and_failure_is_permanent(monkeypatch, phase):
    q, blobs = prepared(monkeypatch); value = q.build_registered_row_inventory(*blobs)
    if phase != "before_start":
        it = value.iter_private_rows(); next(it)
        if phase == "after_close": it.close()
    with pytest.raises(q.FirstRateRowsRefusal): value.private_summary()
    q._INVENTORIES[id(value)][2]["failed"] = False  # The independent latch still dominates this reflected flag.
    with pytest.raises(q.FirstRateRowsRefusal, match="latched"): value.iter_private_rows()


def test_second_iterator_refuses_and_permanently_invalidates_inventory(monkeypatch):
    q, blobs = prepared(monkeypatch); value = q.build_registered_row_inventory(*blobs); it = value.iter_private_rows(); next(it)
    with pytest.raises(q.FirstRateRowsRefusal, match="started"): value.iter_private_rows()
    with pytest.raises(q.FirstRateRowsRefusal, match="latched"): next(it)


def test_swallowed_helper_change_never_revives_after_restore(monkeypatch):
    q, blobs = prepared(monkeypatch); value = q.build_registered_row_inventory(*blobs); it = value.iter_private_rows(); next(it)
    old = inspection._number
    monkeypatch.setattr(inspection, "_number", lambda unused: Fraction(999))
    with pytest.raises(q.FirstRateRowsRefusal, match="changed"): next(it)
    monkeypatch.setattr(inspection, "_number", old)
    with pytest.raises(q.FirstRateRowsRefusal, match="latched"): value.private_summary()


@pytest.mark.parametrize("seam", ["require", "registered"])
def test_original_namespace_validator_cannot_be_disabled_to_flip_authority(monkeypatch, seam):
    q, blobs = prepared(monkeypatch); value = q.build_registered_row_inventory(*blobs)
    monkeypatch.setattr(q, "_" + seam, lambda *args: None)
    monkeypatch.setattr(q, "authority", lambda: {"source_admitted": True, "qc_authorized": True})
    with pytest.raises(q.FirstRateRowsRefusal, match="changed"):
        list(value.iter_private_rows()); value.private_summary()


def test_original_numeric_dependency_binding_cannot_change_exact_values(monkeypatch):
    q, blobs = prepared(monkeypatch); value = q.build_registered_row_inventory(*blobs)
    original = inspection.Fraction
    monkeypatch.setattr(inspection, "Fraction", lambda value: original(value) + 1)
    with pytest.raises(q.FirstRateRowsRefusal, match="changed"): list(value.iter_private_rows())


def test_foreign_caller_cannot_mint_a_row_from_a_reflected_anchor(monkeypatch):
    q, blobs = prepared(monkeypatch); value = q.build_registered_row_inventory(*blobs); it = value.iter_private_rows(); row = next(it)
    with pytest.raises(q.FirstRateRowsRefusal, match="factory"): q._row(row._anchor)
    it.close()


def test_mutable_frame_flags_are_not_actual_iterator_exhaustion(monkeypatch):
    q, blobs = prepared(monkeypatch); value = q.build_registered_row_inventory(*blobs); it = value.iter_private_rows(); next(it)
    state = q._INVENTORIES[id(value)][2]; frame = it.gi_frame; raw = canonical_json({"FORGED": True}).encode()
    witness = state, frame, raw
    frame.f_locals["completed"] = True; frame.f_locals["witness"] = witness
    state["completion"] = witness; state["summary_sha256"] = hash_bytes(raw)
    with pytest.raises(q.FirstRateRowsRefusal): value.private_summary()
    it.close()


def test_original_policy_or_helper_code_change_refuses_after_restore(monkeypatch):
    q, blobs = prepared(monkeypatch); value = q.build_registered_row_inventory(*blobs)
    old = q.row_inventory_policy.__code__
    try:
        q.row_inventory_policy.__code__ = (lambda: {}).__code__
        with pytest.raises(q.FirstRateRowsRefusal, match="changed"): value.iter_private_rows()
    finally: q.row_inventory_policy.__code__ = old
    with pytest.raises(q.FirstRateRowsRefusal, match="latched"): value.private_summary()


def test_late_member_CRC_refusal_precedes_any_row_inventory(monkeypatch):
    good = archive(members=(("FIRST_short_interest.csv", HEADER+YEAR), ("LAST_short_interest.csv", HEADER+YEAR)))
    entries, unused = inspection._members(good); bad = bytearray(good); bad[entries[-1][1]+1] ^= 1
    q, blobs = prepared(monkeypatch, full=bytes(bad))
    with pytest.raises(q.FirstRateRowsRefusal, match="ZIP"): q.build_registered_row_inventory(*blobs)
    assert q._INVENTORIES == {}


def test_pair_disagreement_is_conserved_privately_without_year_population_or_authority(monkeypatch):
    q, blobs = prepared(monkeypatch, year=archive("2026-01-30,99,4,3\n"))
    value = q.build_registered_row_inventory(*blobs)
    rows = [row.private_payload() for row in value.iter_private_rows()]; summary = value.private_summary()
    assert summary["pair_consistency"] == {"paired_member_mismatches": 1,
        "year_is_exact_full_2026_token_multiset_subset": False}
    assert len(rows) == 3 and rows[-1]["lexical_cells"][1] == "99"
    assert summary["role_summaries"]["full"]["rows"] == 2 and summary["role_summaries"]["year"]["rows"] == 1
    assert summary["primary_population_role"] == "full" and summary["year_rows_add_to_population"] is False
    assert summary["authority"]["source_admitted"] is summary["authority"]["qc_authorized"] is False


@pytest.mark.parametrize("field", ["authority", "rows"])
def test_public_completion_mirror_and_dead_frame_rewrite_cannot_replace_issued_bytes(monkeypatch, field):
    q, blobs = prepared(monkeypatch); value = q.build_registered_row_inventory(*blobs); list(value.iter_private_rows())
    original = q._COMPLETIONS[id(value)]; state = q._INVENTORIES[id(value)][2]; payload = value.private_summary()
    if field == "authority": payload["authority"]["source_admitted"] = True
    else: payload["all_lexical_rows_visited"] += 1
    raw = canonical_json(payload).encode(); forged = value, state, raw, original[3], object()
    q._COMPLETIONS[id(value)] = state["completion"] = forged; state["summary_sha256"] = hash_bytes(raw)
    original[3].f_locals["issued"] = forged
    with pytest.raises(q.FirstRateRowsRefusal): value.private_summary()


def test_every_fixed_blob_hash_is_checked_before_factory(monkeypatch):
    q, blobs = prepared(monkeypatch)
    for position in range(4):
        altered = list(blobs); altered[position] = altered[position][:-1] + bytes([altered[position][-1] ^ 1])
        with pytest.raises(q.FirstRateRowsRefusal, match="pins"): q.build_registered_row_inventory(*altered)
    assert not q._INVENTORIES


def test_weak_row_registry_does_not_materialize_or_retain_all_archive_rows(monkeypatch):
    start = date(2026, 1, 1); rows = "".join(f"{start+timedelta(days=i)},12,4,3\n" for i in range(100))
    q, blobs = prepared(monkeypatch, full=archive(rows), year=archive(rows)); value = q.build_registered_row_inventory(*blobs)
    for row in value.iter_private_rows():
        assert len(q._ROWS) <= 2
    gc.collect(); assert len(q._ROWS) <= 1
    assert value.private_summary()["all_lexical_rows_visited"] == 200


def test_actual_input_always_refuses_even_after_complete_rows(monkeypatch):
    q, blobs = prepared(monkeypatch); value = q.build_registered_row_inventory(*blobs); list(value.iter_private_rows())
    assert value.private_summary()["authority"]["actual_input_execution_admitted"] is False
    with pytest.raises(q.FirstRateRowsRefusal, match="input"): value.require_actual_input()
    with pytest.raises(q.FirstRateRowsRefusal, match="latched"): value.private_summary()


def test_failure_projection_never_formats_uncontrolled_exception(monkeypatch):
    q, unused = prepared(monkeypatch)
    class PrivateError(Exception):
        def __str__(self): raise AssertionError("must not format")
    assert q.failure_summary(PrivateError("SECRET")) == {"code": "unknown", "source_authority": False}
    assert q.failure_summary(q.FirstRateRowsRefusal("REFUSED: SECRET"))["code"] == "unknown"
    assert q.failure_summary(q.FirstRateRowsRefusal("REFUSED: pins"))["code"] == "pins"
