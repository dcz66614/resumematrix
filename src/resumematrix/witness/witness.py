"""Minimal migration witness generator (P019 T006).

For a case whose raw new-engine resume does not reproduce the
Oracle old-version expected path, derive the *smallest* migration
-- exactly one witness operation -- that restores the semantically
equal path, and verify it by applying it to temporary synthetic
copies and re-running the engine. The witness is a suggestion only:
it never writes back a real checkpoint, never changes a Golden
label, and never modifies the T004 engine or the T005
compare/classifier modules' public behaviour.

What may be read (and what may not):

* MAY read: the T005 ``PathDiff`` for the case, the old/new
  contracts (graph / state schema / tool contracts), the
  checkpoint, and the case's ``change`` record -- the *declared*
  version-change description (what was renamed, whether the new
  version declares a mapping). ``mapping_provided`` in ``change``
  is a declaration by the new version, not a label: it is the only
  honest basis for bridging a key/parameter rename, because
  applying a guessed rename and re-running would "verify" by
  construction (the comparison maps the new name back to the old
  one through the witness itself). A rename with no declared
  mapping is therefore never bridged -- the generator returns
  ``None`` and the case stays INCOMPATIBLE.
* NEVER reads: the fixture's ``migration_witness`` (that is the
  expected output, used only by tests as a cross-check), the
  frozen Golden labels in ``EXPECTED_LABELS.json``, or any
  ``oracle/`` / ``src/resume_engine_s0/`` internals.

Derivation (class-agnostic: no mutation class is consulted to
pick a rule; every rule is tried and the result must be unique):

1. ``exact_equal`` raw diff -> ``None``: no migration is needed,
   even when a rename exists somewhere off the resume path.
2. Unverifiable diff / non-``ok`` reference trace -> ``None``
   (fail-closed: there is no expected path to restore).
3. ``map_node``: a node id implicated by the diff (in the
   reference node path, or the checkpoint's paused node -- the
   AFTER_* pauses resume at the successor, so a renamed paused
   node never appears in the reference path) is absent from the
   new graph, and exactly one new-graph node carries the same
   ``semantic_key``. The stable semantic key is the identity, so
   no declaration is needed; a changed ``semantic_key`` yields no
   candidate.
4. ``map_state_key``: a protected key is lost (``protected_state_
   loss`` or ``terminal_state_only_reference``) AND the new
   version declares a mapping (``change.mapping_provided``) AND
   the schema diff is exactly one removed key / one added key.
   Without a declared mapping, no candidate -- name similarity
   (``lookup_result`` -> ``lookup_result_v2``) is never evidence.
5. ``cast_state_value``: exactly one state field narrowed
   ``number`` -> ``integer`` whose checkpoint value is integral,
   and the raw run is blocked. Lossy values (``2.5``) yield no
   candidate; the cast is lossless by construction and still
   verified by re-running.
6. ``map_tool_name``: exactly one tool keeps its ``operation_id``
   but changes ``tool_name``, and the renamed tool is implicated
   (a reference tool intent, the pending action, or a recorded
   call). Identity is ``operation_id``, so no declaration is
   needed; a changed ``operation_id`` yields no candidate.
7. ``map_tool_parameter``: exactly one tool's required parameters
   differ by one removed / one added name, the new version
   declares a mapping, and the old parameter is implicated (a
   reference intent, the pending action, or a recorded call).
   A removed parameter with no replacement yields no candidate.

Ambiguity is fail-closed: zero candidates -> ``None``; more than
one candidate -> ``None`` (the case cannot be migrated
unambiguously). A single candidate is still only a *proposal*:
:meth:`verify_witness` must confirm it on temporary copies before
anyone may trust it.

Application (:func:`apply_witness`) mirrors the frozen S0 witness
semantics (``resumematrix.cli.apply_witness``) operation for
operation, but lives here so this module never imports the CLI
(which would pull in the Oracle/S0 engine). It mutates only the
objects it is handed; callers pass deep copies.

Verification (:func:`verify_witness`) deep-copies the checkpoint,
new contracts and recorded calls, applies the witness, remaps the
node->tool-operation binding for ``map_node`` (the binding is
keyed by node id), re-runs the engine through an injected
``resume_new_fn`` (this module never imports the engine), and
compares the witnessed trace against the Oracle reference with
the frozen T005 comparator/classifier -- the raw diff handed to
the classifier is recomputed with the witness mapping, exactly as
``classifier.classify_traces`` does. ``validated`` is True only
when the witnessed run is semantically equal with no protected
loss, no wrong recovery node and no tool routing errors.
"""

