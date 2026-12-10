# Work Plan: Reproducing "Enhancing Quantum Algorithms for QUBO via Integer Programming"

**Paper:** F. Wagner, J. Nüßlein, F. Liers, arXiv:2302.05493v3 (2024)
**Repository:** https://github.com/SunoySanyal/QuantumProject
**Plan version:** 1.0, created 2026-11-27
**Planned duration:** 14 weeks (W1 = week of 2026-11-30). Change the calendar dates in §5 to match the actual deadline.

---

## 1. Objectives

### 1.1 Overall goal
Re-implement the hybrid **LP-shrinking + depth-1 QAOA** heuristic for weighted MaxCut from
scratch, and reproduce the paper's numerical and hardware results within stated tolerances.

### 1.2 Claims to verify
Each claim is tied to a paper artefact and to the work package that tests it.

| ID | Claim (paper section) | Evidence in paper | Tested in |
|---|---|---|---|
| C1 | Lemma 5.1: the closed-form depth-1 QAOA expectation for **weighted** MaxCut, eq. (10)–(11), is exact. | Proof, §5 | WP4 |
| C2 | Corollary 5.2: for triangle-free, d-regular graphs with weights in {−a, a}, `γ* = (1/a)·arctan(1/√(d−1))`, `β* = π/8` maximise F. | Proof, §5 | WP4 |
| C3 | The estimate (16) `γ̄ = (1/ā)·arctan(1/√(d̄−1))`, `β̄ = π/8` stays close to the grid-search optimum on arbitrary instances. Relative deviation ≤ 10 % ideal, ≤ 13 % hardware, ≤ 2 % on 100-vertex graphs. | Table 1, Fig. 4, App. A.1 | WP5 |
| C4 | Shrinking with cycle-relaxation correlations keeps optimality on all tested small instances (solid blue lines reach 1.0). | Fig. 5, App. A.2 | WP6 |
| C5 | Shrinking raises the QAOA approximation ratio on hardware. Random shrinking peaks at about 2 shrunk vertices on hardware. QAOA beats coin flipping once ≥ 1 vertex is shrunk. | Table 2, Fig. 5 | WP6 |
| C6 | 100-vertex instances (t2g10_5555, ising2.5-100_5555) reach r ≥ 96 % after shrinking to a few vertices. | Table 2 | WP6 |
| C7 | LP-shrinking beats depth-1 RQAOA on sparse Erdős–Rényi graphs (d ≤ 0.1) for every number of shrunk vertices, and up to ~50 shrunk vertices at d = 0.2. Both mostly beat Goemans–Williamson. | Fig. 6 | WP7 |

### 1.3 Success criteria
- **Must:** C1 and C2 confirmed to numerical precision. C3, C4 and C7 reproduced in ideal / noise-free
  simulation with the same qualitative trends and numbers within about ±0.03 absolute (Table 1) or
  ±2 percentage points (Fig. 6).
- **Should:** C5 and C6 reproduced qualitatively on a **noisy simulator** (fake IBM backend noise model).
- **Could:** C5 reproduced on **current IBM Quantum hardware**. Absolute numbers will differ because
  `ibmq_ehningen` has been retired. This is documented as a known deviation.
- **Could (extensions):** p > 1 QAOA, warm-start QAOA, or other correlation sources (see WP9).

---

## 2. Scope and assumptions

- **Language/tooling:** Python, `networkx`, `qiskit` (≥ 1.x primitives V2), `qiskit-aer`, and
  `gurobipy` as in the paper. `highspy` is the open-source LP/IP fallback and `cvxpy` handles the
  GW SDP.
- **Hardware:** the paper used `ibmq_ehningen` (27 qubits, ≤ 10 used). We use whatever IBM Quantum
  access is available (open plan ≈ 10 QPU-min/month, or a university allocation). Otherwise noisy
  simulation with `qiskit_ibm_runtime.fake_provider` backends.
- **Instances:** all are rebuilt (generated with fixed seeds, or downloaded from the Biq Mac library).
  The paper does not publish the random instances, so exact numbers for random ensembles are
  compared **statistically**, not instance-by-instance.
