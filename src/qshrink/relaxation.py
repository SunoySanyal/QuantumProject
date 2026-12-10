"""Dense cycle relaxation of MaxCut (paper eqs. 4a-4d) solved by triangle separation (T3.3).

Variables ``x_uv ∈ [0,1]`` for **every** vertex pair of ``K_n`` (non-edges have weight 0), objective
``max Σ w_uv x_uv``, subject to the four triangle inequalities of every triple ``{t,u,v}``:

    x_tu - x_uv - x_vt <= 0,   -x_tu + x_uv - x_vt <= 0,   -x_tu - x_uv + x_vt <= 0,
    x_tu + x_uv + x_vt <= 2.

There are ``4·C(n,3)`` of them (646,800 for n = 100), so they are added lazily: solve, find the
most violated inequalities among all triples (vectorised), add them, re-solve with a warm start
(HiGHS dual simplex), until no inequality is violated by more than ``tol``. The result equals the
sparse cycle relaxation (2a)-(2c) of the original graph (checked in WP1, docs/THEORY_NOTES.md §3).
"""

from __future__ import annotations

import time
from dataclasses import dataclass

import highspy
import numpy as np

from qshrink.instances import Instance


@dataclass
class RelaxationResult:
    X: np.ndarray  # symmetric n×n matrix of x*_uv (diagonal 0)
    bound: float  # LP optimum = upper bound on MaxCut
    rounds: int
    n_cuts: int  # triangle inequalities in the final LP
    seconds: float
    cuts: np.ndarray | None = None  # (n_cuts, 4) rows (i, j, k, pattern) of the final LP

    def correlations(self) -> np.ndarray:
        """b_uv = 1 - 2 x*_uv (eq. 14); diagonal set to 0."""
        b = 1.0 - 2.0 * self.X
        np.fill_diagonal(b, 0.0)
        return b


# The four inequalities as coefficient patterns on (x_ij, x_jk, x_ik) and right-hand sides.
_PATTERNS = np.array([[1, -1, -1], [-1, 1, -1], [-1, -1, 1], [1, 1, 1]], dtype=float)
_RHS = np.array([0.0, 0.0, 0.0, 2.0])


def _pair_index(n: int) -> np.ndarray:
    """idx[i, j] = column of variable x_ij (i != j) in the LP."""
    idx = -np.ones((n, n), dtype=np.int64)
    iu, ju = np.triu_indices(n, k=1)
    idx[iu, ju] = np.arange(len(iu))
    idx[ju, iu] = idx[iu, ju]
    return idx


def _violated_triangles(X: np.ndarray, tol: float, max_cuts: int) -> np.ndarray:
    """Return rows (i, j, k, pattern) of the most violated triangle inequalities, i<j<k."""
    n = X.shape[0]
    found = []
    # Loop over the middle index j to keep memory at O(n^2) per step.
    for j in range(1, n - 1):
        i = np.arange(j)[:, None]  # i < j
        k = np.arange(j + 1, n)[None, :]  # k > j
        a = X[i, j]  # x_ij, shape (j, 1)
        b = X[j, k]  # x_jk, shape (1, n-j-1)
        c = X[i, k]  # x_ik, shape (j, n-j-1)
        lhs = np.stack([a - b - c, -a + b - c, -a - b + c, a + b + c])
        viol = lhs - _RHS[:, None, None]
        p, ii, kk = np.nonzero(viol > tol)
        if p.size:
            found.append(np.column_stack([ii, np.full_like(ii, j), kk + j + 1, p,
                                          (viol[p, ii, kk] * 1e9).astype(np.int64)]))
    if not found:
        return np.empty((0, 4), dtype=np.int64)
    allv = np.vstack(found)
    if len(allv) > max_cuts:
        allv = allv[np.argsort(-allv[:, 4], kind="stable")[:max_cuts]]
    return allv[:, :4]


def solve_cycle_relaxation(
    inst: Instance,
    tol: float = 1e-6,
    max_cuts_per_round: int = 5000,
    max_rounds: int = 1000,
) -> RelaxationResult:
    """Solve the dense cycle (triangle) relaxation of MaxCut on ``inst``."""
    t0 = time.perf_counter()
    n = inst.n
    if n < 2:
        return RelaxationResult(np.zeros((n, n)), 0.0, 0, 0, time.perf_counter() - t0,
                                np.empty((0, 4), dtype=np.int64))
    idx = _pair_index(n)
    nvar = n * (n - 1) // 2
    cost = np.zeros(nvar)
    for u, v, w in inst.edges:
        cost[idx[u, v]] += w

    h = highspy.Highs()
    h.setOptionValue("output_flag", False)
    h.setOptionValue("simplex_strategy", 1)  # dual simplex: warm-starts well after adding rows
    h.changeObjectiveSense(highspy.ObjSense.kMaximize)
    h.addVars(nvar, np.zeros(nvar), np.ones(nvar))
    h.changeColsCost(nvar, np.arange(nvar, dtype=np.int32), cost)

    n_cuts, rounds = 0, 0
    all_cuts: list[np.ndarray] = []
    X = np.zeros((n, n))
    while rounds < max_rounds:
        h.run()
        status = h.getModelStatus()
        if status != highspy.HighsModelStatus.kOptimal:
            raise RuntimeError(f"LP not solved to optimality: {h.modelStatusToString(status)}")
        sol = np.asarray(h.getSolution().col_value)
        X = np.zeros((n, n))
        iu, ju = np.triu_indices(n, k=1)
        X[iu, ju] = sol
        X[ju, iu] = sol
        rounds += 1
        if n < 3:
            break
        cuts = _violated_triangles(X, tol, max_cuts_per_round)
        if len(cuts) == 0:
            break
        i, j, k, p = cuts.T
        cols = np.column_stack([idx[i, j], idx[j, k], idx[i, k]]).astype(np.int32)
        vals = _PATTERNS[p]
        m = len(cuts)
        h.addRows(m, np.full(m, -highspy.kHighsInf), _RHS[p],
                  3 * m, np.arange(0, 3 * m, 3, dtype=np.int32), cols.ravel(), vals.ravel())
        n_cuts += m
        all_cuts.append(cuts)
    else:
        raise RuntimeError(f"separation did not converge in {max_rounds} rounds")

    bound = float(h.getInfo().objective_function_value)
    cut_rows = np.vstack(all_cuts) if all_cuts else np.empty((0, 4), dtype=np.int64)
    return RelaxationResult(X=X, bound=bound, rounds=rounds, n_cuts=n_cuts,
                            seconds=time.perf_counter() - t0, cuts=cut_rows)