from __future__ import annotations

import copy

from resumematrix.classifier import classify_case
from resumematrix.compare import compare_traces

__all__ = [
    "OPERATIONS",
    "apply_witness",
    "build_minimal_witness",
    "build_minimal_witness_detailed",
    "check_minimal",
    "verify_witness",
    "witness_for_case",
]

OPERATIONS = (
    "map_node",
    "map_state_key",
    "cast_state_value",
    "map_tool_name",
    "map_tool_parameter",
)

_NODE_PATH_PREFIX = "$.graph.nodes."
_STATE_PATH_PREFIX = "$.state."


# ----------------------------------------------------------------------
# Witness record construction
# ----------------------------------------------------------------------

def _precondition(operation, from_path, to_path):
    if operation == "map_node":
        return ("replacement node carries the same semantic_key as "
                "the old node and edges are rewired")
    if operation == "map_state_key":
        return "old value preserved under the new key (mapping declared)"
    if operation == "cast_state_value":
        return "value is integral (lossless cast to integer)"
    if operation == "map_tool_name":
        return "operation_id unchanged"
    if operation == "map_tool_parameter":
        return "mapping is explicit and value type unchanged"
    return ""


def _effect(operation, from_path, to_path):
    if operation == "map_node":
        return ("Resume continues through the replacement node with "
                "identical semantics.")
    if operation == "map_state_key":
        return "Reads on the resume path resolve to the preserved value."
    if operation == "cast_state_value":
        return "Value becomes an integer with no loss."
    if operation == "map_tool_name":
        return "Tool call routes to the same operation under its new name."
    if operation == "map_tool_parameter":
        return ("Pending/recorded tool call supplies the renamed "
                "parameter with the same value.")
    return ""


def _record(case_id, checkpoint_id, mutation_class, operation,
            from_path, to_path):
    return {
        "witness_id": f"WIT-{case_id}",
        "checkpoint_id": checkpoint_id,
        "mutation_class": mutation_class,
        "operation": operation,
        "from_path": from_path,
        "to_path": to_path,
        "precondition": _precondition(operation, from_path, to_path),
        "expected_semantic_effect": _effect(operation, from_path, to_path),
    }


# ----------------------------------------------------------------------
# Candidate derivation (one rule per frozen witness operation)
# ----------------------------------------------------------------------

def _graph_nodes(graph):
    nodes = {}
    for node in (graph or {}).get("nodes") or []:
        if isinstance(node, dict) and node.get("node_id"):
            nodes[node["node_id"]] = node
    return nodes


def _candidate_map_node(diff, checkpoint, old_graph, new_graph):
    """(candidate, note) for a renamed / replaced node, else (None, note)."""
    old_nodes = _graph_nodes(old_graph)
    new_nodes = _graph_nodes(new_graph)
    implicated = list(dict.fromkeys(
        list((diff or {}).get("node_path_reference") or [])
        + [(checkpoint or {}).get("paused_node_id")]))
    pairs = []
    for node_id in implicated:
        if not node_id or node_id in new_nodes or node_id not in old_nodes:
            continue
        key = old_nodes[node_id].get("semantic_key")
        replacements = [nid for nid, node in new_nodes.items()
                        if node.get("semantic_key") == key and nid != node_id]
        if len(replacements) == 1:
            pairs.append((node_id, replacements[0]))
    if not pairs:
        return None, "map_node: no implicated node has a unique same-semantic_key replacement"
    if len(pairs) > 1:
        return None, (f"map_node: ambiguous, {len(pairs)} implicated "
                      "nodes have replacements")
    old_id, new_id = pairs[0]
    return (("map_node", f"{_NODE_PATH_PREFIX}{old_id}",
             f"{_NODE_PATH_PREFIX}{new_id}"),
            f"map_node: {old_id!r} -> {new_id!r} (same semantic_key)")


