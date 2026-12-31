"""Read-only loader for the vendor archives. Nothing is copied or written."""

from __future__ import annotations

import hashlib
import re
import zipfile
from datetime import date
from pathlib import Path

import pandas as pd

from . import spec
from .dates import month_index

_NAME = re.compile(r"^([A-Z0-9]+)_([FGHJKMNQUVXZ])(\d\d)_1day\.txt$")
_COLUMNS = ["day", "open", "high", "low", "close", "volume", "interest"]


class ArchiveMismatch(RuntimeError):
    """The file is not the one the plan names (stop condition D1)."""


def verify(path: Path) -> None:
    with Path(path).open("rb") as handle:
        digest = hashlib.file_digest(handle, "sha256").hexdigest()
    if digest != spec.ARCHIVE_SHA256:
        raise ArchiveMismatch(f"archive SHA-256 is {digest}")


def _parse(handle) -> pd.DataFrame:
    frame = pd.read_csv(handle, header=None).reindex(columns=range(7))
    frame.columns = _COLUMNS
    frame["day"] = pd.to_datetime(frame["day"]).dt.date
    if frame["day"].duplicated().any():
        raise ValueError("duplicate day in a contract file")
    frame["interest"] = frame["interest"].fillna(0)
    return frame.set_index("day").sort_index()[["close", "volume", "interest"]]


def load_root(path: Path, root: str) -> dict[int, pd.DataFrame]:
    """All listed contracts of one root, keyed by delivery month index."""
    out: dict[int, pd.DataFrame] = {}
    with zipfile.ZipFile(path) as bundle:
        for name in bundle.namelist():
            match = _NAME.match(name.rsplit("/", 1)[-1])
            if match and match[1] == root:
                month = month_index(2000 + int(match[3]), spec.MONTH_CODES.index(match[2]) + 1)
                with bundle.open(name) as handle:
                    out[month] = _parse(handle)
    if not out:
        raise LookupError(f"no contracts for {root}")
    return out


def load_sessions(path: Path) -> list[date]:
    """NYSE sessions: the days of the daily SPY file."""
    with zipfile.ZipFile(path) as bundle:
        names = [n for n in bundle.namelist() if n.rsplit("/", 1)[-1].startswith("SPY_")]
        if len(names) != 1:
            raise LookupError("expected exactly one SPY file")
        with bundle.open(names[0]) as handle:
            return list(pd.to_datetime(pd.read_csv(handle, header=None, usecols=[0])[0]).dt.date)
