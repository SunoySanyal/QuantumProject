"""WP5 / experiment E1: QAOA parameter estimate vs. grid search (Table 1, T5.1-T5.4, T5.6).

For every Table 1 instance, evaluate the depth-1 QAOA expectation on the paper's 16x16 grid
(0, 0.1, ..., 1.5)² and compute the relative deviation of the estimate (γ̄, β̄) of eq. (37):
``(max F - F(γ̄, β̄)) / (max F - min F)`` (eqs. 39-40).

Backends:

* ``analytic`` (default): exact F from Lemma 5.1, for all instances including the
  100-vertex ones (T5.1, T5.4).
* ``ideal`` / ``noisy:<Fake>`` / ``ibm:<device>``: sampled ⟨C⟩ (1024 shots per point) on the 256
  grid points plus the estimate itself, for instances with n <= 10 (T5.2, T5.3). All instances go
  into as few Sampler jobs as possible (one circuit per instance, 257 parameter points each).

Results are appended to ``data/results/table1/<backend>.jsonl`` (resumable: finished instances
are skipped) and the table is written to ``data/results/table1/table1_<backend>.csv``.

Examples::

    python scripts/exp_table1.py                                   # analytic, all instances
    python scripts/exp_table1.py --backend noisy:FakeSherbrooke    # sampled, n <= 10
    python scripts/exp_table1.py --backend ibm:ibm_rensselaer --dry-run
    python scripts/exp_table1.py --backend ibm:ibm_rensselaer --sets fig3 --confirm-hardware
    python scripts/exp_table1.py --table-only                      # rebuild the CSV from the log
"""

from __future__ import annotations

import argparse
import csv
import time
from pathlib import Path

import numpy as np

from qshrink import qaoa_analytic
from qshrink.experiments import RunLog, backend_tag, check_hardware_allowed, format_cost
from qshrink.instances import Instance, list_instances, load_instance
from qshrink.metrics import relative_deviation
from qshrink.qaoa_params import estimate_parameters, paper_grid
from qshrink.results import RESULTS_DIR

SETS = {
    "fig3": ["a", "b", "c", "d", "e", "f"],
    "2x3g": list_instances("table1_2x3g"),
    "100": ["100reg", "100trf"],
    "er": list_instances("er100"),
}
MAX_SAMPLED_QUBITS = 10

# Paper Table 1: (ideal eq. 39, hardware eq. 40). Our 2x3g set is derived independently (A21);
# only names that match the paper's get a reference value. ER rows are per density (mean).
PAPER = {
    "a": (0.0, 0.03), "b": (0.0, 0.02), "c": (0.07, 0.02), "d": (0.05, 0.09),
    "e": (0.08, 0.08), "f": (0.10, 0.13),
    "2x3g2r": (0.0, 0.0), "2x3g4c": (0.0, 0.0), "2x3g4r": (0.0, 0.01), "2x3g5c": (0.0, 0.04),
    "2x3g6rc": (0.0, 0.0),
    "100reg": (0.007, None), "100trf": (0.02, None),
    "100rand0.05": (0.0, None), "100rand0.1": (0.0, None), "100rand0.15": (0.007, None),
    "100rand0.2": (0.01, None),
}


def set_of(name: str) -> str:
    return next(k for k, v in SETS.items() if name in v)


def properties(inst: Instance) -> dict:
    return {"n": inst.n, "m": inst.m, "regular": inst.is_regular(),
            "triangle_free": inst.is_triangle_free(), "binary_weights": inst.has_binary_weights(),
            "mean_degree": inst.mean_degree(), "mean_abs_weight": inst.mean_abs_weight()}


def analytic_row(inst: Instance) -> dict:
    grid = paper_grid()
    t0 = time.perf_counter()
    F = qaoa_analytic.expectation_grid(inst, grid, grid)
    g, b = estimate_parameters(inst)
    f_est = float(qaoa_analytic.expectation(inst, g, b))
    i, j = np.unravel_index(int(np.argmax(F)), F.shape)
    return {"instance": inst.name, "set": set_of(inst.name), **properties(inst),
            "gamma_est": g, "beta_est": b, "F_est": f_est, "F_max": float(F.max()),
            "F_min": float(F.min()), "argmax": [float(grid[i]), float(grid[j])],
            "deviation": relative_deviation(F, f_est), "F": F.tolist(),
            "seconds": time.perf_counter() - t0}


def sampled_rows(insts: list[Instance], backend: str, shots: int, seed: int,
                 circuits_per_job: int) -> list[dict]:
    from qshrink.qaoa_circuit import sample_many

    grid = paper_grid()
    gg, bb = np.meshgrid(grid, grid, indexing="ij")
    pts_grid = np.column_stack([gg.ravel(), bb.ravel()])
    params = [np.vstack([pts_grid, estimate_parameters(inst)]) for inst in insts]
    res = sample_many(insts, params, backend, shots=shots, seed=seed,
                      max_circuits_per_job=circuits_per_job)
    rows = []
    for inst, r in zip(insts, res, strict=True):
        C = r.cut_means[:-1].reshape(len(grid), len(grid))
        c_est = float(r.cut_means[-1])
        ana = analytic_row(inst)
        rows.append({**ana, "C": C.tolist(), "C_est": c_est, "C_max": float(C.max()),
                     "C_min": float(C.min()), "deviation_sampled": relative_deviation(C, c_est),
                     "shots": shots, "job": r.metadata})
    return rows


