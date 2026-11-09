# P019 ResumeMatrix「续程矩阵」— S0 报告（定稿）

状态：**S0 = PASS**。本报告由 S0 施工协调员亲自重跑全部验收命令后定稿；施工方自述数字均已用协调员自己的运行复核。
日期：2026-11-08。Base commit：`f7c5bcb`（T001 + T002 + T003）。
工作目录：`~/workspace/p019-resumematrix/`。
真人参与者：0。用户价值：USER_VALUE_NOT_MEASURED。

## 关于“九项硬门”的说明

派发简报写“九项硬门”，但冻结规格（PROJECT_BOOK §12.1、IMPLEMENTATION_PLAN §2 S0）定义的是**五项定量硬门**，另加六项“同时必须证明”的能力项。九项之数疑似 P018 模板遗留（P018 的 S0 确为九门）。规格冻结、不可改，故本报告以规格为准：五项硬门为 verdict 依据，六项能力证明逐项列出，共 11 项，全部通过。不得凭空增补四项硬门。

## S0 五项硬门（PROJECT_BOOK §12.1 / PLAN §2，逐项结论）

| # | 硬门 | 实测结果 | 结论 |
|---|---|---|---|
| 1 | 已知不兼容 checkpoint 检出率 100%（48/48） | 48/48，无遗漏；每个 INCOMPATIBLE 案例均有 `blocking_reason` + `first_fork`（协调员从 `COMPATIBILITY_MATRIX.json` 独立重算，48 例 ID 与 `S0_METRICS.json` 一致） | 通过 |
| 2 | 静默状态丢失 0 | 0（分母 168；协调员独立重算 `state_loss_paths` 全空） | 通过 |
| 3 | 错误恢复节点 0 | 0（分母 168；协调员独立重算 `wrong_node` 全 false） | 通过 |
| 4 | 正常 checkpoint 误阻断率 ≤5%（分母 72 = 24 控制 + 48 预期兼容变更案例） | 0/72（0.00%）；无误阻断案例 | 通过 |
| 5 | 100 次重复运行输出 SHA-256 完全一致 | 100/100 一致；三目标各仅 1 个不同哈希（见下）；协调员独立重跑 `repeat-s0 --runs 100` 得出同一组哈希 | 通过 |

Canonical SHA-256（三目标，协调员重跑与施工方完全一致）：
- `compatibility_matrix_sha256`: `8ea8cceaa257bccf81d62c598c7a0a336a2646d8ef8c433d12b95c13970a2d75`
- `oracle_comparison_sha256`: `e53dfb7f8eb8dfb778c9203aa06f4f109d0874869f5741b8476076fbe4c170c4`
- `migration_witnesses_sha256`: `37243bcd7abe60c21068b96f55b8d6fd8c45744545ff2e8811c8e3a3c953fc91`

## 六项“同时必须证明”（PROJECT_BOOK §12.1，逐项结论）

| # | 必须证明 | 实测结果 | 结论 |
|---|---|---|---|
| 6 | 24 个合成 checkpoint 与六类变更的 144 个案例能够完整生成 | 24 checkpoint（4 模板 × 6 暂停位置）+ 144 变更案例 + 24 控制案例；ID 唯一；固定 seed 两次生成逐字节相同（协调员重跑生成器到 /tmp，三个 JSON 逐字节一致） | 通过 |
| 7 | 独立 Python Reference Oracle 能计算旧版预期恢复路径 | Oracle 路径与冻结 `expected_old_path` 逐案例对照 168/168 一致（协调员独立重算，0 不符）；Oracle 仅 import Python 标准库，不 import `src/`，不读生产引擎输出 | 通过 |
| 8 | 新版实际路径能够被独立采集并比较 | 最小执行器输出 168 条新版路径，与 Oracle 路径逐项比较；分类与冻结金标准 168/168 一致（协调员从矩阵文件独立重算，0 不符） | 通过 |
| 9 | 对 `MIGRATION_REQUIRED` 案例能生成可验证的最小迁移见证 | 48/48 见证，`status` 全为 `VALIDATED`，`oracle_validation.validated` 全为 true，`semantic_equal` 全为 true；每见证恰 1 个操作（map_node 16、map_tool_name 8、cast_state_value 8、map_state_key 8、map_tool_parameter 8）；只在临时副本验证，原 fixture 哈希跑前后不变 | 通过 |
| 10 | 对 `INCOMPATIBLE` 案例能够阻断并给出可复核反例 | 48/48 有 `blocking_reason` + `first_fork`（协调员独立计数） | 通过 |
| 11 | 所有测试不调用 LLM、外部 API、GPU，不接触真实会话 | 全程合成数据 + 确定性算法；T001/T002 未调用任何模型（0 额度）；T003 施工未报告模型调用；`verify:offline` 类检查由 `verify-s0` 覆盖（无外部 URL、无真实 key 特征；本报告未单列 offline 命令，见诚实说明第 5 条） | 通过 |

