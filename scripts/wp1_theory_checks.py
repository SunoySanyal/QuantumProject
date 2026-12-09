"""WP1: numerical checks of the paper's formulas (see docs/THEORY_NOTES.md).

Self-contained on purpose: these are throw-away reference implementations used only to confirm
the theory before WP3/WP4 build the real ones. Run:  python scripts/wp1_theory_checks.py
"""

from __future__ import annotations

import itertools
import math

import networkx as nx
import numpy as np
from scipy.optimize import linprog

RNG = np.random.default_rng(20261208)


# ---------------------------------------------------------------- helpers
def cut_values(g: nx.Graph, nodes: list) -> np.ndarray:
    """C(x) = sum_uv w_uv [x_u != x_v] for every bitstring x (bit i <-> nodes[i])."""
    n = len(nodes)
    idx = {v: i for i, v in enumerate(nodes)}
    xs = (np.arange(2**n)[:, None] >> np.arange(n)) & 1
    c = np.zeros(2**n)
    for u, v, w in g.edges(data="weight"):
        c += w * (xs[:, idx[u]] != xs[:, idx[v]])
    return c


def F_statevector(g: nx.Graph, gamma: float, beta: float) -> float:
    """<psi|H_C|psi> with |psi> = e^{-i beta sum X} e^{-i gamma H_C} |+>, H_C = sum w/2 (I - ZZ)."""
    nodes = list(g.nodes)
    n = len(nodes)
    c = cut_values(g, nodes)
    psi = np.exp(-1j * gamma * c) / math.sqrt(2**n)
    rx = np.array([[math.cos(beta), -1j * math.sin(beta)], [-1j * math.sin(beta), math.cos(beta)]])
    psi = psi.reshape([2] * n)
    for q in range(n):
        psi = np.moveaxis(np.tensordot(rx, psi, axes=([1], [q])), 0, q)
    return float(np.real(np.sum(np.abs(psi.reshape(-1)) ** 2 * c)))


def f_edge(g: nx.Graph, u, v, gamma: float, beta: float) -> float:
    """Lemma 5.1, eq. (19)."""
    w = g[u][v]["weight"]
    nu = [s for s in g[u] if s != v]  # N_v(u)
    nv = [t for t in g[v] if t != u]  # N_u(v)
    lam = sorted(set(nu) & set(nv))
    pu = math.prod(math.cos(gamma * g[u][s]["weight"]) for s in nu)
    pv = math.prod(math.cos(gamma * g[v][t]["weight"]) for t in nv)
    odd = 0.0
    for k in range(1, len(lam) + 1, 2):
        for sub in itertools.combinations(lam, k):
            s_set = set(sub)
            term = math.prod(math.cos(gamma * g[u][s]["weight"]) for s in nu if s not in s_set)
            term *= math.prod(math.cos(gamma * g[v][t]["weight"]) for t in nv if t not in s_set)
            term *= math.prod(
                math.sin(gamma * g[u][r]["weight"]) * math.sin(gamma * g[v][r]["weight"])
                for r in sub
            )
            odd += term
    return w * (
        0.5
        + 0.25 * math.sin(4 * beta) * math.sin(gamma * w) * (pu + pv)
        - 0.5 * math.sin(2 * beta) ** 2 * odd
    )


def F_analytic(g: nx.Graph, gamma: float, beta: float) -> float:
    return sum(f_edge(g, u, v, gamma, beta) for u, v in g.edges)


def weighted(g: nx.Graph, kind: str) -> nx.Graph:
    g = nx.convert_node_labels_to_integers(g)
    for u, v in g.edges:
        g[u][v]["weight"] = RNG.normal() if kind == "normal" else RNG.choice([-1.0, 1.0])
    return g


