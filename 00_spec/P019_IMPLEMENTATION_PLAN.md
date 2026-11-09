# P019 实施计划：ResumeMatrix「续程矩阵」

> 版本：1.0.0  
> 项目编号：P019  
> 计划状态：READY_FOR_S0_ONLY；S0 未通过不得启动 T004–T014  
> 预计基础工作量：72 小时  
> 真人参与：0 人  
> 运行方式：本地优先；合成数据、确定性算法、独立 Python Reference Oracle、自动化断言

---

## 0. 阶段与任务对应总表（先读本表）

| 阶段 | 阶段名称 | 对应任务 | 阶段性质 | 进入下一阶段的条件 |
|---|---|---|---|---|
| S0 | 技术可行性硬门 | T001–T003 | **唯一前置硬门** | 五项 S0 指标全部通过；否则停止，T004–T014 不得启动 |
| S1 | 核心恢复与兼容分析 | T004–T006 | S0 PASS 后才可派发 | 受限解释器、路径比较、分类和迁移见证通过单元测试 |
| S2 | 可视化与证据交互 | T007–T008 | 依赖 S1 | 旧/新图、暂停点、路径和矩阵均可追溯 |
| S3 | 本地持久化与批处理 | T009–T010 | 依赖 S2 | SQLite、CLI、JSON/Markdown 导出可复现 |
| S4 | 完整验证与合规 | T011–T012 | 依赖 S3 | 全量测试、隐私、安全、许可证与运行说明通过 |
| S5 | 独立审查与冻结交付 | T013–T014 | 依赖 S4 | 独立审查无未解决 P0/P1；冻结包、哈希和证据齐全 |

**硬性规则：S0 = T001–T003。S0 不过，T004–T014 不得启动。S0 PASS 仅解除技术阻断，不自动授权后续施工或产品发布；是否派发下一阶段由 Muse 按用户后续指令执行。**

## 1. 项目执行口径

### 1.1 目标

交付一个本地兼容性实验室：对 24 个旧版本合成 checkpoint 分别应用六类版本变更，形成 144 个案例；独立 Python Reference Oracle 计算旧版预期恢复路径；新版受限执行器计算实际恢复路径；生成兼容性矩阵和最小迁移见证；100 次重复运行 SHA-256 完全一致。

### 1.2 固定范围

- Python 3.12、TypeScript。
- 受限 Agent Graph JSON、State Schema、Tool Contract。
- 合成 checkpoint；不接触真实用户会话。
- 本地 SQLite。
- 无 LLM、无外部/收费 API、无 GPU。
- 24 checkpoint × 6 类变更 = 144 变更案例，另有 24 个未变更控制案例。
- 六类变更：节点改名、节点删除、状态键改名、字段类型收窄、工具名变化、待执行工具参数变化。
- 独立 Python Reference Oracle；对照旧版预期恢复路径与新版实际路径。
- 兼容性矩阵、最小迁移见证、100 次确定性哈希。
- 0 名真人，全程合成数据、确定性算法、独立 Oracle 和自动化断言。
- `USER_VALUE_NOT_MEASURED` 必须保留在项目文档和最终报告中。

### 1.3 冻结停止条件

**如果最终只能做到 JSON Schema Diff，而无法检查暂停位置、恢复路由及待执行工具，则停止独立产品方向。**

不得通过增加通用 Schema Diff 功能、接入 LLM 或导入真实会话来绕过此条件。

### 1.4 去重边界（仅用于排除，不构成本项目机制）

以下名称仅作为历史排除标识；本计划不描述、不实现、不引用其正式机制，也不将其纳入任务、模块、算法或验收指标：

- P015 ConsentReplay：仅作历史排除标识，不属于本项目机制。
- P016 AskBridge：仅作历史排除标识，不属于本项目机制。
- P017 FrameShift（含被取代的 RefreshRace）：仅作历史排除标识，不属于本项目机制。
- P018 DualChannel：仅作历史排除标识，不属于本项目机制。

## 2. S0–S5 阶段门槛

### S0：T001–T003 技术可行性硬门

目标是在任何 UI、数据库扩展和完整功能施工前，证明核心比较机制真实可做。

必须完成：

1. 冻结 `resumematrix/v1` 的 Graph、State、Tool、Checkpoint 契约。
2. 生成 24 个不同暂停位置的旧版合成 checkpoint。
3. 对每个 checkpoint 应用六类变更，得到 144 个变更案例。
4. 另生成 24 个未变更控制案例。
5. 实现独立 Python Reference Oracle，计算旧版预期恢复路径。
6. 实现最小生产恢复执行器，计算新版实际路径。
7. 比较路径、受保护状态字段、恢复节点和待执行工具。
8. 对迁移需要案例生成见证，并在临时合成副本验证。
9. 完成 100 次重复运行哈希验证。

