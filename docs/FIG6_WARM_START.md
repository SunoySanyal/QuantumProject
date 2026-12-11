# Fig. 6: warm-started LP re-solving (T7.4)

`python scripts/exp_fig6.py shrink --lp-start warm` speeds up the `lp_resolve` method. The
default, `--lp-start cold`, is the reference: every cycle-relaxation LP is solved from scratch.

## What it does

After every merge the next LP (on the merged graph) starts with the triangle inequalities that
were **tight at the previous optimum**, mapped onto the merged graph's vertices
(`qshrink.relaxation.map_cuts`, `qshrink.shrinking.WarmLPCorrelations`):

- vertex `a` of the previous graph becomes `label[a]` of the new one, and its side is
  complemented if `flip[a] = 1` (`qshrink.shrinking.vertex_map`);
- a triangle with two vertices on the same new vertex is dropped; for any other triangle, switching
  a vertex maps the four triangle inequalities of the triple onto each other, so each mapped row is
  again one of the four patterns (checked by `test_map_cuts_is_the_substitution`).

Separation then adds only what is still violated, until nothing is violated by more than `tol`.
So the LP optimum **value** is the same as a cold solve (`test_warm_lp_shrinking_matches_cold_bounds_and_is_valid`).
Seeding only the tight rows (about 12k of 40k at n = 100), not every row of the previous LP, gave
the same time per solve with smaller LPs.

Output files are unchanged: same snapshot JSON in `fig6/shrunk/`, same `shrink.jsonl` row plus a
field `"lp_start": "warm"` (or `"cold"`), still resumable.

## Speed

`100rand0.05_00`, whole pass to k = 90 (this PC, Ryzen 5 5500, with other jobs running):
**1,266 s warm vs 6,627 s cold** (cold: the committed run on the old PC), about 5x. Per LP at
n ≈ 95: 22–30 s warm against about 190 s cold. HiGHS takes essentially all the time (the Python
separation is 0.3 s of a 196 s cold solve), which is why a speed-up has to change the LP the
solver sees.

## It is not bit-identical, and why

The merge sequence differs from the cold run, usually from the **second** merge (the first LP is
solved cold in both). Two reasons, both about ties, not errors:

1. **Degenerate LP.** The cycle relaxation of these graphs has many optimal vertices with the same
   value. Cold and warm solves reach the same bound but can stop at different optimal X
   (max |ΔX| up to 0.67 on the same graph).
2. **Round-off decides the tie-break.** Dozens of pairs have |b_uv| = 1. The pair choice sorts the
   floating-point |b| exactly, so 1.0 vs 0.9999999999 decides between them, not the lexicographic
   rule of convention A7. Even with the same X up to 1e-12 the chosen pair can differ.

The cold run is reproducible on the same software: re-run on this PC, its first three merges on
`100rand0.05_00` equal the committed snapshot.

## Does it change the results?

- `100rand0.05_00`: merge order differs from merge 2 on (56 of 90 merges in common), offsets
  differ, but after an exact Gurobi solve both give the proven optimum **191 at every k = 10…90**
  (r = 1.00 for both).
- 32 random G(30, p) graphs, p ∈ {0.17, 0.35, 0.5, 0.7}, k ∈ {10, 15, 20, 25}, exact solves with
  Gurobi: the merge order never matched, the ratio r showed no bias: mean (warm − cold) =
  +0.0019, sd 0.014; warm higher in 34, lower in 24, equal in 70 of 128 cases; identical at the
  sparsest density.

So warm and cold are the same method with a different (equally valid) choice among tied LP
optima. Rows made with each are marked in `shrink.jsonl` (`lp_start`).
