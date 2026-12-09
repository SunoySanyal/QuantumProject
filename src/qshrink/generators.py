"""Generators for every benchmark instance in the paper (WP2).

All random instances take an explicit seed; ``scripts/make_instances.py`` holds the seed table.
"±1" weights are uniform on {-1, +1}; "N" weights are standard normal (paper, Table 2 caption).
"""

from __future__ import annotations

import networkx as nx
import numpy as np

from qshrink.instances import Instance

# ---------------------------------------------------------------- Fig. 3 (set 1)
# Transcribed from the paper's Fig. 3 SVGs (arXiv:2302.05493v3, HTML version).
# Ring / chord layout: 0 = left, 1 = top, 2 = right, 3 = bottom; the chord is 0-2.
# Star: 0 = centre, 1 = left, 2 = bottom, 3 = right.
# K4: 0 = top-left, 1 = top, 2 = right, 3 = bottom-left.
FIG3 = {
    "a": ("ring4", "ring", [(0, 1, -1), (1, 2, -1), (2, 3, -1), (0, 3, 1)]),
    "b": ("star4", "star", [(0, 1, 1), (0, 2, -1), (0, 3, 1)]),
    "c": ("compl4", "K4", [(0, 1, 1), (1, 2, -1), (0, 2, -1), (0, 3, 1), (1, 3, 1), (2, 3, -1)]),
    "d": ("chord4", "ring + chord", [(0, 1, 1), (1, 2, -1), (0, 2, -1), (0, 3, 1), (2, 3, -1)]),
    "e": ("compl4normal", "K4", [(0, 1, 0.23), (1, 2, -1.48), (0, 2, 0.72), (0, 3, -0.04),
                                 (1, 3, 0.03), (2, 3, 0.28)]),
    "f": ("chord4normal", "ring + chord", [(0, 1, -0.75), (1, 2, 0.04), (0, 2, -2.28),
                                           (0, 3, 0.71), (2, 3, -1.28)]),
}


def fig3_instance(label: str) -> Instance:
    """Instance a-f of the paper's Fig. 3 (exact weights from the figure)."""
    file_stem, topology, edges = FIG3[label]
    return Instance(
        name=label,
        n=4,
        edges=sorted((u, v, float(w)) for u, v, w in edges),
        metadata={
            "set": "fig3",
            "source": f"paper Fig. 3({label}), transcribed from the figure",
            "paper_figure_file": file_stem,
            "topology": topology,
            "weights": "±1" if label in "abcd" else "N (2 decimals, as printed)",
        },
    )


# ---------------------------------------------------------------- weights
def _assign_weights(g: nx.Graph, weights: str, rng: np.random.Generator) -> nx.Graph:
    for u, v in sorted(g.edges):
        if weights == "pm1":
            g[u][v]["weight"] = float(rng.choice([-1.0, 1.0]))
        elif weights == "normal":
            g[u][v]["weight"] = float(rng.standard_normal())
        elif weights == "unit":
            g[u][v]["weight"] = 1.0
        else:
            raise ValueError(f"unknown weight type {weights!r}")
    return g


_WEIGHT_LABEL = {"pm1": "±1", "normal": "N", "unit": "1 (unweighted)"}


def _make(name: str, g: nx.Graph, weights: str, seed: int, set_name: str, **meta) -> Instance:
    rng = np.random.default_rng(seed)
    g = nx.convert_node_labels_to_integers(g, ordering="sorted")
    _assign_weights(g, weights, rng)
    return Instance.from_graph(
        name, g, set=set_name, source="generated (qshrink.generators)", seed=seed,
        weights=_WEIGHT_LABEL[weights], **meta,
    )


# ---------------------------------------------------------------- Table 2 small instances
def grid_instance(name: str, rows: int, cols: int, weights: str, seed: int) -> Instance:
    g = nx.grid_2d_graph(rows, cols)
    return _make(name, g, weights, seed, "table2", topology=f"{rows}x{cols} grid")


def complete_instance(name: str, n: int, weights: str, seed: int) -> Instance:
    return _make(name, nx.complete_graph(n), weights, seed, "table2", topology=f"K{n}")


# ---------------------------------------------------------------- Table 1, 100-vertex set
def regular_instance(name: str, n: int, d: int, weights: str, seed: int) -> Instance:
    g = nx.random_regular_graph(d, n, seed=seed)
    return _make(name, g, weights, seed, "table1_100", topology=f"random {d}-regular")


def ring_with_chords(n: int, chords: int, seed: int) -> nx.Graph:
    """n-cycle plus ``chords`` random chords, keeping the graph triangle-free."""
    rng = np.random.default_rng(seed)
    g = nx.cycle_graph(n)
    added = 0
    while added < chords:
        u, v = (int(x) for x in rng.choice(n, size=2, replace=False))
        if g.has_edge(u, v) or set(g[u]) & set(g[v]):
            continue  # existing edge, or the chord would close a triangle
        g.add_edge(u, v)
        added += 1
    return g


def ring_chords_instance(name: str, n: int, chords: int, weights: str, seed: int) -> Instance:
    g = ring_with_chords(n, chords, seed)
    return _make(name, g, weights, seed, "table1_100",
                 topology=f"{n}-ring + {chords} chords, triangle-free")


def erdos_renyi_instance(name: str, n: int, p: float, seed: int) -> Instance:
    g = nx.gnp_random_graph(n, p, seed=seed)
    return _make(name, g, "unit", seed, f"er{n}", topology=f"G({n}, {p})", density=p)
