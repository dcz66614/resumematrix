"""T012 security tests: loopback serving, path safety, input limits,
no arbitrary code execution, and the synthetic-only store guard.

Scope notes (see docs/SECURITY.md):
- The CLI is a local-operator tool: ``--db`` / ``--out`` / ``--fixtures``
  paths are intentionally operator-supplied. Path safety here means
  *data-derived* paths can never escape: export filenames come only
  from the run_id whitelist (no ``/``, ``..`` or ``\\``), and the
  repository only ever reads the three fixed fixture filenames.
- There is no network server in Python at all; the only servers are
  the Vite dev/preview servers, both loopback-only.
- Nesting depth has NO explicit cap (see test_nesting_depth_fails_loud
  and KNOWN_LIMITATIONS.md): depth ~100 validates, depth ~1500 raises
  RecursionError instead of a clean validation problem. The test pins
  the fail-loud behaviour so a future change can only make it cleaner,
  never silently accept the input.
"""
import copy
import re
import subprocess
import time
import urllib.request

import pytest

from resumematrix import cli as cli_mod
from resumematrix.cli.batch import _check_run_id
from resumematrix.engine import resume_new
from resumematrix.engine.validation import (
    MAX_NODES,
    MAX_STATE_KEYS,
    validate_graph,
    validate_state_schema,
)
from resumematrix.engine.values import value_problems
from resumematrix.report import report_filenames
from resumematrix.repository import RepositoryError, assert_synthetic

ROOT = __import__("pathlib").Path(__file__).resolve().parents[2]
UI_DIR = ROOT / "ui"

# ----------------------------------------------------------------------
# No arbitrary code execution
# ----------------------------------------------------------------------

_CODE_FIELDS = ("code", "expression", "script", "eval", "exec",
                "function", "command", "shell", "source", "lambda")


def _case_setup(s0_data, case_id):
    """(checkpoint, new_graph, new_schema, new_tools, ops, recorded)."""
    goldens, mutations, _ = s0_data
    graphs = {g["graph_id"]: g for g in goldens["graphs"]}
    cps = {c["checkpoint_id"]: c for c in goldens["checkpoints"]}
    case = next(c for c in mutations["mutation_cases"]
                if c["case_id"] == case_id)
    cp = cps[case["checkpoint_id"]]
    old_graph = graphs[cp["graph_id"]]
    new_graph, new_schema, new_tools = cli_mod.build_new_contracts(
        case, cp, old_graph, goldens["state_schema"],
        goldens["tool_contracts"])
    ops = cli_mod.build_node_tool_ops(old_graph, goldens["tool_contracts"])
    recorded = cli_mod.build_recorded_calls(cp, old_graph)
    return cp, new_graph, new_schema, new_tools, ops, recorded


@pytest.mark.parametrize("field", _CODE_FIELDS)
def test_code_like_node_field_is_unverifiable_not_executed(
        field, s0_data, graphs, checkpoints):
    """A node carrying any code-like field resumes as UNVERIFIABLE and
    executes nothing: no mock tool call is recorded, no state is
    written by the walk."""
    cp, new_graph, new_schema, new_tools, ops, recorded = \
        _case_setup(s0_data, "CASE-CP-G01-P01-M01")
    bad = copy.deepcopy(new_graph)
    bad["nodes"][0][field] = "import os; os.system('id')"
    report = validate_graph(bad)
    assert any(p.code == "node_code_field" for p in report.problems)
    trace = resume_new(copy.deepcopy(cp), bad, new_schema, new_tools,
                       ops, copy.deepcopy(recorded))
    assert trace["status"] == "unverifiable"
    assert trace["mock_tool_calls"] == []
    assert trace["events"] == []


def test_node_explicit_unverifiable_is_rejected(s0_data, graphs):
    g = copy.deepcopy(next(iter(graphs.values())))
    g["nodes"][0]["outcome"] = "UNVERIFIABLE"
    report = validate_graph(g)
    assert any(p.code in ("node_explicit_outcome",
                          "node_explicit_unverifiable")
               for p in report.problems)


def test_no_network_or_exec_primitives_in_product_code():
    """No socket/urllib/requests/httpx import and no eval/exec call in
    src/ or oracle/ (the one subprocess use is verify-release running
    the repo's own gate commands as a fixed argv list)."""
    hits = []
    for base in (ROOT / "src", ROOT / "oracle"):
        for path in sorted(base.rglob("*.py")):
            text = path.read_text(encoding="utf-8")
            for pat in (r"^\s*import socket", r"^\s*import urllib",
                        r"^\s*import requests", r"^\s*import httpx",
                        r"\beval\(", r"\bexec\("):
                if re.search(pat, text, re.M):
                    hits.append(f"{path.relative_to(ROOT)}: {pat}")
    assert hits == []


# ----------------------------------------------------------------------
# Loopback-only serving (live check, not just config text)
# ----------------------------------------------------------------------

def test_vite_preview_binds_loopback_only_and_serves():
    """Start the real preview server from the built dist, prove it
    answers on 127.0.0.1, and prove the listening socket is bound to
    127.0.0.1 (not 0.0.0.0)."""
    # Use the actual vite preview server, not a stand-in.
    proc = subprocess.Popen(
        ["npm", "run", "preview", "--", "--port", "4173", "--strictPort"],
        cwd=str(UI_DIR), stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT, text=True)
    try:
        deadline = time.time() + 30
        up = False
        while time.time() < deadline:
            try:
                with urllib.request.urlopen(
                        "http://127.0.0.1:4173/", timeout=2) as resp:
                    assert resp.status == 200
                    up = True
                    break
            except OSError:
                if proc.poll() is not None:
                    pytest.fail("vite preview exited early: "
                                + proc.stdout.read())
                time.sleep(0.5)
        assert up, "vite preview did not answer on 127.0.0.1:4173"
        ss = subprocess.run(["ss", "-tln"], capture_output=True,
                            text=True, timeout=10)
        lines = [ln for ln in ss.stdout.splitlines() if ":4173" in ln]
        assert lines, "no listening socket on :4173 in `ss -tln`"
        assert all("127.0.0.1:4173" in ln for ln in lines), lines
        assert not any("0.0.0.0:4173" in ln for ln in lines), lines
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=10)


