# T013 re-review — known limitations

- The re-review verified the three P1 fixes and re-checked the 11 P2
  dispositions; it is not a second full T013 review. Areas the
  first-round review covered (Oracle independence, full test-truth
  audit, UI, SQLite/migrations, privacy/security docs) were not
  re-audited wholesale — only the fix diffs and their blast radius
  were read line by line.
- N-01's subset scan covered the 8 two-directory combinations that
  involve a bare `from conftest import` directory; three-or-more
  directory combinations were not exhaustively enumerated, but the
  root cause is the same and the conclusion does not change.
- P2-01's `validate_state_schema` probe needs a schema nested through
  `properties` layer by layer; a value nested through arbitrary keys
  does not recurse in that function (the re-reviewer's first probe
  shape missed this and was corrected — see report §4, P2-01).
- The `verify-review-pack` gate checks the first-round review pack's
  completeness and cross-consistency; it does not re-verify the
  first-round findings themselves (that is what this re-review did
  for the P1s and P2 dispositions).
- No Windows verification (P2-08); no Playwright e2e; no third-party
  security audit.
- Probe scripts live in `/tmp` on the review VM; copies are in this
  package's `EVIDENCE/` so the checks can be re-run from the repo.
