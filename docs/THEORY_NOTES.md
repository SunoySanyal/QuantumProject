# Theory notes (WP1, deliverable D1.1)

Paper: Wagner, Nüßlein, Liers, arXiv:2302.05493v3 (2024). Equation numbers below are the
**paper's** numbers. Several differ from the numbers used in `WORK_PLAN.md`; see the table at the end.

Every formula used in WP3/WP4 is listed here with either a derivation or a reference, and every
statement marked **[checked]** is confirmed numerically by `scripts/wp1_theory_checks.py`
(output in `reports/wp1_theory_checks_output.txt`).

---

## 1. Notation

- Graph `G = (V, E)`, weights `w_uv ∈ ℝ` (may be negative). `n = |V|`.
- `N(u)` = neighbours of `u`. `N_v(u) = N(u) \ {v}`. `Λ(u,v) = N(u) ∩ N(v)` (common neighbours).
- Cut indicator: `x ∈ {0,1}^V`, cut value
  `C(x) = Σ_{uv∈E} w_uv (x_u + x_v − 2 x_u x_v) = Σ_{uv∈E} w_uv [x_u ≠ x_v]`   (6a). **Maximised.**
- Qubit `u` ↔ vertex `u`; `Z_u|x⟩ = (−1)^{x_u}|x⟩`, so `[x_u ≠ x_v] = (1 − Z_u Z_v)/2`.

## 2. MaxCut ↔ QUBO (§3, task T1.1)

QUBO (5): `max Σ_{i,j} q_ij x_i x_j`, `x ∈ {0,1}^n`. The paper builds a graph on `K_{n+1}` with
an extra vertex 0:

- `w_ij = q_ij + q_ji` for `1 ≤ i < j ≤ n`,
- `w_i0 = Σ_{j=1}^{n} (q_ij + q_ji)` (**the sum includes j = i**, giving `2 q_ii`),
- `C = ¼ ( Σ_e w_e + 2 Σ_i q_ii + Σ_{i<j} (q_ij + q_ji) )`,
- `x_i = 1` iff vertex `i` is on vertex 0's side (edge `i0` not cut).

Then **`Q(x) = −W/2 + C`** for the cut weight `W` **[checked]**, 50 random 3-variable QUBOs,
error ≤ 2e‑15.

Hand check (n = 1): `w_10 = 2q_11`, `C = q_11`. `x = 1`: no cut, `W = 0`, `Q = q_11 = C` ✓.
`x = 0`: `W = 2q_11`, `Q = 0 = −q_11 + q_11` ✓.

**Consequence (ambiguity A12):** because of the minus sign, *maximising* the QUBO is the same as
*minimising* the cut, i.e. MaxCut on `−w`. The paper's experiments are all posed directly as MaxCut,
so this only matters if we ever feed a QUBO in: then negate the weights.

## 3. Cycle relaxation and correlations (§4, task T1.2)

Odd-cycle inequalities (1)/(2b): for every cycle `C` and every odd `Q ⊆ C`,
`Σ_{e∈Q} x_e − Σ_{e∈C\Q} x_e ≤ |Q| − 1`. LP (2a)–(2c): `max Σ w_e x_e`, these inequalities,
`0 ≤ x_e ≤ 1`.

Dense triangle form (4a)–(4d), used by the paper: on the complete graph `K_n` (non-edges get
weight 0), for every triangle `{t,u,v}`:

```
 x_tu − x_uv − x_vt ≤ 0      −x_tu + x_uv − x_vt ≤ 0
−x_tu − x_uv + x_vt ≤ 0       x_tu + x_uv + x_vt ≤ 2
```

That is `3·C(n,3)` constraints and `C(n,2)` variables: 485,100 × 4,950 for n = 100.

**Why dense = sparse.** Projecting the triangle-inequality ("semimetric") polytope of `K_n`
onto the edge set `E` gives exactly the cycle-relaxation polytope of `G`. This is a known
result from polyhedral MaxCut theory (Barahona & Mahjoub 1986 introduced the cycle inequalities;
see Deza & Laurent, *Geometry of Cuts and Metrics*, for the projection statement; **confirm the
exact reference before citing it in the report**). Because non-edges have weight 0, the two LPs
have the same optimal value.
**[checked]**: equal optimal values on 33 graphs (n = 5–7), including unweighted `K_5, K_6, K_7`
where the relaxation is *not* tight (e.g. `K_5`: LP = 20/3, MaxCut = 6).

A side benefit of the dense form is that it gives an LP value `x*_uv` for **every** vertex
pair, not only for edges, so shrinking can merge non-adjacent vertices.

