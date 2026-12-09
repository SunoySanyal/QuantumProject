"""Saving and loading experiment results with the metadata required by docs/CONVENTIONS.md."""

from __future__ import annotations

import json
import platform
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from qshrink import __version__

REPO_ROOT = Path(__file__).resolve().parents[2]
RESULTS_DIR = REPO_ROOT / "data" / "results"


def git_hash() -> str:
    """Return the current commit hash, with a ``-dirty`` suffix if the tree has changes."""
    try:
        commit = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=REPO_ROOT, capture_output=True, text=True, check=True,
        ).stdout.strip()
        dirty = subprocess.run(
            ["git", "status", "--porcelain"],
            cwd=REPO_ROOT, capture_output=True, text=True, check=True,
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"
    return f"{commit}-dirty" if dirty else commit


def make_metadata(
    experiment: str,
    *,
    seed: int | None = None,
    backend: str | None = None,
    shots: int | None = None,
    **extra: Any,
) -> dict[str, Any]:
    """Build the standard metadata block for a result file."""
    return {
        "experiment": experiment,
        "timestamp": datetime.now(UTC).isoformat(timespec="seconds"),
        "git_hash": git_hash(),
        "qshrink_version": __version__,
        "python": platform.python_version(),
        "seed": seed,
        "backend": backend,
        "shots": shots,
        **extra,
    }


def save_result(
    data: Any,
    experiment: str,
    *,
    name: str | None = None,
    directory: Path | None = None,
    **metadata: Any,
) -> Path:
    """Write ``{"metadata": ..., "data": ...}`` to ``data/results/<experiment>/<name>.json``.

    ``name`` defaults to a UTC timestamp so repeated runs never overwrite each other.
    Extra keyword arguments (seed, backend, shots, ...) go into the metadata block.
    """
    meta = make_metadata(experiment, **metadata)
    out_dir = (directory or RESULTS_DIR) / experiment
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = name or meta["timestamp"].replace(":", "").replace("+0000", "Z")
    path = out_dir / f"{stem}.json"
    path.write_text(json.dumps({"metadata": meta, "data": data}, indent=2), encoding="utf-8")
    return path


def load_result(path: str | Path) -> dict[str, Any]:
    """Read a result file written by :func:`save_result`."""
    return json.loads(Path(path).read_text(encoding="utf-8"))
