"""Bind the detached pilot roster to its retained guidance and calendar.

Binding performs structural checks only. Range arithmetic is deferred to the
caller-supplied local runner. The date-only policy models an information gate,
without changing source publication or historical receipt clocks.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime

from data.financial_primitives import exact_decimal_add as add
from data.hashing import hash_bytes
from research.guidance_revision_drift.contracts import Candidate
from research.guidance_revision_drift.exploratory_preparation import prepare_exploratory_backtest
from research.guidance_revision_drift.formulas import GuidanceRange, evaluate_range_revisions
from research.guidance_revision_drift.guidance_dataset import GuidanceDataset
from research.guidance_revision_drift.input_contracts import (
    InputError, amount, canonical_bytes, day, decode_object, digest, utc,
)
from research.guidance_revision_drift.research_reference import CalendarInput, NY


@dataclass(frozen=True, slots=True)
class PilotDisclosure:
    profile_id: str
    issuer_id: str
    security_id: str
    fiscal_end: date
    date_label: date
    published_at: datetime | None
    profile_sha256: str
    predecessor_profile_id: str
    predecessor_sha256: str
    entry_sessions: tuple[date, date, date]
    comparison: tuple[GuidanceRange, GuidanceRange, GuidanceRange, GuidanceRange]

    def available_by(self, cutoff: datetime) -> bool:
        if self.published_at is not None:
            return self.published_at < cutoff
        return self.date_label < cutoff.astimezone(NY).date()

    def evaluate(self):
        revenue_before, revenue, eps_before, eps = self.comparison
        return evaluate_range_revisions(previous_revenue=revenue_before, current_revenue=revenue,
                                        previous_eps=eps_before, current_eps=eps)


@dataclass(frozen=True, slots=True)
class GuidanceControl:
    target_profile_id: str
    profile_sha256: str
    date_label: date
    published_at: datetime | None
    comparable_update: tuple[GuidanceRange, GuidanceRange] | None = None

    def available_by(self, at: datetime) -> bool:
        return self.published_at <= at if self.published_at is not None else self.date_label < at.astimezone(NY).date()

    def invalidates(self, target: PilotDisclosure) -> bool:
        if self.comparable_update is None:
            return True
        return any(add(new.lower, new.upper) < add(old.lower, old.upper)
                   for new, old in zip(self.comparable_update, target.comparison[1::2], strict=True))


@dataclass(frozen=True, slots=True)
class PilotGuidance:
    preparation_sha256: str
    dataset_sha256: str
    calendar_sha256: str
    quote_condition_overlay_sha256: str
    start: date
    end: date
    disclosures: tuple[PilotDisclosure, ...]
    controls: tuple[GuidanceControl, ...]
    unresolved: tuple[tuple[str, str], ...]

    @classmethod
    def bind(cls, candidate: Candidate, calendar: CalendarInput, *, dataset_bytes: bytes,
             preparation_bytes: bytes, expected_preparation_sha256: str) -> PilotGuidance:
        if type(calendar) is not CalendarInput or type(candidate) is not Candidate:
            raise InputError('exact exploratory calendar and candidate required')
        if (type(preparation_bytes) is not bytes or len(preparation_bytes) > 4 * 1024 * 1024
                or hash_bytes(preparation_bytes) != digest(expected_preparation_sha256)):
            raise InputError('pilot preparation identity mismatch')
        report = decode_object(preparation_bytes)
        try:
            study = report['proposed_study']
            market = report['market_inputs']
            rebuilt = prepare_exploratory_backtest(
                candidate, dataset_bytes, expected_dataset_sha256=report['guidance_dataset_sha256'],
                producing_source_sha256=report['producing_source_sha256'],
                quote_coverage_sha256=market['quote_coverage_reference_sha256'],
                quote_condition_overlay_sha256=market['condition_overlay_reference_sha256'],
                preparation_id=report['preparation_id'],
                owner_direction_reference=report['owner_direction_reference'],
                study_start=study['start'], study_end=study['end'])
        except (KeyError, TypeError) as exc:
            raise InputError('complete retained exploratory preparation required') from exc
        if canonical_bytes(rebuilt) != preparation_bytes:
            raise InputError('pilot preparation does not reproduce from retained source')

        calendar = CalendarInput(calendar.canonical_bytes)
        days = tuple(session.session_date for session in calendar.sessions)
        envelope = calendar.to_dict()
        dataset = GuidanceDataset.from_bytes(dataset_bytes, expected_sha256=rebuilt['guidance_dataset_sha256'])
        profiles = {row['profile_id']: row for row in dataset.to_dict()['profiles']}
        pairs, controls = [], []
        unresolved = [(item, 'missing_declared_guidance_profile')
                      for item in rebuilt['missing_expected_profile_ids']]
        for row in rebuilt['roster']:
            profile = profiles[row['profile_id']]
            disposition = row['original_decision']
            if profile['kind'] != 'disclosure':
                # An independently bound, ordered control with a precise source instant can
                # protect a position. Ambiguous controls remain an explicit evidence gap.
                reasons = set(disposition['refusal_reasons']) - {'control_event_cannot_create_comparable_pair'}
                target = profiles.get(profile['supersedes'])
                # Pin the source chain, identity and ordering before allowing a
                # retained correction/withdrawal to protect existing exposure.
                if (reasons or profile['published_at'] is None or target is None
                        or (profile['issuer_id'], profile['security_id']) != (target['issuer_id'], target['security_id'])
                        or day(profile['published_date']) < day(target['published_date'])):
                    unresolved.append((row['profile_id'], 'guidance_control_not_clock_or_target_qualified'))
                else:
                    controls.append(GuidanceControl(profile['supersedes'], row['original_profile_sha256'],
                                                    day(profile['published_date']), utc(profile['published_at'])))
                continue
            if row['preparation_role'] != 'pair_placeholder':
                if row['preparation_role'] == 'excluded':
                    unresolved.append((row['profile_id'], 'guidance_profile_excluded'))
                continue
            previous = profiles[disposition['predecessor_profile_id']]
            disclosure = _bind_disclosure(profile, previous, row['original_profile_sha256'],
                                          days, envelope, calendar)
            pairs.append(disclosure)
        explicit = tuple(controls)
        controls = []
        for target in pairs:
            for control in explicit:
                if control.target_profile_id in (target.profile_id, target.predecessor_profile_id):
                    controls.append(GuidanceControl(target.profile_id, control.profile_sha256,
                                                    control.date_label, control.published_at))
            original = profiles[target.profile_id]
            for later in pairs:
                if (later.date_label > target.date_label
                        and all(profiles[later.profile_id][name] == original[name] for name in _COMPARABLE_CONTEXT)):
                    controls.append(GuidanceControl(target.profile_id, later.profile_sha256,
                        later.date_label, later.published_at, later.comparison[1::2]))
        return cls(expected_preparation_sha256, dataset.sha256, calendar.sha256,
                   market['condition_overlay_reference_sha256'], day(study['start']), day(study['end']),
                   tuple(pairs), tuple(sorted(controls, key=lambda x: (x.date_label, x.published_at is not None,
                       x.published_at, x.profile_sha256, x.target_profile_id))),
                   tuple(sorted(unresolved)))


_COMPARABLE_CONTEXT = (
    'issuer_id', 'security_id', 'fiscal_year', 'fiscal_start', 'fiscal_end', 'period',
    'currency', 'revenue_units', 'eps_units', 'revenue_basis', 'eps_basis',
    'adjustment_definition', 'share_basis', 'scope',
)


def _bind_disclosure(profile, previous, identity, days, envelope, calendar):
    # The original preparation checked the same full-year label and boundaries
    # on both profiles. A reported fiscal label need not equal the end-year.
    published = utc(profile['published_at']) if profile['published_at'] is not None else None
    observed_date = published.astimezone(NY).date() if published is not None else day(profile['published_date'])
    previous_date = (utc(previous['published_at']).astimezone(NY).date()
                     if previous['published_at'] is not None else day(previous['published_date']))
    fiscal_end = day(profile['fiscal_end'])
    if previous_date > observed_date or fiscal_end < observed_date:
        raise InputError('guidance fiscal or issuer-local date order refused')
    if not day(envelope['covered_from']) <= observed_date <= day(envelope['covered_through']):
        raise InputError('pilot disclosure date outside the supplied calendar')
    after = tuple(item for item in days if item > observed_date)
    if len(after) < 5:
        raise InputError('three pilot entry opportunities require more calendar evidence')
    calendar.cutoff(after[2])
    return PilotDisclosure(
        profile['profile_id'], profile['issuer_id'], profile['security_id'], fiscal_end, observed_date,
        published, identity, previous['profile_id'], hash_bytes(canonical_bytes(previous)),
        (after[2], after[3], after[4]),
        (_range(previous, 'revenue'), _range(profile, 'revenue'),
         _range(previous, 'eps'), _range(profile, 'eps')))


def _range(profile, metric):
    record = profile[metric]
    return GuidanceRange(amount(record['lower']), amount(record['upper']))
