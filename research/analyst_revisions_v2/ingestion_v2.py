"""Versioned offline Analyst row ingestion.

The V2 entrypoints accept existing verified source objects and recompute
dispositions. Verification of snapshots rereads their bound local artifacts.
The production entrypoint reuses the frozen evidence authority checks and
adds no acquisition path or authority.
Frozen readers, result schemas, and operation source pins remain unchanged.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime
from typing import Any, ClassVar, Mapping

from .accepted_risk_input_pair import (
    AcceptedRiskSourceRow,
    MassiveSourceRole,
    _normalize_explicit_offset_timestamp,
)
from .canonical import (
    CanonicalEvidenceError,
    canonical_json_bytes,
    decode_utf8,
    format_utc_timestamp,
    parse_date,
    parse_utc_timestamp,
    require_identifier,
    require_ticker,
    sha256_bytes,
    strict_json_loads,
)
from .contracts import RevisionKind
from .evidence import SourceRowLocator
from .normalization import (
    ACCEPTED_EVENT_ZERO_ACCESS_REASON,
    NormalizationContractError,
    NormalizationProvenance,
    NormalizationRefusal,
    RefusalReason,
    _missing_text,
    compute_build_recipe_sha256,
)
from .production_input_pipeline import (
    AdmissionDisposition,
    EvidenceSourceBinding,
    EvidenceSourceKind,
    NormalizedPreOutcomeRow,
    ProductionEvidenceAuthority,
    ProductionInputError,
    ProductionRowEvidence,
    RowAdmission,
    SignalArm,
    _DIRECTIONAL_ACTIONS,
    _KNOWN_RATING_ACTIONS,
    _RATING_PROVIDER_FIELDS,
    _TARGET_ONLY_ACTION,
    _ParsedRatingRow,
    _RatingRowRefusal,
    _admit_directional_rating,
    _optional_text_value,
    _potential_directional_action,
    _rating_action_is_missing,
    _required_identifier_value,
    _required_text_value,
    _row_admission,
    _source_map,
    _validate_optional_rating_values,
    require_production_evidence_authority,
)
from .production_input_pipeline import _UNSUPPORTED_DOCUMENTED_ACTIONS as _PRODUCTION_UNSUPPORTED_ACTIONS
from .provider_history import classify_provider_era
from .ratings_ingest import (
    BENZINGA_INGEST_AUDIT_SCHEMA,
    BENZINGA_PROVIDER_CONTRACT_ID,
    BENZINGA_PROVIDER_CONTRACT_SHA256,
    BenzingaIngestAudit,
    BenzingaRatingRecord,
    RatingAction,
    RatingsIngestError,
    RatingsIngestRefusal,
    RatingsIngestRefusalReason,
    _ACTION_MAP,
    _ROW_FIELDS,
    _UNSUPPORTED_DOCUMENTED_ACTIONS,
    _RowRefusal,
    _candidate_event_id,
    _optional_text,
    _provider_version_id,
    _required_identifier,
    _validate_optional_provider_fields,
)
from .ratings_ingest import _rating_action_is_missing as _ingest_action_is_missing
from .snapshot import VerifiedSnapshot, VerifiedSourceRow, revalidate_verified_snapshot

BENZINGA_INGEST_AUDIT_V2 = "arv2-benzinga-ingest-audit-v2"
NORMALIZATION_REFUSAL_CENSUS_V2 = "arv2-normalization-refusal-census-v2"
PRODUCTION_INPUT_BATCH_V2 = "arv2-production-pre-outcome-batch-v2"


def _versioned_digest(schema: str, digest: str) -> str:
    return sha256_bytes(canonical_json_bytes({"schema": schema, "content_sha256": digest}))


@dataclass(frozen=True)
class BenzingaIngestAuditV2:
    schema: ClassVar[str] = BENZINGA_INGEST_AUDIT_V2
    snapshot: VerifiedSnapshot
    records: tuple[BenzingaRatingRecord, ...]
    refusals: tuple[RatingsIngestRefusal, ...]
    audit_sha256: str


def _parse_ingest_timestamp(value: object) -> str:
    if type(value) is not str or not value or value != value.strip():
        raise _RowRefusal(RatingsIngestRefusalReason.INVALID_LAST_UPDATED)
    text = value[:-1] + "+00:00" if value.endswith("Z") else value
    try:
        parsed = datetime.fromisoformat(text)
        return format_utc_timestamp(parsed)
    except (ValueError, OverflowError) as exc:
        raise _RowRefusal(RatingsIngestRefusalReason.INVALID_LAST_UPDATED) from exc


def _parse_ingest_row(source_row: VerifiedSourceRow) -> BenzingaRatingRecord:
    record = source_row.parsed_record()
    if source_row.locator.partition_year < 2013:
        raise _RowRefusal(
            RatingsIngestRefusalReason.PROVIDER_BACKFILL_SEMANTICS_UNVERIFIED_PRE_2013
        )
    if not set(record).issubset(_ROW_FIELDS) or "event_year" not in record:
        raise _RowRefusal(RatingsIngestRefusalReason.UNSUPPORTED_PROVIDER_SCHEMA)
    _validate_optional_provider_fields(record)
    event_id = _required_identifier(
        record,
        "benzinga_id",
        RatingsIngestRefusalReason.MISSING_PROVIDER_EVENT_ID,
    )
    firm_id = _required_identifier(
        record,
        "benzinga_firm_id",
        RatingsIngestRefusalReason.MISSING_PROVIDER_FIRM_ID,
    )
    # The canonical record enforces a 256-character bound on these text
    # fields, so the per-row screen must use the same bound: a wider
    # screen let an over-long provider value escape the _RowRefusal
    # handler during record construction and halt the whole census.
    firm_name = _optional_text(record, "firm", maximum_length=256)
    if firm_name is None:
        raise _RowRefusal(RatingsIngestRefusalReason.MISSING_FIRM_NAME)
    analyst_id = _optional_text(record, "benzinga_analyst_id")
    if analyst_id is not None:
        try:
            require_identifier(analyst_id, "benzinga_analyst_id")
        except CanonicalEvidenceError as exc:
            raise _RowRefusal(
                RatingsIngestRefusalReason.INVALID_PROVIDER_FIELD
            ) from exc

    raw_date = record.get("date")
    try:
        action_date = parse_date(raw_date, "date")
    except CanonicalEvidenceError as exc:
        raise _RowRefusal(RatingsIngestRefusalReason.INVALID_ACTION_DATE) from exc
    if action_date.year != source_row.locator.partition_year:
        raise _RowRefusal(RatingsIngestRefusalReason.INVALID_ACTION_DATE)
    updated_text = _parse_ingest_timestamp(record.get("last_updated"))
    updated = parse_utc_timestamp(updated_text, "last_updated_at")
    if updated.date() < action_date:
        raise _RowRefusal(RatingsIngestRefusalReason.LAST_UPDATED_BEFORE_ACTION)
    try:
        ticker = require_ticker(record.get("ticker"), "ticker")
    except CanonicalEvidenceError as exc:
        raise _RowRefusal(RatingsIngestRefusalReason.INVALID_TICKER) from exc

    raw_action_value = record.get("rating_action")
    raw_action = (
        None
        if _ingest_action_is_missing(raw_action_value)
        else _optional_text(record, "rating_action")
    )
    price_target_action = _optional_text(
        record, "price_target_action", maximum_length=256
    )
    if raw_action is None:
        if price_target_action is None:
            raise _RowRefusal(RatingsIngestRefusalReason.MISSING_RATING_ACTION)
        action = RatingAction.TARGET_ONLY
    else:
        if raw_action in _UNSUPPORTED_DOCUMENTED_ACTIONS:
            raise _RowRefusal(RatingsIngestRefusalReason.UNSUPPORTED_RATING_ACTION)
        try:
            action = _ACTION_MAP[raw_action]
        except KeyError as exc:
            raise _RowRefusal(
                RatingsIngestRefusalReason.UNSUPPORTED_RATING_ACTION
            ) from exc

    current = _optional_text(record, "rating", maximum_length=256)
    previous = _optional_text(record, "previous_rating", maximum_length=256)
    if action in {
        RatingAction.UPGRADE,
        RatingAction.DOWNGRADE,
        RatingAction.INITIATION,
        RatingAction.RESUMPTION,
        RatingAction.REITERATION,
        RatingAction.MAINTAIN,
    } and current is None:
        raise _RowRefusal(RatingsIngestRefusalReason.MISSING_CURRENT_RATING)
    if action in (RatingAction.UPGRADE, RatingAction.DOWNGRADE):
        if previous is None:
            raise _RowRefusal(RatingsIngestRefusalReason.MISSING_PREVIOUS_RATING)
        if current is not None and current.casefold() == previous.casefold():
            raise _RowRefusal(
                RatingsIngestRefusalReason.INCONSISTENT_RATING_TRANSITION
            )

    return BenzingaRatingRecord(
        source_locator=source_row.locator,
        provider_event_id=event_id,
        provider_version_id=_provider_version_id(source_row.locator),
        provider_firm_id=firm_id,
        provider_analyst_id=analyst_id,
        raw_firm_name=firm_name,
        raw_analyst_name=_optional_text(record, "analyst", maximum_length=256),
        action=action,
        action_date=action_date.isoformat(),
        raw_event_time=_optional_text(record, "time"),
        last_updated_at=updated_text,
        conservative_public_date=max(action_date, updated.date()).isoformat(),
        historical_ticker=ticker,
        current_rating=current,
        previous_rating=previous,
        price_target_action=price_target_action,
    )


def audit_benzinga_snapshot(snapshot: VerifiedSnapshot) -> BenzingaIngestAuditV2:
    """Produce an exhaustive structural audit without accessing outcomes."""
    if type(snapshot) is not VerifiedSnapshot:
        raise RatingsIngestError("Benzinga ingest requires a VerifiedSnapshot")
    revalidate_verified_snapshot(snapshot)
    if snapshot.provider_contract_id != BENZINGA_PROVIDER_CONTRACT_ID:
        raise RatingsIngestError("snapshot uses the wrong provider contract ID")
    if snapshot.provider_contract_sha256 != BENZINGA_PROVIDER_CONTRACT_SHA256:
        raise RatingsIngestError("snapshot uses the wrong provider contract hash")

    parsed: dict[SourceRowLocator, BenzingaRatingRecord] = {}
    refused: dict[SourceRowLocator, RatingsIngestRefusal] = {}
    candidate_ids: dict[SourceRowLocator, str | None] = {}
    for source_row in snapshot.rows:
        candidate_id = _candidate_event_id(source_row)
        candidate_ids[source_row.locator] = candidate_id
        try:
            parsed[source_row.locator] = _parse_ingest_row(source_row)
        except _RowRefusal as exc:
            refused[source_row.locator] = RatingsIngestRefusal.create(
                source_locator=source_row.locator,
                provider_event_id=candidate_id,
                reason=exc.reason,
            )

    locators_by_event: dict[str, list[SourceRowLocator]] = defaultdict(list)
    for locator, event_id in candidate_ids.items():
        if event_id is not None:
            locators_by_event[event_id].append(locator)
    for event_id, locators in locators_by_event.items():
        if len(locators) <= 1:
            continue
        versions = {_provider_version_id(locator) for locator in locators}
        reason = (
            RatingsIngestRefusalReason.DUPLICATE_PROVIDER_EVENT_ID
            if len(versions) == 1
            else RatingsIngestRefusalReason.CONFLICTING_PROVIDER_EVENT_VERSION
        )
        for locator in locators:
            existing = refused.get(locator)
            if existing is not None and existing.reason is (
                RatingsIngestRefusalReason.PROVIDER_BACKFILL_SEMANTICS_UNVERIFIED_PRE_2013
            ):
                continue
            parsed.pop(locator, None)
            refused[locator] = RatingsIngestRefusal.create(
                source_locator=locator,
                provider_event_id=event_id,
                reason=reason,
            )

    verified_census = BenzingaIngestAudit(
        schema=BENZINGA_INGEST_AUDIT_SCHEMA,
        snapshot=snapshot,
        records=tuple(
            parsed[locator]
            for locator in sorted(parsed, key=lambda item: item.sort_key)
        ),
        refusals=tuple(
            refused[locator]
            for locator in sorted(refused, key=lambda item: item.sort_key)
        ),
    )
    return BenzingaIngestAuditV2(
        snapshot=verified_census.snapshot,
        records=verified_census.records,
        refusals=verified_census.refusals,
        audit_sha256=_versioned_digest(BENZINGA_INGEST_AUDIT_V2, verified_census.audit_sha256),
    )

def revalidate_benzinga_ingest_audit(audit: BenzingaIngestAuditV2) -> BenzingaIngestAuditV2:
    if (
        type(audit) is not BenzingaIngestAuditV2
        or type(audit.audit_sha256) is not str
        or type(audit.records) is not tuple
        or type(audit.refusals) is not tuple
    ):
        raise RatingsIngestError("V2 ingest audit is not source-derived")
    # A string-valued enum and its raw string compare equal. Check the typed
    # terminals before comparing the candidate census with the rebuilt source.
    for record in audit.records:
        if type(record) is not BenzingaRatingRecord:
            raise RatingsIngestError("V2 ingest audit is not source-derived")
        record.__post_init__()
        record.source_locator.__post_init__()
    for refusal in audit.refusals:
        if type(refusal) is not RatingsIngestRefusal:
            raise RatingsIngestError("V2 ingest audit is not source-derived")
        refusal.__post_init__()
        refusal.source_locator.__post_init__()
    if audit_benzinga_snapshot(audit.snapshot) != audit:
        raise RatingsIngestError("V2 ingest audit is not source-derived")
    return audit


@dataclass(frozen=True)
class NormalizationRefusalCensusV2:
    schema: ClassVar[str] = NORMALIZATION_REFUSAL_CENSUS_V2
    snapshot: VerifiedSnapshot
    provenance: NormalizationProvenance
    refusals: tuple[NormalizationRefusal, ...]
    census_sha256: str


def build_normalization_refusal_census(
    snapshot: VerifiedSnapshot, *, provenance: NormalizationProvenance
) -> NormalizationRefusalCensusV2:
    """Derive exact refusals while preserving the canonical-event access stop."""
    revalidate_verified_snapshot(snapshot)
    if type(provenance) is not NormalizationProvenance:
        raise NormalizationContractError("provenance must be a NormalizationProvenance")
    recipe_fields = {
        "normalizer_config_sha256": provenance.normalizer_config_sha256,
        "normalizer_code_sha256": provenance.normalizer_code_sha256,
        "evidence_epoch_id": provenance.evidence_epoch_id,
        "build_recipe_id": provenance.build_recipe_id,
        "producing_commit": provenance.producing_commit,
    }
    recipe = compute_build_recipe_sha256(snapshot=snapshot, **recipe_fields)
    if recipe != provenance.build_recipe_sha256:
        raise NormalizationContractError("build recipe hash is not bound to inputs")
    refusals = []
    for source in sorted(snapshot.rows, key=lambda row: row.locator.sort_key):
        reason = _applicable_refusal_reason(source)
        if reason is None:
            raise NormalizationContractError(ACCEPTED_EVENT_ZERO_ACCESS_REASON)
        refusals.append(NormalizationRefusal.create(
            source_locator=source.locator,
            reason=reason,
            normalizer_config_sha256=provenance.normalizer_config_sha256,
            normalizer_code_sha256=provenance.normalizer_code_sha256,
            producing_commit=provenance.producing_commit,
        ))
    digest = sha256_bytes(canonical_json_bytes({
        "schema": NORMALIZATION_REFUSAL_CENSUS_V2,
        "build_recipe_sha256": recipe,
        "refusals": [refusal.to_record() for refusal in refusals],
        "canonical_event_count": 0,
    }))
    return NormalizationRefusalCensusV2(snapshot, provenance, tuple(refusals), digest)


def revalidate_normalization_refusal_census(
    result: NormalizationRefusalCensusV2,
) -> NormalizationRefusalCensusV2:
    if type(result) is not NormalizationRefusalCensusV2:
        raise NormalizationContractError("normalization requires its exact V2 result type")
    if type(result.census_sha256) is not str or type(result.refusals) is not tuple:
        raise NormalizationContractError("V2 normalization census is not source-derived")
    for refusal in result.refusals:
        if (
            type(refusal) is not NormalizationRefusal
            or type(refusal.reason) is not RefusalReason
            or type(refusal.source_locator) is not SourceRowLocator
        ):
            raise NormalizationContractError("V2 normalization census is not source-derived")
        refusal.source_locator.__post_init__()
    rebuilt = build_normalization_refusal_census(result.snapshot, provenance=result.provenance)
    if rebuilt != result:
        raise NormalizationContractError("V2 normalization census is not source-derived")
    return result


def _invalid_revision_lineage(record: Mapping[str, Any]) -> bool:
    fields = {"revision_sequence", "supersedes_event_version_id", "revision_kind"}
    if not fields.intersection(record):
        return False
    sequence = record.get("revision_sequence")
    supersedes = record.get("supersedes_event_version_id")
    kind = record.get("revision_kind")
    if type(sequence) is not int or sequence < 0 or type(kind) is not str:
        return True
    if kind not in {member.value for member in RevisionKind}:
        return True
    if sequence == 0:
        return kind != RevisionKind.ORIGINAL.value or supersedes is not None
    if kind == RevisionKind.ORIGINAL.value:
        return True
    try:
        require_identifier(supersedes, "supersedes_event_version_id")
    except CanonicalEvidenceError:
        return True
    return supersedes in (record.get("provider_version_id"), record.get("event_version_id"))


def _applicable_refusal_reason(
    source_row: VerifiedSourceRow
) -> RefusalReason | None:
    """Derive the one admissible terminal refusal from authenticated raw data.

    The precedence is deliberate: a row cannot be relabelled with a later,
    more discretionary reason when an earlier objective defect applies.
    Reasons that require provider-specific evidence are admitted only through
    explicit fields in the authenticated raw row; otherwise normalization
    must fail closed instead of inventing an explanation.
    """
    record = source_row.parsed_record()
    era = classify_provider_era(
        f"{source_row.locator.partition_year:04d}-01-01"
    )
    if not era.admissible:
        return RefusalReason.PROVIDER_BACKFILL_SEMANTICS_UNVERIFIED_PRE_2013
    if _missing_text(record, "provider_event_id"):
        return RefusalReason.MISSING_PROVIDER_EVENT_ID
    if _missing_text(record, "provider_version_id") and _missing_text(
        record, "event_version_id"
    ):
        return RefusalReason.MISSING_PROVIDER_VERSION_ID
    if _invalid_revision_lineage(record):
        return RefusalReason.INVALID_PROVIDER_LINEAGE
    identity_status = record.get("identity_mapping_status")
    if identity_status == "ambiguous":
        return RefusalReason.AMBIGUOUS_IDENTITY_MAPPING
    if identity_status == "missing" or any(
        _missing_text(record, key)
        for key in ("issuer_id", "security_id", "share_class_id")
    ):
        return RefusalReason.MISSING_IDENTITY_MAPPING
    if record.get("availability_evidence_status") == "missing":
        return RefusalReason.MISSING_AVAILABILITY_EVIDENCE
    if record.get("rating_ontology_status") == "invalid":
        return RefusalReason.INVALID_RATING_ONTOLOGY
    if record.get("provider_semantics_supported") is False:
        return RefusalReason.UNSUPPORTED_PROVIDER_SEMANTICS
    if record.get("normalization_status") == "invalid_source_row":
        return RefusalReason.INVALID_SOURCE_ROW
    return None


def _parse_rating_row(source: AcceptedRiskSourceRow) -> _ParsedRatingRow:
    try:
        text = decode_utf8(source.raw_row_bytes, "accepted-risk rating row")
        value = strict_json_loads(text, "accepted-risk rating row")
    except CanonicalEvidenceError as exc:
        raise _RatingRowRefusal(AdmissionDisposition.INVALID_RATING_ROW) from exc
    if type(value) is not dict or not set(value).issubset(_RATING_PROVIDER_FIELDS):
        raise _RatingRowRefusal(AdmissionDisposition.UNSUPPORTED_RATING_ROW_SCHEMA)
    # The frozen optional-field parser also parses last_updated. Keep its
    # checks for every other field and validate the original clock below.
    _validate_optional_rating_values({
        key: item for key, item in value.items() if key != "last_updated"
    })
    raw_last_updated = value.get("last_updated")
    normalized_last_updated = None
    if raw_last_updated is not None:
        normalized_last_updated = _normalize_explicit_offset_timestamp(raw_last_updated)
        if normalized_last_updated is None:
            raise _RatingRowRefusal(AdmissionDisposition.INVALID_RATING_ROW)
    event_id = _required_identifier_value(value, "benzinga_id")
    try:
        event_date = parse_date(value.get("date"), "date").isoformat()
        ticker = require_ticker(value.get("ticker"), "ticker")
    except CanonicalEvidenceError as exc:
        raise _RatingRowRefusal(AdmissionDisposition.INVALID_RATING_ROW) from exc
    firm_id = _required_identifier_value(value, "benzinga_firm_id")
    firm_name = _required_text_value(value, "firm")
    raw_action = value.get("rating_action")
    action_missing = _rating_action_is_missing(raw_action)
    if action_missing:
        price_target_action = _optional_text_value(value, "price_target_action")
        if price_target_action is None:
            raise _RatingRowRefusal(AdmissionDisposition.INVALID_RATING_ROW)
        action = _TARGET_ONLY_ACTION
    else:
        action = _required_text_value(value, "rating_action")
    current = _optional_text_value(value, "rating")
    previous = _optional_text_value(value, "previous_rating")
    if (
        event_id != source.provider_event_id
        or event_date != source.event_date
        or ticker != source.current_restated_security_label
        or firm_id != source.firm_label
    ):
        raise _RatingRowRefusal(AdmissionDisposition.INVALID_RATING_ROW)
    if (
        raw_last_updated is not None
        and normalized_last_updated != source.normalized_last_updated_at
    ):
        raise _RatingRowRefusal(AdmissionDisposition.INVALID_RATING_ROW)
    if action in _DIRECTIONAL_ACTIONS and (current is None or previous is None):
        raise _RatingRowRefusal(AdmissionDisposition.INVALID_RATING_ROW)
    if (
        action in _DIRECTIONAL_ACTIONS
        and current is not None
        and previous is not None
        and current.casefold() == previous.casefold()
    ):
        raise _RatingRowRefusal(AdmissionDisposition.INVALID_RATING_ROW)
    if (
        source.normalized_last_updated_at is not None
        and parse_utc_timestamp(
            source.normalized_last_updated_at,
            "normalized_last_updated_at",
        ).date()
        < parse_date(event_date, "event_date")
    ):
        raise _RatingRowRefusal(AdmissionDisposition.INVALID_RATING_ROW)
    return _ParsedRatingRow(
        provider_event_id=event_id,
        event_date=event_date,
        current_restated_ticker=ticker,
        provider_firm_id=firm_id,
        raw_firm_name=firm_name,
        raw_action=action,
        current_label=current,
        previous_label=previous,
    )


def _admit_source_row(
    *,
    source: AcceptedRiskSourceRow,
    evidence: ProductionRowEvidence | None,
    sources: dict[EvidenceSourceKind, EvidenceSourceBinding],
    arm: SignalArm,
) -> RowAdmission:
    eligibility = (
        source.current_view
        if arm is SignalArm.CURRENT_VINTAGE
        else source.censored_view
    )

    def terminal(
        disposition: AdmissionDisposition,
        *,
        potential_directional: bool = False,
    ) -> RowAdmission:
        return _row_admission(
            source=source,
            arm=arm,
            source_disposition=eligibility.disposition,
            disposition=disposition,
            potential_directional=potential_directional,
            evidence=evidence,
        )

    if source.locator.source_role is MassiveSourceRole.CORPORATE_GUIDANCE:
        return terminal(AdmissionDisposition.GUIDANCE_CLOCK_QUARANTINED)
    if source.event_year is not None and source.event_year < 2013:
        return terminal(AdmissionDisposition.PRE_2013_QUARANTINED)
    if not eligibility.included:
        return terminal(AdmissionDisposition.SOURCE_VIEW_EXCLUDED)
    if source.locator.source_role is not MassiveSourceRole.ANALYST_RATINGS:
        return terminal(AdmissionDisposition.NON_RATING_SOURCE_ROLE)
    potential_directional = _potential_directional_action(source)
    try:
        parsed = _parse_rating_row(source)
    except _RatingRowRefusal as exc:
        return terminal(
            exc.disposition,
            potential_directional=potential_directional,
        )
    if parsed.raw_action in _PRODUCTION_UNSUPPORTED_ACTIONS:
        return terminal(
            AdmissionDisposition.UNSUPPORTED_RATING_ACTION,
            potential_directional=True,
        )
    if parsed.raw_action not in _KNOWN_RATING_ACTIONS | {_TARGET_ONLY_ACTION}:
        return terminal(
            AdmissionDisposition.UNKNOWN_RATING_ACTION,
            potential_directional=True,
        )
    if parsed.raw_action not in _DIRECTIONAL_ACTIONS:
        return terminal(AdmissionDisposition.NON_DIRECTIONAL_RATING_ACTION)
    return _admit_directional_rating(
        source=source,
        parsed=parsed,
        evidence=evidence,
        sources=sources,
        arm=arm,
        source_disposition=eligibility.disposition,
    )


@dataclass(frozen=True)
class ProductionInputBatchV2:
    schema: ClassVar[str] = PRODUCTION_INPUT_BATCH_V2
    evidence_authority: ProductionEvidenceAuthority
    signal_arm: SignalArm
    admissions: tuple[RowAdmission, ...]
    batch_sha256: str

    @property
    def normalized_rows(self) -> tuple[NormalizedPreOutcomeRow, ...]:
        return tuple(
            row.normalized_row for row in self.admissions if row.normalized_row is not None
        )

    @property
    def directional_candidate_count(self) -> int:
        return sum(row.potential_directional for row in self.admissions)


def build_production_input_batch(
    authority: ProductionEvidenceAuthority, *, signal_arm: SignalArm
) -> ProductionInputBatchV2:
    """Derive one arm's full census using the frozen evidence revalidator."""
    require_production_evidence_authority(authority)
    if type(signal_arm) is not SignalArm:
        raise ProductionInputError("signal_arm must have exact type")
    evidence_by_locator = {item.locator: item for item in authority.row_evidence}
    sources = _source_map(authority.source_bindings)
    admissions = tuple(
        _admit_source_row(
            source=source,
            evidence=evidence_by_locator.get(source.locator),
            sources=sources,
            arm=signal_arm,
        )
        for source in authority.pair.rows
    )
    digest = sha256_bytes(canonical_json_bytes({
        "schema": PRODUCTION_INPUT_BATCH_V2,
        "evidence_authority_sha256": authority.authority_sha256,
        "signal_arm": signal_arm.value,
        "admissions": [row.terminal_sha256 for row in admissions],
        "production_input_authority": False,
        "outcome_access": False,
    }))
    return ProductionInputBatchV2(authority, signal_arm, admissions, digest)


def revalidate_production_input_batch(batch: ProductionInputBatchV2) -> ProductionInputBatchV2:
    if type(batch) is not ProductionInputBatchV2:
        raise ProductionInputError("input batch requires the exact V2 type")
    if type(batch.batch_sha256) is not str:
        raise ProductionInputError("V2 production input batch is not source-derived")
    if type(batch.admissions) is not tuple or any(
        type(row) is not RowAdmission for row in batch.admissions
    ):
        raise ProductionInputError("V2 batch requires an exact tuple of row admissions")
    for row in batch.admissions:
        row.__post_init__()
        row.source_locator.__post_init__()
        if row.normalized_row is not None:
            row.normalized_row.__post_init__()
            row.normalized_row.source_locator.__post_init__()
    rebuilt = build_production_input_batch(batch.evidence_authority, signal_arm=batch.signal_arm)
    if rebuilt != batch:
        raise ProductionInputError("V2 production input batch is not source-derived")
    return batch
