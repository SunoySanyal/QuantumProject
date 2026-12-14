"""Figures for the report's appendix: the worked example on K6 with normal weights (k6n, k = 3).

Same style as slides/make_assets.py (RPI red / gray). Run from the repository root:
    python report/make_appendix_figures.py
Writes report/figures/example_shrink.pdf and report/figures/example_qaoa.pdf.
"""
import csv
import json
import math
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.patches import Circle, FancyArrowPatch  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from qshrink import qaoa_statevector as sv  # noqa: E402
from qshrink.instances import load_instance  # noqa: E402
from qshrink.qaoa_params import estimate_parameters  # noqa: E402
from qshrink.shrinking import shrink  # noqa: E402

OUT = Path(__file__).resolve().parent / "figures"
RED, GRAY, LIGHT = "#d6001c", "#54585a", "#a7a8aa"
HW = "qaoa_ibm:ibm_rensselaer"
plt.rcParams.update({"font.family": ["Arial", "DejaVu Sans"], "font.size": 11,
                     "axes.spines.top": False, "mathtext.fontset": "dejavusans", "axes.spines.right": False, "pdf.fonttype": 42})

g = load_instance(ROOT / "data/instances/table2/k6n.json")
cache = ROOT / "data/results/table2/lp_cache/k6n.npz"
if cache.exists():
    b = np.load(cache)["b"]
else:  # lp_cache/ is gitignored: solve the cycle relaxation (needs highspy)
    from qshrink.relaxation import solve_cycle_relaxation
    b = solve_cycle_relaxation(g).correlations()
sh = shrink(g, b, 3)
gamma, beta = estimate_parameters(sh.graph)
X = sv.all_assignments(sh.graph.n)
P = sv.probabilities(sh.graph, gamma, beta)
x_opt = sh.unshrink(X[int(np.argmax(P))])


def circle_pos(n, rad=1.0):
    return {v: (rad * math.sin(2 * math.pi * v / n), rad * math.cos(2 * math.pi * v / n)) for v in range(n)}


def draw(ax, edges, pos, labels, side=None, merges=(), flipped=(), node_r=.17, wlabels=True, wsize=7.5):
    """+w solid, -w dashed; cut edges red; weight labels at fraction ``at`` along each edge."""
    for u, v, w in edges:
        (x0, y0), (x1, y1) = pos[u], pos[v]
        cut = side is not None and side[u] != side[v]
        ax.plot([x0, x1], [y0, y1], ls="-" if w > 0 else (0, (3, 2)),
                color=RED if cut else LIGHT, lw=2.4 if cut else 1.4, zorder=1)
        if not wlabels:
            continue
        t = .27 if abs(u - v) == 3 else .5  # diagonals of K6 all meet in the centre
        ax.text(x0 + t * (x1 - x0), y0 + t * (y1 - y0), f"{w:+.2f}", ha="center", va="center",
                fontsize=wsize, color=GRAY, bbox=dict(fc="white", ec="none", pad=.4), zorder=2)
    for u, v, s in merges:
        (x0, y0), (x1, y1) = pos[u], pos[v]
        ax.add_patch(FancyArrowPatch((x0, y0), (x1, y1), connectionstyle="arc3,rad=.35", arrowstyle="-",
                                     lw=2.0, color="black", ls=(0, (1, 1.5)), zorder=3))
    for v, (x, y) in pos.items():
        fc = "white" if side is None else (RED if side[v] else "white")
        ax.add_patch(Circle((x, y), node_r, fc=fc, ec=GRAY if fc == "white" else RED,
                            lw=2.6 if v in flipped else 1.6, ls="--" if v in flipped else "-", zorder=4))
        ax.text(x, y, labels[v], ha="center", va="center", fontsize=9, weight="bold", zorder=5,
                color="white" if fc == RED else GRAY)
    ax.set_aspect("equal")
    ax.axis("off")
    ax.set_xlim(-1.4, 1.4)
    ax.set_ylim(-1.35, 1.35)


# ---------------------------------------------------------------- Figure A1: shrinking and unshrinking
pos6 = circle_pos(6)
lab6 = {v: str(v) for v in range(6)}
fig, axs = plt.subplots(1, 3, figsize=(12.6, 4.1), gridspec_kw={"wspace": .15})
draw(axs[0], g.edges, pos6, lab6, merges=sh.merges, wlabels=False)
axs[0].set_title("(a) K6, normal weights; LP merges\n0–1 same side, 0–2 and 0–3 opposite (dotted)",
                 fontsize=10.5, color=GRAY)
pos3 = {0: (0, .75), 1: (-.9, -.6), 2: (.9, -.6)}
draw(axs[1], sh.graph.edges, pos3, {0: "A", 1: "4", 2: "5"}, node_r=.2, wsize=11)
axs[1].text(0, -1.15, r"A = {0, 1, $\bar{2}$, $\bar{3}$}   (bar: flipped side)" + f"\noffset = {sh.offset:.3f}",
            ha="center", va="center", fontsize=10.5, color=GRAY)
