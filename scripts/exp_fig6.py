"""WP7 / experiment E3: LP shrinking (re-solved) vs. depth-1 RQAOA vs. GW on G(100, p) (Fig. 6).

Three phases, each resumable, so the expensive exact solves can wait for a Gurobi licence:

1. ``shrink``: for every ER graph and method (``lp_resolve`` = cycle relaxation re-solved after
   every merge, ``rqaoa`` = analytic depth-1 QAOA correlations on the current graph's edges),
   shrink one pair at a time up to the largest k and keep a snapshot at every k of the grid
   (default 10, 20, …, 90). One pass serves all k. Snapshots go to ``fig6/shrunk/`` (T7.1, T7.2).
   GW (SDP bound, mean and best of 1000 hyperplanes) is computed in this phase too (T7.3).
   ``--lp-start warm`` seeds every re-solve with the previous LP's tight cuts (T7.4).
2. ``solve``: solve every snapshot's shrunk graph exactly (``--solver gurobi`` by default; the
   shrunk graphs have up to 90 vertices). The original cut value is shrunk optimum + offset.
   Results that are not proven optimal are logged with their bound and retried by later runs.
3. ``report``: approximation ratios r = cut / C_max per density, method and k, using the current
   C_max in the instance files (fill those first: ``make_instances.py --solver gurobi --er-mip
   0.1 0.15 0.2``). Where C_max is still unknown it reports a certified bracket instead (T7.6):
   cut / min(SDP bound, MIP bound) <= r <= cut / best cut known. Writes the curves CSV, the
   Fig. 6 plot, and checks the paper's crossover points (T7.5).

Examples::

    python scripts/exp_fig6.py shrink --dry-run
    python scripts/exp_fig6.py shrink --workers 6                  # long: LP re-solved ~90×/graph
    python scripts/exp_fig6.py solve --solver gurobi --time-limit 600 --workers 4
    python scripts/exp_fig6.py report
"""

from __future__ import annotations

import argparse
import csv
import json
import time
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import numpy as np

from qshrink.experiments import FIGURES_DIR, RunLog
from qshrink.instances import Instance, list_instances, load_instance
from qshrink.results import RESULTS_DIR

DENSITIES = ["0.05", "0.1", "0.15", "0.2"]
METHODS = ["lp_resolve", "rqaoa"]
K_GRID = list(range(10, 100, 10))
OUT = RESULTS_DIR / "fig6"


def graphs(densities: list[str], per_density: int | None, skip: int = 0) -> list[str]:
    """The first ``per_density`` graphs of each density (all if None), minus the first ``skip``.

    ``skip`` lets two machines split the work, e.g. ``--per-density 1`` on one and
    ``--skip 1`` on the other.
    """
    out = []
    for p in densities:
        names = list_instances(f"er100/p{p}")
        out += (names[:per_density] if per_density else names)[skip:]
    return out


def density_of(name: str) -> str:
    """'100rand0.15_07' → '0.15'; other instance names (tests) → 'other'."""
    return name.split("rand")[1].split("_")[0] if "rand" in name else "other"


