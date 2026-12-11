"""Compute the real numbers the video animates, using the project's own qshrink package.

Run with the PROJECT venv (it has qshrink, highspy, ...):
    .venv\\Scripts\\python video\\make_data.py
Writes video/data/scene_data.json, which the Manim scenes read.
"""

from __future__ import annotations

import csv
import itertools
import json
import math
from pathlib import Path

import numpy as np

from qshrink import qaoa_statevector as sv
from qshrink.instances import load_instance
from qshrink.qaoa_params import estimate_parameters
from qshrink.relaxation import solve_cycle_relaxation
from qshrink.shrinking import shrink, sigma_of

ROOT = Path(__file__).resolve().parents[1]
OUT = Path(__file__).resolve().parent / "data"
OUT.mkdir(exist_ok=True)


def best_cut(g):
    best = (-math.inf, None)
    for bits in itertools.product((0, 1), repeat=g.n - 1):
        x = np.array((0,) + bits)
        best = max(best, (g.cut_value(x), tuple(int(b) for b in x)), key=lambda t: t[0])
    return best


g = load_instance(ROOT / "data/instances/table2/2x3b.json")
gamma, beta = estimate_parameters(g)
cuts = sv.cut_vector(g)
probs = sv.probabilities(g, gamma, beta)
cmax, xopt = best_cut(g)

# landscape on a fine grid (statevector, exact) and on the paper's 16x16 grid
gs = np.linspace(0, math.pi / 2, 61)
bs = np.linspace(0, math.pi / 2, 61)
F = np.array([[sv.expectation(g, a, b) for b in bs] for a in gs])
grid = np.arange(0.0, math.pi / 2 + 1e-12, 0.1)
Fg = np.array([[sv.expectation(g, a, b) for b in grid] for a in grid])
gi, bi = np.unravel_index(int(np.argmax(Fg)), Fg.shape)

relax = solve_cycle_relaxation(g)
bmat = relax.correlations()
K = 3
sh = shrink(g, bmat, K)
scmax, xs = best_cut(sh.graph)
x_un = [int(v) for v in sh.unshrink(np.array(xs))]
sg, sb = estimate_parameters(sh.graph)
sprobs = sv.probabilities(sh.graph, sg, sb)
scuts = sv.cut_vector(sh.graph)

# 1-D curve for the corollary intuition (d = 3)
ys = np.linspace(0, math.pi / 2, 200)

# Fig. 5 style curves for 2x3b (hardware) and the 100-vertex headline
curves = list(csv.DictReader(open(ROOT / "data/results/table2/fig5_curves.csv", encoding="utf-8")))


def curve(inst, corr, solver):
    pts = sorted((int(r["k"]), float(r["mean_r"])) for r in curves
                 if r["instance"] == inst and r["correlations"] == corr and r["solver"] == solver)
    return pts


HW = "qaoa_ibm:ibm_rensselaer"
data = {
    "graph": {"n": g.n, "edges": g.edges, "cmax": g.cmax, "cmin": g.cmin},
    "gamma": gamma, "beta": beta,
    "cuts": cuts.tolist(), "probs": probs.tolist(), "xopt": list(xopt),
    "expect": float(probs @ cuts),
    "landscape": {"gs": gs.tolist(), "bs": bs.tolist(), "F": F.tolist(),
                  "grid_best": [float(grid[gi]), float(grid[bi])], "grid_max": float(Fg.max()),
                  "est": float(sv.expectation(g, gamma, beta))},
    "lp": {"X": relax.X.tolist(), "b": bmat.tolist(), "bound": relax.bound},
    "shrink": {"K": K, "merges": sh.merges, "edges": sh.graph.edges, "n": sh.graph.n,
               "root_of": sh.root_of.tolist(), "parity": sh.parity.tolist(), "offset": sh.offset,
               "xs": list(xs), "x_un": x_un, "probs": sprobs.tolist(), "cuts": scuts.tolist(),
               "gamma": sg, "beta": sb},
    "curves": {name: {"lp": curve(name, "lp", HW), "random": curve(name, "random", HW)}
               for name in ("2x3b", "3x3b", "k6n", "k6b")},
}
(OUT / "scene_data.json").write_text(json.dumps(data, indent=1))
print("gamma,beta", gamma, beta, "E", data["expect"], "cmax", g.cmax, "xopt", xopt)
print("grid best", data["landscape"]["grid_best"], data["landscape"]["grid_max"], "est", data["landscape"]["est"])
print("LP bound", relax.bound, "merges", sh.merges, "shrunk edges", sh.graph.edges, "offset", sh.offset)
print("xs", xs, "x_un", x_un, "C", g.cut_value(np.array(x_un)))
print("b", np.round(bmat, 2))
print(data["curves"]["3x3b"])
