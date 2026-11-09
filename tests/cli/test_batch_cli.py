"""T010 batch CLI tests: run-matrix / export-report / list-runs /
init-workspace, plus legacy-command regression (the T002/T003
commands must keep working after the cli.py -> cli/ package move).

All tests are end to end through ``python -m resumematrix.cli``
with tmp dirs / tmp SQLite files; nothing touches the real
``artifacts/s0`` or any committed database file.
"""

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]

S0_HASHES = {
    "compatibility_matrix_sha256":
        "8ea8cceaa257bccf81d62c598c7a0a336a2646d8ef8c433d12b95c13970a2d75",
    "oracle_comparison_sha256":
        "e53dfb7f8eb8",
    "migration_witnesses_sha256":
        "37243bcd7abe",
}


def _run(*args, **kwargs):
    return subprocess.run(
        [sys.executable, "-m", "resumematrix.cli", *args],
        cwd=ROOT, capture_output=True, text=True, timeout=120, **kwargs)


def _sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


# --- run-matrix -------------------------------------------------------

def test_run_matrix_writes_json_and_md_and_passes(tmp_path):
    out = tmp_path / "exp"
    proc = _run("run-matrix", "--out", str(out), "--run-id", "t010-001")
    assert proc.returncode == 0, proc.stderr + proc.stdout
    assert "run-matrix: PASS" in proc.stdout
    assert "168" in proc.stdout and "match 168/168" in proc.stdout
    assert "determinism 2 runs identical=True" in proc.stdout
    json_path = out / "report-t010-001.json"
    md_path = out / "report-t010-001.md"
    assert json_path.is_file() and md_path.is_file()
    report = json.loads(json_path.read_text(encoding="utf-8"))
    assert report["verdict"] == "PASS"
    assert report["total_cases"] == 168
    assert report["counts"] == {
        "COMPATIBLE": 72, "MIGRATION_REQUIRED": 48,
        "INCOMPATIBLE": 48, "UNVERIFIABLE": 0,
        "match": 168, "mismatch": 0}
    assert report["hashes"]["compatibility_matrix_sha256"] == \
        S0_HASHES["compatibility_matrix_sha256"]
    assert report["hashes"]["oracle_comparison_sha256"].startswith(
        S0_HASHES["oracle_comparison_sha256"])
    assert report["hashes"]["migration_witnesses_sha256"].startswith(
        S0_HASHES["migration_witnesses_sha256"])
    assert report["determinism"]["runs"] == 2
    assert report["determinism"]["all_identical"] is True
    assert report["matrix"]["cases"][0]["case_id"] == \
        "CASE-CP-G01-P01-M01"
    assert len(report["migration_witnesses"]["witnesses"]) == 48
    assert report["oracle_comparison"] is not None
    assert len(report["oracle_comparison"]["cases"]) == 168
    md = md_path.read_text(encoding="utf-8")
    assert "USER_VALUE_NOT_MEASURED" in md
    assert "## Verdict: PASS" in md
    assert "8ea8cceaa257" in md


def test_run_matrix_report_marks_user_value_not_measured(tmp_path):
    out = tmp_path / "exp"
    proc = _run("run-matrix", "--out", str(out), "--run-id", "t010-002")
    assert proc.returncode == 0, proc.stderr
    report = json.loads((out / "report-t010-002.json").read_text())
    assert any("USER_VALUE_NOT_MEASURED" in n for n in report["notes"])
    md = (out / "report-t010-002.md").read_text()
    assert "USER_VALUE_NOT_MEASURED" in md


def test_run_matrix_repeat_export_byte_identical(tmp_path):
    out1, out2 = tmp_path / "a", tmp_path / "b"
    assert _run("run-matrix", "--out", str(out1), "--run-id", "t010-003").returncode == 0
    assert _run("run-matrix", "--out", str(out2), "--run-id", "t010-003").returncode == 0
    assert _sha(out1 / "report-t010-003.json") == _sha(out2 / "report-t010-003.json")
    assert _sha(out1 / "report-t010-003.md") == _sha(out2 / "report-t010-003.md")


