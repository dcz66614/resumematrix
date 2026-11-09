# T006 交接 — 最小迁移见证生成器

- 任务：P019 ResumeMatrix T006（实施计划 §4，S1）
- 基线：S0 PASS（HEAD 216ba24）；T004 已完成；T005 已完成（HEAD b6d7f11，工作树干净）
- 工作目录：`~/workspace/p019-resumematrix/`
- 完成时间：2026-11-08 ~02:45 GMT（Sam 电脑约 08:20 GMT 关机前完成）

## 目标

对可迁移案例生成最小、可审计的迁移操作列表，并在临时合成副本
验证。只输出建议；不写回真实 checkpoint；迁移后语义路径与
Oracle 一致；每个见证有前置条件、from/to 路径、操作类型、Oracle
验证结果；原 fixture 哈希前后不变。

## 实现内容

### `src/resumematrix/witness/`（新增）

- `witness.py` — 全部实现（标准库 + T005 `compare`/`classifier`；
  不 import `oracle/`、S0 引擎、T004 引擎或 CLI；引擎通过注入的
  `resume_new_fn` 调用）：
  - `build_minimal_witness(diff, ...)` / `build_minimal_witness_detailed(...)`
    — 从 T005 `PathDiff` + 新旧契约 + checkpoint 推导单操作见证；
  - `apply_witness(witness, checkpoint, graph, schema, tools, recorded)`
    — 在传入对象（调用方给深拷贝）上应用一个见证操作，语义与冻结
    的 S0 应用逐操作一致；
  - `verify_witness(witness, reference_trace, raw_trace, ...)`
    — 深拷贝 → 应用 → 重跑 → T005 比较 → T005 分类；仅当见证后运行
    语义相等且无保护丢失/错误节点/路由错误时 `validated=True`；
  - `witness_for_case(...)` — 单案例全流程：推导 → 验证 → 分类；
  - `check_minimal(witness, raw_diff, verification)` — 最小性判定
    （恰好一个操作、原始运行确实需要它、临时副本验证通过）。
- `__init__.py`、`README.md`。

### 推导规则（与类别无关，逐条尝试，结果必须唯一）

| 见证操作 | 推导依据 | 诚实门槛 |
|---|---|---|
| `map_node` | 参考路径/暂停节点中某节点不在新图中，且恰好一个新图节点有相同 `semantic_key` | 语义键是契约内的稳定身份；改键则无候选；AFTER_* 暂停的改名暂停节点不在参考路径中，故牵连集 = 参考路径 ∪ 暂停节点 |
| `map_state_key` | 保护键丢失 + 新版本声明了映射 + schema 差异恰好一删一增 | **无声明映射时绝不按名字猜测**（验证会按构造通过，故声明是唯一依据） |
| `cast_state_value` | 恰好一个字段 number→integer 且 checkpoint 值是整数，原始运行 blocked | 有损值（2.5）无候选 |
| `map_tool_name` | 恰好一个工具保持 `operation_id` 改名，且被参考 intent/待执行/已记录调用牵连 | 身份是 `operation_id`；改 operation_id 则无候选 |
| `map_tool_parameter` | 恰好一个工具必填参数一删一增 + 新版本声明了映射 + 旧参数被牵连 | 无声明映射时不桥接；只删不增无候选 |

Fail-closed：原始运行已精确相等 → 无见证；diff 不可验证/参考轨迹
非 ok → 无见证；零候选 → 无见证；多候选（歧义）→ 无见证；
推导出的见证验证失败 → 丢弃，不信任。

### 读什么、不读什么

- 读：T005 `PathDiff`、新旧契约、checkpoint、案例 `change` 记录中
  的**声明信息**（`mapping_provided` 等版本变更描述）。
- 不读：冻结的 `migration_witness`（那是期望输出，测试只用它做
  交叉核对）、`EXPECTED_LABELS.json` 金标签。测试
  `test_generator_never_reads_fixture_witness` 会删掉案例的
  `migration_witness` 后重跑，推导结果必须不变。

### 发现与修正（施工过程中的真问题）

1. **M03 的两类变体在契约差异上完全相同。**M03 MIGRATION_REQUIRED
   与 INCOMPATIBLE 的 schema 变化完全一致（旧键删、新键增，保护键
   丢失），唯一区别是新版本是否声明了映射。凭名字相似
   （`lookup_result` → `lookup_result_v2`）桥接是不诚实的——应用
   后重跑的验证会按构造通过（比较经由见证把新名映回旧名），所以
   声明是唯一依据。生成器因此只在 `change.mapping_provided is True`
   时才推导 `map_state_key` / `map_tool_parameter`。探针先行验证：
   不加此门时 8 例 M03 INCOMPATIBLE 会被误桥接；加门后 0 误报。
2. **AFTER_NODE 暂停的改名节点不在参考路径中。**4 例 M01（P02
   暂停）被改名的是暂停节点本身，参考路径从其后继开始，故最初
   的推导漏掉它们。牵连集改为参考路径 ∪ 暂停节点后 4 例全部找回。
3. **ok 原始运行的 M06 案例：分类器要求原始 diff 带见证映射。**
   2 例 M06 参数改名原始运行为 ok，但原始 diff（无见证）含 1 个
   工具路由错误，T005 分类器规则 3 会先于见证验证将其判为
   INCOMPATIBLE。按分类器文档（`classify_traces` 的用法），
   `verify_witness` 现把原始轨迹也传入，用见证映射重算原始 diff
   后再分类；见证后重跑仍是真正的验证（不是映射本身）。T005 模块
   未改动。

