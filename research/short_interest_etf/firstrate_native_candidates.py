"""Private exact-label/date candidates; never native or actual-input admission.

The enclosing script authenticates the original files. This pure stage takes
the genuine canonical source-format types, retains every FirstRate row and
derives completion from both original iterators, not from a caller flag. Native
assertions remain dated source assertions; vendor labels are not alias proof.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date
import json
import re
import sys
from types import FrameType, GeneratorType, MappingProxyType

from data.hashing import canonical_json, hash_bytes, hash_payload
import research.short_interest_etf.firstrate_short_interest_rows as rows
import research.short_interest_etf.native_dated_identity as identity
import research.short_interest_etf.native_dated_class_reference as classes
import research.short_interest_etf.native_listed_venue_namespace as venues


SCHEMA = "si-firstrate-native-candidates-v1"
MAX_IDENTITY_DATES, MAX_IDENTITY_ROWS = 112, 5000000
MAX_IDENTITY_BYTES, MAX_CLASS_RELATIONS, MAX_CLASS_BYTES = 512 * 1024 ** 2, 1000000, 128 * 1024 ** 2
MAX_NATIVE_INDEX_BYTES, MAX_NATIVE_INDEX_ROWS = 256 * 1024 ** 2, 1000000
MAX_PEERS_PER_SLOT = 1024
_CODES = frozenset("types arguments bounds native factory changed latched started incomplete conservation input".split())
_ISSUED, _COMPLETIONS, _FAILED, _STARTED = {}, {}, set(), set()


class FirstRateNativeCandidateRefusal(ValueError):
    """Fixed local diagnostics never interpolate source values."""


def _require(value, code):
    if not value:
        raise FirstRateNativeCandidateRefusal("REFUSED: " + code)


def authority():
    return {"candidate_inventory_only": True, "owner_local_only": True,
        "vendor_label_identity_verified": False, "vendor_terms_verified": False,
        "source_custody_verified": False, "source_admitted": False,
        "native_identity_admitted": False, "share_class_admitted": False,
        "denominator_admitted": False, "point_in_time_data": False,
        "historical_availability_verified": False, "actual_input_execution_admitted": False,
        "ready_for_backtesting": False, "outcome_access_authorized": False,
        "qc_authorized": False, "trading_authority": False,
        "provider_HTTP": 0, "credential_reads": 0, "new_claims": 0,
        "new_STARTs": 0, "new_charged_bytes": 0, "outcome_looks": 0,
        "allocated_alpha": 0, "qc_attempts": 0}


def candidate_policy():
    return {"schema": SCHEMA + "-policy", "authorization_basis": "SI-AUTH-20261107-01_owner_local_only",
        "license_document_required": False,
        "source": "exact_canonical_FirstRateRowInventory_fresh_original_bytes_not_alias_cast_or_retained_summary",
        "match": "literal_filename_label_and_exact_query_date_unique_native_composite_class_CIK_USD_venue_candidate_only",
        "namespace": "exact_label_equality_is_not_verified_vendor_historical_alias_identity",
        "dated_identity_policy_sha256": hash_bytes(_IDENTITY_POLICY_BYTES),
        "venue_namespace_policy_sha256": hash_bytes(_VENUE_POLICY_BYTES),
        "duplicates": "all_identifiable_dated_ticker_composite_class_and_native_class_conflicts_refused",
        "missing": "retain_every_source_row_and_reason_no_alias_rewrite_forward_fill_or_old_count_fallback",
        "count": "optional_same_date_same_native_composite_and_class_positive_integral_observed_only",
        "population": "full_primary_year_comparison_only_pair_discordance_retained",
        "completion": "genuine_binder_and_source_exhaustion_with_recomputed_role_chain_counts",
        "maximum_identity_dates": MAX_IDENTITY_DATES, "maximum_identity_rows": MAX_IDENTITY_ROWS,
        "maximum_identity_bytes": MAX_IDENTITY_BYTES, "maximum_class_relations": MAX_CLASS_RELATIONS,
        "maximum_class_bytes": MAX_CLASS_BYTES, "maximum_peers_per_slot": MAX_PEERS_PER_SLOT,
        "maximum_native_index_bytes": MAX_NATIVE_INDEX_BYTES, "maximum_native_index_rows": MAX_NATIVE_INDEX_ROWS,
        "memory": "bounded_native_projection_and_input_snapshots_one_output_row_at_a_time",
        "no_financial_calculation": "no_SI_division_S1_DTC_recalculation_prices_returns_or_outcomes",
        "authority": authority()}


def _date(value):
    try:
        return type(value) is str and date.fromisoformat(value).isoformat() == value
    except ValueError:
        return False


def _label(value):
    return (value if type(value) is str and 1 <= len(value) <= 128
        and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}", value) else None)


def _collision(value):
    return _label(value.strip()) if type(value) is str else None


def _figi(value):
    return type(value) is str and re.fullmatch(r"[A-Z]{2}G[A-Z0-9]{9}", value) is not None


def _snapshot_index(native_index):
    native_index._guard()
    _require(type(native_index._bytes) is bytes and len(native_index._bytes) <= MAX_NATIVE_INDEX_BYTES, "bounds")
    payload = native_index.to_payload()
    _require(type(payload.get("rows")) is list and len(payload["rows"]) <= MAX_NATIVE_INDEX_ROWS, "bounds")
    raw = canonical_json(payload).encode()
    metadata = native_index.metadata()
    _require(type(metadata) is dict and set(metadata) == {"schema", "archive_sha256", "CSV_sha256"}, "native")
    return raw, metadata


def _identity_index(dated, native_index, metadata):
    index, snapshots, dates = {}, [], []
    total_rows = total_bytes = 0
    for qualified in dated:
        raw = qualified.to_bytes(); total_bytes += len(raw)
        _require(total_bytes <= MAX_IDENTITY_BYTES, "bounds")
        value = qualified.to_payload(); at = value.get("query_date")
        _require(type(raw) is bytes and canonical_json(value).encode() == raw
            and value.get("schema") == "si-native-dated-identity-qualified-date-v1"
            and _date(at) and (not dates or dates[-1] < at)
            and value.get("row_fields") == list(identity.ROW_FIELDS)
            and value.get("policy_sha256") == hash_payload(identity.identity_policy())
            and value.get("master_archive_sha256") == metadata["archive_sha256"]
            and value.get("master_CSV_sha256") == metadata["CSV_sha256"]
            and canonical_json(value.get("authority")) == canonical_json(identity._authority()), "native")
        _require(type(value.get("rows")) is list and type(value.get("page_origins")) is list, "native")
        dates.append(at); qualification_sha256 = hash_bytes(raw)
        snapshots.append((qualified, raw, qualification_sha256))
        records, ticker_groups, composite_groups, class_groups = [], defaultdict(list), defaultdict(list), defaultdict(list)
        native_classes = defaultdict(set)
        for ordinal, values in enumerate(value["rows"]):
            total_rows += 1; _require(total_rows <= MAX_IDENTITY_ROWS, "bounds")
            _require(type(values) is list and len(values) == len(identity.ROW_FIELDS), "native")
            item = dict(zip(identity.ROW_FIELDS, values)); reasons = item["refusal_reasons"]
            _require(type(reasons) is list and all(type(reason) is str for reason in reasons), "native")
            reasons = set(reasons)
            label, composite, cls = item["ticker"], item["composite_figi"], item["share_class_figi"]
            if _label(label) is None: reasons.add("dated_label_not_canonical")
            if not _figi(composite) or not _figi(cls) or composite == cls:
                reasons.add("dated_separate_composite_class_missing")
            owners = native_index.lookup(composite) if _figi(composite) else ()
            if (len(owners) != 1 or owners[0][2] is None or owners[0][3]
                    or owners[0][2] != item["provider_security_id"]):
                reasons.add("native_composite_owner_missing_ambiguous_or_mismatched")
            cik = item["cik"]
            if type(cik) is not str or re.fullmatch(r"[0-9]{10}", cik) is None or int(cik) == 0:
                reasons.add("positive_dated_CIK_missing_or_malformed")
            if item["currency_name"] != "usd": reasons.add("dated_USD_not_observed")
            assessment = venues.qualify_venue_namespace(item)["venue_namespace_assessment"]
            reasons.update(assessment["refusal_reasons"])
            page, row = item["page_ordinal"], item["row_index"]
            _require(type(page) is int and 1 <= page <= len(value["page_origins"])
                and type(row) is int and row >= 0, "native")
            origin = value["page_origins"][page - 1]
            _require(type(origin) is dict and origin.get("query_date") == at
                and type(origin.get("source_file_sha256")) is str
                and re.fullmatch("[0-9a-f]{64}", origin["source_file_sha256"]), "native")
            item["source_origin"] = {"query_date": at, "source_qualification_sha256": qualification_sha256,
                "source_file_sha256": origin["source_file_sha256"], "page_ordinal": page, "row_index": row,
                "master_archive_sha256": metadata["archive_sha256"], "master_CSV_sha256": metadata["CSV_sha256"]}
            records.append((item, reasons))
            key = _collision(label)
            if key is not None: ticker_groups[key].append(ordinal)
            if type(composite) is str and _figi(composite.strip()): composite_groups[composite.strip()].append(ordinal)
            if type(cls) is str and _figi(cls.strip()): class_groups[cls.strip()].append(ordinal)
            if item["provider_security_id"] is not None:
                native_classes[item["provider_security_id"]].add(cls if _figi(cls) else None)
        for groups, reason in ((ticker_groups, "duplicate_dated_label_all_peers"),
                (composite_groups, "duplicate_dated_composite_all_peers"),
                (class_groups, "duplicate_dated_class_all_peers")):
            for peers in groups.values():
                _require(len(peers) <= MAX_PEERS_PER_SLOT, "bounds")
                if len(peers) > 1:
                    for ordinal in peers: records[ordinal][1].add(reason)
        for item, reasons in records:
            if item["provider_security_id"] is not None and len(native_classes[item["provider_security_id"]]) != 1:
                reasons.add("dated_native_class_conflict_all_peers")
            item["refusal_reasons"] = sorted(reasons)
            key = _collision(item["ticker"])
            if key is not None: index.setdefault((at, key), []).append(canonical_json(item).encode())
    return MappingProxyType({key: tuple(values) for key, values in index.items()}), tuple(snapshots), tuple(dates)


def _class_index(reference, metadata):
    if reference is None:
        return MappingProxyType({}), None
    header = reference.header()
    _require(header.get("master_archive_sha256") == metadata["archive_sha256"], "native")
    index, total = {}, 0
    for number, item in enumerate(reference.iter_relations(), 1):
        _require(number <= MAX_CLASS_RELATIONS and type(item) is dict and _date(item.get("query_asof_date"))
            and _label(item.get("ticker")) is not None, "bounds")
        raw = canonical_json(item).encode(); total += len(raw)
        _require(total <= MAX_CLASS_BYTES, "bounds")
        key = item["query_asof_date"], item["ticker"]
        index.setdefault(key, []).append(raw)
        _require(len(index[key]) <= MAX_PEERS_PER_SLOT, "bounds")
    return MappingProxyType({key: tuple(values) for key, values in index.items()}), (reference, reference.sha256)


def _observed_count(records, native):
    if not records:
        return None, ("same_date_same_class_count_unobserved",), ()
    decoded = tuple(json.loads(raw) for raw in records)
    origins = tuple(item.get("origin") for item in decoded)
    if len(decoded) != 1:
        return None, ("duplicate_same_date_class_count_all_peers",), origins
    item = decoded[0]; normalized = item.get("normalized")
    if (item.get("status") != "dated_native_class_source_candidate" or item.get("refusal_reasons")
            or type(normalized) is not dict or native is None
            or item.get("provider_security_id") != native["provider_security_id"]
            or normalized.get("composite_figi") != native["composite_figi"]
            or normalized.get("share_class_figi") != native["share_class_figi"]):
        return None, ("same_date_class_count_relation_refused_or_mismatched",), origins
    count = normalized.get("same_class_count")
    if (type(count) is not dict or set(count) != {"numerator", "denominator", "source_number_token", "source_field"}
            or type(count["numerator"]) is not int or count["numerator"] <= 0
            or type(count["denominator"]) is not int or count["denominator"] != 1
            or count["source_field"] != "share_class_shares_outstanding"
            or type(count["source_number_token"]) is not str):
        return None, ("same_class_count_not_positive_integral",), origins
    return dict(count), (), origins


def _candidate(source, native_records, count_records):
    reasons = set(source["quarantine_reasons"])
    at, label = source["settlement_date_candidate"], source["filename_token"]
    peers = tuple(json.loads(raw) for raw in native_records)
    native = None
    if at is None: reasons.add("source_settlement_date_not_canonical")
    if not peers: reasons.add("exact_dated_label_identity_unobserved")
    elif len(peers) != 1: reasons.add("exact_dated_label_identity_ambiguous")
    else:
        matched = peers[0]
        reasons.update(matched["refusal_reasons"])
        if matched["ticker"] != label: reasons.add("native_label_not_literal_match")
        if not reasons:
            native = {key: matched[key] for key in ("provider_security_id", "composite_figi", "share_class_figi",
                "cik", "currency_name", "primary_exchange", "active", "source_origin")}
            native["query_date"] = at
    count, count_reasons, count_origins = _observed_count(count_records, native)
    reasons.update(count_reasons)
    return {"schema": SCHEMA + "-row", "first_rate_row": source,
        "contribution_role": source["contribution_role"], "native_candidate": native,
        "native_evidence": {"matching_record_count": len(peers), "records": list(peers)},
        "same_class_count_candidate": count, "class_count_origins": list(count_origins),
        "disposition": "exact_label_date_candidate_missing_count" if native is not None and count is None else
            "exact_label_date_and_count_candidate" if native is not None else "candidate_refused",
        "refusal_reasons": sorted(reasons), "vendor_label_identity_verified": False,
        "historical_available_at": None, "source_admitted": False, "actual_input_execution_admitted": False}


@dataclass(frozen=True, slots=True, init=False, eq=False, repr=False)
class FirstRateNativeCandidateInventory:
    _anchor: tuple
    _identity: tuple
    def __init__(self): raise FirstRateNativeCandidateRefusal("REFUSED: factory")
    def __repr__(self): return "<FirstRateNativeCandidateInventory private; no admission>"
    def iter_private_candidates(self):
        state = _access(self)
        try:
            _require(id(self) not in _STARTED, "started"); _STARTED.add(id(self))
            original = self._anchor[0].iter_private_rows()
            state["source_iterator"] = original
            state["iterator"] = _iterate(self, state)
            return state["iterator"]
        except BaseException:
            _latch(self); raise
    def private_summary(self):
        state = _access(self)
        try:
            issued = _lookup_completion(self)
            own, original = state.get("iterator"), state.get("source_iterator")
            _require(type(own) is GeneratorType and own.gi_frame is None and not own.gi_running
                and type(original) is GeneratorType and original.gi_frame is None and not original.gi_running
                and type(issued) is tuple and issued[0] is self and issued[1] is state
                and _COMPLETIONS.get(id(self)) is issued and state.get("completion") is issued,
                "incomplete")
            payload = json.loads(issued[2])
            _require(canonical_json(payload["authority"]).encode() == _AUTHORITY_BYTES, "changed")
            return payload
        except BaseException:
            _latch(self); raise
    @property
    def sha256(self): return hash_bytes(canonical_json(self.private_summary()).encode())
    def require_actual_input(self):
        _access(self); _latch(self)
        raise FirstRateNativeCandidateRefusal("REFUSED: input")


def _latch(value):
    entry = _ISSUED.get(id(value))
    if type(entry) is tuple and entry[0] is value:
        _FAILED.add(id(value)); entry[2]["failed"] = True
        original = entry[2].get("source_iterator")
        if type(original) is GeneratorType: original.close()


def _check_inputs(value, *, full=False):
    row_inventory, dated, native, reference, unused_indices, snapshots, index_raw, unused_frame = value._anchor
    rows._access(row_inventory); native._guard()
    if reference is not None: reference._guard()
    if full:
        _require(canonical_json(identity.identity_policy()).encode() == _IDENTITY_POLICY_BYTES
            and canonical_json(venues.venue_policy()).encode() == _VENUE_POLICY_BYTES, "changed")
        _require(canonical_json(native.to_payload()).encode() == index_raw, "changed")
        for original, raw, digest in snapshots[0]:
            _require(original.to_bytes() is raw and hash_bytes(raw) == digest, "changed")
        if snapshots[1] is not None:
            original, digest = snapshots[1]
            _require(original is reference and reference.sha256 == digest, "changed")


def _access(value):
    entry = _ISSUED.get(id(value))
    try:
        _require(type(value) is FirstRateNativeCandidateInventory and type(entry) is tuple and entry[0] is value
            and entry[1] is value._anchor and value._identity is value._anchor, "factory")
        _require(id(value) not in _FAILED and not entry[2]["failed"], "latched")
        _registered()
        frame = value._anchor[-1]
        _require(type(frame) is FrameType and frame.f_code is _BUILD_CODE and frame.f_globals is globals()
            and frame.f_locals.get("value") is value and frame.f_locals.get("anchor") is value._anchor, "factory")
        _check_inputs(value)
        return entry[2]
    except BaseException:
        if type(entry) is tuple and entry[0] is value: _latch(value)
        raise


def _iterate(value, state):
    finished = False
    try:
        _access(value)
        iterator = state.get("iterator")
        _require(type(iterator) is GeneratorType and iterator.gi_running and iterator.gi_frame is sys._getframe(), "factory")
        row_source = value._anchor[0]
        native_index, class_index = value._anchor[4]
        counts = {role: Counter() for role in ("full", "year")}
        reason_counts = {role: Counter() for role in counts}
        chains, emitted, dispositions = {}, 0, Counter()
        candidate_chain = hash_payload([SCHEMA, hash_payload(candidate_policy())])
        for row in state["source_iterator"]:
            _access(value)
            _require(type(row) is rows.FirstRatePrivateRow, "types")
            raw = row.canonical_bytes(); source = row.private_payload(); role = source["archive_role"]
            _require(role in counts and canonical_json(source).encode() == raw, "conservation")
            archive_sha = source["origin"]["archive_sha256"]
            chains.setdefault(role, hash_payload([rows.SCHEMA, role, archive_sha]))
            chains[role] = hash_payload([chains[role], hash_bytes(raw)])
            counts[role]["rows"] += 1
            counts[role]["quarantined_rows" if source["quarantine_reasons"] else "structurally_clear_rows"] += 1
            reason_counts[role].update(source["quarantine_reasons"])
            key = source["settlement_date_candidate"], source["filename_token"]
            candidate = _candidate(source, native_index.get(key, ()), class_index.get(key, ()))
            encoded = canonical_json(candidate).encode(); emitted += 1
            dispositions[candidate["disposition"]] += 1
            candidate_chain = hash_payload([candidate_chain, hash_bytes(encoded)])
            yield encoded
            _access(value)
        original_summary = row_source.private_summary()
        _require(original_summary["all_lexical_rows_visited"] == emitted, "conservation")
        for role, original in original_summary["role_summaries"].items():
            chain = chains.get(role, hash_payload([rows.SCHEMA, role, original["archive_sha256"]]))
            _require(all(counts[role][key] == original[key] for key in
                ("rows", "structurally_clear_rows", "quarantined_rows"))
                and dict(sorted(reason_counts[role].items())) == original["row_reason_counts"]
                and chain == original["origin_disposition_sha256"], "conservation")
        _check_inputs(value, full=True); _access(value)
        payload = {"schema": SCHEMA, "policy_sha256": hash_payload(candidate_policy()),
            "source_row_inventory_sha256": row_source.sha256,
            "native_input_pins": {"index_sha256": hash_bytes(value._anchor[6]),
                "dated_qualification_sha256s": [digest for unused, unused_raw, digest in value._anchor[5][0]],
                "class_reference_sha256": None if value._anchor[5][1] is None else value._anchor[5][1][1]},
            "source_rows_emitted": emitted, "per_role_source_counts": {role: {key: counts[role][key] for key in
                ("rows", "structurally_clear_rows", "quarantined_rows")} for role in counts},
            "candidate_dispositions": dict(sorted(dispositions.items())), "candidate_chain_sha256": candidate_chain,
            "pair_consistency": original_summary["pair_consistency"],
            "full_primary_year_comparison_only": True, "authority": json.loads(_AUTHORITY_BYTES)}
        issued = _store_completion(value, state, canonical_json(payload).encode(), sys._getframe())
        _COMPLETIONS[id(value)] = state["completion"] = issued
        finished = True
    except BaseException:
        _latch(value); raise
    finally:
        if not finished: _latch(value)


def bind_first_rate_native_candidates(row_inventory, dated_identities, native_index, *, class_reference=None):
    """Build a private source-only candidate join; originals stay the authority."""
    _registered()
    _require(canonical_json(identity.identity_policy()).encode() == _IDENTITY_POLICY_BYTES
        and canonical_json(venues.venue_policy()).encode() == _VENUE_POLICY_BYTES, "changed")
    _require(type(row_inventory) is rows.FirstRateRowInventory and type(dated_identities) is tuple
        and 0 < len(dated_identities) <= MAX_IDENTITY_DATES
        and all(type(item) is identity.DatedIdentityQualification for item in dated_identities)
        and type(native_index) is identity.CompositeNativeIndex
        and (class_reference is None or type(class_reference) is classes.NativeDatedClassReference), "types")
    rows._access(row_inventory)
    index_raw, metadata = _snapshot_index(native_index)
    native_rows, snapshots, dates = _identity_index(dated_identities, native_index, metadata)
    class_rows, class_snapshot = _class_index(class_reference, metadata)
    value = object.__new__(FirstRateNativeCandidateInventory)
    anchor = row_inventory, dated_identities, native_index, class_reference, (native_rows, class_rows), \
        (snapshots, class_snapshot), index_raw, sys._getframe()
    object.__setattr__(value, "_anchor", anchor); object.__setattr__(value, "_identity", anchor)
    _ISSUED[id(value)] = value, anchor, {"failed": False}
    _access(value)
    return value


def _completion_registry():
    originals = {}; getframe = sys._getframe; error_class = FirstRateNativeCandidateRefusal
    def store(value, state, raw, frame):
        caller = getframe(1)
        if not (caller is frame and caller.f_globals is globals() and caller.f_code is _ITERATE_CODE
                and caller.f_locals.get("value") is value and caller.f_locals.get("state") is state
                and caller.f_locals.get("payload") is not None and id(value) not in originals):
            raise error_class("REFUSED: factory")
        record = value, state, raw
        originals[id(value)] = record
        return record
    def lookup(value): return originals.get(id(value))
    return store, lookup


def _registration_verifier(bodies):
    namespace = globals(); error_class = FirstRateNativeCandidateRefusal
    names = ("SCHEMA", "MAX_IDENTITY_DATES", "MAX_IDENTITY_ROWS", "MAX_IDENTITY_BYTES", "MAX_CLASS_RELATIONS",
        "MAX_CLASS_BYTES", "MAX_NATIVE_INDEX_BYTES", "MAX_NATIVE_INDEX_ROWS", "MAX_PEERS_PER_SLOT", "_ISSUED", "_COMPLETIONS", "_FAILED", "_STARTED",
        "_AUTHORITY_BYTES", "_IDENTITY_POLICY_BYTES", "_VENUE_POLICY_BYTES", "_BUILD_CODE", "_ITERATE_CODE", "FirstRateNativeCandidateRefusal", "FirstRateNativeCandidateInventory",
        "_require", "authority", "candidate_policy", "_date", "_label", "_collision", "_figi", "_snapshot_index",
        "_identity_index", "_class_index", "_observed_count", "_candidate", "_latch", "_check_inputs", "_access",
        "_iterate", "bind_first_rate_native_candidates", "_completion_registry", "_store_completion", "_lookup_completion",
        "_registration_verifier", "_install_boundaries", "canonical_json", "hash_bytes", "hash_payload", "Counter", "defaultdict",
        "rows", "identity", "classes", "venues", "json", "re", "sys", "date", "FrameType", "GeneratorType", "MappingProxyType")
    objects = tuple((name, namespace[name]) for name in names)
    functions = tuple((item, item.__code__) for unused, item in objects if hasattr(item, "__code__")) + bodies
    dependencies = ((rows, "FirstRateRowInventory"), (rows, "FirstRatePrivateRow"), (rows, "_access"),
        (identity, "DatedIdentityQualification"), (identity, "CompositeNativeIndex"), (identity, "identity_policy"),
        (identity, "ROW_FIELDS"), (identity, "_authority"),
        (classes, "NativeDatedClassReference"), (venues, "qualify_venue_namespace"), (venues, "venue_policy"),
        (venues, "VENUES"), (venues, "NONLISTING"), (venues, "ISO_REGISTER"),
        (venues, "canonical_json"), (venues, "hash_payload"), (venues, "re"), (venues, "json"),
        (json, "loads"), (json, "dumps"), (re, "fullmatch"), (sys, "_getframe"),
        (Counter, "__init__"), (Counter, "update"))
    # Policy return values are fresh dictionaries. Capture their original full
    # contents above, and also pin the immutable globals actually read by the
    # original policy bodies so rebinding cannot alter a later classification.
    dependencies += tuple((identity, name) for name in identity.identity_policy.__code__.co_names
        if name in identity.__dict__)
    pins = tuple((owner, name, getattr(owner, name), getattr(getattr(owner, name), "__code__", None)) for owner, name in dependencies)
    method_classes = (FirstRateNativeCandidateInventory, rows.FirstRateRowInventory, rows.FirstRatePrivateRow,
        identity.DatedIdentityQualification, identity.CompositeNativeIndex, classes.NativeDatedClassReference)
    methods = tuple((cls, name, item, item.fget if isinstance(item, property) else item,
        getattr(item.fget if isinstance(item, property) else item, "__code__", None))
        for cls in method_classes for name, item in cls.__dict__.items()
        if isinstance(item, property) or hasattr(item, "__code__"))
    def check():
        if not (namespace.get("_registered") is check
                and all(namespace.get(name) is original for name, original in objects)
                and all(function.__code__ is code for function, code in functions)
                and all(getattr(owner, name) is item and getattr(item, "__code__", None) is code for owner, name, item, code in pins)
                and all(cls.__dict__.get(name) is item and getattr(function, "__code__", None) is code
                    for cls, name, item, function, code in methods)):
            raise error_class("REFUSED: changed")
    return check


def _install_boundaries():
    check = check_code = None; bodies = []; latch = _latch; error_class = FirstRateNativeCandidateRefusal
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
    for name in ("iter_private_candidates", "private_summary", "sha256", "require_actual_input"):
        original = FirstRateNativeCandidateInventory.__dict__[name]
        if isinstance(original, property): setattr(FirstRateNativeCandidateInventory, name, property(wrap(original.fget, True)))
        else: setattr(FirstRateNativeCandidateInventory, name, wrap(original, True))
    globals()["bind_first_rate_native_candidates"] = wrap(bind_first_rate_native_candidates, False)
    check = _registration_verifier(tuple(bodies)); check_code = check.__code__
    return check


_BUILD_CODE, _ITERATE_CODE = bind_first_rate_native_candidates.__code__, _iterate.__code__
_AUTHORITY_BYTES = canonical_json(authority()).encode()
_IDENTITY_POLICY_BYTES = canonical_json(identity.identity_policy()).encode()
_VENUE_POLICY_BYTES = canonical_json(venues.venue_policy()).encode()
_store_completion, _lookup_completion = _completion_registry()
_registered = _install_boundaries()
