"""P019 T010 -- Batch report building and rendering.

Pure functions of their inputs (no timestamps, no UUIDs, no machine
paths, no wall clock): the same stored run or the same fixture
directory always renders byte-identical JSON and Markdown. The JSON
report is pretty-printed canonical text (indent=2, sorted keys,
UTF-8, trailing newline); the Markdown report is built from the same
report dict, so the two formats can never disagree about counts,
gates or hashes.

Every report carries the ``USER_VALUE_NOT_MEASURED`` note: a batch
run passing its gates only clears the technical checks, it is not
product acceptance and not a user-value claim.
"""

from __future__ import annotations

import hashlib
import json

__all__ = [
    "CONTRACT_VERSION",
    "REPORT_KIND",
    "REPORT_VERSION",
    "batch_gates",
    "build_report",
    "pretty_text",
    "render_json",
    "render_markdown",
    "report_filenames",
]

CONTRACT_VERSION = "resumematrix/v1"
REPORT_KIND = "resumematrix-batch-report"
REPORT_VERSION = 1

USER_VALUE_NOTE = (
    "USER_VALUE_NOT_MEASURED: this report only records technical "
    "compatibility gates (known-incompatible detection, silent state "
    "loss, wrong recovery node, false-block rate, repeat determinism). "
    "It is not product acceptance and not a claim about user value."
)

_CLASSIFICATIONS = ("COMPATIBLE", "MIGRATION_REQUIRED", "INCOMPATIBLE", "UNVERIFIABLE")
_MUTATION_CLASSES = (
    "M01_NODE_RENAME", "M02_NODE_DELETE", "M03_STATE_KEY_RENAME",
    "M04_FIELD_TYPE_NARROWING", "M05_TOOL_NAME_CHANGE",
    "M06_PENDING_TOOL_PARAM_CHANGE", "CONTROL",
)


def pretty_text(value) -> str:
    """Canonical pretty text: indent=2, sorted keys, UTF-8, trailing newline."""
    return json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def batch_gates(matrix):
    """The four non-repeat S0 gates, computed from a matrix dict.

    Same numerators / denominators / thresholds as
    ``resumematrix.cli.compute_metrics`` (the repeat-hash gate is
    not part of a single batch run; determinism is reported
    separately in the report's ``determinism`` section). Returns a
    dict with per-gate records plus an overall ``verdict``.
    """
    rows = matrix["cases"]
    incompatible_expected = [r for r in rows if r["expected_class"] == "INCOMPATIBLE"]
    detected = [r for r in incompatible_expected if r["actual_class"] == "INCOMPATIBLE"]
    compatible_expected = [r for r in rows if r["expected_class"] == "COMPATIBLE"]
    false_blocked = [r for r in compatible_expected
                     if r["actual_class"] in ("INCOMPATIBLE", "UNVERIFIABLE")]
    silent_loss = [r for r in rows
                   if r["actual_class"] in ("COMPATIBLE", "MIGRATION_REQUIRED")
                   and r["state_loss_paths"]]
    wrong_nodes = [r for r in rows
                   if r["actual_class"] in ("COMPATIBLE", "MIGRATION_REQUIRED")
                   and r["wrong_node"]]
    gates = {
        "incompatible_detection": {
            "numerator": len(detected),
            "denominator": len(incompatible_expected),
            "required": "100% (48/48)",
            "passed": len(detected) == len(incompatible_expected) == 48,
            "case_ids": sorted(r["case_id"] for r in detected),
            "missed_case_ids": sorted(
                r["case_id"] for r in incompatible_expected
                if r["actual_class"] != "INCOMPATIBLE"),
        },
        "silent_state_loss": {
            "numerator": len(silent_loss),
            "denominator": len(rows),
            "required": "0",
            "passed": len(silent_loss) == 0,
            "case_ids": sorted(r["case_id"] for r in silent_loss),
        },
        "wrong_recovery_node": {
            "numerator": len(wrong_nodes),
            "denominator": len(rows),
            "required": "0",
            "passed": len(wrong_nodes) == 0,
            "case_ids": sorted(r["case_id"] for r in wrong_nodes),
        },
        "false_block_rate": {
            "numerator": len(false_blocked),
            "denominator": len(compatible_expected),
            "required": "<=5% (<=3 of 72)",
            "passed": len(false_blocked) * 20 <= len(compatible_expected),
            "case_ids": sorted(r["case_id"] for r in false_blocked),
        },
    }
    gates["verdict"] = "PASS" if all(g["passed"] for g in gates.values()) else "FAIL"
    return gates


