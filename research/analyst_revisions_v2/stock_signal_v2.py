"""Versioned structural score and diagnostics with corrected effective breadth.

The v1 builder selects breadth directly and its bytes are frozen. This retains
its evidence and contribution traversal with the v2 formula at the calculation
site. The data contracts and all pre-score helpers come from the frozen path.
"""
from __future__ import annotations

import dataclasses
from collections import defaultdict
from decimal import Decimal

from .availability import AvailabilityError, derive_event_availability
from .canonical import canonical_json_bytes, parse_date, parse_utc_timestamp, sha256_bytes
from .firm_ontology import ReviewedFirmRatingOntology
from .formulas import (
    ActivityAwareObservation,
    ActivityObservationState,
    FormulaError,
    IndependentContribution,
    VerifiedAnalystPolicy,
    analyst_decimal_context,
    rating_decay_weight,
    require_verified_analyst_policy,
    robust_activity_group_normalize,
    stock_reliability,
)
from .ratings_ingest import (
    BenzingaIngestAudit,
    DailyRatingContributionCandidate,
    FirmRatingNormalizationResult,
    deduplicate_daily_rating_contributions,
)
from .scoring_v2 import BREADTH_VERSION, independent_evidence_breadth
from .security_master import (
    CombinedRefusalStage,
    IdentityResolvedFirmRatingResult,
    PointInTimeSecurityMaster,
    SecurityIdentityAudit,
    revalidate_identity_resolved_firm_rating_result,
)
from . import stock_signal as historical
from .stock_signal import (
    ELIGIBLE_HISTORY_FIRST_YEAR,
    PROVEN_INELIGIBLE_IDENTITY_REFUSAL_REASONS,
    CanonicalStockContribution,
    CommonEventEvidence,
    DiagnosticChannel,
    DiagnosticState,
    InstitutionMappingEvidence,
    RefusalScope,
    SectorClassificationEvidence,
    SectorNormalizationRecord,
    StockDiagnosticRow,
    StockRawState,
    StockScoreRefusal,
    StockScoreRefusalReason,
    StockScoreRow,
    StockSignalError,
    StructuralStockScoreEvidence,
    UnavailableDiagnostic,
    _decision_context,
    _eligible_universe,
    _evidence_interval_active_as_of,
    _fraction_decimal,
    _interval_contains,
    _refusal,
    _session_age_map,
    _stable_sum,
)

STRUCTURAL_STOCK_SCORE_SCHEMA = "arv2-structural-stock-score-candidate-v2"
STRUCTURAL_STOCK_DIAGNOSTICS_SCHEMA = "arv2-structural-stock-diagnostics-v2"


@dataclasses.dataclass(frozen=True)
class StructuralStockScoreCandidate(historical.StructuralStockScoreCandidate):
    """The same fields and evidence invariants with a new scoring identity."""

    def __post_init__(self):
        if self.schema != STRUCTURAL_STOCK_SCORE_SCHEMA:
            raise StockSignalError("unsupported structural scoring v2 schema")
        historical.StructuralStockScoreCandidate(**{
            field.name: historical.STRUCTURAL_STOCK_SCORE_SCHEMA
            if field.name == "schema" else getattr(self, field.name)
            for field in dataclasses.fields(historical.StructuralStockScoreCandidate)
        })

    def to_record(self):
        return {**super().to_record(), "breadth_version": BREADTH_VERSION}


@dataclasses.dataclass(frozen=True)
class StructuralStockDiagnostics(historical.StructuralStockDiagnostics):
    """Diagnostics tied to a revalidated v2 candidate hash."""

    def __post_init__(self):
        if self.schema != STRUCTURAL_STOCK_DIAGNOSTICS_SCHEMA:
            raise StockSignalError("unsupported structural diagnostics v2 schema")
        historical.StructuralStockDiagnostics(
            schema=historical.STRUCTURAL_STOCK_DIAGNOSTICS_SCHEMA,
            canonical_candidate_sha256=self.canonical_candidate_sha256,
            rows=self.rows,
            unavailable=self.unavailable,
        )

    def to_record(self):
        return {**super().to_record(), "breadth_version": BREADTH_VERSION}


