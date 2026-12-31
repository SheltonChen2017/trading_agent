"""Exercise the prospective validator with bounded, synthetic result statistics."""

import pytest

from scripts import arv2_r348_legacy_result_checks as checks

from .test_r348_legacy_result import fixture, refresh, validate


def _validate(value):
    return checks.validate_statistics(
        value["statistics"], candidate_record=value["candidate"],
        evaluation_sessions=value["sessions"],
    )


@pytest.fixture
def consistent_fixture(fixture):
    for row in fixture["aggregate"]["sleeve_diagnostics"]["rows"]:
        # The imported synthetic fixture extended decision_count from its
        # historical period. Align its uncovered count with that census.
        row[4] = row[2] - row[3]
    refresh(fixture)
    return fixture


def test_valid_producer_consistency_retains_acceptance_and_identifies_new_contract(consistent_fixture):
    result = _validate(consistent_fixture)
    assert result["accepted"] is True
    assert result["schema"] == checks.SCHEMA
    assert result["subperiod_path_metrics_independently_recomputed"] is False
    assert result["paper_or_live_ready"] is False


@pytest.mark.parametrize(
    ("notional", "fees"),
    [("10000", "0"), ("10000", "20"), ("0", "0"), ("1e-999999", "0")],
)
def test_refuses_rehashed_fee_totals_inconsistent_with_the_10_bps_rule(consistent_fixture, notional, fees):
    consistent_fixture["aggregate"]["execution"].update(
        total_filled_notional=notional, modeled_fee_amount=fees, actual_engine_fee_amount=fees,
    )
    refresh(consistent_fixture)
    assert validate(consistent_fixture)["accepted"] is True
    with pytest.raises(checks.Refused, match="^fees$"):
        _validate(consistent_fixture)


def test_allows_last_place_rounding_between_separately_aggregated_amounts(consistent_fixture):
    fees = "10.00000000000000000000000001"
    consistent_fixture["aggregate"]["execution"].update(modeled_fee_amount=fees, actual_engine_fee_amount=fees)
    refresh(consistent_fixture)
    assert _validate(consistent_fixture)["accepted"] is True


def test_exact_axis_refuses_same_census_holiday_substitution(consistent_fixture):
    sessions = set(consistent_fixture["sessions"])
    assert "2021-01-06" in sessions and "2021-01-18" not in sessions
    sessions.remove("2021-01-06")
    sessions.add("2021-01-18")
    consistent_fixture["sessions"] = tuple(sorted(sessions))
    assert checks.legacy._axis(consistent_fixture["sessions"]) == consistent_fixture["sessions"]
    with pytest.raises(checks.Refused, match="^axis$"):
        _validate(consistent_fixture)


@pytest.mark.parametrize("fault", ["annual_observations", "annual_decisions", "year_to_date_metrics"])
def test_refuses_rehashed_diagnostics_that_disagree_with_same_run_evidence(consistent_fixture, fault):
    diagnostics = consistent_fixture["diagnostic"]
    annual = diagnostics["annual_account_rows"]
    if fault == "annual_observations":
        annual[0][1] -= 1
        annual[1][1] += 1
    elif fault == "annual_decisions":
        rows = diagnostics["year_universe_rows"]
        rows[0][2] -= 1
        next(row for row in rows if row[1] == rows[0][1] and row[0] != rows[0][0])[2] += 1
    else:
        annual[-1][6:9] = ["-0.2", "0.3", "1"]
    refresh(consistent_fixture)
    assert validate(consistent_fixture)["accepted"] is True
    with pytest.raises(checks.Refused, match="^diagnostics$"):
        _validate(consistent_fixture)


def test_completed_invalid_result_remains_a_readable_three_statistic_refusal(consistent_fixture):
    aggregate = consistent_fixture["aggregate"]
    aggregate["run_valid"] = aggregate["execution"]["run_valid"] = False
    aggregate["execution"]["execution_failure"] = True
    refresh(consistent_fixture)
    consistent_fixture["statistics"].pop(checks.legacy.STATISTIC_NAMES[3])
    result = _validate(consistent_fixture)
    assert result["accepted"] is False
    assert result["periods"] is None


@pytest.mark.parametrize("fault", ["coverage_count", "etf_weight", "tracking", "status_count"])
def test_refuses_rehashed_aggregate_contradictions(consistent_fixture, fault):
    aggregate = consistent_fixture["aggregate"]
    first_sleeve = aggregate["sleeve_diagnostics"]["rows"][0]
    if fault == "coverage_count":
        first_sleeve[4] = 900
    elif fault == "etf_weight":
        first_sleeve[8] = "-1"
    elif fault == "tracking":
        aggregate["execution"].update(
            mean_target_weight_l1_error="0.02", maximum_target_weight_l1_error="0.01",
        )
    else:
        first_sleeve[11] = {"FULL_STOCK_SLOTS": first_sleeve[2]}
    refresh(consistent_fixture)
    assert validate(consistent_fixture)["accepted"] is True
    with pytest.raises(checks.Refused, match="^aggregate$"):
        _validate(consistent_fixture)
