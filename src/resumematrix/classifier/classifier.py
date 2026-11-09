"""Compatibility classification (P019 T005).

Turns a :func:`resumematrix.compare.compare_traces` ``PathDiff``
into exactly one of the four frozen classes
(``contracts/COMPATIBILITY_ENUMS.json``)::

    COMPATIBLE, MIGRATION_REQUIRED, INCOMPATIBLE, UNVERIFIABLE

Rules, in order (fail-closed throughout -- an unknown input is
never reported as compatible):

1. **UNVERIFIABLE** -- the diff is missing/malformed, either trace
   is ``unverifiable``, or the reference (Oracle) trace is not
   ``ok`` (there is no expected path to compare against).
2. **Actual trace blocked** -- the new engine could not resume:
   * no witness supplied -> **INCOMPATIBLE** (the resume cannot
     proceed as-is);
   * witness supplied but no witnessed diff supplied -> **UNVERIFIABLE**
     (a migration claim that has not been verified by re-running
     after applying the witness must never be trusted);
   * witnessed diff semantically equal with no protected loss and
     no wrong recovery node -> **MIGRATION_REQUIRED**;
   * otherwise -> **INCOMPATIBLE**.
3. **Actual trace ok but unsafe** -- silent protected-state loss,
   a wrong recovery (resume-start) node, or a tool routing error
   (wrong ``operation_id`` / unmapped parameter change) while the
   trace reports ``ok`` -> **INCOMPATIBLE**. A tool *name* change
   alone is not a routing error (identity is ``operation_id``).
4. **Actual trace ok, exact equal** -> **COMPATIBLE**, even when a
   witness record exists: the change does not touch the resume
   path, so no migration is needed.
5. **Actual trace ok, exact diffs but semantically equal**:
   * with a witness that explains the diff (semantic equality was
     computed under the witness mapping) -> **MIGRATION_REQUIRED**;
   * without a witness, where the only exact differences are
     name-level (node id / tool name) and identity is preserved by
     ``semantic_key`` / ``operation_id`` -> **COMPATIBLE**;
   * otherwise -> **INCOMPATIBLE**.
6. Anything else -> **INCOMPATIBLE**.

``classify_traces`` is the convenience entry point: it compares the
two traces, optionally compares a witnessed (post-migration) actual
trace as well, and classifies. ``confusion_matrix`` and
``summarise_results`` aggregate per-case results for the S0-style
evidence (per-case diff, classification confusion matrix, silent
loss and wrong-route counts).
"""

from __future__ import annotations

from resumematrix.compare import compare_traces

__all__ = [
    "CLASSIFICATIONS",
    "classify_case",
    "classify_traces",
    "confusion_matrix",
    "summarise_results",
]

CLASSIFICATIONS = (
    "COMPATIBLE",
    "MIGRATION_REQUIRED",
    "INCOMPATIBLE",
    "UNVERIFIABLE",
)


def _result(classification, reason, witness_id=None, **extra):
    out = {
        "classification": classification,
        "reason": reason,
        "witness_id": witness_id,
    }
    out.update(extra)
    return out


def _witness_id(witness):
    if isinstance(witness, dict):
        return witness.get("witness_id")
    return None


