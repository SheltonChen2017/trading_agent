"""Private retained native-identity observations and unadmitted obligations.

Canonical producer types and completed JSON never establish current custody.
The driver owns original source/code contexts and post-context witnesses. This
pure one-shot model preserves all original TICKERS rows and compact dated
producer observations; omitted raw optional tokens remain unassessed.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
import json
import sys
from types import FrameType, FunctionType, GeneratorType

from data.hashing import canonical_json, hash_bytes, hash_payload
import research.short_interest_etf.native_dated_identity as identity
import research.short_interest_etf.sharadar_securities_master as master
import research.short_interest_etf.native_listed_venue_namespace as venue

SCHEMA = "si-native-identity-obligations-v1"
EXPECTED_DATES = 112
EXPECTED_DATES_SHA256 = "d6e722d910da972acfd5b91ae6147086e36cb99a522b634657d37f6a2781a7c0"
MAX_MASTER_REPORT_BYTES = 512 * 1024 ** 2
MAX_DATE_BYTES, MAX_DATED_ROWS = 256 * 1024 ** 2, 5_000_000
MAX_DATED_BYTES, MAX_RECORD_BYTES = 8 * 1024 ** 3, 64 * 1024 ** 2
MAX_RECORDS, MAX_OUTPUT_BYTES = 6_000_000, 64 * 1024 ** 3
_COMPONENTS = ("original_tickers", "dated_identities")
_CODES = frozenset("types bounds factory changed started incomplete latched order conservation input master_link dates".split())
_ISSUED, _FAILED, _STARTED = {}, set(), set()


class NativeIdentityObligationRefusal(ValueError):
    """Fixed public codes; never source values or exception text."""


def _require(value, code):
    if not value: raise NativeIdentityObligationRefusal("REFUSED: " + code)


def failure_summary(error):
    code = None
    if type(error) is NativeIdentityObligationRefusal:
        args = BaseException.args.__get__(error, BaseException)
        if type(args) is tuple and len(args) == 1 and type(args[0]) is str:
            code = next((item for item in _CODES if args[0] == "REFUSED: " + item), None)
    return {"category": "local_contract_refusal" if code else "unknown_local_error", "contract_code": code, "errno_name": None}


def authority():
    return {"provisional_source_obligations_only": True,
        "source_custody_verified": False, "simultaneous_source_stability_claimed": False,
        "future_filesystem_custody_claimed": False, "source_admitted": False,
        "native_identity_admitted": False, "share_class_admitted": False,
        "class_count_admitted": False, "USD_currency_admitted": False,
        "historical_listing_admitted": False, "historical_classification_admitted": False,
        "session_eligibility_admitted": False, "candidate_pool_admitted": False,
        "financial_fitness_admitted": False, "terminal_economics_admitted": False,
        "payment_cash_clock_admitted": False, "historical_availability_verified": False,
        "point_in_time_data": False, "actual_input_execution_admitted": False,
        "ready_for_backtesting": False, "outcome_access_authorized": False,
        "qc_authorized": False, "trading_authority": False, "provider_HTTP": 0,
        "credential_reads": 0, "new_claims": 0, "new_STARTs": 0,
        "new_charged_bytes": 0, "outcome_looks": 0, "allocated_alpha": 0, "qc_attempts": 0}


def obligation_policy():
    return {"schema": SCHEMA + "-policy", "components": list(_COMPONENTS),
        "master_protocol_sha256": master.PROTOCOL_SHA256,
        "identity_policy_sha256": hash_payload(identity.identity_policy()),
        "venue_policy_sha256": hash_payload(venue.venue_policy()),
        "expected_dates": EXPECTED_DATES, "expected_dates_sha256": EXPECTED_DATES_SHA256,
        "date_digest_encoding": "hash_payload_list_of_original_registered112_dates",
        "master_source_limits": {"archive_bytes": master.MAXIMUM_ARCHIVE_BYTES,
            "CSV_bytes": master.MAXIMUM_CSV_BYTES, "rows": master.MAXIMUM_ROWS["tickers"],
            "field_characters": master.MAXIMUM_FIELD_CHARACTERS},
        "identity_source_limits": {"raw_bytes": identity.MAXIMUM_TOTAL_BYTES,
            "rows": identity.MAXIMUM_ROWS, "pages_per_panel": identity.MAXIMUM_PAGES_PER_PANEL,
            "rows_per_page": identity.MAXIMUM_PAGE_ROWS},
        "maximum_master_report_bytes": MAX_MASTER_REPORT_BYTES, "maximum_date_bytes": MAX_DATE_BYTES,
        "maximum_dated_rows": MAX_DATED_ROWS, "maximum_dated_bytes": MAX_DATED_BYTES,
        "maximum_record_bytes": MAX_RECORD_BYTES, "maximum_records": MAX_RECORDS,
        "maximum_output_bytes": MAX_OUTPUT_BYTES,
        "memory": "one_bounded_master_index_and_one_dated_report_not112_reports",
        "master": "all_CSV_raw_cells_origins_schema_refusals_and_nonSTOCKS_rows_current_assertions_only",
        "dated": "unchanged_compact_producer_rows_refusals_and_page_origins_not_all_original_raw_fields",
        "null": "producer_null_unassessed_not_source_absence_or_raw_token_type",
        "join": "same_archive_CSV_full_index_and_exact_original_master_row_links_no_ticker_fallback",
        "venue": "unchanged_finite_namespace_source_candidate_only_not_historical_listing_intervals",
        "obligations": "facts_present_unadmitted_or_ambiguous_refused_or_not_in_this_scope_no_source_absence_inference",
        "outside_scope": ["reported_class_counts", "full_daily_market_eligibility", "historical_classification",
            "issuer_domicile", "corporate_action_economics", "payment_clock", "terminal_cash", "actual_input"],
        "completion": "fresh_original_generators_single_owned_iterator_all_drains_provisional_only",
        "custody": "driver_original_leases_and_successful_exits_separate_no_capability_from_types_tuple_or_summary",
        "authority": authority()}


def _generator_status(stream):
    _require(type(stream) is GeneratorType, "types")
    return ("running" if stream.gi_running else "closed" if stream.gi_frame is None else
        "suspended" if stream.gi_suspended else "created")


def _created(stream):
    _require(type(stream) is GeneratorType and _generator_status(stream) == "created", "types")
    return (stream, stream.gi_frame, stream.gi_code, stream.gi_frame.f_globals, stream.gi_frame.f_lasti, "created")


def _watch(state):
    for stream, frame, code, namespace, offset, status in state["watches"].values():
        _require(type(stream) is GeneratorType and stream.gi_code is code and _generator_status(stream) == status, "changed")
        if status != "closed":
            _require(stream.gi_frame is frame and frame.f_globals is namespace and frame.f_lasti == offset, "changed")
        else: _require(stream.gi_frame is None, "changed")


def _next(state, role):
    _watch(state); stream, frame, code, namespace, unused_offset, unused_status = state["watches"][role]
    try: value = next(stream)
    except StopIteration:
        _require(_generator_status(stream) == "closed", "conservation")
        state["watches"][role] = stream, frame, code, namespace, None, "closed"
        return False, None
    _require(_generator_status(stream) == "suspended" and stream.gi_frame is frame, "changed")
    state["watches"][role] = stream, frame, code, namespace, frame.f_lasti, "suspended"
    return True, value


def _latch(value):
    _runtime_fail(value)



def _access(value):
    caller = sys._getframe(1)
    _require(caller.f_globals is globals() and caller.f_code in (_BUILD_CODE, _ITERATE_CODE, _SUMMARY_CODE, _START_CODE, _INPUT_CODE), "factory")
    row = _ISSUED.get(id(value))
    try:
        _require(type(value) is NativeIdentityObligations and type(row) is tuple and len(row) == 3
            and row[0] is value and value._anchor is value._identity is row[1], "factory")
        _registered()
        return _runtime_state(value, caller)
    except BaseException:
        _latch(value); raise


@dataclass(frozen=True, slots=True, init=False, eq=False, repr=False)
class NativeIdentityObligations:
    _anchor: tuple
    _identity: tuple
    def __init__(self): raise NativeIdentityObligationRefusal("REFUSED: factory")
    def __repr__(self): return "<NativeIdentityObligations private provisional; no admission>"
    def iter_private_records(self):
        state = _access(self)
        try:
            _runtime_start(self)
            state["iterator"] = _iterate(self, state)
            _runtime_checkpoint(self, state)
            return state["iterator"]
        except BaseException: _latch(self); raise
    def provisional_summary(self):
        state = _access(self)
        try:
            own, source = state.get("iterator"), self._anchor[0]
            issued = _lookup_completion(self)
            _require(type(own) is GeneratorType and _generator_status(own) == "closed"
                and _generator_status(source) == "closed"
                and type(issued) is tuple and issued[0] is self and issued[1] is state
                and state.get("completion") is issued, "incomplete")
            return json.loads(issued[2])
        except BaseException: _latch(self); raise
    @property
    def provisional_sha256(self): return hash_bytes(canonical_json(self.provisional_summary()).encode())
    def require_actual_input(self):
        _access(self); _latch(self)
        raise NativeIdentityObligationRefusal("REFUSED: input")




def _master_records(archive, state):
    _require(type(archive) is master.CapturedSharadarMasterArchive and archive.table == "tickers", "types")
    source = archive.raw, archive.table, archive.request_sha256
    _require(type(source[0]) is bytes and len(source[0]) <= master.MAXIMUM_ARCHIVE_BYTES, "bounds")
    payload = master._parsed(archive); raw = canonical_json(payload).encode()
    _require(len(raw) <= MAX_MASTER_REPORT_BYTES and payload["all_input_rows_retained"] is True
        and type(payload["rows"]) is list and len(payload["rows"]) == payload["input_row_count"]
        and len(payload["rows"]) <= master.MAXIMUM_ROWS["tickers"], "bounds")
    index = identity.build_composite_native_index(archive)
    indexed = index.to_payload(); indexed_raw = canonical_json(indexed).encode()
    _require(index.metadata() == {key: indexed[key] for key in ("schema", "archive_sha256", "CSV_sha256")}
        and indexed["archive_sha256"] == payload["archive_sha256"]
        and indexed["CSV_sha256"] == payload["CSV_sha256"], "master_link")
    context = {"archive_sha256": payload["archive_sha256"], "CSV_sha256": payload["CSV_sha256"],
        "master_report_sha256": hash_bytes(raw)}
    state["master_metadata"] = canonical_json(index.metadata()).encode()
    state["index_sha256"] = hash_bytes(indexed_raw)
    yield "original_tickers_header", context, {key: item for key, item in payload.items() if key != "rows"}, {"temporal_semantics": "current_master_assertions_not_backdated"}
    for ordinal, record in enumerate(payload["rows"]):
        _require(type(record) is dict and type(record["origin"]) is dict
            and record["origin"]["row_index"] == ordinal
            and record["origin"]["archive_sha256"] == context["archive_sha256"]
            and record["origin"]["CSV_sha256"] == context["CSV_sha256"], "conservation")
        state["master_rows"] += 1
        yield "original_tickers_row", context, record, {"temporal_semantics": "current_master_assertions_not_backdated",
            "source_row_disposition": "fact_present_unadmitted" if record["normalized"] is not None else "ambiguous_or_refused",
            "historical_effective_intervals_admitted": False}
    _require(state["master_rows"] == payload["input_row_count"], "conservation")
    _require(archive.raw is source[0] and archive.table is source[1] and archive.request_sha256 is source[2]
        and canonical_json(payload).encode() == raw
        and canonical_json(master._parsed(archive)).encode() == raw, "changed")
    return archive, source, index, indexed_raw


def _index_records(index, state):
    _require(type(index) is identity.CompositeNativeIndex, "types")
    index._guard(); anchor = index._anchor
    payload = index.to_payload(); raw = canonical_json(payload).encode()
    _require(len(raw) <= MAX_MASTER_REPORT_BYTES and type(payload["rows"]) is list
        and len(payload["rows"]) <= master.MAXIMUM_ROWS["tickers"], "bounds")
    metadata = canonical_json(index.metadata()).encode()
    context = {"index_sha256": hash_bytes(raw), "metadata": json.loads(metadata)}
    yield "original_reader_index_header", context, {key: item for key, item in payload.items() if key != "rows"}, {}
    for record in payload["rows"]:
        yield "original_reader_index_row", context, record, {}
    _require(index._anchor is anchor and canonical_json(index.to_payload()).encode() == raw
        and canonical_json(index.metadata()).encode() == metadata, "changed")
    return anchor, raw, metadata


def _assessment(item, linked):
    # Compact qualification nulls conflate absent, explicit null and discarded
    # malformed tokens; never manufacture a raw source-token observation.
    fields = {}
    for name in ("provider_security_id", "composite_figi", "share_class_figi", "cik", "currency_name",
            "primary_exchange", "locale", "market", "type", "active", "delisted_utc", "last_updated_utc"):
        value = item[name]
        fields[name] = {"retained_producer_value": value,
            "observation_status": "producer_null_unassessed" if value is None else "retained_producer_value_unadmitted",
            "raw_token_state": "not_assessed_from_compact_qualification"}
    mapped = venue.qualify_venue_namespace(item)["venue_namespace_assessment"]
    return {"relation_status": "same_archive_source_relation_unadmitted" if linked else "relation_refused",
        "source_row_disposition": "ambiguous_or_refused" if item["refusal_reasons"] or not linked else "fact_present_unadmitted",
        "field_observations": fields, "venue_namespace_assessment": mapped,
        "class_count": "not_in_this_scope", "issuer_domicile": "not_in_this_scope",
        "historical_classification": "not_in_this_scope", "market_eligibility": "not_in_this_scope",
        "corporate_action_cash_semantics": "not_in_this_scope", "actual_input_adapter": "adapter_not_implemented"}


def _dated_records(component, derived, derived_raw, state):
    _require(type(component) is tuple and len(component) == 3, "types")
    index, expected, stream = component
    _require(type(expected) is tuple and len(expected) == EXPECTED_DATES
        and all(type(at) is str for at in expected)
        and expected == tuple(sorted(set(expected)))
        and hash_payload(list(expected)) == EXPECTED_DATES_SHA256, "dates")
    for at in expected: identity.request_descriptor(at, True)
    state["expected_dates"] = expected
    state["watches"]["dated"] = _created(stream)
    index_anchor, original_raw, metadata = yield from _index_records(index, state)
    _require(metadata == state["master_metadata"] and original_raw == derived_raw, "master_link")
    # Mapping content is checked once against the derived same-archive index.
    # Every later class/native relation uses constant-time original lookups.
    for composite in {record[1] for record in derived.to_payload()["rows"] if record[1] is not None}:
        _require(index.lookup(composite) == derived.lookup(composite), "master_link")
    for at in expected:
        present, qualified = _next(state, "dated")
        _require(present and type(qualified) is identity.DatedIdentityQualification, "types")
        raw = qualified.to_bytes(); anchor = qualified._anchor
        _require(type(raw) is bytes and len(raw) <= MAX_DATE_BYTES, "bounds")
        state["dated_bytes"] += len(raw); _require(state["dated_bytes"] <= MAX_DATED_BYTES, "bounds")
        digest = hash_bytes(raw); payload = qualified.to_payload()
        _require(canonical_json(payload).encode() == raw and payload["schema"] == "si-native-dated-identity-qualified-date-v1"
            and payload["query_date"] == at and payload["row_fields"] == list(identity.ROW_FIELDS)
            and payload["policy_sha256"] == hash_payload(identity.identity_policy())
            and canonical_json(payload["authority"]) == canonical_json(identity._authority())
            and type(payload["rows"]) is list and type(payload["page_origins"]) is list
            and 0 < len(payload["page_origins"]) <= 2 * identity.MAXIMUM_PAGES_PER_PANEL, "order")
        native_meta = json.loads(metadata)
        same_master = (payload["master_archive_sha256"] == native_meta["archive_sha256"]
            and payload["master_CSV_sha256"] == native_meta["CSV_sha256"])
        context = {"query_date": at, "qualification_sha256": digest}
        yield "dated_identity_header", context, {key: item for key, item in payload.items() if key != "rows"}, {"same_master_pins": same_master, "raw_optional_tokens_loaded": False}
        bad_link, previous_page, previous_row = not same_master, 0, -1
        for values in payload["rows"]:
            _require(type(values) is list and len(values) == len(identity.ROW_FIELDS), "conservation")
            item = dict(zip(identity.ROW_FIELDS, values)); page, ordinal = item["page_ordinal"], item["row_index"]
            _require(type(page) is int and 1 <= page <= len(payload["page_origins"])
                and type(ordinal) is int and ordinal >= 0 and page >= previous_page
                and ordinal == (previous_row + 1 if page == previous_page else 0)
                and type(item["refusal_reasons"]) is list
                and all(type(reason) is str for reason in item["refusal_reasons"])
                and (item["master_row_index"] is None or type(item["master_row_index"]) is int and item["master_row_index"] >= 0)
                and (item["provider_security_id"] is None or type(item["provider_security_id"]) is str), "conservation")
            origin = payload["page_origins"][page - 1]
            _require(type(origin) is dict and origin["query_date"] == at
                and type(origin["ordinal"]) is int and type(origin["raw_bytes"]) is int
                and 0 <= origin["raw_bytes"] <= identity.MAXIMUM_RESPONSE_BYTES, "conservation")
            owners = index.lookup(item["composite_figi"]) if type(item["composite_figi"]) is str else ()
            mapping_matches = owners == (derived.lookup(item["composite_figi"]) if type(item["composite_figi"]) is str else ())
            matched = mapping_matches and len(owners) == 1 and owners[0][0] == item["master_row_index"]
            if item["provider_security_id"] is not None:
                matched = matched and owners[0][2] == item["provider_security_id"] and not owners[0][3] and not item["refusal_reasons"]
            elif item["master_row_index"] is None:
                matched = mapping_matches and (len(owners) != 1 or owners[0][2] is None)
            else:
                matched = matched and bool(item["refusal_reasons"])
            linked = same_master and matched and item["provider_security_id"] is not None and not item["refusal_reasons"]
            bad_link = bad_link or not matched
            previous_page, previous_row = page, ordinal
            state["dated_rows"] += 1; _require(state["dated_rows"] <= MAX_DATED_ROWS, "bounds")
            yield "dated_identity_row", {**context, "page_origin": origin, "original_row_index": ordinal}, values, _assessment(item, linked)
        _require(qualified._anchor is anchor and qualified._identity is anchor
            and canonical_json(payload).encode() == raw and hash_bytes(qualified.to_bytes()) == digest, "changed")
        _require(not bad_link, "master_link")
        state["dates"].append(canonical_json(context).encode())
    present, unused = _next(state, "dated")
    _require(not present and len(state["dates"]) == EXPECTED_DATES, "conservation")
    del state["watches"]["dated"]
    _require(index._anchor is index_anchor and canonical_json(index.to_payload()).encode() == original_raw
        and canonical_json(index.metadata()).encode() == metadata, "changed")


def _iterate(value, state):
    finished = False
    try:
        _require(_access(value) is state and state["iterator"].gi_frame is sys._getframe()
            and state["iterator"].gi_running, "factory")
        state["all_chain"] = hash_payload([SCHEMA, hash_payload(obligation_policy())])
        archive = source = derived = derived_raw = None
        for expected in _COMPONENTS:
            present, item = _next(state, "components")
            _require(present and type(item) is tuple and len(item) == 2 and item[0] == expected, "order")
            records = _master_records(item[1], state) if expected == "original_tickers" else _dated_records(item[1], derived, derived_raw, state)
            while True:
                try: role, origin, record, observation = next(records)
                except StopIteration as stopped:
                    if expected == "original_tickers": archive, source, derived, derived_raw = stopped.value
                    break
                _require(_access(value) is state, "factory"); _watch(state)
                encoded = canonical_json({"schema": SCHEMA + "-record", "role": role, "origin": origin,
                    "producer_record": record, "observation": observation}).encode()
                state["total"] += 1; state["total_bytes"] += len(encoded)
                _require(len(encoded) <= MAX_RECORD_BYTES and state["total"] <= MAX_RECORDS
                    and state["total_bytes"] <= MAX_OUTPUT_BYTES, "bounds")
                state["counts"][role] += 1; sha = hash_bytes(encoded)
                state["chains"][role] = hash_payload([state["chains"].get(role, hash_payload([SCHEMA, role])), sha])
                state["all_chain"] = hash_payload([state["all_chain"], sha])
                _runtime_checkpoint(value, state); yield encoded
                _require(_access(value) is state, "factory"); _watch(state)
        present, unused = _next(state, "components"); _require(not present, "order")
        _require(archive.raw is source[0] and archive.table is source[1] and archive.request_sha256 is source[2]
            and canonical_json(derived.metadata()).encode() == state["master_metadata"]
            and hash_bytes(canonical_json(derived.to_payload()).encode()) == state["index_sha256"], "changed")
        payload = {"schema": SCHEMA + "-provisional", "status": "provisional_native_identity_obligations_only",
            "policy_sha256": hash_payload(obligation_policy()), "source_context_closure_attested": False,
            "master_metadata": json.loads(state["master_metadata"]), "master_index_sha256": state["index_sha256"],
            "expected_dates_sha256": EXPECTED_DATES_SHA256, "dates": [json.loads(raw) for raw in state["dates"]],
            "master_rows": state["master_rows"], "dated_rows": state["dated_rows"], "dated_report_bytes": state["dated_bytes"],
            "record_counts": dict(sorted(state["counts"].items())), "record_chains": dict(sorted(state["chains"].items())),
            "records": state["total"], "encoded_record_bytes": state["total_bytes"], "all_records_sha256": state["all_chain"],
            "raw_optional_tokens_loaded": False, "authority": authority()}
        state["completion"] = _store_completion(value, state, canonical_json(payload).encode(), sys._getframe())
        _runtime_checkpoint(value, state); finished = True
    except BaseException: _latch(value); raise
    finally:
        if not finished: _latch(value)


def bind_native_identity_obligations(components):
    _registered(); _runtime_begin(components); watch = _created(components)
    value = object.__new__(NativeIdentityObligations); anchor = components, object()
    object.__setattr__(value, "_anchor", anchor); object.__setattr__(value, "_identity", anchor)
    state = {"failed": False, "watches": {"components": watch}, "dates": [], "master_rows": 0,
        "dated_rows": 0, "dated_bytes": 0, "total": 0, "total_bytes": 0,
        "counts": Counter(), "chains": {}, "all_chain": None}
    del watch
    _runtime_issue(value, anchor, state); _access(value); return value


def _runtime_registry():
    original = None; started = failed = attempted = False; signature = None; exposed = False; source = None
    error, getframe = NativeIdentityObligationRefusal, sys._getframe
    build_code, access_code, start_code, iterate_code = _BUILD_CODE, _access.__code__, _START_CODE, _ITERATE_CODE
    issued_mirror, failed_mirror, started_mirror = _ISSUED, _FAILED, _STARTED
    def refuse(code): raise error("REFUSED: " + code)
    def fail(value):
        nonlocal failed
        if original is not None and original[0] is value:
            failed = True; original[3]["failed"] = True; failed_mirror.add(id(value))
    def mirror():
        if original is None:
            if issued_mirror or failed_mirror or started_mirror: refuse("changed")
            return
        value, anchor, token, state, frame = original
        if not (len(issued_mirror) == 1 and issued_mirror.get(id(value)) is token
                and all(type(item) is int for item in failed_mirror | started_mirror)
                and failed_mirror == ({id(value)} if failed else set())
                and started_mirror == ({id(value)} if started else set())):
            fail(value); refuse("changed")
        if not (frame.f_code is build_code and frame.f_globals is globals()
                and frame.f_locals.get("value") is value and frame.f_locals.get("anchor") is anchor
                and frame.f_locals.get("state") is state): fail(value); refuse("factory")
    def stamp(state):
        # Only bounded provenance/counters, never full source data per row.
        if not (type(state) is dict and type(state.get("dates")) is list
                and all(type(item) is bytes for item in state["dates"])
                and type(state.get("watches")) is dict and type(state.get("counts")) is Counter
                and type(state.get("chains")) is dict): refuse("changed")
        for name in ("master_rows", "dated_rows", "dated_bytes", "total", "total_bytes"):
            if type(state.get(name)) is not int or state[name] < 0: refuse("changed")
        if type(state.get("failed")) is not bool: refuse("changed")
        return (id(state["watches"]), id(state["dates"]), id(state["counts"]), id(state["chains"]),
            state["failed"], state.get("iterator"), state["master_rows"], state["dated_rows"], state["dated_bytes"],
            state["total"], state["total_bytes"], tuple(state["dates"]), tuple(sorted(state["watches"].items())),
            tuple(sorted(state["counts"].items())), tuple(sorted(state["chains"].items())), state["all_chain"],
            state.get("master_metadata"), state.get("index_sha256"), state.get("expected_dates"))
    def begin(components):
        nonlocal attempted, source
        frame = getframe(1)
        if frame.f_code is not build_code or frame.f_globals is not globals() or frame.f_locals.get("components") is not components: refuse("factory")
        if attempted: refuse("bounds")
        attempted, source = True, components
    def issue(value, anchor, state):
        nonlocal original, signature, exposed
        frame = getframe(1)
        if not (frame.f_code is build_code and frame.f_globals is globals()
                and frame.f_locals.get("value") is value and frame.f_locals.get("anchor") is anchor
                and frame.f_locals.get("state") is state and attempted and source is anchor[0]): refuse("factory")
        mirror()
        if original is not None:
            fail(original[0]); refuse("bounds")
        token = value, anchor, object()
        original = value, anchor, token, state, frame
        issued_mirror[id(value)] = token; signature, exposed = stamp(state), True
    def access(value, caller):
        nonlocal exposed
        frame = getframe(1)
        if frame.f_code is not access_code or frame.f_globals is not globals() or frame.f_locals.get("caller") is not caller: refuse("factory")
        mirror()
        if original is None or original[0] is not value: refuse("factory")
        if failed or original[3]["failed"]: refuse("latched")
        if exposed:
            if stamp(original[3]) != signature: fail(value); refuse("changed")
            if caller.f_code is iterate_code: exposed = False
        return original[3]
    def start(value):
        nonlocal started
        frame = getframe(1)
        if frame.f_code is not start_code or frame.f_globals is not globals(): refuse("factory")
        mirror()
        if original is None or original[0] is not value: refuse("factory")
        if failed: refuse("latched")
        if started: fail(value); refuse("started")
        started = True; started_mirror.add(id(value))
    def checkpoint(value, state):
        nonlocal signature, exposed
        frame = getframe(1)
        if not (frame.f_globals is globals() and frame.f_code in (start_code, iterate_code)
                and frame.f_locals.get("self", frame.f_locals.get("value")) is value
                and frame.f_locals.get("state") is state): refuse("factory")
        mirror()
        if original is None or original[0] is not value or original[3] is not state: refuse("factory")
        if failed: refuse("latched")
        signature, exposed = stamp(state), True
    return begin, issue, access, start, fail, checkpoint


def _completion_registry():
    issued = {}; getframe, error = sys._getframe, NativeIdentityObligationRefusal
    iterate_code, summary_code = _ITERATE_CODE, _SUMMARY_CODE
    def store(value, state, raw, frame):
        caller = getframe(1)
        if not (caller is frame and frame.f_code is iterate_code and frame.f_globals is globals()
                and frame.f_locals.get("value") is value and frame.f_locals.get("state") is state
                and id(value) not in issued): raise error("REFUSED: factory")
        row = value, state, raw; issued[id(value)] = row
        return row
    def lookup(value):
        caller = getframe(1)
        if caller.f_code is not summary_code or caller.f_globals is not globals(): raise error("REFUSED: factory")
        return issued.get(id(value))
    return store, lookup





def _freeze_constant(value):
    if type(value) is dict: return tuple((key, _freeze_constant(item)) for key, item in sorted(value.items()))
    if type(value) in (set, frozenset): return tuple(sorted(_freeze_constant(item) for item in value))
    if type(value) in (tuple, list): return tuple(_freeze_constant(item) for item in value)
    _require(type(value) in (str, int, bool, type(None)), "changed")
    return type(value), value


def _install_boundaries():
    namespace = globals(); check = check_code = None; bodies = []
    latch, error_class = _latch, NativeIdentityObligationRefusal
    def wrap(function, method):
        bodies.append((function, function.__code__))
        def boundary(*args, **kwargs):
            try:
                if check.__code__ is not check_code: raise error_class("REFUSED: changed")
                check(); return function(*args, **kwargs)
            except BaseException:
                if method and args: latch(args[0])
                raise
        boundary.__name__ = function.__name__
        return boundary
    for name in ("iter_private_records", "provisional_summary", "provisional_sha256", "require_actual_input"):
        original = NativeIdentityObligations.__dict__[name]
        setattr(NativeIdentityObligations, name, property(wrap(original.fget, True)) if isinstance(original, property) else wrap(original, True))
    namespace["bind_native_identity_obligations"] = wrap(bind_native_identity_obligations, False)
    names = tuple(name for name in namespace if not name.startswith("__"))
    objects = tuple((name, namespace[name]) for name in names)
    functions = tuple((item, item.__code__) for unused, item in objects if type(item) is FunctionType) + tuple(bodies)
    dependency_functions = tuple((owner, name, item, item.__code__)
        for owner in (master, identity, venue) for name, item in tuple(vars(owner).items()) if type(item) is FunctionType)
    constants = tuple((owner, name, getattr(owner, name), _freeze_constant(getattr(owner, name))) for owner, name in (
        (master, "MAXIMUM_ROWS"), (master, "MAXIMUM_ARCHIVE_BYTES"), (master, "MAXIMUM_CSV_BYTES"),
        (master, "MAXIMUM_FIELD_CHARACTERS"), (master, "_REQUIRED"), (master, "_KNOWN"), (master, "_ALIASES"),
        (master, "PROTOCOL_SHA256"), (identity, "ROW_FIELDS"), (identity, "_KNOWN"),
        (identity, "EXPECTED_DATES"), (identity, "MAXIMUM_ROWS"), (identity, "MAXIMUM_TOTAL_BYTES"),
        (identity, "MAXIMUM_DATE_REPORT_BYTES"), (identity, "MAXIMUM_PAGES_PER_PANEL"),
        (identity, "MAXIMUM_PAGE_ROWS"), (identity, "MAXIMUM_RESPONSE_BYTES"),
        (venue, "VENUES"), (venue, "NONLISTING")))
    classes = (NativeIdentityObligations, master.CapturedSharadarMasterArchive, identity.CompositeNativeIndex, identity.DatedIdentityQualification)
    methods = tuple((cls, name, item, item.fget if isinstance(item, property) else item,
        getattr(item.fget if isinstance(item, property) else item, "__code__", None))
        for cls in classes for name, item in cls.__dict__.items() if isinstance(item, property) or type(item) is FunctionType)
    small = tuple((owner, name, getattr(owner, name)) for owner, name in ((json, "loads"), (json, "dumps"),
        (sys, "_getframe"), (Counter, "__init__"), (Counter, "__missing__"), (Counter, "update")))
    def check():
        if not (namespace.get("_registered") is check and all(namespace.get(name) is item for name, item in objects)
            and all(function.__code__ is code for function, code in functions)
            and all(getattr(owner, name) is item and item.__code__ is code for owner, name, item, code in dependency_functions)
            and all(getattr(owner, name) is item and _freeze_constant(item) == frozen for owner, name, item, frozen in constants)
            and all(getattr(owner, name) is item for owner, name, item in small)
            and all(cls.__dict__.get(name) is item and getattr(function, "__code__", None) is code for cls, name, item, function, code in methods)):
            raise error_class("REFUSED: changed")
    check_code = check.__code__
    return check


_BUILD_CODE, _ITERATE_CODE = bind_native_identity_obligations.__code__, _iterate.__code__
_SUMMARY_CODE, _START_CODE = NativeIdentityObligations.provisional_summary.__code__, NativeIdentityObligations.iter_private_records.__code__
_INPUT_CODE = NativeIdentityObligations.require_actual_input.__code__
_runtime_begin, _runtime_issue, _runtime_state, _runtime_start, _runtime_fail, _runtime_checkpoint = _runtime_registry()
_store_completion, _lookup_completion = _completion_registry()
_registered = _install_boundaries()