def test_run_matrix_stdout_mode(tmp_path):
    proc = _run("run-matrix", "--run-id", "t010-004")
    assert proc.returncode == 0, proc.stderr
    # The JSON report goes to stdout (clean byte stream); the
    # one-line summary goes to stderr.
    report = json.loads(proc.stdout)
    assert report["verdict"] == "PASS"
    assert report["run_id"] == "t010-004"
    assert "run-matrix: PASS" in proc.stderr


def test_run_matrix_format_json_only(tmp_path):
    out = tmp_path / "exp"
    proc = _run("run-matrix", "--out", str(out), "--run-id", "t010-005",
                "--format", "json")
    assert proc.returncode == 0, proc.stderr
    assert (out / "report-t010-005.json").is_file()
    assert not (out / "report-t010-005.md").exists()


def test_run_matrix_bad_fixtures_exit_nonzero(tmp_path):
    proc = _run("run-matrix", "--fixtures", str(tmp_path / "nope"),
                "--out", str(tmp_path / "exp"))
    assert proc.returncode != 0
    assert "fixtures directory not found" in proc.stderr


def test_run_matrix_bad_run_id_exit_nonzero(tmp_path):
    proc = _run("run-matrix", "--out", str(tmp_path / "exp"),
                "--run-id", "../evil")
    assert proc.returncode != 0
    assert "run_id" in proc.stderr


def test_run_matrix_db_without_workspace_exit_nonzero(tmp_path):
    proc = _run("run-matrix", "--db", str(tmp_path / "r.sqlite3"),
                "--out", str(tmp_path / "exp"))
    assert proc.returncode != 0
    assert "--db needs --workspace" in proc.stderr


# --- repository round trip --------------------------------------------

def _seeded_db(tmp_path):
    db = tmp_path / "repo.sqlite3"
    proc = _run("init-workspace", "--db", str(db), "--workspace", "ws-t010")
    assert proc.returncode == 0, proc.stderr + proc.stdout
    assert "checkpoints 24" in proc.stdout
    assert "mutation_cases 144" in proc.stdout
    return db


def test_init_workspace_then_run_matrix_list_export(tmp_path):
    db = _seeded_db(tmp_path)
    out = tmp_path / "exp"
    proc = _run("run-matrix", "--db", str(db), "--workspace", "ws-t010",
                "--run-id", "batch-001", "--out", str(out))
    assert proc.returncode == 0, proc.stderr + proc.stdout
    assert "stored run 'batch-001'" in proc.stdout

    listed = _run("list-runs", "--db", str(db), "--format", "json")
    assert listed.returncode == 0, listed.stderr
    runs = json.loads(listed.stdout)["runs"]
    assert [r["run_id"] for r in runs] == ["batch-001"]
    assert runs[0]["status"] == "PASS"
    assert runs[0]["matrix_sha256"] == \
        S0_HASHES["compatibility_matrix_sha256"]

    exp1, exp2 = tmp_path / "e1", tmp_path / "e2"
    assert _run("export-report", "--db", str(db), "--run-id", "batch-001",
                "--out", str(exp1)).returncode == 0
    assert _run("export-report", "--db", str(db), "--run-id", "batch-001",
                "--out", str(exp2)).returncode == 0
    assert _sha(exp1 / "report-batch-001.json") == _sha(exp2 / "report-batch-001.json")
    assert _sha(exp1 / "report-batch-001.md") == _sha(exp2 / "report-batch-001.md")
    report = json.loads((exp1 / "report-batch-001.json").read_text())
    assert report["verdict"] == "PASS"
    assert report["source"] == "repository:batch-001"
    assert report["oracle_comparison"] is None
    assert "not the oracle comparison" in report["oracle_comparison_note"]
    assert report["hashes"]["compatibility_matrix_sha256"] == \
        S0_HASHES["compatibility_matrix_sha256"]

    # The export index in the repository records both exports.
    from resumematrix.repository import Repository
    with Repository(db) as repo:
        exports = repo.list_exports("ws-t010")
    assert {e["filename"] for e in exports} == {
        "report-batch-001.json", "report-batch-001.md"}
    assert all(e["bytes"] > 0 and len(e["sha256"]) == 64 for e in exports)


