# FIX-P1-02 — rollback

This fix is a single commit on top of `b56d37d` (FIX-P1-01 handoff):
`5bc3bf135ede1d7fb3c7472e05f2a4c5b9818931`.
To roll it back:

```sh
cd ~/workspace/p019-resumematrix
git revert 5bc3bf135ede1d7fb3c7472e05f2a4c5b9818931   # preferred: keeps history
# or, if the fix commit is still the tip and nothing else is on top:
git reset --hard HEAD~1
```

What rollback restores: the pre-fix silent-drop behaviour of
`build_recorded_calls` for completed tool calls whose parameters
cannot be derived (T013 P1-02 returns), and the removal of the 7
FIX-P1-02 regression tests.

No fixtures, contracts, oracle code, or conftest files were changed
by this fix, so rollback touches no frozen data and the canonical
hashes are unchanged either way. After rollback, re-run:

```sh
.venv/bin/python -m pytest -q
.venv/bin/python -m resumematrix.cli verify-s0
```

Expected after rollback: pytest 367 passed (the 7 FIX-P1-02 tests
are gone), verify-s0 PASS 168/168.