def _candidate_map_state_key(diff, case, checkpoint, old_schema, new_schema):
    """(candidate, note); requires a *declared* mapping."""
    declared = ((case or {}).get("change") or {}).get("mapping_provided") is True
    if not declared:
        return None, ("map_state_key: no mapping declared by the new "
                      "version; refusing to bridge a rename by name "
                      "similarity")
    lost = set((diff or {}).get("protected_state_loss") or [])
    lost |= {f"{_STATE_PATH_PREFIX}{k}"
             for k in (diff or {}).get("terminal_state_only_reference") or []}
    old_props = set((old_schema or {}).get("properties") or {})
    new_props = set((new_schema or {}).get("properties") or {})
    removed = sorted(old_props - new_props)
    added = sorted(new_props - old_props)
    if len(removed) != 1 or len(added) != 1:
        return None, ("map_state_key: schema diff is not exactly one "
                      f"removed / one added key (removed={removed}, "
                      f"added={added})")
    old_key, new_key = removed[0], added[0]
    if f"{_STATE_PATH_PREFIX}{old_key}" not in lost:
        return None, (f"map_state_key: removed key {old_key!r} is not "
                      "among the lost protected keys")
    if old_key not in ((checkpoint or {}).get("state") or {}):
        return None, (f"map_state_key: removed key {old_key!r} is not "
                      "in the checkpoint state")
    return (("map_state_key", f"{_STATE_PATH_PREFIX}{old_key}",
             f"{_STATE_PATH_PREFIX}{new_key}"),
            f"map_state_key: {old_key!r} -> {new_key!r} (declared mapping)")


def _candidate_cast_state_value(diff, checkpoint, old_schema, new_schema):
    """(candidate, note); only a lossless integral cast qualifies."""
    if (diff or {}).get("actual_status") != "blocked":
        return None, "cast_state_value: raw run is not blocked"
    state = (checkpoint or {}).get("state") or {}
    old_props = (old_schema or {}).get("properties") or {}
    new_props = (new_schema or {}).get("properties") or {}
    fields = []
    for field in sorted(set(old_props) & set(new_props)):
        if (old_props[field] or {}).get("type") == "number" and \
                (new_props[field] or {}).get("type") == "integer":
            value = state.get(field)
            if isinstance(value, (int, float)) and not isinstance(value, bool) \
                    and float(value).is_integer():
                fields.append(field)
    if not fields:
        return None, ("cast_state_value: no number->integer narrowing "
                      "with an integral checkpoint value")
    if len(fields) > 1:
        return None, (f"cast_state_value: ambiguous, {len(fields)} "
                      "integral narrowable fields")
    field = fields[0]
    return (("cast_state_value", f"{_STATE_PATH_PREFIX}{field}",
             f"{_STATE_PATH_PREFIX}{field}"),
            f"cast_state_value: {field!r} = {state[field]!r} (integral)")


def _candidate_map_tool_name(diff, checkpoint, recorded_calls,
                             old_tools, new_tools):
    """(candidate, note); identity is operation_id, never the name."""
    by_op_old = {t.get("operation_id"): t for t in (old_tools or [])
                 if isinstance(t, dict) and t.get("operation_id")}
    by_op_new = {t.get("operation_id"): t for t in (new_tools or [])
                 if isinstance(t, dict) and t.get("operation_id")}
    renames = []
    for op, old in by_op_old.items():
        new = by_op_new.get(op)
        if new is not None and new.get("tool_name") != old.get("tool_name"):
            renames.append((old.get("tool_name"), new.get("tool_name"), op))
    if not renames:
        return None, "map_tool_name: no tool keeps its operation_id under a new name"
    if len(renames) > 1:
        return None, (f"map_tool_name: ambiguous, {len(renames)} tools "
                      "renamed with operation_id preserved")
    old_name, new_name, op = renames[0]
    implicated = (
        any(t.get("operation_id") == op
            for t in (diff or {}).get("tool_intent_reference") or [])
        or ((checkpoint or {}).get("pending_action") or {}).get("tool_name") == old_name
        or any(call.get("tool_name") == old_name
               for call in (recorded_calls or [])))
    if not implicated:
        return None, (f"map_tool_name: renamed tool {old_name!r} is not "
                      "implicated by the reference intents, pending "
                      "action or recorded calls")
    return (("map_tool_name", old_name, new_name),
            f"map_tool_name: {old_name!r} -> {new_name!r} (operation_id {op!r})")


