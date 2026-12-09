"""T0.4: check IBM Quantum access and list the backends available to your account.

One-time setup (run in a Python shell, NEVER commit the token):

    from qiskit_ibm_runtime import QiskitRuntimeService
    QiskitRuntimeService.save_account(token="<your API key>", channel="ibm_quantum_platform",
                                      set_as_default=True)

The token is stored in ~/.qiskit/qiskit-ibm.json, outside this repository.
Then run:  python scripts/check_ibm_access.py
"""

from __future__ import annotations

import sys


def main() -> int:
    from qshrink.ibm import get_service, instance_name

    try:
        service = get_service()
    except Exception as exc:  # noqa: BLE001 - report any account/config problem plainly
        print(f"Could not open IBM Quantum instance {instance_name()!r}: {exc}")
        print("Save an account first (see this script's docstring), or check the instance name.")
        return 1

    print(f"Using instance: {instance_name()}")
    backends = service.backends(simulator=False, operational=True)
    print(f"{len(backends)} operational QPU backend(s):")
    for b in sorted(backends, key=lambda b: b.status().pending_jobs):
        status = b.status()
        print(f"  {b.name:<20} {b.num_qubits:>4} qubits   pending jobs: {status.pending_jobs}")

    try:
        usage = service.usage()
        print("\nUsage / QPU budget:", usage)
    except Exception as exc:  # noqa: BLE001 - usage endpoint is not available on every plan
        print(f"\nCould not read usage ({exc}); check the budget at quantum.cloud.ibm.com.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
