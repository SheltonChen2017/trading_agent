"""Synthetic source-bound regression tests for the versioned ingestion paths."""
from __future__ import annotations

import dataclasses

import pytest

from research.analyst_revisions_v2 import ingestion_v2 as v2
from research.analyst_revisions_v2 import normalization as legacy_normalization
from research.analyst_revisions_v2 import production_input_pipeline as legacy_production
from research.analyst_revisions_v2 import ratings_ingest as legacy_ingest
from research.analyst_revisions_v2.accepted_risk_input_pair import MassiveSourceRole
from research.analyst_revisions_v2.snapshot import load_verified_snapshot

from ._helpers import CODE_HASH, COMMIT, CONFIG_HASH, FIXED_VERIFIED_AT, raw_row, write_snapshot
from .test_production_input_pipeline import _authority, _pair, _rating_row as production_row
from .test_ratings_ingest_and_ontology import _benzinga_snapshot, _rating_row as benzinga_row


@pytest.mark.parametrize("timestamp", [
    "9999-12-31T23:59:59-01:00",
    "0001-01-01T00:00:00+01:00",
])
def test_benzinga_snapshot_versions_refuse_one_utc_overflow_without_losing_valid_row(
    tmp_path, timestamp,
):
    snapshot = _benzinga_snapshot(tmp_path / "snapshot", [
        benzinga_row("overflow", last_updated=timestamp),
        benzinga_row("valid", last_updated="2020-01-02T09:31:02-05:00"),
    ])
    with pytest.raises(OverflowError):
        legacy_ingest.audit_benzinga_snapshot(snapshot)
    audit = v2.audit_benzinga_snapshot(snapshot)
    assert audit.schema == v2.BENZINGA_INGEST_AUDIT_V2
    assert [row.provider_event_id for row in audit.records] == ["valid"]
    assert audit.records[0].last_updated_at == "2020-01-02T14:31:02.000000Z"
    assert [row.provider_event_id for row in audit.refusals] == ["overflow"]
    assert audit.refusals[0].reason is legacy_ingest.RatingsIngestRefusalReason.INVALID_LAST_UPDATED
    assert v2.revalidate_benzinga_ingest_audit(audit) is audit
    with pytest.raises(legacy_ingest.RatingsIngestError, match="not source-derived"):
        v2.revalidate_benzinga_ingest_audit(dataclasses.replace(audit, refusals=()))
    with pytest.raises(legacy_ingest.RatingsIngestError, match="BenzingaIngestAudit"):
        legacy_ingest.revalidate_benzinga_ingest_audit(audit)


def test_benzinga_revalidation_rejects_equal_untyped_rating_action(tmp_path):
    snapshot = _benzinga_snapshot(tmp_path / "snapshot", [benzinga_row("valid")])
    audit = v2.audit_benzinga_snapshot(snapshot)
    record = dataclasses.replace(audit.records[0])
    object.__setattr__(record, "action", record.action.value)
    tampered = dataclasses.replace(audit, records=(record,))
    assert tampered == audit
    with pytest.raises(legacy_ingest.RatingsIngestError, match="must be a RatingAction"):
        v2.revalidate_benzinga_ingest_audit(tampered)


def test_benzinga_revalidation_rejects_equal_untyped_refusal_reason(tmp_path):
    snapshot = _benzinga_snapshot(tmp_path / "snapshot", [
        benzinga_row("invalid", last_updated="invalid"),
    ])
    audit = v2.audit_benzinga_snapshot(snapshot)
    refusal = dataclasses.replace(audit.refusals[0])
    object.__setattr__(refusal, "reason", refusal.reason.value)
    tampered = dataclasses.replace(audit, refusals=(refusal,))
    assert tampered == audit
    with pytest.raises(legacy_ingest.RatingsIngestError, match="refusal reason has the wrong type"):
        v2.revalidate_benzinga_ingest_audit(tampered)


