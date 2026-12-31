"""Compare two builds' picks.csv and weights.csv (stop condition D2).

    python -m research.cross_asset_carry.compare DIR_A DIR_B

Prints counts of agreement only. Numbers must match to 1e-9 relative.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

KEYS = ["decision", "root"]
TABLES = {
    "picks.csv": (["held", "far", "price_date", "listed"], ["carry", "activity_volume"]),
    "weights.csv": (["eligible", "class_active", "capped"], ["signal", "vol", "weight"]),
}


def differences(a: pd.DataFrame, b: pd.DataFrame, exact: list[str], close: list[str]) -> dict[str, int]:
    """Rows that differ, per column. ``rows`` counts keys missing on one side."""
    for frame in (a, b):
        if frame.duplicated(KEYS).any():
            raise ValueError("duplicate decision and root")
    both = a.merge(b, on=KEYS, how="outer", suffixes=("_a", "_b"), indicator=True)
    out = {"rows": int((both["_merge"] != "both").sum())}
    both = both[both["_merge"] == "both"]
    for name in exact:
        out[name] = int((both[f"{name}_a"].fillna("") != both[f"{name}_b"].fillna("")).sum())
    for name in close:
        x, y = (pd.to_numeric(both[f"{name}_{side}"]) for side in "ab")
        out[name] = int((~np.isclose(x, y, rtol=1e-9, atol=1e-15, equal_nan=True)).sum())
    return out


def main(first: Path, second: Path) -> int:
    failed = False
    for table, (exact, close) in TABLES.items():
        a, b = (pd.read_csv(folder / table, dtype=str) for folder in (first, second))
        found = differences(a, b, exact, close)
        failed |= any(found.values())
        print(f"{table}: {len(a)} and {len(b)} rows; differing: {found}")
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main(Path(sys.argv[1]), Path(sys.argv[2])))