def _versioned_candidate(**fields) -> StructuralStockScoreCandidate:
    prepared = historical._candidate(**fields)
    return StructuralStockScoreCandidate(**{
        field.name: STRUCTURAL_STOCK_SCORE_SCHEMA
        if field.name == "schema" else getattr(prepared, field.name)
        for field in dataclasses.fields(prepared)
    })


def build_structural_stock_score_candidate(
    upstream: IdentityResolvedFirmRatingResult,
    evidence: StructuralStockScoreEvidence,
    *,
    decision_session: str,
    policy: VerifiedAnalystPolicy,
    firm_result: FirmRatingNormalizationResult,
    identity_audit: SecurityIdentityAudit,
    ingest_audit: BenzingaIngestAudit,
    ontology: ReviewedFirmRatingOntology,
    master: PointInTimeSecurityMaster,
) -> StructuralStockScoreCandidate:
    """Build a revalidatable fixture-only PDF stock-score candidate.

    All event timing, security identity, exact rating changes and daily dedupe
    keys are derived inside this function. Caller-supplied age, event session,
    security and economic deltas are never accepted.
    """
    verified_policy = require_verified_analyst_policy(policy)
    revalidate_identity_resolved_firm_rating_result(
        upstream,
        firm_result=firm_result,
        identity_audit=identity_audit,
        ingest_audit=ingest_audit,
        ontology=ontology,
        master=master,
    )
    if type(evidence) is not StructuralStockScoreEvidence:
        raise StockSignalError("score evidence must be exact structural evidence")
    decision_at_text, decision_at, decision_date = _decision_context(decision_session)
    universe = _eligible_universe(
        master, decision_date=decision_date, decision_at=decision_at
    )
    global_refusals: list[StockScoreRefusal] = []
    if (
        evidence.source_audit_sha256 != upstream.source_audit_sha256
        or evidence.security_master_id != upstream.security_master_id
        or evidence.security_master_sha256 != upstream.security_master_sha256
    ):
        global_refusals.append(
            _refusal(
                RefusalScope.GLOBAL,
                "cross-section",
                StockScoreRefusalReason.EVIDENCE_BINDING_MISMATCH,
                evidence.evidence_sha256,
            )
        )
    snapshot = ingest_audit.snapshot
    if parse_utc_timestamp(snapshot.captured_at, "captured_at") != decision_at:
        global_refusals.append(
            _refusal(
                RefusalScope.GLOBAL,
                "source-vintage",
                StockScoreRefusalReason.SOURCE_SNAPSHOT_NOT_DECISION_VINTAGE,
                snapshot.snapshot_id,
            )
        )
    if (
        snapshot.requested_first_year != ELIGIBLE_HISTORY_FIRST_YEAR
        or snapshot.requested_last_year != decision_date.year
    ):
        global_refusals.append(
            _refusal(
                RefusalScope.GLOBAL,
                "source-history",
                StockScoreRefusalReason.SOURCE_HISTORY_RANGE_INCOMPLETE,
                snapshot.snapshot_id,
            )
        )
    late_rows = tuple(
        record.provider_event_id
        for record in ingest_audit.records
        if parse_utc_timestamp(record.last_updated_at, "last_updated_at")
        > decision_at
    )
    if late_rows:
        global_refusals.append(
            _refusal(
                RefusalScope.GLOBAL,
                "source-chronology",
                StockScoreRefusalReason.SOURCE_ROW_AFTER_CAPTURE,
                *late_rows,
            )
        )
    if ingest_audit.refusals:
        global_refusals.append(
            _refusal(
                RefusalScope.GLOBAL,
                "source-ingest",
                StockScoreRefusalReason.SOURCE_INGEST_REFUSAL,
                *(item.evidence_sha256 for item in ingest_audit.refusals),
            )
        )
    blocking_upstream_refusals = tuple(
        item
        for item in upstream.refusals
        if not (
            item.stage is CombinedRefusalStage.IDENTITY
            and item.reason in PROVEN_INELIGIBLE_IDENTITY_REFUSAL_REASONS
        )
    )
    if blocking_upstream_refusals:
        global_refusals.append(
            _refusal(
                RefusalScope.GLOBAL,
                "identity-ontology",
                StockScoreRefusalReason.UPSTREAM_IDENTITY_OR_ONTOLOGY_REFUSAL,
                *(
                    item.source_event.provider_event_id
                    for item in blocking_upstream_refusals
                ),
            )
        )
    if not universe:
        global_refusals.append(
            _refusal(
                RefusalScope.GLOBAL,
                "eligible-universe",
                StockScoreRefusalReason.NO_ELIGIBLE_UNIVERSE,
                master.security_master_id,
            )
        )

    classifications_by_security: dict[
        str, list[SectorClassificationEvidence]
    ] = defaultdict(list)
    for item in evidence.sector_classifications:
        classifications_by_security[item.security_id].append(item)
    sector_by_security: dict[str, str] = {}
    for security_id in universe:
        rows = classifications_by_security.get(security_id, ())
        visible = [
            item
            for item in rows
            if _evidence_interval_active_as_of(
                item, effective_date=decision_date, decision_at=decision_at
            )
        ]
        late = [
            item
            for item in rows
            if _interval_contains(item.valid_from, item.valid_to, decision_date)
            if parse_utc_timestamp(item.available_at, "classification.available_at")
            >= decision_at
        ]
        if not visible and not late:
            global_refusals.append(
                _refusal(
                    RefusalScope.GLOBAL,
                    security_id,
                    StockScoreRefusalReason.MISSING_SECTOR_CLASSIFICATION,
                    security_id,
                )
            )
        elif not visible:
            global_refusals.append(
                _refusal(
                    RefusalScope.GLOBAL,
                    security_id,
                    StockScoreRefusalReason.LATE_SECTOR_CLASSIFICATION,
                    *(item.source_evidence_sha256 for item in late),
                )
            )
        elif len(visible) != 1:
            global_refusals.append(
                _refusal(
                    RefusalScope.GLOBAL,
                    security_id,
                    StockScoreRefusalReason.AMBIGUOUS_SECTOR_CLASSIFICATION,
                    *(item.source_evidence_sha256 for item in visible),
                )
            )
        else:
            sector_by_security[security_id] = visible[0].sector_id
    if global_refusals:
        return _versioned_candidate(
            decision_session=decision_session,
            decision_at=decision_at_text,
            policy=verified_policy,
            upstream=upstream,
            evidence=evidence,
            universe=universe,
            refusals=global_refusals,
        )

    institutions_by_firm: dict[
        str, list[InstitutionMappingEvidence]
    ] = defaultdict(list)
    for item in evidence.institution_mappings:
        institutions_by_firm[item.provider_firm_id].append(item)
    catalysts_by_event = {
        item.provider_event_id: item for item in evidence.common_events
    }
    bridge: dict[
        str,
        tuple[object, InstitutionMappingEvidence, CommonEventEvidence, str],
    ] = {}
    candidates: list[DailyRatingContributionCandidate] = []
    refusals: list[StockScoreRefusal] = []
    invalid_security_ids: set[str] = set()
    for item in upstream.events:
        event = item.firm_event
        if event.rating_change is None:
            continue
        if item.identity.security_id not in sector_by_security:
            continue
        source = event.source_event
        try:
            availability = derive_event_availability(
                evidence_id=source.provider_version_id,
                public_date=source.conservative_public_date,
            )
        except AvailabilityError as exc:
            raise StockSignalError("source availability cannot be re-derived") from exc
        if (
            parse_date(availability.eligible_session, "eligible_session")
            > decision_date
        ):
            continue
        firm_mappings = institutions_by_firm.get(source.provider_firm_id, ())
        visible_mappings = [
            mapping
            for mapping in firm_mappings
            if _evidence_interval_active_as_of(
                mapping,
                effective_date=parse_date(source.action_date, "action_date"),
                decision_at=decision_at,
            )
        ]
        late_mappings = [
            mapping
            for mapping in firm_mappings
            if _interval_contains(
                mapping.valid_from,
                mapping.valid_to,
                parse_date(source.action_date, "action_date"),
            )
            if parse_utc_timestamp(mapping.available_at, "institution.available_at")
            >= decision_at
        ]
        event_identity = {
            "provider_version_id": source.provider_version_id,
            "source_locator": source.source_locator.to_record(),
            "identity_evidence": (
                item.identity.identity_mapping_evidence_sha256
            ),
            "ontology_sha256": event.ontology_sha256,
        }
        event_id = (
            "arv2-score-event-"
            f"{sha256_bytes(canonical_json_bytes(event_identity))}"
        )
        if not visible_mappings and not late_mappings:
            reason = StockScoreRefusalReason.MISSING_INSTITUTION_MAPPING
        elif not visible_mappings:
            reason = StockScoreRefusalReason.LATE_INSTITUTION_MAPPING
        elif len(visible_mappings) != 1:
            reason = StockScoreRefusalReason.AMBIGUOUS_INSTITUTION_MAPPING
        else:
            reason = None
        if reason is not None:
            invalid_security_ids.add(item.identity.security_id)
            refusals.append(
                _refusal(
                    RefusalScope.EVENT,
                    event_id,
                    reason,
                    source.provider_event_id,
                    *(
                        mapping.source_evidence_sha256
                        for mapping in (*visible_mappings, *late_mappings)
                    ),
                )
            )
            continue
        catalyst = catalysts_by_event.get(source.provider_event_id)
        if catalyst is None:
            invalid_security_ids.add(item.identity.security_id)
            refusals.append(
                _refusal(
                    RefusalScope.EVENT,
                    event_id,
                    StockScoreRefusalReason.MISSING_COMMON_EVENT_EVIDENCE,
                    source.provider_event_id,
                )
            )
            continue
        if (
            parse_utc_timestamp(
                catalyst.available_at, "common_event.available_at"
            )
            >= decision_at
        ):
            invalid_security_ids.add(item.identity.security_id)
            refusals.append(
                _refusal(
                    RefusalScope.EVENT,
                    event_id,
                    StockScoreRefusalReason.LATE_COMMON_EVENT_EVIDENCE,
                    catalyst.source_evidence_sha256,
                )
            )
            continue
        mapping = visible_mappings[0]
        previous = event.previous_mapping
        current = event.current_mapping
        if previous is None or current is None:
            raise StockSignalError("directional event lost exact firm mappings")
        candidates.append(
            DailyRatingContributionCandidate(
                canonical_event_id=event_id,
                institution_id=mapping.institution_id,
                security_id=item.identity.security_id,
                trading_day=availability.eligible_session,
                previous_score=previous.score,
                current_score=current.score,
            )
        )
        bridge[event_id] = (item, mapping, catalyst, availability.eligible_session)

    dedupe = deduplicate_daily_rating_contributions(tuple(candidates))
    for refusal in dedupe.refusals:
        invalid_security_ids.add(refusal.security_id)
        refusals.append(
            _refusal(
                RefusalScope.SECURITY,
                refusal.security_id,
                StockScoreRefusalReason.DAILY_DEDUPE_CONFLICT,
                *refusal.linked_event_ids,
            )
        )
    age_by_session = _session_age_map(
        (
            bridge[daily.contributing_event_id][3]
            for daily in dedupe.contributions
        ),
        decision_session,
    )
    decay_by_age: dict[int, Decimal] = {}
    contributions: list[CanonicalStockContribution] = []
    for daily in dedupe.contributions:
        linked = [bridge[event_id] for event_id in daily.linked_event_ids]
        catalysts = {value[2].common_event_id for value in linked}
        if len(catalysts) != 1:
            invalid_security_ids.add(daily.security_id)
            refusals.append(
                _refusal(
                    RefusalScope.SECURITY,
                    daily.security_id,
                    StockScoreRefusalReason.CONFLICTING_COMMON_EVENT_EVIDENCE,
                    *daily.linked_event_ids,
                )
            )
            continue
        source_item, _, catalyst, eligible_session = bridge[daily.contributing_event_id]
        age = age_by_session[eligible_session]
        decay = decay_by_age.get(age)
        if decay is None:
            decay = rating_decay_weight(age, policy=verified_policy)
            decay_by_age[age] = decay
        with analyst_decimal_context():
            decayed = _fraction_decimal(daily.rating_change) * decay
        source_event = source_item.firm_event.source_event
        contributions.append(
            CanonicalStockContribution(
                canonical_event_id=daily.contributing_event_id,
                provider_event_id=source_event.provider_event_id,
                provider_version_id=source_event.provider_version_id,
                linked_event_ids=daily.linked_event_ids,
                institution_id=daily.institution_id,
                common_event_id=next(iter(catalysts)),
                security_id=daily.security_id,
                eligible_session=eligible_session,
                age_sessions=age,
                rating_change=daily.rating_change,
                decay_weight=decay,
                decayed_value=decayed,
                identity_mapping_evidence_sha256=(
                    source_item.identity.identity_mapping_evidence_sha256
                ),
                ontology_sha256=source_item.firm_event.ontology_sha256,
                common_event_evidence_sha256=catalyst.source_evidence_sha256,
            )
        )

    contributions_by_security: dict[
        str, list[CanonicalStockContribution]
    ] = defaultdict(list)
    for item in contributions:
        contributions_by_security[item.security_id].append(item)
    quality_by_key = {
        (item.security_id, item.measured_session): item
        for item in evidence.data_quality
    }
    for security_id in universe:
        quality = quality_by_key.get((security_id, decision_session))
        sector_id = sector_by_security[security_id]
        if quality is None:
            invalid_security_ids.add(security_id)
            refusals.append(
                _refusal(
                    RefusalScope.SECURITY,
                    security_id,
                    StockScoreRefusalReason.MISSING_DATA_QUALITY,
                    evidence.quality_source_id,
                )
            )
        elif (
            parse_utc_timestamp(quality.available_at, "quality.available_at")
            >= decision_at
        ):
            invalid_security_ids.add(security_id)
            refusals.append(
                _refusal(
                    RefusalScope.SECURITY,
                    security_id,
                    StockScoreRefusalReason.LATE_DATA_QUALITY,
                    quality.source_evidence_sha256,
                )
            )
        if security_id in invalid_security_ids:
            refusals.append(
                _refusal(
                    RefusalScope.SECTOR,
                    sector_id,
                    StockScoreRefusalReason.SECTOR_CONTAINS_INVALID_SECURITY,
                    security_id,
                )
            )

    raw_scores: dict[str, Decimal] = {}
    raw_states: dict[str, StockRawState] = {}
    breadth_by_security = {}
    for security_id in universe:
        rows = contributions_by_security.get(security_id, ())
        with analyst_decimal_context():
            raw_scores[security_id] = _stable_sum(item.decayed_value for item in rows)
        raw_states[security_id] = (
            StockRawState.ACTIVE if rows else StockRawState.STRUCTURAL_ZERO
        )
        breadth_by_security[security_id] = independent_evidence_breadth(
            IndependentContribution(
                item.institution_id,
                item.common_event_id,
                item.decayed_value.copy_abs(),
            )
            for item in rows
        )

    sectors_by_id: dict[str, list[str]] = defaultdict(list)
    for security_id, sector_id in sector_by_security.items():
        sectors_by_id[sector_id].append(security_id)
    sector_records: list[SectorNormalizationRecord] = []
    score_rows: list[StockScoreRow] = []
    refusing_sector_ids = {
        item.scope_id for item in refusals if item.scope is RefusalScope.SECTOR
    }
    normalization_by_sector = {}
    for sector_id in sorted(sectors_by_id):
        if sector_id in refusing_sector_ids:
            continue
        observations = tuple(
            ActivityAwareObservation(
                security_id,
                (
                    ActivityObservationState.ACTIVE
                    if raw_states[security_id] is StockRawState.ACTIVE
                    else ActivityObservationState.STRUCTURAL_ZERO
                ),
                raw_scores[security_id],
            )
            for security_id in sorted(sectors_by_id[sector_id])
        )
        try:
            normalized = robust_activity_group_normalize(
                observations, policy=verified_policy
            )
        except FormulaError as exc:
            raise StockSignalError("sector normalization input is invalid") from exc
        if not normalized.available:
            reason_by_formula = {
                "insufficient_total_names": (
                    StockScoreRefusalReason.INSUFFICIENT_TOTAL_NAMES
                ),
                "insufficient_active_names": (
                    StockScoreRefusalReason.INSUFFICIENT_ACTIVE_NAMES
                ),
                "zero_mad": StockScoreRefusalReason.ZERO_MAD,
            }
            refusals.append(
                _refusal(
                    RefusalScope.SECTOR,
                    sector_id,
                    reason_by_formula[normalized.reason],
                    sector_id,
                )
            )
            continue
        normalization_by_sector[sector_id] = normalized
        sector_records.append(
            SectorNormalizationRecord(
                sector_id,
                normalized.total_names,
                normalized.active_names,
                normalized.median,
                normalized.mad,
            )
        )
    if not refusals:
        for security_id in universe:
            sector_id = sector_by_security[security_id]
            normalized = normalization_by_sector[sector_id]
            breadth = breadth_by_security[security_id]
            quality = quality_by_key[(security_id, decision_session)]
            reliability = stock_reliability(
                independent_effective_n=breadth.independent_effective_n,
                quality=quality.q_data,
            )
            with analyst_decimal_context():
                reliable = normalized.standardized[security_id] * reliability
            score_rows.append(
                StockScoreRow(
                    security_id=security_id,
                    sector_id=sector_id,
                    raw_state=raw_states[security_id],
                    raw_score=raw_scores[security_id],
                    sector_z=normalized.standardized[security_id],
                    institution_effective_n=breadth.institution_effective_n,
                    catalyst_effective_n=breadth.catalyst_effective_n,
                    independent_effective_n=breadth.independent_effective_n,
                    q_data=quality.q_data,
                    reliability=reliability,
                    pdf_reliable_score=reliable,
                )
            )
    return _versioned_candidate(
        decision_session=decision_session,
        decision_at=decision_at_text,
        policy=verified_policy,
        upstream=upstream,
        evidence=evidence,
        universe=universe,
        contributions=tuple(contributions),
        sectors=tuple(sector_records),
        scores=tuple(score_rows),
        refusals=refusals,
    )