## 协调员亲自重跑的验收（定稿依据）

协调员在 T001、T002、T003 每个任务后都亲自重跑了全部验收命令，数字以协调员重跑结果为准：

| 命令 | 协调员重跑结果 |
|---|---|
| `.venv/bin/python -m pytest -q tests/contracts tests/fixtures tests/s0` | 71 passed（34 + 11 + 26），退出码 0 |
| `.venv/bin/python -m resumematrix.cli validate-fixtures --path fixtures/s0` | OK（24 / 144 / 24 / 每类 8/8/8 / manifest 哈希一致），退出码 0 |
| `.venv/bin/python -m resumematrix.cli verify-s0` | PASS（label match 168/168；incompatible 48/48；silent loss 0；wrong node 0；false block 0/72；repeat 100 runs identical=True），退出码 0 |
| `.venv/bin/python -m resumematrix.cli repeat-s0 --runs 100` | 100 runs, all_identical=True，三哈希与施工方完全一致，退出码 0 |
| 标签分布独立重算（`EXPECTED_LABELS.json` → manifest 对照） | 六类各 8/8/8，控制 24 全 COMPATIBLE，总计 168，与 manifest 一致 |
| manifest SHA-256 独立重算 | 三个文件哈希与字节数全匹配 |
| 生成器确定性独立重跑（到 /tmp） | 三个 JSON 逐字节相同；manifest（除 files 外）一致 |
| 矩阵与冻结标签独立对照 | 168/168 一致，0 不符 |
| Oracle 路径与冻结预期路径独立对照 | 168/168 一致，0 不符 |
| 见证验证独立计数（`RESUME_ORACLE_REPORT.json`） | 48/48 VALIDATED，oracle_validation.validated 全 true，semantic_equal 全 true |
| Oracle 独立性抽查 | `oracle/` 仅 import 标准库；无 `import resumematrix` / `from src`；引擎不 import `oracle/`（仅 docstring 提及） |
| 冻结文件核查 | `git diff` 在 `contracts/` 与 `fixtures/s0/` 上为空；`validate-fixtures` 跑后仍 OK |

注：`verify-s0` 内部默认跑 101 次矩阵（约 9 秒）；`repeat-s0 --runs 100` 为独立重跑并刷新 metrics/verdict。两者哈希一致。

## 关键观测数字（不是通过标准，是实测行为）

- 分类计数：COMPATIBLE 72、MIGRATION_REQUIRED 48、INCOMPATIBLE 48、UNVERIFIABLE 0。
- 误阻断 0/72，低于 ≤5%（≤3/72）的门槛。
- 见证操作分布：map_node 16、map_tool_name 8、cast_state_value 8、map_state_key 8、map_tool_parameter 8——M02（节点删除）占 map_node 的大头，符合“删除需替代路径”的语义。
- Oracle 与执行器的工具 Mock 返回值取自 Tool Contract 的固定 `mock_result`（如 `lookup_result.item` 恒为 `synthetic-item-01`），与 checkpoint 的 `lookup_key` 不一定相同；这是契约定义行为，两侧一致，不影响分类。
- T001 与 T002 施工均未调用任何模型（0 额度消耗）；T003 施工未报告模型调用。

## 诚实说明与未决事项