# ---------------------------------------------------------------- phase 1: shrink (+ GW)
def shrink_task(name: str, method: str, ks: list[int], out_dir: str,
                lp_start: str = "cold") -> dict:
    """Run one iterative shrinking pass and save the snapshots (worker process)."""
    from qshrink.rqaoa import rqaoa_shrink
    from qshrink.shrinking import WarmLPCorrelations, lp_correlations, shrink_iteratively

    inst = load_instance(name)
    wanted = set(ks)
    snaps: dict[int, dict] = {}
    t0 = time.perf_counter()
    stamps: dict[int, float] = {}

    def keep(sh) -> None:
        k = sh.num_shrunk
        if k in wanted:
            stamps[k] = time.perf_counter() - t0
            snaps[k] = {"k": k, "graph": sh.graph.to_dict(), "offset": sh.offset,
                        "merges": [list(m) for m in sh.merges], "seconds_so_far": stamps[k]}

    kmax = min(max(ks), inst.n - 2)
    extra: dict = {}
    if method == "lp_resolve":
        corr = WarmLPCorrelations() if lp_start == "warm" else lp_correlations
        shrink_iteratively(inst, corr, kmax, on_step=keep)
        extra["lp_start"] = lp_start
    elif method == "rqaoa":
        rqaoa_shrink(inst, kmax, on_step=keep)
    else:
        raise ValueError(method)
    path = Path(out_dir) / f"{name}__{method}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"instance": name, "method": method,
                                "snapshots": [snaps[k] for k in sorted(snaps)]}),
                    encoding="utf-8")
    return {"instance": name, "method": method, "k": -1, "seconds": time.perf_counter() - t0,
            "snapshot_file": path.name, "ks": sorted(snaps), **extra}


def gw_task(name: str, hyperplanes: int, seed: int) -> dict:
    from qshrink.baselines import goemans_williamson

    inst = load_instance(name)
    t0 = time.perf_counter()
    gw = goemans_williamson(inst, hyperplanes, np.random.default_rng(seed))
    return {"instance": name, "method": "gw", "k": -1, "sdp_bound": gw.sdp_bound,
            "mean_cut": gw.mean_cut, "best_cut": gw.best_cut, "hyperplanes": hyperplanes,
            "seconds": time.perf_counter() - t0}


def run_pool(tasks: list[tuple], workers: int, log: RunLog) -> None:
    if workers <= 1:
        for fn, *a in tasks:
            row = fn(*a)
            log.append(row)
            print(f"  {row['instance']} {row['method']}: {row['seconds']:.1f} s", flush=True)
        return
    with ProcessPoolExecutor(max_workers=workers) as ex:
        futs = {ex.submit(fn, *a): a for fn, *a in tasks}
        for fut in as_completed(futs):
            row = fut.result()
            log.append(row)
            print(f"  {row['instance']} {row['method']}: {row['seconds']:.1f} s", flush=True)


def phase_shrink(args) -> None:
    log = RunLog(args.out / "shrink.jsonl", ("instance", "method"), experiment="fig6_shrink")
    names = graphs(args.densities, args.per_density, args.skip)
    tasks = []
    for name in names:
        for method in args.methods:
            if not log.done(instance=name, method=method):
                tasks.append((shrink_task, name, method, args.ks, str(args.out / "shrunk"),
                              args.lp_start))
        if "gw" in args.methods_extra and not log.done(instance=name, method="gw"):
            tasks.append((gw_task, name, args.hyperplanes, args.seed))
    print(f"shrink: {len(names)} graphs x {args.methods} (+GW): {len(tasks)} task(s) to do")
    if args.dry_run or not tasks:
        return
    run_pool(tasks, args.workers, log)


# ---------------------------------------------------------------- phase 2: exact solves
def solve_task(name: str, method: str, k: int, graph: dict, offset: float, solver: str,
               time_limit: float) -> dict:
    from qshrink.exact import solve_exact

    g = Instance.from_dict(graph)
    t0 = time.perf_counter()
    res = solve_exact(g, "max", time_limit=time_limit, solver=solver)
    shift = lambda v: None if v is None else float(v) + offset  # noqa: E731
    return {"instance": name, "method": method, "k": k, "solver": solver,
            "shrunk_n": g.n, "shrunk_m": g.m, "value": shift(res.value),
            "bound": shift(res.bound), "optimal": bool(res.optimal),
            "seconds": time.perf_counter() - t0, "time_limit": time_limit}


