"""WP3 tests: transforms, exact solvers, LP relaxation, shrinking, baselines, metrics."""

import itertools

import networkx as nx
import numpy as np
import pytest

from qshrink.baselines import coin_flip_expected, coin_flip_samples, cut_values, goemans_williamson
from qshrink.exact import solve_brute_force, solve_cut_mip, solve_exact
from qshrink.instances import Instance, load_instance
from qshrink.metrics import approximation_ratio, relative_deviation
from qshrink.relaxation import solve_cycle_relaxation
from qshrink.shrinking import (
    ParityUnionFind,
    correlations_from_cut,
    lp_correlations,
    shrink,
    shrink_iteratively,
    zero_correlations,
)
from qshrink.transforms import (
    cut_to_qubo_assignment,
    maxcut_to_qubo,
    qubo_to_maxcut,
    qubo_value,
)

RNG = np.random.default_rng(1234)


def random_instance(n, p=0.6, kind="normal", seed=0):
    g = nx.gnp_random_graph(n, p, seed=seed)
    rng = np.random.default_rng(seed)
    for u, v in g.edges:
        g[u][v]["weight"] = rng.normal() if kind == "normal" else rng.choice([-1.0, 1.0])
    return Instance.from_graph(f"rand{n}_{seed}", g)


def all_cuts(inst):
    xs = np.array(list(itertools.product([0, 1], repeat=inst.n)))
    return xs, cut_values(inst, xs)


SMALL_NAMES = ["a", "b", "c", "d", "e", "f", "2x3b", "k6b", "k6n", "3x3b", "k10b", "k10n", "4x4b"]


# ---------------------------------------------------------------- T3.1 transforms
@pytest.mark.parametrize("n", [1, 2, 3, 5, 8])
def test_qubo_to_maxcut(n):
    q = RNG.normal(size=(n, n))
    inst, c = qubo_to_maxcut(q)
    xs, cuts = all_cuts(inst)
    for x, w in zip(xs, cuts, strict=True):
        assert qubo_value(q, cut_to_qubo_assignment(x)) == pytest.approx(w / 2 + c)
    best = solve_brute_force(inst, "max")
    qbest = max(qubo_value(q, np.array(z)) for z in itertools.product([0, 1], repeat=n))
    assert best.value / 2 + c == pytest.approx(qbest)


def test_maxcut_to_qubo():
    inst = random_instance(7, seed=3)
    q = maxcut_to_qubo(inst)
    xs, cuts = all_cuts(inst)
    assert np.allclose([qubo_value(q, x) for x in xs], cuts)


# ---------------------------------------------------------------- T3.2 exact
@pytest.mark.parametrize("seed", range(5))
def test_brute_force_vs_mip(seed):
    inst = random_instance(9, seed=seed)
    for sense in ("max", "min"):
        bf, mip = solve_brute_force(inst, sense), solve_cut_mip(inst, sense, time_limit=30)
        assert bf.value == pytest.approx(mip.value)
        assert inst.cut_value(bf.x) == pytest.approx(bf.value)


def test_solve_exact_matches_stored():
    for name in SMALL_NAMES:
        inst = load_instance(name)
        assert solve_exact(inst, "max").value == pytest.approx(inst.cmax)
        assert solve_exact(inst, "min").value == pytest.approx(inst.cmin)


# ---------------------------------------------------------------- T3.3 relaxation
@pytest.mark.parametrize("name", SMALL_NAMES)
def test_lp_bound_at_least_cmax(name):
    inst = load_instance(name)
    r = solve_cycle_relaxation(inst)
    assert r.bound >= inst.cmax - 1e-7


@pytest.mark.parametrize("shape", [(2, 3), (3, 3), (4, 4), (3, 5)])
def test_lp_integral_on_planar_grids(shape):
    """Planar graphs have no K5 minor, so the cycle relaxation is exact (Barahona)."""
    g = nx.grid_2d_graph(*shape)
    rng = np.random.default_rng(sum(shape))
    for u, v in g.edges:
        g[u][v]["weight"] = rng.normal()
    inst = Instance.from_graph("grid", g)
    r = solve_cycle_relaxation(inst)
    assert r.bound == pytest.approx(solve_brute_force(inst).value, abs=1e-7)