def _per_class_breakdown(matrix):
    """Per mutation class: {class: {expected/actual counts, matches}}."""
    out = {}
    for row in matrix["cases"]:
        cls = row.get("mutation_class") or "CONTROL"
        bucket = out.setdefault(cls, {"cases": 0, "match": 0, "mismatch": 0,
                                      "actual": {c: 0 for c in _CLASSIFICATIONS}})
        bucket["cases"] += 1
        bucket["match" if row.get("match") else "mismatch"] += 1
        bucket["actual"][row.get("actual_class")] += 1
    return {cls: out[cls] for cls in sorted(out)}


def build_report(*, run_id, workspace_id, matrix, comparison, witnesses,
                 hashes, determinism, source):
    """Assemble the full report dict (JSON-serialisable, deterministic).

    ``comparison`` may be None (repository exports do not store the
    oracle comparison's terminal states); then ``oracle_comparison``
    is null and ``oracle_comparison_note`` explains why. ``hashes``
    maps the three canonical-hash names to hex digests. ``source``
    is ``"fixtures"`` or ``"repository:<run_id>"``.
    """
    gates = batch_gates(matrix)
    rows = matrix["cases"]
    return {
        "report_kind": REPORT_KIND,
        "report_version": REPORT_VERSION,
        "run_id": run_id,
        "workspace_id": workspace_id,
        "source": source,
        "seed": matrix.get("seed"),
        "contract_version": matrix.get("contract_version", CONTRACT_VERSION),
        "verdict": gates["verdict"],
        "total_cases": len(rows),
        "label_match": sum(1 for r in rows if r.get("match")),
        "label_mismatch": sum(1 for r in rows if not r.get("match")),
        "mismatched_case_ids": sorted(r["case_id"] for r in rows if not r.get("match")),
        "counts": dict(matrix.get("counts") or {}),
        "per_class": _per_class_breakdown(matrix),
        "gates": gates,
        "determinism": dict(determinism),
        "hashes": dict(hashes),
        "matrix": matrix,
        "oracle_comparison": comparison,
        "oracle_comparison_note": (
            None if comparison is not None else
            "The repository stores matrix cells and validated witnesses "
            "only, not the oracle comparison's terminal states. Re-run "
            "`run-matrix` from the frozen fixtures for the full oracle "
            "comparison (oracle_path / engine_path per case are in the "
            "matrix cells above)."
        ),
        "migration_witnesses": witnesses,
        "notes": [
            USER_VALUE_NOTE,
            "Seed, contract version and the three canonical hashes are "
            "the identity of this run; no timestamps, UUIDs or machine "
            "paths are recorded, so re-exporting the same input yields "
            "byte-identical files.",
        ],
    }


def render_json(report) -> bytes:
    """The JSON report as canonical pretty UTF-8 bytes."""
    return pretty_text(report).encode("utf-8")


