"""WP4 tests: analytic vs statevector vs circuit QAOA, parameters, RQAOA, pipeline."""

import math

import networkx as nx
import numpy as np
import pytest
from qiskit.quantum_info import Statevector

from qshrink import qaoa_analytic as qa
from qshrink import qaoa_statevector as qs
from qshrink.exact import solve_brute_force
from qshrink.instances import Instance, load_instance
from qshrink.pipeline import run
from qshrink.qaoa_circuit import qaoa_circuit, sample
from qshrink.qaoa_params import (
    corollary_parameters,
    estimate_parameters,
    grid_search,
    paper_grid,
)
from qshrink.rqaoa import rqaoa_shrink


def random_graphs(count, seed=0):
    rng = np.random.default_rng(seed)
    out = []
    for k in range(count):
        n = int(rng.integers(3, 10))
        p = float(rng.uniform(0.2, 1.0))
        g = nx.gnp_random_graph(n, p, seed=int(rng.integers(1e9)))
        kind = ("normal", "pm1", "uniform")[k % 3]
        for u, v in g.edges:
            g[u][v]["weight"] = {"normal": rng.normal(), "pm1": rng.choice([-1.0, 1.0]),
                                 "uniform": rng.uniform(0.1, 3.0)}[kind]
        out.append(Instance.from_graph(f"g{k}", g))
    return out


GRAPHS = random_graphs(60)


# ---------------------------------------------------------------- C1: Lemma 5.1
def test_lemma_51_matches_statevector_on_60_graphs():
    """Acceptance (WP4): analytic F = statevector F to machine precision on >= 50 graphs."""
    rng = np.random.default_rng(1)
    worst_prod = worst_subset = 0.0
    for inst in GRAPHS:
        for _ in range(3):
            g, b = rng.uniform(-math.pi, math.pi, size=2)
            sv = qs.expectation(inst, g, b)
            worst_prod = max(worst_prod, abs(qa.expectation(inst, g, b) - sv))
            worst_subset = max(worst_subset, abs(qa.expectation_subset_sum(inst, g, b) - sv))
    assert worst_prod < 1e-10 and worst_subset < 1e-10


def test_zz_all_pairs_match_statevector():
    rng = np.random.default_rng(2)
    for inst in GRAPHS[:20]:
        g, b = rng.uniform(-2, 2, size=2)
        assert np.allclose(qa.zz_matrix(inst, g, b), qs.zz_matrix(inst, g, b), atol=1e-12)


def test_grid_evaluation_matches_pointwise():
    inst = load_instance("k6n")
    gs, bs = paper_grid(), paper_grid()
    F = qa.expectation_grid(inst, gs, bs)
    assert F.shape == (16, 16)
    assert F[3, 5] == pytest.approx(qs.expectation(inst, gs[3], bs[5]), abs=1e-12)


# ---------------------------------------------------------------- C2: Corollary 5.2
@pytest.mark.parametrize("graph,d", [(nx.cycle_graph(10), 2), (nx.petersen_graph(), 3),
                                     (nx.hypercube_graph(3), 3), (nx.hypercube_graph(4), 4),
                                     (nx.complete_bipartite_graph(5, 5), 5)])
def test_corollary_52(graph, d):
    rng = np.random.default_rng(d)
    a = 0.8
    g = nx.convert_node_labels_to_integers(graph)
    for u, v in g.edges:
        g[u][v]["weight"] = a * rng.choice([-1.0, 1.0])
    inst = Instance.from_graph("cor", g)
    gp, bp = corollary_parameters(a, d)
    assert estimate_parameters(inst) == pytest.approx((gp, bp))
    fp = qa.expectation(inst, gp, bp)
    res = grid_search(inst, np.linspace(0, math.pi / a, 301), np.linspace(0, math.pi / 2, 151))
    assert fp >= res["max"] - 1e-12  # no grid point beats the predicted maximiser
    eps = 1e-6  # and it is a stationary point
    assert (qa.expectation(inst, gp + eps, bp) - qa.expectation(inst, gp - eps, bp)) / eps == \
        pytest.approx(0, abs=1e-6)


def test_estimate_edge_cases():
    star = Instance("s", 3, [(0, 1, 2.0)])  # d-bar = 2/3 <= 1
    assert estimate_parameters(star) == pytest.approx((math.pi / 4, math.pi / 8))
    assert estimate_parameters(Instance("e", 3, [])) == (0.0, math.pi / 8)