def test_lp_known_gap_k5():
    k5 = Instance.from_graph("k5", nx.complete_graph(5))
    assert solve_cycle_relaxation(k5).bound == pytest.approx(20 / 3)


def test_lp_solution_satisfies_all_triangles():
    inst = random_instance(12, p=0.9, seed=7)
    X = solve_cycle_relaxation(inst).X
    for t, u, v in itertools.combinations(range(inst.n), 3):
        a, b, c = X[t, u], X[u, v], X[t, v]
        assert a - b - c <= 1e-6 and -a + b - c <= 1e-6 and -a - b + c <= 1e-6
        assert a + b + c <= 2 + 1e-6


def test_correlations_range():
    b = solve_cycle_relaxation(random_instance(8, seed=2)).correlations()
    assert np.allclose(b, b.T) and np.all(np.abs(b) <= 1 + 1e-9) and np.all(np.diag(b) == 0)


# ---------------------------------------------------------------- T3.5 / T3.6 shrinking
def test_union_find_parity():
    uf = ParityUnionFind(5)
    uf.union(0, 1, 1)
    uf.union(1, 2, 1)
    uf.union(3, 2, 0)
    assert uf.find(2)[1] == 0 and uf.find(1)[1] == 1 and uf.find(3)[1] == 0
    assert not uf.union(0, 3, 0)


@pytest.mark.parametrize("seed", range(10))
def test_cut_value_preserved_under_shrink(seed):
    """T3.6 property: C_original(unshrink(x')) = C_shrunk(x') + offset for all x'."""
    inst = random_instance(8, seed=seed)
    b = RNG.uniform(-1, 1, size=(8, 8))
    b = (b + b.T) / 2
    for k in range(8):
        s = shrink(inst, b, k)
        assert s.graph.n == inst.n - k
        xs, cuts = all_cuts(s.graph)
        orig = cut_values(inst, s.unshrink_many(xs))
        assert np.allclose(orig, cuts + s.offset)


def test_shrink_respects_sigma():
    inst = random_instance(6, seed=1)
    b = zero_correlations(6)
    b[0, 1] = b[1, 0] = -0.9  # opposite
    b[2, 3] = b[3, 2] = 0.8  # same
    s = shrink(inst, b, 2)
    assert s.merges == [(0, 1, -1), (2, 3, 1)]
    for x in itertools.product([0, 1], repeat=s.graph.n):
        y = s.unshrink(np.array(x))
        assert y[0] != y[1] and y[2] == y[3]


def test_shrink_skips_pairs_in_same_supervertex():
    b = zero_correlations(4)
    for u, v, val in [(0, 1, 1.0), (1, 2, 0.9), (0, 2, 0.8), (2, 3, 0.1)]:
        b[u, v] = b[v, u] = val
    inst = Instance.from_graph("k4", nx.complete_graph(4))
    s = shrink(inst, b, 3)
    assert [m[:2] for m in s.merges] == [(0, 1), (1, 2), (2, 3)]


@pytest.mark.parametrize("name", SMALL_NAMES)
def test_shrinking_with_optimal_correlations_keeps_optimum(name):
    """Acceptance (WP3): IP-optimal correlations + exact solve of the shrunk graph = optimum."""
    inst = load_instance(name)
    b = correlations_from_cut(solve_brute_force(inst).x)
    for k in range(inst.n):
        s = shrink(inst, b, k)
        best = solve_brute_force(s.graph)
        assert best.value + s.offset == pytest.approx(inst.cmax)
        assert inst.cut_value(s.unshrink(best.x)) == pytest.approx(inst.cmax)


