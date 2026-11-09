"""T011 regression: ``verify-release`` gate behaviour (unit level).

These tests exercise the gate helpers with trivial commands and
synthetic metrics files — they never invoke the full gate itself
(that would recurse: the gate runs pytest, which runs this file).
The full gate is exercised by the T011 acceptance run and recorded
in the handoff TEST_LOGS.
"""
import json
import sys
from pathlib import Path

from resumematrix.cli import verify_release as vr


def test_run_step_success_and_failure(tmp_path):
    ok = vr._run_step("ok-step", [sys.executable, "-c", "print('hi')"],
                      cwd=tmp_path)
    assert ok.ok is True
    assert ok.exit_code == 0
    failed = vr._run_step(
        "bad-step",
        [sys.executable, "-c",
         "import sys; print('boom', file=sys.stderr); raise SystemExit(3)"],
        cwd=tmp_path)
    assert failed.ok is False
    assert failed.exit_code == 3
    assert "boom" in failed.tail


def test_run_step_missing_binary_is_a_failure_not_a_crash(tmp_path):
    result = vr._run_step("nope", ["definitely-not-a-real-binary-xyz"],
                          cwd=tmp_path)
    assert result.ok is False
    assert "not found" in result.detail


def test_check_hashes_pass_and_fail(tmp_path):
    good = {
        "verdict": "PASS", "label_match": 168, "label_mismatch": 0,
        "total_cases": 168,
        "gates": {"repeat_hash": {"hashes": dict(vr.EXPECTED_HASHES)}},
    }
    path = tmp_path / "S0_METRICS.json"
    path.write_text(json.dumps(good), encoding="utf-8")
    assert vr.check_hashes(path).ok is True

    bad = json.loads(json.dumps(good))
    bad["gates"]["repeat_hash"]["hashes"][
        "compatibility_matrix_sha256"] = "0" * 64
    path.write_text(json.dumps(bad), encoding="utf-8")
    result = vr.check_hashes(path)
    assert result.ok is False
    assert "compatibility_matrix_sha256" in result.detail

    missing = vr.check_hashes(tmp_path / "no-such-file.json")
    assert missing.ok is False

    failing_verdict = json.loads(json.dumps(good))
    failing_verdict["verdict"] = "FAIL"
    path.write_text(json.dumps(failing_verdict), encoding="utf-8")
    assert vr.check_hashes(path).ok is False


def test_format_summary_marks_skipped_and_failed():
    steps = [
        vr.StepResult(name="pytest", ok=True, detail="exit 0",
                      seconds=1.0),
        vr.StepResult(name="ui-tests", ok=True, skipped=True,
                      detail="skipped (--skip-ui)", seconds=0.0),
        vr.StepResult(name="hash-check", ok=False, detail="hash mismatch",
                      seconds=0.1, tail="hash mismatch detail"),
    ]
    text = vr.format_summary(steps)
    assert "| pytest | PASS |" in text
    assert "| ui-tests | SKIPPED |" in text
    assert "| hash-check | FAIL |" in text
    assert "## Verdict: FAIL" in text
    assert "hash mismatch detail" in text


def test_verify_release_is_registered():
    import argparse

    from resumematrix.cli import main as _main  # noqa: F401  (import check)
    parser = argparse.ArgumentParser(prog="resumematrix.cli")
    sub = parser.add_subparsers(dest="command", required=True)
    vr.register_subcommands(sub)
    args = parser.parse_args(["verify-release", "--runs", "2"])
    assert args.command == "verify-release"
    assert args.runs == 2
    assert args.skip_ui is False
    assert callable(args.func)
