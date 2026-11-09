# T013 审查包 01 — 契约 / Fixture / Oracle / 引擎 / 比较 / 分类 / 见证

审查对象提交：`76f5699`。审查员独立会话，未参与构建。本包只记录审查员自己读代码、跑命令、做探针的结果。

## 1. 覆盖文件与逐项结论

### 1.1 契约（contracts/）

- `contracts/GRAPH_CONTRACT.md`、`contracts/GRAPH_SCHEMA.json`、`contracts/STATE_SCHEMA.json`、`contracts/TOOL_CONTRACT.json`、`contracts/CHECKPOINT_SCHEMA.json`、`contracts/COMPATIBILITY_ENUMS.json`、`contracts/CANONICAL_HASH.md`：已读。§4 四模板与冻结 fixture 一致，唯 G03 存在已记录的偏差：契约简写链为 `start → approval.review → task.finalize → terminal`，冻结 G03 实际另含 `prepare` + `tool.lookup` 节点（`fixtures/s0/README.md:67-73` 已诚实记录，S0 报告诚实说明第 4 条亦然）。分类枚举恰为四类；`CANONICAL_HASH.md` §5 的三哈希目标中，后两者以内嵌对象存于 `RESUME_ORACLE_REPORT.json`，未单独落盘（遗留项，见 P2-04）。
- `environment/ENVIRONMENT_BASELINE.md`：已读；Python 3.12.3、Node v24.22.1（规格写 22 LTS，已如实记录差异）、pytest 9.2.0、seed `P019-RESUMEMATRIX-S0-2026-01`。

### 1.2 Fixture 标签（fixtures/s0/）

- `fixtures/s0/CHECKPOINT_GOLDENS.json`（24 checkpoint）、`fixtures/s0/MIGRATION_MUTATIONS.json`（144 变更 + 24 控制）、`fixtures/s0/EXPECTED_LABELS.json`（168 标签）、`fixtures/s0/FIXTURE_MANIFEST.json`、`fixtures/s0/README.md`：已读 + 跑 `validate-fixtures`（退出码 0，24/144/24、每类 8/8/8、manifest 哈希一致）。
- 标签分布经审查员独立重算：六类各 8/8/8，控制 24 全 COMPATIBLE；168 标签与 168 案例一一对应；48 个 INCOMPATIBLE 均有 `blocking_reason`；48 个 MIGRATION_REQUIRED 均有匹配的 `migration_witness_id`。
- `tests/fixtures/generate_fixtures.py:428` 的 `expected_old_path` 是第三个独立实现（与 Oracle、T004 引擎并列），审查员用它作第三腿对照（探针 Q1）：Oracle 路径与冻结 `expected_old_path` 168/168 一致。
- G02 false 分支无 golden 覆盖：审查员重算确认 24 个 checkpoint 的 `approved` 取值仅为 `True` 或缺失（`None`），无 `False`（探针 P-B）。见 P2-03。

### 1.3 Oracle 独立性（oracle/reference_oracle/oracle.py，全 271 行已读）

- import 检查：只 import `copy`（标准库）；全文无 `import resumematrix`、`from src`、`resume_engine_s0`；不读生产引擎输出、不读 `EXPECTED_LABELS.json`。结论：**Oracle 未复用生产代码或生产输出**。
- 语义：按暂停位置决定恢复起点（AFTER_* 走后继，否则走暂停节点本身）；条件分支只读 checkpoint 已有 `approved`；工具参数取自 `lookup_key`（回退 `lookup_result.item`）或 pending 记录；工具写值取 mock contract 的 `mock_result.payload`。与 T004 引擎逐行对照：恢复起点、分支、参数派生、写值默认值（`approved=True`、`lookup_key` 由 checkpoint id 派生、`request_id`/`retries`/`score`/`run_note` 固定默认）规则一致——这是**规则级复述**（两份独立实现写了同一冻结规则），不是代码复用；分歧会被 Q1 第三腿（生成器 `expected_old_path`）与 Q2 差分 fuzz 捕获，二者均为 0 分歧。
- 事件顺序：`tool_intent` 先于该工具的 `state_write`，与项目书 §8.1 字面（`state_write → tool_intent`）不同；Oracle、S0 引擎、T004 引擎三方一致，比较不受影响（见 P2-05）。
- 步数上限 `MAX_STEPS = 64`，超限返回 `unverifiable`（fail-closed）。

### 1.4 S0 最小引擎（src/resume_engine_s0/engine.py，全 439 行已读）

- 与 Oracle 完全分离的实现（无 import 关系）；受保护状态判定从暂停节点（含 AFTER_* 的暂停节点读键）起算；未知受保护键 → blocked；类型违例 → blocked；已记录工具调用按 `operation_id` 重验（名变不阻断，参数非法阻断）；pending 操作不符 → blocked。
- 注意：S0 引擎是**发运管线实际跑的引擎**（`resumematrix.cli.run_matrix_data` 调用 `_engine_resume_new`），而非 T004 引擎。见 P2-02。

### 1.5 T004 引擎（src/resumematrix/engine/）

