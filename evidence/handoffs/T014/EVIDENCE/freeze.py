#!/usr/bin/env python3
"""P019 T014 freeze: build source.zip + dist.zip deterministically.

source.zip: all git-tracked files at HEAD except 00_spec/ (specs already
archived in Drive 00_spec). Tracked files exclude .venv/, node_modules/,
ui/dist/, *.sqlite3/*.db, .git/, __pycache__/ by construction (.gitignore).
dist.zip: ui/dist/ build output + RUNNING.md.
FILE_MANIFEST.csv: relative path, bytes, SHA-256 for every file in source.zip.
"""
import csv
import hashlib
import io
import subprocess
import zipfile
from pathlib import Path

ROOT = Path("/home/hatch/workspace/p019-resumematrix")
RELEASE = ROOT / "release"
FIXED_DATE = (1980, 1, 1, 0, 0, 0)


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def add_file(zf: zipfile.ZipFile, arcname: str, data: bytes):
    info = zipfile.ZipInfo(arcname, date_time=FIXED_DATE)
    info.compress_type = zipfile.ZIP_DEFLATED
    info.external_attr = 0o644 << 16
    zf.writestr(info, data)


def main():
    tracked = subprocess.check_output(
        ["git", "ls-files"], cwd=ROOT, text=True
    ).splitlines()
    files = [p for p in tracked if not p.startswith("00_spec/")]
    files.sort()
    assert files, "no tracked files"
    assert not any(p.startswith("release/") for p in files), "release/ tracked?"

    manifest_rows = []
    src_zip = RELEASE / "source.zip"
    with zipfile.ZipFile(src_zip, "w", zipfile.ZIP_DEFLATED) as zf:
        for rel in files:
            p = ROOT / rel
            data = p.read_bytes()
            manifest_rows.append((rel, len(data), hashlib.sha256(data).hexdigest()))
            add_file(zf, rel, data)
    print(f"source.zip: {len(files)} files, {src_zip.stat().st_size} bytes, "
          f"sha256={sha256_file(src_zip)}")

    with open(RELEASE / "FILE_MANIFEST.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["relative_path", "bytes", "sha256"])
        w.writerows(manifest_rows)
    print(f"FILE_MANIFEST.csv: {len(manifest_rows)} rows")

    running = (ROOT / "release" / "RUNNING.md").read_text()
    dist_files = sorted(
        str(p.relative_to(ROOT / "ui" / "dist"))
        for p in (ROOT / "ui" / "dist").rglob("*") if p.is_file()
    )
    dist_zip = RELEASE / "dist.zip"
    with zipfile.ZipFile(dist_zip, "w", zipfile.ZIP_DEFLATED) as zf:
        for rel in dist_files:
            add_file(zf, rel, (ROOT / "ui" / "dist" / rel).read_bytes())
        add_file(zf, "RUNNING.md", running.encode())
    print(f"dist.zip: {len(dist_files)} dist files + RUNNING.md, "
          f"{dist_zip.stat().st_size} bytes, sha256={sha256_file(dist_zip)}")


if __name__ == "__main__":
    main()
