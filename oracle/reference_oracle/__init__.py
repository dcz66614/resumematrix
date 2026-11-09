"""Independent Python Reference Oracle for P019 ResumeMatrix (T003).

Stdlib only. Never imports production engine code (``src/``).
"""

from .oracle import resume_old

__all__ = ["resume_old"]
__version__ = "1.0.0"
