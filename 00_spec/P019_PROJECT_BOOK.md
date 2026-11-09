# P019 项目书：ResumeMatrix「续程矩阵」

> 版本：1.0.0  
> 项目编号：P019  
> 项目类型：纯软件、本地优先、Agent Harness 跨版本恢复兼容性验证工具  
> 规格状态：SPECIFICATION_PREPARED；方向已锁定；本次不宣布 GO、不授权施工  
> 日期：2026-11-08  
> 核心约束：0 名真人参与；全程合成数据、确定性算法、独立 Python Reference Oracle 与自动化断言

---

## 0. 执行摘要

ResumeMatrix「续程矩阵」解决一个具体工程问题：维护长期运行的 AI Coding Agent 或 Research Agent 的工程师，修改 Harness 的节点、状态字段或工具定义后，第二天恢复昨天暂停的任务时，无法仅凭新版本能够启动、JSON 能够反序列化或新任务测试通过，判断旧任务是否仍能沿正确路径继续。

产品不创建 Agent、不执行真实 Agent 任务、不替代任何框架的 checkpoint 系统。它接收受限的 Agent Graph JSON、状态 Schema、Tool Contract 和合成 checkpoint，构造旧版本预期恢复路径，再让新版本的受限确定性执行器恢复同一份合成 checkpoint；随后逐项比较节点路由、状态字段、待执行工具、工具参数及后续执行路径，输出兼容性矩阵和最小迁移见证。

项目核心规格冻结如下：

- 24 个合成 checkpoint，覆盖不同暂停位置。
- 每个 checkpoint 分别应用 6 类变更：节点改名、节点删除、状态键改名、字段类型收窄、工具名变化、待执行工具参数变化。
- 核心矩阵为 24 × 6 = 144 个变更案例，另有 24 个未变更控制案例。
- 使用独立 Python Reference Oracle，对照旧版预期恢复路径与新版实际恢复路径。
- 生成兼容性矩阵；对需要迁移的案例给出最小迁移见证。
- 对规范化结果执行 100 次重复运行，SHA-256 必须完全一致。
- S0 硬门：已知不兼容 checkpoint 检出率 100%；静默状态丢失 0；错误恢复节点 0；正常 checkpoint 误阻断率 ≤5%；100 次运行输出 SHA-256 完全一致。
- 停止条件：**如果最终只能做到 JSON Schema Diff，而无法检查暂停位置、恢复路由及待执行工具，则停止独立产品方向。**

本项目不证明 AGI，也不证明无限递归自我改进。它只验证明确声明的受限工作流契约中的跨版本恢复性质。

## 1. 定位、用户价值与边界

### 1.1 产品定位

面向维护长期运行 Agent Harness 的工程师，提供一个本地兼容性实验室：在 Harness 版本升级前，批量重放旧版本暂停任务，检查新版是否能够正确接管，并指出不能安全恢复的具体原因及最小迁移要求。

一句话定位：**把“旧任务大概还能恢复”变成可复现、可核对的跨版本恢复兼容性报告。**

### 1.2 目标用户

主要用户是维护长期运行的 AI Coding Agent 或 Research Agent 的独立工程师，以及负责 Harness 版本升级的技术负责人。

典型身份与工作内容：

- 自己维护 Agent Graph、状态字段和工具契约。
- 使用暂停、人工审批、工具等待或长任务 checkpoint。
- 经常修改 Harness 的控制流、节点标识、状态结构或工具签名。
- 需要在升级前确认旧任务能否续接，而不是只确认新任务能否启动。

### 1.3 使用场景

工程师在 Windows 或 Linux 桌面虚拟机中修改 Harness：例如重命名节点、删除旧节点、调整状态字段类型或更改工具参数。旧版本上已经存在若干暂停任务。升级前，工程师将旧版与新版的受限 Graph JSON、State Schema、Tool Contract 放入 ResumeMatrix 工作区，运行合成 checkpoint 兼容性测试，查看每个暂停位置的预期路径与新版路径差异。

MVP 不读取工程师真实会话，不导入真实框架的生产 checkpoint，不连接真实 Agent 或工具服务。所有示例均由产品的合成 fixture 生成器创建。

### 1.4 痛点、频率、强度与当前替代办法

