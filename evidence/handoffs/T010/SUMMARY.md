# T010 交接 — CLI 批处理与 JSON/Markdown 报告导出

## 目标

提供无 UI 的批量运行命令，导出矩阵、Oracle 对照、迁移见证和
哈希（实施计划 §4 T010）。输入：T005/T006 结果、T009
Repository。输出：`src/resumematrix/cli/`、`src/resumematrix/report/`、
`tests/cli/`（另附 `tests/report/`，使计划验收命令
`pytest -q tests/cli tests/report` 可直接运行）。

## 实现内容

- `src/resumematrix/cli/__init__.py` — 原 `src/resumematrix/cli.py`
  原样移入包内（`git mv`，零逻辑改动），保留全部公开名字
  （`run_matrix_data`、`canonical_sha256`、`compute_metrics`、
  `build_new_contracts`、`apply_witness`、`cmd_validate_fixtures`、
  `main` 等），`tests/s0`、`tests/engine`、`tests/compare`、
  `tests/classifier`、`tests/witness` 的
  `from resumematrix import cli as cli_mod` 导入不受影响。
  `main()` 仅追加注册 T010 子命令；三个旧命令
  （validate-fixtures / verify-s0 / repeat-s0）行为不变。
  - 修复一处真实回归（见下“实施中发现并修正的真实问题”）：
    包内 `__file__` 深了一层，`_default_dirs()` 与 oracle
    import 回退的 `parents[2]` 改为 `parents[3]`，否则
    verify-s0/repeat-s0 会去 `src/fixtures/s0` 找 fixture。
- `src/resumematrix/cli/__main__.py` — `python -m resumematrix.cli`
  入口，转发到 `main()`。
- `src/resumematrix/cli/batch.py` — 四个新命令（全部离线、确定性；
  退出码 0 成功、1 失败、2 用法错误）：
  - `run-matrix`：从冻结 fixture 跑两次完整 168 案例矩阵（第二次
    是确定性复核，比对三 canonical 哈希），算四项批处理门
    （与 `compute_metrics` 相同的分子/分母/阈值，不含 100 次
    repeat 门），生成 JSON + Markdown 报告；`--out` 写文件，
    省略则报告走 stdout（JSON）、一行摘要走 stderr，保证
    stdout 字节流可直接管道解析；`--db/--workspace` 时入库
    （`store_matrix_run`，run_kind=batch），`--create-workspace`
    时先建工作区并播种；入库前先查工作区与重复 run_id，拒绝时
    不留散落文件；导出记入 T009 导出索引。
  - `export-report`：从 T009 库重导出已存运行（JSON/Markdown），
    同一运行重导出逐字节一致；重导出时先校验数据库文件存在，
    不因打错路径而新建空库。
  - `list-runs`：列出库中运行（text/json；按 run_id 排序）。
  - `init-workspace`：建工作区并从冻结 fixture 播种（复用 T009
    `seed_workspace_from_fixtures`）。
  - `run_id` 强制 `^[A-Za-z0-9][A-Za-z0-9_-]{0,127}$`（它同时用作
    导出文件名，杜绝路径穿越）。
- `src/resumematrix/report/report.py` + `__init__.py` — 纯函数报告
  构建/渲染：`build_report`、`batch_gates`、`render_json`（规范
  pretty JSON：indent=2、sort_keys、UTF-8、尾换行）、
  `render_markdown`（只用 report dict 构建，与 JSON 不可能在计数、
  门、哈希上不一致）、`report_filenames`。报告含 168 案例、逐类
  统计、四门、三哈希、48 见证、确定性记录；每份报告都注明
  `USER_VALUE_NOT_MEASURED`。
- `src/resumematrix/cli/README.md`、`src/resumematrix/report/README.md` —
  模块说明与用法。
- `tests/cli/test_batch_cli.py` — 20 项：run-matrix 导出与计数/
  哈希、两次导出逐字节一致、stdout 模式、单格式、失败路径
  （坏 fixture、非法 run_id、缺 workspace、缺库、未知运行、
  未知工作区、重复工作区/重复运行）、init→run→list→export
  全流程往返、导出索引核查、旧命令回归（validate-fixtures、
  旧名字可导入、7 命令帮助、`_default_dirs` 防回归）。
- `tests/report/test_report_export.py` — 7 项：报告内容与门、
  JSON 规范性与确定性、Markdown 内容（168 行、48 见证）、
  无 oracle 对照时的诚实标注、篡改矩阵后门 FAIL（误阻断 4/72
  超 5%、静默丢失 1 项）。

## 未完成项