S0 硬门：

| 指标 | 必须达到 |
|---|---:|
| 已知不兼容 checkpoint 检出率 | 100%（48/48） |
| 静默状态丢失 | 0 |
| 错误恢复节点 | 0 |
| 正常 checkpoint 误阻断率 | ≤5%（72 个预期兼容案例为分母） |
| 100 次重复运行输出 SHA-256 | 完全一致 |

已知标签分布：六类变更中，每类 24 个案例，分别有 8 个 `COMPATIBLE`、8 个 `MIGRATION_REQUIRED`、8 个 `INCOMPATIBLE`；因此总计 48 个已知不兼容案例、48 个需要迁移案例、48 个变更后仍兼容案例。另有 24 个未变更控制案例。`MIGRATION_REQUIRED` 不计为误阻断；必须给出见证并在临时副本验证。

**S0 失败处理：** 只允许修复 T001–T003 的契约、fixture、Oracle 或最小执行器问题；修复后完整重跑 S0。若核心路径仍无法满足门槛，记录 STOP 和证据，不得启动 T004–T014。

### S1：T004–T006 核心引擎

- 完整实现受限 Graph/Checkpoint 解释器。
- 完成旧版 Oracle 与新版实际路径的语义比较。
- 完成四类兼容性分类和最小迁移见证。
- 迁移只在临时合成副本上验证，不写回真实 checkpoint。

### S2：T007–T008 UI

- 显示旧版和新版 Graph。
- 显示暂停点、已完成路径、待执行路径。
- 显示 24 × 6 兼容性矩阵。
- 点击矩阵单元格可查看完整证据、路径差异和迁移见证。
- 不得只有颜色，没有文字分类和解释。

### S3：T009–T010 持久化与批处理

- SQLite 本地保存工作区和运行结果。
- 支持批量分析和 CLI。
- 支持 JSON/Markdown 报告导出。
- 删除工作区时删除相关合成数据。

### S4：T011–T012 验证与合规

- 全量回归、边界、变异和重复运行测试。
- 隐私、安全、许可证、依赖锁和运行文档审查。
- 不做无止境防御工程；聚焦真实可触发的核心失败模式。

### S5：T013–T014 独立审查与冻结

- 使用独立模型、独立会话进行代码审查。
- 修复 P0/P1 并复审。
- 冻结源代码、依赖、测试证据、截图、哈希和审查包。
- 生成 `REVIEW_INDEX.md`、`REVIEW_PACK_XX.md`。
- 不把规格完成、S0 PASS 或构建成功误写成最终产品 PASS。

## 3. 任务依赖图

```mermaid
flowchart TD
  T001["T001 冻结契约与环境"] --> T002["T002 24 checkpoint × 6 变更"]
  T002 --> T003["T003 独立 Python Oracle + 最小恢复执行器"]
  T003 --> G{"S0 五项硬门全部通过？"}
  G -->|否| STOP["STOP：仅修复 T001–T003；T004–T014 禁止启动"]
  G -->|是| T004["T004 受限 Graph/Checkpoint 引擎"]
  T004 --> T005["T005 路径比较与分类"]
  T005 --> T006["T006 最小迁移见证"]
  T006 --> T007["T007 旧/新 Graph 可视化"]
  T007 --> T008["T008 矩阵与案例证据 UI"]
  T008 --> T009["T009 SQLite 与工作区"]
  T009 --> T010["T010 CLI 与报告导出"]
  T010 --> T011["T011 全量测试与性能"]
  T011 --> T012["T012 隐私、安全、许可证与文档"]
  T012 --> T013["T013 独立代码审查"]
  T013 --> T014["T014 修复整合与冻结交付"]
```

任务严格串行集成，避免并发修改同一文件。若 Muse 认为可以并行，必须先确认文件归属完全隔离，并由集成任务负责合并；默认不并行。

## 4. 原子任务卡 T001–T014

所有任务都必须在对应免费模型平台开启全新会话。Muse 负责派发、进度追踪、运行门禁和归档，不直接编写业务代码。施工 Agent 必须只按任务包修改指定路径。

### T001 — 冻结输入契约与环境基线