axs[1].set_title(f"(b) shrunk graph: 3 vertices, 3 qubits\n" + r"$\bar\gamma$" + f" = {gamma:.3f}, " + r"$\bar\beta = \pi/8$",
                 fontsize=10.5, color=GRAY)
draw(axs[2], g.edges, pos6, lab6, side=x_opt, wlabels=False)
axs[2].set_title(f"(c) most likely sample, unshrunk:\ncut {{0, 1, 4}} | {{2, 3, 5}} = {g.cut_value(x_opt):.3f} = " + r"$C_{\max}$",
                 fontsize=10.5, color=GRAY)
fig.text(.5, .02, "solid: positive weight · dashed: negative weight · red edges: cut",
         ha="center", fontsize=9.5, color=GRAY)
fig.savefig(OUT / "example_shrink.pdf", bbox_inches="tight")
plt.close(fig)

# ---------------------------------------------------------------- Figure A2: QAOA output and r against k
fig, (a0, a1) = plt.subplots(1, 2, figsize=(12.0, 3.6), gridspec_kw={"width_ratios": [1.35, 1], "wspace": .25})
cuts = np.array([g.cut_value(sh.unshrink(x)) for x in X])
order = np.lexsort((np.arange(len(X)), -cuts))
names = ["".join(map(str, X[i].tolist())) for i in order]
bars = a0.bar(range(len(X)), P[order], color=[RED if np.isclose(cuts[i], g.cmax) else LIGHT for i in order])
for j, i in enumerate(order):
    a0.text(j, P[i] + .006, f"C = {cuts[i]:.2f}", ha="center", fontsize=8.5, color=GRAY)
a0.axhline(1 / 8, color=GRAY, ls=":", lw=1.2)
a0.text(7.45, 1 / 8 + .006, "uniform 1/8", ha="right", fontsize=8.5, color=GRAY)
a0.set_xticks(range(len(X)), names)
a0.set_xlabel("measured bit string $(x_A, x_4, x_5)$")
a0.set_ylabel("probability")
a0.set_ylim(0, .29)
a0.set_title("(a) depth-1 QAOA output on the shrunk graph (statevector);\n"
             "C = cut value of the original graph after unshrinking, red = optimum",
             fontsize=10.5, color=GRAY, loc="left")

rows = list(csv.DictReader(open(ROOT / "data/results/table2/fig5_curves.csv", encoding="utf-8")))


def curve(corr, solver):
    pts = sorted((int(r["k"]), float(r["mean_r"]), float(r["std_r"])) for r in rows
                 if r["instance"] == "k6n" and r["correlations"] == corr and r["solver"] == solver)
    return [np.array(c) for c in zip(*pts)]


k, mu, sd = curve("random", HW)
a1.plot(k, mu, color=GRAY, lw=1.8, marker="s", ms=4, label="random shrinking + QAOA, hardware")
a1.fill_between(k, mu - sd, mu + sd, color=GRAY, alpha=.15, lw=0)
k, mu, _ = curve("lp", "coin")
a1.plot(k, mu, color=LIGHT, ls="--", lw=1.5, label="LP shrinking + coin flipping")
k, mu, _ = curve("lp", "qaoa_exact")
a1.plot(k, mu, color=RED, ls=":", lw=1.8, label="LP shrinking + QAOA, noiseless")
k, mu, _ = curve("lp", HW)
a1.plot(k, mu, color=RED, lw=2.4, marker="o", label="LP shrinking + QAOA, ibm_rensselaer")
runs = [json.loads(line) for line in open(ROOT / "data/results/table2/runs.jsonl", encoding="utf-8")]
r_hw = next(r["ratio"] for r in runs if r.get("instance") == "k6n" and r.get("k") == 3
            and r.get("correlations") == "lp" and r.get("solver") == HW)
a1.plot([3], [r_hw], "o", ms=13, mfc="none", mec="black", mew=1.2)
a1.annotate(f"this example: r = {r_hw:.3f}", (3, r_hw), (1.2, 1.0), fontsize=9, color=GRAY,
            arrowprops=dict(arrowstyle="-", color=GRAY, lw=.8))
a1.set_xticks(range(5))
a1.set_xlabel("shrunk vertices k")
a1.set_ylabel("approximation ratio r")
a1.set_ylim(.3, 1.04)
a1.legend(frameon=False, fontsize=8.3, loc="lower left")
a1.set_title("(b) r against k on the same instance", fontsize=10.5, color=GRAY, loc="left")
fig.savefig(OUT / "example_qaoa.pdf", bbox_inches="tight")
plt.close(fig)
print("wrote", OUT / "example_shrink.pdf", "and", OUT / "example_qaoa.pdf")
