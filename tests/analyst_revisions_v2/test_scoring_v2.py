from __future__ import annotations

import dataclasses
from decimal import Context, Decimal, localcontext
from fractions import Fraction

import pytest

from research.analyst_revisions_v2 import formulas as original_formula
from research.analyst_revisions_v2 import production_scoring as original_production
from research.analyst_revisions_v2 import production_scoring_v2 as production
from research.analyst_revisions_v2 import scoring_v2
from research.analyst_revisions_v2 import stock_signal as original_structural
from research.analyst_revisions_v2 import stock_signal_v2 as structural

from .test_production_scoring import (
    _authority_and_fold,
    _install_offline_physical_receipt_requires,
)
from .test_stock_signal import _chain, _rating_row, policy


def test_equal_decayed_masses_obey_the_analytical_bound():
    with original_formula.analyst_decimal_context():
        one_third = Decimal(1) / Decimal(3)
        mass = one_third * original_production._decay(2)
    with pytest.raises(original_formula.FormulaError, match="violated analytical bounds"):
        original_formula.effective_contributors((mass, mass))
    assert scoring_v2.effective_contributors((mass, mass)) == 2


def test_breadth_preserves_the_zero_threshold_and_the_smaller_independence_count():
    assert scoring_v2.effective_contributors((Decimal("6e-19"), Decimal("-4e-19"))) == 0
    rows = (
        original_formula.IndependentContribution("one", "shared", "0.3"),
        original_formula.IndependentContribution("two", "shared", "0.3"),
    )
    breadth = scoring_v2.independent_evidence_breadth(rows)
    assert breadth.institution_effective_n == 2
    assert breadth.catalyst_effective_n == breadth.independent_effective_n == 1
    assert breadth.raw_event_count == 2
    assert breadth == scoring_v2.independent_evidence_breadth(iter(reversed(rows)))


@pytest.mark.parametrize("bad", [True, Decimal("NaN"), Decimal("Infinity")])
def test_breadth_still_refuses_invalid_masses(bad):
    with pytest.raises(original_formula.FormulaError):
        scoring_v2.effective_contributors((bad,))


def test_structural_v2_scores_the_equal_breadth_case_and_revalidates(tmp_path, policy):
    entries = [
        _rating_row("equal-one", 0, age=7, firm_id="firm-1"),
        _rating_row("equal-two", 0, age=7, firm_id="firm-2"),
        *[_rating_row(f"event-{index:03d}", index, age=index) for index in range(1, 20)],
    ]
    arguments = _chain(tmp_path, firms=("firm-1", "firm-2"), rows=entries)
    with localcontext(Context(prec=50)):
        with pytest.raises(original_formula.FormulaError, match="violated analytical bounds"):
            original_structural.build_structural_stock_score_candidate(policy=policy, **arguments)
        scored = structural.build_structural_stock_score_candidate(policy=policy, **arguments)
    with localcontext(Context(prec=12)):
        assert structural.build_structural_stock_score_candidate(policy=policy, **arguments) == scored

    assert scored.schema == structural.STRUCTURAL_STOCK_SCORE_SCHEMA
    assert scored.to_record()["breadth_version"] == scoring_v2.BREADTH_VERSION
    assert scored.pdf_formula_available and not scored.final_executable_available
    assert len(scored.scores) == 20
    row = next(row for row in scored.scores if row.security_id == "security-000")
    assert row.independent_effective_n == 2
    assert row.reliability == Decimal("0.4")
    revalidation = dict(arguments, policy=policy)
    revalidation.pop("decision_session")
    diagnostics = structural.build_structural_stock_diagnostics(scored, **revalidation)
    assert diagnostics.schema == structural.STRUCTURAL_STOCK_DIAGNOSTICS_SCHEMA
    assert diagnostics.canonical_candidate_sha256 == scored.candidate_sha256
    assert diagnostics.rows[0].institution_effective_n == 2
    tampered = dataclasses.replace(scored, scores=())
    with pytest.raises(original_structural.StockSignalError, match="not source-derived"):
        structural.revalidate_structural_stock_score_candidate(tampered, **revalidation)
    with pytest.raises(original_structural.StockSignalError, match="exact result type"):
        original_structural.revalidate_structural_stock_score_candidate(scored, **revalidation)
    tampered_row = dataclasses.replace(row, independent_effective_n=Decimal("2.00"))
    tampered = dataclasses.replace(scored, scores=(tampered_row, *scored.scores[1:]))
    assert tampered == scored
    with pytest.raises(original_structural.StockSignalError, match="not source-derived"):
        structural.revalidate_structural_stock_score_candidate(tampered, **revalidation)
    object.__setattr__(tampered_row, "independent_effective_n", 2)
    with pytest.raises(original_structural.StockSignalError, match="exact finite Decimal"):
        structural.revalidate_structural_stock_score_candidate(tampered, **revalidation)