**Correlation** (14): `b_uv = 1 − 2 x*_uv ∈ [−1, 1]`. `b = +1` means same side, `b = −1` means
opposite sides.

## 4. Shrinking (§4, eqs. 15–17)

`σ = sign(b_uv)` (with `σ = 1` if `b_uv = 0`). Merging `u` into `v` with sign `σ` fixes
`x_u = x_v` (σ = 1) or `x_u = 1 − x_v` (σ = −1) and removes `u`:

- for every `t ∈ N_v(u)`: `w'_vt = w_vt + σ w_ut` (with `w_vt = 0` if `vt ∉ E`) (16);
- edges at `u` are removed, merged parallel edges become one (17); a merged edge with weight
  exactly 0 may be dropped.

**Edge uv and the constant (ambiguity A13, not stated in the paper).** Derivation: for
`t ≠ v`, `[x_u ≠ x_t]` equals `[x_v ≠ x_t]` if σ = 1 and `1 − [x_v ≠ x_t]` if σ = −1. The edge
`uv` itself is cut with value `(1 − σ)/2`. So

```
C_G(x) = C_G'(x|_{V'}) + offset,   offset = 0                       if σ = +1
                                    offset = Σ_{t∈N(u)} w_ut         if σ = −1   (includes w_uv)
```

**[checked]** on 40 random graphs × both signs, error ≤ 2e‑15. The offset does not change which
cut is optimal, but it **must** be added back whenever a cut value or approximation ratio is
computed on a shrunk graph. The safest rule, which we adopt, is to always un-shrink first and
evaluate on the original graph.

**Pair order.** Sort all pairs by `|b_uv|` descending. Skip a pair if `u` and `v` already
belong to the same super-vertex: the merges must form a forest, otherwise fixings can
contradict each other. Stop at the target size. Tie-breaking and which vertex survives are
unspecified (A7).

**Un-shrinking.** The paper says only "track the identifications". We record merges
`(u → v, σ)` and undo them in reverse order: `x_u = x_v` if σ = 1, else `1 − x_v`.

**Random shrinking** = all `b_uv = 0`, so σ = 1 and a random order of pairs.

**LP re-solve.** For the §6.2 experiments the LP is solved once. For the §6.3 comparison with
RQAOA, the cycle relaxation is "recalculated after every shrinking step" on the current
shrunk graph (A14).

## 5. Depth-1 QAOA (§3, §5)

`H_C = Σ_{uv∈E} (w_uv/2)(I − Z_u Z_v)` (13), so `H_C|x⟩ = C(x)|x⟩`. `H_M = Σ_i X_i` (9).
`|γ,β⟩ = e^{−iβH_M} e^{−iγH_C} |+⟩^{⊗n}` (7), `F(γ,β) = ⟨γ,β|H_C|γ,β⟩` (11), **maximised**.
Sampled estimate (12): `⟨C⟩ = (1/N) Σ_i C(x_i)`.

In Qiskit, `e^{−iβX} = RX(2β)`. `e^{−iγ w/2 (I − ZZ)}` equals `RZZ(−γw)` up to a global phase.

### 5.1 Lemma 5.1 (eqs. 18–19), own derivation (task T1.4)

`F = Σ_{uv∈E} f_uv` with `f_uv = (w_uv/2)(1 − ⟨Z_u Z_v⟩)`. Work in the Heisenberg picture.

**Step 1, mixer.** `e^{iβX} Z e^{−iβX} = Z e^{−2iβX} = cos2β·Z + sin2β·Y`. With `c = cos2β`,
`s = sin2β`:
`U_B† Z_u Z_v U_B = c² Z_uZ_v + cs (Z_uY_v + Y_uZ_v) + s² Y_uY_v`.

**Step 2, phase separator.** `U_C = e^{−iγH_C} ∝ Π_e e^{+iγ w_e Z Z /2}`. If a Pauli `P`
anticommutes with `A = Z_aZ_b`, then `e^{−iθA} P e^{iθA} = P e^{2iθA}`. Hence

`U_C† P U_C = P · Π_{e: A_e anticommutes with P} (cos γw_e + i sin γw_e · Z_aZ_b)`.

**Step 3, expectations in `|+⟩`.** `⟨+|P|+⟩ ≠ 0` only for strings of `I` and `X`, and then it
equals 1. Use `YZ = iX`.

