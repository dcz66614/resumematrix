"""Minimal new-version resume engine for P019 S0 (T003).

Stdlib only. Never imports the Oracle (``oracle/``).
"""

from .engine import resume_new

__all__ = ["resume_new"]
__version__ = "1.0.0"