def _candidate_map_tool_parameter(diff, case, checkpoint, recorded_calls,
                                  old_tools, new_tools):
    """(candidate, note); requires a *declared* mapping."""
    declared = ((case or {}).get("change") or {}).get("mapping_provided") is True
    if not declared:
        return None, ("map_tool_parameter: no mapping declared by the "
                      "new version; refusing to bridge a parameter "
                      "rename by name similarity")
    by_op_old = {t.get("operation_id"): t for t in (old_tools or [])
                 if isinstance(t, dict) and t.get("operation_id")}
    by_op_new = {t.get("operation_id"): t for t in (new_tools or [])
                 if isinstance(t, dict) and t.get("operation_id")}
    pairs = []
    for op, old in by_op_old.items():
        new = by_op_new.get(op)
        if new is None:
            continue
        old_req = set(((old.get("parameters_schema") or {}).get("required")) or [])
        new_req = set(((new.get("parameters_schema") or {}).get("required")) or [])
        removed = sorted(old_req - new_req)
        added = sorted(new_req - old_req)
        if len(removed) == 1 and len(added) == 1:
            pairs.append((removed[0], added[0], op))
    if not pairs:
        return None, ("map_tool_parameter: no tool's required parameters "
                      "differ by exactly one removed / one added name")
    if len(pairs) > 1:
        return None, (f"map_tool_parameter: ambiguous, {len(pairs)} "
                      "tools have a one-to-one parameter rename")
    old_param, new_param, op = pairs[0]
    implicated = (
        any(t.get("operation_id") == op and old_param in (t.get("parameters") or {})
            for t in (diff or {}).get("tool_intent_reference") or [])
        or old_param in (((checkpoint or {}).get("pending_action") or {}).get("parameters") or {})
        or any(old_param in (call.get("parameters") or {})
               for call in (recorded_calls or [])))
    if not implicated:
        return None, (f"map_tool_parameter: old parameter {old_param!r} "
                      "is not implicated by the reference intents, "
                      "pending action or recorded calls")
    return (("map_tool_parameter", old_param, new_param),
            f"map_tool_parameter: {old_param!r} -> {new_param!r} "
            f"(operation {op!r}, declared mapping)")


def _derive_candidates(diff, case, checkpoint, old_graph, new_graph,
                       old_schema, new_schema, old_tools, new_tools,
                       recorded_calls):
    """All derivable single-operation candidates with notes."""
    rules = [
        _candidate_map_node(diff, checkpoint, old_graph, new_graph),
        _candidate_map_state_key(diff, case, checkpoint, old_schema, new_schema),
        _candidate_cast_state_value(diff, checkpoint, old_schema, new_schema),
        _candidate_map_tool_name(diff, checkpoint, recorded_calls,
                                 old_tools, new_tools),
        _candidate_map_tool_parameter(diff, case, checkpoint, recorded_calls,
                                      old_tools, new_tools),
    ]
    candidates = [c for c, _ in rules if c is not None]
    notes = [note for _, note in rules]
    return candidates, notes


# ----------------------------------------------------------------------
# Generation entry points
# ----------------------------------------------------------------------

def build_minimal_witness_detailed(diff, *, case_id, checkpoint_id,
                                   mutation_class, case, checkpoint,
                                   old_graph, new_graph, old_schema,
                                   new_schema, old_tools, new_tools,
                                   recorded_calls=None):
    """Derive the minimal witness for one case, with a derivation note.

    Returns ``{"witness": witness-or-None, "candidates": [...],
    "note": str}``. ``case`` is the mutation-case record; only its
    ``change`` (declared version-change description) is read -- its
    ``migration_witness`` and any Golden label are never touched.
    """
    if not isinstance(diff, dict) or not diff:
        return {"witness": None, "candidates": [],
                "note": "no comparison diff was supplied"}
    if diff.get("malformed_reason") or diff.get("unverifiable"):
        return {"witness": None, "candidates": [],
                "note": "comparison is unverifiable; refusing to derive a witness"}
    if diff.get("reference_status") != "ok":
        return {"witness": None, "candidates": [],
                "note": "reference (Oracle) trace is not ok; no expected path to restore"}
    if diff.get("exact_equal"):
        return {"witness": None, "candidates": [],
                "note": "raw run is already exactly equal; no migration needed"}
    candidates, notes = _derive_candidates(
        diff, case, checkpoint, old_graph, new_graph, old_schema,
        new_schema, old_tools, new_tools, recorded_calls or [])
    if not candidates:
        return {"witness": None, "candidates": [],
                "note": "no derivable migration: " + "; ".join(notes)}
    if len(candidates) > 1:
        return {"witness": None, "candidates": list(candidates),
                "note": (f"ambiguous migration: {len(candidates)} "
                         "candidates: " + ", ".join(
                             f"{op} {f} -> {t}" for op, f, t in candidates))}
    operation, from_path, to_path = candidates[0]
    witness = _record(case_id, checkpoint_id, mutation_class, operation,
                      from_path, to_path)
    op_order = ("map_node", "map_state_key", "cast_state_value",
                "map_tool_name", "map_tool_parameter")
    note = notes[op_order.index(operation)]
    return {"witness": witness, "candidates": list(candidates),
            "note": note}