def test_benzinga_refusal_precedence_matches_audit_contract(tmp_path):
    rows = [
        benzinga_row("dup", last_updated="9999-12-31T23:59:59-01:00"),
        benzinga_row("dup"),
    ]
    duplicate = _benzinga_snapshot(tmp_path / "duplicate", rows)
    result = v2.audit_benzinga_snapshot(duplicate)
    assert not result.records
    assert [item.reason for item in result.refusals] == [
        legacy_ingest.RatingsIngestRefusalReason.CONFLICTING_PROVIDER_EVENT_VERSION,
    ] * 2

    pre2013 = _benzinga_snapshot(tmp_path / "pre2013", [
        benzinga_row("old", year=2012, last_updated="9999-12-31T23:59:59-01:00"),
    ], year=2012)
    result = v2.audit_benzinga_snapshot(pre2013)
    assert result.refusals[0].reason is (
        legacy_ingest.RatingsIngestRefusalReason.PROVIDER_BACKFILL_SEMANTICS_UNVERIFIED_PRE_2013
    )


def test_unrelated_ingest_overflow_propagates(tmp_path, monkeypatch):
    snapshot = _benzinga_snapshot(tmp_path / "snapshot", [benzinga_row("valid")])

    def internal_defect(_):
        raise OverflowError("synthetic internal defect outside timestamp parsing")

    monkeypatch.setattr(v2, "_validate_optional_provider_fields", internal_defect)
    with pytest.raises(OverflowError, match="outside timestamp"):
        v2.audit_benzinga_snapshot(snapshot)


def _normalization_census(root, rows):
    write_snapshot(root, rows_by_year={2020: rows})
    snapshot = load_verified_snapshot(root, verified_at=FIXED_VERIFIED_AT)
    provenance = legacy_normalization.NormalizationProvenance.create(
        snapshot=snapshot,
        normalizer_config_sha256=CONFIG_HASH,
        normalizer_code_sha256=CODE_HASH,
        evidence_epoch_id="ingestion-v2-fixture",
        build_recipe_id="ingestion-v2-fixture",
        producing_commit=COMMIT,
    )
    return snapshot, provenance


@pytest.mark.parametrize(("kind", "sequence", "previous"), [
    ([], 0, None),
    ({"kind": "correction"}, 1, "prior"),
    ("correction", 0, None),
    ("withdrawal", 0, None),
    ("original", 1, "prior"),
    ("original", True, None),
    ("correction", 1, {"id": "prior"}),
    ("tombstone", 1, ""),
    ("correction", 1, "provider-version-bad"),
])
def test_versioned_normalization_derives_only_reproducible_invalid_lineage_refusals(
    tmp_path, kind, sequence, previous,
):
    row = raw_row(2020, "bad")
    row.update(
        revision_kind=kind,
        revision_sequence=sequence,
        supersedes_event_version_id=previous,
        identity_mapping_status="ambiguous",
    )
    snapshot, provenance = _normalization_census(tmp_path / "snapshot", [row])
    result = v2.build_normalization_refusal_census(snapshot, provenance=provenance)
    assert result.schema == v2.NORMALIZATION_REFUSAL_CENSUS_V2
    assert len(result.refusals) == 1
    assert result.refusals[0].source_locator == snapshot.source_locators[0]
    assert result.refusals[0].reason is legacy_normalization.RefusalReason.INVALID_PROVIDER_LINEAGE
    assert v2.revalidate_normalization_refusal_census(result) is result
    with pytest.raises(legacy_normalization.NormalizationContractError, match="not source-derived"):
        v2.revalidate_normalization_refusal_census(dataclasses.replace(result, refusals=()))


def test_normalization_keeps_precedence_and_canonical_event_access_closed(tmp_path):
    row = raw_row(2020, "missing-event")
    row.pop("provider_event_id")
    row.update(revision_kind=[], revision_sequence=0)
    snapshot, provenance = _normalization_census(tmp_path / "snapshot", [row])
    result = v2.build_normalization_refusal_census(snapshot, provenance=provenance)
    assert result.refusals[0].reason is legacy_normalization.RefusalReason.MISSING_PROVIDER_EVENT_ID

    legal = raw_row(2020, "legal")
    legal.update(revision_kind="correction", revision_sequence=1, supersedes_event_version_id="previous-1")
    snapshot, provenance = _normalization_census(tmp_path / "canonical", [legal])
    with pytest.raises(legacy_normalization.NormalizationContractError, match="zero-access"):
        v2.build_normalization_refusal_census(snapshot, provenance=provenance)