| 字段 | 规格 |
|---|---|
| 发生频率 | 每次 Harness 升级都可能发生；构思假设为每周 1–3 次 |
| 痛点强度 | 4/5（构思假设，非真人调查结果） |
| 每次代价 | 排查约 30–120 分钟；严重时需手动修复状态或重跑任务 |
| 当前 workaround | 测试新版本全新任务、检查 JSON Schema、手动恢复旧 checkpoint |
| workaround 不足 | 新任务通过不代表旧任务能正确续接；JSON 可反序列化不代表恢复节点、状态和待执行工具仍然正确 |
| 不解决的后果 | 状态静默丢失、错误节点恢复、待执行工具失效、任务重复或无法继续；问题可能在升级后才暴露 |

以上频率、强度和时间代价均为构思假设，不是已测量用户数据。

### 1.5 用户价值状态

**USER_VALUE_NOT_MEASURED**

本项目没有真人访谈、试用、评审或对照实验。合成 checkpoint、确定性执行器和独立 Oracle 能证明预先定义的恢复契约是否成立，但不能证明中文用户的实际采用意愿、长期留存、真实节省时间或商业价值。不得将自动化测试通过率改写为用户价值已经验证。

### 1.6 目标与非目标

**目标**

1. 定义一个小而明确的 Agent Graph JSON、State Schema、Tool Contract 和 Checkpoint JSON 契约。
2. 生成 24 个不同暂停位置的旧版本合成 checkpoint。
3. 对每个 checkpoint 应用六类 Harness 变更，形成 144 个变更案例。
4. 用独立 Python Reference Oracle 计算旧版预期恢复路径。
5. 用新版确定性执行器计算新版实际恢复路径。
6. 比较节点路由、状态读取与写入、待执行工具和参数、终态及语义路径。
7. 输出兼容性矩阵、逐案例证据和最小迁移见证。
8. 通过本地 SQLite 保存合成工作区和运行报告；支持 JSON、Markdown 导出。
9. 在固定输入下重复运行 100 次，验证 SHA-256 完全一致。

**非目标**

- 不创建、托管或运行通用 Agent。
- 不替代 LangGraph、OpenAI Agents SDK 或其他框架的 checkpoint、状态存储和恢复系统。
- 不执行任意 Python、JavaScript、Shell 或用户代码。
- 不连接真实模型、真实工具、真实 MCP 服务或外部 API。
- 不读取真实用户会话、生产 checkpoint、凭据、聊天记录或私人文件。
- 不提供自动修改生产 checkpoint 或自动写回用户 Harness 的能力。
- 不评价 Agent 回答质量、推理能力、任务得分或 AGI 能力。
- 不实现通用 JSON Schema Diff 工具；单纯字段差异不构成本项目交付。
- 不支持任意动态 Python 控制流、任意第三方运行时或未声明的外部状态。

### 1.7 历史去重边界（仅用于排除，不构成本项目机制）

以下名称只作为历史项目排除标识；此处不描述、不实现、不引用其正式机制，也不将其纳入本项目功能、模块、算法或验收指标：

- P015 ConsentReplay：仅作历史排除标识，不属于本项目机制。
- P016 AskBridge：仅作历史排除标识，不属于本项目机制。
- P017 FrameShift（含被取代的 RefreshRace）：仅作历史排除标识，不属于本项目机制。
- P018 DualChannel：仅作历史排除标识，不属于本项目机制。

### 1.8 设计假设与支持边界

- 只处理 `resumematrix/v1` 受限契约。
- Graph 必须显式声明节点、边、稳定语义标识和允许的状态读写。
- State Schema 只支持项目冻结的 JSON Schema 子集。
- Tool Contract 必须显式声明工具名、稳定 `operation_id`、参数 Schema 和确定性 Mock 结果。
- Checkpoint 必须显式声明版本、暂停节点、已完成路径、状态快照和待执行动作。
- 条件分支只允许由 checkpoint 中已存在的确定性状态值决定；不调用模型判断。
- 所有工具均为 Mock Tool，不执行真实外部副作用。
- 未声明语义或不支持的构造必须返回 `UNVERIFIABLE`，不得猜测兼容。

## 2. 用户流程

1. **创建本地工作区**：应用生成新的空工作区和 SQLite 数据库记录。
2. **生成或导入合成契约**：选择示例 Graph、State Schema、Tool Contract；MVP 只接受产品生成的合成 fixture 包或符合规范的合成 JSON，不接受真实生产会话。
3. **生成旧版暂停状态**：生成 24 个 checkpoint，覆盖四类 Graph 模板与六种暂停位置。
4. **生成版本变更**：对每个 checkpoint 依次应用六类变更，得到 144 个案例，并附带独立冻结的预期分类。
5. **执行对照**：Python Oracle 计算旧版预期恢复路径；生产执行器在新版契约下运行合成 checkpoint 或隔离副本。
6. **查看矩阵**：按 checkpoint、暂停位置、变更类别和结果分类过滤。
7. **查看证据**：对比旧版预期路径、新版实际路径、状态字段变化、待执行工具差异和阻断原因。
8. **查看迁移见证**：对 `MIGRATION_REQUIRED` 案例展示最小映射建议；只在临时合成副本上验证，不写回原 checkpoint。
9. **导出报告**：导出 JSON/Markdown 兼容性矩阵、Oracle 对照结果、迁移见证和运行哈希。
10. **删除工作区**：用户可删除本地工作区及其合成数据。

