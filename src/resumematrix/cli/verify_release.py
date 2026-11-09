"""``verify-release`` — full release gate for P019 ResumeMatrix (T011).

Runs, in order, and summarises:

1. ``pytest -q`` (full Python suite, including ``tests/regression``);
2. ``verify-s0`` (full 168-case matrix + ``--runs`` repeat-hash gate);
3. UI tests (``npm run test`` in ``ui/``) and UI build
   (``npm run build`` in ``ui/``) — skipped only with ``--skip-ui``;
4. a hash check: the three canonical hashes in
   ``artifacts/s0/S0_METRICS.json`` must equal the frozen S0 hashes
   and the S0 verdict must be PASS.

Exit code 0 means every non-skipped step passed; any failure (or a
missing tool / unreadable artifact) exits non-zero. Step output is
captured; on failure the last lines of the failing step are printed
so the cause is visible without re-running. The command never
modifies contracts, fixtures or golden labels — ``verify-s0`` only
rewrites the derived ``artifacts/s0`` files with identical content.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

# Frozen S0 canonical hashes (artifacts/s0/S0_METRICS.json, T003).
# verify-release fails if the integrated build reproduces different
# hashes — a hash change means the matrix, the Oracle comparison or
# the witnesses changed and must be investigated, not re-baselined.
EXPECTED_HASHES = {
    "compatibility_matrix_sha256":
        "8ea8cceaa257bccf81d62c598c7a0a336a2646d8ef8c433d12b95c13970a2d75",
    "oracle_comparison_sha256":
        "e53dfb7f8eb8dfb778c9203aa06f4f109d0874869f5741b8476076fbe4c170c4",
    "migration_witnesses_sha256":
        "37243bcd7abe60c21068b96f55b8d6fd8c45744545ff2e8811c8e3a3c953fc91",
}

STEP_TIMEOUT_SECONDS = 900


@dataclass
class StepResult:
    name: str
    ok: bool
    detail: str
    seconds: float = 0.0
    exit_code: int | None = None
    skipped: bool = False
    tail: str = ""


def _tail(text: str, lines: int = 25) -> str:
    rows = (text or "").strip().splitlines()
    return "\n".join(rows[-lines:])


def _run_step(name: str, argv: list[str], cwd: Path,
              timeout: int = STEP_TIMEOUT_SECONDS) -> StepResult:
    """Run one gate step as a subprocess. Missing binary = failed step."""
    started = time.monotonic()
    if not argv or shutil.which(argv[0]) is None:
        return StepResult(name=name, ok=False,
                          detail=f"command not found: {argv[0] if argv else '(empty)'}",
                          seconds=time.monotonic() - started, exit_code=None)
    try:
        proc = subprocess.run(argv, cwd=str(cwd), capture_output=True,
                              text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return StepResult(name=name, ok=False,
                          detail=f"timed out after {timeout}s",
                          seconds=time.monotonic() - started, exit_code=None)
    except OSError as exc:
        return StepResult(name=name, ok=False, detail=f"could not run: {exc}",
                          seconds=time.monotonic() - started, exit_code=None)
    combined = (proc.stdout or "") + (proc.stderr or "")
    ok = proc.returncode == 0
    return StepResult(
        name=name, ok=ok,
        detail=f"exit {proc.returncode}",
        seconds=time.monotonic() - started,
        exit_code=proc.returncode,
        tail="" if ok else _tail(combined))


def check_hashes(metrics_path: Path) -> StepResult:
    """Compare the frozen hashes in S0_METRICS.json with EXPECTED_HASHES."""
    started = time.monotonic()
    try:
        metrics = json.loads(metrics_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return StepResult(name="hash-check", ok=False,
                          detail=f"cannot read {metrics_path}: {exc}",
                          seconds=time.monotonic() - started)
    hashes = (metrics.get("gates", {}).get("repeat_hash", {})
              .get("hashes", {}))
    problems = []
    for key, expected in EXPECTED_HASHES.items():
        got = hashes.get(key)
        if got != expected:
            problems.append(f"{key}: got {got!r}, expected {expected!r}")
    if metrics.get("verdict") != "PASS":
        problems.append(f"S0 verdict is {metrics.get('verdict')!r}, expected 'PASS'")
    if metrics.get("label_match") != 168 or metrics.get("label_mismatch") != 0:
        problems.append(
            f"label match {metrics.get('label_match')}/"
            f"{metrics.get('total_cases')} "
            f"(mismatch {metrics.get('label_mismatch')})")
    ok = not problems
    return StepResult(
        name="hash-check", ok=ok,
        detail="three canonical hashes match the frozen S0 hashes; "
               "verdict PASS; 168/168 labels" if ok else "; ".join(problems),
        seconds=time.monotonic() - started)


def run_release_gate(root: Path, runs: int = 100,
                     skip_ui: bool = False) -> list[StepResult]:
    """Run every gate step. Returns one StepResult per step, in order."""
    python = sys.executable
    steps: list[StepResult] = []
    steps.append(_run_step(
        "pytest", [python, "-m", "pytest", "-q"], cwd=root))
    steps.append(_run_step(
        "verify-s0",
        [python, "-m", "resumematrix.cli", "verify-s0",
         "--runs", str(runs)],
        cwd=root))
    if skip_ui:
        steps.append(StepResult(name="ui-tests", ok=True, skipped=True,
                                detail="skipped (--skip-ui)"))
        steps.append(StepResult(name="ui-build", ok=True, skipped=True,
                                detail="skipped (--skip-ui)"))
    else:
        ui_dir = root / "ui"
        steps.append(_run_step("ui-tests", ["npm", "run", "test"],
                               cwd=ui_dir))
        steps.append(_run_step("ui-build", ["npm", "run", "build"],
                               cwd=ui_dir))
    steps.append(check_hashes(root / "artifacts" / "s0" / "S0_METRICS.json"))
    return steps


def format_summary(steps: list[StepResult]) -> str:
    lines = ["verify-release: release gate summary",
             "",
             "| Step | Result | Time | Detail |",
             "|---|---|---|---|"]
    for step in steps:
        result = "SKIPPED" if step.skipped else ("PASS" if step.ok else "FAIL")
        lines.append(f"| {step.name} | {result} | {step.seconds:.1f}s | "
                     f"{step.detail} |")
    lines.append("")
    failed = [s for s in steps if not s.ok and not s.skipped]
    if failed:
        lines.append("## Failing step output (tail)")
        lines.append("")
        for step in failed:
            lines.append(f"### {step.name}")
            lines.append("")
            lines.append("```")
            lines.append(step.tail or "(no output captured)")
            lines.append("```")
            lines.append("")
    verdict = "PASS" if not failed else "FAIL"
    lines.append(f"## Verdict: {verdict}")
    return "\n".join(lines)


def cmd_verify_release(args) -> int:
    root = Path(__file__).resolve().parents[3]
    steps = run_release_gate(root, runs=getattr(args, "runs", 100),
                             skip_ui=getattr(args, "skip_ui", False))
    print(format_summary(steps))
    failed = [s for s in steps if not s.ok and not s.skipped]
    return 0 if not failed else 1


def register_subcommands(subparsers) -> None:
    """Add the T011 ``verify-release`` subcommand to the shared CLI."""
    p_release = subparsers.add_parser(
        "verify-release",
        help="full release gate: pytest + verify-s0 (100-run repeat) + "
             "UI tests/build + frozen-hash check (exit 0 only if all pass)")
    p_release.add_argument("--runs", type=int, default=100,
                           help="repeat runs for the verify-s0 hash gate "
                                "(default: 100)")
    p_release.add_argument("--skip-ui", action="store_true",
                           help="skip the UI test/build steps "
                                "(reported as SKIPPED, not PASS)")
    p_release.set_defaults(func=cmd_verify_release)