def phase_solve(args) -> None:
    log = RunLog(args.out / "solve.jsonl", ("instance", "method", "k", "solver", "time_limit"),
                 experiment="fig6_solve")
    proven = {(r["instance"], r["method"], r["k"]) for r in log.rows() if r["optimal"]}
    tasks = []
    for name in graphs(args.densities, args.per_density, args.skip):
        for method in args.methods:
            path = args.out / "shrunk" / f"{name}__{method}.json"
            if not path.exists():
                continue
            for s in json.loads(path.read_text(encoding="utf-8"))["snapshots"]:
                k = s["k"]
                if k not in args.ks or (name, method, k) in proven or log.done(
                        instance=name, method=method, k=k, solver=args.solver,
                        time_limit=args.time_limit):
                    continue
                tasks.append((solve_task, name, method, k, s["graph"], s["offset"],
                              args.solver, args.time_limit))
    print(f"solve: {len(tasks)} exact solve(s) to do with {args.solver} "
          f"(<= {args.time_limit:.0f} s each)")
    if args.dry_run or not tasks:
        return
    if args.solver == "gurobi":
        _check_gurobi()
    tasks.sort(key=lambda t: -t[3])  # small shrunk graphs (large k) first: quick wins
    run_pool(tasks, args.workers, log)


def _check_gurobi() -> None:
    try:
        import gurobipy as gp

        with gp.Env(params={"OutputFlag": 0}):
            pass
    except Exception as exc:  # noqa: BLE001
        raise SystemExit(f"Gurobi is not usable ({exc}). Renew the licence or pass "
                         "--solver highs (slow on the large shrunk graphs).") from exc


# ---------------------------------------------------------------- phase 3: report
PAPER_CHECKS = [
    "d=0.05: LP shrinking >= 99.7 % and RQAOA <= ~96.5 % at large k",
    "d=0.15: RQAOA better than LP shrinking only for k > 70",
    "d=0.2: LP shrinking better than RQAOA up to k ~ 50",
    "d=0.2: GW better than LP shrinking for k > 60",
]


def phase_report(args) -> None:
    solve_rows = RunLog(args.out / "solve.jsonl", ("instance", "method", "k", "solver",
                                                   "time_limit"), experiment="fig6_solve").rows()
    shrink_rows = RunLog(args.out / "shrink.jsonl", ("instance", "method"),
                         experiment="fig6_shrink").rows()
    gw = {r["instance"]: r for r in shrink_rows if r["method"] == "gw"}
    best: dict[tuple, dict] = {}
    for r in solve_rows:  # prefer proven-optimal results, then the best value
        key = (r["instance"], r["method"], r["k"])
        old = best.get(key)
        if r["value"] is not None and (old is None or (r["optimal"], r["value"]) >
                                       (old["optimal"], old["value"])):
            best[key] = r

    curves: dict[tuple, list] = defaultdict(list)
    missing_cmax = set()
    for name in graphs(args.densities, args.per_density):
        inst = load_instance(name)
        p = density_of(name)
        known = [r["value"] for (n, _, _), r in best.items() if n == name]
        if name in gw:
            known.append(gw[name]["best_cut"])
        # Certified bracket on C_max: best cut known / MIP incumbent <= C_max <= SDP / MIP bound.
        mip = inst.metadata.get("cmax_bounds") or [None, None]
        lows = [v for v in [*known, mip[0]] if v is not None]
        ups = [v for v in [gw[name]["sdp_bound"] if name in gw else None, mip[1]]
               if v is not None]
        lower = max(lows) if lows else None
        upper = min(ups) if ups else None
        cmax = inst.cmax
        if cmax is None:
            missing_cmax.add(name)

        entries = [(method, k, r["value"], r["optimal"])
                   for (n, method, k), r in best.items() if n == name and k in args.ks]
        if name in gw:
            entries += [("gw", k, gw[name]["mean_cut"], True) for k in args.ks]
        for method, k, value, optimal in entries:
            if cmax is not None:
                r = value / cmax
                curves[(p, method, k)].append((r, r, r, optimal))
            elif lower and upper:  # T7.6 bracket: cut/upper <= r <= cut/lower
                curves[(p, method, k)].append((value / upper, value / lower, np.nan, optimal))

    out_csv = args.out / "fig6_curves.csv"
    with out_csv.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["density", "method", "k", "graphs", "mean_r", "r_lower", "r_upper",
                    "all_proven_optimal"])
        for key in sorted(curves):
            v = np.array([c[:3] for c in curves[key]], dtype=float)
            # mean_r only when every graph of the group has an exact C_max; otherwise the
            # group is a bracket (r_lower..r_upper) and a partial mean would mislead.
            w.writerow([*key, len(v), round(float(v[:, 2].mean()), 4)
                        if not np.isnan(v[:, 2]).any() else "",
                        round(float(v[:, 0].mean()), 4), round(float(v[:, 1].mean()), 4),
                        all(c[3] for c in curves[key])])
    print(f"wrote {out_csv}")
    if missing_cmax:
        print(f"note: C_max unknown for {len(missing_cmax)} graph(s); their ratios are SDP "
              "brackets (r_lower..r_upper), not exact. Fill C_max with make_instances.py "
              "--solver gurobi.")
    _plot(curves, args.out_fig)
    print("Paper claims to check by eye in the CSV / figure:")
    for c in PAPER_CHECKS:
        print("  -", c)