def test_normalization_revalidation_rejects_equal_untyped_refusal_reason(tmp_path):
    row = raw_row(2020, "missing-event")
    row.pop("provider_event_id")
    snapshot, provenance = _normalization_census(tmp_path / "snapshot", [row])
    result = v2.build_normalization_refusal_census(snapshot, provenance=provenance)
    refusal = legacy_normalization.NormalizationRefusal.from_record(
        result.refusals[0].to_record()
    )
    object.__setattr__(refusal, "reason", refusal.reason.value)
    tampered = dataclasses.replace(result, refusals=(refusal,))
    assert tampered == result
    with pytest.raises(legacy_normalization.NormalizationContractError, match="not source-derived"):
        v2.revalidate_normalization_refusal_census(tampered)


def test_positive_sequence_tombstone_uses_normal_refusal_precedence(tmp_path):
    row = raw_row(2020, "tombstone")
    row.update(
        revision_kind="tombstone",
        revision_sequence=2,
        supersedes_event_version_id="previous-1",
        identity_mapping_status="ambiguous",
    )
    snapshot, provenance = _normalization_census(tmp_path / "snapshot", [row])
    result = v2.build_normalization_refusal_census(snapshot, provenance=provenance)
    assert result.refusals[0].reason is legacy_normalization.RefusalReason.AMBIGUOUS_IDENTITY_MAPPING


@pytest.mark.parametrize("arm", list(legacy_production.SignalArm))
def test_production_version_matches_frozen_admissions_for_valid_inputs(arm):
    authority = _authority()
    original = legacy_production.build_production_input_batch(authority, signal_arm=arm)
    corrected = v2.build_production_input_batch(authority, signal_arm=arm)
    assert corrected.schema == v2.PRODUCTION_INPUT_BATCH_V2
    assert corrected.admissions == original.admissions
    assert corrected.normalized_rows == original.normalized_rows
    assert corrected.directional_candidate_count == original.directional_candidate_count
    assert corrected.batch_sha256 != original.batch_sha256
    assert v2.revalidate_production_input_batch(corrected) is corrected
    with pytest.raises(legacy_production.ProductionInputError, match="not source-derived"):
        v2.revalidate_production_input_batch(dataclasses.replace(corrected, admissions=()))
    with pytest.raises(legacy_production.ProductionInputError, match="exact built type"):
        legacy_production.require_production_input_batch(corrected)


@pytest.mark.parametrize("timestamp", ["9999-12-31T23:59:59-01:00", "0001-01-01T00:00:00+01:00"])
def test_production_batch_localizes_overflow_to_named_row_refusal(timestamp):
    authority = _authority(_pair(ratings=[
        production_row("rating-up"),
        production_row("overflow", last_updated=timestamp),
    ]), rows=())
    arm = legacy_production.SignalArm.CURRENT_VINTAGE
    with pytest.raises(OverflowError):
        legacy_production.build_production_input_batch(authority, signal_arm=arm)
    batch = v2.build_production_input_batch(authority, signal_arm=arm)
    assert len(batch.admissions) == len(authority.pair.rows)
    valid, overflow = [item for item in batch.admissions if item.source_role is MassiveSourceRole.ANALYST_RATINGS]
    assert valid.disposition is not legacy_production.AdmissionDisposition.INVALID_RATING_ROW
    assert overflow.disposition is legacy_production.AdmissionDisposition.INVALID_RATING_ROW
    assert overflow.potential_directional
    assert v2.revalidate_production_input_batch(batch) is batch


def test_production_revalidation_recomputes_nested_typed_rows_from_source():
    authority = _authority()
    batch = v2.build_production_input_batch(
        authority, signal_arm=legacy_production.SignalArm.CURRENT_VINTAGE,
    )
    row = batch.normalized_rows[0]
    # Preserve terminal_sha256 while corrupting the row it purports to bind.
    object.__setattr__(row, "historical_ticker", "ZZZ")
    with pytest.raises(legacy_production.ProductionInputError):
        v2.revalidate_production_input_batch(batch)


def test_production_batch_does_not_demote_unrelated_parser_overflow(monkeypatch):
    authority = _authority()

    def unrelated(_row, _key):
        raise OverflowError("synthetic downstream selector failure")

    monkeypatch.setattr(v2, "_required_text_value", unrelated)
    with pytest.raises(OverflowError, match="selector failure"):
        v2.build_production_input_batch(
            authority, signal_arm=legacy_production.SignalArm.CURRENT_VINTAGE,
        )
