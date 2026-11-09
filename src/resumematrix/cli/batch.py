"""P019 T010 -- CLI batch commands.

Four subcommands, all offline and deterministic (no timestamps, no
UUIDs, no machine paths in any output):

* ``run-matrix`` -- run the full 168-case matrix twice from the
  frozen fixtures (the second run is the determinism check), build
  the JSON + Markdown batch report, optionally store the run in a
  T009 SQLite repository and record the exports in its index.
* ``export-report`` -- re-export a stored run from a T009 SQLite
  repository to JSON + Markdown. A pure function of the stored run:
  re-exporting the same run yields byte-identical files. (The
  repository stores matrix cells and validated witnesses only, not
  the oracle comparison's terminal states; the export says so.)
* ``list-runs`` -- list the runs stored in a repository.
* ``init-workspace`` -- create a workspace in a repository and seed
  it from the frozen fixtures (T009 ``seed_workspace_from_fixtures``).

Exit codes: 0 success (for ``run-matrix``: the four batch gates
PASS *and* the two matrix runs hash-identical); 1 any failure
(missing fixtures / database / workspace / run, duplicate run id,
gate FAIL, non-identical repeat); 2 argparse usage errors.

These commands never modify ``contracts/``, ``fixtures/s0/``,
``oracle/`` or the UI, and never change the public behaviour of the
T004--T009 modules: they only read fixture data through the S0
helpers in :mod:`resumematrix.cli` and store results through the
T009 :class:`~resumematrix.repository.Repository`.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

from resumematrix import cli as _cli
from resumematrix.report import (
    build_report,
    pretty_text,
    render_json,
    render_markdown,
    report_filenames,
    sha256_hex,
)
from resumematrix.repository import (
    Repository,
    RepositoryError,
    WorkspaceExistsError,
    WorkspaceNotFoundError,
    seed_workspace_from_fixtures,
)

__all__ = ["register_subcommands"]

ROOT = Path(__file__).resolve().parents[3]
DEFAULT_FIXTURES = ROOT / "fixtures" / "s0"

_RUN_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,127}$")
_HASH_KEYS = ("compatibility_matrix_sha256", "oracle_comparison_sha256",
              "migration_witnesses_sha256")


def _fail(message) -> int:
    print(f"error: {message}", file=sys.stderr)
    return 1


def _check_run_id(run_id) -> str | None:
    if not _RUN_ID_RE.match(str(run_id)):
        return (f"run_id {run_id!r} must match "
                "[A-Za-z0-9][A-Za-z0-9_-]{0,127} (it is also used "
                "as an export filename, so no path characters)")
    return None


def _default_fixtures(args) -> Path:
    return Path(args.fixtures) if getattr(args, "fixtures", None) else DEFAULT_FIXTURES


def _run_matrix_twice(fixtures_dir):
    """Run the matrix twice; return (first, hashes, identical).

    Raises FileNotFoundError / ValueError / KeyError on bad fixtures.
    """
    goldens, mutations, labels_doc = _cli.load_s0_fixtures(fixtures_dir)
    first = _cli.run_matrix_data(goldens, mutations, labels_doc)
    second = _cli.run_matrix_data(goldens, mutations, labels_doc)
    hashes = {
        "compatibility_matrix_sha256": _cli.canonical_sha256(first[0]),
        "oracle_comparison_sha256": _cli.canonical_sha256(first[1]),
        "migration_witnesses_sha256": _cli.canonical_sha256(first[2]),
    }
    identical = all(
        _cli.canonical_sha256(second[i]) == hashes[key]
        for i, key in enumerate(_HASH_KEYS))
    return first, hashes, identical


# --- run-matrix -------------------------------------------------------

def cmd_run_matrix(args) -> int:
    err = _check_run_id(args.run_id)
    if err:
        return _fail(f"run-matrix: {err}")
    if args.db is None and (args.workspace is not None or args.create_workspace):
        return _fail("run-matrix: --workspace / --create-workspace need --db")
    if args.db is not None and args.workspace is None:
        return _fail("run-matrix: --db needs --workspace (which workspace "
                     "should store this run?)")
    formats = ("json", "md") if args.format == "both" else (args.format,)
    fixtures_dir = _default_fixtures(args)
    if not fixtures_dir.is_dir():
        return _fail(f"run-matrix: fixtures directory not found: {fixtures_dir}")
    try:
        (matrix, comparison, witnesses, _rows), hashes, identical = \
            _run_matrix_twice(fixtures_dir)
    except (FileNotFoundError, ValueError, KeyError) as exc:
        return _fail(f"run-matrix: cannot load fixtures from {fixtures_dir}: {exc}")

    report = build_report(
        run_id=args.run_id, workspace_id=args.workspace,
        matrix=matrix, comparison=comparison, witnesses=witnesses,
        hashes=hashes,
        determinism={"runs": 2, "all_identical": identical,
                     "hashes": dict(hashes),
                     "note": ("matrix re-run twice from the same fixtures; "
                              "all three canonical hashes compared")},
        source="fixtures")
    verdict = report["verdict"]
    ok = verdict == "PASS" and identical

    rendered = {}
    if "json" in formats:
        rendered["json"] = render_json(report)
    if "md" in formats:
        rendered["md"] = render_markdown(report).encode("utf-8")

    if args.db is not None:
        # Store first (inside one repository session): the workspace
        # and duplicate-run checks fail fast here, before any export
        # file is written, so a rejected run leaves no stray files.
        try:
            with Repository(Path(args.db)) as repo:
                if args.create_workspace:
                    try:
                        repo.create_workspace(
                            args.workspace, args.workspace)
                    except WorkspaceExistsError as exc:
                        return _fail(f"run-matrix: {exc}")
                    seed_workspace_from_fixtures(
                        repo, args.workspace, fixtures_dir)
                elif repo.get_workspace(args.workspace) is None:
                    return _fail(
                        f"run-matrix: no workspace {args.workspace!r} in "
                        f"{args.db} (use --create-workspace to create and "
                        f"seed it)")
                if repo.get_run(args.run_id) is not None:
                    return _fail(
                        f"run-matrix: run {args.run_id!r} already exists "
                        f"in {args.db}; pick a different --run-id")
                written = _write_exports(args.out, args.run_id, rendered)
                repo.store_matrix_run(
                    args.workspace, args.run_id, run_kind="batch",
                    seed=_cli.SEED, matrix=matrix,
                    oracle_sha256=hashes["oracle_comparison_sha256"],
                    witnesses_sha256=hashes["migration_witnesses_sha256"],
                    witnesses=witnesses,
                    status="PASS" if verdict == "PASS" else "FAIL")
                names = report_filenames(args.run_id)
                for path, fmt, data in written:
                    repo.record_export(
                        args.workspace, f"{args.run_id}-matrix-report-{fmt}",
                        export_kind="matrix-report", format=fmt,
                        filename=names[fmt], data=data, run_id=args.run_id)
        except RepositoryError as exc:
            return _fail(f"run-matrix: repository error: {exc}")
        except OSError as exc:
            return _fail(f"run-matrix: cannot write export: {exc}")
        stored_note = (f"; stored run {args.run_id!r} in workspace "
                       f"{args.workspace!r} ({args.db})")
    else:
        try:
            written = _write_exports(args.out, args.run_id, rendered)
        except OSError as exc:
            return _fail(f"run-matrix: cannot write export: {exc}")
        stored_note = ""

    counts = matrix["counts"]
    # When the report itself went to stdout, the one-line summary
    # goes to stderr so the stdout byte stream stays parseable JSON.
    summary_stream = sys.stderr if args.out is None else sys.stdout
    print(f"run-matrix: {verdict} "
          f"(cases {len(matrix['cases'])}; "
          f"COMPATIBLE {counts.get('COMPATIBLE', 0)} / "
          f"MIGRATION_REQUIRED {counts.get('MIGRATION_REQUIRED', 0)} / "
          f"INCOMPATIBLE {counts.get('INCOMPATIBLE', 0)} / "
          f"UNVERIFIABLE {counts.get('UNVERIFIABLE', 0)}; "
          f"match {counts.get('match', 0)}/{len(matrix['cases'])}; "
          f"determinism 2 runs identical={identical}; "
          + (f"wrote {', '.join(str(p) for p, _, _ in written)}"
             if written else "no files written (--out not given)")
          + stored_note, file=summary_stream)
    return 0 if ok else 1


def _write_exports(out, run_id, rendered):
    """Write the rendered reports; return [(path, format, data)].

    When ``out`` is None the single rendered report goes to stdout
    (JSON preferred so the command stays pipeable) and the list is
    empty. Raises OSError on write failure.
    """
    if out is None:
        fmt = "json" if "json" in rendered else "md"
        sys.stdout.buffer.write(rendered[fmt])
        return []
    out_dir = Path(out)
    out_dir.mkdir(parents=True, exist_ok=True)
    names = report_filenames(run_id)
    written = []
    for fmt, data in rendered.items():
        path = out_dir / names[fmt]
        path.write_bytes(data)
        written.append((path, fmt, data))
    return written


# --- export-report ----------------------------------------------------

def cmd_export_report(args) -> int:
    err = _check_run_id(args.run_id)
    if err:
        return _fail(f"export-report: {err}")
    db_path = Path(args.db)
    if not db_path.is_file():
        return _fail(f"export-report: database file not found: {db_path}")
    formats = ("json", "md") if args.format == "both" else (args.format,)
    out_dir = Path(args.out)
    try:
        with Repository(db_path) as repo:
            run = repo.get_run(args.run_id)
            if run is None:
                return _fail(f"export-report: no run {args.run_id!r} "
                             f"in {db_path}")
            workspace_id = run["workspace_id"]
            cells = repo.get_matrix_cells(args.run_id)
            stored_witnesses = repo.get_witnesses(args.run_id)
    except RepositoryError as exc:
        return _fail(f"export-report: repository error: {exc}")
    matrix = {
        "seed": run["seed"],
        "contract_version": run["contract_version"],
        "cases": [{
            "case_id": c["case_id"],
            "checkpoint_id": c["checkpoint_id"],
            "mutation_class": c["mutation_class"],
            "expected_class": c["expected_class"],
            "actual_class": c["actual_class"],
            "match": c["match"],
            "old_path": c["old_path"],
            "new_path": c["new_path"],
            "old_path_hash": None,
            "new_path_hash": None,
            "state_loss_paths": c["state_loss_paths"],
            "wrong_node": c["wrong_node"],
            "witness_id": c["witness_id"],
            "blocking_reason": c["blocking_reason"],
            "first_fork": c["first_fork"],
        } for c in cells],
        "counts": dict(run["counts"]),
    }
    witnesses = {
        "seed": run["seed"],
        "contract_version": run["contract_version"],
        "witnesses": [w["payload"] for w in stored_witnesses],
    }
    hashes = {
        "compatibility_matrix_sha256": run["matrix_sha256"],
        "oracle_comparison_sha256": run["oracle_sha256"],
        "migration_witnesses_sha256": run["witnesses_sha256"],
    }
    report = build_report(
        run_id=args.run_id, workspace_id=workspace_id,
        matrix=matrix, comparison=None, witnesses=witnesses,
        hashes=hashes,
        determinism={"runs": 0, "all_identical": None,
                     "note": ("exported from a stored run; determinism "
                              "of the run itself was checked when it was "
                              "stored (see the run-matrix log), and "
                              "re-exporting this run yields identical "
                              "bytes")},
        source=f"repository:{args.run_id}")
    rendered = {}
    if "json" in formats:
        rendered["json"] = render_json(report)
    if "md" in formats:
        rendered["md"] = render_markdown(report).encode("utf-8")
    try:
        out_dir.mkdir(parents=True, exist_ok=True)
        names = report_filenames(args.run_id)
        written = []
        for fmt, data in rendered.items():
            path = out_dir / names[fmt]
            path.write_bytes(data)
            written.append((path, fmt, data))
    except OSError as exc:
        return _fail(f"export-report: cannot write export in {out_dir}: {exc}")
    try:
        with Repository(db_path) as repo:
            for path, fmt, data in written:
                repo.record_export(
                    workspace_id, f"{args.run_id}-matrix-report-{fmt}",
                    export_kind="matrix-report", format=fmt,
                    filename=report_filenames(args.run_id)[fmt],
                    data=data, run_id=args.run_id)
    except RepositoryError as exc:
        return _fail(f"export-report: could not record export index: {exc}")
    for path, fmt, data in written:
        print(f"export-report: wrote {path} "
              f"({len(data)} bytes, sha256 {sha256_hex(data)})")
    print(f"export-report: OK (run {args.run_id!r}, "
          f"{len(matrix['cases'])} cases, verdict {report['verdict']})")
    return 0


# --- list-runs --------------------------------------------------------

def cmd_list_runs(args) -> int:
    db_path = Path(args.db)
    if not db_path.is_file():
        return _fail(f"list-runs: database file not found: {db_path}")
    try:
        with Repository(db_path) as repo:
            if args.workspace is not None:
                if repo.get_workspace(args.workspace) is None:
                    return _fail(f"list-runs: no workspace "
                                 f"{args.workspace!r} in {db_path}")
                runs = repo.list_runs(args.workspace)
            else:
                runs = []
                for ws in repo.list_workspaces():
                    runs.extend(repo.list_runs(ws["workspace_id"]))
    except RepositoryError as exc:
        return _fail(f"list-runs: repository error: {exc}")
    runs.sort(key=lambda r: r["run_id"])
    if args.format == "json":
        print(pretty_text({"runs": runs}), end="")
    else:
        if not runs:
            print("list-runs: no runs stored")
        else:
            print(f"{'run_id':<24}{'kind':<10}{'seed':<32}"
                  f"{'status':<8}matrix_sha256")
            for run in runs:
                print(f"{run['run_id']:<24}{run['run_kind']:<10}"
                      f"{run['seed']:<32}{run['status']:<8}"
                      f"{run['matrix_sha256']}")
    return 0


# --- init-workspace ---------------------------------------------------

def cmd_init_workspace(args) -> int:
    fixtures_dir = _default_fixtures(args)
    if not fixtures_dir.is_dir():
        return _fail(f"init-workspace: fixtures directory not found: {fixtures_dir}")
    try:
        with Repository(Path(args.db)) as repo:
            try:
                repo.create_workspace(
                    args.workspace, args.name or args.workspace)
            except WorkspaceExistsError as exc:
                return _fail(f"init-workspace: {exc}")
            counts = seed_workspace_from_fixtures(
                repo, args.workspace, fixtures_dir)
    except RepositoryError as exc:
        return _fail(f"init-workspace: repository error: {exc}")
    print(f"init-workspace: OK (workspace {args.workspace!r} in {args.db}; "
          f"contract_versions {counts['contract_versions']}, "
          f"checkpoints {counts['checkpoints']}, "
          f"mutation_cases {counts['mutation_cases']}, "
          f"control_cases {counts['control_cases']})")
    return 0


# --- registration -----------------------------------------------------

def register_subcommands(subparsers) -> None:
    """Add the four T010 subcommands to the shared CLI parser."""
    p_run = subparsers.add_parser(
        "run-matrix",
        help="run the full 168-case matrix twice and export the "
             "JSON/Markdown batch report (optionally storing the run "
             "in a SQLite repository)")
    p_run.add_argument("--fixtures", default=None,
                       help="fixture directory (default: fixtures/s0)")
    p_run.add_argument("--run-id", default="batch-001",
                       help="id for this run (default: batch-001)")
    p_run.add_argument("--out", default=None,
                       help="export directory (default: report goes to stdout)")
    p_run.add_argument("--format", choices=("json", "md", "both"),
                       default="both",
                       help="report format(s) to write (default: both)")
    p_run.add_argument("--db", default=None,
                       help="SQLite repository file to store the run in")
    p_run.add_argument("--workspace", default=None,
                       help="workspace id inside --db (required with --db)")
    p_run.add_argument("--create-workspace", action="store_true",
                       help="create and seed --workspace in --db first")
    p_run.set_defaults(func=cmd_run_matrix)

    p_export = subparsers.add_parser(
        "export-report",
        help="re-export a stored run from a SQLite repository to "
             "JSON/Markdown (byte-identical on re-export)")
    p_export.add_argument("--db", required=True,
                          help="SQLite repository file")
    p_export.add_argument("--run-id", required=True,
                          help="stored run id to export")
    p_export.add_argument("--out", required=True,
                          help="export directory")
    p_export.add_argument("--format", choices=("json", "md", "both"),
                          default="both",
                          help="report format(s) to write (default: both)")
    p_export.set_defaults(func=cmd_export_report)

    p_list = subparsers.add_parser(
        "list-runs",
        help="list the runs stored in a SQLite repository")
    p_list.add_argument("--db", required=True,
                        help="SQLite repository file")
    p_list.add_argument("--workspace", default=None,
                        help="only runs of this workspace (default: all)")
    p_list.add_argument("--format", choices=("text", "json"),
                        default="text", help="output format (default: text)")
    p_list.set_defaults(func=cmd_list_runs)

    p_init = subparsers.add_parser(
        "init-workspace",
        help="create a workspace in a SQLite repository and seed it "
             "from the frozen fixtures")
    p_init.add_argument("--db", required=True,
                        help="SQLite repository file to create/use")
    p_init.add_argument("--workspace", required=True,
                        help="workspace id to create")
    p_init.add_argument("--name", default=None,
                        help="workspace display name (default: workspace id)")
    p_init.add_argument("--fixtures", default=None,
                        help="fixture directory (default: fixtures/s0)")
    p_init.set_defaults(func=cmd_init_workspace)