def build_minimal_witness(diff, *, case_id, checkpoint_id, mutation_class,
                          case, checkpoint, old_graph, new_graph,
                          old_schema, new_schema, old_tools, new_tools,
                          recorded_calls=None):
    """Derive the minimal (single-operation) witness, or None.

    See :func:`build_minimal_witness_detailed` for the derivation
    rules and the fail-closed guarantees. This is the ``build_
    minimal_witness(diff, contract)`` interface of the plan §8.1:
    the ``contract`` is passed as the old/new graph, state schema
    and tool contracts plus the case/checkpoint context.
    """
    return build_minimal_witness_detailed(
        diff, case_id=case_id, checkpoint_id=checkpoint_id,
        mutation_class=mutation_class, case=case, checkpoint=checkpoint,
        old_graph=old_graph, new_graph=new_graph, old_schema=old_schema,
        new_schema=new_schema, old_tools=old_tools, new_tools=new_tools,
        recorded_calls=recorded_calls)["witness"]


# ----------------------------------------------------------------------
# Application (temporary synthetic copies only)
# ----------------------------------------------------------------------

def _node_id_from_path(path):
    if isinstance(path, str) and path.startswith(_NODE_PATH_PREFIX):
        return path[len(_NODE_PATH_PREFIX):]
    return path


def apply_witness(witness, checkpoint, graph, schema, tools, recorded):
    """Apply one witness to the objects handed in; error string or None.

    Mutates ONLY the passed-in objects -- callers pass deep copies
    of the checkpoint, new graph/schema/tools and recorded calls, so
    the original fixture objects are never touched. Semantics mirror
    the frozen S0 witness application operation for operation:

    * ``map_node``: the checkpoint's paused node / completed path
      move to the replacement node id.
    * ``map_state_key``: the checkpoint state key moves old -> new
      and the graph nodes' reads/writes are rewritten.
    * ``cast_state_value``: the checkpoint value is cast to int;
      a missing, non-numeric or non-integral value is an error.
    * ``map_tool_name``: pending action and recorded calls move to
      the new tool name.
    * ``map_tool_parameter``: pending action and recorded calls
      rename the parameter.
    """
    if not isinstance(witness, dict):
        return "witness is not an object"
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


# ----------------------------------------------------------------------
# Verification (apply to temp copies, re-run, compare, classify)
# ----------------------------------------------------------------------

def verify_witness(witness, reference_trace, raw_trace, *, checkpoint,
                   new_graph, new_schema, new_tools, node_tool_ops,
                   recorded_calls, protected_state_paths, resume_new_fn):
    """Verify a witness on temporary synthetic copies.

    Returns a JSON-serialisable dict: ``validated`` (bool),
    ``apply_error`` (str or None), ``witnessed_status``,
    ``witnessed_node_path``, ``witnessed_diff`` (the T005
    comparison against the reference trace), ``classification``
    and ``reason`` (the classifier's reason). The caller's
    checkpoint / contracts / recorded calls are deep-copied first
    and never mutated; ``resume_new_fn`` is the T004 engine entry
    point, injected so this module never imports the engine.

    The classification follows the frozen T005 contract
    (``classifier.classify_traces``): the *raw* diff handed to the
    classifier is recomputed WITH the witness mapping, because the
    mapping is the semantic normalisation the witness declares
    (a renamed parameter is not a routing error once mapped).
    The witnessed diff is the comparison against the trace
    produced AFTER applying the witness to temporary copies and
    re-running -- that re-run, not the mapping, is the verification.
    """
    if not isinstance(witness, dict) or not witness.get("operation"):
        return {"validated": False, "apply_error": "no witness supplied",
                "witnessed_status": None, "witnessed_node_path": None,
                "witnessed_diff": None, "raw_diff_with_witness": None,
                "classification": "UNVERIFIABLE",
                "reason": "no witness supplied"}
    cp2 = copy.deepcopy(checkpoint)
    g2 = copy.deepcopy(new_graph)
    s2 = copy.deepcopy(new_schema)
    t2 = copy.deepcopy(new_tools)
    rec2 = copy.deepcopy(recorded_calls or [])
    err = apply_witness(witness, cp2, g2, s2, t2, rec2)
    if err is not None:
        return {"validated": False, "apply_error": err,
                "witnessed_status": None, "witnessed_node_path": None,
                "witnessed_diff": None, "raw_diff_with_witness": None,
                "classification": "UNVERIFIABLE",
                "reason": f"witness application failed: {err}"}
    ops2 = dict(node_tool_ops or {})
    if witness.get("operation") == "map_node":
        old_id = _node_id_from_path(witness.get("from_path"))
        new_id = _node_id_from_path(witness.get("to_path"))
        ops2 = {new_id if k == old_id else k: v
                for k, v in ops2.items()}
    witnessed = resume_new_fn(cp2, g2, s2, t2, ops2, rec2)
    raw_diff_with_witness = compare_traces(
        reference_trace, raw_trace,
        protected_state_paths=protected_state_paths, witness=witness)
    witnessed_diff = compare_traces(
        reference_trace, witnessed,
        protected_state_paths=protected_state_paths, witness=witness)
    result = classify_case(raw_diff_with_witness, witness=witness,
                           witnessed_diff=witnessed_diff)
    validated = bool(
        witnessed.get("status") == "ok"
        and witnessed_diff.get("semantic_equal")
        and not witnessed_diff.get("protected_state_loss")
        and not witnessed_diff.get("wrong_recovery_node")
        and not witnessed_diff.get("tool_routing_errors")
        and result.get("classification") == "MIGRATION_REQUIRED")
    return {"validated": validated, "apply_error": None,
            "witnessed_status": witnessed.get("status"),
            "witnessed_node_path": list(witnessed.get("node_path") or []),
            "witnessed_diff": witnessed_diff,
            "raw_diff_with_witness": raw_diff_with_witness,
            "classification": result.get("classification"),
            "reason": result.get("reason")}