- `Z_uZ_v` commutes with `U_C`, and `⟨+|Z_uZ_v|+⟩ = 0`.
- `Z_u Y_v`: `Y_v` anticommutes with `Z_vZ_t` for all `t ∈ N(v)`. To cancel `Z_u` we must
  take the `sin` term exactly for `t = u` and `cos` for every other `t`:
  `Z_u Y_v · i sin(γw_uv) Z_vZ_u = i sin(γw_uv) Y_vZ_v = i·i sin(γw_uv) X_v`. Expectation:
  `−sin(γw_uv) Π_{t∈N_u(v)} cos(γw_vt)`. `Y_uZ_v` gives the same with `u ↔ v`.
- `Y_u Y_v`: the edge `uv` commutes (two anticommutations). From `u`'s factors pick a subset
  `S ⊆ N_v(u)` of `sin` terms, and from `v`'s a subset `T ⊆ N_u(v)`. Every third-party `Z_t`
  must cancel, so `S = T = N ⊆ Λ(u,v)`. `Y_u Z_u^{|N|}` must be `∝ X_u`, so `|N|` is **odd**.
  The coefficient is `(i)^{2|N|} = −1` (odd), times `Y_uZ_u·Y_vZ_v = (iX_u)(iX_v) = −X_uX_v`, so
  the sign is `+`:
  `⟨Y_uY_v⟩ = Σ_{N⊆Λ, |N| odd} Π_{s∈N_v(u)\N} cos γw_us · Π_{t∈N_u(v)\N} cos γw_vt · Π_{r∈N} sin γw_ur sin γw_vr`.

**Result.** With `2cs = sin4β`:

```
f_uv = w_uv [ 1/2 + 1/4 sin4β sin(γ w_uv) ( Π_{s∈N_v(u)} cos γw_us + Π_{t∈N_u(v)} cos γw_vt )
              − 1/2 sin²2β · Σ_{N⊆Λ(u,v), |N| odd} (…as above…) ]
```

This is exactly the paper's (19), **signs included [checked]**: analytic vs. exact statevector
on 30 random weighted graphs (n = 4–8, densities 0.4–1, normal and ±1 weights), 5 random
`(γ,β) ∈ [−π,π]²` each, max error 7e‑15. The sum has `2^{|Λ|−1}` terms. It is cheap on sparse
graphs but exponential in common-neighbourhood size on dense ones: about `2^{97}` terms for
`K_100`. On complete graphs, use the equivalent product form instead:
`Σ_{odd N} Π… = ½[Π_{r∈Λ}(a_r + b_r) − Π_{r∈Λ}(a_r − b_r)]·Π_{rest}`, where
`a_r = cos γw_ur cos γw_vr` and `b_r = sin γw_ur sin γw_vr`, i.e.
`½ P_rest [Π_r cos γ(w_ur − w_vr) − Π_r cos γ(w_ur + w_vr)]` (Ozaeta et al. 2022). Implemented in
`qshrink.qaoa_analytic` and tested against the subset-sum form and statevector (WP4).

Correlation from QAOA (used by RQAOA): `⟨Z_uZ_v⟩ = 1 − 2 f_uv / w_uv`.

### 5.2 Corollary 5.2 (eq. 34)

Assumptions: triangle-free (`Λ = ∅`), `d`-regular, `w_uv ∈ {−a, a}`, `a > 0`. Then
`|N_v(u)| = d − 1`, all cosines equal `cos γa` (cos is even), and `w sin(γw) = a sin(γa)`, so

`f_uv = w_uv/2 + (a/2) sin4β · sin(γa) cos^{d−1}(γa)` (36).

The constant part does not depend on `(γ,β)`. Maximise `sin4β` → `β = π/8`. With `y = γa`,
`d/dy [sin y cos^{d−1} y] = cos^{d−2} y (cos²y − (d−1) sin²y) = 0` → `tan² y = 1/(d−1)`:

**`γ* = (1/a) arctan(1/√(d−1))`, `β* = π/8`**   (34).

For `d = 1` this gives `γ* = π/(2a)`. **[checked]** on ring C8 (d = 2), cube Q3 and Petersen
(d = 3), K₄,₄ and Q4 (d = 4) with random ±0.7 weights: `F(γ*,β*)` ≥ the maximum over a
241 × 121 grid on `[0, π/a] × [0, π/2]`.

### 5.3 Parameter estimate for general graphs (eqs. 37–38)

`γ̄ = (1/ā) arctan(1/√(d̄ − 1))`, `β̄ = π/8`, with `ā = (1/|E|) Σ_{uv∈E} |w_uv|` (38) and
`d̄` = average degree. No formula is given, so we use **`d̄ = 2|E|/|V|`** (A16). If `d̄ ≤ 1`,
use `γ̄ = π/(2ā)`.

### 5.4 Symmetries and grid (A9)

