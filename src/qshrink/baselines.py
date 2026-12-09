"""Classical baselines (T3.7): coin flipping and Goemans-Williamson."""

from __future__ import annotations

from dataclasses import dataclass

import cvxpy as cp
import numpy as np

from qshrink.instances import Instance


def cut_values(inst: Instance, xs: np.ndarray) -> np.ndarray:
    """Cut values of an (N, n) array of 0/1 assignments."""
    xs = np.asarray(xs, dtype=np.int8)
    if not inst.edges:
        return np.zeros(len(xs))
    u = np.array([e[0] for e in inst.edges])
    v = np.array([e[1] for e in inst.edges])
    return (xs[:, u] != xs[:, v]) @ inst.weights()


def coin_flip_expected(inst: Instance) -> float:
    """Expected cut of independent fair coin flips: every edge is cut with probability 1/2."""
    return float(inst.weights().sum() / 2)


def coin_flip_samples(inst: Instance, shots: int, rng: np.random.Generator) -> np.ndarray:
    return cut_values(inst, rng.integers(0, 2, size=(shots, inst.n)))


@dataclass
class GWResult:
    sdp_bound: float
    mean_cut: float
    best_cut: float
    best_x: np.ndarray
    cuts: np.ndarray  # one value per hyperplane


def goemans_williamson(
    inst: Instance, hyperplanes: int = 1000, rng: np.random.Generator | None = None,
    solver: str | None = None,
) -> GWResult:
    """GW: SDP ``max ½ Σ_uv w_uv (1 - X_uv)``, X ⪰ 0, diag(X) = 1, then hyperplane rounding.

    The 0.878 guarantee holds for non-negative weights only. We report the mean over
    ``hyperplanes`` roundings and the best one (ambiguity A10).
    """
    rng = rng or np.random.default_rng()
    n = inst.n
    w = np.zeros((n, n))
    for u, v, wt in inst.edges:
        w[u, v] += wt
        w[v, u] += wt
    X = cp.Variable((n, n), PSD=True)
    obj = cp.Maximize(cp.sum(cp.multiply(w, 1 - X)) / 4)  # ½ Σ_edges w(1-X); w counts each twice
    prob = cp.Problem(obj, [cp.diag(X) == 1])
    prob.solve(solver=solver)
    evals, evecs = np.linalg.eigh((X.value + X.value.T) / 2)
    vecs = evecs * np.sqrt(np.clip(evals, 0, None))  # rows = vertex vectors
    r = rng.standard_normal((hyperplanes, n))
    xs = (r @ vecs.T >= 0).astype(np.int8)
    cuts = cut_values(inst, xs)
    k = int(np.argmax(cuts))
    return GWResult(float(prob.value), float(cuts.mean()), float(cuts[k]), xs[k], cuts)
