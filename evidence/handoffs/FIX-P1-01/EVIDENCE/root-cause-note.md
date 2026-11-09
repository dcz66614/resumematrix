# FIX-P1-01 — evidence note

## Defect (T013 P1-01, coordinator-reproduced)

`src/resumematrix/cli/__init__.py:489` `build_new_contracts`: for
mutation codes M01–M06, when the referenced target did not exist in
the old contracts, the branch silently did nothing and the function
returned contracts identical to the old ones apart from the version
stamp. Downstream that scores COMPATIBLE.

Coordinator repro (before fix, exit 0, no error):

```
CASE-CP-G01-P01-M01 with change.old_node_id = "no.such.node"
-> no error; new graph nodes/edges == old graph nodes/edges
```

## Fix (fail-closed, same pattern as T011 unknown-code handling)

Each M01–M06 branch now validates that its referenced target exists
in the OLD contracts before mutating, and raises `ValueError`
otherwise:

- M01: `old_node_id` must be a node of the old graph.
- M02: `target_node` must be a node of the old graph.
  (`replacement_node` may legitimately be null — delete without
  replacement — so only the target is validated.)
- M03: `old_state_key` must be a property of the old state schema.
- M04: `field` must be a property of the old state schema.
- M05: `old_tool_name` must be a tool in the old tool contracts.
- M06: `target_tool` must be a tool in the old tool contracts, and
  a named `removed_parameter` / `renamed_parameter.old` must be a
  parameter of that tool. Validation runs before any mutation of
  the matched tool. (`added_parameter` names a new parameter, so it
  has no dangling-reference check.)
- CTRL branch unchanged.

## Why the matrix is unaffected

All 144 frozen mutation cases + 24 controls reference targets that
exist in the old contracts, so no frozen case trips the new guards.
Verified: the three canonical hashes are unchanged
(compatibility 8ea8ccea…a2d75, oracle e53dfb7f…170c4,
witnesses 37243bcd…3fc91) and verify-s0 still passes 168/168.

## Test-side change forced by the fix

`tests/regression/test_unknown_constructs.py::test_unknown_mutation_code_raises`
previously reused the M01 case's `change` dict for every known code
(including M03/M04/M05/M06, whose references are absent from the M01
change). Under fail-closed that reuse now correctly raises, so the
"known codes still build" loop now fetches each code's own real
frozen case (all CP-G01-P01). This is a correction of the test to the
new contract, not a weakening: the unknown-code assertions are
untouched.