无。T010 完成定义全部满足（见下）。T011（全量回归与 100 次
确定性验证）不在本任务范围内；本任务的确定性复核是单次批处理
内跑两次矩阵（不是 100 次），100 次复核仍由 `verify-s0` /
`repeat-s0` 负责。

## 完成定义核对

- 同一输入重复导出内容一致：是。证据
  `EVIDENCE/03-export-sha256.txt`：两次独立导出（run-id
  evidence-001）JSON 与 MD 的 SHA-256 各自完全相同；
  `export-report` 同一运行两次重导出 SHA 也相同（见
  `EVIDENCE/04-repo-roundtrip.log`）。
- 失败返回非零退出码：是。6 条失败路径实测均为 exit 1（见
  `EVIDENCE/05-failure-paths.log`：坏 fixture、未知运行、重复
  run_id、缺库、非法 run_id、`--db` 缺 `--workspace`）；另有
  argparse 用法错误 exit 2（标准行为）。
- 报告注明 `USER_VALUE_NOT_MEASURED`：是。JSON `notes` 与
  Markdown `## Notes` 各 1 处（`grep -c` 见
  `EVIDENCE/03-export-sha256.txt`）。

## 实际测试命令和退出码（均为本人实际运行，日志见 TEST_LOGS/ 与 EVIDENCE/）

| 命令 | 结果 |
|---|---|
| `.venv/bin/python -m pytest -q tests/cli tests/report` | exit 0；**28 passed**（tests/cli 21 项 + tests/report 7 项） |
| `.venv/bin/python -m pytest -q`（全量） | exit 0；**284 passed**（T009 基数 256 + 新增 28，只增不减） |
| `.venv/bin/python -m resumematrix.cli verify-s0` | exit 0；PASS（168/168；48/48；0；0；0/72；100 次一致） |
| `cd ui && npm run test` | exit 0；7 文件，**55 passed**（UI 未动，防回归） |
| `cd ui && npm run build` | exit 0；`tsc -b && vite build` |
| `.venv/bin/python -m resumematrix.cli run-matrix --out <dir> --run-id evidence-001`（两次） | exit 0；PASS（168 案例；72/48/48/0；match 168/168；2 次一致），两次导出逐字节一致 |
| repo 往返（init → run-matrix --db → list-runs → export-report ×2） | exit 0；重导出 SHA 一致，导出索引 2 行 |

三哈希（与 S0 一致，未变）：compatibility `8ea8ccea…a2d75`、oracle
`e53dfb7f…170c4`、witnesses `37243bcd…3fc91`。`list-runs` 输出的
matrix_sha256 与之一致（见 `EVIDENCE/04-repo-roundtrip.log`）。

## 实施中发现并修正的真实问题（均已写入测试）

1. **包移动导致默认路径错位（真回归，已修复）**：`cli.py` 移入
   `cli/__init__.py` 后 `Path(__file__).parents[2]` 从仓库根变成
   `src/`，`verify-s0`/`repeat-s0` 全量运行时报
   `FileNotFoundError: .../src/fixtures/s0/CHECKPOINT_GOLDENS.json`
   （首轮全量 2 failed）。两处 `parents[2]` 改为 `parents[3]`
   （`_default_dirs` 与 oracle import 回退），并加
   `test_default_dirs_point_at_repo_root` 防回归。修复后全量
   284 passed。
2. **重复 run_id 曾抛未捕获 traceback**：`store_matrix_run` 的
   `sqlite3.IntegrityError` 未被接住（exit 1 但堆栈外泄）。
   改为入库前 `get_run` 预查，报错干净、无堆栈、且不写散落文件
   （测试 `test_duplicate_run_id_fails_cleanly_without_files` 覆盖）。
3. **stdout 模式的摘要会污染 JSON 流**：`run-matrix` 省略 `--out`
   时报告走 stdout，但摘要行也走 stdout，管道解析会失败。改为
   摘要走 stderr，stdout 保持纯净 JSON（测试覆盖）。
4. **Markdown 案例行计数测试误数**：见证表第二列同样含 case id，
   计数需限定在 `## Cases` 节内（测试 bug，非实现问题）。

## 禁止修改核对

- Golden fixtures、Oracle 算法、UI 组件：未动（`git status`
  仅见 T010 新增/移动文件；`artifacts/s0` 经 verify-s0 重写后
  无 diff，内容确定性一致）。
- T004–T009 模块公开行为：未改。CLI 仅通过既有 S0 助手
  （`run_matrix_data` 等）读 fixture、通过 T009 `Repository`
  入库；`report` 模块不 import 任何引擎/比较/分类/见证模块。
