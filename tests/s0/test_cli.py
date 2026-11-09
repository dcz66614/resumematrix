"""CLI acceptance tests (T003): the three gate commands, end to end."""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ARTIFACTS = ROOT / "artifacts" / "s0"


def _run(*args):
    proc = subprocess.run(
        [sys.executable, "-m", "resumematrix.cli", *args],
        cwd=ROOT, capture_output=True, text=True, timeout=300)
    return proc


def test_cli_validate_fixtures_exit_0():
    proc = _run("validate-fixtures", "--path", "fixtures/s0")
    assert proc.returncode == 0, proc.stderr
    assert "validate-fixtures: OK" in proc.stdout


def test_cli_verify_s0_exit_0_and_artifacts_pass():
    proc = _run("verify-s0")
    assert proc.returncode == 0, proc.stderr + proc.stdout
    assert "verify-s0: PASS" in proc.stdout
    for name in ("RESUME_ORACLE_REPORT.json", "COMPATIBILITY_MATRIX.json",
                 "S0_METRICS.json", "REPEAT_HASHES.json", "S0_VERDICT.md"):
        assert (ARTIFACTS / name).is_file(), name
    metrics = json.loads((ARTIFACTS / "S0_METRICS.json").read_text())
    assert metrics["verdict"] == "PASS"
    assert all(g["passed"] for g in metrics["gates"].values())
    assert "## Verdict: PASS" in (ARTIFACTS / "S0_VERDICT.md").read_text()
    repeat = json.loads((ARTIFACTS / "REPEAT_HASHES.json").read_text())
    assert repeat["runs"] == 100
    assert repeat["all_identical"] is True


def test_cli_repeat_s0_exit_0():
    proc = _run("repeat-s0", "--runs", "100")
    assert proc.returncode == 0, proc.stderr + proc.stdout
    assert "all_identical=True" in proc.stdout
