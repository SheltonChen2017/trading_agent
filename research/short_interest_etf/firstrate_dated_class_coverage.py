"""Private coverage of exact dated class candidates from the original USB join."""
from __future__ import annotations

import json
import re

from data.hashing import canonical_json, hash_bytes
import research.short_interest_etf.firstrate_native_candidates as candidates
import research.short_interest_etf.firstrate_short_interest_inspection as inspection


SCHEMA = "si-firstrate-dated-class-coverage-v1"
SCOPE = "literal_label_exact_date_native_share_class_candidates_only"
_ROLE_FIELDS = (
    "rows", "exact_dated_class_candidate_rows", "distinct_exact_dated_class_candidates",
    "quarantined_USB_rows", "dated_identity_unobserved_rows",
    "dated_identity_ambiguous_rows", "other_dated_identity_refused_rows",
)
_ROW_CLASSES = (
    "exact_dated_class_candidate_rows", "quarantined_USB_rows",
    "dated_identity_unobserved_rows", "dated_identity_ambiguous_rows",
    "other_dated_identity_refused_rows",
)
_AMBIGUOUS = frozenset((
    "exact_dated_label_identity_ambiguous", "duplicate_dated_label_all_peers",
    "duplicate_dated_composite_all_peers", "duplicate_dated_class_all_peers",
    "dated_native_class_conflict_all_peers",
))
_DISPOSITIONS = {
    "exact": "exact_label_date_candidate_missing_count",
    "refused": "candidate_refused",
}


class FirstRateDatedCoverageRefusal(ValueError):
    """Fixed messages for the private coverage projection."""


def _require(value, code):
    if not value:
        raise FirstRateDatedCoverageRefusal("REFUSED: " + code)


def coverage_authority():
    return {
        "dated_class_candidate_observation_only": True,
        "full_primary_year_comparison_only": True,
        "vendor_label_identity_verified": False,
        "share_class_admitted": False,
        "denominator_admitted": False,
        "source_admitted": False,
        "actual_input_execution_admitted": False,
        "point_in_time_data": False,
        "recovery_reduction_authorized": False,
    }


def validate_coverage_summary(value):
    """Check the fixed private projection before accepting a closed packet."""
    _require(type(value) is dict and set(value) == {
        "schema", "scope", "role_summaries", "source_rows_emitted",
        "source_row_inventory_sha256", "candidate_sha256", "authority",
    } and value["schema"] == SCHEMA and value["scope"] == SCOPE,
        "dated_class_coverage_summary")
    authority = coverage_authority()
    _require(type(value["authority"]) is dict and value["authority"].keys() == authority.keys()
        and all(value["authority"][name] is flag for name, flag in authority.items())
        and all(type(value[key]) is str and re.fullmatch("[0-9a-f]{64}", value[key]) is not None
            for key in ("source_row_inventory_sha256", "candidate_sha256")),
        "dated_class_coverage_summary")
    roles = value["role_summaries"]
    _require(type(roles) is dict and set(roles) == {"full", "year"},
        "dated_class_coverage_summary")
    for role in roles.values():
        _require(type(role) is dict and set(role) == set(_ROLE_FIELDS)
            and all(type(role[name]) is int and 0 <= role[name] <= inspection.MAXIMUM_ROWS
                for name in _ROLE_FIELDS)
            and role["rows"] == sum(role[name] for name in _ROW_CLASSES)
            and (role["exact_dated_class_candidate_rows"] > 0)
                == (role["distinct_exact_dated_class_candidates"] > 0)
            and role["distinct_exact_dated_class_candidates"]
                <= min(role["exact_dated_class_candidate_rows"], candidates.MAX_IDENTITY_ROWS),
            "dated_class_coverage_summary")
    _require(type(value["source_rows_emitted"]) is int
        and value["source_rows_emitted"] == sum(role["rows"] for role in roles.values()),
        "dated_class_coverage_summary")