## 3. 功能需求

| ID | 功能需求 | 验收要点 |
|---|---|---|
| FR-01 | 契约管理 | 可创建、校验和版本化 Graph JSON、State Schema、Tool Contract |
| FR-02 | 合成 checkpoint 生成 | 生成 24 个不同暂停位置的旧版 checkpoint，ID 稳定、内容可复现 |
| FR-03 | 六类变更生成 | 节点改名、节点删除、状态键改名、字段类型收窄、工具名变化、待执行工具参数变化 |
| FR-04 | 变更矩阵 | 24 × 6 = 144 个变更案例，另有 24 个未变更控制案例 |
| FR-05 | 旧版预期路径 | 独立 Python Reference Oracle 根据旧 Graph 与 checkpoint 计算语义路径 |
| FR-06 | 新版实际路径 | 新版确定性执行器根据新 Graph 和合成 checkpoint 计算实际路径 |
| FR-07 | 兼容性分类 | 输出 `COMPATIBLE`、`MIGRATION_REQUIRED`、`INCOMPATIBLE`、`UNVERIFIABLE` |
| FR-08 | 路径和状态比较 | 比较节点路由、状态读写、待执行工具、参数、终态和语义轨迹 |
| FR-09 | 最小迁移见证 | 输出最小且有证据的映射操作；只在临时副本验证，不自动修改真实状态 |
| FR-10 | 可视化 | 并排显示旧版/新版图、暂停点、路径差异和兼容性矩阵 |
| FR-11 | 本地持久化 | SQLite 保存工作区、fixture、运行、矩阵和见证；支持删除 |
| FR-12 | 报告与复现 | JSON/Markdown 导出；100 次重复运行哈希一致 |

### 3.1 兼容性分类语义

- `COMPATIBLE`：无需迁移即可在新版本中沿语义等价路径恢复。
- `MIGRATION_REQUIRED`：检测到结构变化，但存在明确、有限、可验证的迁移见证；仅在临时合成副本上应用并验证。
- `INCOMPATIBLE`：无法在不丢失状态、不改变语义或不误调用工具的前提下恢复；必须阻断。
- `UNVERIFIABLE`：缺少必要契约或遇到不支持的动态行为；按 fail-closed 处理，不得报告为兼容。

## 4. 完整 UI 与交互设计

### 4.1 页面结构

1. **工作区首页**：显示工作区名称、契约版本、最近运行、fixture 数量和最近一次运行哈希。
2. **契约编辑/检查页**：三个并列面板：Agent Graph、State Schema、Tool Contract；显示 Schema 校验结果和缺失语义字段。
3. **Checkpoint 浏览页**：24 个 checkpoint 列表；筛选暂停位置、图模板、状态版本；点击后显示暂停节点、已完成路径、状态快照和待执行动作。
4. **版本对照页**：旧版 Graph 与新版 Graph 并排；节点变化用稳定颜色区分；选中 checkpoint 后在两张图上同步标记暂停点和恢复路径。
5. **兼容性矩阵页**：24 行 checkpoint × 6 列变更类别；每个单元格显示分类、证据数量和见证入口；顶部显示通过、需迁移、不兼容、不可验证数量。
6. **案例证据页**：上方显示旧版预期路径与新版实际路径；中间显示状态字段差异和工具调用差异；下方显示分类原因、最早分叉点和迁移见证。
7. **报告页**：显示 S0 指标、Oracle 对照、误阻断统计、静默状态丢失数、错误恢复节点数及 100 次哈希。
8. **设置与数据页**：显示本地数据目录、数据库大小、导出和删除工作区操作；不提供遥测开关，因为默认不采集遥测。

### 4.2 关键交互规则

