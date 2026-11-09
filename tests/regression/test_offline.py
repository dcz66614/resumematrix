"""T011 regression: offline / local-only boundary (test wrapper).

The scan logic lives in ``offline_scan.py`` (same directory, runnable
standalone for the report); this module asserts it finds nothing.
"""
from pathlib import Path

from tests.regression import offline_scan


def test_offline_scan_finds_nothing():
    findings = offline_scan.scan()
    assert findings == [], (
        "offline scan findings (see tests/regression/offline_scan.py): "
        + "; ".join(f"{check} {path}:{line} {text}"
                    for check, path, line, text in findings))


def test_vite_binds_loopback_only():
    vite = Path(offline_scan.ROOT) / "ui" / "vite.config.ts"
    text = vite.read_text(encoding="utf-8")
    assert "host: '127.0.0.1'" in text
    assert "0.0.0.0" not in text


def test_ui_fetches_are_relative_only():
    """The UI only fetches same-origin ``/data/...`` JSON; there is
    no absolute-URL fetch anywhere in ``ui/src``."""
    import re

    for path in sorted((offline_scan.ROOT / "ui" / "src").rglob("*.ts*")):
        text = path.read_text(encoding="utf-8", errors="replace")
        assert not re.search(r"fetch\(\s*[\"']https?://", text), path
        for url in re.findall(r"fetch\(\s*[\"']([^\"']+)[\"']", text):
            assert url.startswith("/data/"), (path, url)