`F` has period π/2 in β (it depends on β only via `sin4β`, `sin²2β`), and
`F(−γ, −β) = F(γ, β)`. In γ it is 2π-periodic only for integer weights (all cut values are
then integers); for real weights it is not periodic at all. The
paper's grid is step 0.1 on `[0, π/2]²`. We use the same grid for reproduction.

## 6. Metrics (eqs. 39–41)

- Relative deviation, ideal (39): `(max F − F(γ̄,β̄)) / (max F − min F)`, max/min over the grid.
  Hardware (40): the same with sampled `⟨C⟩`.
- Approximation ratio (41): `r = (⟨C⟩ − C_min)/(C_max − C_min)`. We take `C_min`, `C_max` = min
  and max cut of the **original** graph (exact, by brute force or IP), and evaluate `⟨C⟩` after
  un-shrinking (A6). `C_min` can be negative for signed weights. For non-negative weights it is
  0 (empty cut).

## 7. RQAOA (Bravyi et al. 2020), as used in §6.3

1. On the current graph, evaluate `M_uv = ⟨Z_uZ_v⟩` for every **edge** from Lemma 5.1 at the
   fixed parameters `(γ̄, β̄)` of §5.3. The paper uses no per-step optimisation.
2. Pick the edge with the largest `|M_uv|`, set `σ = sign(M_uv)`, merge `u` into `v` (§4).
3. Repeat. Correlations are recomputed on the new graph every step.
4. Stop at the target number of vertices and solve the remainder exactly (Fig. 6 reports
   "shrunk problem solved to optimality") (A15).

The LP-shrinking side of this comparison re-solves the cycle relaxation after every step (A14).

## 8. Goemans–Williamson (1995)

SDP: `max ½ Σ_{uv∈E} w_uv (1 − X_uv)` (a cut indicator is `(1 − s_u s_v)/2`) s.t. `X ⪰ 0`, `X_uu = 1`. Factor `X = VᵀV` and round with a
random hyperplane: `x_u = [r·v_u ≥ 0]`, `r ~ N(0, I)`. Guarantee: `E[cut] ≥ 0.878·OPT` for
**non-negative** weights only. The Fig. 6 instances are unweighted, so it applies there. The
number of hyperplanes is not stated (A10). We report the mean over 1000 hyperplanes and also log
the best.

## 9. Reference values to reproduce

**Table 1** (relative deviation, ideal (39) / hardware (40)): a 0.0/0.03, b 0.0/0.02, c 0.07/0.02,
d 0.05/0.09, e 0.08/0.08, f 0.10/0.13; 2x3g2r 0.0/0.0, 2x3g3rc 0.06/0.06, 2x3g4c 0.0/0.0,
2x3g4r 0.0/0.01, 2x3g5c 0.0/0.04, 2x3g5c(second) 0.0/0.05, 2x3g6rc 0.0/0.0; 100reg 0.007,
100trf 0.02, 100rand0.05 0.0, 100rand0.1 0.0, 100rand0.15 0.007, 100rand0.2 0.01.

**Table 2** (`r_k`, k = number of shrunk vertices, hardware):

| Instance | n | m | w | r₀ | r₁ | r_⌊n/2⌋ | r_{n−6} | r_{n−4} | r_{n−2} |
|---|---|---|---|---|---|---|---|---|---|
| 2x3b | 6 | 7 | ±1 | 53 | 66 | 98 | 53 | 90 | 100 |
| k6b | 6 | 15 | ±1 | 47 | 68 | 86 | 47 | 73 | 94 |
| k6n | 6 | 15 | N | 44 | 38 | 79 | 44 | 56 | 94 |
| 3x3b | 9 | 12 | ±1 | 57 | 71 | 90 | 83 | 90 | 96 |
| k10b | 10 | 45 | ±1 | 69 | 71 | 82 | 76 | 74 | 88 |
| k10n | 10 | 45 | N | 51 | 55 | 79 | 73 | 74 | 98 |
| 4x4b | 16 | 24 | ±1 | – | – | 73 | 80 | 86 | 98 |
| t2g10_5555 | 100 | 200 | N | – | – | – | 96 | 98 | 99 |
| ising2.5-100_5555 | 100 | 4950 | N, decaying | – | – | – | 98 | 99 | 99 |

For n = 6, `r_{n−6} = r₀`, and the table agrees (53 = 53, 47 = 47, 44 = 44), which confirms that
the subscript counts **shrunk** vertices. This resolves A3.

## 10. Ambiguity log (resolutions)

A1–A11 are from `WORK_PLAN.md` §6. A12–A20 were found during WP1, A21–A22 during WP2/WP3.