# ---------------------------------------------------------------- C1: Lemma 5.1
def check_lemma() -> None:
    graphs = []
    for n in (4, 5, 6, 7, 8):
        for p in (0.4, 0.7, 1.0):
            for kind in ("normal", "pm1"):
                seed = int(RNG.integers(1e9))
                graphs.append(weighted(nx.gnp_random_graph(n, p, seed=seed), kind))
    worst = 0.0
    for g in graphs:
        if g.number_of_edges() == 0:
            continue
        for _ in range(5):
            gm, bt = RNG.uniform(-math.pi, math.pi, size=2)
            worst = max(worst, abs(F_analytic(g, gm, bt) - F_statevector(g, gm, bt)))
    print(f"[C1] Lemma 5.1 vs statevector: {len(graphs)} graphs x 5 points, "
          f"max |diff| = {worst:.2e}")
    assert worst < 1e-10


# ---------------------------------------------------------------- C2: Corollary 5.2
def check_corollary() -> None:
    cases = {
        "ring C8 (d=2)": nx.cycle_graph(8),
        "cube Q3 (d=3)": nx.hypercube_graph(3),
        "Petersen (d=3)": nx.petersen_graph(),
        "K_{4,4} (d=4)": nx.complete_bipartite_graph(4, 4),
        "Q4 (d=4)": nx.hypercube_graph(4),
    }
    a = 0.7
    gs = np.linspace(0, math.pi / a, 241)
    bs = np.linspace(0, math.pi / 2, 121)
    for name, g0 in cases.items():
        g = nx.convert_node_labels_to_integers(g0)
        for u, v in g.edges:
            g[u][v]["weight"] = a * RNG.choice([-1.0, 1.0])
        d = 2 * g.number_of_edges() / g.number_of_nodes()
        gp, bp = math.atan(1 / math.sqrt(d - 1)) / a, math.pi / 8
        fp = F_analytic(g, gp, bp)
        grid_max = max(F_analytic(g, x, y) for x in gs for y in bs)
        print(f"[C2] {name:<16} F(pred)={fp:.6f}  grid max={grid_max:.6f}  "
              f"pred >= grid: {fp >= grid_max - 1e-12}")
        assert fp >= grid_max - 1e-12


# ---------------------------------------------------------------- QUBO <-> MaxCut (Sec. 3)
def check_qubo() -> None:
    worst = 0.0
    for _ in range(50):
        n = 3
        q = RNG.normal(size=(n, n))
        w = {}
        for i, j in itertools.combinations(range(1, n + 1), 2):
            w[(i, j)] = q[i - 1, j - 1] + q[j - 1, i - 1]
        for i in range(1, n + 1):
            w[(0, i)] = sum(q[i - 1, j] + q[j, i - 1] for j in range(n))  # j-sum includes j = i
        c = 0.25 * (sum(w.values()) + 2 * np.trace(q)
                    + sum(q[i, j] + q[j, i] for i, j in itertools.combinations(range(n), 2)))
        for x in itertools.product([0, 1], repeat=n):
            qval = float(np.array(x) @ q @ np.array(x))
            # vertex i sits on vertex 0's side iff x_i = 1
            side = [0] + [0 if xi == 1 else 1 for xi in x]
            cut = sum(wt for (i, j), wt in w.items() if side[i] != side[j])
            worst = max(worst, abs(qval - (-cut / 2 + c)))
    print(f"[S3] QUBO value = -W/2 + C on 50 random 3-variable QUBOs: max |diff| = {worst:.2e}")
    print("     -> maximising the QUBO means MINIMISING the cut W (see ambiguity A12).")
    assert worst < 1e-10


# ---------------------------------------------------------------- shrinking (eq. 15-17)
def shrink(g: nx.Graph, u, v, sigma: int) -> tuple[nx.Graph, float]:
    """Merge u into v with sign sigma. Returns (G', constant offset)."""
    h = g.copy()
    offset = 0.0
    if sigma == -1:
        offset = sum(g[u][t]["weight"] for t in g[u])  # all edges at u, incl. uv if present
    for t in g[u]:
        if t == v:
            continue
        w_new = sigma * g[u][t]["weight"]
        if h.has_edge(v, t):
            h[v][t]["weight"] += w_new
        else:
            h.add_edge(v, t, weight=w_new)
    h.remove_node(u)
    return h, offset


