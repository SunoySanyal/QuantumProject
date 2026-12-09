"""Exact MaxCut / MinCut.

- :func:`solve_brute_force` for n <= 24 (vectorised enumeration, returns the optimal cut).
- :func:`solve_exact`: brute force when small, otherwise the MIP below.
- :func:`solve_cut_mip`: mixed-integer program solved with HiGHS (open source, no licence).
  WP3 may add a Gurobi variant; HiGHS is the default because the Gurobi licence is unavailable.

MIP model: vertex variables ``y_v ∈ {0,1}``, edge variables ``z_uv ∈ [0,1]`` with
``z_uv = y_u XOR y_v`` enforced by the four standard linear inequalities, objective
``max Σ w_uv z_uv`` (or min). The last vertex is fixed to 0 to remove the mirror symmetry.
"""

from __future__ import annotations

import time
from dataclasses import dataclass

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import coo_matrix

from qshrink.instances import BRUTE_FORCE_MAX_N, Instance


@dataclass
class CutResult:
    value: float | None  # best cut found
    bound: float | None  # proven bound (upper bound for max, lower bound for min)
    optimal: bool
    x: np.ndarray | None  # 0/1 assignment of the best cut
    seconds: float | None = None


def solve_cut_mip(inst: Instance, sense: str = "max", time_limit: float = 300.0) -> CutResult:
    """Solve MaxCut (``sense="max"``) or MinCut (``sense="min"``) exactly with HiGHS."""
    if sense not in ("max", "min"):
        raise ValueError("sense must be 'max' or 'min'")
    n, m = inst.n, inst.m
    if m == 0:
        return CutResult(0.0, 0.0, True, np.zeros(n, dtype=int), 0.0)
    sign = 1.0 if sense == "max" else -1.0
    us = np.array([e[0] for e in inst.edges])
    vs = np.array([e[1] for e in inst.edges])
    zs = n + np.arange(m)

    c = np.zeros(n + m)
    c[n:] = -sign * inst.weights()  # milp minimises

    k = np.arange(m)
    rows = np.concatenate([4 * k] * 3 + [4 * k + 1] * 3 + [4 * k + 2] * 3 + [4 * k + 3] * 3)
    cols = np.concatenate([zs, us, vs] * 4)
    vals = np.concatenate([
        np.ones(m), -np.ones(m), -np.ones(m),   # z - yu - yv <= 0
        np.ones(m), np.ones(m), np.ones(m),     # z + yu + yv <= 2
        -np.ones(m), np.ones(m), -np.ones(m),   # -z + yu - yv <= 0
        -np.ones(m), -np.ones(m), np.ones(m),   # -z - yu + yv <= 0
    ])
    a = coo_matrix((vals, (rows, cols)), shape=(4 * m, n + m)).tocsr()
    ub = np.tile([0.0, 2.0, 0.0, 0.0], m)
    lb = np.full(4 * m, -np.inf)

    upper = np.ones(n + m)
    upper[n - 1] = 0.0  # symmetry breaking
    t0 = time.perf_counter()
    res = milp(
        c,
        constraints=LinearConstraint(a, lb, ub),
        integrality=np.r_[np.ones(n), np.zeros(m)],
        bounds=Bounds(np.zeros(n + m), upper),
        options={"time_limit": time_limit, "disp": False},
    )
    if res.x is None:
        return CutResult(None, None, False, None, time.perf_counter() - t0)
    x = np.round(res.x[:n]).astype(int)
    value = inst.cut_value(x)
    bound = getattr(res, "mip_dual_bound", None)
    return CutResult(
        value=value,
        bound=None if bound is None else -sign * float(bound),
        optimal=res.status == 0,
        x=x,
        seconds=time.perf_counter() - t0,
    )


def solve_brute_force(inst: Instance, sense: str = "max") -> CutResult:
    """Exact optimum and an optimal assignment by enumerating all 2^(n-1) cuts."""
    if sense not in ("max", "min"):
        raise ValueError("sense must be 'max' or 'min'")
    n = inst.n
    if n > BRUTE_FORCE_MAX_N:
        raise ValueError(f"brute force limited to n <= {BRUTE_FORCE_MAX_N}, got {n}")
    t0 = time.perf_counter()
    if n <= 1 or not inst.edges:
        return CutResult(0.0, 0.0, True, np.zeros(n, dtype=int), 0.0)
    us = np.array([e[0] for e in inst.edges])
    vs = np.array([e[1] for e in inst.edges])
    ws = inst.weights()
    sign = 1.0 if sense == "max" else -1.0
    best_val, best_idx = -np.inf, 0
    chunk = 1 << 16
    for start in range(0, 2 ** (n - 1), chunk):
        idx = np.arange(start, min(start + chunk, 2 ** (n - 1)), dtype=np.int64)
        bits = ((idx[:, None] >> np.arange(n - 1)) & 1).astype(np.int8)
        bits = np.hstack([bits, np.zeros((len(idx), 1), dtype=np.int8)])
        vals = sign * ((bits[:, us] != bits[:, vs]) @ ws)
        k = int(np.argmax(vals))
        if vals[k] > best_val:
            best_val, best_idx = float(vals[k]), int(idx[k])
    x = np.r_[(best_idx >> np.arange(n - 1)) & 1, 0].astype(int)
    value = inst.cut_value(x)
    return CutResult(value, value, True, x, time.perf_counter() - t0)


def solve_exact(inst: Instance, sense: str = "max", time_limit: float = 300.0) -> CutResult:
    """Brute force for n <= 20, HiGHS MIP otherwise."""
    if inst.n <= 20:
        return solve_brute_force(inst, sense)
    return solve_cut_mip(inst, sense, time_limit=time_limit)


def solve_cut_lp_certificate(inst: Instance, sense: str = "max", tol: float = 1e-6) -> CutResult:
    """Try to prove optimality with the cycle relaxation alone.

    If the LP optimum is integral it *is* a cut, so its value equals the bound and is optimal.
    Otherwise returns ``optimal=False`` with the LP bound (and no cut).
    """
    from qshrink.relaxation import solve_cycle_relaxation

    if sense not in ("max", "min"):
        raise ValueError("sense must be 'max' or 'min'")
    target = inst
    if sense == "min":
        target = Instance(inst.name, inst.n, [(u, v, -w) for u, v, w in inst.edges])
    t0 = time.perf_counter()
    r = solve_cycle_relaxation(target)
    sign = 1.0 if sense == "max" else -1.0
    if not np.allclose(r.X, np.round(r.X), atol=tol):
        return CutResult(None, sign * r.bound, False, None, time.perf_counter() - t0)
    x = np.round(r.X[0]).astype(int)  # side relative to vertex 0
    value = inst.cut_value(x)
    if abs(sign * value - r.bound) > 1e-6 * max(1.0, abs(r.bound)):
        return CutResult(value, sign * r.bound, False, x, time.perf_counter() - t0)
    return CutResult(value, value, True, x, time.perf_counter() - t0)