def revalidate_structural_stock_score_candidate(
    candidate: StructuralStockScoreCandidate,
    upstream: IdentityResolvedFirmRatingResult,
    evidence: StructuralStockScoreEvidence,
    *,
    policy: VerifiedAnalystPolicy,
    firm_result: FirmRatingNormalizationResult,
    identity_audit: SecurityIdentityAudit,
    ingest_audit: BenzingaIngestAudit,
    ontology: ReviewedFirmRatingOntology,
    master: PointInTimeSecurityMaster,
) -> StructuralStockScoreCandidate:
    if type(candidate) is not StructuralStockScoreCandidate:
        raise StockSignalError("candidate revalidation requires the exact result type")
    rebuilt = build_structural_stock_score_candidate(
        upstream,
        evidence,
        decision_session=candidate.decision_session,
        policy=policy,
        firm_result=firm_result,
        identity_audit=identity_audit,
        ingest_audit=ingest_audit,
        ontology=ontology,
        master=master,
    )
    candidate.__post_init__()
    for row in (*candidate.contributions, *candidate.sector_normalizations,
                *candidate.scores, *candidate.refusals):
        row.__post_init__()
    if rebuilt != candidate or canonical_json_bytes(
        rebuilt.to_record()
    ) != canonical_json_bytes(candidate.to_record()):
        raise StockSignalError("structural stock-score candidate is not source-derived")
    return candidate


