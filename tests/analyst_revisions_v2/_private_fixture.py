"""Availability checks for optional local Analyst Revision test packages."""

from pathlib import Path

import pytest


def require_private_package(path: Path, *, missing_reason: str) -> None:
    """Skip an unavailable fixture before invoking its real loader."""
    try:
        present = path.is_dir()
    except PermissionError:
        pytest.skip("local private package access denied")
    if not present:
        pytest.skip(missing_reason)


def require_historical_delta_package() -> None:
    """Check the exact local package used by the historical QC projection tests."""
    from scripts.run_arv2_qcom_exclusion import PACKAGE, delta

    require_private_package(
        PACKAGE / delta.EXPECTED_DELTA_PACKAGE_ID,
        missing_reason="local historical delta package unavailable",
    )
