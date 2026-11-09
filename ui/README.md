# ResumeMatrix UI — T007 Graph Compare + T008 Compatibility Matrix

Side-by-side old/new graph visualisation for one checkpoint case, plus the
24 × 6 compatibility matrix with per-case evidence.

## Run

```bash
npm install   # or npm ci once package-lock.json exists
npm run test -- --run graph-compare
npm run test -- --run matrix
npm run build
npx playwright test   # e2e against the production build (no env vars needed)
npm run dev   # http://127.0.0.1:5173 (loopback only)
```

## What it shows (T008)

- 24 checkpoints × 6 mutation classes matrix; every cell is a button that
  opens the full case evidence (old vs new resume path, state differences,
  pending tool call and tool parameter differences, migration witness).
- Classification counts (COMPATIBLE 72 / MIGRATION_REQUIRED 48 /
  INCOMPATIBLE 48 / UNVERIFIABLE 0 over 168 cases) and per-mutation-class
  counts, all read verbatim from the backend matrix.
- The 24 unmodified control cases (all COMPATIBLE), each openable.
- Filters: by classification, by mutation class, by checkpoint substring,
  only backend mismatches; row sort: checkpoint A→Z / Z→A / most severe
  first. Every cell shows the classification as text (C/MR/I/U plus the full
  name in its label); colour is never the only signal.

## What it shows

- Old-version graph (v1.0.0) and new-version graph (v1.1.0) side by side,
  laid out deterministically (BFS depth from the entry node) so both panels
  stay aligned.
- Checkpoint pause position (`paused_at` + `paused_node_id`), completed
  nodes, pending resume path, and the first divergence point.
- Every node carries a **text** status (`Completed before pause`, `Paused
  here`, `Pending — on resume path`, `Renamed in new version`, …). Colour is
  never the only signal; a text node list repeats the same information below
  each diagram.
- Clicking a node in either panel highlights the same semantic key in the
  other panel (synchronised positioning/selection). Nodes are keyboard
  focusable: Arrow keys move along the resume path, Enter/Space selects.

## Data provenance — the UI infers nothing

Classification, first fork, blocking reason, witness id and both resume
paths are read verbatim from `artifacts/s0/COMPATIBILITY_MATRIX.json`.
`ui/public/data/` holds byte-identical copies (SHA-256 verified at copy
time) of:

- `COMPATIBILITY_MATRIX.json` — 75723fe6b0350c73d75304d8ee16cc1f4328339041a66e89a18632c08969e7f9
- `CHECKPOINT_GOLDENS.json` — 6b066c7029005696444a96d9f55fec1a2ac2bb428f62bb562ffe0fc63e7ece0e
- `MIGRATION_MUTATIONS.json` — eec8f73c59f8f6beb082a477add03bd06acda80da34f029d02de361f54515170
- `WITNESS_MATRIX.json` — a4eb5e082178e60ba016d80dcd13221449b35c224df1f21d2ca615575c63e74a

The backend stores no separate "new graph" file: the new graph is the old
graph with the single recorded mutation applied mechanically (M01 rename,
M02 delete/replace, M05 tool relabel; M03/M04/M06 leave topology unchanged).
See `src/graph-compare/deriveGraph.ts`. The frozen backend files are never
modified; the UI only consumes JSON.

USER_VALUE_NOT_MEASURED.
