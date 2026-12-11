"""Smoke tests of the WP5-WP7 experiment scripts on tiny inputs (simulators only, never IBM)."""

import csv
import importlib.util
import json
from pathlib import Path

import pytest

from qshrink.experiments import RunLog, check_hardware_allowed, estimate_qpu_seconds
from qshrink.instances import load_instance

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


def load_script(name):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_runlog_resumes(tmp_path):
    log = RunLog(tmp_path / "x.jsonl", ("a", "b"), experiment="t")
    log.append({"a": 1, "b": [1, 2], "v": 3})
    again = RunLog(tmp_path / "x.jsonl", ("a", "b"))
    assert again.done(a=1, b=[1, 2]) and not again.done(a=2, b=[1, 2])
    assert again.rows() == [{"a": 1, "b": [1, 2], "v": 3}]


def test_hardware_guard():
    check_hardware_allowed(["ideal", "noisy:FakeSherbrooke"], confirmed=False)
    with pytest.raises(SystemExit):
        check_hardware_allowed(["ibm:ibm_rensselaer"], confirmed=False)
    check_hardware_allowed(["ibm:ibm_rensselaer"], confirmed=True)
    assert estimate_qpu_seconds(1, 1000) == pytest.approx(2.3)


def test_sample_many_matches_single(tmp_path):
    from qshrink.qaoa_circuit import sample, sample_many

    insts = [load_instance("a"), load_instance("k6n"), load_instance("2x3b")]
    pts = [[[0.5, 0.3], [1.0, 0.2]]] * 3
    many = sample_many(insts, pts, "ideal", shots=4000, seed=1, max_circuits_per_job=2)
    for inst, r in zip(insts, many, strict=True):
        one = sample(inst, pts[0], "ideal", shots=4000, seed=1)
        assert r.bits[0].shape == (4000, inst.n)
        assert abs(r.cut_means - one.cut_means).max() < 0.2
    assert many[0].metadata["circuits_in_job"] == 2 and many[2].metadata["circuits_in_job"] == 1


def test_exp_table1_analytic_and_sampled(tmp_path):
    mod = load_script("exp_table1")
    mod.main(["--instances", "a", "b", "c", "--out", str(tmp_path)])
    rows = list(csv.DictReader((tmp_path / "table1_analytic.csv").open(encoding="utf-8")))
    devs = {r["instance"]: float(r["ours"]) for r in rows}
    assert devs["a"] == pytest.approx(0, abs=0.01) and devs["c"] == pytest.approx(0.075, abs=0.01)
    mod.main(["--instances", "a", "--backend", "ideal", "--shots", "256", "--out", str(tmp_path)])
    mod.main(["--instances", "a", "--backend", "ideal", "--shots", "256", "--out", str(tmp_path)])
    lines = (tmp_path / "ideal.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2  # metadata + one row: the second call resumed and skipped "a"
    row = json.loads(lines[1])
    assert len(row["C"]) == 16 and 0 <= row["deviation_sampled"] <= 1
    fig4 = load_script("exp_fig4")
    fig4.main(["--results", str(tmp_path), "--sampled", "ideal", "--instances", "a",
               "--out", str(tmp_path)])
    assert (tmp_path / "fig4_ideal.pdf").exists()


def test_exp_table1_refuses_hardware(tmp_path):
    mod = load_script("exp_table1")
    with pytest.raises(SystemExit):
        mod.main(["--instances", "a", "--backend", "ibm:ibm_rensselaer", "--out", str(tmp_path)])


def test_exp_table2_fig5_and_table(tmp_path):
    mod = load_script("exp_table2")
    args = ["--instances", "2x3b", "--random-seeds", "2", "--shots", "300",
            "--solvers", "ip", "coin", "qaoa_exact", "qaoa_ideal", "--out", str(tmp_path)]
    mod.main(args)
    mod.main(args)  # resumes: nothing left to do
    rows = [json.loads(x) for x in (tmp_path / "runs.jsonl").read_text().splitlines()[1:]]
    runs = [r for r in rows if r["solver"] != "lp_time"]
    assert len(runs) == len({(r["k"], r["correlations"], r["seed"], r["solver"]) for r in runs})
    assert len(runs) == 4 * 5 * 3  # 4 solvers × k=0..4 × (lp + 2 random orderings)
    assert all(r["ratio"] == pytest.approx(1) for r in runs
               if r["solver"] == "ip" and r["correlations"] == "lp")  # claim C4
    table = list(csv.reader((tmp_path / "table2.csv").open(encoding="utf-8")))
    assert table[0][:3] == ["solver", "instance", "r0"] and len(table) == 5
    fig5 = load_script("exp_fig5")
    fig5.main(["--curves", str(tmp_path / "fig5_curves.csv"), "--out", str(tmp_path / "f.pdf")])
    assert (tmp_path / "f.pdf").exists()
    with pytest.raises(SystemExit):
        mod.main(["--instances", "2x3b", "--solvers", "qaoa_ibm:ibm_rensselaer",
                  "--out", str(tmp_path)])


def test_table2_columns():
    mod = load_script("exp_table2")
    assert mod.table2_ks(6) == {"r0": 0, "r1": 1, "r_n/2": 3, "r_n-6": 0, "r_n-4": 2, "r_n-2": 4}
    assert mod.table2_ks(100) == {"r_n-6": 94, "r_n-4": 96, "r_n-2": 98}


def test_exp_fig6_phases(tmp_path, monkeypatch):
    mod = load_script("exp_fig6")
    monkeypatch.setattr(mod, "graphs", lambda *a: ["k10n"])
    common = ["--ks", "2", "4", "6", "--out", str(tmp_path), "--out-fig", str(tmp_path / "f6.pdf")]
    mod.main(["shrink", *common, "--hyperplanes", "50"])
    mod.main(["solve", *common, "--solver", "highs"])
    mod.main(["report", *common])
    snap = json.loads((tmp_path / "shrunk" / "k10n__lp_resolve.json").read_text())
    assert [s["k"] for s in snap["snapshots"]] == [2, 4, 6]
    rows = list(csv.DictReader((tmp_path / "fig6_curves.csv").open(encoding="utf-8")))
    lp = {int(r["k"]): float(r["mean_r"]) for r in rows if r["method"] == "lp_resolve"}
    cmax = load_instance("k10n").cmax
    assert all(0 < v <= 1 + 1e-9 for v in lp.values()) and cmax
    assert {r["method"] for r in rows} == {"lp_resolve", "rqaoa", "gw"}
    assert (tmp_path / "f6.pdf").exists()


def test_exp_fig6_warm_start_row(tmp_path, monkeypatch):
    mod = load_script("exp_fig6")
    monkeypatch.setattr(mod, "graphs", lambda *a: ["k10n"])
    mod.main(["shrink", "--ks", "2", "4", "--methods", "lp_resolve", "--no-gw",
              "--lp-start", "warm", "--out", str(tmp_path)])
    row = [json.loads(x) for x in (tmp_path / "shrink.jsonl").read_text().splitlines()][-1]
    assert row["lp_start"] == "warm" and row["ks"] == [2, 4]
    snap = json.loads((tmp_path / "shrunk" / "k10n__lp_resolve.json").read_text())
    assert set(snap) == {"instance", "method", "snapshots"}
    assert set(snap["snapshots"][0]) == {"k", "graph", "offset", "merges", "seconds_so_far"}
