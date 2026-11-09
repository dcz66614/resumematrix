"""Standalone offline scan for P019 ResumeMatrix (T011).

Checks, over the source tree, configuration and UI:

1. No external URL — any ``http://`` / ``https://`` outside the
   allow-listed ``$id`` namespace identifiers
   (``https://resumematrix.local/contracts/...``, a non-routable
   local identifier, never fetched), the JSON Schema dialect URI
   (``https://json-schema.org/draft/2020-12/schema``, a namespace
   identifier in contracts ``$schema`` fields), and loopback URLs
   (``http://127.0.0.1:...`` in the Playwright config) is a failure.
2. No real key material — no ``sk-...`` / AWS-style access keys,
   no PEM private-key blocks, no credential assigned a literal value.
3. No outbound calls — no ``socket`` / ``urllib`` / ``requests`` /
   ``httpx`` imports in Python, no absolute-URL ``fetch(`` in the UI
   (only relative ``/data/...`` local fetches).
4. Local-only serving — the Vite dev server binds ``127.0.0.1`` and
   no ``0.0.0.0`` listener exists anywhere in ``src/`` / ``ui/``.

Run: ``.venv/bin/python tests/regression/offline_scan.py``
Exit 0 = all checks pass. Prints one PASS/FAIL line per check plus
the offending file:line for every finding.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

# (label, root-relative directories, glob)
SCAN_TREES = (
    ("python/oracle", ("src", "oracle"), "*.py"),
    ("contracts", ("contracts",), "*.json"),
    ("ui-src", ("ui/src",), "*.ts*"),
    ("config", ("",), None),  # handled separately below
)

ALLOWED_URL_RE = re.compile(
    r"https://resumematrix\.local/contracts/[a-z]+/v1")
# Allow-listed URL shapes (identifiers / loopback only, never fetched):
# - the JSON Schema dialect URI in contracts/*.json ``$schema`` fields
#   (a namespace identifier; the code has no network client at all);
# - loopback base URLs used by Playwright (ui/playwright.config.ts).
ALLOWED_URL_EXTRA_RE = re.compile(
    r"https://json-schema\.org/draft/2020-12/schema|"
    r"https?://(?:127\.0\.0\.1|localhost|\[::1\])(?::\d+)?(?:/.*)?$")
URL_RE = re.compile(r"https?://[^\s\"'<>]+")
NETWORK_IMPORT_RE = re.compile(
    r"^\s*(?:import|from)\s+(socket|urllib|urllib\.request|requests|httpx|aiohttp)\b",
    re.MULTILINE)
ABSOLUTE_FETCH_RE = re.compile(r"fetch\(\s*[\"']https?://")
KEY_VALUE_RE = re.compile(
    r"(?i)(api[_-]?key|secret|password|access[_-]?token)\s*[:=]\s*"
    r"[\"'][^\"'\s]{8,}[\"']")
SK_KEY_RE = re.compile(r"\bsk-[A-Za-z0-9]{8,}\b")
AWS_KEY_RE = re.compile(r"\bAKIA[0-9A-Z]{16}\b")
PEM_RE = re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")
LISTEN_ALL_RE = re.compile(r"0\.0\.0\.0")

CONFIG_FILES = (
    "pyproject.toml", "package.json", "ui/package.json",
    "ui/vite.config.ts", "ui/tsconfig.json", "ui/playwright.config.ts",
)

SOURCE_EXTS = {".py", ".ts", ".tsx", ".js", ".json", ".md", ".toml",
               ".html", ".css"}


def _iter_files(dirs, glob):
    for rel in dirs:
        base = ROOT / rel if rel else ROOT
        if not base.exists():
            continue
        if glob is None:
            continue
        yield from base.rglob(glob)


def scan():
    findings = []  # (check, path, line_no, text)

    def add(check, path, line_no, text):
        findings.append((check, str(path), line_no, text.strip()[:160]))

    # 1. External URLs (src, oracle, contracts, ui/src, config files).
    url_files = list(_iter_files(("src", "oracle", "contracts", "ui/src"),
                                 "*"))
    url_files += [ROOT / f for f in CONFIG_FILES if (ROOT / f).exists()]
    for path in sorted(set(url_files)):
        if path.suffix not in SOURCE_EXTS or path.is_dir():
            continue
        if "node_modules" in path.parts or ".venv" in path.parts:
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for i, line in enumerate(text.splitlines(), 1):
            for url in URL_RE.findall(line):
                clean = url.rstrip(".,;")
                if (ALLOWED_URL_RE.fullmatch(clean)
                        or ALLOWED_URL_EXTRA_RE.fullmatch(clean)):
                    continue
                add("external-url", path.relative_to(ROOT), i, url)

    # 2. Key material (Python + UI + contracts only; never scan .env).
    for path in sorted(set(_iter_files(("src", "oracle", "ui/src"),
                                       "*")) |
                       set(_iter_files(("contracts",), "*.json"))):
        if path.suffix not in SOURCE_EXTS or "node_modules" in path.parts:
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for i, line in enumerate(text.splitlines(), 1):
            if KEY_VALUE_RE.search(line):
                add("key-value", path.relative_to(ROOT), i, line)
            if SK_KEY_RE.search(line):
                add("sk-key", path.relative_to(ROOT), i, line)
            if AWS_KEY_RE.search(line):
                add("aws-key", path.relative_to(ROOT), i, line)
            if PEM_RE.search(line):
                add("pem-key", path.relative_to(ROOT), i, line)

    # 3. Outbound calls.
    for path in sorted(set(_iter_files(("src", "oracle"), "*.py"))):
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for match in NETWORK_IMPORT_RE.finditer(text):
            line_no = text[:match.start()].count("\n") + 1
            add("network-import", path.relative_to(ROOT), line_no,
                match.group(0))
    for path in sorted(set(_iter_files(("ui/src",), "*.ts*"))):
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for i, line in enumerate(text.splitlines(), 1):
            if ABSOLUTE_FETCH_RE.search(line):
                add("absolute-fetch", path.relative_to(ROOT), i, line)

    # 4. Loopback-only serving.
    vite = ROOT / "ui" / "vite.config.ts"
    vite_text = vite.read_text(encoding="utf-8") if vite.exists() else ""
    if "host: '127.0.0.1'" not in vite_text:
        add("loopback-bind", vite.relative_to(ROOT), 0,
            "vite server host is not 127.0.0.1")
    for path in sorted(set(_iter_files(("src", "ui/src"), "*"))):
        if path.suffix not in SOURCE_EXTS:
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for i, line in enumerate(text.splitlines(), 1):
            if LISTEN_ALL_RE.search(line):
                add("listen-all", path.relative_to(ROOT), i, line)
    return findings


CHECKS = ("external-url", "key-value", "sk-key", "aws-key", "pem-key",
          "network-import", "absolute-fetch", "loopback-bind",
          "listen-all")


def main() -> int:
    findings = scan()
    ok = True
    for check in CHECKS:
        bad = [f for f in findings if f[0] == check]
        if bad:
            ok = False
            print(f"FAIL {check}: {len(bad)} finding(s)")
            for _c, path, line_no, text in bad:
                print(f"  {path}:{line_no}: {text}")
        else:
            print(f"PASS {check}")
    print(f"offline-scan: {'PASS' if ok else 'FAIL'} "
          f"({len(findings)} finding(s) total)")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
