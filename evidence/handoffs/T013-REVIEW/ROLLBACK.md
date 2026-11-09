# T013 re-review — rollback

This package adds only review documentation: the re-review report
(`evidence/review/re-review.md`) and this handoff package
(`evidence/handoffs/T013-REVIEW/`). It changes no product source, no
fixture, no contract, no test, and no frozen artifact, so rolling it
back is trivial and cannot change any gate result or hash.

To roll back the review commit(s):

```sh
cd ~/workspace/p019-resumematrix
git revert <T013-REVIEW commit hash>   # preferred: keeps history
# or, if the review commit is still the tip and nothing else is on top:
git reset --hard HEAD~1   # (repeat once if the handoff COMMIT.txt /
                          #  SHA256SUMS.txt commit is a separate tip)
```

What rollback restores: the repo state at `563a428` (FIX-P1-02
handoff), i.e. the three P1 fixes with no re-review record. The
first-round review records under `review/` are untouched by this
package and are not affected by rollback.

After rollback, re-run the gates to confirm nothing changed:

```sh
.venv/bin/python -m pytest -q
.venv/bin/python -m resumematrix.cli verify-s0
```

Expected after rollback: pytest 374 passed, verify-s0 PASS 168/168
(identical to before the review commit).
