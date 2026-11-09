"""Test helpers for P019 T001 contract acceptance tests.

Stdlib-only on purpose: the venv ships pytest but no ``jsonschema``
package, and T001 must not install system packages. This module
implements exactly the JSON Schema subset frozen in contracts/:

- ``$ref`` to a local ``#/$defs/...`` fragment
- ``type`` (string or list of strings), ``const``, ``enum``
- ``required``, ``properties``, ``additionalProperties``
- ``pattern`` (strings only), ``minLength``/``maxLength``,
  ``minimum``/``maximum``, ``minItems``/``maxItems``,
  ``minProperties``/``maxProperties``, ``uniqueItems``, ``items``

It also implements the canonicalisation rules frozen in
contracts/CANONICAL_HASH.md: UTF-8, sorted keys, fixed number
rendering, fixed array order for set-like arrays, no non-deterministic
whitespace, wall-clock / UUID / machine-path values rejected, and
timestamp-like keys normalised away.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
from pathlib import Path

CONTRACTS_DIR = Path(__file__).resolve().parents[2] / "contracts"
REPO_ROOT = Path(__file__).resolve().parents[2]

# Keys that must never appear in a canonical result. They are dropped
# (normalised away), so a result with them hashes exactly like the same
# result without them. See contracts/CANONICAL_HASH.md.
EXCLUDED_KEYS = {
    "created_at",
    "updated_at",
    "run_started_at",
    "started_at",
    "finished_at",
    "wall_clock",
    "timestamp",
    "generated_at",
    "exported_at",
    "ui_state",
    "machine_path",
    "hostname",
    "pid",
    "cwd",
}

# Arrays whose order is NOT semantic: they are sets, so canonical form
# sorts them before hashing.
SET_ARRAY_KEYS = {"required", "reads", "writes"}

UUID_RE = re.compile(
    r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$"
)
ABS_PATH_RE = re.compile(r"^(?:/|[A-Za-z]:[\\/]|\\\\|~/)")


def load_json(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def _json_type(value):
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, int):
        return "integer"
    if isinstance(value, float):
        return "number"
    if isinstance(value, str):
        return "string"
    if isinstance(value, list):
        return "array"
    if isinstance(value, dict):
        return "object"
    raise TypeError(f"unsupported JSON value: {value!r}")


def _json_equals(a, b):
    """Strict JSON equality: bool is not int, 1 != 1.0 is allowed to be
    equal only when both are numbers of the same kind."""
    if isinstance(a, bool) or isinstance(b, bool):
        return type(a) is type(b) and a == b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return type(a) is type(b) and a == b
    if type(a) is not type(b):
        return False
    if isinstance(a, list):
        return len(a) == len(b) and all(_json_equals(x, y) for x, y in zip(a, b))
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(_json_equals(a[k], b[k]) for k in a)
    return a == b


def _resolve_ref(ref, root_schema):
    assert ref.startswith("#/"), f"only local refs supported: {ref}"
    node = root_schema
    for part in ref[2:].split("/"):
        node = node[part]
    return node


def validate(instance, schema, root_schema=None, path="$"):
    """Validate ``instance`` against the frozen schema subset.

    Returns a list of error strings (empty means valid).
    """
    if root_schema is None:
        root_schema = schema
    errors = []
    if "$ref" in schema:
        return validate(instance, _resolve_ref(schema["$ref"], root_schema),
                        root_schema, path)
    if "const" in schema and not _json_equals(instance, schema["const"]):
        errors.append(f"{path}: expected const {schema['const']!r}, got {instance!r}")
    if "enum" in schema and not any(_json_equals(instance, v) for v in schema["enum"]):
        errors.append(f"{path}: {instance!r} not in enum {schema['enum']!r}")
    if "type" in schema:
        allowed = schema["type"]
        if isinstance(allowed, str):
            allowed = [allowed]
        actual = _json_type(instance)
        # JSON Schema: "integer" matches ints; "number" matches ints and floats.
        ok = actual in allowed or (actual == "integer" and "number" in allowed)
        if not ok:
            errors.append(f"{path}: expected type {allowed}, got {actual}")
            return errors
    if isinstance(instance, dict):
        for key in schema.get("required", []):
            if key not in instance:
                errors.append(f"{path}: missing required field {key!r}")
        props = schema.get("properties", {})
        for key, value in instance.items():
            if key in props:
                errors.extend(validate(value, props[key], root_schema, f"{path}.{key}"))
            elif "additionalProperties" in schema:
                extra = schema["additionalProperties"]
                if extra is False:
                    errors.append(f"{path}: additional property {key!r} not allowed")
                elif isinstance(extra, dict):
                    errors.extend(validate(value, extra, root_schema, f"{path}.{key}"))
        if "minProperties" in schema and len(instance) < schema["minProperties"]:
            errors.append(f"{path}: fewer than {schema['minProperties']} properties")
        if "maxProperties" in schema and len(instance) > schema["maxProperties"]:
            errors.append(f"{path}: more than {schema['maxProperties']} properties")
    if isinstance(instance, str):
        if "pattern" in schema and not re.search(schema["pattern"], instance):
            errors.append(f"{path}: {instance!r} does not match {schema['pattern']!r}")
        if "minLength" in schema and len(instance) < schema["minLength"]:
            errors.append(f"{path}: string shorter than {schema['minLength']}")
        if "maxLength" in schema and len(instance) > schema["maxLength"]:
            errors.append(f"{path}: string longer than {schema['maxLength']}")
    if isinstance(instance, (int, float)) and not isinstance(instance, bool):
        if isinstance(instance, float) and not math.isfinite(instance):
            errors.append(f"{path}: non-finite number not allowed")
        if "minimum" in schema and instance < schema["minimum"]:
            errors.append(f"{path}: {instance} below minimum {schema['minimum']}")
        if "maximum" in schema and instance > schema["maximum"]:
            errors.append(f"{path}: {instance} above maximum {schema['maximum']}")
    if isinstance(instance, list):
        if "minItems" in schema and len(instance) < schema["minItems"]:
            errors.append(f"{path}: fewer than {schema['minItems']} items")
        if "maxItems" in schema and len(instance) > schema["maxItems"]:
            errors.append(f"{path}: more than {schema['maxItems']} items")
        if schema.get("uniqueItems"):
            seen = []
            for item in instance:
                if any(_json_equals(item, s) for s in seen):
                    errors.append(f"{path}: duplicate item {item!r} (uniqueItems)")
                    break
                seen.append(item)
        if "items" in schema:
            for i, item in enumerate(instance):
                errors.extend(validate(item, schema["items"], root_schema, f"{path}[{i}]"))
    return errors


def assert_valid(instance, schema, label=""):
    errors = validate(instance, schema)
    assert not errors, f"{label} should be valid, got errors: {errors}"


def assert_invalid(instance, schema, label=""):
    errors = validate(instance, schema)
    assert errors, f"{label} should be invalid, but validated clean: {instance!r}"


# ---------------------------------------------------------------------------
# Canonicalisation (contracts/CANONICAL_HASH.md)
# ---------------------------------------------------------------------------

def _check_string(value, path):
    if UUID_RE.match(value):
        raise ValueError(f"{path}: random UUID values are forbidden in canonical results: {value!r}")
    if ABS_PATH_RE.match(value):
        raise ValueError(f"{path}: machine paths are forbidden in canonical results: {value!r}")


def _canonical_json(value, key=None, path="$"):
    if value is None:
        return "null"
    if value is True:
        return "true"
    if value is False:
        return "false"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError(f"{path}: non-finite number forbidden: {value!r}")
        return repr(value)
    if isinstance(value, str):
        _check_string(value, path)
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, list):
        items = list(value)
        if key in SET_ARRAY_KEYS:
            items = sorted(items, key=lambda v: _canonical_json(v, path=path))
        elif key == "nodes":
            items = sorted(items, key=lambda n: n.get("node_id", "") if isinstance(n, dict) else "")
        elif key == "edges":
            items = sorted(
                items,
                key=lambda e: (
                    e.get("from", ""),
                    e.get("to", ""),
                    e.get("condition") or "",
                ) if isinstance(e, dict) else "",
            )
        return "[" + ",".join(_canonical_json(v, path=f"{path}[{i}]") for i, v in enumerate(items)) + "]"
    if isinstance(value, dict):
        parts = []
        for k in sorted(value):
            if k in EXCLUDED_KEYS:
                continue
            parts.append(
                json.dumps(k, ensure_ascii=False) + ":"
                + _canonical_json(value[k], key=k, path=f"{path}.{k}")
            )
        return "{" + ",".join(parts) + "}"
    raise TypeError(f"{path}: unsupported JSON value: {value!r}")


def canonical_bytes(value):
    """Canonical UTF-8 bytes of a JSON value (see CANONICAL_HASH.md)."""
    return _canonical_json(value).encode("utf-8")


def canonical_sha256(value):
    """SHA-256 hex digest of the canonical bytes of a JSON value."""
    return hashlib.sha256(canonical_bytes(value)).hexdigest()


# ---------------------------------------------------------------------------
# Semantic checks that JSON Schema alone cannot express.
# These mirror the rules documented in contracts/GRAPH_CONTRACT.md.
# ---------------------------------------------------------------------------

def check_graph_semantics(graph):
    """Cross-field graph rules. Returns a list of error strings."""
    errors = []
    nodes = graph.get("nodes", [])
    ids = [n.get("node_id") for n in nodes if isinstance(n, dict)]
    if len(ids) != len(set(ids)):
        errors.append("duplicate node_id")
    idset = set(ids)
    if graph.get("entry_node") not in idset:
        errors.append(f"entry_node {graph.get('entry_node')!r} is not a declared node")
    kinds = [n.get("kind") for n in nodes if isinstance(n, dict)]
    if kinds.count("start") != 1:
        errors.append(f"expected exactly one start node, found {kinds.count('start')}")
    if "terminal" not in kinds:
        errors.append("expected at least one terminal node")
    by_id = {n.get("node_id"): n for n in nodes if isinstance(n, dict)}
    for node in nodes:
        if not isinstance(node, dict):
            continue
        nid = node.get("node_id")
        kind = node.get("kind")
        if kind == "terminal" and node.get("next") is not None:
            errors.append(f"terminal node {nid!r} must have next=null")
        if kind != "terminal" and node.get("next") is None and not node.get("branches"):
            errors.append(f"non-terminal node {nid!r} has neither next nor branches")
        if kind != "conditional" and "branches" in node:
            errors.append(f"non-conditional node {nid!r} must not carry branches")
        if kind == "conditional":
            branches = node.get("branches") or {}
            for label, target in branches.items():
                if target not in idset:
                    errors.append(f"conditional node {nid!r} branch {label!r} targets unknown node {target!r}")
        nxt = node.get("next")
        if nxt is not None and nxt not in idset:
            errors.append(f"node {nid!r} next targets unknown node {nxt!r}")
    for edge in graph.get("edges", []):
        if edge.get("from") not in idset:
            errors.append(f"edge from unknown node {edge.get('from')!r}")
        if edge.get("to") not in idset:
            errors.append(f"edge to unknown node {edge.get('to')!r}")
    return errors


def _property_depth(prop, depth=1):
    """Nesting depth of a StateProperty/ToolParameter (1 = leaf)."""
    child = 0
    if isinstance(prop.get("items"), dict):
        child = max(child, _property_depth(prop["items"], depth + 1))
    if isinstance(prop.get("properties"), dict):
        for sub in prop["properties"].values():
            child = max(child, _property_depth(sub, depth + 1))
    return max(depth, child)


def check_state_schema_semantics(schema):
    """required ⊆ properties; nesting depth <= 3."""
    errors = []
    props = schema.get("properties", {})
    for key in schema.get("required", []):
        if key not in props:
            errors.append(f"required key {key!r} is not declared in properties")
    for name, prop in props.items():
        if _property_depth(prop) > 3:
            errors.append(f"property {name!r} nests deeper than 3 levels")
    return errors


def check_checkpoint_semantics(checkpoint):
    """pending_action kind rules (see CHECKPOINT_SCHEMA.json)."""
    errors = []
    pending = checkpoint.get("pending_action")
    if pending is None:
        return errors
    kind = pending.get("kind")
    if kind in ("tool_dispatch", "tool_result"):
        if "tool_name" not in pending:
            errors.append(f"pending_action kind {kind!r} requires tool_name")
        if "operation_id" not in pending:
            errors.append(f"pending_action kind {kind!r} requires operation_id")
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
    return errors
