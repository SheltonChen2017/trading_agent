"""The primary test and pass gates (plan 6 and 7)."""

from __future__ import annotations

import math
from datetime import date

import numpy as np

from . import spec


def _checked(returns, count: int | None = spec.DECISIONS) -> np.ndarray:
    x = np.asarray(returns, dtype=float)
    if x.ndim != 1 or (count is not None and len(x) != count):
        raise ValueError(f"expected {count} returns, got shape {x.shape}")
    if not np.isfinite(x).all():
        raise ValueError("non-finite return")
    return x


def bootstrap_indices(n: int, draws: int = spec.BOOTSTRAP_DRAWS) -> np.ndarray:
    rng = np.random.Generator(np.random.PCG64(spec.BOOTSTRAP_SEED))
    starts = rng.integers(0, n, size=(draws, n))
    restart = rng.random((draws, n)) < spec.BOOTSTRAP_RESTART
    index = np.empty((draws, n), dtype=np.int64)
    index[:, 0] = starts[:, 0]
    for k in range(1, n):
        index[:, k] = np.where(restart[:, k], starts[:, k], (index[:, k - 1] + 1) % n)
    return index


def p_from_hits(hits: int) -> float:
    return (hits + 1) / (spec.BOOTSTRAP_DRAWS + 1)


def bootstrap_p(returns) -> float:
    x = _checked(returns)
    mean = x.mean()
    resampled = (x - mean)[bootstrap_indices(len(x))].mean(axis=1)
    return p_from_hits(int((np.abs(resampled) >= abs(mean)).sum()))


def sharpe(returns) -> float:
    """Annualized Sharpe ratio, or NaN when it is undefined."""
    x = _checked(returns, None)
    deviation = x.std(ddof=1) if len(x) > 1 else 0.0
    # Equal floats can leave a rounding-sized deviation; that is still zero.
    if not deviation > 1e-15:
        return math.nan
    return float(x.mean() / deviation * math.sqrt(12))


def verdict(decision_days: list[date], base, stressed, without_class: dict[str, list[float]]) -> dict:
    """Apply G1 to G4. Undefined statistics fail their gate."""
    x = _checked(base)
    if len(decision_days) != len(x) or decision_days != sorted(set(decision_days)):
        raise ValueError("decision days must be unique, ordered and match the returns")
    if set(without_class) != set(spec.CLASSES):
        raise ValueError("G4 needs every class removed once")
    late = x[[d >= spec.POST_SAMPLE_FROM for d in decision_days]]
    if len(late) != spec.POST_SAMPLE_DECISIONS:
        raise ValueError(f"G2 needs {spec.POST_SAMPLE_DECISIONS} decisions, got {len(late)}")
    p = bootstrap_p(x)
    gates = {
        "G1": bool(x.mean() > 0 and p <= spec.ALPHA),
        "G2": bool(sharpe(late) >= spec.POST_SAMPLE_SHARPE),
        "G3": bool(sharpe(_checked(stressed)) >= spec.STRESS_SHARPE),
        "G4": all(bool(_checked(r).mean() > 0) for r in without_class.values()),
    }
    label = "FAIL" if not gates["G1"] else "PASS" if all(gates.values()) else "FAIL, FRAGILE"
    return {"p": p, "gates": gates, "verdict": label}
