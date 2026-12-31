"""Prospective paired precontrol scoring with corrected effective breadth.

Both authenticated arms and their exact census are still required. V2 returns
supplied-input research evidence with an explicit schema. It does not issue a
v1 authenticated batch or grant control-fit, outcome or execution authority.
"""
from __future__ import annotations

import dataclasses
from collections import defaultdict
from decimal import Decimal, localcontext

from .canonical import canonical_json_bytes, sha256_bytes
from .formulas import (
    FormulaError, IndependentContribution, analyst_decimal_context, stock_reliability,
)
from .production_input_pipeline import ProductionInputBatch, SignalArm
from . import production_scoring as historical
from .production_scoring import (
    EligibleSecuritySession,
    EligibleSecuritySessionRefusal,
    EventScoringTerminal,
    FoldPartition,
    PrecontrolDecisionRow,
    ProductionScoringAuthority,
    ProductionScoringError,
    ProductionScoringFold,
    ScoreDisposition,
    ScoreState,
    ScoringRefusal,
    _DailyContribution,
    _census_refusal,
    _component_ids,
    _context,
    _contribution_lineage,
    _daily_contributions,
    _decay,
    _decimal_text,
    _fraction_decimal,
    _normalize_sector,
    _refusal,
    _session_ordinals,
    _stable_sum,
    _transform_controls,
    require_production_scoring_authority,
)
from .scoring_v2 import BREADTH_VERSION, independent_evidence_breadth

PRECONTROL_SCHEMA = "arv2-production-paired-precontrol-v2"


@dataclasses.dataclass(frozen=True)
class PrecontrolScoringBatch:
    """Paired precontrol rows, refusals and exact source identifiers."""

    authority_id: str
    authority_sha256: str
    fold: ProductionScoringFold
    rows: tuple[PrecontrolDecisionRow, ...]
    refusals: tuple[ScoringRefusal, ...]
    event_terminals: tuple[EventScoringTerminal, ...]
    eligible_census_count: int

    def to_record(self) -> dict[str, object]:
        return {
            "schema": PRECONTROL_SCHEMA,
            "breadth_version": BREADTH_VERSION,
            "historical_contract_sha256": historical.SCORING_CONTRACT_SHA256,
            "authority_id": self.authority_id,
            "authority_sha256": self.authority_sha256,
            "fold": self.fold.to_record(),
            "rows": [row.to_record() for row in self.rows],
            "refusals": [row.to_record() for row in self.refusals],
            "event_terminals": [row.to_record() for row in self.event_terminals],
            "eligible_census_count": self.eligible_census_count,
        }

    @property
    def batch_sha256(self) -> str:
        return sha256_bytes(canonical_json_bytes(self.to_record()))


