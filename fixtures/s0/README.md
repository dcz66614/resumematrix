# S0 Golden Fixtures — P019 ResumeMatrix (T002)

> Seed: `P019-RESUMEMATRIX-S0-2026-01` · Generator: `p019-t002-generator/1.0.0`
> Contract: `resumematrix/v1` (contract versions: graph/state/tool/checkpoint/
> compatibility_enums/canonical_hash all `1.0.0`) · Status: frozen by T002.

## Files

| File | Contents |
|---|---|
| `CHECKPOINT_GOLDENS.json` | 4 frozen graph templates, the concrete state schema, 3 tool contracts, 24 checkpoints |
| `MIGRATION_MUTATIONS.json` | 144 mutation cases + 24 unmodified control cases |
| `EXPECTED_LABELS.json` | 168 frozen golden labels (never derived from any classifier) |
| `FIXTURE_MANIFEST.json` | File list + SHA-256 + byte counts + seed + contract versions + label distribution |
| `README.md` | This file |

The manifest lists the other three JSON files, not itself (a manifest
cannot hash itself). Regenerate with:

```console
.venv/bin/python tests/fixtures/generate_fixtures.py fixtures/s0
```

Re-running with the same seed reproduces all four files byte for byte
(verified by `tests/fixtures/test_fixtures.py::test_deterministic_regeneration_byte_identical`).

## Naming

- Checkpoint: `CP-G0X-P0Y` — X = graph template 1–4, Y = pause position 1–6.
  - Templates: `G01-linear`, `G02-conditional`, `G03-approval`, `G04-tool-chain`.
  - Pause positions: 1 `BEFORE_NODE`, 2 `AFTER_NODE`, 3 `WAITING_APPROVAL`,
    4 `WAITING_TOOL_RESULT`, 5 `BEFORE_TOOL_DISPATCH`, 6 `AFTER_TOOL_RESULT`.
- Mutation case: `CASE-<checkpoint_id>-M0X` (e.g. `CASE-CP-G01-P04-M05`).
- Control case: `CTRL-<checkpoint_id>` (e.g. `CTRL-CP-G01-P01`).
- Migration witness: `WIT-<case_id>`.
- Run: `SYNTH-RUN-NNN` (001–024, deterministic, never a random UUID).

## Golden label distribution (frozen)

Per mutation class (24 cases each): 8 `COMPATIBLE`, 8 `MIGRATION_REQUIRED`,
8 `INCOMPATIBLE`. Totals: 48 / 48 / 48. Plus 24 control cases, all
`COMPATIBLE`. No `UNVERIFIABLE` golden labels in S0.

Label assignment is a fixed function of checkpoint index and class
(`(index + class_offset) % 3`); each class's offsets are recorded in
`tests/fixtures/generate_fixtures.py` (`LABEL_OFFSETS`).

## Variant rules (what each label means per class)

| Class | COMPATIBLE (8) | MIGRATION_REQUIRED (8) | INCOMPATIBLE (8) |
|---|---|---|---|
| M01 node rename | Rename an already-completed node | Rename the paused node, `semantic_key` unchanged → `map_node` witness | Rename the paused node and change its `semantic_key` → no mapping |
| M02 node delete | Delete an already-completed node | Delete a resume-path node with a same-`semantic_key` replacement → `map_node` witness | Delete the paused node, no replacement |
| M03 state key rename | Rename `run_note` (never read on the resume path) | Rename a protected key read on the resume path, explicit mapping → `map_state_key` witness | Rename a protected key with no mapping → value lost |
| M04 type narrowing | Narrow `retries` max 5→3, value ≤ 3 | Narrow `score` number→integer, value `4.0` (integral) → `cast_state_value` witness | Narrow `score` number→integer, value `2.5` (lossy) |
| M05 tool name change | Rename a tool already completed / not referenced | Rename the relevant tool, `operation_id` unchanged → `map_tool_name` witness | Rename the relevant tool and change its `operation_id` |
| M06 pending tool param change | Add an optional parameter with a default | Rename a required parameter with an explicit mapping → `map_tool_parameter` witness | Remove a required parameter with no mapping |

"Relevant tool" (M05/M06) is resolved in priority order: the pending
tool, else the first tool on the remaining resume path, else the tool
that produced the recorded result. A resume re-validates recorded tool
calls against the new tool contract, so post-tool checkpoints still
have a well-defined relevant tool.

## Design decisions and known limitations

1. **G03 template extension.** `contracts/GRAPH_CONTRACT.md` §4 sketches
   G03 as `start → approval.review → task.finalize → terminal`. The
   frozen G03 here additionally carries `prepare` and `tool.lookup`
   nodes so that all six pause positions have a natural node; the
   backbone `start → approval.review → task.finalize → terminal` is
   preserved. All approval values are pre-set synthetic values; no
   real human approval is involved anywhere.
2. **`approved` is always `true`.** The G02 false branch exists in the
   graph but no golden checkpoint exercises it. T003 may cover it with
   its own synthetic input; the S0 goldens do not.
3. **`start` initialises run state.** `start` writes `request_id`,
   `retries`, `score`, `run_note`, so every checkpoint state carries
   the fields the M04 variants need even before `prepare` runs.
4. **Expected old path** starts at the paused node (`BEFORE_*` /
   `WAITING_*`) or at its successor (`AFTER_*`); branches follow
   `state["approved"]`. It is fixture metadata, not an engine result.
5. **Protected state paths** are the state keys read by the paused node
   and the remaining resume path, restricted to keys present in the
   checkpoint state, in first-read order.
6. **No wall-clock time, random UUIDs, or machine paths** appear in any
   fixture file; all JSON is canonical (indent 2, sorted keys, UTF-8,
   trailing newline).
