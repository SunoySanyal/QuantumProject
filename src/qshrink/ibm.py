"""Access to IBM Quantum hardware through one fixed instance.

All hardware code should get its service from :func:`get_service` so every job runs on, and is
billed to, the same instance. The default is the course instance ``ISYE-4962-dedicated``
(on-prem backend ``ibm_rensselaer``). The plain ``ISYE-4962`` instance has no backends and a
1-second allocation, so it is not used. Set the environment variable ``QSHRINK_IBM_INSTANCE``
(instance name or CRN) to use another one.

The API key itself is never handled here: it comes from the account saved with
``QiskitRuntimeService.save_account`` in ``~/.qiskit/qiskit-ibm.json``.
"""

from __future__ import annotations

import os
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from qiskit_ibm_runtime import QiskitRuntimeService

DEFAULT_INSTANCE = "ISYE-4962-dedicated"


def instance_name() -> str:
    """Return ``$QSHRINK_IBM_INSTANCE`` if set, else :data:`DEFAULT_INSTANCE`."""
    return os.environ.get("QSHRINK_IBM_INSTANCE", DEFAULT_INSTANCE)


def get_service() -> QiskitRuntimeService:
    """Return a ``QiskitRuntimeService`` bound to the project's IBM instance."""
    from qiskit_ibm_runtime import QiskitRuntimeService

    return QiskitRuntimeService(instance=instance_name())
