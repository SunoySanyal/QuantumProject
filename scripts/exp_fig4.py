"""WP5 / T5.5: Fig. 4 and App. A.1 equivalents from the Table 1 logs (no new runs).

For each instance: heatmap of the analytic F(γ, β) and, if a sampled log is given, the sampled
⟨C⟩ next to it, with the estimate (γ̄, β̄) marked by a red cross. Reads the logs written by
``scripts/exp_table1.py``.

    python scripts/exp_fig4.py                                     # analytic only, instances a-c
    python scripts/exp_fig4.py --sampled ibm-ibm_rensselaer --instances a b c d e f
    python scripts/exp_fig4.py --sampled noisy-FakeSherbrooke --all-small   # App. A.1
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from qshrink.experiments import FIGURES_DIR  # noqa: E402
from qshrink.qaoa_params import paper_grid  # noqa: E402
from qshrink.results import RESULTS_DIR  # noqa: E402


def read_log(path: Path) -> dict[str, dict]:
    rows = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        rec = json.loads(line)
        if "instance" in rec:
            rows[rec["instance"]] = rec
    return rows


def plot(rows_a: dict, rows_s: dict | None, names: list[str], out: Path, label: str) -> None:
    grid = paper_grid()
    ext = [grid[0] - 0.05, grid[-1] + 0.05, grid[0] - 0.05, grid[-1] + 0.05]
    cols = 2 if rows_s else 1
    fig, axes = plt.subplots(len(names), cols, figsize=(3.6 * cols, 3.0 * len(names)),
                             squeeze=False)
    for r, name in enumerate(names):
        a = rows_a[name]
        panels = [("F analytic", a["F"], a["deviation"])]
        if rows_s:
            s = rows_s[name]
            panels.append((f"⟨C⟩ {label}", s["C"], s["deviation_sampled"]))
        for c, (title, Z, dev) in enumerate(panels):
            ax = axes[r, c]
            im = ax.imshow(Z, origin="lower", extent=ext, aspect="auto", cmap="viridis")
            ax.plot(a["beta_est"], a["gamma_est"], "rx", ms=9, mew=2)
            ax.set_title(f"{name}: {title} (dev {dev:.2f})", fontsize=9)
            ax.set_xlabel("β")
            ax.set_ylabel("γ")
            fig.colorbar(im, ax=ax)
    fig.tight_layout()
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out)
    plt.close(fig)
    print(f"wrote {out}")


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--results", type=Path, default=RESULTS_DIR / "table1")
    ap.add_argument("--sampled", default=None,
                    help="tag of a sampled log, e.g. noisy-FakeSherbrooke or ibm-ibm_rensselaer")
    ap.add_argument("--instances", nargs="*", default=["a", "b", "c"])
    ap.add_argument("--all-small", action="store_true", help="every instance of the sampled log")
    ap.add_argument("--out", type=Path, default=FIGURES_DIR)
    args = ap.parse_args(argv)

    rows_a = read_log(args.results / "analytic.jsonl")
    rows_s = read_log(args.results / f"{args.sampled}.jsonl") if args.sampled else None
    names = sorted(rows_s) if (args.all_small and rows_s) else args.instances
    missing = [n for n in names if n not in rows_a or (rows_s is not None and n not in rows_s)]
    if missing:
        raise SystemExit(f"no results yet for {missing}: run scripts/exp_table1.py first")
    stem = "figA1" if args.all_small else "fig4"
    plot(rows_a, rows_s, names, args.out / f"{stem}_{args.sampled or 'analytic'}.pdf",
         args.sampled or "")


if __name__ == "__main__":
    main()