def test_paired_precontrol_build_and_revalidation_keep_existing_authority_and_both_arms():
    authority, fold = _authority_and_fold(1)
    old = original_production.build_precontrol_scoring_batch(authority, fold)
    new = production.build_precontrol_scoring_batch(authority, fold)
    assert new.authority_sha256 == authority.authority_sha256
    assert new.to_record()["schema"] == production.PRECONTROL_SCHEMA
    assert new.rows == old.rows
    assert new.refusals == old.refusals
    assert new.event_terminals == old.event_terminals
    assert new.batch_sha256 != old.batch_sha256
    assert new.eligible_census_count == old.eligible_census_count == 40
    assert {row.signal_arm for row in new.rows} == set(original_production.SignalArm)
    assert production.revalidate_precontrol_scoring_batch(new, authority, fold) is new
    with pytest.raises(original_production.ProductionScoringError, match="exact built type"):
        original_production.require_precontrol_scoring_batch(new)
    with pytest.raises(original_production.ProductionScoringError, match="not source-derived"):
        production.revalidate_precontrol_scoring_batch(
            dataclasses.replace(new, rows=new.rows[:-1]), authority, fold
        )
    changed_row = dataclasses.replace(new.rows[0])
    changed_link = dataclasses.replace(changed_row.contributions[0])
    object.__setattr__(changed_link, "institution_id", "substituted-institution")
    object.__setattr__(changed_row, "contributions", (changed_link, *changed_row.contributions[1:]))
    with pytest.raises(original_production.ProductionScoringError, match="not source-derived"):
        production.revalidate_precontrol_scoring_batch(
            dataclasses.replace(new, rows=(changed_row, *new.rows[1:])), authority, fold
        )
    assert new.fold is not fold
    assert new.fold == fold
    malformed_row = dataclasses.replace(new.rows[0])
    serialized_controls = list(malformed_row.transformed_controls)
    zero_index = serialized_controls.index(Decimal(0))
    serialized_controls[zero_index] = 0
    object.__setattr__(malformed_row, "transformed_controls", tuple(serialized_controls))
    tampered = dataclasses.replace(new, rows=(malformed_row, *new.rows[1:]))
    assert tampered == new and tampered.to_record() == new.to_record()
    with pytest.raises(original_production.ProductionScoringError, match="wrong exact shape"):
        production.revalidate_precontrol_scoring_batch(tampered, authority, fold)


def test_precontrol_successor_reaches_breadth_for_both_arms(monkeypatch):
    authority, fold = _authority_and_fold(1)
    original = production._daily_contributions

    def fixture_events(authority, batch):
        # The authenticated census and both real authority/input objects are
        # retained. Inject equivalent upstream contributions at the precise
        # scorer seam to isolate the Decimal boundary from capture fixtures.
        contributions, terminals = original(authority, batch)
        rows = list(contributions)
        first = dataclasses.replace(
            rows[0], eligible_session="2020-01-02",
            firm_delta=Fraction(1, 3), global_delta=Fraction(1, 3)
        )
        rows[0] = first
        rows.append(dataclasses.replace(first, institution_id="another-institution",
                                        common_event_id="another-catalyst"))
        return tuple(rows), terminals

    with monkeypatch.context() as m:
        m.setattr(production, "_daily_contributions", fixture_events)
        with localcontext(Context(prec=50)):
            result = production.build_precontrol_scoring_batch(authority, fold)
        with localcontext(Context(prec=12)):
            assert production.build_precontrol_scoring_batch(authority, fold) == result
        # Rebind the *successor's* breadth seam in this regression only.
        # The frozen implementation and its static capability gates stay intact.
        m.setattr(production, "independent_evidence_breadth",
                  original_formula.independent_evidence_breadth)
        with pytest.raises(original_production.ProductionScoringError, match="evidence breadth"):
            production.build_precontrol_scoring_batch(authority, fold)
    assert len(result.rows) == 40 and not result.refusals
    assert {row.signal_arm for row in result.rows} == set(original_production.SignalArm)
