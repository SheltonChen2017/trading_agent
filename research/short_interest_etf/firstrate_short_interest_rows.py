"""Private streaming rows from the four registered supplied archive blobs.

This distinct source-format stage does not admit a source, native identity,
denominator, availability clock or execution input. Original file custody
belongs to the enclosing driver. Rows and summaries must remain private.
"""
from __future__ import annotations

from collections import Counter
import csv
from dataclasses import dataclass
from fractions import Fraction
import io
import json
import sys
from types import FrameType, GeneratorType
import weakref

from data.hashing import canonical_json, hash_bytes, hash_payload
import research.short_interest_etf.firstrate_short_interest_inspection as inspection


SCHEMA = "si-firstrate-private-row-inventory-v1"
PINS = (
    ("full", 34319601, "08f019c20384bde811b10d1674dc5067cfded4e4c0097fc8c383649c528429c8"),
    ("year", 9660009, "3a8a07dec5c91f4e54cda396d9b1483895769d6ecac1a8d1a15a64e873fa191a"),
    ("manifest", 327907, "c681af584244d38e3f9dea2ff765cc2c991cb383107a3e542115a4338ee4cdf8"),
    ("readme", 1051, "bbcddf477ba3ffacb4b0116e9d3f6c2c2a864576ae748abc8daa825602a16ecf"),
)
_CODES = frozenset("arguments pins pair ZIP CSV bounds factory changed latched started incomplete closed input unknown".split())
_INVENTORIES, _ROWS, _COMPLETIONS, _FAILED, _STARTED = {}, {}, {}, set(), set()


class FirstRateRowsRefusal(ValueError):
    """Controlled reasons contain no source names, values or exception text."""


def _require(value, code):
    if not value:
        raise FirstRateRowsRefusal("REFUSED: " + code)


def authority():
    return {"row_inventory_only": True, "owner_local_only": True,
        "vendor_terms_verified": False, "upstream_authentication_verified": False,
        "source_admitted": False, "custody_qualified": False,
        "point_in_time_data": False, "historical_availability_verified": False,
        "native_identity_admitted": False, "share_class_admitted": False,
        "denominator_admitted": False, "actual_input_execution_admitted": False,
        "ready_for_backtesting": False, "outcome_access_authorized": False,
        "qc_authorized": False, "trading_authority": False,
        "new_source_requests": 0, "credential_reads": 0, "new_claims": 0,
        "new_STARTs": 0, "new_charged_bytes": 0, "outcome_looks": 0,
        "allocated_alpha": 0, "qc_attempts": 0}


def row_inventory_policy():
    return {"schema": SCHEMA + "-policy", "authorization_basis": "SI-AUTH-20261107-01_owner_directed_local_only",
        "decision": "SI-DEC-20261107-01", "license_document_required_for_this_local_stage": False,
        "registered_pins": {role: {"bytes": size, "sha256": sha} for role, size, sha in PINS},
        "original_inspection_policy_sha256": hash_payload(inspection.inspection_policy()),
        "row_order": "full_then_year_original_member_then_zero_based_CSV_row",
        "population": "full_primary_year_comparison_only_never_double_count",
        "pair_rule": "retain_match_or_discordance_privately_not_a_source_admission_gate",
        "memory": "original_immutable_blobs_plus_one_bounded_CSV_member_not_all_archive_rows",
        "origin": "archive_member_bytes_ordinal_exact_lexical_tokens_and_original_token_hash",
        "duplicates": "all_identifiable_same_member_date_peers_including_malformed_quarantined",
        "numeric": "unchanged_exact_Decimal_Fraction_rules_SI_integral_no_rounding",
        "DTC": "independently_reported_no_recalculation_or_ratio_claim",
        "temporal": "settlement_is_not_availability_revision_or_publication",
        "completion": "original_single_iterator_exhaustion_not_caller_flag_no_custody_claim",
        "authority": authority()}


def _rational(value):
    return None if value is None else {"numerator": value.numerator, "denominator": value.denominator}


def _latch(value):
    _FAILED.add(id(value))