- 用户必须先选择旧版与新版契约，再运行矩阵。
- 不支持的 Graph 节点或动态表达式在运行前标记为 `UNVERIFIABLE`。
- 点击矩阵单元格必须打开该案例的实际证据，不允许只有颜色而没有解释。
- `MIGRATION_REQUIRED` 必须展示迁移前后差异及临时副本验证结果。
- `INCOMPATIBLE` 必须显示阻断原因和最小反例。
- 不允许一键覆盖原 checkpoint；任何迁移演示只作用于不可变合成副本。
- 报告必须标记测试模型范围，不得把受限 DSL 的结论扩大为任意框架结论。

### 4.3 视觉设计

采用工程实验室风格，重点展示结构关系而不是装饰动画：

- 旧版 Graph：左侧；新版 Graph：右侧。
- 暂停点：高亮节点；已完成路径与待执行路径使用不同线型。
- 路径分叉：在第一个语义差异处显示醒目标记。
- 状态变化：字段路径级 diff，明确区分缺失、类型变化和值变化。
- 工具变化：显示旧工具名、新工具名、`operation_id`、参数名及参数 Schema 差异。
- 矩阵颜色只表示分类；必须同时提供文字标签和可访问的说明。
- 图形必须可缩放、可键盘聚焦；颜色不是唯一信息通道。

## 5. 技术栈与版本策略

| 层 | 选择 | 版本策略 |
|---|---|---|
| 主运行环境 | Python | `>=3.12,<3.13` |
| 本地服务 | FastAPI + Uvicorn | 使用稳定版本并锁定精确补丁版本 |
| 数据校验 | Pydantic 2.x；受限 JSON Schema 校验 | 通过 lockfile 固定 |
| 数据库 | SQLite | 使用 Python 标准库 `sqlite3` |
| 前端 | React + TypeScript | React 19.x、TypeScript 5.x |
| 前端构建 | Node.js + Vite | Node.js 22 LTS；Vite 稳定版本并锁定 |
| 图形 | 原生 SVG + CSS | 不引入在线图形服务 |
| 哈希 | Python `hashlib` SHA-256 | 标准库 |
| 测试 | pytest、Hypothesis（仅用于确定性属性测试） | 锁定版本；固定 seed |
| 文档/报告 | Markdown、JSON | 本地生成 |

版本策略：S0 首先盘点虚拟机现有 Python、Node、npm 和浏览器版本；在 `pyproject.toml`、`package-lock.json` 中锁定精确依赖版本。不得为了追逐最新版本在施工中途无依据升级。运行时不访问外部服务、不调用模型、不需要 GPU。依赖安装可使用已缓存的免费开源包；发布运行不需要联网。

## 6. 系统架构

### 6.1 逻辑架构

```text
React + TypeScript UI
        |
        | localhost HTTP (127.0.0.1 only)
        v
FastAPI Local Service
        |
        +---- Contract Validator
        |
        +---- Checkpoint Fixture Generator
        |
        +---- Production Resume Engine
        |          |
        |          +---- Restricted Graph Interpreter
        |          +---- State Transition Recorder
        |          +---- Tool Contract Simulator
        |          +---- Path Comparator
        |          +---- Compatibility Classifier
        |          +---- Migration Witness Builder
        |
        +---- SQLite Repository
        |
        +---- JSON / Markdown Exporter

Independent Python Reference Oracle
        |
        +---- Separate implementation; no imports from production engine
        +---- Computes old-version expected resume path
        +---- Cross-checks new-version actual path and expected labels
```

### 6.2 运行边界

- 服务只绑定 `127.0.0.1`，不监听公网网卡。
- UI 与本地服务之间的 HTTP 只用于本机交互，不是外部 API。
- 不发送遥测、分析事件或崩溃报告。
- 生产执行器只解释受限 DSL，不执行任意用户代码。
- 工具调用全部由确定性 Mock Tool 响应，不产生外部副作用。
- Oracle 与生产执行器不得共享路径解释、状态迁移或兼容性分类核心代码。

## 7. 模块划分

| 模块 | 主要职责 | 关键输入 | 关键输出 |
|---|---|---|---|
| `contracts` | Graph、State、Tool、Checkpoint 契约与版本校验 | JSON 契约 | 校验报告 |
| `fixtures` | 生成 24 个 checkpoint 和六类变更 | 固定模板、固定 seed | Golden Fixtures |
| `engine` | 新版受限 Graph 恢复执行 | 新 Graph、checkpoint 副本 | 新版实际路径 |
| `oracle` | 独立计算旧版预期路径 | 旧 Graph、checkpoint | Reference Trace |
| `compare` | 比较两条语义路径 | Oracle Trace、Engine Trace | 差异记录 |
| `classifier` | 兼容性分类 | 差异记录、契约 | 四类结果 |
| `witness` | 生成最小迁移见证 | 结构差异、稳定语义键 | Migration Witness |
| `repository` | SQLite 持久化和查询 | 工作区、运行结果 | 本地记录 |
| `api` | 本地 REST 接口 | UI 请求 | JSON 响应 |
| `ui` | 图形对照、矩阵、证据查看 | API JSON | 交互界面 |
| `report` | 导出报告和哈希清单 | 运行记录 | JSON/Markdown |