def build_structural_stock_diagnostics(
    candidate: StructuralStockScoreCandidate,
    upstream: IdentityResolvedFirmRatingResult,
    evidence: StructuralStockScoreEvidence,
    *,
    policy: VerifiedAnalystPolicy,
    firm_result: FirmRatingNormalizationResult,
    identity_audit: SecurityIdentityAudit,
    ingest_audit: BenzingaIngestAudit,
    ontology: ReviewedFirmRatingOntology,
    master: PointInTimeSecurityMaster,
) -> StructuralStockDiagnostics:
    """Build isolated diagnostics from a fully revalidated structural candidate."""
    candidate = revalidate_structural_stock_score_candidate(
        candidate,
        upstream,
        evidence,
        policy=policy,
        firm_result=firm_result,
        identity_audit=identity_audit,
        ingest_audit=ingest_audit,
        ontology=ontology,
        master=master,
    )
    if candidate.refusals:
        raise StockSignalError(
            "diagnostics are unavailable for a refusing structural candidate"
        )
    by_security: dict[str, list[CanonicalStockContribution]] = defaultdict(list)
    for item in candidate.contributions:
        by_security[item.security_id].append(item)
    score_by_security = {row.security_id: row for row in candidate.scores}
    rows: list[StockDiagnosticRow] = []
    for security_id in candidate.universe_security_ids:
        contributions = by_security.get(security_id, ())
        upgrades = sum(item.rating_change > 0 for item in contributions)
        downgrades = sum(item.rating_change < 0 for item in contributions)
        with analyst_decimal_context():
            directional = Decimal(upgrades - downgrades) / Decimal(
                max(upgrades + downgrades, 1)
            )
        raw_events = sum(len(item.linked_event_ids) for item in contributions)
        institutions = {item.institution_id for item in contributions}
        catalysts = {item.common_event_id for item in contributions}
        score = score_by_security[security_id]
        rows.append(
            StockDiagnosticRow(
                security_id=security_id,
                state=DiagnosticState.AVAILABLE,
                upgrade_count=upgrades,
                downgrade_count=downgrades,
                directional_breadth=directional,
                raw_event_count=raw_events,
                distinct_institutions=len(institutions),
                distinct_common_events=len(catalysts),
                event_diversity=len(catalysts),
                institution_effective_n=score.institution_effective_n,
                catalyst_effective_n=score.catalyst_effective_n,
            )
        )
    unavailable = tuple(
        sorted(
            (
                UnavailableDiagnostic(
                    DiagnosticChannel.UNIQUE_ANALYSTS,
                    DiagnosticState.UNAVAILABLE,
                    "requires_authenticated_permanent_analyst_identity",
                ),
                UnavailableDiagnostic(
                    DiagnosticChannel.CONSENSUS_NOVELTY,
                    DiagnosticState.UNAVAILABLE,
                    "requires_pit_consensus_state",
                ),
                UnavailableDiagnostic(
                    DiagnosticChannel.PRICE_TARGET_REVISION,
                    DiagnosticState.UNAVAILABLE,
                    "requires_price_target_family_and_pre_event_price",
                ),
                UnavailableDiagnostic(
                    DiagnosticChannel.EPS_REVISION,
                    DiagnosticState.UNAVAILABLE,
                    "requires_pit_eps_estimate_family",
                ),
                UnavailableDiagnostic(
                    DiagnosticChannel.ANALYST_QUALITY,
                    DiagnosticState.UNAVAILABLE,
                    "requires_outcomes_and_later_stage_authority",
                ),
            ),
            key=lambda item: item.channel.value,
        )
    )
    return StructuralStockDiagnostics(
        schema=STRUCTURAL_STOCK_DIAGNOSTICS_SCHEMA,
        canonical_candidate_sha256=candidate.candidate_sha256,
        rows=tuple(rows),
        unavailable=unavailable,
    )
