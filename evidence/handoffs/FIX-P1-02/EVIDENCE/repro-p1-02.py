"""Coordinator repro for P1-02 (before/after fix)."""
import copy, sys
sys.path.insert(0, "/home/hatch/workspace/p019-resumematrix/src")
from pathlib import Path
from resumematrix import cli as cli_mod

goldens, mutations, labels = cli_mod.load_s0_fixtures(
    Path("/home/hatch/workspace/p019-resumematrix/fixtures/s0"))
graphs = {g["graph_id"]: g for g in goldens["graphs"]}
cps = {c["checkpoint_id"]: c for c in goldens["checkpoints"]}
cp = cps["CP-G01-P03"]
graph = graphs[cp["graph_id"]]
base = cli_mod.build_recorded_calls(copy.deepcopy(cp), graph)
print("baseline recorded:", base)
assert len(base) == 1 and base[0]["node_id"] == "tool.lookup"

# Coordinator repro: delete both derivation bases.
bad = copy.deepcopy(cp)
del bad["state"]["lookup_key"]
del bad["state"]["lookup_result"]
try:
    out = cli_mod.build_recorded_calls(bad, graph)
    print("double-missing recorded:", out)
    print("RESULT: silent []" if out == [] else "RESULT: non-empty")
except ValueError as e:
    print("RESULT: ValueError raised:", e)

# Single-missing variants (must still derive).
for drop in ("lookup_key", "lookup_result"):
    one = copy.deepcopy(cp)
    del one["state"][drop]
    try:
        out = cli_mod.build_recorded_calls(one, graph)
        print(f"single-missing ({drop}) recorded:", out)
    except ValueError as e:
        print(f"single-missing ({drop}) raised ValueError:", e)

# run_matrix_data must also fail loudly on double-missing input.
bad_goldens = copy.deepcopy(goldens)
for c in bad_goldens["checkpoints"]:
    if c["checkpoint_id"] == "CP-G01-P03":
        del c["state"]["lookup_key"]
        del c["state"]["lookup_result"]
try:
    cli_mod.run_matrix_data(bad_goldens, mutations, labels)
    print("run_matrix_data on double-missing: completed silently")
except ValueError as e:
    print("run_matrix_data on double-missing: ValueError:", e)