def _classify(item):
    source = item["first_rate_row"]
    role = source["archive_role"]
    _require((role, item["contribution_role"]) in (
        ("full", "primary_full"), ("year", "comparison_year_only"))
        and item["same_class_count_candidate"] is None and item["class_count_origins"] == []
        and item["vendor_label_identity_verified"] is False
        and item["source_admitted"] is False and item["actual_input_execution_admitted"] is False
        and item["historical_available_at"] is None, "dated_class_coverage_scope")
    native = item["native_candidate"]
    if native is not None:
        _require(item["disposition"] == _DISPOSITIONS["exact"] and not source["quarantine_reasons"]
            and native["query_date"] == source["settlement_date_candidate"]
            and native["share_class_figi"] != native["composite_figi"],
            "dated_class_coverage_scope")
        identity = (native["query_date"], native["provider_security_id"],
                    native["composite_figi"], native["share_class_figi"])
        _require(all(type(part) is str and bool(part) for part in identity), "dated_class_coverage_scope")
        return role, "exact_dated_class_candidate_rows", identity
    _require(item["disposition"] == _DISPOSITIONS["refused"], "dated_class_coverage_scope")
    reasons = item["refusal_reasons"]
    if source["quarantine_reasons"]:
        status = "quarantined_USB_rows"
    elif "exact_dated_label_identity_unobserved" in reasons:
        status = "dated_identity_unobserved_rows"
    elif _AMBIGUOUS.intersection(reasons):
        status = "dated_identity_ambiguous_rows"
    else:
        status = "other_dated_identity_refused_rows"
    return role, status, None


def measure_dated_class_coverage(candidate, *, boundary):
    """Exhaust the original candidate and compare its independently closed totals."""
    _require(type(candidate) is candidates.FirstRateNativeCandidateInventory and callable(boundary),
        "dated_class_coverage_original")
    roles = {name: dict.fromkeys(_ROLE_FIELDS, 0) for name in ("full", "year")}
    role_bits = {"full": 1, "year": 2}
    relation_membership = {}
    emitted = 0
    iterator = candidate.iter_private_candidates()
    try:
        for raw in iterator:
            boundary(emitted)
            _require(type(raw) is bytes, "dated_class_coverage_original")
            role, classification, identity = _classify(json.loads(raw))
            summary = roles[role]
            summary["rows"] += 1
            _require(summary["rows"] <= inspection.MAXIMUM_ROWS, "dated_class_coverage_bounds")
            summary[classification] += 1
            emitted += 1
            if identity is not None:
                bit = role_bits[role]
                prior = relation_membership.get(identity, 0)
                if not prior & bit:
                    relation_membership[identity] = prior | bit
                    _require(len(relation_membership) <= candidates.MAX_IDENTITY_ROWS,
                        "dated_class_coverage_bounds")
                    summary["distinct_exact_dated_class_candidates"] += 1
    finally:
        iterator.close()

    original = candidate.private_summary()
    _require(original["native_input_pins"]["class_reference_sha256"] is None,
        "dated_class_coverage_scope")
    _require(original["source_rows_emitted"] == emitted
        and original["full_primary_year_comparison_only"] is True
        and original["candidate_dispositions"].get("exact_label_date_and_count_candidate", 0) == 0
        and original["candidate_dispositions"].get(_DISPOSITIONS["exact"], 0)
            == sum(role["exact_dated_class_candidate_rows"] for role in roles.values())
        and original["candidate_dispositions"].get(_DISPOSITIONS["refused"], 0)
            == sum(role["rows"] - role["exact_dated_class_candidate_rows"] for role in roles.values())
        and all(roles[name]["rows"] == original["per_role_source_counts"][name]["rows"]
            and roles[name]["quarantined_USB_rows"] == original["per_role_source_counts"][name]["quarantined_rows"]
            for name in roles), "dated_class_coverage_conservation")
    value = {
        "schema": SCHEMA, "scope": SCOPE, "role_summaries": roles,
        "source_rows_emitted": emitted,
        "source_row_inventory_sha256": original["source_row_inventory_sha256"],
        "candidate_sha256": hash_bytes(canonical_json(original).encode()),
        "authority": coverage_authority(),
    }
    validate_coverage_summary(value)
    boundary(emitted)
    return value