- 阶段/工时：S0；5 小时。
- 目标：冻结 Graph JSON、State Schema、Tool Contract、Checkpoint JSON、兼容性分类、规范化哈希规则和本地运行环境。
- 输入：本项目书、Python 3.12/Node/浏览器环境盘点。
- 输出：`contracts/GRAPH_CONTRACT.md`、`contracts/GRAPH_SCHEMA.json`、`contracts/STATE_SCHEMA.json`、`contracts/TOOL_CONTRACT.json`、`contracts/CHECKPOINT_SCHEMA.json`、`contracts/COMPATIBILITY_ENUMS.json`、`contracts/CANONICAL_HASH.md`、`environment/ENVIRONMENT_BASELINE.md`。
- 禁止修改：`fixtures/`、`oracle/`、`src/`、`ui/`、`tests/`。
- 验收命令：`py -3.12 -m pytest -q tests/contracts`。
- 预期证据：环境版本输出、Schema 校验日志、契约版本与哈希、字段解释。
- 完成定义：四类契约均有版本号、必需字段、枚举、边界和有效/无效样例；本地服务只允许回环地址；无外部模型/API依赖。
- 失败回退：契约不清楚时只修订 `contracts/` 并提升版本；不得提前写引擎。

### T002 — 生成 24 个 checkpoint 与 144 个变更案例

- 阶段/工时：S0；7 小时。
- 目标：按四种 Graph 模板 × 六种暂停位置生成 24 个不同 checkpoint；对每个 checkpoint 应用六类变更，得到 144 个案例；另生成 24 个未变更控制案例。
- 输入：T001 冻结的契约和固定 seed `P019-RESUMEMATRIX-S0-2026-01`。
- 输出：`fixtures/s0/CHECKPOINT_GOLDENS.json`、`fixtures/s0/MIGRATION_MUTATIONS.json`、`fixtures/s0/EXPECTED_LABELS.json`、`fixtures/s0/FIXTURE_MANIFEST.json`、`fixtures/s0/README.md`。
- 禁止修改：`contracts/`（除非通过 ADR 返工）、`oracle/`、`src/`、`ui/`。
- 验收命令：`py -3.12 -m pytest -q tests/fixtures`；`py -3.12 -m resumematrix.cli validate-fixtures --path fixtures/s0`。
- 预期证据：24 个唯一 checkpoint ID；144 个唯一 mutation case ID；24 个 control ID；六类各 24 个案例；每类 8/8/8 预期标签；manifest 哈希。
- 完成定义：fixture 可重复生成且逐字节一致；预期标签由独立文件冻结，不从生产分类器反推。
- 失败回退：删除本任务工作树中的未验收输出，保留上一个已验收 fixture 版本；重新生成并重验。

### T003 — 独立 Python Reference Oracle 与 S0 最小恢复执行器

- 阶段/工时：S0；10 小时。
- 目标：实现与生产执行器代码隔离的 Python Reference Oracle；实现最小新版恢复执行器；比较旧版预期路径和新版实际路径；跑完 S0 全矩阵及 100 次哈希。
- 输入：T001 契约、T002 fixtures。
- 输出：`oracle/reference_oracle/`、`src/resume_engine_s0/`、`tests/s0/`、`artifacts/s0/RESUME_ORACLE_REPORT.json`、`artifacts/s0/COMPATIBILITY_MATRIX.json`、`artifacts/s0/S0_METRICS.json`、`artifacts/s0/REPEAT_HASHES.json`、`artifacts/s0/S0_VERDICT.md`。
- 禁止修改：已冻结的 `contracts/`、`fixtures/s0/`；Oracle 不得 import `src/`，生产引擎不得 import `oracle/`。
- 验收命令：`py -3.12 -m pytest -q tests/s0`；`py -3.12 -m resumematrix.cli verify-s0`；`py -3.12 -m resumematrix.cli repeat-s0 --runs 100`。
- 预期证据：Oracle 独立性检查；144 案例分类矩阵；48/48 已知不兼容检出；静默丢失 0；错误节点 0；72 个预期兼容案例误阻断率 ≤5%；100 个相同 SHA-256。
- 完成定义：五项硬门全部 PASS，报告包含分子、分母、案例 ID 和哈希；Muse 能独立重跑命令。
- 失败回退：S0 FAIL 时禁止 T004–T014；只允许派发 T003 修复或回退 T001/T002 的明确缺陷。修复后从头重跑 S0。

### T004 — 完整受限 Graph 与 Checkpoint 恢复引擎

- 阶段/工时：S1；6 小时。
- 目标：将 S0 最小解释器整理为可复用的受限 Graph/Checkpoint 执行模块，覆盖四种 Graph 模板和六种暂停位置。
- 输入：S0 PASS 证据、冻结契约和 fixtures。
- 输出：`src/resumematrix/engine/`、`tests/engine/`。
- 禁止修改：`oracle/`、`contracts/`、`fixtures/s0/`、`ui/`。
- 验收命令：`py -3.12 -m pytest -q tests/engine`。
- 预期证据：每个 pause point 的执行轨迹、受限节点白名单、Mock Tool 调用记录。
- 完成定义：不执行任意代码；不支持节点显式返回 `UNVERIFIABLE`；所有轨迹可复现。
- 失败回退：回退到最近一次 S0 PASS 的引擎快照，不修改 Golden 标签。

