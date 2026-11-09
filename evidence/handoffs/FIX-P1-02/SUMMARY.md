# FIX-P1-02 — summary

## Task

Fix T013 P1-02 only: `build_recorded_calls`
(`src/resumematrix/cli/__init__.py:461`, via `_tool_params_for` `:429`)
silently dropped a completed tool call when neither derivation basis
existed — `state["lookup_key"]` and `state["lookup_result"].item`
both missing — returning `[]` with no warning. Downstream, the
M05/M06 re-verification of that history call was skipped wholesale
while the run looked like "no completed call".

## Fix — Scheme A: raise ValueError (fail-closed)

Chosen over Scheme B (explicit unparseable marker + engine-side
blocked) for three reasons:

1. **Consistency:** P1-01 (FIX-P1-01) and T011 unknown-code handling
   already fail closed with `ValueError` at build time; this is the
   same defect class (corrupt input silently scored) at the adjacent
   call site.
2. **Smallest blast radius:** Scheme B would need a new sentinel plus
   blocked-handling in every consumer of recorded calls (S0 engine,
   T004 engine, all conftest `case_setup` helpers, batch). Scheme A
   is a single-site change: the `continue` becomes a `raise` with the
   checkpoint id and node id in the message.
3. **No silent path remains:** `run_matrix_data` has no try/except
   around `build_recorded_calls`, so the error propagates and a
   matrix run on corrupt input fails loudly instead of scoring rows
   on truncated history.

Change (`src/resumematrix/cli/__init__.py`, `build_recorded_calls`):

```python
if params is None or (params.get("key") is None
                      and params.get("item") is None):
    raise ValueError(
        "build_recorded_calls: cannot derive parameters "
        f"for completed {node_id!r} in checkpoint "
        f"{checkpoint.get('checkpoint_id')!r}: both "
        f"state['lookup_key'] and "
        f"state['lookup_result'].item are missing")
```

The old condition also had a latent precedence bug
(`a or b and c` parses as `a or (b and c)`); it is now explicitly
parenthesised. Behaviour for every derivable case is unchanged:
`lookup_key` alone, `lookup_result.item` alone, or both present all
still record the call with the same parameters as before.

## Regression tests

`tests/regression/test_unknown_constructs.py`, 7 new tests:

- `test_p1_02_coordinator_repro_now_raises` — the coordinator's exact
  repro (CP-G01-P03, delete `lookup_key` + `lookup_result`) now raises
  `ValueError` instead of returning `[]`.
- `test_p1_02_coordinator_repro_message_names_call` — the error names
  the unparseable call (`tool.lookup`) and the checkpoint
  (`CP-G01-P03`).
- `test_p1_02_single_missing_still_derives` (parametrized over
  `lookup_key` / `lookup_result`) — single-missing still derives the
  call, parameters identical to the frozen baseline
  (`{"key": "synthetic-item-03"}`).
- `test_p1_02_result_without_item_still_raises` — `lookup_result`
  present but without `item` is the same as double-missing: raises.
- `test_p1_02_enrich_double_missing_raises` — same rule covers
  `tool.enrich` (CP-G04-P02, both `tool.lookup` and `tool.enrich`
  completed).
- `test_p1_02_double_missing_fails_matrix_loudly` — `run_matrix_data`
  on a double-missing CP-G01-P03 propagates the `ValueError`
  instead of silently completing the matrix.

All inputs are synthetic copies — no golden fixture, contract, or
oracle file was touched.

## Acceptance (all run by me, real commands + exit codes in TEST_LOGS/)

Base HEAD: `b56d37d` (FIX-P1-01 handoff; FIX-P1-03 already in tree).
Work tree clean before the fix; only the two files below changed.

| Check | Command | Result |
|---|---|---|
| Coordinator repro, before fix | `.venv/bin/python /tmp/fixp102/repro_pristine.py` (pristine worktree at `b56d37d`) | `double-missing recorded: []`, `RESULT: silent []`; `run_matrix_data` completed silently, exit 0 |
| Coordinator repro, after fix | `.venv/bin/python /tmp/fixp102/repro.py` | `ValueError: build_recorded_calls: cannot derive parameters for completed 'tool.lookup' in checkpoint 'CP-G01-P03': both state['lookup_key'] and state['lookup_result'].item are missing`; `run_matrix_data` also raises, exit 0 |
| New regression tests | `.venv/bin/python -m pytest tests/regression/test_unknown_constructs.py -q` | 27 passed (20 pre-existing + 7 new), exit 0 |
| Full suite | `.venv/bin/python -m pytest -q` | **374 passed** (367 baseline + 7 new), exit 0 |
| S0 gate | `.venv/bin/python -m resumematrix.cli verify-s0` | PASS: 168/168 labels; 48/48 incompatible; silent loss 0; wrong node 0; false block 0/72; 100 runs identical, exit 0 |
| Release gate | `.venv/bin/python -m resumematrix.cli verify-release` | PASS (pytest, verify-s0, ui-tests, ui-build, hash-check all PASS), exit 0 |
| Canonical hashes | (hash-check in verify-release) | compatibility `8ea8ccea…a2d75`, oracle `e53dfb7f…170c4`, witnesses `37243bcd…3fc91` — unchanged from frozen S0 |

## Files changed (fix commit)

- `src/resumematrix/cli/__init__.py` — `build_recorded_calls` raises
  `ValueError` instead of silently dropping an underivable completed
  tool call (+15 / −2 lines in the diff hunk, incl. comments).
- `tests/regression/test_unknown_constructs.py` — 7 new FIX-P1-02
  tests (+90 lines).

No contracts/, fixtures/, oracle/, or conftest.py files changed.
P1-01 / P1-03 fixes untouched. No other P1/P2 item touched.
