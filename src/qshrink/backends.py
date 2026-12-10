"""Backend abstraction (T4.5): one string picks where circuits run.

* ``"ideal"``             - noiseless Aer simulator.
* ``"noisy:<FakeName>"``  - Aer with the noise model, coupling map and basis gates of a fake IBM
  device from ``qiskit_ibm_runtime.fake_provider`` (e.g. ``noisy:FakeSherbrooke``).
* ``"ibm:<backend>"``     - real IBM hardware through the project's instance
  (:mod:`qshrink.ibm`, default ``ISYE-4962-dedicated``), e.g. ``ibm:ibm_rensselaer``.

All three are driven through ``qiskit_ibm_runtime.SamplerV2`` (local mode for simulators), so the
code path for simulation and hardware is the same. Transpilation uses the preset pass manager at
optimisation level 3, whose VF2 layout passes pick a low-error placement on the device
(ambiguity A8); dynamical decoupling can be switched on for hardware runs.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass
class Backend:
    spec: str
    backend: Any  # a Qiskit BackendV2
    is_hardware: bool

    @property
    def name(self) -> str:
        return self.spec


def get_backend(spec: str = "ideal", seed: int | None = None) -> Backend:
    from qiskit_aer import AerSimulator

    if spec == "ideal":
        return Backend(spec, AerSimulator(seed_simulator=seed), False)
    if spec.startswith("noisy:"):
        from qiskit_ibm_runtime import fake_provider

        name = spec.split(":", 1)[1]
        try:
            fake = getattr(fake_provider, name)()
        except AttributeError as exc:
            raise ValueError(f"unknown fake backend {name!r}") from exc
        return Backend(spec, AerSimulator.from_backend(fake, seed_simulator=seed), False)
    if spec.startswith("ibm:"):
        from qshrink.ibm import get_service

        return Backend(spec, get_service().backend(spec.split(":", 1)[1]), True)
    raise ValueError(f"unknown backend spec {spec!r} (use ideal, noisy:<Fake>, ibm:<name>)")


def transpile_for(backend: Backend, circuit, seed: int | None = None):
    from qiskit.transpiler import generate_preset_pass_manager

    pm = generate_preset_pass_manager(optimization_level=3, backend=backend.backend,
                                      seed_transpiler=seed)
    return pm.run(circuit)


def calibration_info(backend: Backend) -> dict:
    """Metadata to log with every run (calibration time for hardware / fake snapshots)."""
    b = backend.backend
    info: dict[str, Any] = {"backend": backend.spec, "num_qubits": getattr(b, "num_qubits", None)}
    try:
        props = b.properties()
        if props is not None and getattr(props, "last_update_date", None) is not None:
            info["calibration_time"] = str(props.last_update_date)
    except Exception:  # noqa: BLE001 - simulators have no properties
        pass
    return info
