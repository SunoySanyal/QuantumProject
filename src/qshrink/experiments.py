"""Shared helpers for the experiment scripts (WP5-WP7): resumable logs, hardware guard, costs.

Every experiment script writes one JSON line per finished unit of work to a ``.jsonl`` log.
Re-running a script skips the units already in the log, so an interrupted run (or a run that is
continued tomorrow on another backend) never repeats finished work or spends QPU time twice.
"""

from __future__ import annotations

import json
import math
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from qshrink.results import RESULTS_DIR, make_metadata

FIGURES_DIR = RESULTS_DIR.parents[1] / "figures"

# Rough IBM billing model, from the WP4 hardware check (job dcd5ltahqbjc73adg2s0 on
# ibm_rensselaer: 1000 shots of a 4-qubit circuit billed 2 s). Billed time is about a fixed
# per-job overhead plus a per-shot cost dominated by the reset delay between shots. Treat the
# result as an order-of-magnitude planning figure, not a quote.
SECONDS_PER_JOB = 2.0
SECONDS_PER_SHOT = 3e-4


def is_hardware(spec: str) -> bool:
    """True for a backend spec that runs on a real IBM device (``ibm:<name>``)."""
    return spec.startswith(("ibm:", "qaoa_ibm:"))


def check_hardware_allowed(specs: Iterable[str], confirmed: bool) -> None:
    """Refuse to run on real hardware unless the caller passed ``--confirm-hardware``."""
    hw = sorted({s for s in specs if is_hardware(s)})
    if hw and not confirmed:
        raise SystemExit(
            f"refusing to submit jobs to real hardware ({', '.join(hw)}) without "
            "--confirm-hardware. Run with --dry-run first to see the job count and QPU estimate.")


def estimate_qpu_seconds(n_jobs: int, total_shots: int) -> float:
    return n_jobs * SECONDS_PER_JOB + total_shots * SECONDS_PER_SHOT


def format_cost(n_jobs: int, n_circuits: int, total_shots: int) -> str:
    sec = estimate_qpu_seconds(n_jobs, total_shots)
    return (f"{n_jobs} job(s), {n_circuits} circuit(s), {total_shots:,} shots; "
            f"rough QPU estimate {sec:,.0f} s ({sec / 60:.1f} min) if run on hardware")


class RunLog:
    """Append-only JSON-lines log keyed by a tuple of fields; the first line is metadata."""

    def __init__(self, path: Path, key_fields: tuple[str, ...], **metadata: Any):
        self.path = Path(path)
        self.key_fields = key_fields
        self._rows: list[dict] = []
        self._pending_meta: dict | None = None
        if self.path.exists():
            for line in self.path.read_text(encoding="utf-8").splitlines():
                rec = json.loads(line)
                if "metadata" not in rec:
                    self._rows.append(rec)
        else:
            # written with the first row, so a dry run leaves no file behind
            experiment = metadata.pop("experiment", self.path.stem)
            self._pending_meta = {"metadata": make_metadata(experiment, **metadata)}
        self._keys = {self.key(r) for r in self._rows}

    def key(self, row: dict) -> tuple:
        return tuple(_freeze(row.get(f)) for f in self.key_fields)

    def done(self, **fields: Any) -> bool:
        return tuple(_freeze(fields.get(f)) for f in self.key_fields) in self._keys

    def append(self, row: dict) -> None:
        self._write(row)
        self._rows.append(row)
        self._keys.add(self.key(row))

    def rows(self) -> list[dict]:
        return list(self._rows)

    def _write(self, rec: dict) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if self._pending_meta is not None:
            meta, self._pending_meta = self._pending_meta, None
            self._write(meta)
        with self.path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec, default=_json_default) + "\n")


def _freeze(v: Any) -> Any:
    if isinstance(v, list):
        return tuple(_freeze(x) for x in v)
    if isinstance(v, float) and math.isnan(v):
        return "nan"
    return v


def _json_default(o: Any) -> Any:
    import numpy as np

    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.floating):
        return float(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    raise TypeError(f"not JSON serialisable: {type(o)}")


def backend_tag(spec: str) -> str:
    """File-name-safe backend spec: ``noisy:FakeSherbrooke`` → ``noisy-FakeSherbrooke``."""
    return spec.replace(":", "-")
