"""Exact statevector simulation of depth-1 QAOA (T4.2), numpy only, for n <= ~22.

Bit convention: basis index ``k`` ↔ assignment ``x_i = (k >> i) & 1`` (qubit i = vertex i),
the same as Qiskit's little-endian ordering.
"""

from __future__ import annotations

import numpy as np

from qshrink.instances import Instance

MAX_QUBITS = 22


def all_assignments(n: int) -> np.ndarray:
    k = np.arange(2**n, dtype=np.int64)
    return ((k[:, None] >> np.arange(n)) & 1).astype(np.int8)


def cut_vector(inst: Instance) -> np.ndarray:
    """C(x) for every basis state."""
    xs = all_assignments(inst.n)
    c = np.zeros(2**inst.n)
    for u, v, w in inst.edges:
        c += w * (xs[:, u] != xs[:, v])
    return c


def state(inst: Instance, gamma: float, beta: float, cuts: np.ndarray | None = None) -> np.ndarray:
    """|γ,β⟩ = e^{-iβ Σ X} e^{-iγ H_C} |+⟩ as a length-2^n vector."""
    n = inst.n
    if n > MAX_QUBITS:
        raise ValueError(f"statevector limited to n <= {MAX_QUBITS}")
    c = cut_vector(inst) if cuts is None else cuts
    psi = np.exp(-1j * gamma * c) / np.sqrt(2.0**n)
    cb, sb = np.cos(beta), -1j * np.sin(beta)
    psi = psi.reshape([2] * n)  # axis n-1-i is qubit i (C order, little-endian index)
    for q in range(n):
        ax = n - 1 - q
        a0 = np.take(psi, 0, axis=ax)
        a1 = np.take(psi, 1, axis=ax)
        psi = np.stack([cb * a0 + sb * a1, sb * a0 + cb * a1], axis=ax)
    return psi.reshape(-1)


def probabilities(inst: Instance, gamma: float, beta: float) -> np.ndarray:
    return np.abs(state(inst, gamma, beta)) ** 2


def expectation(inst: Instance, gamma: float, beta: float) -> float:
    c = cut_vector(inst)
    return float(np.abs(state(inst, gamma, beta, c)) ** 2 @ c)


def zz_matrix(inst: Instance, gamma: float, beta: float) -> np.ndarray:
    """⟨Z_u Z_v⟩ for all pairs."""
    p = probabilities(inst, gamma, beta)
    s = 1 - 2 * all_assignments(inst.n).astype(float)  # ±1 spins
    zz = (s * p[:, None]).T @ s
    np.fill_diagonal(zz, 0.0)
    return zz
