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

import os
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


def default_solver() -> str:
    """Exact solver for n > 20: ``$QSHRINK_EXACT_SOLVER`` (``highs`` or ``gurobi``), else highs."""
    return os.environ.get("QSHRINK_EXACT_SOLVER", "highs").lower()


def solve_exact(inst: Instance, sense: str = "max", time_limit: float = 300.0,
                solver: str | None = None) -> CutResult:
    """Brute force for n <= 20; otherwise the chosen MIP solver.

    ``solver``: ``"highs"`` (open source; easy edge MIP first, then the triangle-cut MIP) or
    ``"gurobi"`` (needs a licence). Default from :func:`default_solver`.
    """
    if inst.n <= 20:
        return solve_brute_force(inst, sense)
    solver = (solver or default_solver()).lower()
    if solver == "gurobi":
        return solve_cut_gurobi(inst, sense, time_limit=time_limit)
    if solver != "highs":
        raise ValueError(f"unknown solver {solver!r}")
    quick = solve_cut_mip(inst, sense, time_limit=min(30.0, time_limit))
    if quick.optimal:
        return quick
    return solve_cut_triangle_mip(inst, sense, time_limit=time_limit)


def solve_cut_gurobi(inst: Instance, sense: str = "max", time_limit: float = 300.0) -> CutResult:
    """Exact MaxCut/MinCut with Gurobi's binary quadratic solver (requires a licence)."""
    import gurobipy as gp
    from gurobipy import GRB

    t0 = time.perf_counter()
    n = inst.n
    with gp.Env(params={"OutputFlag": 0}) as env, gp.Model(env=env) as m:
        y = m.addVars(n, vtype=GRB.BINARY)
        m.addConstr(y[n - 1] == 0)  # symmetry
        obj = gp.quicksum(w * (y[u] + y[v] - 2 * y[u] * y[v]) for u, v, w in inst.edges)
        m.setObjective(obj, GRB.MAXIMIZE if sense == "max" else GRB.MINIMIZE)
        m.Params.TimeLimit = time_limit
        m.Params.MIPGap = 0.0
        m.optimize()
        if m.SolCount == 0:
            return CutResult(None, m.ObjBound, False, None, time.perf_counter() - t0)
        x = np.array([int(round(y[i].X)) for i in range(n)])
        return CutResult(inst.cut_value(x), float(m.ObjBound), m.Status == GRB.OPTIMAL, x,
                         time.perf_counter() - t0)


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


def solve_cut_triangle_mip(
    inst: Instance, sense: str = "max", time_limit: float = 600.0, verbose: bool = False,
) -> CutResult:
    """Exact MaxCut/MinCut: binary pair variables on K_n with lazily added triangle inequalities.

    Integer points satisfying all triangle inequalities of K_n are exactly the cuts, so this
    formulation is exact and its LP relaxation is the (strong) cycle relaxation. Procedure:

    1. solve the cycle relaxation (its cuts seed the MIP; if it is integral we are done);
    2. solve the MIP with HiGHS over the current triangle inequalities;
    3. if the integer solution violates any triangle inequality, add those and go to 2.

    Open-source alternative to a Gurobi model while no licence is available.
    """
    import highspy

    from qshrink.relaxation import (
        _PATTERNS,
        _RHS,
        _pair_index,
        _violated_triangles,
        solve_cycle_relaxation,
    )

    if sense not in ("max", "min"):
        raise ValueError("sense must be 'max' or 'min'")
    t0 = time.perf_counter()
    sign = 1.0 if sense == "max" else -1.0
    target = inst if sense == "max" else Instance(
        inst.name, inst.n, [(u, v, -w) for u, v, w in inst.edges])
    lp = solve_cycle_relaxation(target)
    if np.allclose(lp.X, np.round(lp.X), atol=1e-6):
        x = np.round(lp.X[0]).astype(int)
        val = inst.cut_value(x)
        return CutResult(val, val, True, x, time.perf_counter() - t0)

    n = inst.n
    idx = _pair_index(n)
    nvar = n * (n - 1) // 2
    cost = np.zeros(nvar)
    for u, v, w in target.edges:
        cost[idx[u, v]] += w
    h = highspy.Highs()
    h.setOptionValue("output_flag", verbose)
    h.changeObjectiveSense(highspy.ObjSense.kMaximize)
    h.addVars(nvar, np.zeros(nvar), np.ones(nvar))
    h.changeColsCost(nvar, np.arange(nvar, dtype=np.int32), cost)
    h.changeColsIntegrality(nvar, np.arange(nvar, dtype=np.int32),
                            np.full(nvar, highspy.HighsVarType.kInteger))

    def add(cuts: np.ndarray) -> None:
        i, j, k, p = cuts.T
        cols = np.column_stack([idx[i, j], idx[j, k], idx[i, k]]).astype(np.int32)
        m = len(cuts)
        h.addRows(m, np.full(m, -highspy.kHighsInf), _RHS[p], 3 * m,
                  np.arange(0, 3 * m, 3, dtype=np.int32), cols.ravel(), _PATTERNS[p].ravel())

    add(lp.cuts)
    best_bound = lp.bound
    while True:
        remaining = time_limit - (time.perf_counter() - t0)
        if remaining <= 0:
            return CutResult(None, sign * best_bound, False, None, time.perf_counter() - t0)
        h.setOptionValue("time_limit", remaining)
        h.run()
        info = h.getInfo()
        best_bound = min(best_bound, info.mip_dual_bound)
        status = h.getModelStatus()
        sol = np.asarray(h.getSolution().col_value)
        if status != highspy.HighsModelStatus.kOptimal:
            return CutResult(None, sign * best_bound, False, None, time.perf_counter() - t0)
        X = np.zeros((n, n))
        iu, ju = np.triu_indices(n, k=1)
        X[iu, ju] = np.round(sol)
        X[ju, iu] = X[iu, ju]
        viol = _violated_triangles(X, 0.5, 100_000)
        if len(viol) == 0:
            x = X[0].astype(int)
            val = inst.cut_value(x)
            return CutResult(val, val, True, x, time.perf_counter() - t0)
        add(viol)