@pytest.mark.parametrize("name", SMALL_NAMES)
def test_lp_shrinking_on_small_instances(name):
    """Paper claim C4 (Fig. 5 solid blue lines): LP shrinking + IP stays optimal."""
    inst = load_instance(name)
    s_all = [shrink(inst, lp_correlations(inst), k) for k in range(inst.n)]
    ratios = [(solve_brute_force(s.graph).value + s.offset - inst.cmin) / (inst.cmax - inst.cmin)
              for s in s_all]
    assert min(ratios) == pytest.approx(1.0)


def test_random_shrinking_is_random_and_valid():
    inst = load_instance("3x3b")
    a = shrink(inst, zero_correlations(9), 4, rng=np.random.default_rng(1))
    b = shrink(inst, zero_correlations(9), 4, rng=np.random.default_rng(2))
    assert a.merges != b.merges
    assert all(m[2] == 1 for m in a.merges)  # b = 0 -> sigma = +1


def test_shrink_iteratively_with_lp():
    inst = load_instance("3x3b")
    s = shrink_iteratively(inst, lp_correlations, 5)
    assert s.graph.n == 4
    best = solve_brute_force(s.graph)
    assert inst.cut_value(s.unshrink(best.x)) == pytest.approx(best.value + s.offset)


def test_shrink_iteratively_edges_only():
    inst = load_instance("2x3b")
    edges = {(u, v) for u, v, _ in inst.edges}
    s = shrink_iteratively(inst, lambda g: np.ones((g.n, g.n)), 1, edges_only=True)
    assert s.merges[0][:2] in edges


# ---------------------------------------------------------------- T3.7 baselines
def test_coin_flip():
    inst = load_instance("k10n")
    samples = coin_flip_samples(inst, 200_000, np.random.default_rng(0))
    assert samples.mean() == pytest.approx(coin_flip_expected(inst), abs=0.02)


def test_goemans_williamson():
    inst = Instance.from_graph("c5", nx.cycle_graph(5))
    res = goemans_williamson(inst, hyperplanes=2000, rng=np.random.default_rng(0))
    assert res.best_cut == 4  # C5: max cut 4
    assert res.sdp_bound >= 4 - 1e-6
    assert res.mean_cut >= 0.878 * 4 - 0.05  # GW guarantee for non-negative weights


# ---------------------------------------------------------------- T3.8 metrics
def test_metrics():
    assert approximation_ratio(5, 1, 9) == 0.5
    assert np.allclose(approximation_ratio(np.array([1, 9]), 1, 9), [0, 1])
    assert relative_deviation(np.array([0.0, 1.0, 2.0]), 1.5) == 0.25
    with pytest.raises(ValueError):
        approximation_ratio(1, 2, 2)


@pytest.mark.parametrize("name", ["3x3b", "k6n", "k10b", "4x4b"])
def test_iterative_shrinking_with_optimal_correlations_keeps_optimum(name):
    """Relations chosen on the shrunk graph must map back with the right super-vertex parity."""
    inst = load_instance(name)

    def optimal_corr(g):
        return correlations_from_cut(solve_brute_force(g).x)

    for k in range(1, inst.n):
        s = shrink_iteratively(inst, optimal_corr, k)
        best = solve_brute_force(s.graph)
        assert inst.cut_value(s.unshrink(best.x)) == pytest.approx(inst.cmax)


def test_triangle_mip_matches_brute_force():
    from qshrink.exact import solve_cut_triangle_mip

    for seed in range(4):
        inst = random_instance(10, p=0.9, seed=seed)
        for sense in ("max", "min"):
            r = solve_cut_triangle_mip(inst, sense, time_limit=60)
            assert r.optimal and r.value == pytest.approx(solve_brute_force(inst, sense).value)
    k7 = Instance.from_graph("k7", nx.complete_graph(7))  # LP = 14 is not tight: MIP loop runs
    r = solve_cut_triangle_mip(k7, "max", time_limit=60)
    assert r.optimal and r.value == 12


