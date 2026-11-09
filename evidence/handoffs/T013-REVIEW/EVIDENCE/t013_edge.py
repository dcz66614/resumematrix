import copy, sys
sys.path.insert(0, "src")
from resumematrix import cli as cli_mod
goldens, mutations, labels = cli_mod.load_s0_fixtures("fixtures/s0")
graphs = {g["graph_id"]: g for g in goldens["graphs"]}
cps = {c["checkpoint_id"]: c for c in goldens["checkpoints"]}
schema, tools = goldens["state_schema"], goldens["tool_contracts"]
def build(case):
    cp = cps[case["checkpoint_id"]]
    return cli_mod.build_new_contracts(case, cp, graphs[cp["graph_id"]], copy.deepcopy(schema), copy.deepcopy(tools))
case = copy.deepcopy(next(c for c in mutations["mutation_cases"] if c["case_id"] == "CASE-CP-G01-P01-M06"))
case["change"]["removed_parameter"] = None
case["change"]["renamed_parameter"] = {}  # malformed: no "old"
try:
    build(case); print("renamed={}: no error")
except ValueError as e: print("renamed={}: ValueError:", e)
except Exception as e: print("renamed={}:", type(e).__name__, e)
case2 = copy.deepcopy(next(c for c in mutations["mutation_cases"] if c["case_id"] == "CASE-CP-G01-P01-M06"))
case2["change"]["removed_parameter"] = None
case2["change"]["renamed_parameter"] = None
case2["change"]["added_parameter"] = None
try:
    build(case2); print("M06 no-op change (no param op): built OK, no error")
except Exception as e: print("M06 no-op change:", type(e).__name__, e)