| ID | Issue | Resolution |
|---|---|---|
| A1 | Fig. 3 instance weights only shown graphically. The text names a = ring, b = star, c = K4, and "ring with chord" as a fourth topology. d–f are not described. | Transcribe from the figure. Match by Table 1's property columns (d: irregular, not triangle-free, ±a, so ring + chord; e: regular, not triangle-free, normal weights, so K4; f: irregular, not triangle-free, normal, so ring + chord). Confirm against Table 1. |
| A2 | `2x3g5c` appears twice with different properties. | Generate both c and r variants for n = 5 and match them by the property columns. |
| A3 | Meaning of `r_k`. | **Resolved:** k = number of shrunk vertices. Checked by r₀ = r_{n−6} for n = 6 (§9). |
| A4 | Number of random-shrinking repetitions not stated. | ≥ 20 seeds, report mean ± std. |
| A5 | 1024 vs 10,000 shots. | 1024 for Table 1 / Fig. 4 (§6.1). 10,000 for shrinking (§6.2), both simulated and hardware. |
| A6 | How `C_min` is computed. | Exact min and max cut of the original graph (§6). |
| A7 | Which vertex survives a merge; ties. | Keep the lower index, delete the higher one. Break ties by lexicographic `(u,v)`. Test sensitivity. |
| A8 | Hardware setup not described. | Best-qubit layout, optimisation level 3, no error mitigation by default. Log everything. |
| A9 | γ grid is not a full period. | Use the paper's grid `[0, π/2]²`, step 0.1. Optionally also a wider grid (§5.4). |
| A10 | GW hyperplanes not stated. | 1000 hyperplanes, report the mean and log the best. |
| A11 | 100trf / 100reg / ER seeds not published. | Fixed seeds, compare statistically. |
| A12 | §3 QUBO→MaxCut gives `Q = −W/2 + C`, so max-QUBO = **min**-cut. | Verified numerically. If a QUBO is input, run MaxCut on `−w`. Not needed for the paper's experiments. |
| A13 | Handling of edge `uv` and the constant term when σ = −1. | Drop `uv`. Offset = `Σ_{t∈N(u)} w_ut` for σ = −1, 0 for σ = +1 (verified). Always evaluate cuts after un-shrinking. |
| A14 | Is the LP re-solved after each merge? | §6.2: no (solve once, shrink in order of `|b|`). §6.3 / Fig. 6: yes, after every step. |
| A15 | RQAOA stopping rule and final solve. | Shrink to the target size, solve the rest exactly (IP or brute force). |
| A16 | Definition of `d̄`. | `d̄ = 2|E|/|V|`. If `d̄ ≤ 1`, `γ̄ = π/(2ā)`. |
| A17 | Lemma 5.1's odd-subset sum is exponential on dense graphs. | Use the equivalent product form (§5.1) for evaluation. Test both forms against each other and against statevector. |
| A18 | Text says max deviation on 100-vertex instances is 1 %, but Table 1 shows 0.02 for 100trf. | Compare against the table values and note the inconsistency in the report. |
| A19 | `ising2.5-100_5555` weights: "decaying exponentially" (text) vs. "proportional to distance" (caption). | Irrelevant for us: download the exact instance from the Biq Mac library (ref. [76]) instead of generating it. |
| A20 | Hardware shot count for Table 2 not explicit. | 10,000 (the §6.2 runtime is quoted for 10,000 executions). Budget accordingly. |
| A21 | Table 1's property marks for the shrunk 2×3 grids cannot all hold: `2x3g6rc` (the unshrunk 2×3 grid) is marked *not* triangle-free, and no ±1 weighting of the grid gives the marked `2x3g5c` properties under LP shrinking (searched all 128 weightings, 30 tie-break seeds each). Marks re-checked against the arXiv HTML. | Keep our derived set (`data/instances/table1_2x3g/`) and report its own properties next to the paper's in WP5. |
| A22 | Which pairs random shrinking may merge: any vertex pair or only edges? | Any pair (consistent with the dense LP, which also merges non-edges). RQAOA (§6.3) merges edges only. |

## 11. Equation-number map

| `WORK_PLAN.md` says | Paper's actual number |
|---|---|
| (1a)–(1c) cycle relaxation | (2a)–(2d); single inequality (1) |
| (2a)–(2d) dense triangle form | (4a)–(4d) |
| (10)–(11) Lemma 5.1 | (18)–(19) |
| (14) Corollary 5.2 | (34) |
| (16) parameter estimate | (37), with ā in (38) |
| (17) approximation ratio | (41) |
