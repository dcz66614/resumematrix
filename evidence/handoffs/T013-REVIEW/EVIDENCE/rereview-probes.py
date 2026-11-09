"""T013 re-review probes — written fresh by the re-reviewer (session
0d6552b1), independent of the FIX-P1-0x repro scripts. Synthetic copies
only; no fixture/contract/oracle file is touched."""
import copy
import json
import sys
from pathlib import Path

ROOT = Path("/home/hatch/workspace/p019-resumematrix")
sys.path.insert(0, str(ROOT / "src"))

from resumematrix import cli as cli_mod  # noqa: E402

goldens, mutations, labels = cli_mod.load_s0_fixtures(ROOT / "fixtures" / "s0")
graphs = {g["graph_id"]: g for g in goldens["graphs"]}
cps = {c["checkpoint_id"]: c for c in goldens["checkpoints"]}
schema, tools = goldens["state_schema"], goldens["tool_contracts"]
cases = {c["case_id"]: c for c in mutations["mutation_cases"]}
results = []


def check(name, ok, detail=""):
    results.append((name, ok, detail))
    print(f"[{'PASS' if ok else 'FAIL'}] {name} :: {detail}")


def expect_raises(name, fn, needle):
    try:
        out = fn()
    except ValueError as e:
        ok = needle in str(e)
        check(name, ok, f"ValueError: {e}")
        return
    except Exception as e:  # noqa: BLE001
        check(name, False, f"wrong exception {type(e).__name__}: {e}")
        return
    check(name, False, f"no error, returned {str(out)[:120]!r}")


def case_for(code, cp_id="CP-G01-P01"):
    return copy.deepcopy(next(
        c for c in mutations["mutation_cases"]
        if c["mutation_code"] == code and c["checkpoint_id"] == cp_id))


def build(case, cp_id="CP-G01-P01"):
    cp = cps[cp_id]
    return cli_mod.build_new_contracts(
        case, cp, graphs[cp["graph_id"]],
        copy.deepcopy(schema), copy.deepcopy(tools))


# ---- P1-01: dangling references must raise ----
# Coordinator exact repro: CASE-CP-G01-P01-M01, old_node_id -> no.such.node
c = copy.deepcopy(cases["CASE-CP-G01-P01-M01"])
c["change"]["old_node_id"] = "no.such.node"
expect_raises("P1-01/M01-coordinator-repro", lambda: build(c), "M01")

# Task-required spot checks: M03, M05, M06 (one dangling ref each)
c = case_for("M03"); c["change"]["old_state_key"] = "no_such_key"
expect_raises("P1-01/M03-dangling", lambda: build(c), "M03")
c = case_for("M05"); c["change"]["old_tool_name"] = "no_such_tool"
expect_raises("P1-01/M05-dangling", lambda: build(c), "M05")
c = case_for("M06"); c["change"]["target_tool"] = "no_such_tool"
expect_raises("P1-01/M06-dangling-tool", lambda: build(c), "M06")

# Extra: M02 + M04 dangling, and M06 dangling removed/renamed parameter
c = case_for("M02"); c["change"]["target_node"] = "no.such.node"
expect_raises("P1-01/M02-dangling", lambda: build(c), "M02")
c = case_for("M04"); c["change"]["field"] = "no_such_field"
expect_raises("P1-01/M04-dangling", lambda: build(c), "M04")
c = case_for("M06")
if c["change"].get("removed_parameter"):
    c["change"]["removed_parameter"] = "no_such_param"
    expect_raises("P1-01/M06-dangling-removed-param", lambda: build(c), "M06")
else:
    print("[SKIP] P1-01/M06 removed_parameter not present in frozen M06 case")
c = case_for("M06")
if c["change"].get("renamed_parameter"):
    c["change"]["renamed_parameter"] = dict(c["change"]["renamed_parameter"])
    c["change"]["renamed_parameter"]["old"] = "no_such_param"
    expect_raises("P1-01/M06-dangling-renamed-param", lambda: build(c), "M06")
else:
    print("[SKIP] P1-01/M06 renamed_parameter not present in frozen M06 case")

# Positive controls: every real M01-M06 + CTRL case for CP-G01-P01 still builds
for code in ("M01", "M02", "M03", "M04", "M05", "M06"):
    try:
        build(case_for(code))
        check(f"P1-01/positive-{code}-still-builds", True, "built OK")
    except Exception as e:  # noqa: BLE001
        check(f"P1-01/positive-{code}-still-builds", False, f"{type(e).__name__}: {e}")
ctrl = copy.deepcopy(next(c for c in mutations["control_cases"]
                          if c["checkpoint_id"] == "CP-G01-P01"))
try:
    build(ctrl)
    check("P1-01/positive-CTRL-still-builds", True, "built OK")
except Exception as e:  # noqa: BLE001
    check("P1-01/positive-CTRL-still-builds", False, f"{type(e).__name__}: {e}")

