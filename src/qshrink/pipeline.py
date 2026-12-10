"""End-to-end solver (T4.7):

    correlations → shrink k vertices → solve the shrunk graph → unshrink → evaluate

Correlation sources (``correlations=``):

* ``"lp"``        - cycle relaxation solved once (paper §6.2);
* ``"lp_resolve"``- cycle relaxation re-solved after every merge (paper §6.3);
* ``"random"``    - all-zero correlations, random pair order (needs ``seed``);
* ``"rqaoa"``     - depth-1 QAOA correlations, recomputed after every merge (paper §6.3).

Solvers for the shrunk graph (``solver=``):

* ``"ip"``             - exact (brute force / HiGHS); the paper's solid lines;
* ``"qaoa_exact"``     - ⟨C⟩ of depth-1 QAOA at (γ̄, β̄) computed analytically (infinite shots);
* ``"qaoa_ideal"``     - sampled on the noiseless Aer simulator (paper: "QAOA simulated");
* ``"qaoa_noisy:<Fake>"`` - sampled on Aer with a fake IBM device's noise;
* ``"qaoa_ibm:<name>"``- sampled on real IBM hardware;
* ``"coin"``           - independent fair coin per vertex (sampled), the paper's dotted lines.

Every QAOA/coin sample is mapped back to the original graph and its cut evaluated there; the
result is the mean original cut ⟨C⟩ and r = (⟨C⟩ - C_min)/(C_max - C_min) (eq. 41).
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from qshrink import qaoa_analytic
from qshrink.baselines import coin_flip_expected, cut_values
from qshrink.exact import solve_exact
from qshrink.instances import Instance
from qshrink.metrics import approximation_ratio
from qshrink.qaoa_params import estimate_parameters
from qshrink.rqaoa import rqaoa_shrink
from qshrink.shrinking import (
    Shrunk,
    lp_correlations,
    shrink,
    shrink_iteratively,
    zero_correlations,
)


@dataclass
class PipelineResult:
    instance: str
    num_shrunk: int
    correlations: str
    solver: str
    mean_cut: float  # ⟨C⟩ on the original graph
    ratio: float | None  # eq. (41), None if cmax/cmin unknown
    best_cut: float  # best sampled / exact cut on the original graph
    params: tuple[float, float] | None = None
    shots: int | None = None
    metadata: dict = field(default_factory=dict)


def make_shrunk(inst: Instance, num_shrunk: int, correlations: str = "lp",
                seed: int | None = None, b_lp: np.ndarray | None = None) -> Shrunk:
    if correlations == "lp":
        b = lp_correlations(inst) if b_lp is None else b_lp
        return shrink(inst, b, num_shrunk)
    if correlations == "lp_resolve":
        return shrink_iteratively(inst, lp_correlations, num_shrunk)
    if correlations == "random":
        return shrink(inst, zero_correlations(inst.n), num_shrunk, rng=np.random.default_rng(seed))
    if correlations == "rqaoa":
        return rqaoa_shrink(inst, num_shrunk)
    raise ValueError(f"unknown correlations {correlations!r}")


def solve_shrunk(s: Shrunk, solver: str = "ip", shots: int = 10_000, seed: int | None = None,
                 ) -> tuple[float, float, tuple[float, float] | None, dict]:
    """Return (mean original cut, best original cut, params, metadata) for one solver."""
    g, orig = s.graph, s.original
    if solver == "ip":
        res = solve_exact(g, "max")
        if not res.optimal:
            raise RuntimeError(f"exact solve of {g.name} not proven optimal")
        val = orig.cut_value(s.unshrink(res.x))
        return val, val, None, {}
    if solver == "qaoa_exact":
        gamma, beta = estimate_parameters(g)
        mean = (qaoa_analytic.expectation(g, gamma, beta) if g.m else 0.0) + s.offset
        return float(mean), float("nan"), (gamma, beta), {}
    if solver == "coin":
        rng = np.random.default_rng(seed)
        xs = rng.integers(0, 2, size=(shots, g.n), dtype=np.int8)
        cuts = cut_values(orig, s.unshrink_many(xs))
        return float(cuts.mean()), float(cuts.max()), None, {
            "expected": coin_flip_expected(g) + s.offset}
    if solver.startswith("qaoa_"):
        from qshrink.qaoa_circuit import sample

        spec = solver.removeprefix("qaoa_")
        gamma, beta = estimate_parameters(g)
        r = sample(g, [[gamma, beta]], spec, shots=shots, seed=seed)
        cuts = cut_values(orig, s.unshrink_many(r.bits[0]))
        return float(cuts.mean()), float(cuts.max()), (gamma, beta), r.metadata
    raise ValueError(f"unknown solver {solver!r}")


def run(inst: Instance, num_shrunk: int, correlations: str = "lp", solver: str = "ip",
        shots: int = 10_000, seed: int | None = None,
        b_lp: np.ndarray | None = None) -> PipelineResult:
    """One end-to-end run. ``b_lp`` lets callers reuse one LP solve for many k."""
    s = make_shrunk(inst, num_shrunk, correlations, seed=seed, b_lp=b_lp)
    mean, best, params, meta = solve_shrunk(s, solver, shots=shots, seed=seed)
    ratio = None
    if inst.cmax is not None and inst.cmin is not None and inst.cmax != inst.cmin:
        ratio = approximation_ratio(mean, inst.cmin, inst.cmax)
    meta = {**meta, "shrunk_n": s.graph.n, "shrunk_m": s.graph.m, "offset": s.offset}
    return PipelineResult(inst.name, num_shrunk, correlations, solver, mean, ratio, best, params,
                          shots if solver.startswith(("qaoa_", "coin")) and solver != "qaoa_exact"
                          else None, meta)
