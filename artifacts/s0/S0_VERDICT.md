# P019 ResumeMatrix — S0 Verdict (T003)

Seed: `P019-RESUMEMATRIX-S0-2026-01` · Contract: `resumematrix/v1` · Cases: 168 (144 mutation + 24 control)

## Verdict: PASS

Label agreement with frozen goldens: 168/168 (mismatches: 0).
Migration witnesses validated: 48/48.

## Five hard gates

| Gate | Result | Required | Pass |
|---|---|---|---|
| incompatible_detection | 48/48 | 100% (48/48) | PASS |
| silent_state_loss | 0 (of 168 cases) | 0 | PASS |
| wrong_recovery_node | 0 (of 168 cases) | 0 | PASS |
| false_block_rate | 0/72 (0.00%) | <=5% (<=3 of 72) | PASS |
| repeat_hash | 100 runs, identical=True | 100 runs, identical SHA-256 | PASS |

## Canonical hashes (100-run repeat)

- `compatibility_matrix_sha256`: `8ea8cceaa257bccf81d62c598c7a0a336a2646d8ef8c433d12b95c13970a2d75`
- `oracle_comparison_sha256`: `e53dfb7f8eb8dfb778c9203aa06f4f109d0874869f5741b8476076fbe4c170c4`
- `migration_witnesses_sha256`: `37243bcd7abe60c21068b96f55b8d6fd8c45744545ff2e8811c8e3a3c953fc91`

## Notes and limitations

- The G02 false branch exists in the frozen graph but no golden
  checkpoint exercises it (`approved` is always true in S0
  goldens). The Oracle implements the false branch; it is covered
  by a synthetic test in tests/s0, not by a golden case.
- `USER_VALUE_NOT_MEASURED`: S0 PASS only clears the technical
  gate; it is not product acceptance and not a user-value claim.
- Hash targets are the canonical bytes of compatibility_matrix,
  oracle_comparison and migration_witnesses (see
  contracts/CANONICAL_HASH.md §5). They are embedded in
  RESUME_ORACLE_REPORT.json; no extra artifact files are written.
