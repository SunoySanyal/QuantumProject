"""QAOA parameters (T4.3): the paper's estimate (eq. 37) and the grid search of §6.1."""

from __future__ import annotations

import math

import numpy as np

from qshrink import qaoa_analytic
from qshrink.instances import Instance

GRID_STEP = 0.1


def estimate_parameters(inst: Instance) -> tuple[float, float]:
    """γ̄ = (1/ā) arctan(1/√(d̄-1)), β̄ = π/8 (eq. 37); ā = mean |w| (38), d̄ = 2|E|/|V| (A16).

    For d̄ <= 1 the arctan argument is infinite, giving γ̄ = π/(2ā). Graphs without edges return
    γ̄ = 0 (any value gives the same, trivial, state).
    """
    beta = math.pi / 8
    if inst.m == 0:
        return 0.0, beta
    abar, dbar = inst.mean_abs_weight(), inst.mean_degree()
    gamma = math.pi / 2 / abar if dbar <= 1 else math.atan(1 / math.sqrt(dbar - 1)) / abar
    return gamma, beta


def corollary_parameters(a: float, d: int) -> tuple[float, float]:
    """Optimal parameters of Corollary 5.2 (eq. 34): triangle-free, d-regular, w ∈ {-a, a}."""
    return (math.pi / 2 / a if d == 1 else math.atan(1 / math.sqrt(d - 1)) / a), math.pi / 8


def paper_grid(step: float = GRID_STEP) -> np.ndarray:
    """0, 0.1, ..., 1.5: the grid on [0, π/2] with step 0.1 used for (γ, β) in §6.1."""
    return np.arange(0.0, math.pi / 2 + 1e-12, step)


def grid_search(inst: Instance, gammas: np.ndarray | None = None,
                betas: np.ndarray | None = None) -> dict:
    """Evaluate F on the grid (analytic, ideal). Returns the grid, argmax and extremes."""
    gammas = paper_grid() if gammas is None else np.asarray(gammas, float)
    betas = paper_grid() if betas is None else np.asarray(betas, float)
    F = qaoa_analytic.expectation_grid(inst, gammas, betas)
    i, j = np.unravel_index(int(np.argmax(F)), F.shape)
    return {"gammas": gammas, "betas": betas, "F": F, "best": (float(gammas[i]), float(betas[j])),
            "max": float(F.max()), "min": float(F.min())}
