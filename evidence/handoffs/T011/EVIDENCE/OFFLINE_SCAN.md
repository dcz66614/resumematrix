# P019 ResumeMatrix — Offline scan (T011)

Command: `.venv/bin/python tests/regression/offline_scan.py`
Run at: 2026-11-08T03:24:56Z (UTC), from the repository root.
Scanner: `tests/regression/offline_scan.py` (same checks as `tests/regression/test_offline.py`).

## Scope

- Source: `src/`, `oracle/`, `contracts/`, `ui/src/`, plus config files
  (`pyproject.toml`, `package.json`, `ui/package.json`, `ui/vite.config.ts`,
  `ui/tsconfig.json`, `ui/playwright.config.ts`).
- Checks: external URLs, key material, outbound-call imports, loopback-only serving.

## Allow-list (explicit, with reason)

- `https://resumematrix.local/contracts/.../v1` — `$id` namespace identifiers in
  contracts; non-routable, never fetched (the code has no network client).
- `https://json-schema.org/draft/2020-12/schema` — the JSON Schema dialect URI in
  contracts `$schema` fields; a namespace identifier, never fetched.
- `http://127.0.0.1:4173` — loopback base URL in `ui/playwright.config.ts`
  (Playwright preview server, local only).
- `api_key` / `password` / `access_token` etc. appear only as *names* in the
  forbidden-key denylist in `src/resumematrix/repository/repository.py`
  (keys a real session payload would carry; a synthetic fixture must never
  contain them). The scan only flags such a name when a literal value is
  assigned to it — no such assignment exists.

## Findings

```
PASS external-url
PASS key-value
PASS sk-key
PASS aws-key
PASS pem-key
PASS network-import
PASS absolute-fetch
PASS loopback-bind
PASS listen-all
offline-scan: PASS (0 finding(s) total)
EXIT=0
```

## Loopback binding (verified separately)

- `ui/vite.config.ts`: `server: { host: '127.0.0.1', port: 5173 }`.
- No `0.0.0.0` listener in `src/` or `ui/src/`.
- UI fetches are relative only (`fetch('/data/...')` in `ui/src/data/backend.ts`);
  no absolute-URL fetch exists.
- No `socket` / `urllib` / `requests` / `httpx` / `aiohttp` imports in
  `src/` or `oracle/`.

## Verdict

PASS — 0 findings. The product is offline-verifiable: no external URL is
fetched, no real key material exists in the tree, no outbound call is made,
and the only server binds loopback.
