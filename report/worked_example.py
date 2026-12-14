"""Reproduce the numbers of the report's appendix (worked example on K6 with normal weights).

Run from the repository root:  python report/worked_example.py
Hardware and random-shrinking values in the appendix come from data/results/table2/fig5_curves.csv.
"""
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from qshrink import qaoa_analytic  # noqa: E402
from qshrink import qaoa_statevector as sv  # noqa: E402
from qshrink.instances import load_instance  # noqa: E402
from qshrink.metrics import approximation_ratio  # noqa: E402
from qshrink.qaoa_params import estimate_parameters  # noqa: E402
from qshrink.shrinking import shrink  # noqa: E402

g = load_instance(ROOT / "data/instances/table2/k6n.json")
print(f"C_max = {g.cmax:.3f}, C_min = {g.cmin:.3f}")

cache = ROOT / "data/results/table2/lp_cache/k6n.npz"
if cache.exists():
    b = np.load(cache)["b"]
else:  # lp_cache/ is gitignored: solve the cycle relaxation (needs highspy)
    from qshrink.relaxation import solve_cycle_relaxation
    b = solve_cycle_relaxation(g).correlations()
print("LP correlations b:\n", np.round(b).astype(int))

s = shrink(g, b, 3)
print("merges (u, v, sigma):", s.merges)
print("shrunk edges:", [(u, v, round(w, 3)) for u, v, w in s.graph.edges], "offset:", round(s.offset, 3))

gamma, beta = estimate_parameters(s.graph)
print(f"angles: gamma = {gamma:.3f}, beta = {beta:.4f} (pi/8)")

probs = sv.probabilities(s.graph, gamma, beta)
for x, p in zip(sv.all_assignments(s.graph.n), probs):
    xo = s.unshrink(x)
    print(f"  measured {tuple(x.tolist())}  p = {p:.3f}  unshrunk {tuple(xo.tolist())}  cut = {g.cut_value(xo):.3f}")

mean = qaoa_analytic.expectation(s.graph, gamma, beta) + s.offset
p_opt = sum(p for x, p in zip(sv.all_assignments(s.graph.n), probs)
            if np.isclose(g.cut_value(s.unshrink(x)), g.cmax))
print(f"<C> = {mean:.3f}, r = {approximation_ratio(mean, g.cmin, g.cmax):.3f}, P(optimal) = {p_opt:.3f}")