def classify_case(diff, witness=None, witnessed_diff=None):
    """Classify one case from its ``PathDiff``.

    ``witness`` is the fixture witness record for the case (or
    None). ``witnessed_diff`` is the ``PathDiff`` computed between
    the reference trace and the actual trace produced AFTER applying
    the witness to temporary copies and re-running the engine; it
    is required whenever a blocked raw run is to be rescued by a
    witness (rule 2). For an ``ok`` raw run, the raw diff itself --
    computed with the witness mapping -- is the verification
    (rule 5).
    """
    wid = _witness_id(witness)

    # Rule 1: fail-closed on anything unverifiable or malformed.
    if not isinstance(diff, dict) or not diff:
        return _result("UNVERIFIABLE",
                       "no comparison diff was supplied", wid)
    if diff.get("malformed_reason"):
        return _result("UNVERIFIABLE",
                       "malformed trace input: "
                       + str(diff["malformed_reason"]), wid)
    if diff.get("unverifiable"):
        return _result("UNVERIFIABLE",
                       "comparison is unverifiable: "
                       + "; ".join(diff.get("differences") or [])
                       or "unverifiable trace", wid)
    if diff.get("reference_status") != "ok":
        return _result("UNVERIFIABLE",
                       "reference (Oracle) trace is not ok: status="
                       + str(diff.get("reference_status")), wid)

    actual_status = diff.get("actual_status")

    # Rule 2: raw run blocked.
    if actual_status == "blocked":
        if witness is None:
            return _result(
                "INCOMPATIBLE",
                "new-engine resume blocked and no migration witness "
                "was supplied: "
                + "; ".join(diff.get("differences") or []), None)
        if not isinstance(witnessed_diff, dict) or not witnessed_diff:
            return _result(
                "UNVERIFIABLE",
                "migration witness supplied but the witnessed "
                "(post-migration) run was not verified; refusing to "
                "trust an unverified migration claim", wid)
        if witnessed_diff.get("unverifiable") or witnessed_diff.get(
                "malformed_reason"):
            return _result("UNVERIFIABLE",
                           "witnessed run is unverifiable", wid)
        if witnessed_diff.get("semantic_equal") and not \
                witnessed_diff.get("protected_state_loss") and not \
                witnessed_diff.get("wrong_recovery_node") and not \
                witnessed_diff.get("tool_routing_errors"):
            return _result(
                "MIGRATION_REQUIRED",
                "raw resume blocked, but the witnessed run follows "
                "the semantically equal path with no protected-state "
                "loss and no wrong recovery node", wid)
        return _result(
            "INCOMPATIBLE",
            "witnessed run does not restore the expected path: "
            + "; ".join(witnessed_diff.get("differences") or []), wid)

    if actual_status != "ok":
        return _result("UNVERIFIABLE",
                       "actual trace has unexpected status "
                       + repr(actual_status), wid)

    # Rule 3: ok on paper, unsafe in substance.
    if diff.get("silent_state_loss") or diff.get("protected_state_loss"):
        return _result(
            "INCOMPATIBLE",
            "protected state lost: "
            + ",".join(diff.get("protected_state_loss") or []), wid)
    if diff.get("wrong_recovery_node"):
        return _result(
            "INCOMPATIBLE",
            "wrong recovery node: resume starts at "
            f"{diff.get('resume_start_actual')!r}, expected "
            f"{diff.get('resume_start_reference')!r}", wid)
    if diff.get("tool_routing_errors"):
        return _result(
            "INCOMPATIBLE",
            f"{diff.get('tool_routing_errors')} tool routing error(s): "
            + "; ".join(diff.get("differences") or []), wid)

    # Rule 4: exact equal -> compatible, witness or not.
    if diff.get("exact_equal"):
        return _result(
            "COMPATIBLE",
            "old and new resume paths are exactly equal "
            "(ids, names, keys, terminal state)", wid)

    # Rule 5: exact diffs, semantically equal.
    if diff.get("semantic_equal"):
        if witness is not None:
            return _result(
                "MIGRATION_REQUIRED",
                "paths differ exactly but are semantically equal "
                "under the explicit witness mapping", wid)
        return _result(
            "COMPATIBLE",
            "paths differ only by name-level renames whose identity "
            "is preserved (semantic_key / operation_id); no "
            "migration is needed", None)

    # Rule 6: unexplained differences.
    return _result(
        "INCOMPATIBLE",
        "paths differ and are not semantically equal: "
        + "; ".join(diff.get("differences") or []), wid)


def classify_traces(reference, actual, protected_state_paths=None,
                    witness=None, witnessed_trace=None):
    """Compare and classify in one call.

    Returns ``(diff, result, witnessed_diff)`` where ``diff`` is the
    raw comparison, ``result`` the classification dict, and
    ``witnessed_diff`` the comparison against ``witnessed_trace``
    (None when no witnessed trace was supplied). ``witnessed_trace``
    must be an actual trace produced after applying ``witness`` to
    temporary copies and re-running the engine; T006 owns that
    application and re-run, T005 only compares its outcome.
    """
    diff = compare_traces(reference, actual,
                          protected_state_paths=protected_state_paths,
                          witness=witness)
    witnessed_diff = None
    if witnessed_trace is not None:
        witnessed_diff = compare_traces(
            reference, witnessed_trace,
            protected_state_paths=protected_state_paths,
            witness=witness)
    result = classify_case(diff, witness=witness,
                           witnessed_diff=witnessed_diff)
    return diff, result, witnessed_diff


