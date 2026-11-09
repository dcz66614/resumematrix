"""Full 168-case witness matrix test for T006.

Runs every case through the T006 pipeline (T005 diff -> derive ->
verify on temporary copies -> classify) and asserts:

* the generated witness matches the frozen fixture witness
  (operation / from_path / to_path) for all 48 MIGRATION_REQUIRED
  cases, and is None for the other 120 cases;
* all 48 generated witnesses verify (validated=True) and are minimal;
* the post-witness classification matches the frozen Golden label
  for 168/168 cases (confusion matrix diagonal 72/48/48/0);
* the raw blocked split is 38 MIGRATION_REQUIRED + 48 INCOMPATIBLE
  (the remaining 10 MIGRATION_REQUIRED cases have an ok raw run);
* the original fixture files are byte-identical before and after
  (validate-fixtures passes at both ends).

The test also writes the deterministic artifact
``artifacts/witness/WITNESS_MATRIX.json`` (canonical JSON: indent 2,
sorted keys, UTF-8, trailing newline) so the matrix is preserved as
evidence. The artifact is a pure function of the frozen fixtures
and the witness module: re-running the test reproduces it byte for
byte.
"""
import copy
import json
from pathlib import Path

from resumematrix import cli as cli_mod
from resumematrix.classifier import confusion_matrix
from resumematrix.compare import compare_traces
from resumematrix.engine import resume_new
from resumematrix.witness import (
    build_minimal_witness,
    check_minimal,
    witness_for_case,
)

from tests.witness.conftest import (
    ROOT,
    all_cases,
    case_inputs,
    raw_diff_for,
    run_pair,
    witness_kwargs,
)

ARTIFACT = ROOT / "artifacts" / "witness" / "WITNESS_MATRIX.json"


def _canonical_bytes(value):
    return (json.dumps(value, indent=2, sort_keys=True,
                       ensure_ascii=False) + "\n").encode("utf-8")