def _build_precontrol_session_terminals(
    *,
    batch: ProductionInputBatch,
    fold: ProductionScoringFold,
    partition: FoldPartition,
    session: str,
    census_rows: tuple[EligibleSecuritySession, ...],
    refused_census_rows: tuple[EligibleSecuritySessionRefusal, ...],
    contributions: tuple[_DailyContribution, ...],
    ordinals: dict[str, int],
) -> tuple[tuple[PrecontrolDecisionRow, ...], tuple[ScoringRefusal, ...]]:
    """Score one complete security-sorted session without retaining a fold graph."""

    refusals: list[ScoringRefusal] = [
        _census_refusal(batch.signal_arm, fold, partition, item)
        for item in refused_census_rows
    ]
    if not census_rows:
        return (), tuple(refusals)
    security_ids = tuple(item.security_id for item in census_rows)
    if tuple(sorted(security_ids)) != security_ids:
        raise ProductionScoringError("session census is not security-sorted")
    session_security_ids = set(security_ids)
    visible = tuple(
        item
        for item in contributions
        if item.eligible_session <= session
        and item.security_id in session_security_ids
    )
    by_security: dict[
        str,
        list[tuple[_DailyContribution, int, Decimal, Decimal, Decimal]],
    ] = defaultdict(list)
    for item in visible:
        age = ordinals[session] - ordinals[item.eligible_session]
        if age < 0:
            raise ProductionScoringError("future event entered decision session")
        decay = _decay(age)
        with localcontext(_context()):
            firm_value = _fraction_decimal(item.firm_delta) * decay
            global_value = _fraction_decimal(item.global_delta) * decay
        by_security[item.security_id].append(
            (item, age, decay, firm_value, global_value)
        )
    raw_firm: dict[str, Decimal] = {}
    raw_global: dict[str, Decimal] = {}
    active = set(by_security)
    for security_id in security_ids:
        values = by_security.get(security_id, ())
        raw_firm[security_id] = _stable_sum(item[3] for item in values)
        raw_global[security_id] = _stable_sum(item[4] for item in values)
    sector_members: dict[str, list[str]] = defaultdict(list)
    for item in census_rows:
        sector_members[item.sector_id].append(item.security_id)
    firm_z: dict[str, Decimal] = {}
    global_z: dict[str, Decimal] = {}
    sector_refusals: dict[str, ScoreDisposition] = {}
    for sector_id in sorted(sector_members):
        members = tuple(sorted(sector_members[sector_id]))
        normalized_firm, reason = _normalize_sector(raw_firm, active, members)
        if reason is not None:
            sector_refusals[sector_id] = reason
            continue
        normalized_global, global_reason = _normalize_sector(
            raw_global, active, members
        )
        if global_reason is not None:
            sector_refusals[sector_id] = (
                ScoreDisposition.SECTOR_ZERO_MAD_GLOBAL
                if global_reason is ScoreDisposition.SECTOR_ZERO_MAD_FIRM
                else global_reason
            )
            continue
        assert normalized_firm is not None and normalized_global is not None
        firm_z.update(normalized_firm)
        global_z.update(normalized_global)
    transformed, control_reason = _transform_controls(
        census_rows, len(census_rows) + len(refused_census_rows)
    )
    components = _component_ids(session, security_ids, visible)
    built_rows: list[PrecontrolDecisionRow] = []
    for census in census_rows:
        reason = control_reason or sector_refusals.get(census.sector_id)
        if reason is not None:
            refusals.append(
                _refusal(batch.signal_arm, fold, partition, census, reason)
            )
            continue
        assert transformed is not None
        events = by_security.get(census.security_id, ())
        lineage = tuple(
            sorted(
                {
                    value
                    for item, _, _, _, _ in events
                    for value in item.linked_c2_row_sha256s
                }
            )
        )
        contributions_for_row = tuple(
            sorted(
                (
                    _contribution_lineage(
                        session,
                        item,
                        age,
                        decay,
                        firm_value,
                    )
                    for item, age, decay, firm_value, _global_value in events
                ),
                key=lambda item: item.lineage_sha256,
            )
        )
        state = ScoreState.ACTIVE if events else ScoreState.STRUCTURAL_ZERO
        if state is ScoreState.STRUCTURAL_ZERO:
            firm_reliable = global_reliable = Decimal(0)
        else:
            try:
                firm_breadth = independent_evidence_breadth(
                    IndependentContribution(
                        item.institution_id,
                        item.common_event_id,
                        firm_value.copy_abs(),
                    )
                    for item, _, _, firm_value, _ in events
                )
                global_breadth = independent_evidence_breadth(
                    IndependentContribution(
                        item.institution_id,
                        item.common_event_id,
                        global_value.copy_abs(),
                    )
                    for item, _, _, _, global_value in events
                )
                firm_reliability = stock_reliability(
                    independent_effective_n=firm_breadth.independent_effective_n,
                    quality=census.q_data,
                )
                global_reliability = stock_reliability(
                    independent_effective_n=global_breadth.independent_effective_n,
                    quality=census.q_data,
                )
            except FormulaError as exc:
                raise ProductionScoringError(
                    "evidence breadth/reliability failed"
                ) from exc
            with analyst_decimal_context():
                firm_reliable = firm_z[census.security_id] * firm_reliability
                global_reliable = global_z[census.security_id] * global_reliability
        seed = {
            "signal_arm": batch.signal_arm.value,
            "fold_id": fold.fold_id,
            "partition": partition.value,
            "decision_session": session,
            "security_id": census.security_id,
            "issuer_id": census.issuer_id,
            "share_class_id": census.share_class_id,
            "listing_id": census.listing_id,
            "historical_ticker": census.historical_ticker,
            "sector_id": census.sector_id,
            "industry_id": census.industry_id,
            "state": state.value,
            "firm_reliable_score": _decimal_text(firm_reliable),
            "global_reliable_score": _decimal_text(global_reliable),
            "transformed_controls": [
                _decimal_text(item)
                for item in transformed[census.security_id]
            ],
            "realized_volatility_60d": _decimal_text(
                dict(census.controls.values)["realized_volatility_60d"]
            ),
            "earnings_anchor_signed_session_distance": (
                census.earnings_anchor_signed_session_distance
            ),
            "common_event_component_id": components[census.security_id],
            "contributing_c2_row_sha256s": list(lineage),
            "contributions": [
                item.to_record() for item in contributions_for_row
            ],
            "census_evidence_sha256": census.evidence_sha256,
        }
        built_rows.append(
            PrecontrolDecisionRow(
                signal_arm=batch.signal_arm,
                fold_id=fold.fold_id,
                partition=partition,
                decision_session=session,
                security_id=census.security_id,
                issuer_id=census.issuer_id,
                share_class_id=census.share_class_id,
                listing_id=census.listing_id,
                historical_ticker=census.historical_ticker,
                sector_id=census.sector_id,
                industry_id=census.industry_id,
                state=state,
                firm_reliable_score=firm_reliable,
                global_reliable_score=global_reliable,
                transformed_controls=transformed[census.security_id],
                realized_volatility_60d=dict(census.controls.values)[
                    "realized_volatility_60d"
                ],
                earnings_anchor_signed_session_distance=(
                    census.earnings_anchor_signed_session_distance
                ),
                common_event_component_id=components[census.security_id],
                contributing_c2_row_sha256s=lineage,
                contributions=contributions_for_row,
                census_evidence_sha256=census.evidence_sha256,
                row_sha256=sha256_bytes(canonical_json_bytes(seed)),
            )
        )
    return tuple(built_rows), tuple(refusals)