### `tests/witness/`（新增，32 项）

- `conftest.py`：仅测试辅助，从冻结 S0 fixture 加载数据、用 Oracle +
  T004 引擎生成轨迹、用 T005 比较算原始 diff；被测模块本身不 import
  这些。
- `test_witness.py`：五种操作的逐项应用语义（深拷贝、原件不动、
  有损 cast 报错、未知操作报错）、逐操作推导与冻结见证一致（含
  AFTER_NODE 的 M01）、不读冻结见证的独立性、确定性、fail-closed
 （无声明映射/改语义键/有损 cast/改 operation_id/删必填参数/
  原始已精确相等/不可验证 diff/歧义双候选）、blocked 与 ok 两类
  MIGRATION_REQUIRED 的验证、最小性判定、验证不改输入。
- `test_witness_matrix.py`：全 168 案例矩阵（见下），并确定性写出
  `artifacts/witness/WITNESS_MATRIX.json`（重跑逐字节一致）。

### `artifacts/witness/WITNESS_MATRIX.json`（新增）

168 行逐案例记录（期望/实际分类、原始状态、生成的见证、与冻结
见证是否一致、是否验证通过、是否最小、推导说明、分类理由）+ 汇总。

## 全矩阵验收数字（T006 生成器 + 验证，独立于 S0 的 `cli` 内联逻辑）

- 标签一致 168/168，mismatch 0；实际计数 COMPATIBLE 72 /
  MIGRATION_REQUIRED 48 / INCOMPATIBLE 48 / UNVERIFIABLE 0；
- 混淆矩阵对角：72 / 48 / 48 / 0，非对角全 0；false-block 0/72；
- 生成见证 48 例，与冻结见证（操作/from/to）一致 48/48，
  验证通过 48/48，最小 48/48；
- 其余 120 例无见证（72 COMPATIBLE 原始已精确相等 + 48
  INCOMPATIBLE 无可推导的迁移）；
- 每类见证 8/8/8（M01–M06 各 8）；操作分布 map_node 16 /
  map_state_key 8 / cast_state_value 8 / map_tool_name 8 /
  map_tool_parameter 8；
- 任务卡的关键背景分裂复现：48 例 MIGRATION_REQUIRED 中原始
  blocked 38 例（见证应用后重跑语义相等）、原始 ok 10 例
  （8×M05 工具改名 + 2×M06 参数改名，见证仍最小且可审计）。

## 实际测试命令和退出码（全部由我本人实际运行）

| 命令 | 结果 |
|---|---|
| `.venv/bin/python -m pytest -q tests/witness` | 32 passed，退出码 0（日志 `TEST_LOGS/01-pytest-witness.log`） |
| `.venv/bin/python -m pytest -q`（全量） | 220 passed（T005 基线 188 + 新增 32），退出码 0（日志 `02-pytest-all.log`） |
| `.venv/bin/python -m resumematrix.cli verify-s0` | PASS（168/168；48/48；0；0；0/72；100 次一致），退出码 0（日志 `03-verify-s0.log`） |
| `.venv/bin/python -m resumematrix.cli validate-fixtures --path fixtures/s0` | OK，退出码 0（日志 `04-validate-fixtures.log`） |
| 重新计算三哈希（`cli.run_matrix_data` + `canonical_sha256`） | 见下，退出码 0（日志 `05-canonical-hashes.log`） |

三哈希与 S0 冻结值完全一致：

- compatibility `8ea8cceaa257bccf81d62c598c7a0a336a2646d8ef8c433d12b95c13970a2d75`
- oracle_comparison `e53dfb7f8eb8dfb778c9203aa06f4f109d0874869f5741b8476076fbe4c170c4`
- migration_witnesses `37243bcd7abe60c21068b96f55b8d6fd8c45744545ff2e8811c8e3a3c953fc91`

原 fixture 哈希前后不变：`validate-fixtures` 在矩阵测试前后各跑
一次均 OK；矩阵测试内另对 `fixtures/s0/*.json` 逐字节比对前后一致。
artifact `WITNESS_MATRIX.json`（SHA-256
`a4eb5e082178e60ba016d80dcd13221449b35c224df1f21d2ca615575c63e74a`）
重跑逐字节一致。

## 未完成项

无。T006 任务卡的全部输出与完成定义均已满足。T007（旧/新 Graph
可视化）不在本任务范围内。

## 禁止修改核查

- `git status` 只新增 `src/resumematrix/witness/`、
  `tests/witness/`、`artifacts/witness/`、
  `evidence/handoffs/T006/`；`oracle/`、`contracts/`、
  `fixtures/`、`ui/`、`artifacts/s0/`、`src/resume_engine_s0/`、
  `src/resumematrix/engine/`、`src/resumematrix/compare/`、
  `src/resumematrix/classifier/`、`src/resumematrix/cli.py`
  零改动（`git diff --stat HEAD` 对冻结路径为空）。
- 未改 Golden 标签、未改 S0 已冻结文件、未改 T004/T005 模块的
  公开行为（T005 分类器的 ok-原始运行语义是在我方模块内按其
  文档用法落实的，未动其代码；施工中发现的 3 个问题均在上方
  如实记录，无静默修改）。
