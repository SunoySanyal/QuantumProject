"""Closed-form depth-1 QAOA expectation values for weighted MaxCut (T4.1, claim C1).

Conventions (paper eqs. 7-13, derivation in docs/THEORY_NOTES.md §5.1):
``|γ,β⟩ = e^{-iβ Σ X} e^{-iγ H_C} |+⟩``, ``H_C = Σ_uv (w_uv/2)(I - Z_u Z_v)``,
F = ⟨H_C⟩ (maximised).

Two equivalent forms of Lemma 5.1 (eq. 19):

* :func:`edge_value_subset_sum` - the paper's literal form with the sum over odd subsets of the
  common neighbourhood Λ(u,v). Exponential in |Λ|; reference implementation only.
* :func:`zz_matrix` / :func:`expectation` - the product form (Ozaeta et al. 2022). Using
  ``Σ_{N⊆Λ, |N| odd} Π_N b_r Π_{Λ\\N} a_r = ½[Π_Λ (a_r+b_r) - Π_Λ (a_r-b_r)]`` and the fact that
  vertices outside Λ contribute the same factor to both products, for **every** pair u ≠ v:

      ⟨Z_u Z_v⟩ = -½ sin4β sin(γ w_uv) (Π_{s≠u,v} cos γw_us + Π_{t≠u,v} cos γw_vt)
                  + ½ sin²2β (Π_{r≠u,v} cos γ(w_ur - w_vr) - Π_{r≠u,v} cos γ(w_ur + w_vr))

  with w = 0 for non-edges (cos 0 = 1, sin 0 = 0 make them neutral), and
  ``f_uv = (w_uv/2)(1 - ⟨Z_u Z_v⟩)``. Cost O(n) per pair, vectorised over parameter grids.
"""

from __future__ import annotations

import itertools
import math

import numpy as np

from qshrink.instances import Instance


def weight_matrix(inst: Instance) -> np.ndarray:
    w = np.zeros((inst.n, inst.n))
    for u, v, wt in inst.edges:
        w[u, v] += wt
        w[v, u] += wt
    return w


def _pair_zz(W: np.ndarray, u: int, v: int, g: np.ndarray, b: np.ndarray) -> np.ndarray:
    """⟨Z_u Z_v⟩ for parameter arrays g, b of equal shape (any pair u != v)."""
    mask = np.ones(W.shape[0], dtype=bool)
    mask[[u, v]] = False
    wu, wv = W[u, mask], W[v, mask]
    gg = g[..., None]
    pu = np.prod(np.cos(gg * wu), axis=-1)
    pv = np.prod(np.cos(gg * wv), axis=-1)
    pm = np.prod(np.cos(gg * (wu - wv)), axis=-1)
    pp = np.prod(np.cos(gg * (wu + wv)), axis=-1)
    return (-0.5 * np.sin(4 * b) * np.sin(g * W[u, v]) * (pu + pv)
            + 0.5 * np.sin(2 * b) ** 2 * (pm - pp))


def zz_matrix(inst: Instance, gamma: float, beta: float, pairs: str = "all") -> np.ndarray:
    """n×n matrix of ⟨Z_u Z_v⟩ at (γ, β); ``pairs="edges"`` fills only edges (rest 0)."""
    W = weight_matrix(inst)
    n = inst.n
    out = np.zeros((n, n))
    g, b = np.asarray(float(gamma)), np.asarray(float(beta))
    if pairs == "edges":
        todo = [(u, v) for u, v, _ in inst.edges]
    elif pairs == "all":
        todo = list(itertools.combinations(range(n), 2))
    else:
        raise ValueError("pairs must be 'all' or 'edges'")
    for u, v in todo:
        out[u, v] = out[v, u] = float(_pair_zz(W, u, v, g, b))
    return out


def expectation(inst: Instance, gamma, beta) -> np.ndarray | float:
    """F(γ, β) = ⟨H_C⟩, eq. (18). ``gamma``/``beta`` may be arrays (broadcast together)."""
    g, b = np.broadcast_arrays(np.asarray(gamma, dtype=float), np.asarray(beta, dtype=float))
    W = weight_matrix(inst)
    total = np.zeros(g.shape)
    for u, v, w in inst.edges:
        total += 0.5 * w * (1.0 - _pair_zz(W, u, v, g, b))
    return float(total) if total.ndim == 0 else total


def expectation_grid(inst: Instance, gammas: np.ndarray, betas: np.ndarray) -> np.ndarray:
    """F on the grid: result[i, j] = F(gammas[i], betas[j])."""
    G, B = np.meshgrid(np.asarray(gammas, float), np.asarray(betas, float), indexing="ij")
    return expectation(inst, G, B)


def edge_value_subset_sum(inst: Instance, u: int, v: int, gamma: float, beta: float) -> float:
    """f_uv from the paper's eq. (19) verbatim (sum over odd subsets of Λ(u,v))."""
    W = weight_matrix(inst)
    w = W[u, v]
    nu = [s for s in range(inst.n) if s not in (u, v) and W[u, s] != 0]
    nv = [t for t in range(inst.n) if t not in (u, v) and W[v, t] != 0]
    lam = sorted(set(nu) & set(nv))
    pu = math.prod(math.cos(gamma * W[u, s]) for s in nu)
    pv = math.prod(math.cos(gamma * W[v, t]) for t in nv)
    odd = 0.0
    for k in range(1, len(lam) + 1, 2):
        for sub in itertools.combinations(lam, k):
            ss = set(sub)
            term = math.prod(math.cos(gamma * W[u, s]) for s in nu if s not in ss)
            term *= math.prod(math.cos(gamma * W[v, t]) for t in nv if t not in ss)
            term *= math.prod(math.sin(gamma * W[u, r]) * math.sin(gamma * W[v, r]) for r in sub)
            odd += term
    return w * (0.5 + 0.25 * math.sin(4 * beta) * math.sin(gamma * w) * (pu + pv)
                - 0.5 * math.sin(2 * beta) ** 2 * odd)


def expectation_subset_sum(inst: Instance, gamma: float, beta: float) -> float:
    return sum(edge_value_subset_sum(inst, u, v, gamma, beta) for u, v, _ in inst.edges)
