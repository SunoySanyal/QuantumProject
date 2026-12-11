"""Graph shrinking and un-shrinking (paper §4, eqs. 15-17; tasks T3.4-T3.6).

Every merge fixes the relative side of two vertices: ``x_u = x_v`` (σ = +1) or ``x_u = 1 - x_v``
(σ = -1). Merges are stored in a union-find forest over the **original** vertices with a parity
per vertex (``x_v = x_root(v) XOR parity(v)``), so any sequence of merges can be undone exactly.

The shrunk graph has one vertex per super-vertex (labelled 0..k-1 in order of their smallest
original vertex). Each original edge ``ab`` with ``root(a) != root(b)`` adds
``(-1)^(parity(a) XOR parity(b)) · w_ab`` to the shrunk edge between the two roots; an edge
inside a super-vertex is cut iff ``parity(a) != parity(b)`` and goes into a constant ``offset``;
a flipped cross edge also adds ``w_ab`` to the offset (its cut indicator is
``1 - [roots differ]``). This is the closed form of repeatedly applying eq. (16) plus the
constant derived in THEORY_NOTES §4 (A13):

    C_original(unshrink(x')) = C_shrunk(x') + offset     for every cut x' of the shrunk graph.

Pair order (A7): descending ``|b_uv|``; ties broken lexicographically by ``(u, v)``, or at random
if an ``rng`` is given. Pairs already in the same super-vertex are skipped (the paper's rule).
``σ = sign(b_uv)``, with σ = +1 when ``b_uv = 0`` (eq. 15). Random shrinking (paper §6.2) is
all-zero correlations with random tie-breaking.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

import numpy as np

from qshrink.instances import Instance


# ---------------------------------------------------------------- union-find with parity
class ParityUnionFind:
    def __init__(self, n: int):
        self.parent = list(range(n))
        self.parity = [0] * n  # parity relative to parent

    def find(self, v: int) -> tuple[int, int]:
        """Return (root, parity of v relative to root), with path compression."""
        path = []
        while self.parent[v] != v:
            path.append(v)
            v = self.parent[v]
        root, acc = v, 0
        for u in reversed(path):  # nodes nearest the root first
            acc ^= self.parity[u]
            self.parent[u], self.parity[u] = root, acc
        return root, (self.parity[path[0]] if path else 0)

    def union(self, u: int, v: int, different: int) -> bool:
        """Impose x_u XOR x_v = different. The smaller root survives. False if already joined."""
        ru, pu = self.find(u)
        rv, pv = self.find(v)
        if ru == rv:
            return False
        keep, drop = (ru, rv) if ru < rv else (rv, ru)
        self.parent[drop] = keep
        self.parity[drop] = pu ^ pv ^ different
        return True


# ---------------------------------------------------------------- shrunk problem
@dataclass
class Shrunk:
    """A shrunk instance together with everything needed to map cuts back."""

    original: Instance
    graph: Instance  # the shrunk instance (vertices 0..k-1)
    offset: float  # constant: C_original(unshrink(x')) = C_shrunk(x') + offset
    root_of: np.ndarray  # shrunk vertex index of every original vertex
    parity: np.ndarray  # x_original[v] = x_shrunk[root_of[v]] XOR parity[v]
    merges: list[tuple[int, int, int]] = field(default_factory=list)  # (u, v, sigma), original ids

    @property
    def num_shrunk(self) -> int:
        return self.original.n - self.graph.n

    def unshrink(self, x_shrunk: np.ndarray) -> np.ndarray:
        """Map a 0/1 assignment of the shrunk graph to the original graph (T3.6)."""
        x_shrunk = np.asarray(x_shrunk, dtype=int)
        return x_shrunk[self.root_of] ^ self.parity

    def unshrink_many(self, xs: np.ndarray) -> np.ndarray:
        """Vectorised :meth:`unshrink` for an (N, k) array of assignments."""
        xs = np.asarray(xs, dtype=int)
        return xs[:, self.root_of] ^ self.parity[None, :]


def build_shrunk(inst: Instance, uf: ParityUnionFind,
                 merges: list[tuple[int, int, int]] | None = None) -> Shrunk:
    """Build the shrunk instance described by a union-find state."""
    n = inst.n
    roots, par = zip(*(uf.find(v) for v in range(n)), strict=True) if n else ((), ())
    roots, par = np.array(roots, dtype=int), np.array(par, dtype=int)
    uniq = sorted(set(roots.tolist()))
    label = {r: i for i, r in enumerate(uniq)}
    root_of = np.array([label[r] for r in roots], dtype=int)

    weights: dict[tuple[int, int], float] = {}
    offset = 0.0
    for a, b, w in inst.edges:
        ra, rb = root_of[a], root_of[b]
        flip = par[a] ^ par[b]
        if ra == rb:
            offset += w * flip
        else:
            # flip: [x_a != x_b] = 1 - [x'_ra != x'_rb], i.e. weight -w plus constant w
            key = (min(ra, rb), max(ra, rb))
            weights[key] = weights.get(key, 0.0) + (-w if flip else w)
            offset += w * flip
    edges = sorted((int(u), int(v), float(w)) for (u, v), w in weights.items() if w != 0.0)
    graph = Instance(
        name=f"{inst.name}_shrunk{len(uniq)}",
        n=len(uniq),
        edges=edges,
        metadata={"shrunk_from": inst.name, "num_shrunk": n - len(uniq)},
    )
    return Shrunk(inst, graph, float(offset), root_of, par, list(merges or []))


# ---------------------------------------------------------------- pair ordering
def sigma_of(b: float) -> int:
    """Eq. (15): sign of the correlation, +1 for b = 0."""
    return -1 if b < 0 else 1


def pair_order(b: np.ndarray, rng: np.random.Generator | None = None) -> np.ndarray:
    """All pairs (u < v) sorted by descending |b_uv|; ties lexicographic, or random with ``rng``."""
    n = b.shape[0]
    iu, ju = np.triu_indices(n, k=1)
    mag = np.abs(b[iu, ju])
    tie = rng.random(len(iu)) if rng is not None else np.arange(len(iu))
    order = np.lexsort((tie, -mag))
    return np.column_stack([iu[order], ju[order]])


# ---------------------------------------------------------------- shrinking drivers
def shrink(
    inst: Instance,
    b: np.ndarray,
    num_shrunk: int,
    rng: np.random.Generator | None = None,
) -> Shrunk:
    """Shrink ``num_shrunk`` vertices using fixed correlations ``b`` (n×n), paper §4 / §6.2."""
    if not 0 <= num_shrunk <= max(inst.n - 1, 0):
        raise ValueError(f"num_shrunk must be in [0, {inst.n - 1}], got {num_shrunk}")
    uf = ParityUnionFind(inst.n)
    merges: list[tuple[int, int, int]] = []
    if num_shrunk:
        for u, v in pair_order(b, rng):
            s = sigma_of(b[u, v])
            if uf.union(int(u), int(v), different=int(s == -1)):
                merges.append((int(u), int(v), s))
                if len(merges) == num_shrunk:
                    break
    return build_shrunk(inst, uf, merges)


def shrink_iteratively(
    inst: Instance,
    correlations: Callable[[Instance], np.ndarray],
    num_shrunk: int,
    edges_only: bool = False,
    on_step: Callable[[Shrunk], None] | None = None,
) -> Shrunk:
    """Shrink one pair at a time, recomputing correlations on the current shrunk graph.

    Used for the RQAOA comparison (paper §6.3): ``correlations`` maps the current shrunk
    instance to its k×k correlation matrix (cycle relaxation, or QAOA's <Z_u Z_v>). With
    ``edges_only`` only pairs joined by an edge of the current graph are candidates (RQAOA).
    ``on_step`` is called with the current :class:`Shrunk` after every merge, so one pass to
    ``num_shrunk`` also yields every smaller k (used by the Fig. 6 sweep). If ``correlations``
    has an ``on_merge(previous, current)`` method (e.g. :class:`WarmLPCorrelations`), it is
    called after every merge, before ``on_step``.
    """
    on_merge = getattr(correlations, "on_merge", None)
    uf = ParityUnionFind(inst.n)
    merges: list[tuple[int, int, int]] = []
    current = build_shrunk(inst, uf, merges)
    while len(merges) < num_shrunk:
        g = current.graph
        if g.n < 2:
            break
        b = np.asarray(correlations(g), dtype=float)
        if edges_only:
            mask = np.zeros_like(b, dtype=bool)
            for u, v, _ in g.edges:
                mask[u, v] = mask[v, u] = True
            if not mask.any():
                mask[:] = True
            b = np.where(mask, b, np.nan)
        iu, ju = np.triu_indices(g.n, k=1)
        vals = b[iu, ju]
        cand = np.flatnonzero(~np.isnan(vals))
        best = cand[np.lexsort((cand, -np.abs(vals[cand])))[0]]
        su, sv = int(iu[best]), int(ju[best])
        s = sigma_of(vals[best])
        # Representatives: the smallest original vertex of each super-vertex (currently its
        # root, so parity 0). The relation is on shrunk vertices, x'_su XOR x'_sv = d, and
        # x_o = x'_root XOR parity[o]; the parity terms keep this right for any representative.
        ou = int(np.flatnonzero(current.root_of == su)[0])
        ov = int(np.flatnonzero(current.root_of == sv)[0])
        d = int(s == -1) ^ int(current.parity[ou]) ^ int(current.parity[ov])
        uf.union(ou, ov, different=d)
        merges.append((ou, ov, 1 - 2 * d))  # sigma between the two original vertices
        previous, current = current, build_shrunk(inst, uf, merges)
        if on_merge is not None:
            on_merge(previous, current)
        if on_step is not None:
            on_step(current)
    return current


# ---------------------------------------------------------------- correlation sources
def zero_correlations(n: int) -> np.ndarray:
    """All-zero correlations: random shrinking when used with an ``rng`` (paper §6.2)."""
    return np.zeros((n, n))


def correlations_from_cut(x: np.ndarray) -> np.ndarray:
    """±1 correlations of a given cut: +1 same side, -1 opposite (e.g. an optimal cut)."""
    s = 1 - 2 * np.asarray(x, dtype=int)
    b = np.outer(s, s).astype(float)
    np.fill_diagonal(b, 0.0)
    return b


def lp_correlations(inst: Instance, **kwargs) -> np.ndarray:
    """Cycle-relaxation correlations b_uv = 1 - 2 x*_uv (eq. 14) on ``inst``."""
    from qshrink.relaxation import solve_cycle_relaxation

    return solve_cycle_relaxation(inst, **kwargs).correlations()


def vertex_map(previous: Shrunk, current: Shrunk) -> tuple[np.ndarray, np.ndarray]:
    """Map the vertices of one shrunk graph onto a later one of the same original graph.

    Returns ``(label, flip)``: previous vertex ``a`` is part of current vertex ``label[a]`` and
    ``x'_a = x''_label[a] XOR flip[a]``.
    """
    _, first = np.unique(previous.root_of, return_index=True)  # one original vertex per label
    label = current.root_of[first]
    flip = previous.parity[first] ^ current.parity[first]
    return label, flip


class WarmLPCorrelations:
    """Cycle-relaxation correlations for :func:`shrink_iteratively`, warm-started across merges.

    Same correlations as :func:`lp_correlations`, but after each merge the triangle
    inequalities that were tight at the previous optimum are mapped onto the merged graph and
    put into the next LP from the start, so separation only has to find the newly violated
    ones. The optimum *value* is unchanged; on a degenerate LP the optimal vertex (and so the
    correlations) can differ from a cold solve. ``history`` records one dict per solve.
    """

    def __init__(self, **kwargs):
        self.kwargs = kwargs
        self.seed: np.ndarray | None = None
        self.last = None
        self.history: list[dict] = []

    def __call__(self, inst: Instance) -> np.ndarray:
        from qshrink.relaxation import solve_cycle_relaxation

        res = solve_cycle_relaxation(inst, initial_cuts=self.seed, **self.kwargs)
        self.history.append({"n": inst.n, "seeded": 0 if self.seed is None else len(self.seed),
                             "cuts": res.n_cuts, "rounds": res.rounds,
                             "seconds": res.seconds, "bound": res.bound})
        self.last = res
        return res.correlations()

    def on_merge(self, previous: Shrunk, current: Shrunk) -> None:
        from qshrink.relaxation import map_cuts

        if self.last is None:
            self.seed = None
            return
        label, flip = vertex_map(previous, current)
        self.seed = map_cuts(self.last.tight_cuts(), label, flip)