# ---- P1-02: double-missing derivation basis must raise ----
cp03 = cps["CP-G01-P03"]
base = cli_mod.build_recorded_calls(copy.deepcopy(cp03), graphs[cp03["graph_id"]])
check("P1-02/baseline-CP-G01-P03", len(base) == 1 and base[0]["node_id"] == "tool.lookup",
      f"baseline recorded={base}")

cp = copy.deepcopy(cp03)
cp["state"].pop("lookup_key", None)
cp["state"].pop("lookup_result", None)
expect_raises("P1-02/double-missing-raises",
              lambda: cli_mod.build_recorded_calls(cp, graphs[cp03["graph_id"]]),
              "build_recorded_calls")

# Single-missing must still derive, params identical to frozen baseline
for missing in ("lookup_key", "lookup_result"):
    cp = copy.deepcopy(cp03)
    cp["state"].pop(missing, None)
    try:
        out = cli_mod.build_recorded_calls(cp, graphs[cp03["graph_id"]])
        same = out == base
        check(f"P1-02/single-missing-{missing}-derives", same,
              f"recorded={out} baseline-identical={same}")
    except Exception as e:  # noqa: BLE001
        check(f"P1-02/single-missing-{missing}-derives", False,
              f"{type(e).__name__}: {e}")

# lookup_result present but without .item == double-missing -> raises
cp = copy.deepcopy(cp03)
cp["state"].pop("lookup_key", None)
cp["state"]["lookup_result"] = {"other": 1}
expect_raises("P1-02/result-without-item-raises",
              lambda: cli_mod.build_recorded_calls(cp, graphs[cp03["graph_id"]]),
              "build_recorded_calls")

# Matrix run on double-missing input must fail loudly, not score rows
cp_bad = copy.deepcopy(cp03)
cp_bad["state"].pop("lookup_key", None)
cp_bad["state"].pop("lookup_result", None)
bad_goldens = copy.deepcopy(goldens)
for i, cc in enumerate(bad_goldens["checkpoints"]):
    if cc["checkpoint_id"] == "CP-G01-P03":
        bad_goldens["checkpoints"][i] = cp_bad
try:
    cli_mod.run_matrix_data(bad_goldens, mutations, labels)
    check("P1-02/matrix-double-missing-loud", False, "matrix completed silently")
except ValueError as e:
    check("P1-02/matrix-double-missing-loud", "build_recorded_calls" in str(e),
          f"ValueError: {e}")

# ---- P2 spot re-checks (cheap, independent) ----
# P2-03: approved values across goldens
vals = {c["state"].get("approved", "<missing>") for c in goldens["checkpoints"]}
check("P2-03/approved-values", vals <= {True, "<missing>"},
      f"approved values present: {sorted(map(str, vals))}")
# P2-04: standalone hash-target files absent
s0dir = ROOT / "artifacts" / "s0"
check("P2-04/no-standalone-hash-files",
      not (s0dir / "oracle_comparison.json").exists()
      and not (s0dir / "migration_witnesses.json").exists(),
      f"files in artifacts/s0: {sorted(p.name for p in s0dir.iterdir())}")
# P2-07: no LICENSE
check("P2-07/no-LICENSE", not list(ROOT.glob("LICENSE*")),
      "no LICENSE* at repo root")
# P2-10: compare with empty reference path
from resumematrix.compare import compare_traces  # noqa: E402
ref = {"node_path": [], "events": [], "status": "ok",
       "terminal_state": {}, "semantic_key_path": []}
act = {"node_path": ["start", "terminal"],
       "events": [{"event": "node_enter", "node_id": "start",
                   "semantic_key": "start"},
                  {"event": "node_enter", "node_id": "terminal",
                   "semantic_key": "terminal"}],
       "status": "ok", "terminal_state": {},
       "semantic_key_path": ["start", "terminal"]}
try:
    out = compare_traces(ref, act, {}, {})
    check("P2-10/empty-ref-path",
          out.get("resume_start_equal") is False
          and out.get("wrong_recovery_node") is False,
          f"resume_start_equal={out.get('resume_start_equal')} "
          f"wrong_recovery_node={out.get('wrong_recovery_node')}")
except Exception as e:  # noqa: BLE001
    check("P2-10/empty-ref-path", False, f"{type(e).__name__}: {e}")
# P2-11: validate_checkpoint ignores missing version/graph fields
from resumematrix.engine.validation import validate_checkpoint  # noqa: E402
for field in ("graph_version", "state_schema_version", "graph_id"):
    cp = copy.deepcopy(cps["CP-G01-P01"])
    cp.pop(field, None)
    rep = validate_checkpoint(cp)
    probs = [getattr(p, "code", str(p)) for p in getattr(rep, "problems", [])]
    check(f"P2-11/missing-{field}-still-valid", bool(rep),
          f"problems={probs}")

print()
failed = [r for r in results if not r[1]]
print(f"TOTAL {len(results)} checks, {len(failed)} FAILED")
sys.exit(1 if failed else 0)
