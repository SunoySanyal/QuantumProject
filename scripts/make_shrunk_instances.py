"""T2.3: the shrunk 2x3-grid instances of Table 1 ("2x3g<k><s>").

Paper naming: k = number of vertices of the shrunk graph, s = "c" (shrunk with cycle-relaxation
correlations), "r" (random shrinking) or "rc" (both give the same graph). They are derived from
``2x3b`` with the code of WP3:

- c: correlations from the dense cycle relaxation of 2x3b, solved once (paper §6.2);
- r: all-zero correlations, random pair order with seed RANDOM_SEED.

Our 2x3b has its own random ±1 weights (the paper's are unpublished), so the derived graphs can
differ from the paper's; the property comparison with Table 1 is printed at the end.

    python scripts/make_shrunk_instances.py
"""

from __future__ import annotations

import numpy as np

from qshrink.exact import solve_brute_force
from qshrink.instances import INSTANCES_DIR, load_instance, save_instance
from qshrink.shrinking import lp_correlations, shrink, zero_correlations

RANDOM_SEED = 301

# Table 1 rows for the 2x3 set: name -> (regular, triangle-free, weights in {-a, a}).
# The second "2x3g5c" row of the paper is listed as 2x3g5c* (ambiguity A2).
TABLE1 = {
    "2x3g2r": (True, True, True), "2x3g3rc": (True, False, True), "2x3g4c": (True, True, False),
    "2x3g4r": (False, True, True), "2x3g5c": (False, False, False), "2x3g5c*": (False, False, True),
    "2x3g6rc": (False, False, True),
}


def canonical(inst) -> tuple:
    return tuple((u, v, round(w, 12)) for u, v, w in inst.edges)


def main() -> None:
    base = load_instance("2x3b")
    b_lp = lp_correlations(base)
    rows = []
    for k_left in range(2, base.n + 1):
        num = base.n - k_left
        sc = shrink(base, b_lp, num)
        sr = shrink(base, zero_correlations(base.n), num, rng=np.random.default_rng(RANDOM_SEED))
        variants = {"rc": sc} if canonical(sc.graph) == canonical(sr.graph) else {"c": sc, "r": sr}
        for tag, s in variants.items():
            g = s.graph
            g.name = f"2x3g{k_left}{tag}"
            g.metadata = {
                "set": "table1_2x3g",
                "source": "derived from 2x3b by shrinking (scripts/make_shrunk_instances.py)",
                "shrunk_from": "2x3b",
                "num_shrunk": num,
                "correlations": {"c": "cycle relaxation", "r": "random (zero)",
                                 "rc": "cycle relaxation = random"}[tag],
                "random_seed": RANDOM_SEED if "r" in tag else None,
                "merges": s.merges,
                "offset": s.offset,
                "weights": "derived from ±1",
            }
            g.solve_brute_force()
            opt = solve_brute_force(g).value + s.offset
            g.metadata["best_original_cut_after_unshrink"] = opt
            save_instance(g, INSTANCES_DIR / "table1_2x3g" / f"{g.name}.json")
            rows.append((g.name, g.n, g.m, g.is_regular(), g.is_triangle_free(),
                         g.has_binary_weights(), opt, base.cmax))

    print(f"{'name':<10} n  m  reg   trfree binary   best cut / 2x3b cmax   "
          "Table 1 (reg, trf, bin)")
    for name, n, m, reg, trf, binw, opt, cmax in rows:
        paper = TABLE1.get(name, "not in Table 1")
        print(f"{name:<10} {n}  {m:<2} {reg!s:<5} {trf!s:<6} {binw!s:<6}   {opt:g} / {cmax:g}"
              f"                {paper}")


if __name__ == "__main__":
    main()
