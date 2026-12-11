"""D2.2: (re)generate every benchmark instance in data/instances/ and the statistics table.

Deterministic: all random instances use the seeds below, so re-running reproduces the same files.

    python scripts/make_instances.py                    # everything, exact cuts with HiGHS
    python scripts/make_instances.py --mip-time-limit 0  # skip the HiGHS runs (fast)
    python scripts/make_instances.py --er-mip 0.05       # also exact cuts for G(100, 0.05)
    python scripts/make_instances.py --solver gurobi --er-mip 0.1 0.15 0.2   # with a licence

Proven values already stored are reused (pass --recompute to redo them), so a rerun only works
on the instances whose cuts are still unknown.

HiGHS proves the 100-vertex ER max cuts only for p = 0.05 within a minute; for denser graphs it
stalls (WP3 adds cycle-inequality cuts to fix that), so ER exact cuts are opt-in per density.

The Biq Mac files must already be in data/raw/ (see data/raw/README.md for where they come from).
The shrunk 2x3 grid instances of Table 1 (2x3g2r ... 2x3g6rc) need the shrinking code from WP3
and are added by a later script.
"""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

from qshrink import generators as gen
from qshrink.exact import solve_cut_lp_certificate, solve_cut_mip, solve_exact
from qshrink.instances import (
    BRUTE_FORCE_MAX_N,
    INSTANCES_DIR,
    REPO_ROOT,
    Instance,
    load_instance,
    read_biqmac,
    save_instance,
)

RAW = REPO_ROOT / "data" / "raw"
REPORTS = REPO_ROOT / "reports"

# Seeds of every random instance. Changing one changes that instance: don't.
SEEDS = {
    "2x3b": 101, "3x3b": 102, "4x4b": 103,
    "k6b": 104, "k6n": 105, "k10b": 106, "k10n": 107,
    "100reg": 201, "100trf": 202,
}
ER_DENSITIES = (0.05, 0.1, 0.15, 0.2)
ER_PER_DENSITY = 20

# Known optima from the Biq Mac library documentation (biqmaclib.pdf, "solution" column).
# These are MaxCut values in the files' integer weight units.
BIQMAC = {
    "t2g10_5555": {
        "cmax": 6049461.0,
        "topology": "10x10 toroidal grid",
        "weights": "Gaussian, stored as integers (apparently scaled by ~1e5)",
    },
    "ising2.5-100_5555": {
        "cmax": 2460049.0,
        "topology": "K100, one-dimensional Ising chain with distance-decaying couplings",
        "weights": "Gaussian decaying with distance, stored as integers",
    },
}


def er_seed(p: float, i: int) -> int:
    return 10_000 + int(round(p * 100)) * 100 + i


def build() -> list[tuple[str, Instance]]:
    out: list[tuple[str, Instance]] = []
    for label in "abcdef":
        out.append(("fig3", gen.fig3_instance(label)))

    out += [
        ("table2", gen.grid_instance("2x3b", 2, 3, "pm1", SEEDS["2x3b"])),
        ("table2", gen.complete_instance("k6b", 6, "pm1", SEEDS["k6b"])),
        ("table2", gen.complete_instance("k6n", 6, "normal", SEEDS["k6n"])),
        ("table2", gen.grid_instance("3x3b", 3, 3, "pm1", SEEDS["3x3b"])),
        ("table2", gen.complete_instance("k10b", 10, "pm1", SEEDS["k10b"])),
        ("table2", gen.complete_instance("k10n", 10, "normal", SEEDS["k10n"])),
        ("table2", gen.grid_instance("4x4b", 4, 4, "pm1", SEEDS["4x4b"])),
    ]

    out += [
        ("table1_100", gen.regular_instance("100reg", 100, 10, "normal", SEEDS["100reg"])),
        ("table1_100", gen.ring_chords_instance("100trf", 100, 20, "normal", SEEDS["100trf"])),
    ]

    for p in ER_DENSITIES:
        for i in range(ER_PER_DENSITY):
            name = f"100rand{p:g}_{i:02d}"
            out.append((f"er100/p{p:g}", gen.erdos_renyi_instance(name, 100, p, er_seed(p, i))))

    for name, info in BIQMAC.items():
        path = RAW / name
        if not path.exists():
            sys.exit(f"missing {path}: download it first (see data/raw/README.md)")
        inst = read_biqmac(
            path, name=name, set="biqmac", source="Biq Mac library (biqmac.aau.at), ising set",
            topology=info["topology"], weights=info["weights"],
        )
        inst.cmax, inst.cmax_source = info["cmax"], "Biq Mac published optimum"
        out.append(("biqmac", inst))
    return out


