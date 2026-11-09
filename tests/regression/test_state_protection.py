"""T011 regression: protected-state protection.

Protected state paths (frozen per case in EXPECTED_LABELS.json) must
never be silently lost or changed by a resume or by a migration
witness. Any tamper must surface as a difference and must never
classify as COMPATIBLE. Witness application must not mutate the
original fixture objects.
"""
import copy

from oracle.reference_oracle import resume_old
from resumematrix import cli as cli_mod
from resumematrix.classifier import classify_traces
from resumematrix.engine import resume_new

from tests.regression.conftest import canonical_json_bytes, case_setup


def _reference_and_actual(s0_data, case_id):
    goldens, _m, _l = s0_data
    graphs = {g["graph_id"]: g for g in goldens["graphs"]}
    cps = {c["checkpoint_id"]: c for c in goldens["checkpoints"]}
    case = next(c for c in _m["mutation_cases"]
                if c["case_id"] == case_id)
    cp = cps[case["checkpoint_id"]]
    graph = graphs[cp["graph_id"]]
    schema, tools = goldens["state_schema"], goldens["tool_contracts"]
    reference = resume_old(cp, graph, tools)
    assert reference["status"] == "ok"
    return reference, cp, graph, schema, tools


def test_tampered_protected_value_is_not_compatible(s0_data, labels_by_id):
    reference, cp, graph, schema, tools = _reference_and_actual(
        s0_data, "CASE-CP-G01-P01-M01")
    protected = labels_by_id["CTRL-CP-G01-P01"]["protected_state_paths"]
    assert protected == ["$.state.request_id"]
    ops = cli_mod.build_node_tool_ops(graph, tools)
    recorded = cli_mod.build_recorded_calls(cp, graph)
    actual = resume_new(copy.deepcopy(cp), graph, schema, tools, ops,
                        copy.deepcopy(recorded))
    assert actual["status"] == "ok"
    tampered = copy.deepcopy(actual)
    tampered["terminal_state"]["request_id"] = "TAMPERED"
    diff, result, _ = classify_traces(
        reference, tampered, protected_state_paths=protected)
    assert result["classification"] == "INCOMPATIBLE"
    assert any("SILENT" in d for d in diff["differences"])
    assert any("request_id" in d for d in diff["differences"])


def test_dropped_protected_key_is_not_compatible(s0_data, labels_by_id):
    reference, cp, graph, schema, tools = _reference_and_actual(
        s0_data, "CASE-CP-G01-P01-M01")
    protected = labels_by_id["CTRL-CP-G01-P01"]["protected_state_paths"]
    ops = cli_mod.build_node_tool_ops(graph, tools)
    recorded = cli_mod.build_recorded_calls(cp, graph)
    actual = resume_new(copy.deepcopy(cp), graph, schema, tools, ops,
                        copy.deepcopy(recorded))
    dropped = copy.deepcopy(actual)
    del dropped["terminal_state"]["request_id"]
    diff, result, _ = classify_traces(
        reference, dropped, protected_state_paths=protected)
    assert result["classification"] in ("INCOMPATIBLE", "UNVERIFIABLE")
    assert result["classification"] != "COMPATIBLE"


def test_witness_preserves_protected_value(s0_data, labels_by_id):
    """An M03 MIGRATION_REQUIRED witness renames the state key but
    must carry the protected value across unchanged."""
    goldens, mutations, _labels = s0_data
    case = next(c for c in mutations["mutation_cases"]
                if c["mutation_code"] == "M03"
                and c["expected_class"] == "MIGRATION_REQUIRED")
    label = labels_by_id[case["case_id"]]
    protected = label["protected_state_paths"]
    cp, new_graph, new_schema, new_tools, ops, recorded = case_setup(
        s0_data, case["case_id"])
    witness = case["migration_witness"]
    assert witness["operation"] == "map_state_key"
    old_key = witness["from_path"].split(".")[-1]
    new_key = witness["to_path"].split(".")[-1]

    cp2 = copy.deepcopy(cp)
    old_graph = next(g for g in goldens["graphs"]
                     if g["graph_id"] == cp["graph_id"])
    g2, s2, t2 = cli_mod.build_new_contracts(
        case, cp, old_graph,
        goldens["state_schema"], goldens["tool_contracts"])
    rec2 = copy.deepcopy(recorded)
    error = cli_mod.apply_witness(witness, cp2, g2, s2, t2, rec2)
    assert error is None
    if old_key in cp["state"]:
        assert new_key in cp2["state"]
        assert cp2["state"][new_key] == cp["state"][old_key]
        assert old_key not in cp2["state"]
    # The witnessed resume still succeeds and matches the Oracle
    # semantically (the matrix already proves this end to end; here
    # the protected value specifically survives).
    from resumematrix.engine import resume_new as _resume_new
    after = _resume_new(cp2, g2, s2, t2, ops, rec2)
    assert after["status"] == "ok"
    for path in protected:
        key = path.split(".")[-1]
        check_key = new_key if key == old_key else key
        assert check_key in (after["terminal_state"] or {})


def test_witness_application_does_not_mutate_originals(s0_data):
    goldens, mutations, _labels = s0_data
    case = next(c for c in mutations["mutation_cases"]
                if c.get("migration_witness"))
    cp, new_graph, new_schema, new_tools, ops, recorded = case_setup(
        s0_data, case["case_id"])
    before = {
        "cp": canonical_json_bytes(cp),
        "graph": canonical_json_bytes(new_graph),
        "schema": canonical_json_bytes(new_schema),
        "tools": canonical_json_bytes(new_tools),
        "recorded": canonical_json_bytes(recorded),
    }
    cp2, g2, s2, t2, rec2 = (copy.deepcopy(cp), copy.deepcopy(new_graph),
                             copy.deepcopy(new_schema),
                             copy.deepcopy(new_tools),
                             copy.deepcopy(recorded))
    error = cli_mod.apply_witness(case["migration_witness"], cp2, g2, s2,
                                  t2, rec2)
    assert error is None
    after = {
        "cp": canonical_json_bytes(cp),
        "graph": canonical_json_bytes(new_graph),
        "schema": canonical_json_bytes(new_schema),
        "tools": canonical_json_bytes(new_tools),
        "recorded": canonical_json_bytes(recorded),
    }
    assert after == before
