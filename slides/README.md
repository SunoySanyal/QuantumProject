# Integer programming meets QAOA: final presentation

Ten-minute talk (Sunoy Sanyal, Skye Zhang, Jason Dai; 11 December 2026): a title slide, 11 content slides, a main-takeaways slide and a conclusion / "Thank you for listening" slide, then three backup slides labelled "Q&A backup". The timed script, with speaker split and Q&A answers, is in `speaker-notes.md`.

It reproduces F. Wagner, J. Nüßlein, F. Liers, *Enhancing Quantum Algorithms for Quadratic Unconstrained Binary Optimization via Integer Programming*, arXiv:2302.05493v3 (2024). The paper is credited on the title slide.

## Build

The style, theme file (`beamerthemerpi.sty`), Geist fonts (`fonts/`) and RPI logos (`logos/`) are copied unchanged from `templateSlides/` (unofficial RPI Beamer template, MIT license in `TEMPLATE-LICENSE`).

Locally, from this directory (XeLaTeX and biber required; the theme loads biblatex):

```powershell
latexmk -xelatex main.tex
```

On Overleaf: upload this directory, set `main.tex` as the main file and **XeLaTeX** as the compiler. The chart PDFs and `assets/numbers.tex` are included, so no Python is needed to compile.

To regenerate every chart and `assets/numbers.tex` (the project's Python environment: matplotlib, numpy, networkx, Qiskit, qiskit-aer, qiskit-ibm-runtime, cvxpy; run from this folder; it imports `qshrink` from `../src`):

```powershell
python make_assets.py
```

**Fig. 6 (slide 11):** `make_assets.py` plots `data/results/fig6/fig6_curves.csv` once `python scripts/exp_fig6.py report` has written it. Until then it plots what exists: shrinking snapshots and Goemans–Williamson from `fig6/shrink.jsonl`, exact solves from `fig6/solve.jsonl` (Gurobi, `exp_fig6.py solve`) and `fig6/solve_highs_cloud.jsonl`. Only values with a known C_max are drawn; the rest are counted in the slide's footnote.

`fig6/solve_highs_cloud.jsonl` holds exact solves of the existing snapshots made with HiGHS (`qshrink.exact.solve_exact`, the same call as `exp_fig6.py solve --solver highs --time-limit 300`) and one proven C_max (`100rand0.05_00`: 191, rows with `method = "cmax"`). They were run in Claude's cloud workspace on 10 Dec 2026, outside `exp_fig6.py`. It is a separate file so it never mixes with `solve.jsonl`. Rows with `value = null` hit the 300 s limit (shrunk graphs with ≥ 60 vertices at p = 0.1, 0.15). The proven C_max is not written into the instance files.

When the final curves exist: re-run `make_assets.py`, then update the text on slide 11 and the C7 row on slide 14, and the slide 11 paragraph in `speaker-notes.md`.

## Where each number comes from

All paths are relative to the repository root. `make_assets.py` writes the numbers used in `main.tex` to `assets/numbers.tex` (macros such as `\BigR`, `\BeatCells`), so the slides follow the data files.

| Slide | Numbers | Source |
|---|---|---|
| 1 | 100 → 6 qubits, r = 96–98 %; r ≥ 99 % on all 9; 5.3 M hardware shots; 1,515 simulated runs | `data/results/table2/table2.csv`, `table2/runs.jsonl` (shots, shrunk sizes), `table1/ibm-ibm_rensselaer.jsonl` (Table 1 shots) |
| 2 | Graph and best cut of 3×3 grid; qubit counts | `data/instances/table2/3x3b.json`, `4x4b.json`, `biqmac/t2g10_5555.json`; max shrunk size on hardware from `runs.jsonl` |
| 3 | Landscape and closed-form angles for graph c; 256-point grid; C1 6.2·10⁻¹⁵ on 60 graphs; C2 on C12, Petersen, Q4, K5,5 with a 401×201 grid | `data/instances/fig3/c.json` with `qshrink.qaoa_analytic`; `notebooks/02_qaoa_validation.ipynb` |
| 4 | Pipeline on K6 (normal weights), 3 merges | `data/instances/table2/k6n.json`, `data/results/table2/lp_cache/k6n.npz`, `qshrink.shrinking` |
| 5 | Setup, shots, 120 qubits | project facts; `runs.jsonl` metadata |
| 6 | Deviations a–f (ideal, noisy, hardware, paper); max 0.10 | `data/results/table1/table1_{analytic,noisy-FakeSherbrooke,ibm-ibm_rensselaer}.csv` |
| 7 | ER means −0.0031 / −0.0026 / −0.0105 / 0.0118; 100reg 0.031, 100trf 0.063; 2×3 grids ≤ 0.087 | `table1_analytic.csv`, `table1_ibm-ibm_rensselaer.csv` |
| 8 | r against k, LP / random / coin / paper | `data/results/table2/fig5_curves.csv`; paper points from `table2.csv` (`paper_*` columns) |
| 9 | Every hardware value vs the paper: 31 higher, 4 equal, 11 below; LP 66–80 s | `table2.csv`; LP times from `runs.jsonl` (`solver = lp_time`) |
| 10 | LP exact on all 9 instances; LP vs random merges; exact solver 1.00 → 0.61 | `lp_cache/*.npz` (all b = ±1), instance C_max; `fig5_curves.csv` (`solver = ip`) |
| 11 | p = 0.05 graph: LP r = 1.00, RQAOA 1.00 → 0.99, GW 0.95; paper: LP > 99.7 %, RQAOA < 96.5 % (paper §6.3); 1.8 h LP re-solve | `data/results/fig6/shrink.jsonl`, `fig6/solve_highs_cloud.jsonl`; `paper/MainPaper_2302.05493v3.pdf` §6.3 |
| 13 | Main takeaways (no numbers except ≤ 10 qubits) | `runs.jsonl` |
| 12 | Differences and lessons | as above; one batched job for all 9 LP-shrunk instances from `runs.jsonl` job ids; ambiguity log `docs/THEORY_NOTES.md` §10 |
| Backup 1 | Circuit drawn by Qiskit from `qshrink.qaoa_circuit.qaoa_circuit()` for graph c at the closed-form angles; RZZ decomposition; transpiled for FakeSherbrooke (opt. level 3, seed 1): depth 100, 18 ECR; ibm_rensselaer check: depth 57, 13 two-qubit gates | `fig3/c.json`, `qshrink.backends.transpile_for`; `data/results/wp4_hardware_check/2026-12-10T075542Z.json` |
| Backup 2 | r at k = 0 per backend; ideal 66–82, noisy 60–76, hardware 48–69 % | `table2.csv` |
| Backup 3 | Ambiguities | `docs/THEORY_NOTES.md` §10 |

Comparisons with the paper value by value are like for like only for graphs a–f (Table 1, transcribed from the paper's Fig. 3) and the two Biq Mac instances. The other graphs are regenerated from our own seeds, because the paper did not publish them.
