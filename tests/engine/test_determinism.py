"""T004 determinism + Mock Tool registry tests."""
import copy

from resumematrix.engine import MockToolRegistry, resume_new
from resumematrix.engine.engine import canonical_trace_sha256
from tests.engine.conftest import control_setup, run_new


def test_same_input_same_trace_hash_100_runs(s0_data):
    cp, g, s, t, ops, rec = control_setup(s0_data, "CTRL-CP-G04-P04")
    hashes = set()
    for _ in range(100):
        trace = resume_new(copy.deepcopy(cp), g, s, t, ops,
                           copy.deepcopy(rec))
        hashes.add(canonical_trace_sha256(trace))
    assert hashes == {canonical_trace_sha256(
        resume_new(copy.deepcopy(cp), g, s, t, ops, copy.deepcopy(rec)))}


def test_all_24_controls_deterministic(s0_data):
    goldens, mutations, _ = s0_data
    for case in mutations["control_cases"]:
        cp, g, s, t, ops, rec = control_setup(s0_data, case["case_id"])
        first = canonical_trace_sha256(
            resume_new(copy.deepcopy(cp), g, s, t, ops, copy.deepcopy(rec)))
        for _ in range(5):
            again = canonical_trace_sha256(
                resume_new(copy.deepcopy(cp), g, s, t, ops,
                           copy.deepcopy(rec)))
            assert again == first, case["case_id"]


def test_blocked_traces_are_deterministic_too(s0_data):
    first = canonical_trace_sha256(run_new(s0_data, "CASE-CP-G01-P02-M02"))
    for _ in range(20):
        assert canonical_trace_sha256(
            run_new(s0_data, "CASE-CP-G01-P02-M02")) == first


def test_mock_registry_records_calls_in_order(s0_data):
    goldens, _, _ = s0_data
    registry = MockToolRegistry(goldens["tool_contracts"])
    assert registry.operation_ids == ["catalog.archive.v1",
                                      "catalog.enrich.v1",
                                      "catalog.lookup.v1"]
    contract, payload, status = registry.call(
        "tool.lookup", "catalog.lookup.v1", {"key": "synthetic-item-01"},
        writes=("lookup_result",))
    assert status == "ok"
    assert payload == {"item": "synthetic-item-01"}
    payload["item"] = "tampered"  # caller mutation must not poison the log
    assert registry.calls[0].mock_payload == {"item": "synthetic-item-01"}
    assert registry.to_list()[0]["seq"] == 1
    assert registry.to_list()[0]["writes"] == ["lookup_result"]
    # Unknown operation_id: no contract, no invented result, no record.
    assert registry.call("tool.x", "catalog.nope.v9", {}) == (None, None, None)
    assert len(registry.calls) == 1


def test_mock_registry_resolves_by_operation_id_not_name(s0_data):
    goldens, _, _ = s0_data
    registry = MockToolRegistry(goldens["tool_contracts"])
    assert registry.contract_for_name("lookup")["operation_id"] == \
        "catalog.lookup.v1"
    assert registry.contract_for_operation("catalog.lookup.v1")["tool_name"] == \
        "lookup"