def test_run_matrix_create_workspace_flag(tmp_path):
    db = tmp_path / "repo.sqlite3"
    out = tmp_path / "exp"
    proc = _run("run-matrix", "--db", str(db), "--workspace", "ws-new",
                "--run-id", "batch-001", "--out", str(out),
                "--create-workspace")
    assert proc.returncode == 0, proc.stderr + proc.stdout
    assert "stored run 'batch-001'" in proc.stdout


def test_duplicate_run_id_fails_cleanly_without_files(tmp_path):
    db = _seeded_db(tmp_path)
    out = tmp_path / "exp"
    assert _run("run-matrix", "--db", str(db), "--workspace", "ws-t010",
                "--run-id", "batch-001", "--out", str(out)).returncode == 0
    out2 = tmp_path / "exp2"
    proc = _run("run-matrix", "--db", str(db), "--workspace", "ws-t010",
                "--run-id", "batch-001", "--out", str(out2))
    assert proc.returncode != 0
    assert "already exists" in proc.stderr
    assert "Traceback" not in proc.stderr
    assert not out2.exists()


def test_init_workspace_duplicate_fails(tmp_path):
    db = _seeded_db(tmp_path)
    proc = _run("init-workspace", "--db", str(db), "--workspace", "ws-t010")
    assert proc.returncode != 0
    assert "already exists" in proc.stderr


def test_export_unknown_run_exit_nonzero(tmp_path):
    db = _seeded_db(tmp_path)
    proc = _run("export-report", "--db", str(db), "--run-id", "nope",
                "--out", str(tmp_path / "e"))
    assert proc.returncode != 0
    assert "no run 'nope'" in proc.stderr


def test_list_runs_missing_db_exit_nonzero(tmp_path):
    proc = _run("list-runs", "--db", str(tmp_path / "nope.sqlite3"))
    assert proc.returncode != 0
    assert "database file not found" in proc.stderr


def test_list_runs_unknown_workspace_exit_nonzero(tmp_path):
    db = _seeded_db(tmp_path)
    proc = _run("list-runs", "--db", str(db), "--workspace", "nope")
    assert proc.returncode != 0
    assert "no workspace 'nope'" in proc.stderr


def test_list_runs_empty_db(tmp_path):
    db = tmp_path / "empty.sqlite3"
    proc = _run("init-workspace", "--db", str(db), "--workspace", "ws-e")
    assert proc.returncode == 0, proc.stderr
    proc = _run("list-runs", "--db", str(db))
    assert proc.returncode == 0, proc.stderr
    assert "no runs stored" in proc.stdout


# --- legacy regression (cli.py -> cli/ package move) -------------------

def test_default_dirs_point_at_repo_root():
    # Regression guard for the T010 cli.py -> cli/ package move:
    # _default_dirs() must still resolve to the repository root
    # (one level deeper than before), or verify-s0 / repeat-s0
    # silently look for fixtures under src/fixtures/s0.
    from resumematrix import cli as cli_mod
    fixtures_dir, out_dir = cli_mod._default_dirs()
    assert (fixtures_dir / "CHECKPOINT_GOLDENS.json").is_file()
    assert out_dir == ROOT / "artifacts" / "s0"


def test_legacy_validate_fixtures_still_works():
    proc = _run("validate-fixtures", "--path", "fixtures/s0")
    assert proc.returncode == 0, proc.stderr
    assert "validate-fixtures: OK" in proc.stdout


def test_legacy_cli_names_still_importable():
    from resumematrix import cli as cli_mod
    for name in ("run_matrix_data", "run_matrix", "canonical_sha256",
                 "canonical_bytes", "compute_metrics", "build_new_contracts",
                 "apply_witness", "cmd_validate_fixtures", "main"):
        assert hasattr(cli_mod, name), name


def test_help_lists_all_seven_commands():
    proc = _run("--help")
    assert proc.returncode == 0, proc.stderr
    for cmd in ("validate-fixtures", "verify-s0", "repeat-s0",
                "run-matrix", "export-report", "list-runs",
                "init-workspace"):
        assert cmd in proc.stdout, cmd


def test_help_for_new_commands():
    for cmd in ("run-matrix", "export-report", "list-runs", "init-workspace"):
        proc = _run(cmd, "--help")
        assert proc.returncode == 0, proc.stderr
