"""P019 T002 fixture acceptance tests.

Real assertions over the frozen S0 fixtures in fixtures/s0/:
counts, ID uniqueness and naming, per-class 8/8/8 golden-label
distribution, manifest SHA-256 agreement, byte-identical
regeneration from the fixed seed, and per-checkpoint conformance to
the T001-frozen resumematrix/v1 contract (mini validator copied from
tests/fixtures/generate_fixtures.py -- this test module must not
import tests/contracts/helpers.py).
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

import generate_fixtures as gen

REPO_ROOT = Path(__file__).resolve().parents[2]
FIXTURES_DIR = REPO_ROOT / "fixtures" / "s0"

CASE_ID_RE = re.compile(r"^CASE-CP-G0[1-4]-P0[1-6]-M0[1-6]$")
CP_ID_RE = re.compile(r"^CP-G0[1-4]-P0[1-6]$")
CTRL_ID_RE = re.compile(r"^CTRL-CP-G0[1-4]-P0[1-6]$")


def _load(name):
    with open(FIXTURES_DIR / name, encoding="utf-8") as fh:
        return json.load(fh)


def test_counts_and_unique_ids():
    goldens = _load("CHECKPOINT_GOLDENS.json")
    mutations = _load("MIGRATION_MUTATIONS.json")
    labels = _load("EXPECTED_LABELS.json")
    assert len(goldens["checkpoints"]) == 24
    assert len(mutations["mutation_cases"]) == 144
    assert len(mutations["control_cases"]) == 24
    assert len(labels["labels"]) == 168
    cp_ids = [c["checkpoint_id"] for c in goldens["checkpoints"]]
    assert len(set(cp_ids)) == 24
    assert all(CP_ID_RE.match(c) for c in cp_ids)
    case_ids = [c["case_id"] for c in mutations["mutation_cases"]]
    assert len(set(case_ids)) == 144
    assert all(CASE_ID_RE.match(c) for c in case_ids)
    ctrl_ids = [c["case_id"] for c in mutations["control_cases"]]
    assert len(set(ctrl_ids)) == 24
    assert all(CTRL_ID_RE.match(c) for c in ctrl_ids)
    assert not (set(case_ids) & set(ctrl_ids))
    label_ids = [item["case_id"] for item in labels["labels"]]
    assert set(label_ids) == set(case_ids) | set(ctrl_ids)
    # Every template x pause position exactly once.
    combos = {(c["graph_id"], c["paused_at"]) for c in goldens["checkpoints"]}
    assert len(combos) == 24
    assert {c["graph_id"] for c in goldens["checkpoints"]} == {
        "G01-linear", "G02-conditional", "G03-approval", "G04-tool-chain"}
    assert {c["paused_at"] for c in goldens["checkpoints"]} == set(gen.PAUSE_POSITIONS)


def test_six_cases_per_checkpoint_and_six_classes():
    mutations = _load("MIGRATION_MUTATIONS.json")
    by_cp = {}
    for case in mutations["mutation_cases"]:
        by_cp.setdefault(case["checkpoint_id"], []).append(case)
    assert len(by_cp) == 24
    for cp_id, cases in by_cp.items():
        assert len(cases) == 6, cp_id
        assert sorted(c["mutation_code"] for c in cases) == [
            "M01", "M02", "M03", "M04", "M05", "M06"]
    controls = {c["checkpoint_id"] for c in mutations["control_cases"]}
    assert controls == set(by_cp)


def test_label_distribution_frozen_8_8_8():
    labels = _load("EXPECTED_LABELS.json")
    for code, full_name, _ in gen.MUTATION_CLASSES:
        subset = [i for i in labels["labels"] if i["mutation_class"] == full_name]
        assert len(subset) == 24, full_name
        counts = {cls: 0 for cls in ("COMPATIBLE", "MIGRATION_REQUIRED", "INCOMPATIBLE")}
        for item in subset:
            counts[item["expected_class"]] += 1
        assert counts == {"COMPATIBLE": 8, "MIGRATION_REQUIRED": 8,
                          "INCOMPATIBLE": 8}, (full_name, counts)
    controls = [i for i in labels["labels"] if i["mutation_class"] == "CONTROL"]
    assert len(controls) == 24
    assert all(i["expected_class"] == "COMPATIBLE" for i in controls)
    # No UNVERIFIABLE golden labels in S0.
    assert all(i["expected_class"] != "UNVERIFIABLE" for i in labels["labels"])


def test_labels_match_mutation_cases():
    mutations = _load("MIGRATION_MUTATIONS.json")
    labels = _load("EXPECTED_LABELS.json")
    by_id = {i["case_id"]: i for i in labels["labels"]}
    all_cases = mutations["mutation_cases"] + mutations["control_cases"]
    for case in all_cases:
        item = by_id[case["case_id"]]
        assert item["expected_class"] == case["expected_class"]
        assert item["checkpoint_id"] == case["checkpoint_id"]
        assert item["mutation_class"] == case["mutation_class"]
        if case["expected_class"] == "INCOMPATIBLE":
            assert item["blocking_reason"], case["case_id"]
            assert case.get("blocking_reason") == item["blocking_reason"]
        else:
            assert item["blocking_reason"] is None, case["case_id"]
        if case["expected_class"] == "MIGRATION_REQUIRED":
            assert "migration_witness" in case, case["case_id"]
            assert item["migration_witness_id"] == case["migration_witness"]["witness_id"]
            assert case["migration_witness"]["operation"] in (
                "map_node", "map_state_key", "cast_state_value",
                "map_tool_name", "map_tool_parameter")
        else:
            assert "migration_witness" not in case, case["case_id"]
            assert item["migration_witness_id"] is None


def test_manifest_hashes_match_files():
    manifest = _load("FIXTURE_MANIFEST.json")
    assert manifest["seed"] == gen.SEED
    assert manifest["generator_version"] == gen.GENERATOR_VERSION
    assert manifest["contract_version"] == gen.CONTRACT_VERSION
    assert manifest["counts"] == {"checkpoints": 24, "mutation_cases": 144,
                                   "control_cases": 24, "total_cases": 168}
    listed = {f["path"] for f in manifest["files"]}
    assert listed == {"fixtures/s0/CHECKPOINT_GOLDENS.json",
                      "fixtures/s0/MIGRATION_MUTATIONS.json",
                      "fixtures/s0/EXPECTED_LABELS.json"}
    for entry in manifest["files"]:
        data = (REPO_ROOT / entry["path"]).read_bytes()
        assert len(data) == entry["bytes"], entry["path"]
        assert hashlib.sha256(data).hexdigest() == entry["sha256"], entry["path"]


def test_seed_and_versions_recorded_everywhere():
    for name in ("CHECKPOINT_GOLDENS.json", "MIGRATION_MUTATIONS.json",
                 "EXPECTED_LABELS.json", "FIXTURE_MANIFEST.json"):
        payload = _load(name)
        assert payload["seed"] == gen.SEED, name
        assert payload["generator_version"] == gen.GENERATOR_VERSION, name
        assert payload["contract_version"] == gen.CONTRACT_VERSION, name


def test_deterministic_regeneration_byte_identical(tmp_path):
    first = tmp_path / "first"
    second = tmp_path / "second"
    gen.write_fixtures(first)
    gen.write_fixtures(second)
    for name in ("CHECKPOINT_GOLDENS.json", "MIGRATION_MUTATIONS.json",
                 "EXPECTED_LABELS.json", "FIXTURE_MANIFEST.json"):
        a = (first / name).read_bytes()
        b = (second / name).read_bytes()
        assert a == b, name
        assert a == (FIXTURES_DIR / name).read_bytes(), name


def test_checkpoints_conform_to_frozen_contract():
    goldens = _load("CHECKPOINT_GOLDENS.json")
    assert goldens["contract_versions"] == gen.CONTRACT_VERSIONS
    graphs = {g["graph_id"]: g for g in goldens["graphs"]}
    assert len(graphs) == 4
    for graph in goldens["graphs"]:
        assert gen.validate_graph(graph) == [], graph["graph_id"]
    for cp in goldens["checkpoints"]:
        graph = graphs[cp["graph_id"]]
        errors = gen.validate_checkpoint(cp, graph, goldens["state_schema"])
        assert errors == [], (cp["checkpoint_id"], errors)
        assert cp["graph_version"] == "1.0.0"
        assert cp["state_schema_version"] == "1.0.0"
        # run_id is deterministic, never a random UUID.
        assert re.match(r"^SYNTH-RUN-[0-9]{3}$", cp["run_id"])
        # completed_path is a prefix of the template's linear order.
        order = gen.GRAPH_ORDER[cp["graph_id"]]
        assert cp["completed_path"] == order[: len(cp["completed_path"])]
        # G03 uses synthetic approval values only; no real human involved.
        if cp["graph_id"] == "G03-approval":
            assert cp["state"].get("approved", True) is True


def test_expected_old_path_and_protected_paths_recompute():
    goldens = _load("CHECKPOINT_GOLDENS.json")
    labels = _load("EXPECTED_LABELS.json")
    graphs = {g["graph_id"]: g for g in goldens["graphs"]}
    by_cp = {c["checkpoint_id"]: c for c in goldens["checkpoints"]}
    for item in labels["labels"]:
        cp = by_cp[item["checkpoint_id"]]
        graph = graphs[cp["graph_id"]]
        assert item["expected_old_path"] == gen.expected_old_path(cp, graph)
        assert item["expected_old_path"], item["case_id"]
        assert item["expected_old_path"][-1] == "terminal"
        assert item["protected_state_paths"] == gen.protected_state_paths(cp, graph)
        for path in item["protected_state_paths"]:
            assert path.startswith("$.state.")
            assert path[len("$.state."):] in cp["state"]


def test_m04_values_are_consistent_with_their_labels():
    mutations = _load("MIGRATION_MUTATIONS.json")
    goldens = _load("CHECKPOINT_GOLDENS.json")
    by_cp = {c["checkpoint_id"]: c for c in goldens["checkpoints"]}
    for case in mutations["mutation_cases"]:
        if case["mutation_code"] != "M04":
            continue
        cp = by_cp[case["checkpoint_id"]]
        change = case["change"]
        if case["expected_class"] == "COMPATIBLE":
            assert change["field"] == "retries"
            assert cp["state"]["retries"] <= 3
            assert change["value"] == cp["state"]["retries"]
        elif case["expected_class"] == "MIGRATION_REQUIRED":
            assert change["field"] == "score"
            assert float(change["value"]).is_integer()
            assert change["value"] == cp["state"]["score"]
        else:
            assert change["field"] == "score"
            assert not float(change["value"]).is_integer()
            assert change["value"] == cp["state"]["score"]


def test_no_wall_clock_uuid_or_machine_path_in_fixtures():
    for name in ("CHECKPOINT_GOLDENS.json", "MIGRATION_MUTATIONS.json",
                 "EXPECTED_LABELS.json", "FIXTURE_MANIFEST.json"):
        text = (FIXTURES_DIR / name).read_text(encoding="utf-8")
        for banned in ("created_at", "timestamp", "/home/", "C:\\", "wall_clock"):
            assert banned not in text, (name, banned)