def confusion_matrix(pairs):
    """Confusion matrix over (expected, actual) classification pairs.

    ``pairs`` is an iterable of ``(expected, actual)`` label strings.
    Unknown labels are counted under ``"UNKNOWN"`` and never merged
    into a compatible count. Returns a dict with the 4x4 matrix
    (rows expected, columns actual), totals, match/mismatch counts
    and the false-block count (expected COMPATIBLE, actual
    INCOMPATIBLE or UNVERIFIABLE).
    """
    labels = list(CLASSIFICATIONS)
    matrix = {exp: {act: 0 for act in labels} for exp in labels}
    unknown = {"expected": 0, "actual": 0}
    total = 0
    match = 0
    false_block = 0
    counts_actual = {label: 0 for label in labels}
    for expected, actual in pairs:
        total += 1
        exp = expected if expected in labels else "UNKNOWN"
        act = actual if actual in labels else "UNKNOWN"
        if exp == "UNKNOWN":
            unknown["expected"] += 1
        if act == "UNKNOWN":
            unknown["actual"] += 1
        if exp in matrix and act in matrix[exp]:
            matrix[exp][act] += 1
        if act in counts_actual:
            counts_actual[act] += 1
        if expected == actual and exp != "UNKNOWN":
            match += 1
        if expected == "COMPATIBLE" and actual in ("INCOMPATIBLE",
                                                    "UNVERIFIABLE"):
            false_block += 1
    return {
        "matrix": matrix,
        "total": total,
        "match": match,
        "mismatch": total - match,
        "false_block": false_block,
        "counts_actual": counts_actual,
        "unknown": unknown,
    }


def summarise_results(rows):
    """Aggregate S0-style evidence over per-case result rows.

    Each row is a dict with at least ``case_id``, ``expected_class``,
    ``actual_class`` and the ``diff`` dict (raw comparison). Returns
    counts: total, per-class actual counts, label match/mismatch,
    silent-state-loss cases, wrong-recovery-node cases, tool
    mis-routing cases, false blocks, and the confusion matrix.
    """
    pairs = [(r.get("expected_class"), r.get("actual_class"))
             for r in rows]
    matrix = confusion_matrix(pairs)
    silent_loss = sorted(
        r["case_id"] for r in rows
        if (r.get("diff") or {}).get("silent_state_loss"))
    wrong_node = sorted(
        r["case_id"] for r in rows
        if (r.get("diff") or {}).get("wrong_recovery_node")
        and r.get("actual_class") in ("COMPATIBLE", "MIGRATION_REQUIRED"))
    misrouted = sorted(
        r["case_id"] for r in rows
        if (r.get("diff") or {}).get("tool_routing_errors")
        and (r.get("diff") or {}).get("actual_status") == "ok")
    # NOTE: a blocked trace has no tool intents (the walk never
    # reached a tool node), so its raw-diff routing-error count is
    # not a mis-route -- only ok traces can mis-route a tool.
    return {
        "total": len(rows),
        "counts_actual": matrix["counts_actual"],
        "label_match": matrix["match"],
        "label_mismatch": matrix["mismatch"],
        "mismatched_case_ids": sorted(
            r["case_id"] for r in rows
            if r.get("expected_class") != r.get("actual_class")),
        "confusion_matrix": matrix["matrix"],
        "false_block": matrix["false_block"],
        "false_block_case_ids": sorted(
            r["case_id"] for r in rows
            if r.get("expected_class") == "COMPATIBLE"
            and r.get("actual_class") in ("INCOMPATIBLE", "UNVERIFIABLE")),
        "silent_state_loss": len(silent_loss),
        "silent_state_loss_case_ids": silent_loss,
        "wrong_recovery_node": len(wrong_node),
        "wrong_recovery_node_case_ids": wrong_node,
        "tool_misrouting_cases": len(misrouted),
        "tool_misrouting_case_ids": misrouted,
    }
