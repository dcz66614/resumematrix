# T005 交接 — 旧/新路径比较与兼容性分类

- 任务：P019 ResumeMatrix T005（实施计划 §4，S1）
- 基线：S0 PASS（HEAD 216ba24）；T004 已完成（HEAD c15b745，工作树干净）
- 工作目录：`~/workspace/p019-resumematrix/`
- 完成时间：2026-11-08 ~02:30 GMT（Sam 电脑约 08:20 GMT 关机前完成）

## 目标

比较 Oracle 旧版预期路径与 T004 新版实际路径，检查状态、节点
路由、待执行工具和终态；分类仅为 COMPATIBLE /
MIGRATION_REQUIRED / INCOMPATIBLE / UNVERIFIABLE，不把未知输入
判成兼容。

## 实现内容

### `src/resumematrix/compare/`（新增）

- `compare.py` — `compare_traces(reference, actual,
  protected_state_paths=None, witness=None)` 返回 JSON 可序列化
  的 `PathDiff` dict；另有 `values_equal`、`event_signature`、
  `semantic_signature`、`witness_key_map`。
- 比较维度（不是 JSON Schema Diff，满足冻结停止条件）：
  - 暂停/恢复起点：两侧 `node_path[0]` 按 `semantic_key` 比较；
    首个语义节点不同即 `wrong_recovery_node`；
  - 节点路由：完整 `node_path`（精确 id）+ 逐事件序列（精确与
    语义两套签名），`first_fork` 为首个语义分叉位置的实际节点 id；
  - 待执行/已派发工具：全部 `tool_intent` 的 `operation_id` 与参
    数按序比较，`tool_routing_errors` 计数；工具名本身永不构成
    差异（身份是 `operation_id`）；
  - 受保护状态：调用方传入的 `$.state.<key>` 必须在实际终态中
    存活且值相等；实际轨迹报 `ok` 却丢失即 `silent_state_loss`；
  - 终态：终态 key 全集 + 值比较（`terminal_state_changed` /
    `only_reference` / `only_actual`）。
- 身份规则：节点身份 `semantic_key`，工具身份 `operation_id`；
  状态/参数键改名只有在显式见证映射（`map_state_key` /
  `map_tool_parameter`，`to_path` 为新名、`from_path` 为旧名）
  下才算语义相同；未映射的改名是真实差异。
- Fail-closed：畸形输入、缺字段、未知 status、任一轨迹
  `unverifiable` 或参考轨迹非 `ok` 一律得 `unverifiable=True`
  且 `semantic_equal=False`。
- 独立性：仅标准库，不 import `oracle/`、生产引擎、S0 引擎或
  CLI；只消费轨迹 dict。

### `src/resumematrix/classifier/`（新增）

- `classifier.py` — `classify_case(diff, witness=None,
  witnessed_diff=None)`、`classify_traces(...)`、
  `confusion_matrix(pairs)`、`summarise_results(rows)`。
- 规则（按序）：
  1. diff 缺失/畸形/`unverifiable`/参考轨迹非 `ok` →
     UNVERIFIABLE；
  2. 原始运行 blocked：无见证 → INCOMPATIBLE；有见证但未提供
     见证后 diff → UNVERIFIABLE（未验证的迁移主张永不信任）；
     见证后运行语义相等且无保护丢失/错误节点/路由错误 →
     MIGRATION_REQUIRED；否则 INCOMPATIBLE；
  3. 原始运行 `ok` 但静默保护丢失、错误恢复节点或工具路由错误
     → INCOMPATIBLE；
  4. 原始运行 `ok` 且精确相等 → COMPATIBLE（即使有见证：变更
     未触及恢复路径）；
  5. 原始运行 `ok`、精确有差但语义相等：有见证 →
     MIGRATION_REQUIRED；无见证且仅为名义改名（身份由
     `semantic_key` / `operation_id` 保持）→ COMPATIBLE；
  6. 其余 → INCOMPATIBLE。
- `confusion_matrix`：4×4 矩阵（行期望、列实际）、match /
  mismatch、false-block 计数；未知标签计入 `UNKNOWN`，永不并入
  兼容计数。
- `summarise_results`：标签一致、静默丢失、错误恢复节点（仅
  计非 blocked 分类，S0 定义）、工具误路由（仅计 `ok` 轨迹；
  blocked 轨迹无 tool intent，其原始路由错误计数不是误路由）、
  false-block、混淆矩阵。

### `tests/compare/`、`tests/classifier/`（新增）

- `conftest.py`（两目录各一份，内容相同，避免跨目录导入）：
  仅测试辅助，从冻结 S0 fixture 加载数据、用 Oracle + T004
  引擎生成轨迹、用 `cli.apply_witness` 在临时副本上应用见证
  后重跑；被测模块本身不 import 这些。