def _plot(curves: dict, out: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    colours = dict(zip(DENSITIES, plt.cm.viridis(np.linspace(0, 0.9, 4)), strict=True))
    markers = {"lp_resolve": "o", "rqaoa": "^", "gw": None}
    fig, ax = plt.subplots(figsize=(6, 4))
    for p in sorted({key[0] for key in curves}, key=lambda d: (d == "other", d)):
        colours.setdefault(p, "grey")
        for method, mk in markers.items():
            pts = sorted((k, np.mean([c[0] for c in v]), np.mean([c[1] for c in v]))
                         for (pp, m, k), v in curves.items() if pp == p and m == method)
            if not pts:
                continue
            k, lo, hi = map(np.array, zip(*pts, strict=True))
            mid = (lo + hi) / 2
            style = "--" if method == "gw" else "-"
            ax.plot(k, mid, style, marker=mk, color=colours[p], label=f"d={p} {method}")
            if np.any(hi > lo):
                ax.fill_between(k, lo, hi, color=colours[p], alpha=0.15)
    ax.set_xlabel("shrunk vertices k")
    ax.set_ylabel("mean approximation ratio r")
    ax.legend(fontsize=6, ncol=2)
    fig.tight_layout()
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out)
    plt.close(fig)
    print(f"wrote {out}")


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("phase", choices=["shrink", "solve", "report"])
    ap.add_argument("--densities", nargs="*", default=DENSITIES, choices=DENSITIES)
    ap.add_argument("--per-density", type=int, default=None, help="first N graphs per density")
    ap.add_argument("--skip", type=int, default=0,
                    help="shrink/solve: leave out the first N graphs per density (report: ignored)")
    ap.add_argument("--methods", nargs="*", default=METHODS, choices=METHODS)
    ap.add_argument("--no-gw", dest="methods_extra", action="store_const", const=[],
                    default=["gw"])
    ap.add_argument("--ks", type=int, nargs="*", default=K_GRID)
    ap.add_argument("--lp-start", choices=["cold", "warm"], default="cold",
                    help="lp_resolve: solve every LP from scratch (reference) or seed it with the "
                         "previous LP's tight triangle cuts (~7x faster per solve; may pick a "
                         "different optimal LP vertex, see docs/FIG6_WARM_START.md)")
    ap.add_argument("--hyperplanes", type=int, default=1000)
    ap.add_argument("--seed", type=int, default=2024)
    ap.add_argument("--solver", choices=["gurobi", "highs"], default="gurobi")
    ap.add_argument("--time-limit", type=float, default=600.0)
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--out-fig", type=Path, default=FIGURES_DIR / "fig6.pdf")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)
    {"shrink": phase_shrink, "solve": phase_solve, "report": phase_report}[args.phase](args)


if __name__ == "__main__":
    main()
