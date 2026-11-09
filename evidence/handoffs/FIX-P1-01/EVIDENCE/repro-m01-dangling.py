import copy, json
from pathlib import Path
from resumematrix import cli as cli_mod
ROOT = Path("fixtures/s0")
goldens, mutations, labels = cli_mod.load_s0_fixtures(ROOT)
graphs = {g["graph_id"]: g for g in goldens["graphs"]}
cps = {c["checkpoint_id"]: c for c in goldens["checkpoints"]}
case = copy.deepcopy(next(c for c in mutations["mutation_cases"] if c["case_id"]=="CASE-CP-G01-P01-M01"))
cp = cps[case["checkpoint_id"]]
old_graph = graphs[cp["graph_id"]]
case["change"]["old_node_id"] = "no.such.node"
try:
    ng, ns, nt = cli_mod.build_new_contracts(case, cp, old_graph, goldens["state_schema"], goldens["tool_contracts"])
    print("NO ERROR RAISED; new graph == old graph (modulo version)?", ng["nodes"]==old_graph["nodes"] and ng["edges"]==old_graph["edges"])
    print("BUG REPRODUCED: dangling old_node_id silently no-op")
except ValueError as e:
    print("ValueError raised (fixed):", e)
