"""Benchmark instances: one JSON format, loaders, graph properties and exact cut values.

File format (``data/instances/<set>/<name>.json``)::

    {
      "name": "k6b",
      "n": 6,
      "edges": [[u, v, w], ...],          # 0-indexed, u < v, one entry per edge
      "cmax": 9.0, "cmin": -6.0,          # exact max / min cut, or null if unknown
      "cmax_source": "brute force",       # how cmax / cmin were obtained
      "metadata": {"set": ..., "source": ..., "seed": ..., ...}
    }

Vertices are ``0 .. n-1``; isolated vertices are allowed (``n`` is stored explicitly).
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import networkx as nx
import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[2]
INSTANCES_DIR = REPO_ROOT / "data" / "instances"

BRUTE_FORCE_MAX_N = 24


@dataclass
class Instance:
    name: str
    n: int
    edges: list[tuple[int, int, float]]
    cmax: float | None = None
    cmin: float | None = None
    cmax_source: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    # ------------------------------------------------------------ conversions
    @classmethod
    def from_graph(cls, name: str, g: nx.Graph, **metadata: Any) -> Instance:
        """Build from a networkx graph with a ``weight`` edge attribute (default 1)."""
        g = nx.convert_node_labels_to_integers(g, ordering="sorted")
        edges = sorted(
            (min(u, v), max(u, v), float(w)) for u, v, w in g.edges(data="weight", default=1.0)
        )
        return cls(name=name, n=g.number_of_nodes(), edges=edges, metadata=dict(metadata))

    def to_graph(self) -> nx.Graph:
        g = nx.Graph()
        g.add_nodes_from(range(self.n))
        g.add_weighted_edges_from(self.edges)
        g.graph["name"] = self.name
        return g

    @property
    def m(self) -> int:
        return len(self.edges)

    def weights(self) -> np.ndarray:
        return np.array([w for _, _, w in self.edges], dtype=float)

    # ------------------------------------------------------------ properties
    def degrees(self) -> np.ndarray:
        deg = np.zeros(self.n, dtype=int)
        for u, v, _ in self.edges:
            deg[u] += 1
            deg[v] += 1
        return deg

    def is_regular(self) -> bool:
        return self.n > 0 and len(set(self.degrees().tolist())) == 1

    def is_triangle_free(self) -> bool:
        return sum(nx.triangles(self.to_graph()).values()) == 0

    def has_binary_weights(self) -> bool:
        """True if all weights lie in {-a, a} for a single a > 0 (Table 1, third column)."""
        a = np.abs(self.weights())
        return bool(a.size > 0 and np.allclose(a, a[0]) and a[0] > 0)

    def mean_degree(self) -> float:
        """d-bar = 2|E|/|V| (ambiguity A16)."""
        return 2 * self.m / self.n

    def mean_abs_weight(self) -> float:
        """a-bar, eq. (38)."""
        w = self.weights()
        return float(np.mean(np.abs(w))) if w.size else 0.0

    def summary(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "set": self.metadata.get("set"),
            "n": self.n,
            "m": self.m,
            "weights": self.metadata.get("weights"),
            "regular": self.is_regular(),
            "triangle_free": self.is_triangle_free(),
            "binary_weights": self.has_binary_weights(),
            "mean_degree": round(self.mean_degree(), 4),
            "mean_abs_weight": round(self.mean_abs_weight(), 6),
            "cmax": self.cmax,
            "cmin": self.cmin,
            "cmax_source": self.cmax_source,
        }

    # ------------------------------------------------------------ exact cuts
    def cut_value(self, x: np.ndarray) -> float:
        """Cut value of a 0/1 assignment ``x`` (length n)."""
        x = np.asarray(x)
        return float(sum(w for u, v, w in self.edges if x[u] != x[v]))

    def solve_brute_force(self) -> tuple[float, float]:
        """Exact (cmax, cmin) by enumerating all cuts; stores them on the instance."""
        cmax, cmin = brute_force_cut_range(self.n, self.edges)
        self.cmax, self.cmin, self.cmax_source = cmax, cmin, "brute force"
        return cmax, cmin

    # ------------------------------------------------------------ I/O
    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "n": self.n,
            "edges": [[u, v, w] for u, v, w in self.edges],
            "cmax": self.cmax,
            "cmin": self.cmin,
            "cmax_source": self.cmax_source,
            "metadata": self.metadata,
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> Instance:
        return cls(
            name=d["name"],
            n=d["n"],
            edges=[(int(u), int(v), float(w)) for u, v, w in d["edges"]],
            cmax=d.get("cmax"),
            cmin=d.get("cmin"),
            cmax_source=d.get("cmax_source"),
            metadata=d.get("metadata", {}),
        )


def brute_force_cut_range(n: int, edges: list[tuple[int, int, float]]) -> tuple[float, float]:
    """Max and min cut over all 2^n assignments (vertex n-1 fixed to side 0 by symmetry)."""
    if n > BRUTE_FORCE_MAX_N:
        raise ValueError(f"brute force limited to n <= {BRUTE_FORCE_MAX_N}, got {n}")
    if n <= 1 or not edges:
        return 0.0, 0.0
    us = np.array([e[0] for e in edges])
    vs = np.array([e[1] for e in edges])
    ws = np.array([e[2] for e in edges], dtype=float)
    total = 2 ** (n - 1)
    chunk = 1 << 16
    best_max, best_min = -np.inf, np.inf
    for start in range(0, total, chunk):
        idx = np.arange(start, min(start + chunk, total), dtype=np.int64)
        bits = ((idx[:, None] >> np.arange(n - 1)) & 1).astype(np.int8)
        bits = np.hstack([bits, np.zeros((len(idx), 1), dtype=np.int8)])
        cuts = (bits[:, us] != bits[:, vs]) @ ws
        best_max = max(best_max, float(cuts.max()))
        best_min = min(best_min, float(cuts.min()))
    return best_max, best_min


# ---------------------------------------------------------------- file helpers
def save_instance(inst: Instance, path: str | Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    d = inst.to_dict()
    # Keep files diff-friendly: one edge per line would be long for K100, so edges go on one line.
    text = json.dumps({k: v for k, v in d.items() if k != "edges"}, indent=2)
    text = text[:-2] + ',\n  "edges": ' + json.dumps(d["edges"]) + "\n}\n"
    path.write_text(text, encoding="utf-8")
    return path


def load_instance(name_or_path: str | Path, directory: Path | None = None) -> Instance:
    """Load by file path, or by instance name (searched recursively in data/instances)."""
    p = Path(name_or_path)
    if p.suffix != ".json":  # a bare name; names may contain dots (e.g. ising2.5-100_5555)
        base = directory or INSTANCES_DIR
        matches = sorted(base.rglob(f"{p.name}.json"))
        if not matches:
            raise FileNotFoundError(f"no instance named {p.name!r} under {base}")
        if len(matches) > 1:
            raise ValueError(f"instance name {p.name!r} is ambiguous: {matches}")
        p = matches[0]
    return Instance.from_dict(json.loads(p.read_text(encoding="utf-8")))


def list_instances(set_name: str | None = None, directory: Path | None = None) -> list[str]:
    base = (directory or INSTANCES_DIR) / (set_name or "")
    return sorted(p.stem for p in base.rglob("*.json"))


def read_biqmac(path: str | Path, name: str | None = None, **metadata: Any) -> Instance:
    """Read a Biq Mac / rudy file: first line ``n m``, then ``u v w`` (1-indexed)."""
    path = Path(path)
    lines = [ln.split() for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    n, m = int(lines[0][0]), int(lines[0][1])
    edges: dict[tuple[int, int], float] = {}
    for parts in lines[1 : m + 1]:
        u, v, w = int(parts[0]) - 1, int(parts[1]) - 1, float(parts[2])
        key = (min(u, v), max(u, v))
        edges[key] = edges.get(key, 0.0) + w
    if len(lines) - 1 != m:
        raise ValueError(f"{path}: header says {m} edges, file has {len(lines) - 1}")
    return Instance(
        name=name or path.name,
        n=n,
        edges=sorted((u, v, w) for (u, v), w in edges.items()),
        metadata=dict(metadata),
    )