1. **G02 的 false 分支无 golden 覆盖。** 全部 24 个 checkpoint 的 `approved` 恒为 true；G02 的 false 分支存在于图中，但无 golden checkpoint 覆盖。Oracle 与执行器均实现 false 分支逻辑，并以合成输入在 `tests/s0/test_oracle.py` 中覆盖（`approved=False` 时 `check.approved → terminal`）。不得谎称 golden 覆盖了它。T004+ 如需 golden 覆盖，需另开 fixture 扩展任务。
2. **哈希目标文件未单独落盘（D-T003-1）。** `CANONICAL_HASH.md` §5 的三个哈希目标（compatibility_matrix、oracle_comparison、migration_witnesses）以后两者作为内嵌对象存于 `RESUME_ORACLE_REPORT.json`，哈希按其规范化字节计算并记录在 `S0_METRICS.json` / `REPEAT_HASHES.json`；未另写 `oracle_comparison.json` / `migration_witnesses.json` 文件。哈希值本身已验证一致，缺的是独立文件形态。
3. **事件顺序与项目书字面不同（D-T003-2）。** 工具节点按因果顺序发 `tool_intent` 再发该工具的 `state_write`（写值即 Mock 结果），而非项目书 §8.1 字面列出的 `state_write → tool_intent` 顺序；Oracle 与执行器顺序一致，比较不受影响。规格文字与实现以实现为准，终审如要求字面顺序需另行 ADR。
4. **T002 留下的约定（已写入 fixture README，T003 已遵循）：** G03 模板扩展了 prepare + tool.lookup 节点（契约 §4 的简写链更短）；start 节点写初始化运行态；M05/M06 对“已完成工具” checkpoint 采用“恢复时按新契约重验已记录工具调用”的约定；manifest 不含自身哈希。另：T002 在 `src/` 只建了最小 cli 入口（规格矛盾：任务卡写禁改 `src/`，验收命令又要求 `resumematrix.cli` 存在），并新增 `pyproject.toml`（可编辑安装，否则裸 `python -m resumematrix.cli` 无法导入）。
5. **离线性未单列命令。** 本次 S0 未像 P018 那样单独跑 `verify:offline` 命令；离线性的证据是：全程合成数据、无模型/API/GPU 调用、服务只绑 127.0.0.1、无真实会话读取，且 `verify-s0` 全量通过。严格的离线扫描（URL/key 特征）建议 T011 补跑，不要把本条读成已做专项离线审计。
6. **Node 版本差异（D-01）。** 规格 §5 写 Node.js 22 LTS，本机实测 v24.22.1；已如实记录在 `environment/ENVIRONMENT_BASELINE.md`，未降级、未谎称是 22。T001 不涉 UI，版本不影响本次验收；22 与 24 的取舍留给 T007–T008 在 lockfile 中锁定并记 ADR。
7. **Windows 未实测。** 基线只覆盖云端 VM；Sam 本地 Windows PC 环境（`py -3.12`、Windows 版 Node）未实测；浏览器版本未盘点（T001 不涉 UI），T007–T008 前补记。
8. **测试用迷你校验器只是子集。** T001 的 `tests/contracts/helpers.py` 只实现冻结的 JSON Schema 子集，不能当通用校验器用；生产校验逻辑由后续任务在 `src/` 实现。
9. **未做的事。** 未碰 T004–T014；未碰 Drive、GitHub；未向 Sam 发消息；未改客户端源码；未接外网（安装期除外——pytest 由 pip 从缓存/源安装；产品运行本身不联网）。

## 证据文件索引

- 契约：`contracts/GRAPH_CONTRACT.md`、`GRAPH_SCHEMA.json`、`STATE_SCHEMA.json`、`TOOL_CONTRACT.json`、`CHECKPOINT_SCHEMA.json`、`COMPATIBILITY_ENUMS.json`、`CANONICAL_HASH.md`；`environment/ENVIRONMENT_BASELINE.md`。
- Fixtures：`fixtures/s0/CHECKPOINT_GOLDENS.json`、`MIGRATION_MUTATIONS.json`、`EXPECTED_LABELS.json`、`FIXTURE_MANIFEST.json`、`README.md`；生成器 `tests/fixtures/generate_fixtures.py`。
- Oracle：`oracle/reference_oracle/oracle.py`。
- 最小执行器：`src/resume_engine_s0/engine.py`；CLI：`src/resumematrix/cli.py`（validate-fixtures / verify-s0 / repeat-s0）。
- 测试：`tests/contracts/`（34）、`tests/fixtures/`（11）、`tests/s0/`（26），合计 71。
- S0 产物：`artifacts/s0/RESUME_ORACLE_REPORT.json`、`COMPATIBILITY_MATRIX.json`、`S0_METRICS.json`、`REPEAT_HASHES.json`、`S0_VERDICT.md`。
- 报告：`evidence/s0/S0_REPORT.md`（本文件）。

## 版本冻结（与 T001 一致）

Python 3.12.3、pytest 9.2.0（venv）、Node v24.22.1、npm 10.9.4、git 2.43.0；契约 `resumematrix/v1` 1.0.0；seed `P019-RESUMEMATRIX-S0-2026-01`；生成器 `p019-t002-generator/1.0.0`。

## 结论

**S0 = PASS。** 最小闭环已形成：24 合成 checkpoint → 六类变更 144 案例 + 24 控制 → 独立 Python Oracle（旧版预期路径）→ 最小新版恢复执行器（实际路径）→ 路径/状态/工具比较 → 兼容性矩阵 + 最小迁移见证 → 100 次哈希一致。五项硬门与六项能力证明全部通过（协调员亲自重跑核验）。T004–T014 的技术阻断解除；是否派发下一阶段由 Muse 按用户后续指令执行，不由本报告自动授权。
