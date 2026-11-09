"""Entry point for ``python -m resumematrix.cli``.

The package ``resumematrix.cli`` holds the S0 commands
(validate-fixtures / verify-s0 / repeat-s0, T002/T003) plus the T010
batch commands (run-matrix / export-report / list-runs /
init-workspace). This module only forwards to :func:`resumematrix.cli.main`.
"""

from __future__ import annotations

import sys

from . import main

if __name__ == "__main__":
    sys.exit(main())