def exact_cuts_mip(inst: Instance, time_limit: float, solver: str = "highs") -> None:
    """Fill cmax / cmin where the solver proves optimality; otherwise record bounds."""
    published = inst.cmax
    nonneg = bool(all(w >= 0 for w in inst.weights()))
    senses = ["max"] if nonneg else ["max", "min"]
    if nonneg:
        inst.cmin = 0.0  # non-negative weights: the empty cut is minimal
    sources = []
    for sense in senses:
        key = "cmax" if sense == "max" else "cmin"
        if solver == "gurobi":
            # Gurobi proves these in seconds; the HiGHS and LP pre-checks below can take minutes.
            res = solve_exact(inst, sense, time_limit=time_limit, solver=solver)
            how = f"Gurobi, proven optimal ({res.seconds:.1f} s)"
        else:
            res = solve_cut_mip(inst, sense, time_limit=min(time_limit, 30.0))
            how = f"HiGHS edge MIP, proven optimal ({res.seconds:.1f} s)"
        if not res.optimal and solver != "gurobi":
            lp = solve_cut_lp_certificate(inst, sense)
            if lp.optimal:
                res, how = lp, f"cycle relaxation is integral, hence optimal ({lp.seconds:.1f} s)"
        if not res.optimal and solver != "gurobi":
            res = solve_exact(inst, sense, time_limit=time_limit, solver=solver)
            label = "Gurobi" if solver == "gurobi" else "HiGHS triangle-cut MIP"
            how = f"{label}, proven optimal ({res.seconds:.1f} s)"
        if res.optimal:
            setattr(inst, key, res.value)
            sources.append(f"{key}: {how}")
        else:
            if not (key == "cmax" and published is not None):
                setattr(inst, key, None)
            inst.metadata[f"{key}_bounds"] = [res.value, res.bound]
            sources.append(f"{key}: not proven (MIP {time_limit:g} s limit, LP not integral); "
                           "bounds in metadata")
    if published is not None:
        inst.metadata["cmax_published"] = published
        if inst.cmax == published:
            sources.append("cmax equals the Biq Mac published optimum")
        else:
            if inst.cmax is not None and "proven" in sources[0]:
                print(f"WARNING {inst.name}: HiGHS cmax {inst.cmax} != published {published}")
            inst.cmax = published
            sources.append("cmax taken from the Biq Mac published optimum")
    inst.cmax_source = "; ".join(sources)
    print(f"  {inst.name}: {inst.cmax_source}")


def reuse_cached(inst: Instance, folder: Path) -> bool:
    """Copy proven cmax/cmin from an existing file with identical edges. True if both reused."""
    path = folder / f"{inst.name}.json"
    if not path.exists():
        return False
    old = load_instance(path)
    if old.edges != inst.edges or old.cmax is None or old.cmin is None:
        return False
    inst.cmax, inst.cmin, inst.cmax_source = old.cmax, old.cmin, old.cmax_source
    for key in ("cmax_published",):
        if key in old.metadata:
            inst.metadata[key] = old.metadata[key]
    return True


def keep_stored(inst: Instance, folder: Path) -> bool:
    """Copy cmax/cmin, their source and any stored bounds from an existing file with identical
    edges, proven or not. True if there was such a file with anything computed in it."""
    path = folder / f"{inst.name}.json"
    if not path.exists():
        return False
    old = load_instance(path)
    if old.edges != inst.edges:
        return False
    bounds = {k: v for k, v in old.metadata.items() if k.endswith("_bounds")}
    if old.cmax is None and not bounds:
        return False
    inst.cmax, inst.cmin, inst.cmax_source = old.cmax, old.cmin, old.cmax_source
    inst.metadata.update(bounds)
    return True


