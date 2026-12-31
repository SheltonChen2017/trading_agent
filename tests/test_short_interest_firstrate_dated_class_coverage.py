"""Private aggregate regressions over the original fabricated USB/native join."""
import copy

import pytest

import research.short_interest_etf.firstrate_dated_class_coverage as coverage
from test_short_interest_firstrate_native_candidates import class_reference, native, prepared
from test_short_interest_native_dated_identity import row


def _original_join(monkeypatch, *, source=None, entries=None, with_count=False):
    module, rows = prepared(monkeypatch, **({} if source is None else source))
    dated, index, original = native(entries=entries)
    reference = class_reference(original) if with_count else None
    candidate = module.bind_first_rate_native_candidates(rows, dated, index, class_reference=reference)
    # The established fixture binds its ZIP aliases at module birth. The real
    # candidate factory and iterator are the types consumed by the projection.
    monkeypatch.setattr(coverage, "candidates", module)
    return candidate, rows


def test_private_projection_binds_date_class_without_count_and_separates_year(monkeypatch):
    candidate, source = _original_join(monkeypatch, source={
        "full": "2023-02-28,12,4,3\n2023-03-15,10,5,2\nBAD,9,3,3\n",
        "year": "2023-02-28,12,4,3\n",
    })
    boundaries = []
    value = coverage.measure_dated_class_coverage(candidate, boundary=boundaries.append)
    assert boundaries == list(range(5))
    assert value["source_rows_emitted"] == source.private_summary()["all_lexical_rows_visited"] == 4
    assert value["source_row_inventory_sha256"] == source.sha256
    assert value["candidate_sha256"] == candidate.sha256
    assert value["role_summaries"]["full"] == {
        "rows": 3, "exact_dated_class_candidate_rows": 1,
        "distinct_exact_dated_class_candidates": 1, "quarantined_USB_rows": 1,
        "dated_identity_unobserved_rows": 1, "dated_identity_ambiguous_rows": 0,
        "other_dated_identity_refused_rows": 0,
    }
    assert value["role_summaries"]["year"] == {
        "rows": 1, "exact_dated_class_candidate_rows": 1,
        "distinct_exact_dated_class_candidates": 1, "quarantined_USB_rows": 0,
        "dated_identity_unobserved_rows": 0, "dated_identity_ambiguous_rows": 0,
        "other_dated_identity_refused_rows": 0,
    }
    assert coverage.validate_coverage_summary(value) is None
    assert value["authority"] == coverage.coverage_authority()
    assert value["authority"]["recovery_reduction_authorized"] is False
    assert not any(part in repr(value) for part in ("permaticker", "BBG", "2023-02-28", "SYN"))


@pytest.mark.parametrize(("entries", "counter"), [
    ([row(), row()], "dated_identity_ambiguous_rows"),
    ([row(share_class_figi="BBG000000001")], "other_dated_identity_refused_rows"),
])
def test_ambiguous_or_equal_composite_pairs_never_count_as_exact(monkeypatch, entries, counter):
    candidate, unused_source = _original_join(monkeypatch, entries=entries)
    value = coverage.measure_dated_class_coverage(candidate, boundary=lambda unused: None)
    for role in value["role_summaries"].values():
        assert role[counter] == role["rows"] == 1
        assert role["exact_dated_class_candidate_rows"] == role["distinct_exact_dated_class_candidates"] == 0


def test_no_passing_coverage_on_incomplete_original_or_count_reference(monkeypatch):
    candidate, unused_source = _original_join(monkeypatch)
    error = RuntimeError("FABRICATED_INTERRUPTION")

    def interrupt(processed):
        if processed == 1:
            raise error

    with pytest.raises(RuntimeError) as caught:
        coverage.measure_dated_class_coverage(candidate, boundary=interrupt)
    assert caught.value is error
    with pytest.raises(ValueError, match="latched"):
        candidate.private_summary()

    candidate, unused_source = _original_join(monkeypatch, with_count=True)
    with pytest.raises(coverage.FirstRateDatedCoverageRefusal, match="dated_class_coverage_scope"):
        coverage.measure_dated_class_coverage(candidate, boundary=lambda unused: None)


def test_packet_summary_refuses_aliases_nonconservation_and_scope_changes(monkeypatch):
    candidate, unused_source = _original_join(monkeypatch)
    value = coverage.measure_dated_class_coverage(candidate, boundary=lambda unused: None)
    for path, replacement in (
        (("scope",), "vendor_alias_verified"),
        (("authority", "point_in_time_data"), 0),
        (("authority", "source_admitted"), True),
        (("source_rows_emitted",), 3),
        (("candidate_sha256",), "A" * 64),
        (("role_summaries", "year", "rows"), True),
        (("role_summaries", "full", "rows"), 2),
        (("role_summaries", "full", "distinct_exact_dated_class_candidates"), 0),
    ):
        changed = copy.deepcopy(value)
        owner = changed
        for key in path[:-1]:
            owner = owner[key]
        owner[path[-1]] = replacement
        with pytest.raises(coverage.FirstRateDatedCoverageRefusal, match="dated_class_coverage_summary"):
            coverage.validate_coverage_summary(changed)

    with pytest.raises(coverage.FirstRateDatedCoverageRefusal, match="dated_class_coverage_original"):
        coverage.measure_dated_class_coverage(iter(()), boundary=lambda unused: None)
