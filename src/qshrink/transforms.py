"""QUBO <-> MaxCut transformations (paper §3, task T3.1).

Conventions: QUBO ``max x^T Q x`` over ``x ∈ {0,1}^n`` (eq. 5); MaxCut ``max Σ w_uv [x_u != x_v]``.

The paper's construction (graph on vertices 0..n, vertex 0 extra) satisfies ``Q(x) = -W/2 + C``
for the cut weight W (verified in WP1). Maximising the QUBO is therefore *minimising* that cut
(ambiguity A12). :func:`qubo_to_maxcut` returns the **negated** weights, so that maximising the
QUBO is MaxCut on the returned instance: ``Q(x) = W'(cut)/2 + C``.
"""

from __future__ import annotations

import itertools

import numpy as np

from qshrink.instances import Instance


def qubo_value(q: np.ndarray, x: np.ndarray) -> float:
    x = np.asarray(x, dtype=float)
    return float(x @ q @ x)


def qubo_to_maxcut(q: np.ndarray, name: str = "qubo") -> tuple[Instance, float]:
    """Return (instance on n+1 vertices, constant C') with ``x^T Q x = W'(cut)/2 + C'``.

    Vertex ``n`` (last) plays the role of the paper's vertex 0; ``x_i = 1`` iff vertex ``i`` is on
    the same side as vertex ``n`` (use :func:`cut_to_qubo_assignment`).
    """
    q = np.asarray(q, dtype=float)
    n = q.shape[0]
    s = q + q.T
    edges = []
    for i, j in itertools.combinations(range(n), 2):
        if s[i, j] != 0:
            edges.append((i, j, -s[i, j]))
    for i in range(n):
        w_i0 = s[i, :].sum()  # Σ_j (q_ij + q_ji), j = i included
        if w_i0 != 0:
            edges.append((i, n, -w_i0))
    total_w = -sum(w for _, _, w in edges)  # Σ_e w_e of the paper's (un-negated) weights
    off_diag = sum(s[i, j] for i, j in itertools.combinations(range(n), 2))
    c = 0.25 * (total_w + 2 * np.trace(q) + off_diag)
    return Instance(name=name, n=n + 1, edges=sorted(edges), metadata={"from": "qubo"}), float(c)


def cut_to_qubo_assignment(x_cut: np.ndarray) -> np.ndarray:
    """QUBO assignment from a cut of :func:`qubo_to_maxcut`'s graph: x_i = [same side as n]."""
    x_cut = np.asarray(x_cut, dtype=int)
    return (x_cut[:-1] == x_cut[-1]).astype(int)


def maxcut_to_qubo(inst: Instance) -> np.ndarray:
    """Q (symmetric) with ``x^T Q x = C(x)`` for every cut indicator x (eq. 6a)."""
    q = np.zeros((inst.n, inst.n))
    for u, v, w in inst.edges:
        q[u, u] += w
        q[v, v] += w
        q[u, v] -= w
        q[v, u] -= w
    return q
