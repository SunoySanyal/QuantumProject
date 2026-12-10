"""WP6 / experiment E2: LP shrinking + QAOA (Table 2, Fig. 5, App. A.2; T6.1-T6.5).

Two parts, both written to one resumable log ``data/results/table2/runs.jsonl``:

* ``--part fig5``: instances 2x3b, k6b, k6n, 3x3b; every k = 0 … n−2 shrunk vertices; LP
  correlations and random shrinking (``--random-seeds`` orderings, default 20) (T6.1).
* ``--part table2``: the 9 Table 2 instances at k ∈ {0, 1, ⌊n/2⌋, n−6, n−4, n−2}; LP
  correlations only; shrunk problems with more than 10 vertices are skipped ("–") (T6.3).

Solvers (``--solvers``; see ``qshrink.pipeline``): ``ip``, ``qaoa_exact`` (analytic, infinite
shots), ``coin``, and sampled QAOA ``qaoa_ideal``, ``qaoa_noisy:<Fake>``, ``qaoa_ibm:<device>``
with 10,000 shots at the parameters of eq. (37) (T6.2). Sampled runs are batched: every shrunk
circuit of one solver goes into as few Sampler jobs as possible. The ratio uses the mean cut of
the *unshrunk* samples on the original graph (eq. 41).

The cycle relaxation of each instance is solved once and cached in ``lp_cache/`` (its time is
logged for T6.4: target < 60 s on the 100-vertex instances).

Examples::

    python scripts/exp_table2.py --part fig5 --dry-run
    python scripts/exp_table2.py --part fig5          # ip, coin, qaoa_exact, ideal, noisy
    python scripts/exp_table2.py --part table2 --solvers qaoa_ibm:ibm_rensselaer --dry-run
    python scripts/exp_table2.py --part table2 --solvers qaoa_ibm:ibm_rensselaer --confirm-hardware
    python scripts/exp_table2.py --tables-only
"""

from __future__ import annotations

import argparse
import csv
import time
from collections import defaultdict
from pathlib import Path

import numpy as np

from qshrink.baselines import cut_values
from qshrink.experiments import RunLog, check_hardware_allowed, format_cost
from qshrink.instances import Instance, load_instance
from qshrink.metrics import approximation_ratio
from qshrink.pipeline import make_shrunk, solve_shrunk
from qshrink.qaoa_params import estimate_parameters
from qshrink.relaxation import solve_cycle_relaxation
from qshrink.results import RESULTS_DIR

FIG5 = ["2x3b", "k6b", "k6n", "3x3b"]
TABLE2 = ["2x3b", "k6b", "k6n", "3x3b", "k10b", "k10n", "4x4b", "t2g10_5555", "ising2.5-100_5555"]
MAX_SHRUNK_N = 10
DEFAULT_SOLVERS = ["ip", "coin", "qaoa_exact", "qaoa_ideal", "qaoa_noisy:FakeSherbrooke"]
COLUMNS = ["r0", "r1", "r_n/2", "r_n-6", "r_n-4", "r_n-2"]
# Paper Table 2 (hardware, percent); None = "–".
PAPER = {
    "2x3b": [53, 66, 98, 53, 90, 100], "k6b": [47, 68, 86, 47, 73, 94],
    "k6n": [44, 38, 79, 44, 56, 94], "3x3b": [57, 71, 90, 83, 90, 96],
    "k10b": [69, 71, 82, 76, 74, 88], "k10n": [51, 55, 79, 73, 74, 98],
    "4x4b": [None, None, 73, 80, 86, 98], "t2g10_5555": [None, None, None, 96, 98, 99],
    "ising2.5-100_5555": [None, None, None, 98, 99, 99],
}
KEY = ("instance", "k", "correlations", "seed", "solver", "shots")