## 8. 关键算法、数学与数据假设

### 8.1 旧版预期恢复路径

独立 Python Reference Oracle 读取旧版 Graph、旧版 State Schema 和 checkpoint，从 checkpoint 的暂停位置继续执行，得到语义事件序列：

`node_enter → state_read → state_write → tool_intent → pause/terminal`

Oracle 只处理冻结的受限 DSL。条件分支由 checkpoint 中的固定值决定；工具响应由 Mock Tool Contract 决定。Oracle 不调用生产执行器，不导入生产模块。

### 8.2 新版实际恢复路径

生产 Resume Engine 读取同一 checkpoint 的不可变副本，在新版 Graph、State Schema 和 Tool Contract 下恢复。若需要迁移，只在临时副本上应用已生成的见证，再计算新版路径。

### 8.3 路径等价比较

比较的是语义事件，不比较内部对象地址或执行时间。定义：

- `P_old`：Oracle 得到的旧版预期续程路径。
- `P_new`：生产执行器得到的新版本实际路径。
- `N(P)`：去除非语义字段、按固定规则规范化后的路径。
- `S_old`、`S_new`：对应的语义状态投影。
- `T_old`、`T_new`：待执行工具的稳定操作标识和参数投影。

直接兼容要求：

`N(P_old) = N(P_new)`，`S_old` 与 `S_new` 的受保护字段无静默丢失，且 `T_old` 与 `T_new` 语义一致。

需要迁移时，先生成最小迁移操作集合 `M`，在临时副本上应用后再比较：

`N(P_old) = N(P_new(M))`

若不存在满足约束的 `M`，分类为 `INCOMPATIBLE`。若契约不足以判断，分类为 `UNVERIFIABLE`。

### 8.4 六类变更规则

1. **节点改名**：比较稳定语义键、暂停节点和后续边；若存在显式且唯一的节点映射，可生成迁移见证。
2. **节点删除**：若 checkpoint 仍需进入已删除节点，必须有语义等价替代路径；否则不兼容。
3. **状态键改名**：比较旧键的读写义务、值类型和新键映射；不得静默丢弃旧值。
4. **字段类型收窄**：逐个检查 checkpoint 值是否满足新类型；只有无损转换且满足新约束时才可提出迁移。
5. **工具名变化**：使用稳定 `operation_id` 判断语义身份；工具名变化不能单凭字符串相似推断兼容。
6. **待执行工具参数变化**：检查旧参数是否可映射到新参数；缺少必需参数、丢失参数语义或无法无损转换时必须阻断。

### 8.5 最小迁移见证

见证是可审计的建议，不是自动写回操作。每条见证至少包含：

- `witness_id`
- `checkpoint_id`
- `mutation_class`
- `operation`（例如 `map_node`、`map_state_key`、`cast_state_value`、`map_tool_name`、`map_tool_parameter`）
- `from_path`、`to_path`
- `precondition`
- `evidence`
- `expected_semantic_effect`
- `oracle_validation`
- `status`

见证只允许在临时合成副本上执行。原始 fixture 不可变。

### 8.6 确定性与哈希

- fixture ID、run ID 和排序规则固定。
- 不把墙钟时间、随机 UUID、机器路径或 UI 状态写入 canonical result。
- JSON 规范化：UTF-8、键排序、固定数字表达、固定数组顺序、无非确定性空白。
- 对 `compatibility_matrix.json`、`oracle_comparison.json`、`migration_witnesses.json` 的规范化字节计算 SHA-256。
- 100 次运行必须得到完全相同的 SHA-256。

## 9. 数据结构与接口契约

### 9.1 核心对象

