from qshrink.results import load_result, save_result


def test_save_and_load_roundtrip(tmp_path):
    path = save_result(
        {"r": [0.9, 0.95]}, "exp_test", name="run1", directory=tmp_path,
        seed=7, backend="aer_ideal", shots=1024,
    )
    assert path == tmp_path / "exp_test" / "run1.json"
    loaded = load_result(path)
    assert loaded["data"] == {"r": [0.9, 0.95]}
    meta = loaded["metadata"]
    assert meta["experiment"] == "exp_test"
    assert (meta["seed"], meta["backend"], meta["shots"]) == (7, "aer_ideal", 1024)
    for key in ("timestamp", "git_hash", "qshrink_version", "python"):
        assert meta[key]