def check_shrinking() -> None:
    worst = 0.0
    for trial in range(40):
        g = weighted(nx.gnp_random_graph(7, 0.6, seed=trial), "normal")
        u, v = (int(z) for z in RNG.choice(7, size=2, replace=False))
        for sigma in (1, -1):
            h, off = shrink(g, u, v, sigma)
            nodes_h = list(h.nodes)
            ch = cut_values(h, nodes_h)
            for k, bits in enumerate(itertools.product([0, 1], repeat=len(nodes_h))):
                x = dict(zip(nodes_h, bits[::-1], strict=True))
                x[u] = x[v] if sigma == 1 else 1 - x[v]
                cg = sum(w for a, b, w in g.edges(data="weight") if x[a] != x[b])
                worst = max(worst, abs(cg - (ch[k] + off)))
    print(f"[S4] shrinking (16)/(17) + offset on 40 graphs x 2 signs: max |diff| = {worst:.2e}")
    print("     offset = 0 for sigma=+1, sum_{t in N(u)} w_ut for sigma=-1 (see ambiguity A13).")
    assert worst < 1e-10


# ---------------------------------------------------------------- cycle relaxation (T1.2)
def lp_sparse_cycles(g: nx.Graph) -> float:
    edges = list(g.edges)
    eidx = {frozenset(e): i for i, e in enumerate(edges)}
    rows, rhs = [], []
    for cyc in nx.simple_cycles(g):
        ce = [eidx[frozenset((cyc[i], cyc[(i + 1) % len(cyc)]))] for i in range(len(cyc))]
        for k in range(1, len(ce) + 1, 2):
            for qs in itertools.combinations(ce, k):
                row = np.zeros(len(edges))
                for e in ce:
                    row[e] = 1 if e in qs else -1
                rows.append(row)
                rhs.append(k - 1)
    c = -np.array([g[a][b]["weight"] for a, b in edges])
    res = linprog(c, A_ub=np.array(rows) if rows else None, b_ub=rhs or None,
                  bounds=(0, 1), method="highs")
    return -res.fun


def lp_dense_triangles(g: nx.Graph) -> float:
    n = g.number_of_nodes()
    pairs = list(itertools.combinations(range(n), 2))
    pidx = {p: i for i, p in enumerate(pairs)}
    rows, rhs = [], []
    for t, u, v in itertools.combinations(range(n), 3):
        e = [pidx[(t, u)], pidx[(u, v)], pidx[(t, v)]]
        for signs, b in (((1, -1, -1), 0), ((-1, 1, -1), 0), ((-1, -1, 1), 0), ((1, 1, 1), 2)):
            row = np.zeros(len(pairs))
            for ei, s in zip(e, signs, strict=True):
                row[ei] = s
            rows.append(row)
            rhs.append(b)
    c = -np.array([g[a][b]["weight"] if g.has_edge(a, b) else 0.0 for a, b in pairs])
    res = linprog(c, A_ub=np.array(rows), b_ub=rhs, bounds=(0, 1), method="highs")
    return -res.fun


def check_cycle_relaxation() -> None:
    worst, gaps = 0.0, 0
    graphs = []
    for trial in range(30):
        p = 0.45 if trial % 2 else 0.9
        graphs.append(weighted(nx.gnp_random_graph(7, p, seed=100 + trial), "normal"))
    for n in (5, 6, 7):  # unweighted K_n: the triangle relaxation is known not to be tight
        k = nx.complete_graph(n)
        nx.set_edge_attributes(k, 1.0, "weight")
        graphs.append(k)
    for g in graphs:
        if g.number_of_edges() == 0:
            continue
        n = g.number_of_nodes()
        a, b = lp_sparse_cycles(g), lp_dense_triangles(g)
        maxcut = cut_values(g, list(range(n))).max()
        worst = max(worst, abs(a - b))
        gaps += a > maxcut + 1e-7
    print(f"[T1.2] sparse cycle LP vs dense K_n triangle LP on {len(graphs)} graphs: "
          f"max |diff| = {worst:.2e}"
          f"  ({gaps} with LP > MaxCut, i.e. relaxation not tight)")
    assert worst < 1e-7


if __name__ == "__main__":
    check_lemma()
    check_corollary()
    check_qubo()
    check_shrinking()
    check_cycle_relaxation()
    print("All WP1 checks passed.")