| 对象 | 必需字段 |
|---|---|
| `GraphContract` | `contract_version`、`graph_id`、`graph_version`、`nodes`、`edges`、`entry_node` |
| `GraphNode` | `node_id`、`semantic_key`、`kind`、`reads`、`writes`、`next` |
| `StateSchema` | `schema_version`、`properties`、`required`、受支持类型 |
| `ToolContract` | `tool_name`、`operation_id`、`contract_version`、`parameters_schema`、`mock_result` |
| `Checkpoint` | `checkpoint_id`、`graph_id`、`graph_version`、`state_schema_version`、`paused_at`、`paused_node_id`、`completed_path`、`state`、`pending_action` |
| `MutationCase` | `case_id`、`checkpoint_id`、`mutation_class`、`new_contract_ref`、`expected_class` |
| `ResumeTrace` | `run_id`、`checkpoint_id`、`version`、`events`、`terminal_state` |
| `CompatibilityRow` | `case_id`、`expected_class`、`actual_class`、`old_path_hash`、`new_path_hash`、`state_loss_paths`、`wrong_node`、`witness_id` |
| `MigrationWitness` | 第 8.5 节规定的字段 |

### 9.2 Checkpoint JSON 示例

```json
{
  "contract_version": "resumematrix/v1",
  "checkpoint_id": "CP-G01-P04",
  "graph_id": "G01-linear",
  "graph_version": "1.0.0",
  "state_schema_version": "1.0.0",
  "run_id": "SYNTH-RUN-001",
  "paused_at": "WAITING_TOOL_RESULT",
  "paused_node_id": "tool.lookup",
  "completed_path": ["start", "prepare", "approval.review"],
  "state": {
    "request_id": "REQ-001",
    "approved": true,
    "lookup_key": "synthetic-item-7"
  },
  "pending_action": {
    "kind": "tool_result",
    "tool_name": "lookup",
    "operation_id": "catalog.lookup.v1",
    "parameters": {
      "key": "synthetic-item-7"
    }
  }
}
```

### 9.3 本地接口

| 方法 | 路径 | 用途 |
|---|---|---|
| POST | `/api/workspaces` | 创建本地工作区 |
| GET | `/api/workspaces` | 列出工作区 |
| DELETE | `/api/workspaces/{id}` | 删除工作区及其本地合成数据 |
| POST | `/api/workspaces/{id}/fixtures/generate` | 生成 24 个 checkpoint 与 144 个变更案例 |
| POST | `/api/workspaces/{id}/analyses` | 执行版本兼容分析 |
| GET | `/api/analyses/{id}` | 获取分析摘要 |
| GET | `/api/analyses/{id}/matrix` | 获取兼容性矩阵 |
| GET | `/api/analyses/{id}/cases/{case_id}` | 获取单案例路径与状态证据 |
| GET | `/api/analyses/{id}/witnesses` | 获取迁移见证 |
| GET | `/api/analyses/{id}/export?format=json` | 导出 JSON |
| GET | `/api/analyses/{id}/export?format=markdown` | 导出 Markdown |

所有接口仅在本机回环地址提供服务，不访问外部网络。

### 9.4 SQLite 表

- `workspaces`
- `graph_contracts`
- `state_schemas`
- `tool_contracts`
- `checkpoint_fixtures`
- `mutation_cases`
- `analysis_runs`
- `compatibility_rows`
- `migration_witnesses`
- `artifact_exports`

数据库只保存合成 fixture 和用户主动创建的本地规格数据。删除工作区时级联删除相关记录及导出文件。

## 10. 可复现样本与实验矩阵

### 10.1 24 个基础 checkpoint

使用四种受限 Graph 模板，每种模板生成六个不同暂停位置，共 24 个不同 checkpoint：

- `G01-linear`：顺序任务路径。
- `G02-conditional`：包含确定性条件分支。
- `G03-approval`：包含人工审批状态，但测试只使用预置合成审批值，不要求真人审批。
- `G04-tool-chain`：包含多个 Mock Tool 节点的顺序调用。

六种暂停位置：

1. `BEFORE_NODE`
2. `AFTER_NODE`
3. `WAITING_APPROVAL`
4. `WAITING_TOOL_RESULT`
5. `BEFORE_TOOL_DISPATCH`
6. `AFTER_TOOL_RESULT`

### 10.2 144 个变更案例

每个基础 checkpoint 分别应用以下六类变更，形成 24 × 6 = 144 个案例：

| 变更类别 | 变更内容 | 主要检查点 |
|---|---|---|
| M01 | 节点改名 | 暂停节点映射、后续边和语义路径 |
| M02 | 节点删除 | 是否仍引用被删除节点、是否存在等价替代路径 |
| M03 | 状态键改名 | 旧值是否保留、读写路径是否映射 |
| M04 | 字段类型收窄 | 旧值是否满足新类型、转换是否无损 |
| M05 | 工具名变化 | `operation_id` 是否一致、工具路由是否正确 |
| M06 | 待执行工具参数变化 | 参数映射、必需字段、值语义和 Mock 结果 |

