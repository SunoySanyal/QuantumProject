"""WP0 smoke tests: the package imports and every solver / simulator backend works."""

import numpy as np
import pytest

import qshrink


def test_package_imports():
    assert qshrink.__version__


def test_highs_toy_lp():
    import highspy

    # max x + y  s.t.  x + 2y <= 4,  3x + y <= 6,  x, y >= 0   ->  optimum 2.8 at (1.6, 1.2)
    h = highspy.Highs()
    h.setOptionValue("output_flag", False)
    lp = highspy.HighsLp()
    lp.num_col_, lp.num_row_ = 2, 2
    lp.sense_ = highspy.ObjSense.kMaximize
    lp.col_cost_ = np.array([1.0, 1.0])
    lp.col_lower_ = np.array([0.0, 0.0])
    lp.col_upper_ = np.array([highspy.kHighsInf] * 2)
    lp.row_lower_ = np.array([-highspy.kHighsInf] * 2)
    lp.row_upper_ = np.array([4.0, 6.0])
    lp.a_matrix_.format_ = highspy.MatrixFormat.kColwise
    lp.a_matrix_.start_ = np.array([0, 2, 4])
    lp.a_matrix_.index_ = np.array([0, 1, 0, 1])
    lp.a_matrix_.value_ = np.array([1.0, 3.0, 2.0, 1.0])
    h.passModel(lp)
    h.run()
    assert h.getModelStatus() == highspy.HighsModelStatus.kOptimal
    assert h.getInfo().objective_function_value == pytest.approx(2.8)


@pytest.mark.gurobi
def test_gurobi_toy_lp():
    gp = pytest.importorskip("gurobipy")
    from gurobipy import GRB

    with gp.Env(params={"OutputFlag": 0}) as env, gp.Model(env=env) as m:
        x = m.addVar(lb=0.0)
        y = m.addVar(lb=0.0)
        m.setObjective(x + y, GRB.MAXIMIZE)
        m.addConstr(x + 2 * y <= 4)
        m.addConstr(3 * x + y <= 6)
        m.optimize()
        assert m.Status == GRB.OPTIMAL
        assert m.ObjVal == pytest.approx(2.8)


def test_cvxpy_sdp_solver_available():
    import cvxpy as cp

    # Smallest Goemans-Williamson-style SDP: max <W, X>/4 over PSD X with unit diagonal.
    w = np.array([[0.0, 1.0], [1.0, 0.0]])
    x = cp.Variable((2, 2), PSD=True)
    prob = cp.Problem(cp.Maximize(cp.trace(w @ (np.ones((2, 2)) - x)) / 4), [cp.diag(x) == 1])
    prob.solve()
    assert prob.value == pytest.approx(1.0, abs=1e-4)  # single edge: max cut = 1


def test_aer_bell_state():
    from qiskit import QuantumCircuit, transpile
    from qiskit_aer import AerSimulator

    qc = QuantumCircuit(2)
    qc.h(0)
    qc.cx(0, 1)
    qc.measure_all()
    sim = AerSimulator(seed_simulator=1)
    counts = sim.run(transpile(qc, sim), shots=1000).result().get_counts()
    assert set(counts) <= {"00", "11"}
    assert sum(counts.values()) == 1000


def test_noisy_fake_backend_runs():
    fake_provider = pytest.importorskip("qiskit_ibm_runtime.fake_provider")
    from qiskit import QuantumCircuit, transpile
    from qiskit_aer import AerSimulator

    sim = AerSimulator.from_backend(fake_provider.FakeSherbrooke())
    qc = QuantumCircuit(2)
    qc.h(0)
    qc.cx(0, 1)
    qc.measure_all()
    counts = sim.run(transpile(qc, sim, seed_transpiler=1), shots=500).result().get_counts()
    assert sum(counts.values()) == 500