def check_minimal(witness, raw_diff, verification):
    """Is ``witness`` minimal for this case? (single op, needed, verified).

    Returns ``(ok, reason)``. Minimal means: exactly one frozen
    operation; the raw run was not already exactly equal (the
    witness is *needed*); and the verification validated (the
    witness is *sufficient* -- removing it leaves the raw outcome).
    """
    if not isinstance(witness, dict):
        return False, "no witness was generated"
    if witness.get("operation") not in OPERATIONS:
        return False, (f"unknown operation {witness.get('operation')!r}")
    if isinstance(raw_diff, dict) and raw_diff.get("exact_equal"):
        return False, "raw run was already exactly equal; witness is not needed"
    if not isinstance(verification, dict) or not verification.get("validated"):
        return False, "witness was not verified on a temporary copy"
    return True, "single operation, needed by the raw diff, verified by re-run"


def witness_for_case(case, reference_trace, raw_trace, raw_diff, *,
                     checkpoint, old_graph, new_graph, old_schema,
                     new_schema, old_tools, new_tools, node_tool_ops,
                     recorded_calls, protected_state_paths, resume_new_fn):
    """Full T006 pipeline for one case: derive, verify, classify.

    Returns ``{"witness", "verification", "classification",
    "reason", "derivation_note"}``. The classification is the
    frozen T005 classifier's verdict on the (raw diff, witness,
    witnessed diff) triple; with no witness it is the verdict on
    the raw diff alone. Nothing here writes back any checkpoint
    or fixture: verification runs only on deep copies.
    """
    detailed = build_minimal_witness_detailed(
        raw_diff, case_id=case.get("case_id"),
        checkpoint_id=case.get("checkpoint_id"),
        mutation_class=case.get("mutation_class"), case=case,
        checkpoint=checkpoint, old_graph=old_graph, new_graph=new_graph,
        old_schema=old_schema, new_schema=new_schema,
        old_tools=old_tools, new_tools=new_tools,
        recorded_calls=recorded_calls)
    witness = detailed["witness"]
    if witness is None:
        result = classify_case(raw_diff)
        return {"witness": None, "verification": None,
                "classification": result.get("classification"),
                "reason": result.get("reason"),
                "derivation_note": detailed["note"]}
    verification = verify_witness(
        witness, reference_trace, raw_trace, checkpoint=checkpoint,
        new_graph=new_graph, new_schema=new_schema, new_tools=new_tools,
        node_tool_ops=node_tool_ops, recorded_calls=recorded_calls,
        protected_state_paths=protected_state_paths,
        resume_new_fn=resume_new_fn)
    # A proposed witness that does not verify is discarded, not
    # trusted: fail-closed, exactly as the T005 classifier does
    # for an unverified witnessed run.
    return {"witness": witness, "verification": verification,
            "classification": verification.get("classification"),
            "reason": verification.get("reason"),
            "derivation_note": detailed["note"]}