每一类 24 个案例的金标准分布固定为：8 个 `COMPATIBLE`、8 个 `MIGRATION_REQUIRED`、8 个 `INCOMPATIBLE`。六类合计 48 个已知不兼容案例。另设 24 个未变更控制案例。总计 168 个核心样本。

`MIGRATION_REQUIRED` 案例必须生成见证，并只在临时副本上验证迁移后路径。`INCOMPATIBLE` 案例必须阻断。`UNVERIFIABLE` 用于超出受限契约的输入，不得降级为通过。

### 10.3 固定种子与真值

- 所有 fixture 使用固定 seed：`P019-RESUMEMATRIX-S0-2026-01`。
- 生成器版本和输入契约版本写入 fixture manifest。
- 每个案例包含独立预期分类、预期旧路径摘要、受保护状态路径和预期阻断理由。
- Golden 标签不得由生产分类器自动生成；由独立 fixture 定义文件冻结。
- Oracle 不读取生产执行器内部结果来生成预期值。

## 11. 隐私、安全与许可证风险

### 11.1 隐私

- 0 名真人参与者；0 次访谈、试用、评审和对照实验。
- 只使用合成数据；不接触真实用户会话。
- 默认本地优先；SQLite 数据库保存在用户工作区。
- 不发送遥测、日志、崩溃报告或分析数据。
- 提供工作区导出与删除。
- 不收集真实凭据、个人信息或外部服务 token。

### 11.2 安全

- 不执行任意用户代码。
- Graph 只允许受限节点类型和声明式条件。
- Tool 只运行 Mock Tool，不进行网络访问或外部副作用。
- 服务只绑定 `127.0.0.1`。
- 输入 JSON 限制文件大小、嵌套深度、节点数和字符串长度。
- 对路径、文件名和导出位置做目录边界校验，防止路径穿越。
- 对不支持的表达式返回 `UNVERIFIABLE`，不得猜测。
- 迁移只应用于临时副本；原 fixture 不可变。

### 11.3 许可证

- 项目自有代码建议采用 Apache-2.0。
- 只使用许可清晰的免费开源依赖；依赖锁定时生成许可证清单。
- 不复制外部项目代码、专有数据集或论文中的受版权保护样本。
- 所有 Golden Fixtures 均自行合成。
- 发布包附 `LICENSE`、`THIRD_PARTY_NOTICES.md`、SBOM 或等价依赖清单。
- 具体依赖许可证在 T012 复核；如出现不兼容许可证，替换依赖并记录 ADR。

## 12. 验证指标与验收门槛

### 12.1 S0 硬门（仅 T001–T003）

S0 是技术可行性硬门，不是产品最终验收。S0 未通过，T004–T014 不得启动。

| 指标 | 硬门 |
|---|---:|
| 已知不兼容 checkpoint 检出率 | 100%（48/48） |
| 静默状态丢失 | 0 |
| 错误恢复节点 | 0 |
| 正常 checkpoint 误阻断率 | ≤5%（以 24 个未变更控制和 48 个预期兼容变更案例为分母） |
| 100 次重复运行输出 SHA-256 | 完全一致 |

同时必须证明：

- 24 个合成 checkpoint 与六类变更的 144 个案例能够完整生成。
- 独立 Python Reference Oracle 能计算旧版预期恢复路径。
- 新版实际路径能够被独立采集并比较。
- 对 `MIGRATION_REQUIRED` 案例能生成可验证的最小迁移见证。
- 对 `INCOMPATIBLE` 案例能够阻断并给出可复核反例。
- 所有测试不调用 LLM、外部 API、GPU，不接触真实会话。

S0 PASS 只解除技术阻断，不自动等同于产品发布 PASS，也不自动授权下一阶段；后续任务仍由 Muse 按用户指令调度。

### 12.2 全项目验收指标

| 指标 | 目标 |
|---|---:|
| 144 个变更案例执行完整率 | 100% |
| 24 个控制案例执行完整率 | 100% |
| 已知不兼容检出率 | 100% |
| 静默状态丢失 | 0 |
| 错误恢复节点 | 0 |
| 正常 checkpoint 误阻断率 | ≤5% |
| 迁移见证 Oracle 验证通过率 | 100%（对所有标记为可迁移的金标准案例） |
| 重复运行哈希一致率 | 100/100 |
| 未支持构造的错误放行 | 0 |
| 真实用户会话读取 | 0 |

### 12.3 停止条件（冻结原文）

**如果最终只能做到 JSON Schema Diff，而无法检查暂停位置、恢复路由及待执行工具，则停止独立产品方向。**