- `tests/compare/test_compare.py`：`values_equal` 严格 bool、
  见证映射方向、精确/语义相等、节点改名、错误恢复节点与
  first_fork、AFTER 暂停起点、工具改名/换 operation_id/参数
  改名（有/无见证）、保护丢失（静默/改值/未保护漂移/见证后
  无丢失）、终态变化、blocked/unverifiable/畸形输入、checkpoint
  id 不一致、6 个真实金标签 spot-check。
- `tests/classifier/test_classifier.py`：六条分类规则逐条、
  `classify_traces` 三元组、混淆矩阵（对角/false-block/未知
  标签）、`summarise_results` 聚合、6 个真实金标签 spot-check。
- `tests/compare/test_matrix.py`：全 168 案例矩阵——Oracle +
  T004 引擎 + T005 比较/分类，blocked 且有见证的案例做见证后
  重跑；断言标签 168/168、混淆矩阵对角、静默丢失 0、错误节点
  0、工具误路由 0、false-block 0、每类 8/8/8、控制 24 全兼容、
  原始 blocked 86 例（48 INCOMPATIBLE + 38 MIGRATION_REQUIRED）、
  两次运行逐行一致、逐案例 diff 齐全且 JSON 可序列化。

### 证据

- `evidence/handoffs/T005/EVIDENCE/COMPATIBILITY_MATRIX_T005.json`
  — 168 行逐案例记录（期望/实际分类、原始状态、新旧路径、
  first_fork、精确/语义相等、保护丢失、静默丢失、错误节点、
  工具路由错误、双方 tool intent、差异文本、见证后语义相等）
  + 汇总。
- `evidence/handoffs/T005/EVIDENCE/CONFUSION_SUMMARY.json` —
  混淆矩阵与计数汇总。

## 实际测试命令和退出码（全部由我本人实际运行）

| 命令 | 结果 |
|---|---|
| `.venv/bin/python -m pytest -q tests/compare tests/classifier` | 74 passed，退出码 0（日志 `TEST_LOGS/01-pytest-compare-classifier.log`） |
| `.venv/bin/python -m pytest -q`（全量） | 188 passed（T004 基线 114 + 新增 74），退出码 0（日志 `02-pytest-all.log`） |
| `.venv/bin/python -m resumematrix.cli verify-s0` | PASS（168/168；48/48；0；0；0/72；100 次一致），退出码 0（日志 `03-verify-s0.log`） |
| 重新计算三哈希（`cli.run_matrix` + `canonical_sha256`） | 见下，退出码 0（日志 `05-canonical-hashes.log`） |

三哈希与 S0 冻结值完全一致：

- compatibility `8ea8cceaa257bccf81d62c598c7a0a336a2646d8ef8c433d12b95c13970a2d75`
- oracle_comparison `e53dfb7f8eb8dfb778c9203aa06f4f109d0874869f5741b8476076fbe4c170c4`
- migration_witnesses `37243bcd7abe60c21068b96f55b8d6fd8c45744545ff2e8811c8e3a3c953fc91`

全矩阵验收数字（T005 比较/分类，独立于 S0 的 `cli` 内联逻辑重算）：

- 标签一致 168/168，mismatch 0；实际计数 COMPATIBLE 72 /
  MIGRATION_REQUIRED 48 / INCOMPATIBLE 48 / UNVERIFIABLE 0；
- 混淆矩阵对角：72 / 48 / 48 / 0，非对角全 0；
- 静默状态丢失 0；错误恢复节点 0；工具误路由（ok 轨迹）0；
  false-block 0/72；
- 每类 8/8/8（M01–M06 各 24 例），控制 24 例全 COMPATIBLE；
- 原始运行 blocked 86 例：48 例 INCOMPATIBLE + 38 例
  MIGRATION_REQUIRED（另 10 例 MIGRATION_REQUIRED 原始运行为
  ok：8 例 M05 工具改名 + 2 例 M06 参数改名，仅精确事件序列
  不同）。

## 未完成项

无。T005 任务卡的全部输出与完成定义均已满足。T006（最小迁移
见证生成器）不在本任务范围内；本任务的见证应用与重跑只在测试
辅助与证据生成中使用冻结 `cli.apply_witness`，未实现新的见证
生成逻辑。

## 禁止修改核查

- `git status` 只新增 `src/resumematrix/compare/`、
  `src/resumematrix/classifier/`、`tests/compare/`、
  `tests/classifier/`、`evidence/handoffs/T005/`；`oracle/`、
  `contracts/`、`fixtures/`、`ui/`、`artifacts/`、
  `src/resume_engine_s0/`、`src/resumematrix/engine/`、`src/resumematrix/cli.py`
  零改动（`git diff --stat HEAD` 对冻结路径为空）。
- 未改 Golden 标签、未改 S0 已冻结文件、未改 T004 引擎公开行为
  （引擎问题为零发现，无需报告修改）。
