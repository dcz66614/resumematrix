# `resumematrix.report` — batch report building (T010)

Pure functions of their inputs: the same stored run or the same
fixture directory always renders byte-identical JSON and Markdown.
No timestamps, no UUIDs, no machine paths, no wall clock.

| Function | Purpose |
|---|---|
| `build_report(...)` | Assemble the full report dict from a matrix, an optional oracle comparison, witnesses, hashes and determinism info. |
| `batch_gates(matrix)` | The four non-repeat S0 gates (incompatible detection, silent state loss, wrong recovery node, false-block rate) with the same numerators / denominators / thresholds as `resumematrix.cli.compute_metrics`. The repeat-hash gate is not part of a single batch run; determinism is reported separately. |
| `render_json(report)` | Canonical pretty JSON bytes (indent=2, sorted keys, UTF-8, trailing newline). |
| `render_markdown(report)` | Markdown built only from the report dict, so the two formats can never disagree about counts, gates or hashes. |
| `report_filenames(run_id)` | Deterministic export filenames (`report-<run_id>.json` / `.md`). |

Every report carries the `USER_VALUE_NOT_MEASURED` note: passing
the technical gates is not product acceptance and not a user-value
claim.

Repository exports (`export-report`) have `oracle_comparison: null`
with an explanatory note: the T009 repository stores matrix cells
and validated witnesses only, not the oracle comparison's terminal
states. Re-run `run-matrix` from the frozen fixtures for the full
oracle comparison.
