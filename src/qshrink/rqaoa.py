"""Depth-1 recursive QAOA (Bravyi et al. 2020) as used in the paper's §6.3 (T4.6).

At every step: compute ⟨Z_u Z_v⟩ on the edges of the current (shrunk) graph from the analytic
formula at the parameter estimate (eq. 37) of that graph, merge the edge with the largest
|⟨Z_u Z_v⟩| with σ = sign, repeat until ``n_stop`` vertices remain, then solve the rest exactly
(ambiguity A15). No per-step parameter optimisation, as in the paper.
"""

from __future__ import annotations

import numpy as np

from qshrink import qaoa_analytic
from qshrink.instances import Instance
from qshrink.qaoa_params import estimate_parameters
from qshrink.shrinking import Shrunk, shrink_iteratively


def qaoa_edge_correlations(g: Instance) -> np.ndarray:
    gamma, beta = estimate_parameters(g)
    return qaoa_analytic.zz_matrix(g, gamma, beta, pairs="edges")


def rqaoa_shrink(inst: Instance, num_shrunk: int, on_step=None) -> Shrunk:
    """Shrink ``num_shrunk`` vertices with RQAOA correlations (edges only)."""
    return shrink_iteratively(inst, qaoa_edge_correlations, num_shrunk, edges_only=True,
                              on_step=on_step)