def table2_ks(n: int) -> dict[str, int]:
    ks = dict(zip(COLUMNS, [0, 1, n // 2, n - 6, n - 4, n - 2], strict=True))
    return {c: k for c, k in ks.items() if 0 <= k <= n - 2 and n - k <= MAX_SHRUNK_N}


def units(part: str, random_seeds: int) -> list[tuple[str, int, str, int]]:
    """(instance, k, correlations, seed) for one part."""
    out = []
    if part == "fig5":
        for name in FIG5:
            n = load_instance(name).n
            for k in range(n - 1):
                out.append((name, k, "lp", 0))
                out += [(name, k, "random", s) for s in range(random_seeds)]
    else:
        for name in TABLE2:
            n = load_instance(name).n
            out += [(name, k, "lp", 0) for k in sorted(set(table2_ks(n).values()))]
    return out


class LPCache:
    def __init__(self, directory: Path, log: RunLog):
        self.dir = directory
        self.log = log
        self.mem: dict[str, np.ndarray] = {}

    def get(self, inst: Instance) -> np.ndarray:
        if inst.name in self.mem:
            return self.mem[inst.name]
        path = self.dir / f"{inst.name}.npz"
        if path.exists():
            b = np.load(path)["b"]
        else:
            t0 = time.perf_counter()
            res = solve_cycle_relaxation(inst)
            sec = time.perf_counter() - t0
            b = res.correlations()
            self.dir.mkdir(parents=True, exist_ok=True)
            np.savez_compressed(path, b=b)
            if not self.log.done(instance=inst.name, k=-1, correlations="lp", seed=0,
                                 solver="lp_time", shots=None):
                self.log.append({"instance": inst.name, "k": -1, "correlations": "lp", "seed": 0,
                                 "solver": "lp_time", "shots": None, "seconds": sec,
                                 "lp_bound": res.bound, "rounds": res.rounds,
                                 "n_cuts": res.n_cuts})
            print(f"  LP for {inst.name}: {sec:.1f} s (bound {res.bound:.4f})")
        self.mem[inst.name] = b
        return b


def ratio_of(inst: Instance, value: float) -> float | None:
    if inst.cmax is None or inst.cmin is None or inst.cmax == inst.cmin:
        return None
    return float(approximation_ratio(value, inst.cmin, inst.cmax))


def run_solver(solver: str, todo: list[tuple], insts: dict[str, Instance], lp: LPCache,
               log: RunLog, shots: int, seed: int, circuits_per_job: int) -> None:
    shrunk = []
    for name, k, corr, s in todo:
        inst = insts[name]
        b = lp.get(inst) if corr == "lp" else None
        shrunk.append(make_shrunk(inst, k, corr, seed=s, b_lp=b))

    def base(unit, sh):
        name, k, corr, s = unit
        return {"instance": name, "k": k, "correlations": corr, "seed": s, "solver": solver,
                "shots": shots if solver_sampled(solver) or solver == "coin" else None,
                "n": sh.original.n, "shrunk_n": sh.graph.n, "shrunk_m": sh.graph.m,
                "offset": sh.offset}

    if not solver_sampled(solver):
        for unit, sh in zip(todo, shrunk, strict=True):
            t0 = time.perf_counter()
            mean, best, params, meta = solve_shrunk(sh, solver, shots=shots, seed=seed)
            log.append({**base(unit, sh), "mean_cut": mean, "best_cut": best,
                        "ratio": ratio_of(sh.original, mean), "params": params,
                        "seconds": time.perf_counter() - t0, "meta": meta})
        return

    from qshrink.qaoa_circuit import sample_many

    spec = solver.removeprefix("qaoa_")
    params = [estimate_parameters(sh.graph) for sh in shrunk]
    t0 = time.perf_counter()
    res = sample_many([sh.graph for sh in shrunk], [[p] for p in params], spec, shots=shots,
                      seed=seed, max_circuits_per_job=circuits_per_job)
    wall = time.perf_counter() - t0
    for unit, sh, p, r in zip(todo, shrunk, params, res, strict=True):
        cuts = cut_values(sh.original, sh.unshrink_many(r.bits[0]))
        mean = float(cuts.mean())
        log.append({**base(unit, sh), "mean_cut": mean, "best_cut": float(cuts.max()),
                    "ratio": ratio_of(sh.original, mean), "params": p,
                    "batch_seconds": wall, "batch_size": len(todo), "meta": r.metadata})


def solver_sampled(solver: str) -> bool:
    return solver.startswith("qaoa_") and solver != "qaoa_exact"


def write_tables(log: RunLog, out: Path) -> None:
    rows = [r for r in log.rows() if r["solver"] != "lp_time"]
    # Fig. 5 curves: mean and std over random orderings
    agg: dict[tuple, list[float]] = defaultdict(list)
    for r in rows:
        if r["instance"] in FIG5 and r["ratio"] is not None:
            agg[(r["instance"], r["correlations"], r["solver"], r["k"])].append(r["ratio"])
    with (out / "fig5_curves.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["instance", "correlations", "solver", "k", "mean_r", "std_r", "runs"])
        for key in sorted(agg):
            v = agg[key]
            w.writerow([*key, round(float(np.mean(v)), 4), round(float(np.std(v)), 4), len(v)])
    # Table 2: LP correlations, one table per solver
    lp = {(r["instance"], r["k"], r["solver"]): r["ratio"] for r in rows
          if r["correlations"] == "lp"}
    solvers = sorted({s for _, _, s in lp})
    with (out / "table2.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["solver", "instance", *COLUMNS, *[f"paper_{c}" for c in COLUMNS]])
        for solver in solvers:
            for name in TABLE2:
                n = load_instance(name).n
                ks = table2_ks(n)
                vals = []
                for c in COLUMNS:
                    r = lp.get((name, ks[c], solver)) if c in ks else None
                    vals.append("–" if r is None else round(100 * r))
                if any(v != "–" for v in vals):
                    w.writerow([solver, name, *vals,
                                *["–" if p is None else p for p in PAPER[name]]])
    print(f"wrote {out / 'fig5_curves.csv'} and {out / 'table2.csv'}")


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--part", choices=["fig5", "table2", "both"], default="both")
    ap.add_argument("--solvers", nargs="*", default=DEFAULT_SOLVERS)
    ap.add_argument("--random-seeds", type=int, default=20)
    ap.add_argument("--shots", type=int, default=10_000)
    ap.add_argument("--seed", type=int, default=2024, help="simulator / coin seed")
    ap.add_argument("--circuits-per-job", type=int, default=100)
    ap.add_argument("--instances", nargs="*", default=None, help="restrict to these instances")
    ap.add_argument("--out", type=Path, default=RESULTS_DIR / "table2")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--confirm-hardware", action="store_true")
    ap.add_argument("--tables-only", action="store_true")
    args = ap.parse_args(argv)

    log = RunLog(args.out / "runs.jsonl", KEY, experiment="table2")
    if not args.tables_only:
        parts = ["fig5", "table2"] if args.part == "both" else [args.part]
        all_units = list(dict.fromkeys(u for p in parts for u in units(p, args.random_seeds)))
        if args.instances:
            all_units = [u for u in all_units if u[0] in args.instances]
        insts = {name: load_instance(name) for name in {u[0] for u in all_units}}
        plan = {}
        for solver in args.solvers:
            shots = args.shots if solver_sampled(solver) or solver == "coin" else None
            plan[solver] = [u for u in all_units if not log.done(
                instance=u[0], k=u[1], correlations=u[2], seed=u[3], solver=solver, shots=shots)]
            line = f"{solver}: {len(plan[solver])} of {len(all_units)} runs to do"
            if solver_sampled(solver) and plan[solver]:
                jobs = -(-len(plan[solver]) // args.circuits_per_job)
                line += "; " + format_cost(jobs, len(plan[solver]),
                                           len(plan[solver]) * args.shots)
            print(line)
        if args.dry_run:
            return
        check_hardware_allowed([s.removeprefix("qaoa_") for s in args.solvers if plan[s]],
                               args.confirm_hardware)
        lp = LPCache(args.out / "lp_cache", log)
        for solver, todo in plan.items():
            if todo:
                print(f"running {solver} ({len(todo)} runs)...")
                run_solver(solver, todo, insts, lp, log, args.shots, args.seed,
                           args.circuits_per_job)
    write_tables(log, args.out)


if __name__ == "__main__":
    main()
