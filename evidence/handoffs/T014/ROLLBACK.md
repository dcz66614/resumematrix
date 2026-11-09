# T014 — rollback

This package adds only the frozen release (`release/`, commit `aad5d4f`)
and this handoff package (`evidence/handoffs/T014/`). It changes no product
source, no fixture, no contract, no test, and no frozen artifact, so
rolling it back is trivial and cannot change any gate result or hash.

To roll back the handoff commit (keeps history):

```sh
cd ~/workspace/p019-resumematrix
git revert <T014-handoff commit hash>   # preferred
# or, if the handoff commit is still the tip and nothing else is on top:
git reset --hard HEAD~1
```

To roll back the freeze commit as well (removes `release/`):

```sh
git reset --hard c1c8539   # back to the FIX-N01-N02 HEAD; re-run gates to confirm
```

What rollback restores: the repo state at `c1c8539` (FIX-N01-N02), i.e.
all accepted work with no frozen release. The frozen zips already uploaded
to Drive (`01_release`, folder id `10z1wVRyY8-4ISgAihrJxWa8BDAni1aC5`)
are NOT removed by a git rollback; delete or supersede them in Drive
explicitly if a freeze is ever withdrawn, and never silently overwrite
them — a corrected freeze gets a new commit and new hashes.

After rollback, re-run the gates to confirm nothing changed:

```sh
.venv/bin/python -m pytest -q
.venv/bin/python -m resumematrix.cli verify-release
```