其他停止条件：

- 独立 Oracle 无法与生产执行器分离实现或无法建立独立真值。
- 无法稳定生成 24 个不同暂停位置的 checkpoint。
- 无法对待执行工具及其参数建立确定性语义比较。
- S0 任一硬门失败且修复后仍不能复现通过。
- 需要调用真实模型或读取真实会话才能完成核心验证。

## 13. 样例输入与输出

### 13.1 样例输入

```json
{
  "checkpoint_id": "CP-G01-P04",
  "old_graph_version": "1.0.0",
  "new_graph_version": "1.1.0",
  "paused_node_id": "tool.lookup",
  "mutation_class": "M05_TOOL_NAME_CHANGE",
  "old_tool": {
    "tool_name": "lookup",
    "operation_id": "catalog.lookup.v1"
  },
  "new_tool": {
    "tool_name": "find_item",
    "operation_id": "catalog.lookup.v1"
  }
}
```

### 13.2 样例输出

```json
{
  "case_id": "CASE-CP-G01-P04-M05",
  "classification": "MIGRATION_REQUIRED",
  "old_expected_path": [
    "tool.lookup",
    "task.finalize",
    "terminal"
  ],
  "new_actual_path_after_witness": [
    "tool.find_item",
    "task.finalize",
    "terminal"
  ],
  "state_loss_paths": [],
  "wrong_recovery_node": false,
  "migration_witness": {
    "operation": "map_tool_name",
    "from": "lookup",
    "to": "find_item",
    "operation_id": "catalog.lookup.v1",
    "validated_on_synthetic_copy": true
  },
  "result": "PASS_WITH_MIGRATION"
}
```

以上为接口形态示例，不代表产品已经运行或测试通过。

## 14. 最终产物与参考资料

### 14.1 项目规格产物

- `PROJECT_BOOK.md`
- `PROJECT_BOOK.docx`
- `IMPLEMENTATION_PLAN.md`
- `IMPLEMENTATION_PLAN.docx`
- `SPEC_BUNDLE.zip`
- `SPEC_SHA256SUMS.txt`

以上为规格交付物，不是源代码发布包，也不代表项目 GO 或施工完成。

### 14.2 施工后预期产物

- 可运行本地 Web 应用与 CLI。
- 受限 Graph/State/Tool Contract 样例。
- 24 个合成 checkpoint 与 144 个变更案例。
- 独立 Python Reference Oracle。
- 兼容性矩阵、路径差异和最小迁移见证。
- 自动化测试、S0 日志、100 次哈希报告。
- 用户运行指南、依赖锁文件、许可证清单。
- 源码清单、SHA-256 清单、截图/演示、`REVIEW_INDEX.md` 和分批 `REVIEW_PACK_XX.md`。
- 可复现发布包和版本/提交哈希。

### 14.3 参考网址

以下资料来自构思阶段的研究线索；它们是问题依据和设计参考，不代表本项目已经验证与所有版本兼容。实施时应重新核对具体版本和文档。

1. LangGraph Graph Migrations：  
   https://github.com/langchain-ai/docs/blob/main/src/oss/langgraph/graph-api.mdx
2. OpenAI Agents SDK RunState：  
   https://openai.github.io/openai-agents-python/ref/run_state/
3. OpenAI Agents SDK Sandbox Guide：  
   https://openai.github.io/openai-agents-python/sandbox/guide/
4. Claude Code Issue #108115：  
   https://github.com/anthropics/claude-code/issues/108115
5. OpenAI Codex Issue #19197：  
   https://github.com/openai/codex/issues/19197
6. Claude Code Issue #68619：  
   https://github.com/anthropics/claude-code/issues/68619
7. Claude Code Issue #68430：  
   https://github.com/anthropics/claude-code/issues/68430
8. GaryTang32/RSI（竞品边界参考）：  
   https://github.com/GaryTang32/RSI
9. Infini-AI-Lab/hermit（竞品边界参考）：  
   https://github.com/Infini-AI-Lab/hermit
10. Recursive Harness Self-Improvement：  
    https://arxiv.org/abs/2607.15524
11. RRSI：  
    https://arxiv.org/abs/2609.24972
12. Beneath the Surface: What We Overlook When We Talk About Agent Evolution：  
    https://arxiv.org/abs/2611.07624

---

**规格结论：** P019 ResumeMatrix 的方向、边界、数据合同、算法、S0 硬门和实施接口已形成规格。当前状态仍为 `SPECIFICATION_PREPARED / GO_NOT_DECLARED / NOT_IMPLEMENTED`。