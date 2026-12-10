"""WP6 / T6.6: Fig. 5 and App. A.2 equivalents from ``data/results/table2/fig5_curves.csv``.

One panel per instance: approximation ratio r vs. number of shrunk vertices k. Colour = solver,
solid = LP correlations, dashed = random shrinking (band = ±1 std over orderings).

    python scripts/exp_fig5.py
    python scripts/exp_fig5.py --solvers ip coin qaoa_ideal qaoa_ibm:ibm_rensselaer
"""

from __future__ import annotations

import argparse
import csv
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from qshrink.experiments import FIGURES_DIR  # noqa: E402
from qshrink.results import RESULTS_DIR  # noqa: E402


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--curves", type=Path, default=RESULTS_DIR / "table2" / "fig5_curves.csv")
    ap.add_argument("--solvers", nargs="*", default=None, help="default: all in the file")
    ap.add_argument("--out", type=Path, default=FIGURES_DIR / "fig5.pdf")
    args = ap.parse_args(argv)
    if not args.curves.exists():
        raise SystemExit(f"{args.curves} not found: run scripts/exp_table2.py --part fig5 first")

    data: dict[tuple, list] = defaultdict(list)
    with args.curves.open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            data[(r["instance"], r["solver"], r["correlations"])].append(
                (int(r["k"]), float(r["mean_r"]), float(r["std_r"])))
    instances = sorted({k[0] for k in data}, key=lambda s: (len(s), s))
    solvers = args.solvers or sorted({k[1] for k in data})
    colours = dict(zip(solvers, plt.cm.tab10.colors, strict=False))

    fig, axes = plt.subplots(1, len(instances), figsize=(3.4 * len(instances), 3.2),
                             squeeze=False)
    for ax, name in zip(axes[0], instances, strict=True):
        for solver in solvers:
            for corr, style in (("lp", "-"), ("random", "--")):
                pts = sorted(data.get((name, solver, corr), []))
                if not pts:
                    continue
                k, m, s = map(np.array, zip(*pts, strict=True))
                ax.plot(k, m, style, marker="o", ms=3, color=colours[solver],
                        label=f"{solver} ({corr})")
                if corr == "random":
                    ax.fill_between(k, m - s, m + s, color=colours[solver], alpha=0.15)
        ax.set_title(name)
        ax.set_xlabel("shrunk vertices k")
        ax.set_ylim(0, 1.02)
    axes[0, 0].set_ylabel("approximation ratio r")
    axes[0, -1].legend(fontsize=6, loc="lower right")
    fig.tight_layout()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(args.out)
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