- `src/resumematrix/engine/engine.py`（526 行）、`src/resumematrix/engine/validation.py`（500 行）、`src/resumematrix/engine/values.py`（95 行）、`src/resumematrix/engine/mock_tools.py`（108 行）：全部已读。
- 校验分层合理：图结构缺陷中只有 `RESUME_HARD_PROBLEM_CODES`（`validation.py:146` 起）导致 `unverifiable`；M02 删除已完成 start 节点（0 个 start）、前驱 `next=None`、边指未知节点等语义问题留给 walk 以 `blocked` 处理，与 S0 语义一致——审查员差分 fuzz（Q2）证实 181 对扰动下 S0 与 T004 的 status/node_path/terminal_state 0 分歧。
- 代码类字段（`code`/`expression`/`script`/`eval` 等）与显式 outcome 字段（`returns`/`outcome`/`result` 及字面 `UNVERIFIABLE`）均为硬校验问题；节点不支持显式返回 `UNVERIFIABLE`（T004 完成定义满足）。
- 受保护键、工具身份（`operation_id`）、mock 注册表、确定性写值均与 S0 引擎一致。
- 缺陷：
  - `validation.py:398` 的 `_check_prop` 无深度上限递归（P2-01）。
  - `validation.py:331` 的 `validate_checkpoint` 不校验 `graph_version` / `state_schema_version` / `graph_id` 缺失（P2-11；审查员实测四者缺失均判 valid）。

### 1.6 路径比较（src/resumematrix/compare/compare.py，全 578 行已读）

- 纯 trace 比较，不 import Oracle/引擎/CLI；语义签名以 `semantic_key` 代节点 id、`operation_id` 代工具名、见证映射 new→old 归一化键；`values_equal` 对 bool/数值/dict/list 严格比较。
- fail-closed：畸形 trace、非 ok 的 reference、`unverifiable` 任一侧 → `unverifiable=True`、`semantic_equal=False`。
- 静默丢失判定：受保护键丢失且 actual 为 `ok` → `silent_state_loss=True`；工具路由错误计数含 operation_id 序列差与参数差。
- 边缘不一致（P2-10）：`compare.py:367-370`，当一侧 `node_path` 为空时 `wrong_recovery_node` 保持 `False`，而 `resume_start_equal=False`；仅畸形/blocked trace 可达，分类器 fail-closed 规则主导，无实际误判。
- 注意：发运管线（`run_matrix_data`）未调用本模块，而用 `cli/__init__.py` 内联的 `exact_diff`/`semantic_equal`/`_protected_loss`（第三套比较实现）。三套实现在冻结 168 例上一致（探针 P-A + 回归测试），见 P2-02。

### 1.7 分类器（src/resumematrix/classifier/classifier.py，全 329 行已读）

- 六条规则顺序 fail-closed：unverifiable → blocked（无见证则 INCOMPATIBLE；有见证无 verified witnessed diff 则 UNVERIFIABLE；verified 且语义等价则 MIGRATION_REQUIRED）→ ok 但静默丢失/错节点/路由错误则 INCOMPATIBLE → exact 等价则 COMPATIBLE → 语义等价（有见证则 MIGRATION_REQUIRED，无见证且仅名级差异则 COMPATIBLE）→ 其余 INCOMPATIBLE。
- 审查员合成 trace 探针（P-H）：operation_id 被换、终态多键，均判 INCOMPATIBLE；工具名单变不判路由错误（身份为 operation_id），符合契约。
- `summarise_results` 的 wrong_node / misrouted 计数只统计 actual 为 COMPATIBLE/MIGRATION_REQUIRED 的案例（注释说明 blocked trace 无 tool intent，不计误路由），合理。

### 1.8 迁移见证（src/resumematrix/witness/witness.py，全 654 行已读）

- 五条派生规则逐一读过：`map_node`（同 semantic_key 唯一替换）、`map_state_key` 与 `map_tool_parameter`（均要求 `change.mapping_provided is True`，拒绝按名相似桥接）、`cast_state_value`（仅无损整数 cast 且 raw 为 blocked）、`map_tool_name`（operation_id 不变且被 implicates）。零候选或多候选均返回 None（fail-closed）；单候选仍须 `verify_witness` 在深拷贝临时副本上重跑引擎并比较后才信任。
- 关键诚实点：模块明确声明不读 fixture 的 `migration_witness` 与冻结标签；`verify_witness` 注入 `resume_new_fn`，不 import 引擎。
- 探针 P-A：审查员独立跑全 168 例 T006 管线（T005 diff → 派生 → 临时副本验证 → 分类），分类与冻结标签 0 偏差；48 个 MIGRATION_REQUIRED 的派生见证（operation/from/to）与 fixture 见证 0 偏差；其余 120 例见证均为 None；raw-blocked 的 MIGRATION_REQUIRED 为 38 例（与 `tests/witness/test_witness_matrix.py` 所述一致）。

## 2. 独立探针证据（审查员自写脚本，不随包提交）