### T005 — 旧/新路径比较与兼容性分类

- 阶段/工时：S1；6 小时。
- 目标：比较 Oracle 旧版预期路径与新版实际路径，检查状态、节点路由、待执行工具和终态。
- 输入：T004 引擎、T003 Oracle 输出。
- 输出：`src/resumematrix/compare/`、`src/resumematrix/classifier/`、`tests/compare/`。
- 禁止修改：`oracle/`、`contracts/`、`fixtures/`、`ui/`。
- 验收命令：`py -3.12 -m pytest -q tests/compare tests/classifier`。
- 预期证据：逐案例 diff、分类 confusion matrix、静默丢失与错误路由计数。
- 完成定义：分类仅为 `COMPATIBLE`、`MIGRATION_REQUIRED`、`INCOMPATIBLE`、`UNVERIFIABLE`；不允许把未知输入判成兼容。
- 失败回退：回退比较器/分类器模块；保留独立 Oracle 与已冻结契约。

### T006 — 最小迁移见证生成器

- 阶段/工时：S1；6 小时。
- 目标：对可迁移案例生成最小、可审计的迁移操作列表，并在临时合成副本验证。
- 输入：T005 差异记录、契约中的稳定语义键和工具 `operation_id`。
- 输出：`src/resumematrix/witness/`、`tests/witness/`、`artifacts/witness/`。
- 禁止修改：原始 `fixtures/s0/`、`oracle/`、用户工作区原件。
- 验收命令：`py -3.12 -m pytest -q tests/witness`。
- 预期证据：每个见证的前置条件、from/to 路径、操作类型、Oracle 验证结果；原 fixture 哈希前后不变。
- 完成定义：只输出建议；不写回真实 checkpoint；迁移后语义路径与 Oracle 一致。
- 失败回退：禁用有问题的 witness 类型并返回 `INCOMPATIBLE` 或 `UNVERIFIABLE`，不得猜测。

### T007 — 旧版/新版 Graph 与暂停路径可视化

- 阶段/工时：S2；6 小时。
- 目标：并排展示旧版和新版 Graph，显示 checkpoint 暂停位置、已完成节点、待执行路径及第一个分叉点。
- 输入：T004/T005 稳定 JSON API。
- 输出：`ui/src/graph-compare/`、`ui/src/components/graph/`、`ui/tests/graph-compare/`。
- 禁止修改：`src/resumematrix/engine/`、`oracle/`、`contracts/`。
- 验收命令：`npm run test -- --run graph-compare`；`npm run build`。
- 预期证据：Playwright 截图、键盘操作记录、图节点与后端 trace 对照。
- 完成定义：旧/新图同步定位；节点状态有文字说明；不把颜色作为唯一信息。
- 失败回退：回退 UI 独立目录，不修改核心引擎输出格式。

### T008 — 兼容性矩阵与案例证据 UI

- 阶段/工时：S2；6 小时。
- 目标：展示 24 × 6 矩阵、24 个控制案例、分类统计、状态差异、工具参数差异和迁移见证。
- 输入：T005/T006 JSON 输出。
- 输出：`ui/src/compatibility-matrix/`、`ui/src/case-evidence/`、`ui/tests/matrix/`。
- 禁止修改：`src/resumematrix/compare/`、`classifier/`、`witness/`、`oracle/`。
- 验收命令：`npm run test -- --run matrix`；`npm run build`。
- 预期证据：矩阵截图、逐案例打开记录、结果数量与 API 响应对照。
- 完成定义：每个矩阵格都可打开证据；四种分类可读；支持筛选和排序。
- 失败回退：回退 UI 页面；不更改后端分类定义。

### T009 — SQLite 本地持久化与工作区生命周期

- 阶段/工时：S3；4 小时。
- 目标：保存工作区、契约版本、fixture、分析运行、矩阵、见证和导出索引。
- 输入：冻结数据结构和 API。
- 输出：`src/resumematrix/repository/`、`migrations/`、`tests/repository/`。
- 禁止修改：`oracle/`、核心分类规则、fixture 金标准。
- 验收命令：`py -3.12 -m pytest -q tests/repository`。
- 预期证据：数据库迁移日志、创建/读取/删除工作区测试、级联删除证明。
- 完成定义：仅本地 SQLite；删除工作区后相关数据不残留；不保存真实会话。
- 失败回退：数据库迁移失败时回退 schema 版本并从合成 fixture 重建，不丢失源文件。