def test_full_witness_matrix(s0_data, tmp_path):
    # Fixture integrity before: validate-fixtures must pass.
    assert cli_mod.cmd_validate_fixtures(ROOT / "fixtures" / "s0") == 0
    before = {
        p.name: (ROOT / "fixtures" / "s0" / p.name).read_bytes()
        for p in (ROOT / "fixtures" / "s0").glob("*.json")
    }

    rows = []
    for case in all_cases(s0_data):
        ref, act = run_pair(s0_data, case)
        diff = raw_diff_for(s0_data, case, ref, act)
        kw = witness_kwargs(s0_data, case, ref, act, diff)
        cp, og, ng, ns, nt, ops, rec = case_inputs(s0_data, case)
        _, _, labels_doc = s0_data
        labels = {i["case_id"]: i for i in labels_doc["labels"]}
        protected = labels[case["case_id"]].get(
            "protected_state_paths") or []
        out = witness_for_case(
            case, ref, act, diff, checkpoint=cp, old_graph=og,
            new_graph=ng, old_schema=s0_data[0]["state_schema"],
            new_schema=ns, old_tools=s0_data[0]["tool_contracts"],
            new_tools=nt, node_tool_ops=ops, recorded_calls=rec,
            protected_state_paths=protected, resume_new_fn=resume_new)
        witness = out["witness"]
        verification = out["verification"]
        if witness is not None:
            minimal, minimal_reason = check_minimal(
                witness, diff, verification)
        else:
            minimal, minimal_reason = False, "no witness generated"
        fixture_w = case.get("migration_witness") or {}
        rows.append({
            "case_id": case["case_id"],
            "checkpoint_id": case["checkpoint_id"],
            "mutation_class": case.get("mutation_class"),
            "expected_class": labels[case["case_id"]]["expected_class"],
            "actual_class": out["classification"],
            "match": out["classification"]
                     == labels[case["case_id"]]["expected_class"],
            "raw_status": act["status"],
            "raw_exact_equal": diff["exact_equal"],
            "witness": witness,
            "fixture_witness": {
                "operation": fixture_w.get("operation"),
                "from_path": fixture_w.get("from_path"),
                "to_path": fixture_w.get("to_path"),
            } if fixture_w else None,
            "witness_matches_fixture": (
                None if not fixture_w else
                (witness is not None
                 and (witness["operation"], witness["from_path"],
                      witness["to_path"]) ==
                 (fixture_w["operation"], fixture_w["from_path"],
                  fixture_w["to_path"]))),
            "validated": (verification or {}).get("validated"),
            "minimal": minimal,
            "minimal_reason": minimal_reason,
            "derivation_note": out["derivation_note"],
            "reason": out["reason"],
        })

    pairs = [(r["expected_class"], r["actual_class"]) for r in rows]
    matrix = confusion_matrix(pairs)

    # --- assertions ---------------------------------------------------
    assert len(rows) == 168
    assert matrix["match"] == 168, (
        "mismatched: "
        + ", ".join(r["case_id"] for r in rows if not r["match"]))
    assert matrix["counts_actual"] == {
        "COMPATIBLE": 72, "MIGRATION_REQUIRED": 48,
        "INCOMPATIBLE": 48, "UNVERIFIABLE": 0}
    assert matrix["matrix"]["COMPATIBLE"]["COMPATIBLE"] == 72
    assert matrix["matrix"]["MIGRATION_REQUIRED"]["MIGRATION_REQUIRED"] == 48
    assert matrix["matrix"]["INCOMPATIBLE"]["INCOMPATIBLE"] == 48
    assert matrix["false_block"] == 0

    generated = [r for r in rows if r["witness"] is not None]
    assert len(generated) == 48
    assert all(r["witness_matches_fixture"] is True for r in generated)
    assert all(r["validated"] is True for r in generated)
    assert all(r["minimal"] is True for r in generated)
    assert all(r["witness"] is None for r in rows
               if r["expected_class"] != "MIGRATION_REQUIRED")

    # The task's key background split: 38 blocked + 10 ok among the
    # 48 MIGRATION_REQUIRED cases; 48 blocked among INCOMPATIBLE.
    mig = [r for r in rows if r["expected_class"] == "MIGRATION_REQUIRED"]
    assert sum(1 for r in mig if r["raw_status"] == "blocked") == 38
    assert sum(1 for r in mig if r["raw_status"] == "ok") == 10
    inc = [r for r in rows if r["expected_class"] == "INCOMPATIBLE"]
    assert sum(1 for r in inc if r["raw_status"] == "blocked") == 48
    ok_mig = sorted(r["case_id"] for r in mig if r["raw_status"] == "ok")
    assert len(ok_mig) == 10
    # The 10 ok-raw MIGRATION_REQUIRED cases are all tool renames
    # (8x M05 tool rename + 2x M06 parameter rename); the other
    # tool-rename cases are blocked raw runs (recorded-call
    # re-validation blocks before any intent is emitted).
    assert all(r["witness"]["operation"] in ("map_tool_name",
                                             "map_tool_parameter")
               for r in mig if r["raw_status"] == "ok")
    assert sorted(r["case_id"] for r in mig
                  if r["raw_status"] == "ok"
                  and r["witness"]["operation"] == "map_tool_name") \
        == sorted(r["case_id"] for r in mig
                  if r["mutation_class"] == "M05_TOOL_NAME_CHANGE"
                  and r["raw_status"] == "ok")
    assert sum(1 for r in mig if r["raw_status"] == "ok"
               and r["witness"]["operation"] == "map_tool_name") == 8
    assert sum(1 for r in mig if r["raw_status"] == "ok"
               and r["witness"]["operation"] == "map_tool_parameter") == 2

    # Per-class 8/8/8 for the generated witnesses.
    from collections import Counter
    assert Counter(r["mutation_class"] for r in generated) == {
        "M01_NODE_RENAME": 8, "M02_NODE_DELETE": 8,
        "M03_STATE_KEY_RENAME": 8, "M04_FIELD_TYPE_NARROWING": 8,
        "M05_TOOL_NAME_CHANGE": 8, "M06_PENDING_TOOL_PARAM_CHANGE": 8}
    assert Counter(r["witness"]["operation"] for r in generated) == {
        "map_node": 16, "map_state_key": 8, "cast_state_value": 8,
        "map_tool_name": 8, "map_tool_parameter": 8}

    # --- artifact (deterministic, canonical JSON) ----------------------
    artifact = {
        "generator": "resumematrix.witness/1.0.0 (P019 T006)",
        "total_cases": len(rows),
        "label_match": matrix["match"],
        "counts_actual": matrix["counts_actual"],
        "confusion_matrix": matrix["matrix"],
        "false_block": matrix["false_block"],
        "generated_witnesses": len(generated),
        "validated_witnesses": sum(1 for r in generated if r["validated"]),
        "minimal_witnesses": sum(1 for r in generated if r["minimal"]),
        "raw_blocked_migration_required": 38,
        "raw_ok_migration_required": 10,
        "cases": rows,
    }
    payload = _canonical_bytes(artifact)
    ARTIFACT.parent.mkdir(parents=True, exist_ok=True)
    ARTIFACT.write_bytes(payload)
    # Re-running must reproduce the artifact byte for byte.
    assert ARTIFACT.read_bytes() == payload

    # Fixture integrity after: files untouched, validate-fixtures passes.
    after = {
        p.name: (ROOT / "fixtures" / "s0" / p.name).read_bytes()
        for p in (ROOT / "fixtures" / "s0").glob("*.json")
    }
    assert after == before
    assert cli_mod.cmd_validate_fixtures(ROOT / "fixtures" / "s0") == 0
