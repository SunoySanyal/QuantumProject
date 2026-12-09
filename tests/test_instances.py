import itertools

import networkx as nx
import numpy as np
import pytest

from qshrink import generators as gen
from qshrink.exact import solve_cut_mip
from qshrink.instances import (
    Instance,
    brute_force_cut_range,
    list_instances,
    load_instance,
    read_biqmac,
    save_instance,
)


# ---------------------------------------------------------------- format and I/O
def test_roundtrip(tmp_path):
    inst = Instance("t", 4, [(0, 1, 1.5), (1, 2, -2.0)], cmax=3.5, cmin=-2.0,
                    cmax_source="brute force", metadata={"set": "x", "seed": 3})
    path = save_instance(inst, tmp_path / "t.json")
    back = load_instance(path)
    assert back == inst
    assert load_instance("t", directory=tmp_path) == inst


def test_read_biqmac(tmp_path):
    p = tmp_path / "toy"
    p.write_text("3 3\n1 2 5\n2 3 -1\n1 3 2\n", encoding="utf-8")
    inst = read_biqmac(p)
    assert inst.n == 3 and inst.edges == [(0, 1, 5.0), (0, 2, 2.0), (1, 2, -1.0)]


def test_brute_force_matches_naive_enumeration():
    rng = np.random.default_rng(0)
    for _ in range(20):
        n = int(rng.integers(2, 8))
        edges = [(u, v, float(rng.normal())) for u, v in itertools.combinations(range(n), 2)
                 if rng.random() < 0.6]
        inst = Instance("r", n, edges)
        cuts = [inst.cut_value(np.array(x)) for x in itertools.product([0, 1], repeat=n)]
        assert brute_force_cut_range(n, edges) == pytest.approx((max(cuts), min(cuts)))


def test_properties():
    tri = Instance.from_graph("k3", nx.complete_graph(3))
    assert tri.is_regular() and not tri.is_triangle_free() and tri.has_binary_weights()
    assert tri.mean_degree() == 2 and tri.mean_abs_weight() == 1


# ---------------------------------------------------------------- Table 1 property columns
# (regular, triangle-free, weights in {-a, a}) as printed in the paper's Table 1
TABLE1_PROPS = {
    "a": (True, True, True), "b": (False, True, True), "c": (True, False, True),
    "d": (False, False, True), "e": (True, False, False), "f": (False, False, False),
    "100reg": (True, False, False), "100trf": (False, True, False),
}


@pytest.mark.parametrize("name", sorted(TABLE1_PROPS))
def test_table1_properties(name):
    inst = load_instance(name)
    assert (inst.is_regular(), inst.is_triangle_free(), inst.has_binary_weights()) == \
        TABLE1_PROPS[name]


def test_er_ensembles():
    for p in (0.05, 0.1, 0.15, 0.2):
        names = list_instances(f"er100/p{p:g}")
        assert len(names) == 20
        for name in names[:3]:
            inst = load_instance(name)
            assert inst.n == 100 and inst.has_binary_weights() and not inst.is_regular()
            assert not inst.is_triangle_free()  # Table 1: 100rand* are not triangle-free
            assert abs(inst.m / 4950 - p) < 0.05


def test_100_vertex_generators():
    reg = load_instance("100reg")
    assert set(reg.degrees()) == {10}
    trf = load_instance("100trf")
    assert trf.m == 120 and trf.is_triangle_free()
    assert gen.ring_with_chords(100, 20, seed=202).number_of_edges() == 120


# ---------------------------------------------------------------- Table 2 sizes
TABLE2_SIZES = {
    "2x3b": (6, 7), "k6b": (6, 15), "k6n": (6, 15), "3x3b": (9, 12), "k10b": (10, 45),
    "k10n": (10, 45), "4x4b": (16, 24), "t2g10_5555": (100, 200),
    "ising2.5-100_5555": (100, 4950),
}


@pytest.mark.parametrize("name", sorted(TABLE2_SIZES))
def test_table2_sizes(name):
    inst = load_instance(name)
    assert (inst.n, inst.m) == TABLE2_SIZES[name]


# ---------------------------------------------------------------- exact cut values
SMALL = ["a", "b", "c", "d", "e", "f", "2x3b", "k6b", "k6n", "3x3b", "k10b", "k10n", "4x4b"]


@pytest.mark.parametrize("name", SMALL)
def test_stored_cuts_match_independent_mip(name):
    """Acceptance (WP2): Cmax/Cmin cross-checked by two independent methods for n <= 16."""
    inst = load_instance(name)
    assert inst.cmax_source == "brute force"
    hi = solve_cut_mip(inst, "max", time_limit=60)
    lo = solve_cut_mip(inst, "min", time_limit=60)
    assert hi.optimal and lo.optimal
    assert hi.value == pytest.approx(inst.cmax) and lo.value == pytest.approx(inst.cmin)


def test_biqmac_published_optimum_torus():
    """Acceptance (WP2): our exact solver reproduces the published Biq Mac optimum."""
    inst = load_instance("t2g10_5555")
    res = solve_cut_mip(inst, "max", time_limit=120)
    assert res.optimal and res.value == pytest.approx(6049461.0)