@dataclass(frozen=True, slots=True, init=False, weakref_slot=True, eq=False, repr=False)
class FirstRatePrivateRow:
    _anchor: tuple
    _identity: tuple

    def __init__(self):
        raise FirstRateRowsRefusal("REFUSED: factory")

    def __repr__(self):
        return "<FirstRatePrivateRow private; no source authority>"

    def private_payload(self):
        _registered()
        entry = _ROWS.get(id(self))
        _require(id(self) not in _FAILED and type(self) is FirstRatePrivateRow and type(entry) is tuple and entry[0]() is self
            and entry[1] is self._anchor and self._identity is self._anchor, "changed")
        role, archive_sha, member_ordinal, name, member_sha, ordinal, tokens, values, reasons = self._anchor
        return {"schema": SCHEMA + "-row", "archive_role": role,
            "contribution_role": "primary_full" if role == "full" else "comparison_year_only",
            "origin": {"archive_sha256": archive_sha, "member_ordinal": member_ordinal,
                "member_name_sha256": hash_bytes(name.encode()), "member_bytes_sha256": member_sha,
                "row_ordinal": ordinal, "token_sha256": hash_payload(list(tokens)),
                "original_row_sha256": hash_payload([archive_sha, name, ordinal, hash_payload(list(tokens))])},
            "filename_token": name.removesuffix("_short_interest.csv"), "lexical_cells": list(tokens),
            "settlement_date_candidate": tokens[0] if tokens and inspection._date(tokens[0]) else None,
            "short_interest_candidate": _rational(values[0]),
            "average_daily_share_volume_candidate": _rational(values[1]),
            "independently_reported_DTC_candidate": _rational(values[2]),
            "quarantine_reasons": list(reasons), "historical_available_at": None,
            "source_admitted": False}

    def canonical_bytes(self):
        return canonical_json(self.private_payload()).encode()

    @property
    def exact_values(self):
        self.private_payload()
        return self._anchor[7]


def _row(anchor):
    frame = sys._getframe(1); owner = frame.f_locals.get("value"); state = _access(owner)
    iterator = state.get("iterator")
    _require(frame.f_code is _ITERATE_CODE and frame.f_globals is globals()
        and frame.f_locals.get("state") is state and frame.f_locals.get("row_anchor") is anchor
        and type(iterator) is GeneratorType and iterator.gi_running is True and iterator.gi_frame is frame,
        "factory")
    value = object.__new__(FirstRatePrivateRow)
    object.__setattr__(value, "_anchor", anchor); object.__setattr__(value, "_identity", anchor)
    number = id(value)
    def gone(unused):
        _ROWS.pop(number, None)
    _ROWS[number] = weakref.ref(value, gone), anchor, owner
    return value


def _member_rows(content):
    """Hold one member until every same-date peer has its final disposition."""
    _require(len(content) <= inspection.MAXIMUM_MEMBER_BYTES, "bounds")
    try:
        rows = csv.reader(io.StringIO(content.decode("utf-8"), newline=""), strict=True)
        _require(tuple(next(rows, ())) == inspection.HEADER, "CSV")
        records, peers = [], {}
        for ordinal, cells in enumerate(rows):
            _require(ordinal < inspection.MAXIMUM_ROWS, "bounds")
            tokens = tuple(cells); reasons = set()
            if len(tokens) != len(inspection.HEADER): reasons.add("row_width")
            if any(len(value) > inspection.MAXIMUM_FIELD_CHARS for value in tokens): reasons.add("field_length")
            if not tokens or not inspection._date(tokens[0]): reasons.add("settlement_date")
            if tokens and inspection._date(tokens[0].strip()):
                peers.setdefault(tokens[0].strip(), []).append(ordinal)
            values = tuple(inspection._number(tokens[i]) if len(tokens) > i else None for i in (1, 2, 3))
            for field, value in zip(inspection.HEADER[1:], values):
                if value is None: reasons.add(field + "_numeric")
            if values[0] is not None and values[0].denominator != 1: reasons.add("short_interest_nonintegral")
            records.append((tokens, values, reasons))
        for group in peers.values():
            if len(group) > 1:
                for ordinal in group: records[ordinal][2].add("duplicate_settlement_all_peers")
        return tuple((tokens, values, tuple(sorted(reasons))) for tokens, values, reasons in records)
    except (UnicodeError, csv.Error):
        raise FirstRateRowsRefusal("REFUSED: CSV") from None