def write_table(log: RunLog, path: Path, sampled: bool) -> None:
    rows = log.rows()
    by_name = {r["instance"]: r for r in rows}
    key = "deviation_sampled" if sampled else "deviation"
    out = []
    order = [n for s in ("fig3", "2x3g", "100") for n in SETS[s]]
    for name in order:
        if name in by_name:
            r = by_name[name]
            p = PAPER.get(name, (None, None))
            out.append({"instance": name, "n": r["n"], "m": r["m"], "regular": r["regular"],
                        "triangle_free": r["triangle_free"], "binary": r["binary_weights"],
                        "ours": round(r[key], 4), "paper_ideal": p[0], "paper_hw": p[1],
                        "ours_ideal": round(r["deviation"], 4)})
    for p in ("0.05", "0.1", "0.15", "0.2"):
        devs = [r[key] for r in rows if r["instance"].startswith(f"100rand{p}_")]
        if devs:
            out.append({"instance": f"100rand{p} (mean ± std, {len(devs)} graphs)", "n": 100,
                        "ours": f"{np.mean(devs):.4f} ± {np.std(devs):.4f}",
                        "paper_ideal": PAPER[f"100rand{p}"][0],
                        "ours_ideal": round(float(np.mean(
                            [r["deviation"] for r in rows
                             if r["instance"].startswith(f"100rand{p}_")])), 4)})
    fields = ["instance", "n", "m", "regular", "triangle_free", "binary", "ours", "ours_ideal",
              "paper_ideal", "paper_hw"]
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(out)
    print(f"wrote {path} ({len(out)} rows)")


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--backend", default="analytic",
                    help="analytic | ideal | noisy:<FakeBackend> | ibm:<device>")
    ap.add_argument("--sets", nargs="*", default=None, choices=list(SETS),
                    help="instance sets (default: all for analytic, fig3 + 2x3g when sampled)")
    ap.add_argument("--instances", nargs="*", default=None, help="explicit instance names")
    ap.add_argument("--shots", type=int, default=1024)
    ap.add_argument("--seed", type=int, default=2024)
    ap.add_argument("--circuits-per-job", type=int, default=5,
                    help="circuits (instances) per Sampler job; each has 257 parameter points")
    ap.add_argument("--out", type=Path, default=RESULTS_DIR / "table1")
    ap.add_argument("--dry-run", action="store_true", help="list the work and cost, run nothing")
    ap.add_argument("--confirm-hardware", action="store_true",
                    help="required to submit jobs to a real IBM device")
    ap.add_argument("--table-only", action="store_true", help="only rebuild the CSV from the log")
    args = ap.parse_args(argv)

    sampled = args.backend != "analytic"
    if args.instances:
        names = args.instances
    else:
        sets = args.sets or (["fig3", "2x3g"] if sampled else list(SETS))
        names = [n for s in sets for n in SETS[s]]
    insts = [load_instance(n) for n in names]
    if sampled:
        too_big = [i.name for i in insts if i.n > MAX_SAMPLED_QUBITS]
        if too_big:
            print(f"skipping {len(too_big)} instance(s) with n > {MAX_SAMPLED_QUBITS} "
                  f"(sampled runs are for small instances only): {too_big[:5]}...")
        insts = [i for i in insts if i.n <= MAX_SAMPLED_QUBITS]

    tag = backend_tag(args.backend)
    log = RunLog(args.out / f"{tag}.jsonl", ("instance", "shots") if sampled else ("instance",),
                 experiment="table1", backend=args.backend,
                 shots=args.shots if sampled else None, seed=args.seed if sampled else None)
    todo = [i for i in insts if not log.done(instance=i.name, shots=args.shots)]
    print(f"{args.backend}: {len(insts)} instance(s), {len(insts) - len(todo)} already done, "
          f"{len(todo)} to run")
    if sampled and todo:
        n_jobs = -(-len(todo) // args.circuits_per_job)
        print("  " + format_cost(n_jobs, len(todo), len(todo) * 257 * args.shots))
    if args.dry_run:
        for i in todo:
            print(f"  would run {i.name} (n={i.n}, m={i.m})")
        return
    if not args.table_only and todo:
        check_hardware_allowed([args.backend], args.confirm_hardware)
        if sampled:
            for row in sampled_rows(todo, args.backend, args.shots, args.seed,
                                    args.circuits_per_job):
                log.append(row)
                print(f"  {row['instance']:>14}: deviation sampled {row['deviation_sampled']:.3f}"
                      f" (ideal {row['deviation']:.3f})")
        else:
            for inst in todo:
                row = analytic_row(inst)
                log.append(row)
                print(f"  {inst.name:>14}: deviation {row['deviation']:.4f} "
                      f"({row['seconds']:.1f} s)")
    write_table(log, args.out / f"table1_{tag}.csv", sampled)


if __name__ == "__main__":
    main()
