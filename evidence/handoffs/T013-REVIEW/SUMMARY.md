# T013 复审 — summary

## Task

Independently re-review the three FIX-P1-0x fixes for T013 P1-01 / P1-02 /
P1-03 (first-round review NOT PASS, 0 P0 / 3 P1 / 11 P2, submission
`0572002`). The re-reviewer is a fresh session that took part in none of
T001–T012, none of the fixes, and none of the first-round review, and
verified everything with its own probes, commands and gate runs — no
fixer report was taken on trust. No product source was modified; only
this review report (`evidence/review/re-review.md`) and this handoff
package were written.

## Verdict: T013 re-review PASS (P0 0 / P1 0 / P2 13)

- **P1-01 — CLEARED.** Coordinator repro (`CASE-CP-G01-P01-M01`,
  `old_node_id` → `no.such.node`) now raises `ValueError`; spot checks
  M03/M05/M06 dangling references raise; M02/M04 and M06 dangling
  `removed_parameter` raise; all real M01–M06 + CTRL cases still build.
- **P1-02 — CLEARED.** `CP-G01-P03` double-missing (`lookup_key` +
  `lookup_result`) now raises `ValueError` instead of returning `[]`;
  each single-missing still derives the call with parameters identical
  to the frozen baseline (`{"key": "synthetic-item-03"}`); `lookup_result`
  without `item` raises; `run_matrix_data` on double-missing input fails
  loudly instead of scoring rows.
- **P1-03 — CLEARED (for the specified commands).** `pytest -q
  tests/regression tests/security` → 90 passed; reverse order → 90
  passed; full suite → 374 passed.
- **No new P0/P1** from the three fixes (diffs read line by line;
  `cli/__init__.py` guards are fail-closed only; conftest packaging
  touches import lines only; the `test_unknown_mutation_code_raises`
  loop change strengthens, not weakens, the test).
- **11 first-round P2s: all still hold** (re-verified one by one,
  methods in `evidence/review/re-review.md` §4).
- **2 new P2s found by this re-review:**
  - N-01: the same top-level `conftest` collision survives in
    `tests/compare` / `tests/witness` / `tests/classifier`
    (`pytest -q tests/compare tests/witness` and `tests/witness
    tests/classifier` both fail collection with 2 errors in either
    order). Loud failure, no gate depends on it → P2.
  - N-02: M06 silently accepts a `renamed_parameter: {}` or a change
    naming no parameter operation as a no-op (only the version stamp
    changes). Referenced tool exists, frozen corpus has no such shape
    → P2, low priority.
- **Gates (all run by the re-reviewer on HEAD `563a428`):** pytest 374
  passed; verify-s0 PASS (168/168); verify-release PASS (all 5 steps);
  verify-review-pack PASS; re-reviewer probe script 27 checks, 0 failed.
  Three canonical hashes unchanged from frozen S0
  (compatibility `8ea8ccea…a2d75`, oracle `e53dfb7f…170c4`, witnesses
  `37243bcd…3fc91`).

## Changed files

- `evidence/review/re-review.md` (new: the re-review report)
- `evidence/handoffs/T013-REVIEW/` (this handoff package)

NOT changed: `review/` first-round records, any product source
(`src/`, `contracts/`, `fixtures/`, `oracle/`, `tests/`, `ui/`),
any frozen data. No Drive / GitHub / messages touched.

## Evidence

- Full report: `evidence/review/re-review.md`
- Probe scripts (reviewer's own, written fresh; `/tmp` originals):
  `EVIDENCE/rereview-probes.py` (27 checks), `EVIDENCE/t013_p201.py` /
  `EVIDENCE/t013_p201b.py` (P2-01 depth probes),
  `EVIDENCE/t013_edge.py` (N-02 M06 no-op edge)
- Real logs: `TEST_LOGS/` (pytest-full, both subset orders,
  verify-s0, verify-release, verify-review-pack, rereview-probes,
  subset-compare-witness / subset-witness-classifier /
  subset-compare-classifier, npm-audit, edge-m06-noop)
- Commands: `TEST_COMMANDS.txt`
