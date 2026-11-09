"""Deterministic value / parameter checking (P019 T004, stdlib only).

Frozen-subset JSON Schema checking for state values and tool-call
parameters, shared by the resume engine. No code execution, no
external input: a value is either a JSON value satisfying the
declared property, or it is a problem string.
"""

from __future__ import annotations


def value_problems(value, prop, path):
    """Return a list of problems for ``value`` against ``prop``.

    ``prop`` is one frozen state/tool property (``{"type": ...}`` plus
    optional ``minLength`` / ``maxLength`` / ``minimum`` / ``maximum`` /
    ``required`` / ``properties`` / ``items``). An unknown ``type`` is
    itself a problem -- the engine never guesses a meaning for it.
    """
    problems = []
    ptype = (prop or {}).get("type")
    if ptype == "string":
        if not isinstance(value, str):
            problems.append(f"{path}: expected string, got {value!r}")
        else:
            if "minLength" in prop and len(value) < prop["minLength"]:
                problems.append(f"{path}: shorter than minLength")
            if "maxLength" in prop and len(value) > prop["maxLength"]:
                problems.append(f"{path}: longer than maxLength")
    elif ptype == "integer":
        if isinstance(value, bool) or not isinstance(value, int):
            problems.append(f"{path}: expected integer, got {value!r}")
        else:
            if "minimum" in prop and value < prop["minimum"]:
                problems.append(f"{path}: below minimum {prop['minimum']}")
            if "maximum" in prop and value > prop["maximum"]:
                problems.append(f"{path}: above maximum {prop['maximum']}")
    elif ptype == "number":
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            problems.append(f"{path}: expected number, got {value!r}")
    elif ptype == "boolean":
        if not isinstance(value, bool):
            problems.append(f"{path}: expected boolean, got {value!r}")
    elif ptype == "object":
        if not isinstance(value, dict):
            problems.append(f"{path}: expected object, got {value!r}")
        else:
            for key in prop.get("required", []):
                if key not in value:
                    problems.append(f"{path}: missing required key {key!r}")
            for key, sub in (prop.get("properties") or {}).items():
                if key in value:
                    problems.extend(
                        value_problems(value[key], sub, f"{path}.{key}"))
    elif ptype == "array":
        if not isinstance(value, list):
            problems.append(f"{path}: expected array, got {value!r}")
        elif "items" in prop:
            for i, item in enumerate(value):
                problems.extend(
                    value_problems(item, prop["items"], f"{path}[{i}]"))
    elif ptype == "null":
        if value is not None:
            problems.append(f"{path}: expected null, got {value!r}")
    else:
        problems.append(f"{path}: unsupported type {ptype!r}")
    return problems


def parameter_problems(params, contract):
    """Validate tool-call ``params`` against a tool contract.

    Returns a list of problems (empty = valid). Unknown parameters
    are rejected when ``additionalProperties`` is ``false``; missing
    required parameters are rejected; declared parameters are
    value-checked with :func:`value_problems`.
    """
    schema = (contract or {}).get("parameters_schema") or {}
    props = schema.get("properties") or {}
    required = schema.get("required") or []
    problems = []
    if not isinstance(params, dict):
        return ["parameters are not an object"]
    for key in required:
        if key not in params:
            problems.append(f"missing required parameter {key!r}")
    if schema.get("additionalProperties") is False:
        for key in params:
            if key not in props:
                problems.append(f"unknown parameter {key!r}")
    for key, value in params.items():
        if key in props:
            problems.extend(
                value_problems(value, props[key], f"parameters.{key}"))
    return problems
