"""Minimal S0 CLI for P019 ResumeMatrix (T002).

Only one subcommand exists in this task: ``validate-fixtures``.
It checks the frozen S0 fixture directory for integrity:

- the four fixture JSON files exist and parse;
- 24 checkpoints, 144 mutation cases, 24 control cases;
- checkpoint / case / control IDs are unique and well-formed;
- each of the six mutation classes has exactly 8 COMPATIBLE, 8
  MIGRATION_REQUIRED and 8 INCOMPATIBLE golden labels;
- FIXTURE_MANIFEST.json hashes match the stored files;
- every stored file is in canonical byte form (re-serialising the
  parsed JSON with indent=2, sorted keys, UTF-8, trailing newline
  reproduces the exact stored bytes), so a deterministic re-run of
  the generator reproduces the files byte for byte;
- every checkpoint conforms to the frozen resumematrix/v1 contract
  (mini validator copied here; it does not import any test helper).

Exit code 0 means all checks passed; non-zero means at least one
check failed (errors are printed, one per line).

NOTE (spec contradiction, recorded for the parent agent): the T002
task card says "禁止修改 src/", yet the S0 acceptance command
requires ``resumematrix.cli`` to exist. This task follows the
acceptance command and creates only this minimal CLI entry point --
no engine logic -- and records the contradiction in its report.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

SEED = "P019-RESUMEMATRIX-S0-2026-01"
CONTRACT_VERSION = "resumematrix/v1"
GENERATOR_VERSION = "p019-t002-generator/1.0.0"
# Mutation codes build_new_contracts understands (T011 fail-closed:
# anything else raises ValueError instead of being silently passed
# through as a no-op change).
_KNOWN_MUTATION_CODES = frozenset(
    {"CTRL", "M01", "M02", "M03", "M04", "M05", "M06"})

PAUSE_POSITIONS = {
    "BEFORE_NODE", "AFTER_NODE", "WAITING_APPROVAL",
    "WAITING_TOOL_RESULT", "BEFORE_TOOL_DISPATCH", "AFTER_TOOL_RESULT",
}
MUTATION_CLASSES = {
    "M01_NODE_RENAME", "M02_NODE_DELETE", "M03_STATE_KEY_RENAME",
    "M04_FIELD_TYPE_NARROWING", "M05_TOOL_NAME_CHANGE",
    "M06_PENDING_TOOL_PARAM_CHANGE",
}
EXPECTED_DISTRIBUTION = {"COMPATIBLE": 8, "MIGRATION_REQUIRED": 8, "INCOMPATIBLE": 8}

CP_ID_RE = re.compile(r"^CP-G0[1-4]-P0[1-6]$")
CASE_ID_RE = re.compile(r"^CASE-CP-G0[1-4]-P0[1-6]-M0[1-6]$")
CTRL_ID_RE = re.compile(r"^CTRL-CP-G0[1-4]-P0[1-6]$")
_STATE_KEY_RE = re.compile(r"^[a-z][a-zA-Z0-9_]{0,63}$")
_OP_ID_RE = re.compile(r"^[a-z][a-z0-9_.-]+\.v[0-9]+$")
_SEMVER_RE = re.compile(r"^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$")


def _canonical_text(value) -> str:
    return json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


# --- Mini checkpoint validator (self-contained copy of the T001 rules) ---

def _check_value(value, prop, path, errors):
    ptype = prop.get("type")
    if ptype == "string":
        if not isinstance(value, str):
            errors.append(f"{path}: expected string")
        else:
            if "minLength" in prop and len(value) < prop["minLength"]:
                errors.append(f"{path}: shorter than minLength")
            if "maxLength" in prop and len(value) > prop["maxLength"]:
                errors.append(f"{path}: longer than maxLength")
    elif ptype == "integer":
        if isinstance(value, bool) or not isinstance(value, int):
            errors.append(f"{path}: expected integer, got {value!r}")
        else:
            if "minimum" in prop and value < prop["minimum"]:
                errors.append(f"{path}: below minimum")
            if "maximum" in prop and value > prop["maximum"]:
                errors.append(f"{path}: above maximum")
    elif ptype == "number":
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            errors.append(f"{path}: expected number, got {value!r}")
    elif ptype == "boolean":
        if not isinstance(value, bool):
            errors.append(f"{path}: expected boolean, got {value!r}")
    elif ptype == "object":
        if not isinstance(value, dict):
            errors.append(f"{path}: expected object")
        else:
            for key in prop.get("required", []):
                if key not in value:
                    errors.append(f"{path}: missing required key {key!r}")
            for key, sub in prop.get("properties", {}).items():
                if key in value:
                    _check_value(value[key], sub, f"{path}.{key}", errors)
    elif ptype == "array":
        if not isinstance(value, list):
            errors.append(f"{path}: expected array")
        elif "items" in prop:
            for i, item in enumerate(value):
                _check_value(item, prop["items"], f"{path}[{i}]", errors)
    elif ptype == "null":
        if value is not None:
            errors.append(f"{path}: expected null, got {value!r}")


def validate_checkpoint(checkpoint, graph, state_schema):
    errors = []
    required = ["contract_version", "checkpoint_id", "graph_id", "graph_version",
                "state_schema_version", "paused_at", "paused_node_id",
                "completed_path", "state", "pending_action"]
    for key in required:
        if key not in checkpoint:
            errors.append(f"missing required field {key!r}")
    if set(checkpoint) - set(required) - {"run_id"}:
        errors.append("unexpected top-level fields")
    if checkpoint.get("contract_version") != CONTRACT_VERSION:
        errors.append("contract_version must be resumematrix/v1")
    if not CP_ID_RE.match(checkpoint.get("checkpoint_id", "")):
        errors.append(f"bad checkpoint_id {checkpoint.get('checkpoint_id')!r}")
    if not _SEMVER_RE.match(checkpoint.get("graph_version", "")):
        errors.append("graph_version must be semver")
    if not _SEMVER_RE.match(checkpoint.get("state_schema_version", "")):
        errors.append("state_schema_version must be semver")
    if checkpoint.get("paused_at") not in PAUSE_POSITIONS:
        errors.append(f"bad paused_at {checkpoint.get('paused_at')!r}")
    node_ids = {n["node_id"] for n in graph["nodes"]}
    if checkpoint.get("paused_node_id") not in node_ids:
        errors.append("paused_node_id is not a graph node")
    for node_id in checkpoint.get("completed_path", []):
        if node_id not in node_ids:
            errors.append(f"completed_path entry {node_id!r} is not a graph node")
    props = state_schema.get("properties", {})
    for key in checkpoint.get("state", {}):
        if key not in props:
            errors.append(f"state key {key!r} is not declared in the state schema")
        elif not _STATE_KEY_RE.match(key):
            errors.append(f"state key {key!r} has a bad name")
        else:
            _check_value(checkpoint["state"][key], props[key], f"state.{key}", errors)
    for key in state_schema.get("required", []):
        if key not in checkpoint.get("state", {}):
            errors.append(f"state is missing required key {key!r}")
    pending = checkpoint.get("pending_action")
    if pending is not None:
        kind = pending.get("kind")
        if kind in ("tool_dispatch", "tool_result"):
            if "tool_name" not in pending:
                errors.append(f"pending_action kind {kind!r} requires tool_name")
            if "operation_id" not in pending:
                errors.append(f"pending_action kind {kind!r} requires operation_id")
            elif not _OP_ID_RE.match(pending["operation_id"]):
                errors.append(f"bad operation_id {pending['operation_id']!r}")
            if "approval_key" in pending:
                errors.append(f"pending_action kind {kind!r} must not carry approval_key")
        elif kind == "approval":
            if "approval_key" not in pending:
                errors.append("pending_action kind 'approval' requires approval_key")
            if "tool_name" in pending or "operation_id" in pending:
                errors.append("pending_action kind 'approval' must not carry tool fields")
        elif kind == "none":
            for field in ("tool_name", "operation_id", "parameters", "approval_key"):
                if field in pending:
                    errors.append(f"pending_action kind 'none' must not carry {field}")
        else:
            errors.append(f"bad pending_action kind {kind!r}")
    return errors


# --- validate-fixtures ---

def cmd_validate_fixtures(path: Path) -> int:
    errors = []
    files = {
        "goldens": path / "CHECKPOINT_GOLDENS.json",
        "mutations": path / "MIGRATION_MUTATIONS.json",
        "labels": path / "EXPECTED_LABELS.json",
        "manifest": path / "FIXTURE_MANIFEST.json",
    }
    payloads = {}
    for label, fpath in files.items():
        if not fpath.is_file():
            errors.append(f"missing file: {fpath}")
            continue
        try:
            raw = fpath.read_bytes()
            payloads[label] = json.loads(raw.decode("utf-8"))
        except (ValueError, UnicodeDecodeError) as exc:
            errors.append(f"{fpath.name}: not valid JSON: {exc}")
            continue
        if raw.decode("utf-8") != _canonical_text(payloads[label]):
            errors.append(f"{fpath.name}: not in canonical byte form")
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1

    goldens, mutations, labels_doc, manifest = (
        payloads["goldens"], payloads["mutations"],
        payloads["labels"], payloads["manifest"])

    for name, doc in (("CHECKPOINT_GOLDENS.json", goldens),
                      ("MIGRATION_MUTATIONS.json", mutations),
                      ("EXPECTED_LABELS.json", labels_doc),
                      ("FIXTURE_MANIFEST.json", manifest)):
        if doc.get("seed") != SEED:
            errors.append(f"{name}: seed is not {SEED}")
        if doc.get("contract_version") != CONTRACT_VERSION:
            errors.append(f"{name}: contract_version is not {CONTRACT_VERSION}")
        if doc.get("generator_version") != GENERATOR_VERSION:
            errors.append(f"{name}: generator_version is not {GENERATOR_VERSION}")

    checkpoints = goldens.get("checkpoints", [])
    mutation_cases = mutations.get("mutation_cases", [])
    control_cases = mutations.get("control_cases", [])
    labels = labels_doc.get("labels", [])
    if len(checkpoints) != 24:
        errors.append(f"checkpoints: expected 24, got {len(checkpoints)}")
    if len(mutation_cases) != 144:
        errors.append(f"mutation_cases: expected 144, got {len(mutation_cases)}")
    if len(control_cases) != 24:
        errors.append(f"control_cases: expected 24, got {len(control_cases)}")
    if len(labels) != 168:
        errors.append(f"labels: expected 168, got {len(labels)}")

    cp_ids = [c.get("checkpoint_id") for c in checkpoints]
    if len(set(cp_ids)) != len(cp_ids):
        errors.append("duplicate checkpoint_id")
    for cp_id in cp_ids:
        if not CP_ID_RE.match(cp_id or ""):
            errors.append(f"bad checkpoint_id {cp_id!r}")
    case_ids = [c.get("case_id") for c in mutation_cases]
    if len(set(case_ids)) != len(case_ids):
        errors.append("duplicate mutation case_id")
    for case_id in case_ids:
        if not CASE_ID_RE.match(case_id or ""):
            errors.append(f"bad mutation case_id {case_id!r}")
    ctrl_ids = [c.get("case_id") for c in control_cases]
    if len(set(ctrl_ids)) != len(ctrl_ids):
        errors.append("duplicate control case_id")
    for ctrl_id in ctrl_ids:
        if not CTRL_ID_RE.match(ctrl_id or ""):
            errors.append(f"bad control case_id {ctrl_id!r}")

    # Distribution: each class exactly 8/8/8.
    dist = {}
    for item in labels:
        dist.setdefault(item.get("mutation_class"), {}).setdefault(
            item.get("expected_class"), 0)
        dist[item.get("mutation_class")][item.get("expected_class")] += 1
    for cls in sorted(MUTATION_CLASSES):
        got = dist.get(cls, {})
        want = EXPECTED_DISTRIBUTION
        if {k: got.get(k, 0) for k in want} != want:
            errors.append(f"{cls}: distribution {got} != {want}")
    controls = [i for i in labels if i.get("mutation_class") == "CONTROL"]
    if len(controls) != 24 or any(i.get("expected_class") != "COMPATIBLE" for i in controls):
        errors.append("control labels: expected 24 COMPATIBLE")

    # Labels must cover exactly the mutation + control cases.
    label_ids = {i.get("case_id") for i in labels}
    if label_ids != set(case_ids) | set(ctrl_ids):
        errors.append("EXPECTED_LABELS.json does not cover exactly the 168 cases")

    # Manifest hashes must match the stored files.
    manifest_files = {f["path"]: f for f in manifest.get("files", [])}
    for label, fname in (("goldens", "CHECKPOINT_GOLDENS.json"),
                         ("mutations", "MIGRATION_MUTATIONS.json"),
                         ("labels", "EXPECTED_LABELS.json")):
        key = f"fixtures/s0/{fname}"
        entry = manifest_files.get(key)
        raw = files[label].read_bytes()
        if entry is None:
            errors.append(f"manifest is missing {key}")
        elif entry.get("sha256") != hashlib.sha256(raw).hexdigest():
            errors.append(f"manifest sha256 mismatch for {fname}")
        elif entry.get("bytes") != len(raw):
            errors.append(f"manifest byte count mismatch for {fname}")
    if manifest.get("counts") != {"checkpoints": 24, "mutation_cases": 144,
                                   "control_cases": 24, "total_cases": 168}:
        errors.append(f"manifest counts wrong: {manifest.get('counts')}")

    # Checkpoint conformance to the frozen contract.
    graphs = {g.get("graph_id"): g for g in goldens.get("graphs", [])}
    state_schema = goldens.get("state_schema", {})
    for cp in checkpoints:
        graph = graphs.get(cp.get("graph_id"))
        if graph is None:
            errors.append(f"{cp.get('checkpoint_id')}: unknown graph_id {cp.get('graph_id')!r}")
            continue
        for err in validate_checkpoint(cp, graph, state_schema):
            errors.append(f"{cp.get('checkpoint_id')}: {err}")

    # Label / case cross-consistency.
    by_case = {c["case_id"]: c for c in mutation_cases + control_cases}
    for item in labels:
        case = by_case.get(item.get("case_id"))
        if case is None:
            continue
        if case.get("expected_class") != item.get("expected_class"):
            errors.append(f"{item['case_id']}: label/class mismatch")
        if item.get("expected_class") == "INCOMPATIBLE" and not item.get("blocking_reason"):
            errors.append(f"{item['case_id']}: INCOMPATIBLE without blocking_reason")
        if item.get("expected_class") == "MIGRATION_REQUIRED":
            witness = case.get("migration_witness")
            if not witness or witness.get("witness_id") != item.get("migration_witness_id"):
                errors.append(f"{item['case_id']}: MIGRATION_REQUIRED without matching witness")

    if errors:
        print(f"validate-fixtures: FAILED ({len(errors)} error(s))", file=sys.stderr)
        print("\n".join(errors), file=sys.stderr)
        return 1
    print("validate-fixtures: OK (24 checkpoints, 144 mutation cases, "
          "24 controls, 8/8/8 per class, manifest hashes match, "
          "canonical byte form, checkpoints conform to resumematrix/v1)")
    return 0


# --- S0 (T003) additions: canonical hash, new-contract builder, witness ---
import copy as _copy
import math as _math
import re as _re

try:
    from oracle.reference_oracle import resume_old as _oracle_resume_old
    from resume_engine_s0 import resume_new as _engine_resume_new
except ImportError:  # allow running from a different cwd: repo root holds oracle/
    import sys as _sys
    _ROOT = Path(__file__).resolve().parents[3]
    if str(_ROOT) not in _sys.path:
        _sys.path.insert(0, str(_ROOT))
    from oracle.reference_oracle import resume_old as _oracle_resume_old
    from resume_engine_s0 import resume_new as _engine_resume_new

_EXCLUDED_KEYS = {
    "created_at", "updated_at", "run_started_at", "started_at",
    "finished_at", "wall_clock", "timestamp", "generated_at",
    "exported_at", "ui_state", "machine_path", "hostname", "pid", "cwd",
}
_UUID_RE = _re.compile(
    r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-"
    r"[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$")
_ABS_PATH_RE = _re.compile(r"^(?:/|[A-Za-z]:[\\/]|\\\\|~/)")


def canonical_bytes(value, _key=None):
    """Canonical bytes per contracts/CANONICAL_HASH.md (R1-R7).

    Drops excluded metadata keys, rejects UUID / absolute-path string
    values and non-finite floats (fail-closed, ValueError).
    Set-semantic arrays (reads/writes/required/nodes/edges) are sorted
    before hashing; semantically ordered arrays keep their order.
    """
    if value is None:
        return b"null"
    if value is True:
        return b"true"
    if value is False:
        return b"false"
    if isinstance(value, int):
        return str(value).encode("ascii")
    if isinstance(value, float):
        if not _math.isfinite(value):
            raise ValueError(f"non-finite float in canonical result: {value!r}")
        return repr(value).encode("ascii")
    if isinstance(value, str):
        if _UUID_RE.match(value):
            raise ValueError(f"UUID string in canonical result: {value!r}")
        if _ABS_PATH_RE.match(value):
            raise ValueError(f"absolute-path string in canonical result: {value!r}")
        return json.dumps(value, ensure_ascii=False).encode("utf-8")
    if isinstance(value, (list, tuple)):
        items = list(value)
        if _key in ("reads", "writes", "required"):
            items = sorted(items, key=lambda v: canonical_bytes(v))
        elif _key == "nodes":
            items = sorted(items, key=lambda v: str(v.get("node_id", "")))
        elif _key == "edges":
            items = sorted(
                items,
                key=lambda v: (str(v.get("from", "")), str(v.get("to", "")),
                               str(v.get("condition") or "")))
        return b"[" + b",".join(canonical_bytes(v) for v in items) + b"]"
    if isinstance(value, dict):
        parts = []
        for key in sorted(value):
            if key in _EXCLUDED_KEYS:
                continue
            parts.append(json.dumps(key, ensure_ascii=False).encode("utf-8")
                         + b":" + canonical_bytes(value[key], _key=key))
        return b"{" + b",".join(parts) + b"}"
    raise ValueError(f"unsupported value in canonical result: {value!r}")


def canonical_sha256(value):
    return hashlib.sha256(canonical_bytes(value)).hexdigest()


def _pretty_text(value):
    return json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def _values_equal(a, b):
    if isinstance(a, bool) or isinstance(b, bool):
        return isinstance(a, bool) and isinstance(b, bool) and a == b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return a == b
    if isinstance(a, dict) and isinstance(b, dict):
        if set(a) != set(b):
            return False
        return all(_values_equal(a[k], b[k]) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(
            _values_equal(x, y) for x, y in zip(a, b))
    return type(a) is type(b) and a == b


# --- New-contract builder: apply one mutation case to the old contracts ---

def _tool_params_for(node_id, state):
    lookup_key = state.get("lookup_key")
    if lookup_key is None:
        result = state.get("lookup_result")
        if isinstance(result, dict):
            lookup_key = result.get("item")
    if node_id == "tool.lookup":
        return {"key": lookup_key}
    if node_id == "tool.enrich":
        return {"item": lookup_key}
    return None


def build_node_tool_ops(old_graph, old_tools):
    by_name = {t.get("tool_name"): t for t in old_tools}
    ops = {}
    for node in old_graph.get("nodes", []):
        if node.get("kind") != "tool":
            continue
        contract = by_name.get(node.get("semantic_key"))
        if contract is None:
            for name, cand in by_name.items():
                if node.get("node_id", "").endswith("." + name):
                    contract = cand
                    break
        if contract is not None:
            ops[node["node_id"]] = {
                "operation_id": contract.get("operation_id"),
                "tool_name": contract.get("tool_name")}
    return ops


def build_recorded_calls(checkpoint, old_graph):
    """Tool calls already completed before the pause (incl. pending)."""
    state = checkpoint.get("state") or {}
    calls = []
    seen = set()
    for node_id in checkpoint.get("completed_path") or []:
        if node_id in ("tool.lookup", "tool.enrich") and node_id not in seen:
            params = _tool_params_for(node_id, state)
            if params is None or (params.get("key") is None
                                  and params.get("item") is None):
                # FIX-P1-02 fail-closed: a completed tool call whose
                # parameter cannot be derived from either
                # state["lookup_key"] or state["lookup_result"].item
                # must raise, not be silently dropped. Dropping it
                # would skip re-verification of that call (e.g. under
                # M05/M06) while looking like "no completed call".
                # Same pattern as FIX-P1-01 / T011 unknown-code.
                raise ValueError(
                    "build_recorded_calls: cannot derive parameters "
                    f"for completed {node_id!r} in checkpoint "
                    f"{checkpoint.get('checkpoint_id')!r}: both "
                    f"state['lookup_key'] and "
                    f"state['lookup_result'].item are missing")
            op = ("catalog.lookup.v1" if node_id == "tool.lookup"
                  else "catalog.enrich.v1")
            name = "lookup" if node_id == "tool.lookup" else "enrich"
            calls.append({"node_id": node_id, "tool_name": name,
                          "operation_id": op, "parameters": params})
            seen.add(node_id)
    pending = checkpoint.get("pending_action") or {}
    if pending.get("kind") in ("tool_dispatch", "tool_result"):
        node_id = checkpoint.get("paused_node_id")
        if node_id not in seen:
            calls.append({"node_id": node_id,
                          "tool_name": pending.get("tool_name"),
                          "operation_id": pending.get("operation_id"),
                          "parameters": dict(pending.get("parameters") or {})})
            seen.add(node_id)
    return calls


def build_new_contracts(case, checkpoint, old_graph, old_schema, old_tools):
    """Build (new_graph, new_schema, new_tools) for one mutation case."""
    new_graph = _copy.deepcopy(old_graph)
    new_schema = _copy.deepcopy(old_schema)
    new_tools = _copy.deepcopy(old_tools)
    change = case.get("change") or {}
    code = case.get("mutation_code")

    def node_by_id(graph, node_id):
        for node in graph.get("nodes", []):
            if node.get("node_id") == node_id:
                return node
        return None

    if code == "M01":
        old_id = change.get("old_node_id")
        new_id = change.get("new_node_id")
        node = node_by_id(new_graph, old_id)
        if node is None:
            # FIX-P1-01 fail-closed: a rename whose old node does not
            # exist must raise, not silently return the old contracts
            # (which downstream would score COMPATIBLE).
            raise ValueError(
                f"M01: old_node_id {old_id!r} not found in graph "
                f"{old_graph.get('graph_id')!r}")
        if node is not None:
            node["node_id"] = new_id
            if change.get("semantic_key_changed"):
                node["semantic_key"] = change.get("new_semantic_key")
            for other in new_graph.get("nodes", []):
                if other.get("next") == old_id:
                    other["next"] = new_id
                branches = other.get("branches") or {}
                for key in list(branches):
                    if branches[key] == old_id:
                        branches[key] = new_id
            for edge in new_graph.get("edges", []):
                if edge.get("from") == old_id:
                    edge["from"] = new_id
                if edge.get("to") == old_id:
                    edge["to"] = new_id
            if new_graph.get("entry_node") == old_id:
                new_graph["entry_node"] = new_id
    elif code == "M02":
        target = change.get("target_node")
        replacement = change.get("replacement_node")
        victim = node_by_id(new_graph, target)
        if victim is None:
            # FIX-P1-01 fail-closed: deleting a node that does not
            # exist must raise, not silently return the old contracts.
            raise ValueError(
                f"M02: target_node {target!r} not found in graph "
                f"{old_graph.get('graph_id')!r}")
        if victim is not None:
            successors = [e.get("to") for e in new_graph.get("edges", [])
                          if e.get("from") == target]
            next_id = victim.get("next")
            new_graph["nodes"] = [n for n in new_graph.get("nodes", [])
                                  if n.get("node_id") != target]
            new_graph["edges"] = [e for e in new_graph.get("edges", [])
                                  if e.get("from") != target
                                  and e.get("to") != target]
            if replacement:
                repl = _copy.deepcopy(victim)
                repl["node_id"] = replacement
                new_graph["nodes"].append(repl)
                for other in new_graph.get("nodes", []):
                    if other is repl:
                        continue
                    if other.get("next") == target:
                        other["next"] = replacement
                    branches = other.get("branches") or {}
                    for key in list(branches):
                        if branches[key] == target:
                            branches[key] = replacement
                for edge in new_graph.get("edges", []):
                    if edge.get("from") == target:
                        edge["from"] = replacement
                    if edge.get("to") == target:
                        edge["to"] = replacement
                for succ in successors:
                    new_graph["edges"].append({"from": replacement, "to": succ})
                if new_graph.get("entry_node") == target:
                    new_graph["entry_node"] = replacement
            else:
                for other in new_graph.get("nodes", []):
                    if other.get("next") == target:
                        other["next"] = None
                    branches = other.get("branches") or {}
                    for key in list(branches):
                        if branches[key] == target:
                            branches[key] = None
                if new_graph.get("entry_node") == target:
                    new_graph["entry_node"] = next_id
    elif code == "M03":
        old_key = change.get("old_state_key")
        new_key = change.get("new_state_key")
        props = new_schema.get("properties") or {}
        if old_key not in props:
            # FIX-P1-01 fail-closed: renaming a state key that does
            # not exist must raise, not silently leave the schema
            # unchanged (which downstream would score COMPATIBLE).
            raise ValueError(
                f"M03: old_state_key {old_key!r} not found in state "
                f"schema properties")
        if old_key in props:
            props[new_key] = props.pop(old_key)
        required = new_schema.get("required") or []
        new_schema["required"] = [new_key if k == old_key else k
                                  for k in required]
    elif code == "M04":
        field = change.get("field")
        props = new_schema.get("properties") or {}
        if field not in props:
            # FIX-P1-01 fail-closed: narrowing a field that does not
            # exist must raise, not silently leave the schema
            # unchanged (which downstream would score COMPATIBLE).
            raise ValueError(
                f"M04: field {field!r} not found in state schema "
                f"properties")
        if field in props:
            props[field] = _copy.deepcopy(change.get("new_type") or {})
    elif code == "M05":
        # FIX-P1-01 fail-closed: renaming a tool that does not exist
        # must raise, not silently return the old tool contracts.
        matched = False
        for tool in new_tools:
            if tool.get("tool_name") == change.get("old_tool_name"):
                matched = True
                tool["tool_name"] = change.get("new_tool_name")
                if change.get("operation_id_changed"):
                    tool["operation_id"] = change.get("new_operation_id")
        if not matched:
            raise ValueError(
                f"M05: old_tool_name "
                f"{change.get('old_tool_name')!r} not found in tool "
                f"contracts")
    elif code == "M06":
        # FIX-N02 fail-closed: an M06 change that names no parameter
        # operation at all (removed_parameter, renamed_parameter and
        # added_parameter all missing or empty — including
        # renamed_parameter: {}) used to fall through and only bump
        # the version stamp, scoring as no change. The frozen 24 M06
        # cases each name exactly one operation (8 removed-only, 8
        # added-only, 8 renamed-only; see
        # evidence/handoffs/FIX-N01-N02/EVIDENCE/frozen-m06-audit.txt),
        # so no frozen case trips this guard. Note the guard must
        # count added_parameter: 8 frozen added-only cases
        # (CASE-CP-G0*-P02/P05-M06) have removed_parameter and
        # renamed_parameter both absent yet are legitimate M06
        # changes, so a removed+renamed-only check would break them.
        if not (change.get("removed_parameter")
                or change.get("renamed_parameter")
                or change.get("added_parameter")):
            raise ValueError(
                "M06: change names no parameter operation "
                "(removed_parameter, renamed_parameter and "
                "added_parameter are all missing or empty) for tool "
                f"{change.get('target_tool')!r}")
        # FIX-P1-01 fail-closed: a parameter change naming a tool or
        # a parameter that does not exist must raise, not silently
        # return the old tool contracts. (Validation runs before any
        # mutation of the matched tool.)
        matched = False
        for tool in new_tools:
            if tool.get("tool_name") != change.get("target_tool"):
                continue
            matched = True
            schema = tool.get("parameters_schema") or {}
            props = schema.get("properties") or {}
            if change.get("removed_parameter"):
                removed = change["removed_parameter"]
                if removed not in props:
                    raise ValueError(
                        f"M06: removed_parameter {removed!r} not "
                        f"found in parameters of tool "
                        f"{change.get('target_tool')!r}")
            if change.get("renamed_parameter"):
                old_p = change["renamed_parameter"]["old"]
                if old_p not in props:
                    raise ValueError(
                        f"M06: renamed_parameter old {old_p!r} not "
                        f"found in parameters of tool "
                        f"{change.get('target_tool')!r}")
            required = list(schema.get("required") or [])
            if change.get("removed_parameter"):
                removed = change["removed_parameter"]
                props.pop(removed, None)
                required = [r for r in required if r != removed]
            if change.get("renamed_parameter"):
                old_p = change["renamed_parameter"]["old"]
                new_p = change["renamed_parameter"]["new"]
                if old_p in props:
                    props[new_p] = props.pop(old_p)
                required = [new_p if r == old_p else r for r in required]
            if change.get("added_parameter"):
                added = change["added_parameter"]
                props[added["name"]] = {"type": added["type"]}
            schema["properties"] = props
            schema["required"] = required
        if not matched:
            raise ValueError(
                f"M06: target_tool {change.get('target_tool')!r} not "
                f"found in tool contracts")
    elif code == "CTRL":
        # Unmodified control case: no contract change (only the
        # version stamp below, which matches new_contract_ref).
        pass
    else:
        # T011 fail-closed hardening: an unknown mutation code used to
        # fall through silently and only bump the version stamp, so a
        # mistyped / future code would have been scored COMPATIBLE.
        # Unknown codes are now rejected instead of interpreted.
        raise ValueError(
            f"unknown mutation_code {code!r}; expected one of "
            f"{sorted(_KNOWN_MUTATION_CODES)}")
    new_graph["graph_version"] = (case.get("new_contract_ref") or {}).get(
        "graph_version", new_graph.get("graph_version"))
    new_schema["schema_version"] = (case.get("new_contract_ref") or {}).get(
        "state_schema_version", new_schema.get("schema_version"))
    return new_graph, new_schema, new_tools


# --- Witness application (temporary synthetic copies only) ---

def _node_id_from_path(path):
    prefix = "$.graph.nodes."
    if isinstance(path, str) and path.startswith(prefix):
        return path[len(prefix):]
    return path


def apply_witness(witness, checkpoint, graph, schema, tools, recorded):
    """Apply one witness to temporary copies. Returns an error string or None.

    Never touches the original fixture objects (callers pass deep copies).
    """
    op = witness.get("operation")
    if op == "map_node":
        old_id = _node_id_from_path(witness.get("from_path"))
        new_id = _node_id_from_path(witness.get("to_path"))
        if checkpoint.get("paused_node_id") == old_id:
            checkpoint["paused_node_id"] = new_id
        checkpoint["completed_path"] = [
            new_id if n == old_id else n
            for n in checkpoint.get("completed_path") or []]
    elif op == "map_state_key":
        old_key = (witness.get("from_path") or "").split(".")[-1]
        new_key = (witness.get("to_path") or "").split(".")[-1]
        state = checkpoint.get("state") or {}
        if old_key in state:
            state[new_key] = state.pop(old_key)
        for node in graph.get("nodes", []):
            node["reads"] = [new_key if k == old_key else k
                             for k in node.get("reads") or []]
            node["writes"] = [new_key if k == old_key else k
                              for k in node.get("writes") or []]
    elif op == "cast_state_value":
        field = (witness.get("from_path") or "").split(".")[-1]
        state = checkpoint.get("state") or {}
        if field not in state:
            return f"cast_state_value: {field!r} not in checkpoint state"
        value = state[field]
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return f"cast_state_value: {field!r} value {value!r} is not numeric"
        if isinstance(value, float) and not value.is_integer():
            return (f"cast_state_value: {field!r} value {value!r} "
                    f"cannot be cast to integer without loss")
        state[field] = int(value)
    elif op == "map_tool_name":
        old_name = witness.get("from_path")
        new_name = witness.get("to_path")
        pending = checkpoint.get("pending_action") or {}
        if pending.get("tool_name") == old_name:
            pending["tool_name"] = new_name
        for call in recorded:
            if call.get("tool_name") == old_name:
                call["tool_name"] = new_name
    elif op == "map_tool_parameter":
        old_p = witness.get("from_path")
        new_p = witness.get("to_path")
        pending = checkpoint.get("pending_action") or {}
        params = pending.get("parameters") or {}
        if old_p in params:
            params[new_p] = params.pop(old_p)
        for call in recorded:
            params = call.get("parameters") or {}
            if old_p in params:
                params[new_p] = params.pop(old_p)
    else:
        return f"unknown witness operation {op!r}"
    return None

# --- Trace comparison, classification, matrix run, S0 metrics ---

def _tool_intents(trace):
    return [e for e in trace.get("events") or []
            if e.get("event") == "tool_intent"]


def _event_signature(trace):
    sig = []
    for e in trace.get("events") or []:
        kind = e.get("event")
        if kind == "node_enter":
            sig.append(("node_enter", e.get("node_id")))
        elif kind in ("state_read", "state_write"):
            sig.append((kind, e.get("node_id"), e.get("key")))
        elif kind == "tool_intent":
            sig.append(("tool_intent", e.get("node_id"),
                        e.get("tool_name"), e.get("operation_id"),
                        tuple(sorted((e.get("parameters") or {}).items()))))
        elif kind == "terminal":
            sig.append(("terminal", e.get("node_id")))
    return sig


def exact_diff(oracle_trace, engine_trace):
    """Differences on exact ids / names / keys / values (pre-migration)."""
    diffs = []
    if oracle_trace.get("node_path") != engine_trace.get("node_path"):
        diffs.append(
            "node_path differs: old=" +
            ",".join(oracle_trace.get("node_path") or []) + " new=" +
            ",".join(engine_trace.get("node_path") or []))
    if _event_signature(oracle_trace) != _event_signature(engine_trace):
        diffs.append("semantic event sequence differs "
                     "(node/state/tool events, exact ids/names/keys)")
    old_state = oracle_trace.get("terminal_state") or {}
    new_state = engine_trace.get("terminal_state") or {}
    if set(old_state) != set(new_state):
        diffs.append(
            "terminal state keys differ: only-old=" +
            ",".join(sorted(set(old_state) - set(new_state))) +
            " only-new=" + ",".join(sorted(set(new_state) - set(old_state))))
    else:
        for key in sorted(old_state):
            if not _values_equal(old_state[key], new_state[key]):
                diffs.append(
                    f"terminal state {key!r} differs: old={old_state[key]!r} "
                    f"new={new_state[key]!r}")
    return diffs


def _normalise_trace(trace, witness):
    """Semantic projection: node ids -> semantic_key, tool names ->
    operation_id, parameter/state keys renamed per witness mapping."""
    # The new trace is normalised BACK to old names (inverse mapping):
    # the oracle trace is already in old names, so both sides meet there.
    param_map = {}
    state_map = {}
    if witness:
        if witness.get("operation") == "map_tool_parameter":
            param_map = {witness.get("to_path"): witness.get("from_path")}
        if witness.get("operation") == "map_state_key":
            old_k = (witness.get("from_path") or "").split(".")[-1]
            new_k = (witness.get("to_path") or "").split(".")[-1]
            state_map = {new_k: old_k}
    nodes = []
    events = []
    for e in trace.get("events") or []:
        kind = e.get("event")
        if kind == "node_enter":
            nodes.append(e.get("semantic_key"))
            events.append(("node_enter", e.get("semantic_key")))
        elif kind in ("state_read", "state_write"):
            key = state_map.get(e.get("key"), e.get("key"))
            events.append((kind, key))
        elif kind == "tool_intent":
            params = {param_map.get(k, k): v
                      for k, v in (e.get("parameters") or {}).items()}
            events.append(("tool_intent", e.get("operation_id"),
                           tuple(sorted(params.items()))))
        elif kind == "terminal":
            events.append(("terminal", e.get("node_id")))
    terminal = {}
    for key, value in (trace.get("terminal_state") or {}).items():
        terminal[state_map.get(key, key)] = value
    return {"nodes": nodes, "events": events, "terminal_state": terminal}


def semantic_equal(oracle_trace, engine_trace, witness):
    """True when the two traces agree semantically after the witness."""
    old = _normalise_trace(oracle_trace, None)
    new = _normalise_trace(engine_trace, witness)
    if old["nodes"] != new["nodes"] or old["events"] != new["events"]:
        return False
    if set(old["terminal_state"]) != set(new["terminal_state"]):
        return False
    return all(_values_equal(old["terminal_state"][k], new["terminal_state"][k])
               for k in old["terminal_state"])


def _protected_loss(oracle_trace, engine_trace, label, witness):
    """Protected state paths whose value is lost/changed in the final trace."""
    lost = []
    if engine_trace.get("terminal_state") is None:
        return [p for p in label.get("protected_state_paths") or []]
    old_state = oracle_trace.get("terminal_state") or {}
    new_state = engine_trace.get("terminal_state") or {}
    state_map = {}
    if witness and witness.get("operation") == "map_state_key":
        old_k = (witness.get("from_path") or "").split(".")[-1]
        new_k = (witness.get("to_path") or "").split(".")[-1]
        state_map = {old_k: new_k}
    for path in label.get("protected_state_paths") or []:
        key = path.split(".")[-1]
        new_key = state_map.get(key, key)
        if new_key not in new_state:
            lost.append(path)
        elif key in old_state and not _values_equal(
                old_state[key], new_state[new_key]):
            lost.append(path)
    return lost


def load_s0_fixtures(fixtures_dir):
    fixtures_dir = Path(fixtures_dir)
    goldens = json.loads((fixtures_dir / "CHECKPOINT_GOLDENS.json").read_text(encoding="utf-8"))
    mutations = json.loads((fixtures_dir / "MIGRATION_MUTATIONS.json").read_text(encoding="utf-8"))
    labels_doc = json.loads((fixtures_dir / "EXPECTED_LABELS.json").read_text(encoding="utf-8"))
    return goldens, mutations, labels_doc


def run_matrix_data(goldens, mutations, labels_doc):
    """Run the full S0 matrix (168 cases). Pure function of fixture data.

    Returns (matrix, comparison, witnesses, rows) where matrix /
    comparison / witnesses are the three canonical-hash targets.
    """
    graphs = {g["graph_id"]: g for g in goldens.get("graphs", [])}
    checkpoints = {c["checkpoint_id"]: c
                   for c in goldens.get("checkpoints", [])}
    old_schema = goldens.get("state_schema", {})
    old_tools = goldens.get("tool_contracts", [])
    labels = {item["case_id"]: item for item in labels_doc.get("labels", [])}
    cases = list(mutations.get("mutation_cases", [])) + list(
        mutations.get("control_cases", []))
    cases.sort(key=lambda c: c["case_id"])

    rows = []
    comparisons = []
    witnesses_out = []
    for case in cases:
        case_id = case["case_id"]
        label = labels[case_id]
        cp = checkpoints[case["checkpoint_id"]]
        old_graph = graphs[cp["graph_id"]]
        oracle_trace = _oracle_resume_old(cp, old_graph, old_tools)
        node_ops = build_node_tool_ops(old_graph, old_tools)
        recorded = build_recorded_calls(cp, old_graph)
        new_graph, new_schema, new_tools = build_new_contracts(
            case, cp, old_graph, old_schema, old_tools)

        if oracle_trace.get("status") != "ok":
            actual = "UNVERIFIABLE"
            engine_trace = {"status": "unverifiable", "events": [],
                            "node_path": [],
                            "terminal_state": None,
                            "blocked_reason": oracle_trace.get("blocked_reason"),
                            "first_fork": oracle_trace.get("first_fork"),
                            "state_loss_paths": [],
                            "tool_name_mismatches": []}
            raw_diffs = ["oracle could not compute the old expected path: " +
                         str(oracle_trace.get("blocked_reason"))]
            witness_rec = None
            applied_witness = None
        else:
            raw = _engine_resume_new(
                _copy.deepcopy(cp), new_graph, new_schema, new_tools,
                node_ops, _copy.deepcopy(recorded))
            raw_diffs = []
            if raw.get("status") != "ok":
                raw_diffs.append("new engine blocked: " +
                                 str(raw.get("blocked_reason")))
            else:
                raw_diffs = exact_diff(oracle_trace, raw)
            if raw.get("status") == "ok" and not raw_diffs:
                actual = "COMPATIBLE"
                engine_trace = raw
                witness_rec = None
                applied_witness = None
            elif case.get("migration_witness"):
                skeleton = case["migration_witness"]
                witness = {
                    "witness_id": skeleton.get("witness_id"),
                    "checkpoint_id": skeleton.get("checkpoint_id"),
                    "mutation_class": skeleton.get("mutation_class"),
                    "operation": skeleton.get("operation"),
                    "from_path": skeleton.get("from_path"),
                    "to_path": skeleton.get("to_path"),
                    "precondition": skeleton.get("precondition"),
                    "expected_semantic_effect": skeleton.get(
                        "expected_semantic_effect"),
                }
                cp2 = _copy.deepcopy(cp)
                g2, s2, t2 = build_new_contracts(
                    case, cp, old_graph, old_schema, old_tools)
                rec2 = _copy.deepcopy(recorded)
                apply_err = apply_witness(witness, cp2, g2, s2, t2, rec2)
                node_ops2 = node_ops
                if witness.get("operation") == "map_node":
                    old_id = _node_id_from_path(witness.get("from_path"))
                    new_id = _node_id_from_path(witness.get("to_path"))
                    node_ops2 = {new_id if k == old_id else k: v
                                 for k, v in node_ops.items()}
                if apply_err is not None:
                    actual = "INCOMPATIBLE"
                    engine_trace = raw
                    witness_rec = None
                    applied_witness = None
                else:
                    after = _engine_resume_new(cp2, g2, s2, t2, node_ops2, rec2)
                    if (after.get("status") == "ok"
                            and semantic_equal(oracle_trace, after, witness)):
                        actual = "MIGRATION_REQUIRED"
                        engine_trace = after
                        applied_witness = witness
                        witness_rec = dict(witness)
                        witness_rec["evidence"] = list(raw_diffs) or [
                            "raw new-engine run differs from the oracle path"]
                        witness_rec["oracle_validation"] = {
                            "validated": True,
                            "oracle_path": list(oracle_trace.get("node_path") or []),
                            "engine_path_after_witness": list(
                                after.get("node_path") or []),
                            "semantic_equal": True}
                        witness_rec["status"] = "VALIDATED"
                        witnesses_out.append(witness_rec)
                    else:
                        actual = "INCOMPATIBLE"
                        engine_trace = after if after.get("status") == "ok" else raw
                        witness_rec = None
                        applied_witness = None
            else:
                actual = "INCOMPATIBLE"
                engine_trace = raw
                witness_rec = None
                applied_witness = None

        if engine_trace.get("status") == "ok":
            first_fork = None
            if (engine_trace.get("node_path") or [None])[0:1] != \
                    (oracle_trace.get("node_path") or [None])[0:1]:
                # compare by semantic key, not node id
                o_first = next((e.get("semantic_key") for e in
                                oracle_trace.get("events") or []
                                if e.get("event") == "node_enter"), None)
                n_first = next((e.get("semantic_key") for e in
                                engine_trace.get("events") or []
                                if e.get("event") == "node_enter"), None)
                wrong_node = o_first != n_first
                if wrong_node:
                    first_fork = engine_trace.get("node_path", [None])[0]
            else:
                wrong_node = False
            state_loss = _protected_loss(oracle_trace, engine_trace, label,
                                         applied_witness)
            blocking_reason = None
        else:
            wrong_node = False
            state_loss = list(engine_trace.get("state_loss_paths") or [])
            blocking_reason = engine_trace.get("blocked_reason")
            first_fork = engine_trace.get("first_fork")
        if actual == "INCOMPATIBLE" and blocking_reason is None:
            blocking_reason = label.get("blocking_reason") or (
                "; ".join(raw_diffs) if raw_diffs else "no verifiable resume path")
        row = {
            "case_id": case_id,
            "checkpoint_id": case["checkpoint_id"],
            "mutation_class": case.get("mutation_class"),
            "expected_class": label.get("expected_class"),
            "actual_class": actual,
            "match": actual == label.get("expected_class"),
            "old_path": list(oracle_trace.get("node_path") or []),
            "new_path": list(engine_trace.get("node_path") or []),
            "old_path_hash": canonical_sha256(
                oracle_trace.get("node_path") or []),
            "new_path_hash": canonical_sha256(
                engine_trace.get("node_path") or []),
            "state_loss_paths": sorted(set(state_loss)),
            "wrong_node": bool(wrong_node),
            "witness_id": (witness_rec or {}).get("witness_id"),
            "blocking_reason": blocking_reason,
            "first_fork": first_fork,
        }
        rows.append(row)
        comparisons.append({
            "case_id": case_id,
            "checkpoint_id": case["checkpoint_id"],
            "mutation_class": case.get("mutation_class"),
            "expected_class": label.get("expected_class"),
            "actual_class": actual,
            "oracle_path": list(oracle_trace.get("node_path") or []),
            "engine_path": list(engine_trace.get("node_path") or []),
            "oracle_terminal_state": oracle_trace.get("terminal_state"),
            "engine_terminal_state": engine_trace.get("terminal_state"),
            "semantic_equal_after_witness": (
                semantic_equal(oracle_trace, engine_trace, applied_witness)
                if engine_trace.get("status") == "ok" else False),
            "raw_diffs": raw_diffs,
            "state_loss_paths": sorted(set(state_loss)),
            "wrong_node": bool(wrong_node),
            "blocking_reason": blocking_reason,
            "first_fork": first_fork,
        })

    rows.sort(key=lambda r: r["case_id"])
    comparisons.sort(key=lambda r: r["case_id"])
    witnesses_out.sort(key=lambda w: w["witness_id"])
    counts = {"COMPATIBLE": 0, "MIGRATION_REQUIRED": 0, "INCOMPATIBLE": 0,
              "UNVERIFIABLE": 0, "match": 0, "mismatch": 0}
    for row in rows:
        counts[row["actual_class"]] += 1
        counts["match" if row["match"] else "mismatch"] += 1
    matrix = {"seed": SEED, "contract_version": CONTRACT_VERSION,
              "cases": rows, "counts": counts}
    comparison = {"seed": SEED, "contract_version": CONTRACT_VERSION,
                  "cases": comparisons}
    witnesses = {"seed": SEED, "contract_version": CONTRACT_VERSION,
                 "witnesses": witnesses_out}
    return matrix, comparison, witnesses, rows


def run_matrix(fixtures_dir):
    goldens, mutations, labels_doc = load_s0_fixtures(fixtures_dir)
    return run_matrix_data(goldens, mutations, labels_doc)


def compute_metrics(matrix, comparison, witnesses, repeat_info):
    rows = matrix["cases"]
    labels_by_id = {r["case_id"]: r for r in rows}
    incompatible_expected = [r for r in rows
                             if r["expected_class"] == "INCOMPATIBLE"]
    detected = [r for r in incompatible_expected
                if r["actual_class"] == "INCOMPATIBLE"]
    compatible_expected = [r for r in rows
                           if r["expected_class"] == "COMPATIBLE"]
    false_blocked = [r for r in compatible_expected
                     if r["actual_class"] in ("INCOMPATIBLE", "UNVERIFIABLE")]
    silent_loss = [r for r in rows
                   if r["actual_class"] in ("COMPATIBLE", "MIGRATION_REQUIRED")
                   and r["state_loss_paths"]]
    wrong_nodes = [r for r in rows
                   if r["actual_class"] in ("COMPATIBLE", "MIGRATION_REQUIRED")
                   and r["wrong_node"]]
    migration_rows = [r for r in rows
                      if r["expected_class"] == "MIGRATION_REQUIRED"]
    witnesses_validated = [r for r in migration_rows
                           if r["actual_class"] == "MIGRATION_REQUIRED"
                           and r["witness_id"]]
    repeat_ok = bool(repeat_info and repeat_info.get("all_identical")
                     and repeat_info.get("runs", 0) >= 100)
    gates = {
        "incompatible_detection": {
            "numerator": len(detected), "denominator": len(incompatible_expected),
            "required": "100% (48/48)",
            "passed": len(detected) == len(incompatible_expected) == 48,
            "case_ids": sorted(r["case_id"] for r in detected),
            "missed_case_ids": sorted(
                r["case_id"] for r in incompatible_expected
                if r["actual_class"] != "INCOMPATIBLE")},
        "silent_state_loss": {
            "numerator": len(silent_loss), "denominator": len(rows),
            "required": "0",
            "passed": len(silent_loss) == 0,
            "case_ids": sorted(r["case_id"] for r in silent_loss)},
        "wrong_recovery_node": {
            "numerator": len(wrong_nodes), "denominator": len(rows),
            "required": "0",
            "passed": len(wrong_nodes) == 0,
            "case_ids": sorted(r["case_id"] for r in wrong_nodes)},
        "false_block_rate": {
            "numerator": len(false_blocked), "denominator": len(compatible_expected),
            "required": "<=5% (<=3 of 72)",
            "passed": len(false_blocked) * 20 <= len(compatible_expected),
            "case_ids": sorted(r["case_id"] for r in false_blocked)},
        "repeat_hash": {
            "numerator": repeat_info.get("runs", 0) if repeat_info else 0,
            "denominator": 100,
            "required": "100 runs, identical SHA-256",
            "passed": repeat_ok,
            "case_ids": [],
            "hashes": repeat_info.get("hashes", {}) if repeat_info else {}},
    }
    metrics = {
        "seed": SEED,
        "contract_version": CONTRACT_VERSION,
        "total_cases": len(rows),
        "label_match": sum(1 for r in rows if r["match"]),
        "label_mismatch": sum(1 for r in rows if not r["match"]),
        "mismatched_case_ids": sorted(r["case_id"] for r in rows if not r["match"]),
        "counts_actual": matrix["counts"],
        "migration_witnesses_validated": len(witnesses_validated),
        "migration_witnesses_expected": len(migration_rows),
        "gates": gates,
        "verdict": "PASS" if all(g["passed"] for g in gates.values()) else "FAIL",
    }
    return metrics


def _repeat_hashes(fixtures_dir, runs):
    goldens, mutations, labels_doc = load_s0_fixtures(fixtures_dir)
    per_run = []
    first = None
    for i in range(runs):
        matrix, comparison, witnesses, _rows = run_matrix_data(
            goldens, mutations, labels_doc)
        hashes = {
            "compatibility_matrix_sha256": canonical_sha256(matrix),
            "oracle_comparison_sha256": canonical_sha256(comparison),
            "migration_witnesses_sha256": canonical_sha256(witnesses)}
        per_run.append({"run": i + 1, **hashes})
        if first is None:
            first = (matrix, comparison, witnesses)
    distinct = {h: len({r[h] for r in per_run}) for h in
                ("compatibility_matrix_sha256", "oracle_comparison_sha256",
                 "migration_witnesses_sha256")}
    repeat_info = {
        "runs": runs,
        "all_identical": all(v == 1 for v in distinct.values()),
        "distinct_hash_counts": distinct,
        "hashes": per_run[0] if per_run else {},
        "per_run": per_run,
    }
    return first, repeat_info


def _verdict_markdown(metrics, repeat_info):
    gates = metrics["gates"]
    lines = [
        "# P019 ResumeMatrix — S0 Verdict (T003)",
        "",
        f"Seed: `{SEED}` · Contract: `{CONTRACT_VERSION}` · "
        f"Cases: {metrics['total_cases']} (144 mutation + 24 control)",
        "",
        f"## Verdict: {metrics['verdict']}",
        "",
        "Label agreement with frozen goldens: "
        f"{metrics['label_match']}/{metrics['total_cases']} "
        f"(mismatches: {metrics['label_mismatch']}).",
        f"Migration witnesses validated: "
        f"{metrics['migration_witnesses_validated']}/"
        f"{metrics['migration_witnesses_expected']}.",
        "",
        "## Five hard gates",
        "",
        "| Gate | Result | Required | Pass |",
        "|---|---|---|---|",
    ]
    for name, gate in gates.items():
        if name == "repeat_hash":
            result = (f"{gate['numerator']} runs, "
                      f"identical={repeat_info.get('all_identical')}")
        elif name in ("silent_state_loss", "wrong_recovery_node"):
            result = f"{gate['numerator']} (of {gate['denominator']} cases)"
        elif name == "false_block_rate":
            pct = (100.0 * gate["numerator"] / gate["denominator"]
                   if gate["denominator"] else 0.0)
            result = (f"{gate['numerator']}/{gate['denominator']} "
                      f"({pct:.2f}%)")
        else:
            result = f"{gate['numerator']}/{gate['denominator']}"
        lines.append(f"| {name} | {result} | {gate['required']} | "
                     f"{'PASS' if gate['passed'] else 'FAIL'} |")
    lines += [
        "",
        "## Canonical hashes (100-run repeat)",
        "",
    ]
    hashes = (repeat_info or {}).get("hashes", {})
    for key in ("compatibility_matrix_sha256", "oracle_comparison_sha256",
                "migration_witnesses_sha256"):
        lines.append(f"- `{key}`: `{hashes.get(key, 'n/a')}`")
    lines += [
        "",
        "## Notes and limitations",
        "",
        "- The G02 false branch exists in the frozen graph but no golden",
        "  checkpoint exercises it (`approved` is always true in S0",
        "  goldens). The Oracle implements the false branch; it is covered",
        "  by a synthetic test in tests/s0, not by a golden case.",
        "- `USER_VALUE_NOT_MEASURED`: S0 PASS only clears the technical",
        "  gate; it is not product acceptance and not a user-value claim.",
        "- Hash targets are the canonical bytes of compatibility_matrix,",
        "  oracle_comparison and migration_witnesses (see",
        "  contracts/CANONICAL_HASH.md §5). They are embedded in",
        "  RESUME_ORACLE_REPORT.json; no extra artifact files are written.",
        "",
    ]
    if metrics["mismatched_case_ids"]:
        lines.append("## Label mismatches (must be empty for PASS)")
        lines.append("")
        for case_id in metrics["mismatched_case_ids"]:
            lines.append(f"- `{case_id}`")
        lines.append("")
    return "\n".join(lines)


def _write_artifacts(out_dir, matrix, comparison, witnesses, metrics, repeat_info):
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    report = {
        "seed": SEED,
        "contract_version": CONTRACT_VERSION,
        "metrics": metrics,
        "hashes": (repeat_info or {}).get("hashes", {}),
        "repeat": {"runs": (repeat_info or {}).get("runs", 0),
                   "all_identical": (repeat_info or {}).get("all_identical")},
        "compatibility_matrix": matrix,
        "oracle_comparison": comparison,
        "migration_witnesses": witnesses,
    }
    (out_dir / "COMPATIBILITY_MATRIX.json").write_text(
        _pretty_text(matrix), encoding="utf-8")
    (out_dir / "RESUME_ORACLE_REPORT.json").write_text(
        _pretty_text(report), encoding="utf-8")
    (out_dir / "S0_METRICS.json").write_text(
        _pretty_text(metrics), encoding="utf-8")
    (out_dir / "REPEAT_HASHES.json").write_text(
        _pretty_text(repeat_info or {}), encoding="utf-8")
    (out_dir / "S0_VERDICT.md").write_text(
        _verdict_markdown(metrics, repeat_info), encoding="utf-8")
    return metrics["verdict"]


def _default_dirs():
    # NOTE (T010 package move): this file is now
    # src/resumematrix/cli/__init__.py, one level deeper than the old
    # src/resumematrix/cli.py, so the repo root is parents[3], not [2].
    root = Path(__file__).resolve().parents[3]
    return root / "fixtures" / "s0", root / "artifacts" / "s0"


def cmd_verify_s0(args) -> int:
    fixtures_dir, out_dir = _default_dirs()
    if getattr(args, "fixtures", None):
        fixtures_dir = Path(args.fixtures)
    if getattr(args, "out", None):
        out_dir = Path(args.out)
    runs = getattr(args, "runs", 100) or 100
    (first, repeat_info) = _repeat_hashes(fixtures_dir, runs)
    matrix, comparison, witnesses = first
    metrics = compute_metrics(matrix, comparison, witnesses, repeat_info)
    verdict = _write_artifacts(out_dir, matrix, comparison, witnesses,
                               metrics, repeat_info)
    print(f"verify-s0: {verdict} "
          f"(label match {metrics['label_match']}/{metrics['total_cases']}; "
          f"incompatible {metrics['gates']['incompatible_detection']['numerator']}/"
          f"{metrics['gates']['incompatible_detection']['denominator']}; "
          f"silent loss {metrics['gates']['silent_state_loss']['numerator']}; "
          f"wrong node {metrics['gates']['wrong_recovery_node']['numerator']}; "
          f"false block {metrics['gates']['false_block_rate']['numerator']}/"
          f"{metrics['gates']['false_block_rate']['denominator']}; "
          f"repeat {repeat_info['runs']} runs identical="
          f"{repeat_info['all_identical']})")
    return 0 if verdict == "PASS" else 1


def cmd_repeat_s0(args) -> int:
    fixtures_dir, out_dir = _default_dirs()
    if getattr(args, "fixtures", None):
        fixtures_dir = Path(args.fixtures)
    if getattr(args, "out", None):
        out_dir = Path(args.out)
    runs = getattr(args, "runs", 100) or 100
    (first, repeat_info) = _repeat_hashes(fixtures_dir, runs)
    matrix, comparison, witnesses = first
    metrics = compute_metrics(matrix, comparison, witnesses, repeat_info)
    _write_artifacts(out_dir, matrix, comparison, witnesses,
                     metrics, repeat_info)
    print(f"repeat-s0: {runs} runs, all_identical={repeat_info['all_identical']}, "
          f"hashes={repeat_info['hashes']}")
    return 0 if repeat_info["all_identical"] and metrics["verdict"] == "PASS" else 1



def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="resumematrix.cli")
    sub = parser.add_subparsers(dest="command", required=True)
    p_validate = sub.add_parser("validate-fixtures",
                                help="validate the frozen S0 fixture directory")
    p_validate.add_argument("--path", required=True,
                            help="fixture directory, e.g. fixtures/s0")
    p_verify = sub.add_parser("verify-s0",
                              help="run the full S0 matrix + 100-run repeat hash check")
    p_verify.add_argument("--fixtures", default=None,
                          help="fixture directory (default: fixtures/s0)")
    p_verify.add_argument("--out", default=None,
                          help="artifact directory (default: artifacts/s0)")
    p_verify.add_argument("--runs", type=int, default=100,
                          help="repeat runs for the hash gate (default 100)")
    p_repeat = sub.add_parser("repeat-s0",
                              help="repeat the S0 matrix and check hash identity")
    p_repeat.add_argument("--runs", type=int, default=100,
                          help="number of repeat runs (default 100)")
    p_repeat.add_argument("--fixtures", default=None,
                          help="fixture directory (default: fixtures/s0)")
    p_repeat.add_argument("--out", default=None,
                          help="artifact directory (default: artifacts/s0)")
    # T010 batch commands (implemented in .batch; imported here, after
    # this module is fully loaded, so batch.py can reuse the S0
    # helpers defined above without an import cycle).
    from . import batch as _batch
    _batch.register_subcommands(sub)
    # T011 release gate.
    from . import verify_release as _verify_release
    _verify_release.register_subcommands(sub)
    # T013 review gate (reviewer-implemented; see
    # cli/verify_review_pack.py -- not builder-provided).
    from . import verify_review_pack as _verify_review_pack
    _verify_review_pack.register_subcommands(sub)
    args = parser.parse_args(argv)
    if getattr(args, "func", None) is not None:
        return args.func(args)
    if args.command == "validate-fixtures":
        return cmd_validate_fixtures(Path(args.path))
    if args.command == "verify-s0":
        return cmd_verify_s0(args)
    if args.command == "repeat-s0":
        return cmd_repeat_s0(args)
    parser.error(f"unknown command {args.command!r}")
    return 2


if __name__ == "__main__":
    sys.exit(main())
