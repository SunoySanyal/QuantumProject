"""Evaluation metrics (T3.8): approximation ratio (eq. 41) and relative deviation (eqs. 39-40)."""

from __future__ import annotations

import numpy as np


def approximation_ratio(value, cmin: float, cmax: float):
    """r = (<C> - C_min) / (C_max - C_min) ∈ [0, 1] (eq. 41). Works on scalars or arrays."""
    if cmax == cmin:
        raise ValueError("cmax == cmin: approximation ratio undefined")
    return (np.asarray(value, dtype=float) - cmin) / (cmax - cmin) if np.ndim(value) else \
        (float(value) - cmin) / (cmax - cmin)


def relative_deviation(values_on_grid: np.ndarray, value_at_estimate: float) -> float:
    """(max F - F(γ̄, β̄)) / (max F - min F), max/min over the grid (eqs. 39-40)."""
    v = np.asarray(values_on_grid, dtype=float)
    span = v.max() - v.min()
    if span == 0:
        return 0.0
    return float((v.max() - value_at_estimate) / span)