def test_vite_dev_config_binds_loopback_only():
    text = (UI_DIR / "vite.config.ts").read_text(encoding="utf-8")
    assert "host: '127.0.0.1'" in text
    assert "0.0.0.0" not in text


# ----------------------------------------------------------------------
# Path safety: data-derived paths can never escape the output dir
# ----------------------------------------------------------------------

@pytest.mark.parametrize("bad", ["../escape", "..\\escape", "a/b", "/abs",
                                 "..", "", "run id", "run;id"])
def test_run_id_rejects_path_characters(bad):
    assert _check_run_id(bad) is not None


@pytest.mark.parametrize("good", ["run-001", "R1", "batch_2026-11-08"])
def test_run_id_accepts_plain_ids(good):
    assert _check_run_id(good) is None


def test_export_filenames_never_contain_separators():
    for run_id in ("run-001", "R1"):
        for name in report_filenames(run_id).values():
            assert "/" not in name and "\\" not in name
            assert ".." not in name
            assert name.startswith(f"report-{run_id}.")


def test_repository_seed_reads_only_fixed_fixture_filenames(tmp_path):
    """seed_workspace_from_fixtures reads exactly the three frozen
    filenames; a directory missing them fails instead of following
    an attacker-supplied name."""
    from resumematrix.repository import Repository, seed_workspace_from_fixtures
    with Repository(tmp_path / "t.sqlite3") as repo:
        repo.create_workspace("ws1", "ws1")
        with pytest.raises(FileNotFoundError):
            seed_workspace_from_fixtures(repo, "ws1", tmp_path)


# ----------------------------------------------------------------------
# Input size limits (frozen bounds actually enforced)
# ----------------------------------------------------------------------

def test_graph_node_count_limit_enforced(graphs):
    g = copy.deepcopy(next(iter(graphs.values())))
    base = copy.deepcopy(g["nodes"][0])
    g["nodes"] = [dict(base, node_id=f"n{i:03d}",
                       semantic_key=f"k{i:03d}")
                  for i in range(MAX_NODES + 1)]
    g["entry_node"] = "n000"
    report = validate_graph(g)
    assert any(p.code == "too_many_nodes" for p in report.problems)


def test_state_key_count_limit_enforced():
    schema = {"properties": {f"k{i:03d}": {"type": "string"}
                             for i in range(MAX_STATE_KEYS + 1)}}
    report = validate_state_schema(schema)
    assert any(p.code == "too_many_schema_keys" for p in report.problems)


def test_repository_rejects_oversized_payload():
    payload = {"contract_version": "resumematrix/v1",
               "checkpoint_id": "CP-G01-P01",
               "pad": "x" * 1_000_001}
    with pytest.raises(RepositoryError):
        assert_synthetic(payload, fixture_kind="checkpoint",
                         fixture_id="CP-G01-P01")


def test_repository_rejects_non_synthetic_payloads():
    for bad in (
            {"contract_version": "resumematrix/v1",
             "checkpoint_id": "CP-G01-P01", "user_id": "u1"},
            {"contract_version": "resumematrix/v1",
             "checkpoint_id": "CP-G01-P01", "email": "a@b.c"},
            {"contract_version": "resumematrix/v1",
             "checkpoint_id": "CP-G01-P01", "api_key": "sk-x"},
            {"contract_version": "other/v9",
             "checkpoint_id": "CP-G01-P01"},
            {"contract_version": "resumematrix/v1",
             "checkpoint_id": "CP-REAL-SESSION-1"},
    ):
        with pytest.raises(RepositoryError):
            assert_synthetic(bad, fixture_kind="checkpoint",
                             fixture_id="CP-G01-P01")


# ----------------------------------------------------------------------
# Nesting depth: no explicit cap -- fails loud, never silently valid
# ----------------------------------------------------------------------

def _nested_schema(depth):
    prop = {"type": "object", "properties": {}}
    cur = prop
    for _ in range(depth):
        nxt = {"type": "object", "properties": {}}
        cur["properties"]["a"] = nxt
        cur = nxt
    return prop


def test_moderate_nesting_validates_cleanly():
    report = validate_state_schema(
        {"properties": {"a": _nested_schema(100)}})
    assert report.valid
    assert value_problems({"a": {}}, {"type": "object",
                                       "properties": {"a": {"type": "object",
                                                            "properties": {}}}},
                           "x") == []


def test_extreme_nesting_fails_loud_not_silent():
    """Depth ~1500 exceeds the interpreter recursion limit: validation
    raises RecursionError instead of returning a clean problem.
    Pinned as fail-loud behaviour (see docs/SECURITY.md §5 and
    KNOWN_LIMITATIONS.md): the input is never silently accepted, but
    there is no explicit MAX_DEPTH yet -- a caller must catch
    RecursionError, and T013 may ask for a depth cap."""
    with pytest.raises(RecursionError):
        validate_state_schema({"properties": {"a": _nested_schema(1500)}})
