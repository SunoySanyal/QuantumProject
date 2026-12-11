# Run sheet: WP5–WP7 experiments

The scripts are written and smoke-tested on tiny inputs (`tests/test_experiments.py`). None of
the real experiments has been run yet. Commands are in the order to run them. Every script is
**resumable**: it appends to a `.jsonl` log and skips finished work, so it can be stopped with
Ctrl+C and restarted, or continued on another backend later.

**Hardware safety.** No script submits to a real IBM device unless it is given
`--confirm-hardware`. Always run the same command with `--dry-run` first: it prints the job
count and a rough QPU estimate (2 s per job + 0.3 ms per shot, from the WP4 hardware check).

## 0. Gurobi first (needed by WP7 only)

```powershell
.venv\Scripts\python.exe -m pytest -m gurobi          # licence works? (2 tests should pass)
```

```powershell
.venv\Scripts\python.exe scripts/make_instances.py --solver gurobi --mip-time-limit 600 --er-mip 0.1 0.15 0.2
```

Fills in the missing exact C_max of the 60 dense ER graphs (and retries `100reg`). Proven values
already stored are reused. `$env:QSHRINK_EXACT_SOLVER = "gurobi"` makes Gurobi the default for
every exact solve in `qshrink.exact.solve_exact`.

## 1. WP5: Table 1 / Fig. 4 (`scripts/exp_table1.py`, `scripts/exp_fig4.py`)

| Step | Command | Cost |
|---|---|---|
| analytic, all 97 instances (T5.1, T5.4) | `python scripts/exp_table1.py` | minutes, CPU |
| noisy simulator, n ≤ 10 (T5.2) | `python scripts/exp_table1.py --backend noisy:FakeSherbrooke` | CPU |
| hardware, a–f first (T5.3) | `python scripts/exp_table1.py --backend ibm:ibm_rensselaer --sets fig3 --confirm-hardware` | ~8 min QPU (est.) |
| hardware, 2x3g set | `... --sets 2x3g --confirm-hardware` | ~12 min QPU (est.) |
| plots (T5.5) | `python scripts/exp_fig4.py --sampled ibm-ibm_rensselaer` and `--all-small` | none |

Output: `data/results/table1/<backend>.jsonl`, `table1_<backend>.csv` (ours vs. paper), `figures/`.
Each instance is one circuit with 257 parameter points (16×16 grid + the estimate) × 1024 shots.

## 2. WP6: Table 2 / Fig. 5 (`scripts/exp_table2.py`, `scripts/exp_fig5.py`)

| Step | Command | Cost |
|---|---|---|
| simulators, both parts | `python scripts/exp_table2.py` | CPU; LP of t2g10 / ising ~40–50 s each, cached |
| Table 2 on hardware (T6.3) | `python scripts/exp_table2.py --part table2 --solvers qaoa_ibm:ibm_rensselaer --confirm-hardware` | 43 circuits, ~2 min QPU (est.) |
| Fig. 5 on hardware (T6.1) | `python scripts/exp_table2.py --part fig5 --solvers qaoa_ibm:ibm_rensselaer --confirm-hardware` | 505 circuits, ~25 min QPU (est.) |
| tables / plots (T6.6) | `python scripts/exp_table2.py --tables-only`, `python scripts/exp_fig5.py` | none |

Most of the Fig. 5 hardware cost is random shrinking (20 orderings). `--random-seeds 5` cuts it to
about a third. Output: `data/results/table2/runs.jsonl`, `table2.csv`, `fig5_curves.csv`.

## 3. WP7: Fig. 6 (`scripts/exp_fig6.py`), classical only, no QPU

| Step | Command | Notes |
|---|---|---|
| shrink + GW (T7.1–T7.3) | `python scripts/exp_fig6.py shrink --workers 6` | the long part: LP re-solved after every merge (up to 90×/graph). Time one graph first: `--densities 0.05 --per-density 1` |
| faster shrink (T7.4) | `python scripts/exp_fig6.py shrink --lp-start warm --skip 1 --per-density 2` | warm-started LP re-solves, ~5x faster, different but equally valid merge order (docs/FIG6_WARM_START.md). `--skip N` leaves out the first N graphs per density, to split graphs between machines |
| exact solves | `python scripts/exp_fig6.py solve --solver gurobi --workers 4` | up to 720 solves of ≤ 90-vertex graphs, 600 s limit each; unproven ones are retried on the next run |
| report (T7.5, T7.6) | `python scripts/exp_fig6.py report` | uses the C_max from step 0; where C_max is unknown it prints an SDP bracket instead |

Output: `data/results/fig6/` (`shrink.jsonl`, `shrunk/`, `solve.jsonl`, `fig6_curves.csv`) and
`figures/fig6.pdf`.