### T010 — CLI 批处理与 JSON/Markdown 报告导出

- 阶段/工时：S3；4 小时。
- 目标：提供无 UI 的批量运行命令，导出矩阵、Oracle 对照、迁移见证和哈希。
- 输入：T005/T006 结果、T009 Repository。
- 输出：`src/resumematrix/cli/`、`src/resumematrix/report/`、`tests/cli/`。
- 禁止修改：Golden fixtures、Oracle 算法、UI 组件。
- 验收命令：`py -3.12 -m pytest -q tests/cli tests/report`。
- 预期证据：CLI 帮助、批处理日志、JSON/Markdown 导出样例及 SHA-256。
- 完成定义：同一输入重复导出内容一致；失败返回非零退出码；报告注明 `USER_VALUE_NOT_MEASURED`。
- 失败回退：回退 CLI/报告模块，不影响数据库和核心引擎。

### T011 — 全量回归、边界和确定性验证

- 阶段/工时：S4；4 小时。
- 目标：统一运行 168 个核心样本、额外未知构造、路径边界、状态保护和 100 次重复哈希。
- 输入：S0–S3 所有验收通过的模块。
- 输出：`tests/regression/`、`artifacts/verification/REGRESSION_REPORT.md`、`artifacts/verification/DETERMINISM_REPORT.md`。
- 禁止修改：未经 ADR 不得修改契约和 Golden 标签；不得把测试预期改成实际结果。
- 验收命令：`py -3.12 -m pytest -q`；`py -3.12 -m resumematrix.cli verify-release`；`py -3.12 -m resumematrix.cli repeat-s0 --runs 100`。
- 预期证据：测试总数、失败数、分类矩阵、100 次 SHA 列表、性能摘要。
- 完成定义：S0 指标在集成版本仍全部满足；未知构造 fail-closed。
- 失败回退：按最小失败样例回退责任模块；Golden 只允许经独立复核后更新。

### T012 — 隐私、安全、许可证与运行文档

- 阶段/工时：S4；4 小时。
- 目标：核对本地边界、输入限制、路径安全、依赖许可证、安装和运行说明。
- 输入：锁文件、源码、API、运行脚本。
- 输出：`docs/PRIVACY.md`、`docs/SECURITY.md`、`docs/DEPENDENCIES.md`、`THIRD_PARTY_NOTICES.md`、`SBOM.json`、`README.md`。
- 禁止修改：不得加入遥测、外部 API、真实会话导入或任意代码执行。
- 验收命令：`py -3.12 -m pytest -q tests/security`；`npm audit --omit=dev`（若网络不可用，记录离线状态并以锁文件/本地包元数据核验补充）；许可证扫描命令写入报告。
- 预期证据：依赖清单、许可证清单、回环监听验证、无外连检查、删除工作区证据。
- 完成定义：所有依赖许可证有记录；敏感输入边界清楚；未验证项标注 NOT_TESTED。
- 失败回退：移除不合规依赖或关闭相关功能；不得以文档声明替代测试证据。

### T013 — 独立代码审查

- 阶段/工时：S5；2 小时。
- 目标：由与主要构建者不同的模型和全新会话，独立审查关键实现、契约、Oracle 独立性、测试真值、数据隐私和发布脚本。
- 输入：冻结候选提交、`REVIEW_INDEX.md`、源码清单、测试日志、哈希。
- 输出：`review/REVIEW_INDEX.md`、`review/REVIEW_PACK_01.md` 起的分批审查包、`review/INDEPENDENT_REVIEW.md`。
- 禁止修改：审查者不得直接修改源码；不得把构建者自评当作独立审查。
- 验收命令：`py -3.12 -m resumematrix.cli verify-review-pack`。
- 预期证据：逐文件覆盖、发现项严重级别、复现步骤、审查者会话标识、P0/P1/P2 列表。
- 完成定义：审查包覆盖所有关键文件；无未解决 P0/P1；P2 有明确处置。
- 失败回退：将问题转为独立 FIX 任务包，由新会话修复；修复后重新派发独立复审，不覆盖原审查记录。

### T014 — 集成、修复复审与发布冻结