@dataclass(frozen=True, slots=True, init=False, eq=False, repr=False)
class FirstRateRowInventory:
    _anchor: tuple
    _identity: tuple

    def __init__(self):
        raise FirstRateRowsRefusal("REFUSED: factory")

    def __repr__(self):
        return "<FirstRateRowInventory private; no source authority>"

    def iter_private_rows(self):
        state = _access(self)
        try:
            _require(id(self) not in _STARTED and not state["started"], "started")
            state["started"] = True; _STARTED.add(id(self))
            iterator = _iterate(self, state); state["iterator"] = iterator
            return iterator
        except BaseException:
            state["failed"] = True; _latch(self)
            raise

    def private_summary(self):
        state = _access(self)
        try:
            witness = _completion_for(self); iterator = state.get("iterator")
            _require(type(iterator) is GeneratorType and iterator.gi_frame is None and iterator.gi_running is False
                and type(witness) is tuple and len(witness) == 5 and witness[0] is self and witness[1] is state
                and _COMPLETIONS.get(id(self)) is witness and state.get("completion") is witness
                and type(witness[3]) is FrameType
                and witness[3].f_code is _COMPLETE_CODE and witness[3].f_globals is globals()
                and witness[3].f_locals.get("value") is self and witness[3].f_locals.get("state") is state
                and witness[3].f_locals.get("issued") is witness, "incomplete")
            _require(type(witness[2]) is bytes and hash_bytes(witness[2]) == state["summary_sha256"], "changed")
            payload = json.loads(witness[2])
            _require(canonical_json(payload["authority"]).encode() == _AUTHORITY_BYTES, "changed")
            return payload
        except BaseException:
            state["failed"] = True; _latch(self)
            raise

    @property
    def sha256(self):
        return hash_bytes(canonical_json(self.private_summary()).encode())

    def require_actual_input(self):
        state = _access(self); state["failed"] = True; _latch(self)
        raise FirstRateRowsRefusal("REFUSED: input")


def _access(value):
    entry = _INVENTORIES.get(id(value)); state = entry[2] if type(entry) is tuple and len(entry) == 3 else None
    try:
        _require(type(value) is FirstRateRowInventory and type(entry) is tuple and entry[0] is value
            and entry[1] is value._anchor and value._identity is value._anchor, "factory")
        _require(id(value) not in _FAILED and not state["failed"], "latched"); _registered()
        frame = value._anchor[3]
        _require(frame.f_code is _BUILD_CODE and frame.f_globals is globals()
            and frame.f_locals.get("value") is value and frame.f_locals.get("anchor") is value._anchor,
            "factory")
        return state
    except BaseException:
        if state is not None: state["failed"] = True; _latch(value)
        raise


def _iterate(value, state):
    completed = False
    try:
        _access(value)
        iterator = state.get("iterator")
        _require(type(iterator) is GeneratorType and iterator.gi_running is True
            and iterator.gi_frame is sys._getframe(), "factory")
        blobs, report_raw, policy_sha, unused_frame, unused_token = value._anchor
        role_reports, global_rows = {}, 0
        for role in ("full", "year"):
            _access(value); raw = blobs[0 if role == "full" else 1]; archive_sha = hash_bytes(raw)
            members, unused_inflated = inspection._members(raw)
            count, clear, quarantine, empty = 0, 0, 0, 0
            chain = hash_payload([SCHEMA, role, archive_sha])
            reason_counts = Counter()
            for member_ordinal, entry in enumerate(members):
                _access(value)
                try: content = inspection._inflate(raw, entry)
                except inspection.FirstRateInspectionRefusal:
                    raise FirstRateRowsRefusal("REFUSED: ZIP") from None
                records = _member_rows(content); member_sha = hash_bytes(content)
                if not records: empty += 1
                for ordinal, (tokens, values, reasons) in enumerate(records):
                    _access(value); count += 1; global_rows += 1
                    _require(count <= inspection.MAXIMUM_ROWS, "bounds")
                    if reasons: quarantine += 1
                    else: clear += 1
                    reason_counts.update(reasons)
                    row_anchor = role, archive_sha, member_ordinal, entry[0], member_sha, ordinal, tokens, values, reasons
                    row = _row(row_anchor)
                    row_raw = row.canonical_bytes(); chain = hash_payload([chain, hash_bytes(row_raw)])
                    yield row
                    _access(value)
                del records, content
            original = json.loads(report_raw)[role]
            _require((count, clear, quarantine, empty, dict(sorted(reason_counts.items()))) == (
                original["rows"], original["structurally_clear_rows"], original["quarantined_rows"],
                original["empty_members"], original["row_reason_counts"]), "changed")
            role_reports[role] = {"archive_sha256": archive_sha, "member_count": len(members),
                "rows": count, "structurally_clear_rows": clear, "quarantined_rows": quarantine,
                "empty_members": empty, "row_reason_counts": dict(sorted(reason_counts.items())),
                "origin_disposition_sha256": chain,
                "contribution_role": "primary_full" if role == "full" else "comparison_year_only"}
        _access(value)
        payload = {"schema": SCHEMA, "policy_sha256": policy_sha, "inspection_sha256": hash_bytes(report_raw),
            "role_summaries": role_reports, "primary_population_role": "full", "year_rows_add_to_population": False,
            "pair_consistency": {key: json.loads(report_raw)[key] for key in
                ("paired_member_mismatches", "year_is_exact_full_2026_token_multiset_subset")},
            "all_lexical_rows_visited": global_rows, "source_custody_observed_by_this_pure_model": False,
            "authority": authority()}
        payload["row_inventory_sha256"] = hash_payload(payload)
        witness = _complete(value, state, payload)
        state["summary_sha256"] = hash_bytes(witness[2]); state["completion"] = witness
        completed = True
    except BaseException:
        state["failed"] = True; _latch(value)
        raise
    finally:
        if not completed: state["failed"] = True; _latch(value)


