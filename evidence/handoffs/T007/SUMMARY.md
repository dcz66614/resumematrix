# T007 交接 — 旧版/新版 Graph 与暂停路径可视化

## 目标

并排展示旧版和新版 Graph，显示 checkpoint 暂停位置、已完成节点、待执行路径及第一个分叉点（实施计划 §4 T007）。

## 实现内容

新建 UI 工程（仓库此前无 `ui/` 与 `package.json`），React 19 + Vite 6 + TypeScript + Vitest + Playwright：

- `ui/package.json` / `ui/package-lock.json` / `ui/vite.config.ts` / `ui/tsconfig.json` /
  `ui/index.html` / `ui/playwright.config.ts` / `ui/README.md` — 工程骨架；`npm run test`、
  `npm run build`、`npm run dev`（回环 127.0.0.1:5173）均可跑。
- `ui/src/data/backend.ts` — 后端 JSON 类型与加载器；分类、first_fork、blocking_reason、
  witness、old/new path 一律从矩阵 JSON 原样读取，UI 不推断分类。
- `ui/src/graph-compare/deriveGraph.ts` — 新图由旧图 + mutation `change` 机械推导
  （M01 改名、M02 删除/替换、M05 工具改名；M03/M04/M06/CONTROL 拓扑不变）；节点状态
  （completed/paused/pending/not-on-path/renamed/replacement/tool-renamed/removed/blocked）
  只由后端数据（completed_path、paused_node_id、old/new trace、推导变更）得出；
  `firstDivergenceIndex` 只用于定位，显示的分叉点以后端 `first_fork` 字段为准。
- `ui/src/graph-compare/GraphCompare.tsx` — 案例头（checkpoint、暂停位置、后端分类、
  first_fork、blocking reason、witness、state loss）+ 双图 + 旧/新 resume path 列表 + 待执行节点。
- `ui/src/components/graph/GraphView.tsx` / `layout.ts` — SVG 图：确定性分层布局
  （BFS 深度，旧/新两侧坐标一致）；节点带文字状态（短标签在图内，完整句子在图下文字列表
  与 aria-label 中），颜色永不作为唯一信息；节点可聚焦，方向键沿 resume path 移动，
  Enter/Space 选中；点击任一面板节点按 semantic_key 同步高亮另一面板。
- `ui/src/App.tsx` — 案例选择器（168 cases：144 mutation + 24 control）。
- `ui/public/data/` — 三份后端 JSON 的逐字节复制（SHA-256 见 `ui/README.md`）：
  COMPATIBILITY_MATRIX.json、CHECKPOINT_GOLDENS.json、MIGRATION_MUTATIONS.json。
  后端冻结文件未动（见回归复核）。
- `ui/tests/graph-compare/` — Vitest：推导逻辑 10 项、trace 对照 5 项、组件 5 项
  （含键盘 ArrowDown/Enter 与跨面板同步）。
- `ui/tests/e2e/graph-compare.spec.ts` — Playwright（生产构建 + headless Chromium）：
  三类截图 + 真实键盘操作记录。
- `.gitignore` — 追加 `node_modules/`、`ui/dist/`、`ui/test-results/`。

### 实施中发现并修正的真实数据细节（已写入测试，不改后端）

- 矩阵含 **168** cases（144 mutation + 24 control），分类 COMPATIBLE 72 / MIGRATION_REQUIRED 48 /
  INCOMPATIBLE 48（72 = 48 mutation + 24 control），match 168/168。
- `first_fork` 可以是暂停节点本身，即使它不在 old_path 中（例如 AFTER_NODE 暂停后
  old_path 从下一节点开始；删除暂停节点时 first_fork 就是该暂停节点）。

## 未完成项

无。T007 完成定义全部满足（见下）。T008（矩阵与案例证据 UI）不在本任务范围内。

## 实际测试命令和退出码（均为本人实际运行，日志见 TEST_LOGS/）

| 命令 | 结果 |
|---|---|
| `cd ui && npm run test -- --run graph-compare` | exit 0；3 文件，20/20 通过 |
| `cd ui && npm run build` | exit 0；`tsc -b && vite build`，dist 正常产出 |
| `cd ui && npx playwright test`（T007_EVIDENCE_DIR 指向交接 EVIDENCE） | exit 0；2/2 通过（headless Chromium，缓存 chromium-1254） |
| `cd repo && .venv/bin/python -m pytest -q` | exit 0；**220 passed**（与 T006 基数一致，只增不减——实为不变） |
| `cd repo && .venv/bin/python -m resumematrix.cli verify-s0` | exit 0；PASS（168/168；48/48；0；0；0/72；100 次一致） |
| 三哈希（RESUME_ORACLE_REPORT.json `hashes`） | compatibility `8ea8ccea…a2d75`、oracle `e53dfb7f…170c4`、witnesses `37243bcd…3fc91`，与 S0 一致 |

## 证据

- `EVIDENCE/01-compatible-m01.png`、`02-migration-required-m02.png`、
  `03-incompatible-m03.png` — 三类案例全页截图（生产构建，真实渲染，已目视确认）。
- `EVIDENCE/04-keyboard-selected-lookup.png` + `EVIDENCE/keyboard-operations.json` —
  真实键盘操作记录：focus prepare → ArrowDown 到 tool.lookup → Enter 选中 →
  新面板同 semantic_key 节点获 3px 黑色选中框，aria-label 含 “Selected.”。
- `EVIDENCE/trace-conformance.md` — 图节点与后端 trace 对照（168 cases 全量规则 + 三例抽样）。