- 阶段/工时：S5；2 小时。
- 目标：整合已验收模块，复跑门禁，冻结源代码和发布包，导出完整证据。
- 输入：T001–T013 验收结果、审查修复和复审结果。
- 输出：`release/source.zip`、`release/dist.zip`、`release/SHA256SUMS.txt`、`release/FILE_MANIFEST.csv`、`release/TEST_LOGS/`、`release/SCREENSHOTS/`、`release/REVIEW_INDEX.md`、`release/REVIEW_PACK_XX.md`、`release/RELEASE_NOTES.md`。
- 禁止修改：不得在冻结后静默改文件；任何修改必须新建修复任务并重新生成所有哈希。
- 验收命令：`py -3.12 -m resumematrix.cli verify-release`；`py -3.12 -m pytest -q`；`npm run build`；`sha256sum -c release/SHA256SUMS.txt`（Windows 使用 PowerShell 等价命令）。
- 预期证据：源代码文件清单、依赖锁、环境说明、测试日志、截图/演示、SHA-256、Git commit。
- 完成定义：所有文件、日志和哈希相互一致；不宣称终审 PASS，除非另有独立终审判决。
- 失败回退：回到最后一个验收提交；保留旧冻结包和旧哈希，不覆盖历史版本。

## 5. 任务依赖、文件归属与并发规则

### 5.1 文件归属表

| 路径 | 负责人任务 | 说明 |
|---|---|---|
| `contracts/`、`environment/` | T001 | 契约冻结后只允许 ADR 变更 |
| `fixtures/s0/` | T002 | Golden 只读；修改必须有独立证据 |
| `oracle/` | T003 | 独立实现，不依赖生产引擎 |
| `src/resume_engine_s0/` | T003 | S0 最小执行器，后续由 T004 接管 |
| `src/resumematrix/engine/` | T004 | 受限恢复引擎 |
| `src/resumematrix/compare/`、`classifier/` | T005 | 路径比较与分类 |
| `src/resumematrix/witness/` | T006 | 迁移见证 |
| `ui/src/graph-compare/` | T007 | Graph 对照 |
| `ui/src/compatibility-matrix/`、`case-evidence/` | T008 | 矩阵和证据 UI |
| `src/resumematrix/repository/`、`migrations/` | T009 | SQLite |
| `src/resumematrix/cli/`、`report/` | T010 | 批处理和报告 |
| `tests/regression/`、`artifacts/verification/` | T011 | 全量回归 |
| `docs/`、依赖与许可证文件 | T012 | 合规和运行文档 |
| `review/` | T013 | 独立审查 |
| `release/` | T014 | 冻结发布 |

### 5.2 并发与合并

- 默认严格按依赖顺序串行。
- 不允许两个 Agent 同时修改同一文件。
- 每个任务使用独立 Git 分支或工作树。
- 施工 Agent 完成后提交 commit 和交接包；Muse 先运行验收命令，再决定是否合并。
- 审查者使用不同模型平台/独立会话；不得由原构建会话自审。
- Muse 不编写业务代码，只调度、运行门禁、核对哈希和归档。

## 6. 模型工种分配建议

不指定模型名称、额度或账号。Muse 根据自己已经实测可用的免费模型平台清单选择。

| 工种 | 适用任务 | 要求 |
|---|---|---|
| 契约/数据建模 | T001–T002 | 擅长严格 JSON Schema、边界条件和 fixture 设计 |
| Python 算法实现 | T003–T006、T009–T012 | 能写确定性代码、测试和可复现命令 |
| TypeScript/UI | T007–T008 | 能按 API 契约实现可视化，不改后端逻辑 |
| CLI/集成 | T010、T014 | 能处理跨模块集成、退出码、打包和哈希 |
| 独立审查 | T013 | 尽可能使用与构建者不同的模型和全新会话 |

每个任务包必须附：`TASK_ID`、目标、输入、输出路径、禁止修改文件、验收命令、预期证据、完成定义、失败回退。模型平台的实际选择由 Muse 负责，不在本规格虚构。

## 7. 工作区布局

```text
P019-resumematrix/
├── README.md
├── pyproject.toml
├── package.json
├── package-lock.json
├── contracts/
├── environment/
├── fixtures/
│   └── s0/
├── oracle/
│   └── reference_oracle/
├── src/
│   └── resumematrix/
│       ├── engine/
│       ├── compare/
│       ├── classifier/
│       ├── witness/
│       ├── repository/
│       ├── api/
│       ├── cli/
│       └── report/
├── src/resume_engine_s0/
├── ui/
│   └── src/
│       ├── graph-compare/
│       ├── compatibility-matrix/
│       └── case-evidence/
├── tests/
│   ├── contracts/
│   ├── fixtures/
│   ├── s0/
│   ├── engine/
│   ├── compare/
│   ├── classifier/
│   ├── witness/
│   ├── repository/
│   ├── cli/
│   ├── security/
│   └── regression/
├── artifacts/
│   ├── s0/
│   └── verification/
├── docs/
├── review/
└── release/
```

