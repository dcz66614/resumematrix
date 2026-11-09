# FIX-P1-01 — rollback

This fix is a single commit on top of `c3626a6` (FIX-P1-03 handoff).
To roll it back:

```sh
cd ~/workspace/p019-resumematrix
git revert <FIX-P1-01 commit hash>   # preferred: keeps history
# or, if the fix commit is still the tip and nothing else is on top:
git reset --hard HEAD~1
```

What rollback restores: the pre-fix silent no-op behaviour of
`build_new_contracts` for dangling M01–M06 references (T013 P1-01
returns), and the old `test_unknown_mutation_code_raises` loop that
reuses the M01 change dict for all codes.

No fixtures, contracts, oracle code, or conftest files were changed
by this fix, so rollback touches no frozen data and the canonical
hashes are unchanged either way. After rollback, re-run:

```sh
.venv/bin/python -m pytest -q
.venv/bin/python -m resumematrix.cli verify-s0
```

Expected after rollback: pytest 358 passed (the 9 FIX-P1-01 tests
are gone), verify-s0 PASS 168/168.
