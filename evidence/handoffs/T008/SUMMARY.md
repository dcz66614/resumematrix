# T008 交接 — 兼容性矩阵与案例证据 UI

## 目标

展示 24 × 6 矩阵、24 个控制案例、分类统计、状态差异、工具参数差异和迁移见证（实施计划 §4 T008）。另修复 T007 遗留缺陷：`ui/tests/e2e/graph-compare.spec.ts` 在 ESM 下裸跑 `npx playwright test` 报 `__dirname is not defined`。

## 实现内容

- `ui/src/compatibility-matrix/matrixModel.ts` — 纯函数矩阵模型：24 行 × 6 列构建、按类计数、按变更类计数、分类/变更类/检查点子串/仅失配四维筛选、行排序（检查点 A→Z / Z→A / 最严重优先）。不推断分类，只读后端 `actual_class`。
- `ui/src/compatibility-matrix/CompatibilityMatrix.tsx` — 矩阵视图：总计数（168 案例：144 变更 + 24 控制；COMPATIBLE 72 / MIGRATION_REQUIRED 48 / INCOMPATIBLE 48 / UNVERIFIABLE 0；backend match 168/168）、每变更类计数表、筛选/排序控件、24 × 6 单元格表（每个格是按钮，文字为 C/MR/I/U + 完整类名在 aria-label/title 中，颜色永不作为唯一信息）、24 个控制案例列表（每个可打开证据）、点击单元格打开证据面板。
- `ui/src/case-evidence/CaseEvidence.tsx` — 案例证据面板：后端分类（实际 vs 预期、match）、旧/新恢复路径与路径哈希、状态差异（`state_loss_paths` 原文 + M03 旧/新状态键与 mapping_provided + M04 字段/旧/新类型/值/是否满足 + 检查点 state 原文）、待执行工具调用与工具参数差异（pending_action 原文 + M05 旧/新工具名与 operation_id 及是否变化 + M06 删除/新增/改名参数与 mapping_provided）、迁移见证（witness_id、操作、from/to 路径、前置条件、预期语义效果、临时副本重跑验证、最小性、与 fixture 见证是否一致）、完整 change 记录原文；附“Open in graph compare”（切回图对照视图并定位同一案例）与“Close evidence”。
- `ui/src/data/backend.ts` — 新增 `WitnessEntry` 类型与 `findWitness`；`loadBackendData` 增加加载 `WITNESS_MATRIX.json`；`BackendData` 增加 `witnessCases`。
- `ui/public/data/WITNESS_MATRIX.json` — `artifacts/witness/WITNESS_MATRIX.json` 的逐字节复制（SHA-256 a4eb5e082178e60ba016d80dcd13221449b35c224df1f21d2ca615575c63e74a，与后端一致）。
- `ui/src/App.tsx` — 顶部视图切换（Graph compare / Compatibility matrix，默认仍为 Graph compare，T007 e2e 不受影响）；矩阵视图的“Open in graph compare”切回图视图并定位案例。
- `ui/tests/matrix/` — Vitest 35 项：`matrixModel.test.ts`（10 项：24×6、计数 72/48/48/0、每类 8/8/8、控制 24 全 COMPATIBLE、四种筛选、排序）、`matrix-conformance.test.ts`（6 项：UI 计数 = 矩阵 `counts` 字段、48 个 witness_id 与见证条目一一对应且全部 validated + minimal + 与 fixture 一致、见证总量 168/label_match 168/生成 48、控制案例与冻结 fixture 一致、状态丢失恰为 8 例且全为 M03 INCOMPATIBLE）、`CompatibilityMatrix.test.tsx`（10 项）、`CaseEvidence.test.tsx`（9 项：M03/M04/M05/M06/控制/未知案例/按钮回调）。
- `ui/tests/e2e/matrix.spec.ts` — Playwright：矩阵渲染与计数对照（与后端数字逐项核对）、筛选（取消 COMPATIBLE 后 96 格）与排序（Z→A 首行 CP-G04-P06）截图、逐案例打开 5 个矩阵格（每类各一：M01 COMPATIBLE、M02 MIGRATION_REQUIRED、M03 INCOMPATIBLE、M05 INCOMPATIBLE、M06 INCOMPATIBLE）+ 1 个控制案例，逐项断言证据文本并截图，证据链接回图对照视图；产出 `counts-check.json` 与 `open-cases.json`。
- `ui/README.md` — 增加 T008 说明与 WITNESS_MATRIX.json SHA；`.gitignore` 增加 `ui/tests/e2e/screenshots/` 与 `screenshots-matrix/`（e2e 默认本地输出目录，不进仓库；交接证据在 `evidence/handoffs/T008/EVIDENCE/`）。

### T007 遗留缺陷修复（本任务内修掉并验证）