- **Out of scope:** building a full branch-and-cut solver. The paper only motivates integration
  into one.

---

## 3. Work packages

Each WP lists its **objective**, **tasks**, **deliverables** (D-numbers), **acceptance criteria**,
**dependencies** and **estimated effort** (person-days, PD).

---

### WP0: Project setup and infrastructure
**Objective:** a reproducible development environment and a clean repository skeleton.
**Effort:** 2 PD · **Weeks:** W1 · **Depends on:** nothing

| Task | Description |
|---|---|
| T0.1 | Repo skeleton: README, Apache-2.0 LICENSE, `.gitignore`, directory layout. *(done)* |
| T0.2 | Virtual environment (Python 3.11/3.12), `requirements.txt`. Later pin exact versions in `requirements-lock.txt` (`pip freeze`). |
| T0.3 | Install the Gurobi academic licence and check `gurobipy` solves a toy LP. Check `highspy` too. |
| T0.4 | Create an IBM Quantum account, save the token locally (never committed), list available backends and the monthly QPU budget. |
| T0.5 | Make `src/qshrink` installable (`pyproject.toml`, `pip install -e .`). Set up `pytest` and `ruff`. Optional: GitHub Actions CI running unit tests on simulators only. |
| T0.6 | Conventions: result-file format (JSON/CSV with metadata: git hash, seed, backend, shots, timestamp), figure style, naming scheme `scripts/exp_<table|fig>_<id>.py`. |

**Deliverables:** D0.1 working environment + `pyproject.toml`. D0.2 `docs/CONVENTIONS.md`.
**Acceptance:** `pytest` runs green on an empty suite; Gurobi and Aer smoke tests pass.

---

### WP1: Theory and paper study
**Objective:** understand every formula and algorithmic choice well enough to implement it, and
list all ambiguities before coding.
**Effort:** 4 PD · **Weeks:** W1–W2 · **Depends on:** nothing

| Task | Description |
|---|---|
| T1.1 | Study MaxCut ↔ QUBO equivalence (§3). Check the transformation constants (`C`, `Q = −W/2 + C`) by hand on a 3-variable example. |
| T1.2 | Study the cycle relaxation (1a)–(1c) and its dense triangle form (2a)–(2d). Understand why the dense K_n relaxation equals the sparse one (§6.2). |
| T1.3 | Study QAOA basics (Farhi et al. [9]) and the fermionic-view derivation for unweighted MaxCut (Wang et al. [56], Hadfield [64]). |
| T1.4 | Re-derive Lemma 5.1 (eq. 11) and Corollary 5.2 (eq. 14) independently. In particular, check the conventions: `H_C = Σ w_uv/2 (I − Z_u Z_v)`, the signs of `γ` and `β`, and the sum over odd subsets of common neighbours. |
| T1.5 | Study RQAOA (Bravyi et al. [53]) and Goemans–Williamson [32] at implementation level. |
| T1.6 | Write `docs/THEORY_NOTES.md`: all equations used, notation, and the **ambiguity log** (§6). |

**Deliverables:** D1.1 `docs/THEORY_NOTES.md` with a hand derivation of eq. (11) and (14).
**Acceptance:** each formula used in WP3/WP4 has a written derivation or reference; every ambiguity
has a chosen resolution.

---

### WP2: Instances and data
**Objective:** every benchmark instance in a single, versioned format.
**Effort:** 4 PD · **Weeks:** W2–W3 · **Depends on:** WP0