## 8. 接口契约与集成顺序

### 8.1 核心接口

- `validate_contract(bundle) -> ContractReport`
- `generate_checkpoint_fixtures(seed, count=24) -> FixtureManifest`
- `generate_mutation_matrix(checkpoints, mutation_classes=6) -> MutationCases`
- `reference_oracle.resume_old(checkpoint, old_graph) -> ReferenceTrace`
- `resume_engine.resume_new(checkpoint_copy, new_graph, migration=None) -> ResumeTrace`
- `compare_traces(reference, actual) -> PathDiff`
- `classify_case(diff, contract) -> CompatibilityResult`
- `build_minimal_witness(diff, contract) -> MigrationWitness`
- `run_matrix(bundle) -> CompatibilityMatrix`
- `canonicalize_result(result) -> bytes`
- `sha256(canonical_bytes) -> hex_digest`

### 8.2 集成顺序

1. T001 冻结契约。
2. T002 冻结 fixture 和预期标签。
3. T003 独立 Oracle 与最小执行器通过 S0。
4. T004–T006 接管并扩展核心逻辑。
5. T007–T008 UI 只消费稳定 JSON 接口。
6. T009–T010 接入持久化、CLI 和报告。
7. T011–T012 全量验证与合规。
8. T013 独立审查。
9. T014 修复整合并冻结。

接口变更必须更新契约版本、测试和交接包；禁止 UI 私自推断后端分类。

## 9. 测试与审查策略

### 9.1 测试分层

- 契约测试：Schema、必需字段、枚举、非法输入。
- Golden 测试：24 checkpoint、144 变更案例、24 controls。
- Oracle 独立性测试：禁止导入生产引擎；对照固定预期路径。
- 路径测试：节点路由、状态读写、待执行工具和参数。
- 迁移见证测试：最小性、前置条件、临时副本验证、原件不变。
- UI E2E：矩阵单元格打开、路径定位、筛选、报告导出。
- 数据库测试：保存、查询、删除、迁移。
- 确定性测试：100 次同输入输出同 SHA-256。
- 安全测试：回环绑定、路径穿越、输入大小、深度限制、无任意代码执行。
- 许可证检查：依赖锁、许可证清单、第三方声明。

### 9.2 S0 门禁命令

Windows PowerShell（首选）：

```powershell
py -3.12 -m pytest -q tests/contracts
py -3.12 -m pytest -q tests/fixtures
py -3.12 -m pytest -q tests/s0
py -3.12 -m resumematrix.cli validate-fixtures --path fixtures/s0
py -3.12 -m resumematrix.cli verify-s0
py -3.12 -m resumematrix.cli repeat-s0 --runs 100
```

Linux/macOS 等价命令将 `py -3.12` 替换为 `python3.12`。具体命令必须由 T001 冻结，并在 T003 实现。

### 9.3 全项目门禁命令

```powershell
py -3.12 -m pytest -q
npm ci
npm run test -- --run
npm run build
py -3.12 -m resumematrix.cli verify-release
py -3.12 -m resumematrix.cli repeat-s0 --runs 100
```

依赖安装需要时可使用已缓存包；产品运行本身不得联网。若某条命令因环境不支持而调整，必须记录实际命令、退出码和环境，不得只贴“PASS”。

### 9.4 独立审查要求

- 审查覆盖：契约、fixture 标签、Oracle、生产引擎、路径比较、分类器、迁移见证、SQLite、API、UI、测试和打包脚本。
- 至少检查一次 Oracle 是否错误复用生产代码或生产输出。
- 至少检查一次是否存在静默状态丢失、错误恢复节点或待执行工具误路由。
- 所有 P0/P1 必须修复并复审。
- P2 可延期，但必须登记影响和复现方法。

## 10. 文件交接格式

每个任务完成后必须交付：

```text
TASK_HANDOFF/
├── TASK_ID.txt
├── SUMMARY.md
├── CHANGED_FILES.txt
├── COMMIT.txt
├── TEST_COMMANDS.txt
├── TEST_LOGS/
├── EVIDENCE/
├── SHA256SUMS.txt
├── KNOWN_LIMITATIONS.md
└── ROLLBACK.md
```

`SUMMARY.md` 至少包含目标、实现内容、未完成项、实际测试命令和退出码。`CHANGED_FILES.txt` 列出每个文件的相对路径和字节数。`SHA256SUMS.txt` 对交接文件逐项计算。没有实际运行的测试必须标记 `NOT_RUN`，不得写 PASS。

## 11. 风险分级与处置