def _complete(value, state, payload):
    _registered(); original = _access(value); caller = sys._getframe(1); iterator = state.get("iterator")
    _require(original is state and type(iterator) is GeneratorType and iterator.gi_running is True
        and iterator.gi_frame is caller and caller.f_code is _ITERATE_CODE and caller.f_globals is globals()
        and caller.f_locals.get("value") is value and caller.f_locals.get("state") is state
        and caller.f_locals.get("payload") is payload and id(value) not in _COMPLETIONS, "factory")
    raw = canonical_json(payload).encode()
    issued = _store_completion(value, state, raw, sys._getframe())
    _COMPLETIONS[id(value)] = issued
    return issued


def build_registered_row_inventory(full, year, manifest, readme):
    """Verify the complete fixed pair before exposing any private row iterator."""
    _registered(); blobs = full, year, manifest, readme
    for (role, size, digest), raw in zip(PINS, blobs, strict=True):
        _require(type(raw) is bytes and len(raw) == size and hash_bytes(raw) == digest, "pins")
    try:
        inspected = inspection.inspect_registered_pair(*blobs)
        report = inspected.to_payload()
    except inspection.FirstRateInspectionRefusal:
        raise FirstRateRowsRefusal("REFUSED: ZIP") from None
    _require(type(report["paired_member_mismatches"]) is int and report["paired_member_mismatches"] >= 0
        and type(report["year_is_exact_full_2026_token_multiset_subset"]) is bool
        and report["year_is_exact_full_2026_token_multiset_subset"] is (report["paired_member_mismatches"] == 0), "pair")
    _registered(); report_raw = canonical_json(report).encode()
    value = object.__new__(FirstRateRowInventory)
    anchor = blobs, report_raw, hash_payload(row_inventory_policy()), sys._getframe(), object()
    object.__setattr__(value, "_anchor", anchor); object.__setattr__(value, "_identity", anchor)
    _INVENTORIES[id(value)] = value, anchor, {"started": False, "failed": False}
    return value


def _completion_registry():
    """Authoritative issuance is not a caller-writable diagnostic dictionary."""
    issued = {}; error_class = FirstRateRowsRefusal; getframe = sys._getframe
    def store(value, state, raw, frame):
        caller = getframe(1)
        if not (caller is frame and caller.f_code is _COMPLETE_CODE and caller.f_globals is globals()
                and caller.f_locals.get("value") is value and caller.f_locals.get("state") is state
                and caller.f_locals.get("raw") is raw and id(value) not in issued):
            raise error_class("REFUSED: factory")
        record = value, state, raw, frame, object()
        issued[id(value)] = record
        return record
    def lookup(value):
        record = issued.get(id(value))
        return record if type(record) is tuple and record[0] is value else None
    return store, lookup


