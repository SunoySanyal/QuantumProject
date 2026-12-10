# QuantumProject: Reproducing LP-Shrinking + QAOA for MaxCut / QUBO

This project tries to **reproduce the results** of:

> F. Wagner, J. Nüßlein, F. Liers,
> *Enhancing Quantum Algorithms for Quadratic Unconstrained Binary Optimization via Integer Programming*,
> arXiv:[2302.05493](https://arxiv.org/abs/2302.05493) (v3, April 2024).

The paper describes a hybrid quantum-classical heuristic for weighted MaxCut (and so for QUBO):

1. **Cycle relaxation (LP).** Solve the odd-cycle (triangle) linear relaxation of MaxCut and turn the
   solution into vertex-pair correlations `b_uv = 1 - 2 x_uv`.
2. **Shrinking.** Merge vertex pairs with the largest `|b_uv|`, which fixes their relative partition,
   until the instance fits on a small quantum device.
3. **QAOA (p = 1) with fixed parameters.** Solve the shrunk instance with depth-1 QAOA using the
   closed-form parameter estimate `γ̄ = (1/ā)·arctan(1/√(d̄−1))`, `β̄ = π/8`. This estimate follows
   from a new analytic expectation-value formula (Lemma 5.1 / Corollary 5.2).
4. **Un-shrinking.** Map the solution back to a cut of the original graph.

The paper's experiments compare the parameter estimate with a grid search (Table 1, Fig. 4), test
shrinking + QAOA on simulators and IBM hardware (Table 2, Fig. 5), and compare LP-shrinking with
RQAOA and Goemans–Williamson (Fig. 6). Our goal is to re-implement all of this from scratch and
check each claim.

The full plan is in **[docs/WORK_PLAN.md](docs/WORK_PLAN.md)**.

## Repository layout

```
QuantumProject/
├── src/qshrink/      # Core Python package (graphs, LP relaxation, shrinking, QAOA, RQAOA, GW, metrics)
├── scripts/          # Experiment entry points: one script per table/figure being reproduced
├── notebooks/        # Exploratory notebooks and sanity checks
├── tests/            # Unit tests (pytest)
├── data/
│   ├── raw/          # Downloaded third-party instances, e.g. Biq Mac library (not committed)
│   ├── instances/    # Generated / curated benchmark instances (committed, small)
│   └── results/      # Raw experiment outputs (JSON/CSV committed; large binaries ignored)
├── figures/          # Final figures for reports (figures/scratch/ is ignored)
├── reports/          # Progress reports, final report, presentation
├── docs/             # Work plan and technical notes
└── paper/            # Local copy of the paper (PDF is git-ignored, see paper/README.md)
```

## Getting started

Python **3.11 or 3.12** is recommended, since `gurobipy` and `qiskit-aer` wheels for newer Python
versions can arrive late.

```bash
python -m venv .venv
```

```bash
# Windows: .venv\Scripts\activate    |    Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
pip install -e .
pytest
```

`requirements-lock.txt` pins the exact versions of a known-good environment. Project conventions
(result-file format, script naming, figures) are in [docs/CONVENTIONS.md](docs/CONVENTIONS.md).

Extra requirements:

- **Gurobi**: the paper solves its LPs and IPs with Gurobi. A free academic licence is available
  at gurobi.com. The open-source solver HiGHS (`highspy`) is planned as a fallback.
- **IBM Quantum**: hardware runs need an IBM Quantum account. Store the token locally with
  `QiskitRuntimeService.save_account(...)`. **Never commit tokens**; `.gitignore` excludes the
  usual credential files. `python scripts/check_ibm_access.py` lists the backends you can use.

## Status

| Work package | Status |
|---|---|
| WP0 Setup & infrastructure | done except Gurobi licence renewal and IBM account (manual) |
| WP1 Theory & paper study | done ([docs/THEORY_NOTES.md](docs/THEORY_NOTES.md)) |
| WP2 Instances & data | done; exact max cut still unknown for `100reg` and G(100, p ≥ 0.1) ([data/instances/README.md](data/instances/README.md)) |
| WP3 Classical core (LP, shrinking, exact, GW) | done ([notebooks/01_classical_validation.ipynb](notebooks/01_classical_validation.ipynb)) |
| WP4 Quantum core (analytic QAOA, circuits, hardware) | done, incl. a hardware check on `ibm_rensselaer` ([notebooks/02_qaoa_validation.ipynb](notebooks/02_qaoa_validation.ipynb)) |
| WP5 Reproduce Table 1 / Fig. 4 | scripts ready, not run ([docs/RUNBOOK_WP5-7.md](docs/RUNBOOK_WP5-7.md)) |
| WP6 Reproduce Table 2 / Fig. 5 | scripts ready, not run ([docs/RUNBOOK_WP5-7.md](docs/RUNBOOK_WP5-7.md)) |
| WP7 Reproduce Fig. 6 | scripts ready, not run; needs Gurobi ([docs/RUNBOOK_WP5-7.md](docs/RUNBOOK_WP5-7.md)) |
| WP8 Analysis & final report | not started |

## Citation

If you use this code, please cite the original paper:

```bibtex
@article{wagner2024enhancing,
  title   = {Enhancing Quantum Algorithms for Quadratic Unconstrained Binary Optimization via Integer Programming},
  author  = {Wagner, Friedrich and N{\"u}{\ss}lein, Jonas and Liers, Frauke},
  journal = {arXiv preprint arXiv:2302.05493},
  year    = {2024}
}
```

## License

This project is released under the [Apache License 2.0](LICENSE).
The paper itself belongs to its authors and is **not** covered by this licence.