| 探针 | 方法 | 结果 |
|---|---|---|
| P-A | 168 例经 Oracle + T004 引擎 + T005 比较 + T006 见证 vs 冻结标签 | 分类 0 偏差；见证 0 偏差；非迁移例见证全 None |
| P-B | G02 checkpoint 置 `approved=False`，Oracle vs T004 | 路径均为 `['check.approved', 'terminal']`，终态一致；golden `approved` 仅 True/缺失 |
| P-C | `build_new_contracts` 变异 code / 不一致 change | 未知 code（M99/m01/M01␣/None）均抛 ValueError；已知 code 配不存在的节点/键/工具/字段时静默 no-op（P1-01） |
| P-D | 删除 `lookup_key` 与 `lookup_result` 后 `build_recorded_calls` | CP-G01-P03 的已完成 `tool.lookup` 调用从 1 条变 0 条，静默丢弃（P1-02） |
| P-E | 约 1500 层嵌套 schema/value | `validate_state_schema` 与 `canonical_bytes` 抛 `RecursionError`（P2-01） |
| P-F | `score=2.5` + M04 number→integer | blocked：`$.state.score: expected integer, got 2.5` |
| P-G | pending operation_id 换成 `catalog.bogus.v9`；pending 参数换成 `wrong_param` | 均 blocked，原因准确 |
| P-H | 合成 trace：换 operation_id；终态多键；空 reference 路径 | 前两者 INCOMPATIBLE；空路径时 `wrong_recovery_node=False` 而 `resume_start_equal=False`（P2-10） |
| Q1 | Oracle 路径 vs 冻结 `expected_old_path` | 168/168 一致 |
| Q2 | S0 引擎 vs T004 引擎差分 fuzz（24 checkpoint × 8 扰动） | 181 对，status/node_path/terminal_state 0 分歧 |

## 3. 本包发现

### P1-01 — build_new_contracts 已知 code 配不一致 change 时静默 no-op（T011 fail-open 修复的旁路）

- 严重级别：P1（fail-open：畸形变更记录会被判 COMPATIBLE）
- 文件：`src/resumematrix/cli/__init__.py:489`（`build_new_contracts`），分支 `M01`（`src/resumematrix/cli/__init__.py:507` 起）、`M02`（`src/resumematrix/cli/__init__.py:525`）、`M03`（`src/resumematrix/cli/__init__.py:570`）、`M04`（`src/resumematrix/cli/__init__.py:579`）、`M05`（`src/resumematrix/cli/__init__.py:584`）、`M06`（`src/resumematrix/cli/__init__.py:590`）
- 复现步骤：取任一 M01 案例（如 `CASE-CP-G01-P01-M01`），将 `change.old_node_id` 改为不存在的节点 id（如 `no.such.node`），调用 `build_new_contracts(case, cp, old_graph, old_schema, old_tools)`；同理 M03 改 `old_state_key` 为不存在的键、M05/M06 改 `old_tool_name`/`target_tool` 为不存在的工具、M04 改 `field` 为不存在的字段。
- 实际行为 vs 预期：实际——不抛错，返回的图/schema/工具与旧版除版本号外完全相同（审查员核对 `real_change=False`），下游跑矩阵会判 COMPATIBLE；预期——引用的节点/键/工具/字段不存在时应抛 `ValueError`（与 T011 对未知 code 的处理一致），拒绝把未生效的变更当作无变更。
- 影响范围：冻结 168 例不受影响（全部 change payload 一致，矩阵仍 168/168）；风险在未来 fixture/变更记录出错或外部调用方误传时静默错判。
- 建议处置：每个分支在引用目标缺失时抛 `ValueError`（注明 code 与缺失的引用）；补回归测试覆盖六类分支各一种缺失引用。

### P1-02 — build_recorded_calls 在 lookup_key 与 lookup_result.item 双缺时静默丢弃已完成工具调用

- 严重级别：P1（fail-open：应重验的历史工具调用被跳过）
- 文件：`src/resumematrix/cli/__init__.py:429`（`_tool_params_for`）、`src/resumematrix/cli/__init__.py:461`（`build_recorded_calls`）
- 复现步骤：取 `CP-G01-P03`（`completed_path` 含 `tool.lookup`），删 `state.lookup_key` 并删 `state.lookup_result`，调用 `build_recorded_calls(cp, old_graph)`。
- 实际行为 vs 预期：实际——返回 `[]`（原来 1 条 `tool.lookup` 调用被 `continue` 跳过，无任何告警）；预期——无法派生已完成调用参数时应显式标记不可解析（抛错或返回哨兵），使引擎将其判为 blocked/unverifiable，而不是当作“没有已完成调用”继续跑。
- 影响范围：冻结 168 例不受影响（`lookup_key` 恒在）；风险在 checkpoint 缺失派生依据时，M05/M06 对该历史调用的重验被整体跳过。
- 建议处置：`_tool_params_for` 返回 None 时让 `build_recorded_calls` 记录一条不可解析标记并由引擎侧 blocked；或在调用处抛 `ValueError`；补回归测试。
