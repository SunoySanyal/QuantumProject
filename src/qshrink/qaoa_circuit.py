"""Depth-1 QAOA as a Qiskit circuit, sampled on any backend (T4.4).

Gate convention (checked against the statevector in the tests):

* phase separator ``e^{-iγ (w/2)(I - Z_u Z_v)} = e^{-iγw/2} · RZZ(-γ w)`` since
  ``RZZ(θ) = e^{-i θ Z⊗Z / 2}``; the global phase is dropped;
* mixer ``e^{-iβ X} = RX(2β)``.

Measured bitstrings are returned as an (N, n) 0/1 array with column i = qubit i = vertex i.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from qiskit import QuantumCircuit
from qiskit.circuit import Parameter

from qshrink.backends import Backend, calibration_info, get_backend, transpile_for
from qshrink.baselines import cut_values
from qshrink.instances import Instance


def qaoa_circuit(
    inst: Instance, measure: bool = True
) -> tuple[QuantumCircuit, Parameter, Parameter]:
    """Parametrised depth-1 QAOA circuit for ``inst``; returns (circuit, γ, β)."""
    gamma, beta = Parameter("γ"), Parameter("β")
    qc = QuantumCircuit(inst.n, name=f"qaoa_{inst.name}")
    qc.h(range(inst.n))
    for u, v, w in inst.edges:
        qc.rzz(-w * gamma, u, v)
    qc.rx(2 * beta, range(inst.n))
    if measure:
        qc.measure_all()
    return qc, gamma, beta


@dataclass
class SampleResult:
    params: np.ndarray  # (P, 2) array of (γ, β)
    bits: list[np.ndarray]  # per parameter point: (shots, n) 0/1 array
    cut_means: np.ndarray  # (P,) mean sampled cut value
    shots: int
    metadata: dict = field(default_factory=dict)


def sample(
    inst: Instance,
    params,
    backend: Backend | str = "ideal",
    shots: int = 1024,
    seed: int | None = None,
    dynamical_decoupling: bool = False,
) -> SampleResult:
    """Run the QAOA circuit at every (γ, β) in ``params`` (one batched Sampler job)."""
    from qiskit_ibm_runtime import SamplerV2

    if isinstance(backend, str):
        backend = get_backend(backend, seed=seed)
    params = np.atleast_2d(np.asarray(params, dtype=float))
    if inst.n == 0 or inst.m == 0:  # nothing to run: every bitstring is equally good
        rng = np.random.default_rng(seed)
        bits = [rng.integers(0, 2, size=(shots, inst.n), dtype=np.int8) for _ in params]
        return SampleResult(params, bits, np.zeros(len(params)), shots, {"trivial": True})

    qc, g, b = qaoa_circuit(inst)
    isa = transpile_for(backend, qc, seed=seed)
    plist = list(isa.parameters)  # the circuit orders parameters by name
    order = [plist.index(p) for p in (g, b)]
    values = np.empty_like(params)
    values[:, order] = params

    sampler = SamplerV2(mode=backend.backend)
    if seed is not None and not backend.is_hardware:
        sampler.options.simulator.seed_simulator = seed
    if dynamical_decoupling and backend.is_hardware:
        sampler.options.dynamical_decoupling.enable = True
    job = sampler.run([(isa, values)], shots=shots)
    data = job.result()[0].data.meas  # BitArray, shape (P,)

    bits, means = [], []
    for k in range(len(params)):
        arr = data[k].to_bool_array(order="little").astype(np.int8)  # column i = clbit i
        bits.append(arr)
        means.append(float(cut_values(inst, arr).mean()))
    meta = calibration_info(backend)
    meta.update({"shots": shots, "seed": seed, "job_id": _job_id(job),
                 "depth": isa.depth(), "two_qubit_gates": _count_2q(isa)})
    return SampleResult(params, bits, np.array(means), shots, meta)


def _job_id(job) -> str | None:
    try:
        return job.job_id()
    except Exception:  # noqa: BLE001
        return None


def _count_2q(circuit) -> int:
    return sum(1 for inst in circuit.data
               if inst.operation.num_qubits == 2 and inst.operation.name != "barrier")


def sample_many(
    instances: list[Instance],
    params: list,
    backend: Backend | str = "ideal",
    shots: int = 1024,
    seed: int | None = None,
    max_circuits_per_job: int = 100,
    dynamical_decoupling: bool = False,
) -> list[SampleResult]:
    """Like :func:`sample` for many graphs at once: one Sampler PUB per graph, many per job.

    ``params[i]`` is the (P_i, 2) array of (γ, β) points for ``instances[i]``. On hardware this
    pays the fixed per-job overhead once per ``max_circuits_per_job`` circuits instead of once
    per circuit. Each result's metadata names the job it ran in.
    """
    from qiskit_ibm_runtime import SamplerV2

    if isinstance(backend, str):
        backend = get_backend(backend, seed=seed)
    params = [np.atleast_2d(np.asarray(p, dtype=float)) for p in params]
    if len(params) != len(instances):
        raise ValueError("need one parameter array per instance")
    results: list[SampleResult | None] = [None] * len(instances)
    rng = np.random.default_rng(seed)
    todo = []
    for i, (inst, pts) in enumerate(zip(instances, params, strict=True)):
        if inst.n == 0 or inst.m == 0:
            bits = [rng.integers(0, 2, size=(shots, inst.n), dtype=np.int8) for _ in pts]
            results[i] = SampleResult(pts, bits, np.zeros(len(pts)), shots, {"trivial": True})
        else:
            todo.append(i)

    calib = calibration_info(backend)
    for start in range(0, len(todo), max_circuits_per_job):
        chunk = todo[start:start + max_circuits_per_job]
        pubs, depths = [], []
        for i in chunk:
            qc, g, b = qaoa_circuit(instances[i])
            isa = transpile_for(backend, qc, seed=seed)
            plist = list(isa.parameters)
            values = np.empty_like(params[i])
            values[:, [plist.index(g), plist.index(b)]] = params[i]
            pubs.append((isa, values))
            depths.append((isa.depth(), _count_2q(isa)))
        sampler = SamplerV2(mode=backend.backend)
        if seed is not None and not backend.is_hardware:
            sampler.options.simulator.seed_simulator = seed
        if dynamical_decoupling and backend.is_hardware:
            sampler.options.dynamical_decoupling.enable = True
        job = sampler.run(pubs, shots=shots)
        out = job.result()
        jid = _job_id(job)
        for pub_res, i, (depth, n2q) in zip(out, chunk, depths, strict=True):
            data = pub_res.data.meas
            bits, means = [], []
            for k in range(len(params[i])):
                arr = data[k].to_bool_array(order="little").astype(np.int8)
                bits.append(arr)
                means.append(float(cut_values(instances[i], arr).mean()))
            meta = {**calib, "shots": shots, "seed": seed, "job_id": jid, "depth": depth,
                    "two_qubit_gates": n2q, "circuits_in_job": len(chunk)}
            results[i] = SampleResult(params[i], bits, np.array(means), shots, meta)
    return results  # type: ignore[return-value]
