"""T010 report unit tests: pure-function determinism and content.

These tests build the report from the real S0 matrix (one
``run_matrix_data`` call, ~0.06s) and check the JSON/Markdown
renderers without going through the CLI.
"""

import json
from pathlib import Path

from resumematrix import cli as cli_mod
from resumematrix.report import (
    batch_gates,
    build_report,
    render_json,
    render_markdown,
    report_filenames,
)

ROOT = Path(__file__).resolve().parents[2]


def _real_inputs():
    matrix, comparison, witnesses, _rows = cli_mod.run_matrix(
        fixtures_dir=ROOT / "fixtures" / "s0")
    hashes = {
        "compatibility_matrix_sha256": cli_mod.canonical_sha256(matrix),
        "oracle_comparison_sha256": cli_mod.canonical_sha256(comparison),
        "migration_witnesses_sha256": cli_mod.canonical_sha256(witnesses),
    }
    return matrix, comparison, witnesses, hashes


def _report():
    matrix, comparison, witnesses, hashes = _real_inputs()
    return build_report(
        run_id="unit-001", workspace_id="ws-unit",
        matrix=matrix, comparison=comparison, witnesses=witnesses,
        hashes=hashes,
        determinism={"runs": 2, "all_identical": True, "hashes": hashes,
                     "note": "unit test"},
        source="fixtures"), matrix


def test_build_report_verdict_and_counts():
    report, _matrix = _report()
    assert report["verdict"] == "PASS"
    assert report["report_kind"] == "resumematrix-batch-report"
    assert report["total_cases"] == 168
    assert report["label_match"] == 168
    assert report["label_mismatch"] == 0
    assert report["counts"]["COMPATIBLE"] == 72
    assert report["counts"]["MIGRATION_REQUIRED"] == 48
    assert report["counts"]["INCOMPATIBLE"] == 48
    assert all(g["passed"] for g in report["gates"].values()
               if isinstance(g, dict))
    assert report["gates"]["verdict"] == "PASS"
    assert len(report["migration_witnesses"]["witnesses"]) == 48
    assert len(report["oracle_comparison"]["cases"]) == 168
    assert report["per_class"]["M01_NODE_RENAME"]["cases"] == 24
    assert report["per_class"]["CONTROL"]["cases"] == 24


def test_render_json_is_deterministic_and_canonical():
    report, _matrix = _report()
    first = render_json(report)
    second = render_json(report)
    assert first == second
    assert first.endswith(b"\n")
    assert first == (json.dumps(json.loads(first), indent=2,
                                sort_keys=True, ensure_ascii=False)
                     + "\n").encode("utf-8")
    parsed = json.loads(first)
    case_ids = [c["case_id"] for c in parsed["matrix"]["cases"]]
    assert case_ids == sorted(case_ids)


def test_render_markdown_content():
    report, _matrix = _report()
    md = render_markdown(report)
    assert "## Verdict: PASS" in md
    assert "USER_VALUE_NOT_MEASURED" in md
    assert "| COMPATIBLE | 72 |" in md
    assert "| MIGRATION_REQUIRED | 48 |" in md
    assert "| INCOMPATIBLE | 48 |" in md
    assert "8ea8cceaa257" in md  # matrix hash
    assert "## Migration witnesses (48 validated)" in md
    assert "## Cases" in md
    # All 168 case rows present in the Cases section (the witness
    # table above it also mentions case ids, so count only here).
    cases_section = md.split("## Cases", 1)[1]
    assert cases_section.count("| CASE-CP-") + \
        cases_section.count("| CTRL-CP-") == 168
    # No timestamps / machine paths leak into the report.
    assert "generated_at" not in md
    assert str(ROOT) not in md


def test_report_with_no_oracle_comparison_marks_it():
    matrix, _comparison, witnesses, hashes = _real_inputs()
    report = build_report(
        run_id="unit-002", workspace_id="ws-unit",
        matrix=matrix, comparison=None, witnesses=witnesses,
        hashes=hashes,
        determinism={"runs": 0, "all_identical": None,
                     "note": "exported from a stored run"},
        source="repository:unit-002")
    assert report["oracle_comparison"] is None
    assert "not the oracle comparison" in report["oracle_comparison_note"]
    assert report["verdict"] == "PASS"  # gates do not need the comparison
    md = render_markdown(report)
    assert "not the oracle comparison" in md


def test_batch_gates_fail_when_false_blocks_exceed_threshold():
    matrix, _comparison, _witnesses, _hashes = _real_inputs()
    gates = batch_gates(matrix)
    assert gates["verdict"] == "PASS"
    # Flip 4 COMPATIBLE-expected cases to INCOMPATIBLE: 4/72 = 5.56%
    # exceeds the <=5% (<=3 of 72) threshold.
    import copy
    tampered = copy.deepcopy(matrix)
    flipped = 0
    for row in tampered["cases"]:
        if row["expected_class"] == "COMPATIBLE" and flipped < 4:
            row["actual_class"] = "INCOMPATIBLE"
            flipped += 1
    assert flipped == 4
    gates = batch_gates(tampered)
    assert gates["false_block_rate"]["numerator"] == 4
    assert gates["false_block_rate"]["passed"] is False
    assert gates["verdict"] == "FAIL"


def test_batch_gates_fail_on_silent_loss():
    matrix, _comparison, _witnesses, _hashes = _real_inputs()
    import copy
    tampered = copy.deepcopy(matrix)
    row = next(r for r in tampered["cases"]
               if r["actual_class"] == "COMPATIBLE")
    row["state_loss_paths"] = ["$.state.lookup_result"]
    gates = batch_gates(tampered)
    assert gates["silent_state_loss"]["numerator"] == 1
    assert gates["silent_state_loss"]["passed"] is False
    assert gates["verdict"] == "FAIL"


def test_report_filenames():
    assert report_filenames("batch-001") == {
        "json": "report-batch-001.json",
        "md": "report-batch-001.md",
    }