@pytest.mark.gurobi
def test_gurobi_cut_solver_matches_brute_force():
    gp = pytest.importorskip("gurobipy")
    from qshrink.exact import solve_cut_gurobi

    inst = random_instance(10, p=0.7, seed=1)
    try:
        r = solve_cut_gurobi(inst, "max", time_limit=30)
    except gp.GurobiError as exc:
        pytest.skip(f"no usable Gurobi licence: {exc}")
    assert r.optimal and r.value == pytest.approx(solve_brute_force(inst).value)


# ---------------------------------------------------------------- T7.4 warm-started LP shrinking
def _row_value(row, X):
    """lhs - rhs of one triangle inequality row (i, j, k, pattern) at X."""
    from qshrink.relaxation import _PATTERNS, _RHS

    i, j, k, p = row
    return float(_PATTERNS[p] @ [X[i, j], X[j, k], X[i, k]] - _RHS[p])


@pytest.mark.parametrize("seed", range(5))
def test_map_cuts_is_the_substitution(seed):
    """A mapped row evaluated at X_new equals the original row at the pulled-back X_old."""
    from qshrink.relaxation import map_cuts

    rng = np.random.default_rng(seed)
    n_old, n_new = 9, 6
    label = np.concatenate([np.arange(n_new), rng.integers(0, n_new, n_old - n_new)])
    rng.shuffle(label)
    flip = rng.integers(0, 2, n_old)
    Xn = rng.random((n_new, n_new))
    Xn = np.triu(Xn, 1) + np.triu(Xn, 1).T
    f = flip[:, None] ^ flip[None, :]
    Xo = np.where(f == 1, 1 - Xn[np.ix_(label, label)], Xn[np.ix_(label, label)])
    for i, j, k in itertools.combinations(range(n_old), 3):
        for p in range(4):
            out = map_cuts(np.array([[i, j, k, p]]), label, flip)
            if len({label[i], label[j], label[k]}) < 3:
                assert len(out) == 0
            else:
                assert len(out) == 1
                assert _row_value(out[0], Xn) == pytest.approx(_row_value((i, j, k, p), Xo))


def test_initial_cuts_do_not_change_the_bound():
    inst = random_instance(14, p=0.7, seed=3)
    cold = solve_cycle_relaxation(inst)
    warm = solve_cycle_relaxation(inst, initial_cuts=cold.tight_cuts())
    assert warm.bound == pytest.approx(cold.bound, abs=1e-7)
    assert warm.rounds <= cold.rounds
    assert cold.tight.sum() <= cold.n_cuts


@pytest.mark.parametrize("seed", range(3))
def test_warm_lp_shrinking_matches_cold_bounds_and_is_valid(seed):
    """Every warm-started LP has the cold LP's optimum on the same shrunk graph."""
    from qshrink.shrinking import WarmLPCorrelations

    inst = random_instance(16, p=0.5, seed=10 + seed)
    w = WarmLPCorrelations()
    steps = []
    s = shrink_iteratively(inst, w, 10, on_step=steps.append)
    graphs = [inst] + [st.graph for st in steps[:-1]]  # the graph each LP was solved on
    assert len(w.history) == 10 and all(h["seeded"] > 0 for h in w.history[1:])
    for g, h in zip(graphs, w.history, strict=True):
        assert h["bound"] == pytest.approx(solve_cycle_relaxation(g).bound, abs=1e-6)
    best = solve_brute_force(s.graph)
    assert inst.cut_value(s.unshrink(best.x)) == pytest.approx(best.value + s.offset)


def test_warm_lp_shrinking_equals_cold_when_lp_is_nondegenerate():
    """On a planar grid with generic weights the LP optimum is a unique integral cut, so warm
    and cold re-solves give the same correlations and the same merge order."""
    from qshrink.shrinking import WarmLPCorrelations

    g = nx.grid_2d_graph(3, 4)
    rng = np.random.default_rng(5)
    for u, v in g.edges:
        g[u][v]["weight"] = rng.normal()
    inst = Instance.from_graph("grid", g)
    cold = shrink_iteratively(inst, lp_correlations, 9)
    warm = shrink_iteratively(inst, WarmLPCorrelations(), 9)
    assert warm.merges == cold.merges and warm.offset == pytest.approx(cold.offset)
