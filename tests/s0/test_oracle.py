"""Oracle independence + correctness tests (T003).

The Oracle must be a separate implementation: stdlib only, no imports
from production code, and its expected paths must agree with the frozen
golden labels (checked here, never fed into the Oracle).
"""
import ast
import copy
import json
import sysconfig
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
from oracle.reference_oracle import resume_old  # noqa: E402


def _load():
    goldens = json.loads((ROOT / "fixtures/s0/CHECKPOINT_GOLDENS.json").read_text())
    labels = json.loads((ROOT / "fixtures/s0/EXPECTED_LABELS.json").read_text())
    return goldens, labels


def _code_without_docstrings(path):
    """Source with module/function/class docstrings removed, so the
    independence check looks at code, not prose (docstrings may name
    the contract ``resumematrix/v1`` or the other side for context)."""
    tree = ast.parse(path.read_text())
    doc_lines = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef,
                             ast.ClassDef)):
            body = node.body
            if body and isinstance(body[0], ast.Expr) and isinstance(
                    body[0].value, ast.Constant) and isinstance(
                    body[0].value.value, str):
                doc_lines.update(range(body[0].lineno, body[0].end_lineno + 1))
    return "\n".join(line for i, line in enumerate(
        path.read_text().splitlines(), start=1) if i not in doc_lines)


def _stdlib_top_modules():
    return set(sysconfig.get_path("stdlib") and
               {p.stem for p in Path(sysconfig.get_path("stdlib")).glob("*.py")})


def test_oracle_imports_only_stdlib_and_self():
    oracle_dir = ROOT / "oracle" / "reference_oracle"
    stdlib = _stdlib_top_modules()
    for path in sorted(oracle_dir.glob("*.py")):
        tree = ast.parse(path.read_text())
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    top = alias.name.split(".")[0]
                    assert top in stdlib or top in ("oracle",), \
                        f"{path.name}: non-stdlib import {alias.name!r}"
            elif isinstance(node, ast.ImportFrom):
                top = (node.module or "").split(".")[0]
                assert top in stdlib or top in ("oracle", ""), \
                    f"{path.name}: non-stdlib import from {node.module!r}"
        code = _code_without_docstrings(path)
        assert "resume_engine_s0" not in code
        assert "resumematrix" not in code
        assert "artifacts" not in code


def test_engine_imports_never_reference_oracle():
    engine_dir = ROOT / "src" / "resume_engine_s0"
    for path in sorted(engine_dir.glob("*.py")):
        code = _code_without_docstrings(path)
        assert "oracle" not in code, f"{path.name} references the oracle"


def test_oracle_paths_match_frozen_expected_paths_all_24():
    goldens, labels = _load()
    graphs = {g["graph_id"]: g for g in goldens["graphs"]}
    expected = {}
    for item in labels["labels"]:
        expected.setdefault(item["checkpoint_id"], item["expected_old_path"])
    for cp in goldens["checkpoints"]:
        trace = resume_old(cp, graphs[cp["graph_id"]], goldens["tool_contracts"])
        assert trace["status"] == "ok", cp["checkpoint_id"]
        assert trace["node_path"] == expected[cp["checkpoint_id"]], \
            cp["checkpoint_id"]


def test_oracle_false_branch_synthetic_not_golden_covered():
    """G02 false branch exists in the graph but no golden checkpoint
    exercises it (all golden `approved` are true). Cover it with a
    synthetic checkpoint copy: approved=False must route to terminal."""
    goldens, _ = _load()
    graphs = {g["graph_id"]: g for g in goldens["graphs"]}
    cp = next(c for c in goldens["checkpoints"]
              if c["checkpoint_id"] == "CP-G02-P01")
    synth = copy.deepcopy(cp)
    synth["state"]["approved"] = False
    trace = resume_old(synth, graphs["G02-conditional"], goldens["tool_contracts"])
    assert trace["status"] == "ok"
    assert trace["node_path"] == ["check.approved", "terminal"]
    # AFTER_NODE with approved=False: resume starts at the false successor.
    synth2 = copy.deepcopy(cp)
    synth2["checkpoint_id"] = "CP-G02-P02"
    synth2["paused_at"] = "AFTER_NODE"
    synth2["paused_node_id"] = "check.approved"
    synth2["completed_path"] = ["start", "prepare", "check.approved"]
    synth2["state"]["approved"] = False
    trace2 = resume_old(synth2, graphs["G02-conditional"], goldens["tool_contracts"])
    assert trace2["status"] == "ok"
    assert trace2["node_path"] == ["terminal"]


def test_oracle_event_sequence_shape():
    goldens, _ = _load()
    graphs = {g["graph_id"]: g for g in goldens["graphs"]}
    cp = next(c for c in goldens["checkpoints"]
              if c["checkpoint_id"] == "CP-G01-P04")
    trace = resume_old(cp, graphs["G01-linear"], goldens["tool_contracts"])
    kinds = [e["event"] for e in trace["events"]]
    assert kinds[0] == "node_enter"
    assert kinds[-1] == "terminal"
    assert set(kinds) <= {"node_enter", "state_read", "state_write",
                          "tool_intent", "terminal"}
    intent = next(e for e in trace["events"] if e["event"] == "tool_intent")
    assert intent["tool_name"] == "lookup"
    assert intent["operation_id"] == "catalog.lookup.v1"
    assert intent["parameters"] == {"key": "synthetic-item-04"}


def test_oracle_unverifiable_on_unknown_node_kind():
    goldens, _ = _load()
    graphs = {g["graph_id"]: g for g in goldens["graphs"]}
    graph = copy.deepcopy(graphs["G01-linear"])
    graph["nodes"][1]["kind"] = "agent_loop"
    cp = next(c for c in goldens["checkpoints"]
              if c["checkpoint_id"] == "CP-G01-P01")
    trace = resume_old(cp, graph, goldens["tool_contracts"])
    assert trace["status"] == "unverifiable"