def _fmt(v) -> str:
    if v is None or v == "":
        return "–"
    if isinstance(v, bool):
        return "✓" if v else "✗"
    if isinstance(v, float):
        return f"{v:.6g}"
    return str(v)


def write_stats() -> None:
    """D2.3: statistics table (CSV + Markdown) from the instance files on disk."""
    insts = [load_instance(p) for p in sorted(INSTANCES_DIR.rglob("*.json"))]
    rows = [i.summary() for i in insts]
    REPORTS.mkdir(exist_ok=True)
    with open(REPORTS / "instance_stats.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    cols = ["name", "n", "m", "weights", "regular", "triangle_free", "binary_weights",
            "mean_degree", "mean_abs_weight", "cmax", "cmin"]
    order = ["fig3", "table2", "table1_100", "biqmac"]
    lines = [
        "# Instance statistics (D2.3)",
        "",
        "Generated by `scripts/make_instances.py`; full data in `instance_stats.csv`.",
        "`binary_weights` = all weights in {-a, a} (Table 1 column 3). `cmax`/`cmin` = exact",
        "max/min cut (source per instance in the JSON file); – = not known yet.",
        "",
        "| " + " | ".join(cols) + " |",
        "|" + "---|" * len(cols),
    ]
    for set_name in order:
        for r in rows:
            if r["set"] == set_name:
                lines.append("| " + " | ".join(_fmt(r[c]) for c in cols) + " |")
    lines += ["", "## Erdős–Rényi ensembles G(100, p), 20 graphs each, unit weights", "",
              "| p | mean m | min m | max m | isolated vertices (total) | cmax known |",
              "|---|---|---|---|---|---|"]
    for p in sorted({i.metadata["density"] for i in insts if "density" in i.metadata}):
        ens = [i for i in insts if i.metadata.get("density") == p]
        ms = [i.m for i in ens]
        iso = sum(int((i.degrees() == 0).sum()) for i in ens)
        known = sum(i.cmax is not None for i in ens)
        lines.append(f"| {p:g} | {sum(ms) / len(ms):.1f} | {min(ms)} | {max(ms)} | {iso} "
                     f"| {known}/{len(ens)} |")
    (REPORTS / "instance_stats.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {len(rows)} rows to reports/instance_stats.csv and .md")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--mip-time-limit", type=float, default=120.0,
                    help="seconds per exact solve for n > 24 (0 = skip)")
    ap.add_argument("--solver", choices=["highs", "gurobi"], default="highs",
                    help="exact solver for instances the quick methods cannot prove")
    ap.add_argument("--er-mip", type=float, nargs="*", default=[],
                    help="ER densities whose 20 graphs also get exact cuts")
    ap.add_argument("--recompute", action="store_true",
                    help="re-solve exact cuts even if a proven value is already stored")
    ap.add_argument("--stats-only", action="store_true",
                    help="only rewrite the statistics tables from the existing files")
    args = ap.parse_args()

    if not args.stats_only:
        for set_name, inst in build():
            if inst.n <= BRUTE_FORCE_MAX_N:
                inst.solve_brute_force()
            elif set_name.startswith("er100") and inst.metadata["density"] not in args.er_mip:
                # Not requested this run: keep whatever an earlier run stored (proven values or
                # bounds) instead of resetting it, so runs for different densities don't undo
                # each other.
                if not keep_stored(inst, INSTANCES_DIR / set_name):
                    inst.cmin = 0.0
                    inst.cmax_source = "cmin: empty cut (unit weights); cmax: not computed"
            elif not args.recompute and reuse_cached(inst, INSTANCES_DIR / set_name):
                pass
            elif args.mip_time_limit > 0:
                exact_cuts_mip(inst, args.mip_time_limit, args.solver)
            save_instance(inst, INSTANCES_DIR / set_name / f"{inst.name}.json")
    write_stats()


if __name__ == "__main__":
    main()