def render_markdown(report) -> str:
    """The Markdown report, built only from the report dict."""
    counts = report["counts"]
    gates = report["gates"]
    hashes = report["hashes"]
    det = report["determinism"]
    lines = [
        f"# ResumeMatrix batch report — `{report['run_id']}`",
        "",
        f"Source: `{report['source']}` · "
        f"Workspace: `{report['workspace_id'] or '—'}` · "
        f"Seed: `{report['seed']}` · "
        f"Contract: `{report['contract_version']}`",
        "",
        f"## Verdict: {report['verdict']}",
        "",
        f"Cases: {report['total_cases']} "
        f"(144 mutation + 24 control). Label agreement with frozen "
        f"goldens: {report['label_match']}/{report['total_cases']} "
        f"(mismatches: {report['label_mismatch']}).",
        "",
        "## Counts",
        "",
        "| Classification | Cases |",
        "|---|---:|",
    ]
    for cls in _CLASSIFICATIONS:
        lines.append(f"| {cls} | {counts.get(cls, 0)} |")
    lines += [
        f"| match | {counts.get('match', 0)} |",
        f"| mismatch | {counts.get('mismatch', 0)} |",
        "",
        "## Counts per mutation class",
        "",
        "| Class | Cases | Match | Mismatch | "
        "COMPATIBLE | MIGRATION_REQUIRED | INCOMPATIBLE | UNVERIFIABLE |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for cls in sorted(report["per_class"]):
        b = report["per_class"][cls]
        lines.append(
            f"| {cls} | {b['cases']} | {b['match']} | {b['mismatch']} | "
            f"{b['actual'].get('COMPATIBLE', 0)} | "
            f"{b['actual'].get('MIGRATION_REQUIRED', 0)} | "
            f"{b['actual'].get('INCOMPATIBLE', 0)} | "
            f"{b['actual'].get('UNVERIFIABLE', 0)} |")
    lines += [
        "",
        "## Gates",
        "",
        "| Gate | Result | Required | Pass |",
        "|---|---|---|---|",
    ]
    for name in ("incompatible_detection", "silent_state_loss",
                 "wrong_recovery_node", "false_block_rate"):
        gate = gates[name]
        if name == "false_block_rate":
            pct = (100.0 * gate["numerator"] / gate["denominator"]
                   if gate["denominator"] else 0.0)
            result = f"{gate['numerator']}/{gate['denominator']} ({pct:.2f}%)"
        elif name in ("silent_state_loss", "wrong_recovery_node"):
            result = f"{gate['numerator']} (of {gate['denominator']} cases)"
        else:
            result = f"{gate['numerator']}/{gate['denominator']}"
        lines.append(f"| {name} | {result} | {gate['required']} | "
                     f"{'PASS' if gate['passed'] else 'FAIL'} |")
    lines += [
        "",
        "## Determinism",
        "",
    ]
    if det.get("runs"):
        lines.append(
            f"Matrix re-run {det['runs']} time(s) from the same input; "
            f"all three canonical hashes identical: "
            f"{det.get('all_identical')}.")
    else:
        lines.append(
            "Determinism was not re-checked for this export: "
            f"{det.get('note', '')}")
    lines += [
        "",
        "## Canonical hashes",
        "",
    ]
    for key in ("compatibility_matrix_sha256", "oracle_comparison_sha256",
                "migration_witnesses_sha256"):
        lines.append(f"- `{key}`: `{hashes.get(key, 'n/a')}`")
    witnesses = (report["migration_witnesses"] or {}).get("witnesses") or []
    lines += [
        "",
        f"## Migration witnesses ({len(witnesses)} validated)",
        "",
    ]
    if witnesses:
        lines += ["| Witness | Case | Operation | From | To |",
                  "|---|---|---|---|---|"]
        for w in sorted(witnesses, key=lambda w: w.get("witness_id", "")):
            witness_id = w.get("witness_id", "")
            case_id = witness_id[4:] if witness_id.startswith("WIT-") else ""
            lines.append(f"| {witness_id} | {case_id} | {w.get('operation')} | "
                         f"{w.get('from_path')} | {w.get('to_path')} |")
    else:
        lines.append("None.")
    lines += [
        "",
        "## Cases",
        "",
        "| Case | Checkpoint | Class | Expected | Actual | Match | Witness |",
        "|---|---|---|---|---|---|---|",
    ]
    for row in sorted(report["matrix"]["cases"], key=lambda r: r["case_id"]):
        lines.append(
            f"| {row['case_id']} | {row['checkpoint_id']} | "
            f"{row['mutation_class']} | {row['expected_class']} | "
            f"{row['actual_class']} | "
            f"{'yes' if row.get('match') else 'no'} | "
            f"{row.get('witness_id') or ''} |")
    if report["mismatched_case_ids"]:
        lines += ["", "## Label mismatches (must be empty for PASS)", ""]
        for case_id in report["mismatched_case_ids"]:
            lines.append(f"- `{case_id}`")
    lines += [
        "",
        "## Notes",
        "",
    ]
    for note in report["notes"]:
        lines.append(f"- {note}")
    if report.get("oracle_comparison_note"):
        lines.append(f"- {report['oracle_comparison_note']}")
    lines.append("")
    return "\n".join(lines)


def report_filenames(run_id):
    """Deterministic export filenames for one run."""
    return {
        "json": f"report-{run_id}.json",
        "md": f"report-{run_id}.md",
    }


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()