def test_paper_grid():
    grid = paper_grid()
    assert len(grid) == 16 and grid[0] == 0 and grid[-1] == pytest.approx(1.5)


# ---------------------------------------------------------------- circuit conventions
@pytest.mark.parametrize("k", range(6))
def test_circuit_state_equals_statevector(k):
    inst = GRAPHS[k]
    qc, g, b = qaoa_circuit(inst, measure=False)
    rng = np.random.default_rng(k)
    gm, bt = rng.uniform(-2, 2, size=2)
    psi = Statevector(qc.assign_parameters({g: gm, b: bt})).data
    assert abs(np.vdot(psi, qs.state(inst, gm, bt))) == pytest.approx(1.0, abs=1e-10)


def test_sampled_ideal_matches_analytic():
    inst = load_instance("k6n")
    pts = np.array([[0.7, 0.3], [1.2, 0.5], estimate_parameters(inst)])
    shots = 40_000
    res = sample(inst, pts, "ideal", shots=shots, seed=7)
    c = qs.cut_vector(inst)
    for (g, b), mean in zip(pts, res.cut_means, strict=True):
        p = qs.probabilities(inst, g, b)
        mu, sd = p @ c, math.sqrt(p @ c**2 - (p @ c) ** 2)
        assert abs(mean - mu) < 5 * sd / math.sqrt(shots)
    assert res.bits[0].shape == (shots, inst.n)


def test_noisy_backend_runs():
    inst = load_instance("2x3b")
    res = sample(inst, [estimate_parameters(inst)], "noisy:FakeSherbrooke", shots=2000, seed=3)
    assert inst.cmin <= res.cut_means[0] <= inst.cmax
    assert res.metadata["two_qubit_gates"] >= inst.m


# ---------------------------------------------------------------- RQAOA
@pytest.mark.parametrize("seed", range(8))
def test_rqaoa_optimal_on_trees(seed):
    rng = np.random.default_rng(seed)
    t = nx.random_labeled_tree(9, seed=seed)
    for u, v in t.edges:
        t[u][v]["weight"] = rng.normal()
    inst = Instance.from_graph("tree", t)
    s = rqaoa_shrink(inst, inst.n - 2)
    best = solve_brute_force(s.graph)
    # a tree can satisfy every edge: cut all positive ones, keep negative ones uncut
    opt = sum(max(w, 0) for w in inst.weights())
    assert inst.cut_value(s.unshrink(best.x)) == pytest.approx(opt)


def test_rqaoa_consistent_on_dense_graphs():
    for inst in GRAPHS[:10]:
        s = rqaoa_shrink(inst, max(inst.n - 3, 0))
        best = solve_brute_force(s.graph)
        val = inst.cut_value(s.unshrink(best.x))
        assert val == pytest.approx(best.value + s.offset)
        assert val <= solve_brute_force(inst).value + 1e-9


# ---------------------------------------------------------------- pipeline on 2x3b
@pytest.mark.parametrize("correlations", ["lp", "lp_resolve", "random", "rqaoa"])
@pytest.mark.parametrize("solver", ["ip", "qaoa_exact", "qaoa_ideal", "qaoa_noisy:FakeSherbrooke",
                                    "coin"])
def test_pipeline_2x3b_all_backends(correlations, solver):
    """Acceptance (WP4): one end-to-end run on 2x3b works for every solver backend."""
    inst = load_instance("2x3b")
    r = run(inst, 2, correlations, solver, shots=2000, seed=11)
    assert r.ratio is not None and -1e-9 <= r.ratio <= 1 + 1e-9
    assert r.metadata["shrunk_n"] == 4
    if solver == "ip" and correlations.startswith("lp"):
        assert r.ratio == pytest.approx(1.0)


def test_pipeline_qaoa_ideal_matches_exact():
    inst = load_instance("3x3b")
    exact = run(inst, 3, "lp", "qaoa_exact")
    sampled = run(inst, 3, "lp", "qaoa_ideal", shots=50_000, seed=5)
    assert sampled.mean_cut == pytest.approx(exact.mean_cut, abs=0.06)


@pytest.mark.hardware
def test_pipeline_on_ibm_hardware():  # pragma: no cover - needs QPU time; run explicitly
    inst = load_instance("2x3b")
    r = run(inst, 2, "lp", "qaoa_ibm:ibm_rensselaer", shots=1000, seed=1)
    assert 0 <= r.ratio <= 1
