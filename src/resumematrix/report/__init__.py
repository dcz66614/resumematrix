"""P019 T010 -- Batch report building and rendering.

Pure functions of their inputs: the same stored run or the same
fixture directory always renders byte-identical JSON and Markdown.
See ``report.py``.
"""

from __future__ import annotations

from .report import (
    CONTRACT_VERSION,
    REPORT_KIND,
    REPORT_VERSION,
    batch_gates,
    build_report,
    pretty_text,
    render_json,
    render_markdown,
    report_filenames,
    sha256_hex,
)

__all__ = [
    "CONTRACT_VERSION",
    "REPORT_KIND",
    "REPORT_VERSION",
    "batch_gates",
    "build_report",
    "pretty_text",
    "render_json",
    "render_markdown",
    "report_filenames",
    "sha256_hex",
]