def _registration_verifier(boundary_bodies):
    namespace = globals()
    names = ("SCHEMA", "PINS", "_CODES", "_INVENTORIES", "_ROWS", "_COMPLETIONS", "_FAILED", "_STARTED",
        "_BUILD_CODE", "_ITERATE_CODE", "_COMPLETE_CODE", "_AUTHORITY_BYTES", "FirstRateRowsRefusal", "authority", "row_inventory_policy",
        "_require", "_completion_registry", "_store_completion", "_completion_for", "_registration_verifier", "_install_boundaries", "_rational", "_latch", "_row", "_member_rows", "_access", "_iterate", "_complete", "build_registered_row_inventory",
        "FirstRateRowInventory", "FirstRatePrivateRow", "canonical_json", "hash_bytes", "hash_payload",
        "FrameType", "GeneratorType", "Fraction", "Counter", "inspection", "csv", "io", "json", "sys", "weakref")
    objects = tuple((name, namespace[name]) for name in names)
    functions = tuple((item, item.__code__) for unused, item in objects if callable(item) and hasattr(item, "__code__")) + boundary_bodies
    helper_objects = tuple((name, item) for name, item in inspection.__dict__.items() if not name.startswith("__")
        and (callable(item) or name.isupper()))
    helpers = tuple((item, item.__code__) for unused, item in helper_objects if hasattr(item, "__code__"))
    dependency_owners = ((inspection.csv, "reader"), (inspection.io, "StringIO"), (inspection.struct, "unpack"),
        (inspection.zlib, "decompressobj"), (inspection.zlib, "crc32"), (inspection.hashlib, "sha256"),
        (inspection.hashlib, "md5"), (inspection.json, "loads"), (inspection.json, "dumps"),
        (sys, "_getframe"), (weakref, "ref"), (inspection.Fraction, "__new__"),
        (inspection.Fraction, "numerator"), (inspection.Fraction, "denominator"),
        (Counter, "__init__"), (Counter, "update"))
    dependencies = tuple((owner, name, getattr(owner, name), getattr(getattr(owner, name), "__code__", None))
        for owner, name in dependency_owners)
    methods = tuple((cls, name, item, item.fget if isinstance(item, property) else item,
        (item.fget if isinstance(item, property) else item).__code__) for cls in (FirstRateRowInventory, FirstRatePrivateRow)
        for name, item in cls.__dict__.items() if isinstance(item, property) or hasattr(item, "__code__"))
    old_pins = canonical_json(inspection._PINS)
    error_class = FirstRateRowsRefusal
    def check():
        valid = (namespace.get("_registered") is check
            and all(namespace.get(name) is original for name, original in objects)
            and all(item.__code__ is code for item, code in functions)
            and all(getattr(inspection, name) is item for name, item in helper_objects)
            and all(item.__code__ is code for item, code in helpers)
            and all(getattr(owner, name) is item and getattr(item, "__code__", None) is code
                for owner, name, item, code in dependencies)
            and all(cls.__dict__.get(name) is item and function.__code__ is code
                for cls, name, item, function, code in methods)
            and canonical_json(inspection._PINS) == old_pins)
        if not valid: raise error_class("REFUSED: changed")
    return check


def _install_boundaries():
    """Public entry points retain the genuine validator and rejection class."""
    check = check_code = None
    bodies = []; failed, inventories, rows = _FAILED, _INVENTORIES, _ROWS
    error_class = FirstRateRowsRefusal
    def latch(value):
        entry = inventories.get(id(value))
        if type(entry) is tuple and entry[0] is value:
            entry[2]["failed"] = True; failed.add(id(value))
        row_entry = rows.get(id(value))
        if type(row_entry) is tuple and row_entry[0]() is value:
            failed.add(id(value)); owner = row_entry[2]; failed.add(id(owner))
            inventories[id(owner)][2]["failed"] = True
    def wrap(function, method):
        bodies.append((function, function.__code__))
        def boundary(*args, **kwargs):
            try:
                if check.__code__ is not check_code: raise error_class("REFUSED: changed")
                check()
                return function(*args, **kwargs)
            except BaseException:
                if method and args: latch(args[0])
                raise
        boundary.__name__ = function.__name__
        return boundary
    for cls, names in ((FirstRateRowInventory, ("iter_private_rows", "private_summary", "sha256", "require_actual_input")),
                       (FirstRatePrivateRow, ("private_payload", "canonical_bytes", "exact_values"))):
        for name in names:
            item = cls.__dict__[name]
            if isinstance(item, property): setattr(cls, name, property(wrap(item.fget, True)))
            else: setattr(cls, name, wrap(item, True))
    globals()["build_registered_row_inventory"] = wrap(build_registered_row_inventory, False)
    check = _registration_verifier(tuple(bodies)); check_code = check.__code__
    return check


_BUILD_CODE, _ITERATE_CODE, _COMPLETE_CODE = build_registered_row_inventory.__code__, _iterate.__code__, _complete.__code__
_AUTHORITY_BYTES = canonical_json(authority()).encode()
_store_completion, _completion_for = _completion_registry()
_registered = _install_boundaries()


def _failure_projector(error_class, catalogue):
    def project(error):
        code = "unknown"
        if type(error) is error_class and type(error.args) is tuple and len(error.args) == 1:
            for literal in catalogue:
                if error.args[0] == "REFUSED: " + literal: code = literal; break
        return {"code": code, "source_authority": False}
    return project


failure_summary = _failure_projector(FirstRateRowsRefusal, _CODES)
