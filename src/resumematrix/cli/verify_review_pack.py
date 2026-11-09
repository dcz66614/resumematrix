"""``verify-review-pack`` — T013 review-pack gate (REVIEWER-IMPLEMENTED).

Implemented by the T013 independent reviewer (not by the T004-T012
builders): the acceptance command
``python -m resumematrix.cli verify-review-pack`` did not exist in
the frozen candidate, so the reviewer added this minimal,
read-only command. It never modifies source, fixtures, contracts
or review files; it only reads ``review/`` and checks it against
the frozen candidate commit recorded in the review itself.

Checks (all must pass, exit 0; any failure prints the failing
check and exits 1):

1. ``review/REVIEW_INDEX.md`` exists and names every key file in
   :data:`KEY_FILES` (contracts, fixtures, Oracle, both engines,
   compare, classifier, witness, repository, migrations, CLI,
   report, UI sources, docs, packaging files and test dirs).
2. Every key file listed exists on disk (test dirs: the directory
   exists and holds at least one ``test_*.py``).
3. At least one ``review/REVIEW_PACK_*.md`` exists.
4. ``review/INDEPENDENT_REVIEW.md`` exists, names the frozen
   candidate commit :data:`REVIEWED_HEAD`, and carries ``## P0``,
   ``## P1`` and ``## P2`` finding sections.
5. Finding IDs (``P0-`` / ``P1-`` / ``P2-`` + digits) agree in both
   directions between ``INDEPENDENT_REVIEW.md`` and the review
   packs (no finding claimed in one place and missing in the other).
6. Every finding block in the packs and in ``INDEPENDENT_REVIEW.md``
   carries reproduction steps (contains "复现") and a file:line
   reference (``<path>:<line>``).

This command is review tooling. It is not product logic and must
not be read as builder evidence: the reviewer wrote it, ran it
once, and recorded the result in ``review/INDEPENDENT_REVIEW.md``.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

# Frozen candidate this review round covers (HEAD at review start).
REVIEWED_HEAD = "76f5699"

KEY_FILES = (
    # Contracts / environment / fixtures
    "contracts/GRAPH_CONTRACT.md",
    "contracts/GRAPH_SCHEMA.json",
    "contracts/STATE_SCHEMA.json",
    "contracts/TOOL_CONTRACT.json",
    "contracts/CHECKPOINT_SCHEMA.json",
    "contracts/COMPATIBILITY_ENUMS.json",
    "contracts/CANONICAL_HASH.md",
    "environment/ENVIRONMENT_BASELINE.md",
    "fixtures/s0/CHECKPOINT_GOLDENS.json",
    "fixtures/s0/MIGRATION_MUTATIONS.json",
    "fixtures/s0/EXPECTED_LABELS.json",
    "fixtures/s0/FIXTURE_MANIFEST.json",
    "fixtures/s0/README.md",
    # Oracle / engines
    "oracle/reference_oracle/oracle.py",
    "src/resume_engine_s0/engine.py",
    "src/resumematrix/engine/engine.py",
    "src/resumematrix/engine/mock_tools.py",
    "src/resumematrix/engine/validation.py",
    "src/resumematrix/engine/values.py",
    # Compare / classifier / witness
    "src/resumematrix/compare/compare.py",
    "src/resumematrix/classifier/classifier.py",
    "src/resumematrix/witness/witness.py",
    # Repository / migrations
    "src/resumematrix/repository/repository.py",
    "src/resumematrix/repository/migrations.py",
    "migrations/001_initial.sql",
    # CLI / report
    "src/resumematrix/cli/__init__.py",
    "src/resumematrix/cli/__main__.py",
    "src/resumematrix/cli/batch.py",
    "src/resumematrix/cli/verify_release.py",
    "src/resumematrix/report/report.py",
    # UI
    "ui/src/App.tsx",
    "ui/src/main.tsx",
    "ui/src/data/backend.ts",
    "ui/src/graph-compare/GraphCompare.tsx",
    "ui/src/graph-compare/deriveGraph.ts",
    "ui/src/components/graph/GraphView.tsx",
    "ui/src/components/graph/layout.ts",
    "ui/src/compatibility-matrix/CompatibilityMatrix.tsx",
    "ui/src/compatibility-matrix/matrixModel.ts",
    "ui/src/case-evidence/CaseEvidence.tsx",
    # Docs / packaging
    "README.md",
    "docs/PRIVACY.md",
    "docs/SECURITY.md",
    "docs/DEPENDENCIES.md",
    "SBOM.json",
    "THIRD_PARTY_NOTICES.md",
    "pyproject.toml",
    "ui/package.json",
    # Test dirs (directory must exist and hold >=1 test_*.py)
    "tests/contracts",
    "tests/fixtures",
    "tests/s0",
    "tests/engine",
    "tests/compare",
    "tests/classifier",
    "tests/witness",
    "tests/repository",
    "tests/cli",
    "tests/report",
    "tests/security",
    "tests/regression",
)

_FINDING_RE = re.compile(r"\bP[012]-\d+\b")
_FILE_LINE_RE = re.compile(r"[\w./-]+\.(?:py|ts|tsx|md|json|sql|toml):\d+")


def _read(path: Path):
    return path.read_text(encoding="utf-8")


_HEADING_FINDING_RE = re.compile(r"^#{1,4}\s+(P[012]-\d+)\b", re.MULTILINE)


def _finding_blocks(text: str):
    """Split text into (finding_id, block_text) by finding headings.

    Only Markdown headings introduce a finding block; table mentions
    of an ID do not, so the summary tables in INDEPENDENT_REVIEW.md
    cannot create spurious blocks.
    """
    ids = list(_HEADING_FINDING_RE.finditer(text))
    blocks = []
    for i, m in enumerate(ids):
        end = ids[i + 1].start() if i + 1 < len(ids) else len(text)
        blocks.append((m.group(1), text[m.start():end]))
    return blocks


def run_checks(root: Path):
    """Return (failures, notes): failures is a list of strings."""
    failures, notes = [], []
    review = root / "review"
    index = review / "REVIEW_INDEX.md"
    indep = review / "INDEPENDENT_REVIEW.md"
    packs = sorted(review.glob("REVIEW_PACK_*.md"))

    # 1. REVIEW_INDEX exists and names every key file.
    if not index.is_file():
        failures.append("review/REVIEW_INDEX.md is missing")
        return failures, notes
    index_text = _read(index)
    missing_names = [f for f in KEY_FILES if f not in index_text]
    if missing_names:
        failures.append(
            "REVIEW_INDEX.md does not name: " + ", ".join(missing_names))
    else:
        notes.append(f"REVIEW_INDEX names all {len(KEY_FILES)} key files")

    # 2. Every key file exists on disk.
    missing_files = []
    for rel in KEY_FILES:
        p = root / rel
        if rel.startswith("tests/"):
            if not (p.is_dir() and list(p.glob("test_*.py"))):
                missing_files.append(rel)
        elif not p.is_file():
            missing_files.append(rel)
    if missing_files:
        failures.append("key file(s) missing on disk: " + ", ".join(missing_files))
    else:
        notes.append(f"all {len(KEY_FILES)} key files exist on disk")

    # 3. At least one review pack.
    if not packs:
        failures.append("no review/REVIEW_PACK_*.md found")
    else:
        notes.append(f"{len(packs)} review pack(s): "
                     + ", ".join(p.name for p in packs))

    # 4. INDEPENDENT_REVIEW exists, names frozen HEAD, has P0/P1/P2.
    if not indep.is_file():
        failures.append("review/INDEPENDENT_REVIEW.md is missing")
        return failures, notes
    indep_text = _read(indep)
    if REVIEWED_HEAD not in indep_text:
        failures.append(
            f"INDEPENDENT_REVIEW.md does not name frozen HEAD {REVIEWED_HEAD}")
    for section in ("## P0", "## P1", "## P2"):
        if section not in indep_text:
            failures.append(
                f"INDEPENDENT_REVIEW.md is missing section {section!r}")
    if not any(f.startswith("INDEPENDENT_REVIEW.md is missing section")
               for f in failures):
        notes.append("INDEPENDENT_REVIEW.md names frozen HEAD and has P0/P1/P2 sections")

    # 5. Finding IDs agree both ways between review and packs.
    indep_ids = set(_FINDING_RE.findall(indep_text))
    pack_text = "\n".join(_read(p) for p in packs)
    pack_ids = set(_FINDING_RE.findall(pack_text))
    if indep_ids - pack_ids:
        failures.append("findings in INDEPENDENT_REVIEW.md but not in any pack: "
                        + ", ".join(sorted(indep_ids - pack_ids)))
    if pack_ids - indep_ids:
        failures.append("findings in review packs but not in INDEPENDENT_REVIEW.md: "
                        + ", ".join(sorted(pack_ids - indep_ids)))
    if indep_ids and indep_ids == pack_ids:
        notes.append(f"finding IDs agree both ways ({len(indep_ids)} findings)")

    # 6. Every finding block carries reproduction steps + file:line.
    bad_blocks = []
    for source_name, text in (("INDEPENDENT_REVIEW.md", indep_text),
                              ("review packs", pack_text)):
        for fid, block in _finding_blocks(text):
            if "复现" not in block:
                bad_blocks.append(f"{fid} in {source_name}: no reproduction steps (复现)")
            elif not _FILE_LINE_RE.search(block):
                bad_blocks.append(f"{fid} in {source_name}: no file:line reference")
    if bad_blocks:
        failures.extend(bad_blocks)
    else:
        notes.append("every finding block has reproduction steps and a file:line reference")
    return failures, notes


def cmd_verify_review_pack(args) -> int:
    root = Path(__file__).resolve().parents[3]
    failures, notes = run_checks(root)
    for note in notes:
        print(f"verify-review-pack: ok - {note}")
    if failures:
        for failure in failures:
            print(f"verify-review-pack: FAIL - {failure}", file=sys.stderr)
        print(f"verify-review-pack: FAIL ({len(failures)} check(s) failed)",
              file=sys.stderr)
        return 1
    print("verify-review-pack: PASS (review index, packs and independent "
          "review are complete and cross-consistent)")
    return 0


def register_subcommands(subparsers) -> None:
    """Add the T013 ``verify-review-pack`` subcommand."""
    p = subparsers.add_parser(
        "verify-review-pack",
        help="T013 review gate: check review/REVIEW_INDEX.md names all "
             "key files, review packs exist, INDEPENDENT_REVIEW.md is "
             "complete, and finding IDs agree both ways (exit 0 only "
             "if all checks pass)")
    p.set_defaults(func=cmd_verify_review_pack)
