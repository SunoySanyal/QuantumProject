# Project conventions (D0.2)

## Environment

- Python 3.12 in a local `.venv` (3.11 also supported).
- Install: `pip install -r requirements.txt` then `pip install -e .`.
- Exact versions of a working environment are pinned in `requirements-lock.txt`
  (`pip freeze --exclude-editable > requirements-lock.txt`). Regenerate it whenever you add or
  upgrade a package, and commit it together with the change.

## Code

- All reusable code lives in the `qshrink` package (`src/qshrink/`). Scripts and notebooks only
  import from it; they never define algorithms of their own.
- Style is enforced by `ruff` (config in `pyproject.toml`, line length 100):
  `ruff check .` and `ruff format .`.
- Every module in `src/qshrink/` gets a matching `tests/test_<module>.py`.
- Randomness always goes through an explicit `seed` / `numpy.random.Generator` argument, never
  the global RNG.

## Tests

- `pytest` runs the full suite. Everything runs on simulators only.
- Markers (declared in `pyproject.toml`):
  - `gurobi`: needs `gurobipy`. The pip-installed size-limited licence is enough for small
    tests; the academic licence is needed for the full-size experiments.
    Skip with `pytest -m "not gurobi"`.
  - `hardware`: submits jobs to real IBM Quantum hardware. Never part of the default run or CI.

## Experiment scripts

- One script per reproduced table or figure, named `scripts/exp_<table|fig>_<id>.py`, for example
  `scripts/exp_table_1.py`, `scripts/exp_fig_4.py`.
- Each script takes `--seed`, `--backend` (`ideal`, `noisy:<FakeBackend>`, `ibm:<name>`) and
  `--shots` arguments where they apply, and prints where it wrote its results.
- Utility scripts that are not experiments (e.g. `check_ibm_access.py`) use plain descriptive names.

## Result files

- Written with `qshrink.results.save_result(...)` to
  `data/results/<experiment>/<timestamp-or-name>.json`.
- Format: `{"metadata": {...}, "data": {...}}`. The metadata block always contains:

  | key | meaning |
  |---|---|
  | `experiment` | experiment id, same as the script name without `exp_` |
  | `timestamp` | UTC, ISO 8601 |
  | `git_hash` | commit hash; `-dirty` suffix if uncommitted changes existed |
  | `qshrink_version`, `python` | package and interpreter versions |
  | `seed` | RNG seed (or `null`) |
  | `backend` | `ideal`, `noisy:<FakeBackend>` or `ibm:<name>` |
  | `shots` | shots per circuit (`null` for exact/statevector) |

  Experiment-specific settings (grid sizes, instance names, job IDs, calibration date) go in the
  metadata block as extra keys.
- Tabular summaries may also be written as CSV next to the JSON with the same stem.
- Results for real-hardware runs must record the IBM job IDs.

## Figures

- Made by scripts or notebooks from saved result files, never from in-memory runs only.
- Final figures go to `figures/<table|fig>_<id>.pdf` (plus `.png` for slides); drafts go to
  `figures/scratch/` (git-ignored).
- matplotlib with a consistent style: single-column width 3.4 in, double-column 7 in, font size
  9 pt, colour-blind-safe palette (`tab10`), axis labels with units or "(–)" when dimensionless.

## Secrets

- IBM Quantum tokens live in `~/.qiskit/qiskit-ibm.json` (written by
  `QiskitRuntimeService.save_account`). Gurobi licences live in `gurobi.lic` in your home folder.
  Neither is ever committed; `.gitignore` excludes the usual file names as a second safeguard.