| Task | Description |
|---|---|
| T2.1 | Choose an instance format: weighted edge list (JSON or `.txt` like Biq Mac's `n m / u v w`) plus metadata (name, source, seed, optimum if known). Write a loader/saver in `qshrink.instances`. |
| T2.2 | **Set 1 (Fig. 3, a–f):** 4-vertex ring, star, K4 and ring-with-chord with ±1 or Gaussian weights. Transcribe the exact weights from Fig. 3 of the PDF (read off the figure; partially legible values include 0.03, 0.23, −1.48, −0.75, 0.04, 0.72, −0.04, −2.28, 0.28, 0.71, −1.28). |
| T2.3 | **Set 2 (2x3g\*):** generate a 2×3 grid with ±1 weights (`2x3b`) and derive the shrunk instances `2x3g2r … 2x3g6rc` (needs WP3 shrinking). Check their properties (regular / triangle-free / binary weights) against Table 1. |
| T2.4 | **Set 3 (scalability):** `100reg` (10-regular, n=100, N(0,1) weights), `100trf` (100-ring + 20 chords keeping it triangle-free, N(0,1)), `100rand{0.05,0.1,0.15,0.2}` (20 unweighted Erdős–Rényi G(100, p) graphs each). Fixed seeds. |
| T2.5 | **Table 2 small instances:** `2x3b`, `k6b`, `k6n`, `3x3b`, `k10b`, `k10n`, `4x4b` (±1 = uniform on {−1, 1}, N = standard normal). |
| T2.6 | **Biq Mac instances:** download `t2g10_5555` (10×10 torus, Gaussian) and `ising2.5-100_5555` (K100, distance-decaying weights) from https://biqmac.aau.at/biqmaclib.html into `data/raw/`. Convert them and record the known optimum values. |
| T2.7 | Compute and store the exact **Cmax and Cmin** (max and min cut) for every instance (brute force for n ≤ 20, Gurobi IP otherwise). Both are needed for the approximation ratio (17). |

**Deliverables:** D2.1 `data/instances/` populated. D2.2 `scripts/make_instances.py` (regenerates everything from seeds). D2.3 table of instance statistics in `reports/`.
**Acceptance:** our Biq Mac optima match the published values; Cmax/Cmin are cross-checked by brute force on all n ≤ 16 instances.

---

### WP3: Classical core
**Objective:** correct, tested implementations of every classical part of the algorithm and the baselines.
**Effort:** 8 PD · **Weeks:** W3–W5 · **Depends on:** WP1, WP2 (T2.1)

Planned modules in `src/qshrink/`:

| Task | Module | Description |
|---|---|---|
| T3.1 | `transforms.py` | QUBO ↔ MaxCut transformation (§3) and the MaxCut → QUBO form (4a). Unit test: brute-force equivalence on random QUBOs, n ≤ 8. |
| T3.2 | `exact.py` | Exact MaxCut / MinCut: brute force (n ≤ 20, vectorised) and Gurobi model (binary QP or edge-variable IP). HiGHS fallback. |
| T3.3 | `relaxation.py` | **Dense cycle relaxation** on K_n (zero weights for missing edges) with triangle inequalities (2a)–(2d), using a **separation loop**: solve, enumerate triangles, add violated ones, repeat until none are violated (tolerance 1e‑6). Return x\* and the LP bound. Unit tests: integral on K5-minor-free graphs (e.g. planar grids); LP bound ≥ Cmax on all instances. |
| T3.4 | `correlations.py` | `b_uv = 1 − 2 x_uv` (eq. 9) over all vertex pairs; "zero correlations" for random shrinking. |
| T3.5 | `shrinking.py` | Single-pair shrink (Fig. 2): `ε = sign(b_uv)` (ε = 1 if b = 0), merge u into v, reweight `w'_vt = w_vt + ε·w_ut`. Iterate in descending order of \|b_uv\| and skip pairs already in the same super-vertex (union-find forest). Keep a mapping for un-shrinking. Option to **recompute the LP after every shrink** (needed for WP7). |
| T3.6 | `shrinking.py` | Un-shrink: map a cut of the shrunk graph back to the original. Property test: the cut value is preserved under shrink → solve → unshrink. |
| T3.7 | `baselines.py` | Coin-flip heuristic. **Goemans–Williamson**: SDP via `cvxpy` (SCS/Clarabel), Cholesky factorisation, random hyperplane rounding (≥ 1000 hyperplanes, report the mean). |
| T3.8 | `metrics.py` | Approximation ratio (17) `r = (⟨C⟩ − Cmin)/(Cmax − Cmin)`. Relative deviation used in Table 1. |
| T3.9 | tests | `tests/test_*.py` for all of the above. |

**Deliverables:** D3.1 classical modules with tests. D3.2 short validation notebook `notebooks/01_classical_validation.ipynb`.
**Acceptance:** all tests pass. LP bound ≥ optimum everywhere. Shrinking with **IP-optimal** correlations followed by exact solving always returns the optimum (sanity check of the framework). LP on the 100-vertex Biq Mac instances solves in about a minute or less.

---

### WP4: Quantum core
**Objective:** depth-1 QAOA for weighted MaxCut in three forms (analytic, statevector, sampled/hardware), all agreeing with each other.
**Effort:** 9 PD · **Weeks:** W4–W7 · **Depends on:** WP1, WP3 (T3.1)

| Task | Module | Description |
|---|---|---|
| T4.1 | `qaoa_analytic.py` | Implement **Lemma 5.1**, eq. (10)–(11): per-edge expectation `f_uv(γ, β)` with the sum over odd subsets of common neighbours. Also implement the alternative formula of Ozaeta et al. [57] / Bravyi et al. [53] as a cross-check. Vectorise over parameter grids. |
| T4.2 | `qaoa_statevector.py` | Exact statevector simulation (numpy or Aer) of `|γ, β⟩` for n ≤ ~20. **Verify T4.1 against it** to 1e‑10 on random weighted graphs, dense and sparse (claim C1). |
| T4.3 | `qaoa_params.py` | Parameter estimate (16) (ā = mean \|w\|, d̄ = average degree; handle d̄ ≤ 1). Grid search on [0, π/2]² with step 0.1. Numerically check Corollary 5.2 on random triangle-free regular ±a graphs (claim C2). |
| T4.4 | `qaoa_circuit.py` | Qiskit circuit: H layer, `RZZ(γ·w_uv)` per edge (angle convention checked against `H_C`, eq. 8), `RX(2β)` mixer, measurement. Batched parameter sweeps via `SamplerV2`. Check that sampled ⟨C⟩ on Aer matches T4.1 within shot noise. |
| T4.5 | `backends.py` | Backend abstraction: ideal Aer, **noisy Aer from fake IBM backends** (e.g. `FakeSherbrooke`, `FakeTorino`), real IBM via `qiskit-ibm-runtime`. Transpilation with layout selection (pick the ≤ 10 best-connected / lowest-error qubits), optimisation level 3, optional dynamical decoupling. Log job IDs and calibration data. |
| T4.6 | `rqaoa.py` | **Depth-1 RQAOA** with correlations `⟨Z_u Z_v⟩` from the analytic formula at the estimated parameters (16), recomputed after every elimination (WP7). |
| T4.7 | `pipeline.py` | End-to-end solver: `LP → correlations → shrink to k vertices → solve (IP / QAOA-ideal / QAOA-noisy / QAOA-HW / coin) → unshrink → evaluate`. |
| T4.8 | tests | Analytic vs. statevector vs. sampled agreement, circuit angle conventions, RQAOA on tiny graphs vs. brute force. |

**Deliverables:** D4.1 quantum modules with tests. D4.2 `notebooks/02_qaoa_validation.ipynb` showing C1/C2 verification plots.
**Acceptance:** analytic formula matches statevector to machine precision on ≥ 50 random weighted graphs. Corollary 5.2 maximiser confirmed numerically. One end-to-end pipeline run on `2x3b` works on all solver backends.

---

### WP5: Experiment E1, QAOA parameter estimate (Table 1, Fig. 4, App. A.1)
**Objective:** reproduce Table 1 and the parameter landscapes.
**Effort:** 5 PD · **Weeks:** W7–W8 · **Depends on:** WP2, WP4

| Task | Description |
|---|---|
| T5.1 | For every Table 1 instance: evaluate F(γ, β) on the 0.1-step grid over [0, π/2]² with eq. (11). Compute the relative deviation `(max F − F(γ̄, β̄)) / (max F − min F)`. |
| T5.2 | Same with sampled ⟨C⟩ (N = 1024 shots) on the **noisy simulator** for all instances with n ≤ 10. |
| T5.3 | (If QPU budget allows) Run T5.2 on **real IBM hardware**. Budget estimate: 13 instances × 256 grid points × 1024 shots. Prioritise instances a, b, c (Fig. 4), then the 2x3g set. Batch all circuits per instance into one Sampler job. |
| T5.4 | 100-vertex set: analytic only (as in the paper). For `100rand*`, report mean ± std over 20 graphs. |
| T5.5 | Plot Fig. 4 / A.1 equivalents (heatmaps of F and ⟨C⟩, with the estimate marked by a red cross). |
| T5.6 | Write the reproduced Table 1 next to the paper's values and discuss the differences. |

**Deliverables:** D5.1 `scripts/exp_table1.py`, `scripts/exp_fig4.py`. D5.2 `data/results/table1/*.csv`. D5.3 `figures/fig4_*.pdf`. D5.4 section in the interim report.
**Acceptance:** ideal-simulation deviations agree with the paper within ±0.03 for a–f and the 2x3g set, and ≤ 0.02 for the 100-vertex set. The trend "more violated assumptions → larger deviation" is reproduced.

---

### WP6: Experiment E2, shrinking + QAOA (Table 2, Fig. 5, App. A.2)
**Objective:** reproduce the shrinking study.
**Effort:** 7 PD · **Weeks:** W8–W10 · **Depends on:** WP3, WP4, WP5 (backend workflow proven)

| Task | Description |
|---|---|
| T6.1 | For `2x3b`, `k6b`, `k6n`, `3x3b`: sweep the number of shrunk vertices k = 0 … n−2. Use 2 correlation sources (odd-cycle LP, random/zero) × 4 sub-solvers (IP, QAOA ideal, QAOA noisy/HW, coin) → Fig. 5 / A.2. For random shrinking, average over several random orderings and seeds (the paper does not say how many; we use ≥ 20 and report the spread). |
| T6.2 | QAOA runs: 10,000 shots per configuration with the parameters from (16). Approximation ratio (17) uses the mean cut value of the **unshrunk** samples. |
| T6.3 | Table 2: for all 9 instances report r_k for k ∈ {0, 1, ⌊\|V\|/2⌋, \|V\|−6, \|V\|−4, \|V\|−2} (k = **number of shrunk vertices**), on noisy simulation and, if budget allows, hardware. Mark entries where the shrunk problem has > 10 vertices as "–", as in the paper. |
| T6.4 | Large instances `t2g10_5555`, `ising2.5-100_5555`: time the LP (target < 60 s) and the quantum part. Record wall-clock times as in §6.2. |
| T6.5 | Check claim C4 (LP shrinking + IP stays optimal) and claim C5 (shape of the random-shrinking curve on noisy hardware; QAOA vs. coin). |
| T6.6 | Plot Fig. 5 and A.2 equivalents. Build the reproduced Table 2. |

**Deliverables:** D6.1 `scripts/exp_table2.py`, `scripts/exp_fig5.py`. D6.2 result CSVs. D6.3 figures. D6.4 report section.
**Acceptance:** C4 holds on every small instance. Ideal-simulation curves increase monotonically under LP shrinking. Noisy/hardware curves show the reported qualitative behaviour. r on the 100-vertex instances ≥ 0.95 after shrinking to ≤ 6 vertices.

---

### WP7: Experiment E3, LP-shrinking vs. RQAOA vs. GW (Fig. 6)
**Objective:** reproduce the comparison of correlation sources.
**Effort:** 6 PD · **Weeks:** W10–W12 · **Depends on:** WP3, WP4 (T4.6)

| Task | Description |
|---|---|
| T7.1 | For each of the 80 ER graphs (4 densities × 20): **LP shrinking with re-solving after every step**, for k = 10, 20, …, 90 shrunk vertices. Solve the shrunk problem exactly (Gurobi) and compute r. |
| T7.2 | Same with **depth-1 RQAOA** (analytic correlations at parameters (16), recomputed after every step). |
| T7.3 | **GW** mean approximation ratio per ensemble (horizontal line). |
| T7.4 | Compute cost: re-solving the LP up to 90 times per graph at ~60 s each is ~1.5 h per graph and ~120 h in total. Mitigations: warm-start the LP from the previous solution and constraint pool, run in parallel, use the sparse odd-cycle separation instead of all triangles, or a coarser k grid first. Benchmark and pick before the full run. |
| T7.5 | Plot the Fig. 6 equivalent (mean r vs. k, colour = density, marker = method). Check the crossover points (d = 0.15: RQAOA wins only for k > 70; d = 0.2: LP wins up to k ≈ 50; GW beats LP at d = 0.2 for k > 60). |
| T7.6 | *(Optional, added 2026-12-10)* **SDP bounds on C_max.** Solve the GW SDP `max ½ Σ w_uv (1 − X_uv)`, `X ⪰ 0`, `diag X = 1` (already in `qshrink.baselines.goemans_williamson`). Its value `S` is an upper bound, `C_max ≤ S`. The GW guarantee `E[GW cut] ≥ α·S` with `α = 0.87856` gives a lower bound `C_max ≥ α·S`. **Valid only for non-negative weights**, so it applies to the unweighted ER graphs of Fig. 6, not to the signed instances of Table 2. Uses: (a) a certified bracket on r when C_max is unknown, `value/S ≤ r ≤ value/C_lb`, with `C_lb = max(α·S, best cut found)`; (b) a sanity check on the exact Gurobi values (`α·S ≤ C_max ≤ min(S, LP bound)`); (c) a second bound to report next to the cycle-relaxation bound. See the note below. |

**Note on T7.6 (expected value, not yet measured):** the guarantee `α·S` is a worst-case
bound, so on typical graphs it lies well below C_max, and the best GW cut actually found is the
tighter lower bound. The bracket on r is therefore only as narrow as the gap between S and C_max.
Measure this gap on the G(100, 0.05) graphs, whose C_max is proven, before relying on it. If it is
wider than the ±2 pp acceptance target, T7.6 is a cross-check and cannot replace exact C_max
values. Method *rankings* (LP shrinking vs. RQAOA vs. GW) do not depend on C_max, because every
method on a graph is divided by the same C_max.

**Deliverables:** D7.1 `scripts/exp_fig6.py` (resumable, checkpointed). D7.2 results. D7.3 figure. D7.4 report section.
**Acceptance:** at d = 0.05, LP shrinking ≥ 99.7 % and RQAOA ≤ ~96.5 % at large k. Crossover points within ±10 shrunk vertices of the paper's.

---

### WP8: Analysis, documentation and final report
**Objective:** a final reproduction report and a clean, reusable code base.
**Effort:** 6 PD · **Weeks:** W6 (interim), W12–W14 (final) · **Depends on:** WP5–WP7

| Task | Description |
|---|---|
| T8.1 | **Interim report** (W6, `reports/interim/`): setup, verified theory (C1, C2), first E1 results, risk update. |
| T8.2 | Side-by-side comparison of every reproduced table and figure with the paper. Classify each claim as *reproduced / partially reproduced / not reproduced*, with reasons. |
| T8.3 | Discuss deviations: hardware differences (ehningen vs. current devices), unpublished random instances, ambiguities from §6, solver versions. |
| T8.4 | **Final report** (`reports/final/`, LaTeX or Markdown → PDF) and **presentation** slides. |
| T8.5 | Code clean-up: docstrings, README usage section, a `make all`-style script that regenerates every figure from stored results, a pinned environment. Tag release `v1.0`. |

**Deliverables:** D8.1 interim report. D8.2 final report. D8.3 slides. D8.4 tagged release.
**Acceptance:** a fresh clone + `pip install` + `python scripts/reproduce_all.py --from-results` regenerates every figure.

---

### WP9 (optional): Extensions
Only if WP5–WP7 finish early. Ideas from the paper's outlook (§7):
- p = 2, 3 QAOA with optimised parameters on the shrunk instances. Does shrinking still help?
- Warm-start QAOA (Egger et al.) on the shrunk problem.
- Hardware-aware shrinking: steer shrinking towards sparse or non-bipartite reduced graphs.
- Other correlation sources: SDP (GW) correlations, or IP-provable fixings.
- Larger, denser instances where the LP is weaker.

---

## 4. Dependencies (critical path)

```
WP0 ─┬─> WP2 ─────────────┬─> WP5 ──> WP6 ──┐
     │                    │                 ├─> WP8
WP1 ─┴─> WP3 ──> WP4 ─────┴─────────> WP7 ──┘
```

The **critical path** is WP1 → WP3 → WP4 → WP5 → WP6 → WP8. WP7 is mostly compute-bound and can
run in the background from W10, but its LP cost (T7.4) must be checked by W9.

---

## 5. Timeline (14 weeks)

The calendar assumes a two-week winter break (W4–W5 at half capacity). Shift as needed.

| Week | Dates (Mon) | WP0 | WP1 | WP2 | WP3 | WP4 | WP5 | WP6 | WP7 | WP8 | Milestone |
|---|---|---|---|---|---|---|---|---|---|---|---|
| W1 | 2026-11-30 | ██ | ██ | | | | | | | | |
| W2 | 2026-12-07 | | ██ | ██ | | | | | | | **M1** Setup & theory done |
| W3 | 2026-12-14 | | | ██ | ██ | | | | | | |
| W4 | 2026-12-21 | | | | ▒▒ | ▒▒ | | | | | (break) |
| W5 | 2026-12-28 | | | | ▒▒ | ▒▒ | | | | | (break) |
| W6 | 2027-01-04 | | | | ██ | ██ | | | | ██ | **M2** Classical core + C1/C2 verified; interim report |
| W7 | 2027-01-11 | | | | | ██ | ██ | | | | |
| W8 | 2027-01-18 | | | | | | ██ | ██ | | | **M3** Table 1 / Fig. 4 reproduced |
| W9 | 2027-01-25 | | | | | | | ██ | ▒▒ | | LP cost benchmark for WP7 |
| W10 | 2027-02-01 | | | | | | | ██ | ██ | | **M4** Table 2 / Fig. 5 reproduced |
| W11 | 2027-02-08 | | | | | | | | ██ | | |
| W12 | 2027-02-15 | | | | | | | | ██ | ██ | **M5** Fig. 6 reproduced |
| W13 | 2027-02-22 | | | | | | | | | ██ | Draft final report |
| W14 | 2027-03-01 | | | | | | | | | ██ | **M6** Final report, slides, release v1.0 |

██ = main activity, ▒▒ = reduced / background activity.

### Milestones

| ID | Week | Milestone | Verified by |
|---|---|---|---|
| M1 | W2 | Environment ready, theory notes + ambiguity log written | D0.1, D1.1 |
| M2 | W6 | Classical + quantum core tested; C1 and C2 confirmed; interim report | D3.1, D4.1, D8.1 |
| M3 | W8 | Table 1 / Fig. 4 reproduced (ideal + noisy; hardware if possible) | D5.x |
| M4 | W10 | Table 2 / Fig. 5 reproduced | D6.x |
| M5 | W12 | Fig. 6 reproduced | D7.x |
| M6 | W14 | Final report, presentation, tagged release | D8.2–D8.4 |

---

## 6. Ambiguity log (to resolve in WP1)

> **Status (WP1 done):** the up-to-date log, with A12–A20 added and A3/A5 resolved, is in
> [THEORY_NOTES.md §10](THEORY_NOTES.md#10-ambiguity-log-resolutions). That file also maps this
> plan's equation numbers to the paper's actual numbering (§11).

Known gaps or inconsistencies in the paper, each with a proposed resolution:

| # | Issue | Proposed resolution |
|---|---|---|
| A1 | The exact weights of the Fig. 3 instances are only given graphically. | Transcribe them from the figure, and confirm by checking our Table 1 column against the paper. |
| A2 | Table 1 lists `2x3g5c` twice with different properties. Probably one of them is `2x3g5r`. | Generate both the c- and r-variant for n = 5 and match them by the property columns. |
| A3 | Table 2 headers use `r_k` with k = number of **shrunk** vertices, but the text says "shrinking to four vertices, r4". | Follow the caption definition (k = shrunk vertices) and note the inconsistency. |
| A4 | Number of random orderings / seeds for "random shrinking" is not stated. | Use ≥ 20 repetitions and report mean ± std. |
| A5 | "QAOA executed 10,000 times" (§6.2) vs. N = 1024 shots (§6.1). | 1024 shots for E1 and 10,000 shots for E2, as in the text. |
| A6 | Cmin for weighted graphs (needed in eq. 17) can be negative; how it was computed is not stated. | Exact min-cut via IP or brute force on the original instance. |
| A7 | Which vertex of a pair is deleted (u) vs. kept (v), and how ties in \|b_uv\| are broken. | Delete the higher-index vertex; break ties by (u, v) order. Test sensitivity. |
| A8 | The real-hardware setup (qubit selection, error mitigation, transpiler settings) is not described. | Best-qubit layout, optimisation level 3, no error mitigation (as the default). Document everything. |
| A9 | The γ grid [0, π/2] is not a full period for non-integer weights. | Use the paper's grid for reproduction. Optionally also report a wider grid. |
| A10 | Number of GW hyperplanes / repetitions is not stated. | 1000 hyperplanes per instance, mean value reported. |
| A11 | The `100trf` and `100reg` graphs and the ER seeds are not published. | Generate with fixed seeds and compare statistically. |

---

## 7. Risks and mitigations

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| R1 `ibmq_ehningen` is retired; current devices have different noise | Certain | Medium | Treat hardware results as qualitative. Use fake-backend noise models as the main "noisy" reference. |
| R2 Not enough IBM QPU time (open plan ≈ 10 min/month) | High | Medium | Prioritise (Fig. 4 a–c, then Fig. 5). Batch circuits. Ask the supervisor about a university allocation. Fall back to noisy simulation. |
| R3 No Gurobi licence (or licence expires) | Low | High | Abstract the solver interface and keep HiGHS working from the start. |
| R4 Sign or angle convention errors in eq. (11) or the circuits | Medium | High | Triple cross-check (analytic vs. statevector vs. sampled) in WP4 before any experiment. |
| R5 LP re-solve cost in WP7 too high | Medium | Medium | Warm starts, constraint pools, parallel runs, coarser k grid (T7.4). Start the benchmark in W9. |
| R6 Paper ambiguities lead to different numbers | Medium | Low–Medium | Ambiguity log (§6), sensitivity analysis, clear documentation. |
| R7 Package API changes (Qiskit 1.x → 2.x) | Medium | Low | Pin versions in a lock file and keep backend code in one module. |
| R8 Scope creep (extensions) | Medium | Medium | WP9 starts only after M5. |

---

## 8. Effort summary

| WP | Title | Effort (PD) |
|---|---|---|
| WP0 | Setup & infrastructure | 2 |
| WP1 | Theory & paper study | 4 |
| WP2 | Instances & data | 4 |
| WP3 | Classical core | 8 |
| WP4 | Quantum core | 9 |
| WP5 | E1: Table 1 / Fig. 4 | 5 |
| WP6 | E2: Table 2 / Fig. 5 | 7 |
| WP7 | E3: Fig. 6 | 6 |
| WP8 | Analysis & reporting | 6 |
| | **Total (excluding WP9)** | **51 PD** |

About 51 person-days over 14 weeks, roughly 3.5–4 days/week for one person.

---

## 9. Deliverables checklist

- [x] D0.0 Repository skeleton (README, LICENSE, .gitignore, folders)
- [ ] D0.1 Environment + `pyproject.toml` · D0.2 `docs/CONVENTIONS.md`
- [ ] D1.1 `docs/THEORY_NOTES.md` (+ ambiguity resolutions)
- [ ] D2.1–D2.3 Instances, generator script, instance statistics
- [ ] D3.1–D3.2 Classical modules + validation notebook
- [ ] D4.1–D4.2 Quantum modules + validation notebook
- [ ] D5.1–D5.4 Table 1 / Fig. 4 reproduction
- [ ] D6.1–D6.4 Table 2 / Fig. 5 reproduction
- [ ] D7.1–D7.4 Fig. 6 reproduction
- [ ] D8.1 Interim report · D8.2 Final report · D8.3 Slides · D8.4 Release v1.0