- 根因：`ui/tests/e2e/graph-compare.spec.ts` 用了 `__dirname`，而 `ui/package.json` 为 `"type": "module"`，ESM 下 `__dirname` 不存在；只有设了 `T007_EVIDENCE_DIR` 环境变量时才跑得通（短路求值使 `path.resolve(__dirname, …)` 不执行）。
- 修复：改为 `path.dirname(fileURLToPath(import.meta.url))` 推导目录；`ui/tests/e2e/matrix.spec.ts` 同样写法。
- 验证：不设任何环境变量时 `npx playwright test` 正常跑通全部 4 个 e2e（T007 的 2 个 + T008 的 2 个），exit 0（日志 `TEST_LOGS/playwright-no-env.log`）。另用 `T007_EVIDENCE_DIR` / `T008_EVIDENCE_DIR` 指向交接 EVIDENCE 目录重跑一次，同样 4/4 通过，截图与记录已落盘。

### 实施中发现并修正的真实数据细节（已写入测试，不改后端）

- INCOMPATIBLE 共 48 例，分布为每行 2 格（每变更类 8 例 × 6 类 / 24 行）；初版单测误写为每行 1 格，已按后端真实数据修正测试预期（实现无误）。
- 状态丢失只出现在 8 例，全为 M03 INCOMPATIBLE；其余变更类无 `state_loss_paths`。
- 见证 48 个，与矩阵 `witness_id` 一一对应，全部 validated + minimal + 与 fixture 见证一致。
- T007 的两个测试文件构造 `BackendData` 时缺新字段 `witnessCases`，导致 `npm run build`（tsc）失败；已补上 witness JSON 导入（测试文件改动，后端未动）。

## 未完成项

无。T008 完成定义全部满足（见下）。T009（SQLite 与工作区）不在本任务范围内。

## 实际测试命令和退出码（均为本人实际运行，日志见 TEST_LOGS/）

| 命令 | 结果 |
|---|---|
| `cd ui && npm run test -- --run matrix` | exit 0；4 文件，35/35 通过 |
| `cd ui && npm run test -- --run graph-compare` | exit 0；3 文件，20/20 通过（T007 回归） |
| `cd ui && npm run build` | exit 0；`tsc -b && vite build`，dist 正常产出 |
| `cd ui && npx playwright test`（不设任何环境变量） | exit 0；4/4 通过（T007 2 个 + T008 2 个，headless Chromium） |
| `cd ui && T007_EVIDENCE_DIR=…/T008/EVIDENCE T008_EVIDENCE_DIR=…/T008/EVIDENCE npx playwright test` | exit 0；4/4 通过；截图与记录见 EVIDENCE/ |
| `cd repo && .venv/bin/python -m pytest -q` | exit 0；**220 passed**（与 T007 基数一致，只增不减——实为不变） |
| `cd repo && .venv/bin/python -m resumematrix.cli verify-s0` | exit 0；PASS（168/168；48/48；0；0；0/72；100 次一致） |
| 三哈希（RESUME_ORACLE_REPORT.json `hashes`） | compatibility `8ea8ccea…a2d75`、oracle `e53dfb7f…170c4`、witnesses `37243bcd…3fc91`，与 S0 一致 |

## 证据

- `EVIDENCE/01-matrix-full.png` — 完整矩阵截图（24 × 6 + 计数 + 控制列表）。
- `EVIDENCE/02-filtered-no-compatible.png` — 取消 COMPATIBLE 筛选后截图（96 格）。
- `EVIDENCE/03-evidence-CASE-CP-G01-P01-M01.png` / `M02` / `M03` / `M06` / `CASE-CP-G01-P02-M05.png` — 逐案例证据截图（COMPATIBLE、MIGRATION_REQUIRED、INCOMPATIBLE × 3，覆盖 M01/M02/M03/M05/M06 工具参数与状态差异）。
- `EVIDENCE/04-evidence-control.png` — 控制案例 CTRL-CP-G01-P01 证据截图。
- `EVIDENCE/counts-check.json` — 矩阵摘要文本与后端数字对照（72/48/48/0/168，match: true）。
- `EVIDENCE/open-cases.json` — 逐案例打开记录（6 个案例：5 矩阵格 + 1 控制，含每个案例断言通过的证据文本）。
- `EVIDENCE/01-compatible-m01.png`、`02-migration-required-m02.png`、`03-incompatible-m03.png`、`04-keyboard-selected-lookup.png`、`keyboard-operations.json` — T007 e2e 在修复后重跑的产物（证明 `__dirname` 修复后 T007 截图路径仍正常）。
- `TEST_LOGS/` — vitest-matrix、vitest-graph-compare、build、playwright-no-env、playwright-with-evidence-dir、pytest、verify-s0 的真实日志。