def build_precontrol_scoring_batch(
    authority: ProductionScoringAuthority,
    fold: ProductionScoringFold,
) -> PrecontrolScoringBatch:
    """Score both authenticated input arms and return versioned precontrol evidence."""

    historical.render_scoring_contract_bytes()
    require_production_scoring_authority(authority)
    if type(fold) is not ProductionScoringFold:
        raise ProductionScoringError("fold must have exact type")
    # Detach the validated boundary fields from the caller's retained object.
    fold = ProductionScoringFold(**fold.to_record())
    selected = tuple(
        item for item in authority.census_rows if fold.partition(item.decision_session) is not None
    )
    selected_refusals = tuple(
        item
        for item in authority.census_refusals
        if fold.partition(item.decision_session) is not None
    )
    if not selected and not selected_refusals:
        raise ProductionScoringError("fold has no eligible census terminals")
    if not selected:
        raise ProductionScoringError("fold has no accepted census rows for scoring")
    by_session: dict[str, tuple[EligibleSecuritySession, ...]] = {}
    by_session_refusals: dict[str, tuple[EligibleSecuritySessionRefusal, ...]] = {}
    sessions = sorted(
        {
            item.decision_session
            for item in (*selected, *selected_refusals)
        }
    )
    for session in sessions:
        by_session[session] = tuple(item for item in selected if item.decision_session == session)
        by_session_refusals[session] = tuple(
            item for item in selected_refusals if item.decision_session == session
        )
    built_rows: list[PrecontrolDecisionRow] = []
    refusals: list[ScoringRefusal] = []
    all_terminals: list[EventScoringTerminal] = []
    for batch in (authority.current_batch, authority.censored_batch):
        contributions, terminals = _daily_contributions(authority, batch)
        all_terminals.extend(terminals)
        ordinals = _session_ordinals(selected, contributions)
        for session, census_rows in by_session.items():
            partition = fold.partition(session)
            assert partition is not None
            refused_census_rows = by_session_refusals[session]
            session_rows, session_refusals = _build_precontrol_session_terminals(
                batch=batch,
                fold=fold,
                partition=partition,
                session=session,
                census_rows=census_rows,
                refused_census_rows=refused_census_rows,
                contributions=contributions,
                ordinals=ordinals,
            )
            built_rows.extend(session_rows)
            refusals.extend(session_refusals)
    rows_tuple = tuple(sorted(built_rows, key=lambda item: (item.signal_arm.value, item.decision_session, item.security_id)))
    refusals_tuple = tuple(sorted(refusals, key=lambda item: (item.signal_arm.value, item.decision_session, item.security_id)))
    terminals_tuple = tuple(sorted(all_terminals, key=lambda item: (item.signal_arm.value, item.c2_row_sha256)))
    eligible = (len(selected) + len(selected_refusals)) * 2
    terminal_keys = {
        (item.signal_arm, item.decision_session, item.security_id) for item in rows_tuple
    } | {
        (item.signal_arm, item.decision_session, item.security_id) for item in refusals_tuple
    }
    expected_keys = {
        (arm, item.decision_session, item.security_id)
        for arm in SignalArm
        for item in (*selected, *selected_refusals)
    }
    if terminal_keys != expected_keys or len(rows_tuple) + len(refusals_tuple) != eligible:
        raise ProductionScoringError("precontrol census is not exhaustive and exclusive")
    return PrecontrolScoringBatch(
        authority_id=authority.authority_id,
        authority_sha256=authority.authority_sha256,
        fold=fold,
        rows=rows_tuple,
        refusals=refusals_tuple,
        event_terminals=terminals_tuple,
        eligible_census_count=eligible,
    )


def revalidate_precontrol_scoring_batch(
    value: PrecontrolScoringBatch,
    authority: ProductionScoringAuthority,
    fold: ProductionScoringFold,
) -> PrecontrolScoringBatch:
    """Rebuild both arms under the v2 contract before using retained evidence."""
    if type(value) is not PrecontrolScoringBatch:
        raise ProductionScoringError("v2 revalidation requires exact v2 batch type")
    rebuilt = build_precontrol_scoring_batch(authority, fold)
    if value != rebuilt:
        raise ProductionScoringError("v2 precontrol batch is not source-derived")
    if type(value.eligible_census_count) is not int:
        raise ProductionScoringError("v2 precontrol batch census count must be an exact integer")
    value.fold.__post_init__()
    for row in (*value.rows, *value.refusals, *value.event_terminals):
        row.__post_init__()
    if canonical_json_bytes(value.to_record()) != canonical_json_bytes(rebuilt.to_record()):
        raise ProductionScoringError("v2 precontrol batch is not source-derived")
    return value
