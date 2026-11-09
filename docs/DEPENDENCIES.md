# Dependencies — P019 ResumeMatrix

> T012 compliance document. Scan date: 2026-11-08 (UTC).
> Method and full lists are in `evidence/handoffs/T012/EVIDENCE/`
> (`npm-licenses.json` / `npm-licenses.md`,
> `python-venv-licenses.json`); `SBOM.json` at the repository root
> is the machine-readable form of the same inventory.

## 1. Summary

| Ecosystem | Packages | Runtime | Licenses found | UNKNOWN |
|---|---|---|---|---|
| Python (runtime) | **0 third-party** — stdlib only | — | — | 0 |
| Python (venv: test/build tooling) | 7 | no | MIT, Apache-2.0, BSD-2-Clause | 0 |
| npm (`ui/`, locked) | 207 | 3 prod | MIT, ISC, Apache-2.0, BSD-2-Clause, BSD-3-Clause, MIT-0, CC-BY-4.0 | 0 |

No dependency is fetched at run time. The product runs fully
offline once installed; `npm ci` / venv creation are the only
network steps, and neither is part of running the product.

## 2. Python

`pyproject.toml` declares **no runtime dependencies**
(`requires-python = ">=3.12,<3.13"`, build backend setuptools).
Everything in `src/` and `oracle/` is stdlib-only
(`json`, `hashlib`, `sqlite3`, `pathlib`, `copy`, `re`, `dataclasses`).

The `.venv` holds development/test tooling only — it is **not**
shipped or needed to run the product:

| Package | Version | License | Purpose |
|---|---|---|---|
| pytest | 9.2.0 | MIT | test runner |
| setuptools | 84.2.1 | MIT | build backend |
| packaging | 26.3 | Apache-2.0 OR BSD-2-Clause | setuptools dependency |
| pluggy | 1.7.0 | MIT | pytest plugin system |
| iniconfig | 2.3.1 | MIT | pytest config parsing |
| Pygments | 2.21.0 | BSD-2-Clause | pytest terminal output |
| pip | 24.0 | MIT | installer |

License source: installed package metadata
(`importlib.metadata`: `License-Expression` preferred, else
`License` field). No license was guessed.

## 3. npm (`ui/`)

Lockfile: `ui/package-lock.json` (lockfileVersion 3, 207 packages).
License source: each package's installed
`ui/node_modules/<pkg>/package.json` `license` field, falling back
to the lockfile entry; 0 packages lacked a declared license.

### 3.1 Production (runtime) dependencies — 3 packages, all MIT

| Package | Version | License |
|---|---|---|
| react | 19.3.1 | MIT |
| react-dom | 19.3.1 | MIT |
| scheduler | 0.28.0 | MIT |

(`scheduler` is react-dom's own dependency, listed by the lockfile
as non-dev.)

### 3.2 Development dependencies — 204 packages

License counts over all 207 locked packages:

| License | Packages |
|---|---|
| MIT | 185 |
| ISC | 8 |
| Apache-2.0 | 8 |
| BSD-2-Clause | 2 |
| BSD-3-Clause | 2 |
| MIT-0 | 1 (`@csstools/color-helpers` 5.1.0) |
| CC-BY-4.0 | 1 (`caniuse-lite` 1.0.30001823 — data, not code) |

Notable dev packages: `vite` 6.3.5, `vitest` 3.1.4, `typescript`
5.9.3, `@vitejs/plugin-react` 4.4.1, `@playwright/test` 1.65.0
(Apache-2.0), `@testing-library/react` 16.3.0, `jsdom` 26.1.0.
Full per-package list: `evidence/handoffs/T012/EVIDENCE/npm-licenses.md`.

### 3.3 License compatibility note

All 207 licenses are permissive (MIT / ISC / Apache-2.0 / BSD /
MIT-0 / CC-BY-4.0 data). No copyleft (GPL/LGPL/AGPL) dependency
was found in the lockfile. This is a scan result, not legal advice;
the project's own license is not yet declared — see §5.

## 4. Vulnerability audit status

- `npm audit --omit=dev`: **NOT_RUN** — the audit endpoint is
  blocked by the environment's proxy policy:
  `403 Forbidden - POST https://registry.npmjs.org/-/npm/v1/security/audits/quick - policy_denied`
  (exit code 1). Full log:
  `evidence/handoffs/T012/EVIDENCE/npm-audit-omit-dev.log`.
  No audit result was fabricated and no vulnerability claim is made
  for the 207 npm packages.
- Python: no audit tool was run either (zero runtime dependencies;
  the 7 venv packages are dev tooling). `pip audit` was not
  attempted; running it would need the same blocked registry
  access.
- Re-run the audit on an unblocked network before any distribution
  beyond this VM.

## 5. Project's own license — NOT DECLARED (honest gap)

`pyproject.toml` and `ui/package.json` declare **no license** for
ResumeMatrix itself, and there is no `LICENSE` file in the
repository. `SBOM.json` records this explicitly instead of
inventing one. T012 does not choose a license — that is a decision
for Sam / the T014 freeze step. Until one is chosen, the code must
not be distributed as if licensed.

## 6. How to reproduce this inventory

```bash
# npm: every locked package + its installed license field
python3 -c "import json; ..."   # see evidence/handoffs/T012/EVIDENCE/npm-licenses.json (generated from ui/package-lock.json + ui/node_modules/*/package.json)
# Python venv: installed metadata
.venv/bin/python -c "import importlib.metadata as m; ..."
# Machine-readable SBOM (same data)
cat SBOM.json
```