| 风险 | 级别 | 触发条件 | 处置 |
|---|---|---|---|
| 受限 Graph 无法表达真实暂停语义 | 高 | Oracle 与实际路径无法建立共同语义合同 | 收窄支持范围；S0 不通过则 STOP |
| Oracle 与生产引擎共享实现 | 高 | Oracle import 生产模块或复用其结果 | 拆分实现；独立审查；S0 阻断 |
| 只做 JSON Schema Diff | 高 | 无暂停位置、路由或工具比较 | 按冻结停止条件停止独立方向 |
| 迁移见证误导 | 高 | 见证应用后路径不等价或状态丢失 | fail-closed，标记不兼容 |
| 未知动态行为被误判兼容 | 高 | 出现不支持节点或外部状态 | 返回 `UNVERIFIABLE` |
| UI 结果与后端不一致 | 中 | 显示计数或路径与 API 不同 | 以可复现 API 输出为准，修复 UI |
| 本地数据库残留 | 中 | 删除工作区后数据仍存在 | 修复级联删除和文件清理 |
| 依赖许可证不兼容 | 中 | 锁文件依赖许可证不允许分发 | 替换依赖并记录 ADR |
| 性能超出预期 | 低/中 | 168 案例批处理过慢 | 先定位算法复杂度，不提前做大规模优化 |

## 12. 交付结构与发布清单

### 12.1 最终工作区交付结构

```text
P019-resumematrix/
├── 00_spec/
│   ├── PROJECT_BOOK.md
│   ├── PROJECT_BOOK.docx
│   ├── IMPLEMENTATION_PLAN.md
│   └── IMPLEMENTATION_PLAN.docx
├── 01_source/
├── 02_tests/
├── 03_evidence/
│   ├── s0/
│   ├── regression/
│   ├── determinism/
│   └── screenshots/
├── 04_review/
│   ├── REVIEW_INDEX.md
│   └── REVIEW_PACK_XX.md
├── 05_release/
│   ├── source.zip
│   ├── dist.zip
│   ├── FILE_MANIFEST.csv
│   ├── SHA256SUMS.txt
│   ├── TEST_LOGS/
│   ├── SCREENSHOTS/
│   ├── RELEASE_NOTES.md
│   └── THIRD_PARTY_NOTICES.md
└── 06_handoffs/
    ├── T001/
    └── ...
```

### 12.2 发布清单

- [ ] 源代码完整，无临时密钥、真实会话或私人数据。
- [ ] Python 依赖声明与 lockfile 齐全。
- [ ] Node 依赖声明与 package-lock 齐全。
- [ ] 环境与运行指南齐全，Windows 优先并说明其他系统差异。
- [ ] 24 个 checkpoint、144 个变更案例、24 个控制案例齐全。
- [ ] 独立 Python Reference Oracle 源码和测试齐全。
- [ ] S0 原始日志、指标、100 次 SHA-256 证据齐全。
- [ ] 全量测试日志、退出码、截图/演示齐全。
- [ ] `REVIEW_INDEX.md` 和 `REVIEW_PACK_XX.md` 覆盖关键源码。
- [ ] 源码文件清单、字节数、SHA-256 与最终 ZIP 对应。
- [ ] Git commit 与发布包对应。
- [ ] `USER_VALUE_NOT_MEASURED` 明确保留。
- [ ] 未把 S0 PASS 写成产品终审 PASS。
- [ ] 未把规格准备写成 GO 或施工完成。

## 13. 版本、哈希与归档命令

Windows PowerShell：

```powershell
Get-ChildItem -Recurse -File | Sort-Object FullName |
  ForEach-Object {
    $h = Get-FileHash $_.FullName -Algorithm SHA256
    "{0}  {1}  {2}" -f $h.Hash.ToLower(), $_.Length, $_.FullName
  } | Set-Content SHA256SUMS.txt
```

Linux：

```bash
find . -type f -print0 | sort -z | xargs -0 sha256sum
```

发布冻结时必须重新从最终工作树生成 manifest 和哈希；不得沿用旧工作区哈希。Google Drive 归档由 Muse 在后续收到明确指令后执行，本计划不在当前规格阶段创建文件夹或上传文件。

## 14. 最终阶段门槛

- S0 PASS：仅表示核心技术路径可行，解除 T004–T014 的技术阻断；不等于最终发布。
- S1–S4 PASS：表示核心功能、UI、持久化、验证和合规达到计划要求；不等于独立终审 PASS。
- S5 完成：形成可审查的冻结交付物，等待独立终审。
- 最终产品只有在独立终审取得 `FINAL_VERDICT: PASS` 后，才可登记 ACCEPTED。

**当前状态：方向已锁定；规格文件已准备；S0 尚未执行；GO 未宣布；施工未启动。**
