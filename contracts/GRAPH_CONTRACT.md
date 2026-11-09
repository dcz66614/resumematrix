# Graph 契约（Graph Contract）— resumematrix/v1

> 契约标识：`resumematrix/v1` · 契约版本：`1.0.0` · 状态：已冻结（T001）
> 机器可读 Schema：`GRAPH_SCHEMA.json`（JSON Schema draft 2020-12）
> 依据：项目书 §1.8、§8.1、§9.1、§10.1；实施计划 §4 T001。

## 1. 定位

Graph 契约描述一个**受限的、声明式的** Agent Graph：显式节点、
显式边、稳定语义标识、以及每个节点允许的状态读写。
它不描述任意 Python 控制流、不执行任意代码、不调用模型。
任何超出本契约的构造，执行器必须返回 `UNVERIFIABLE`，不得猜测。

## 2. 对象与必需字段

### 2.1 GraphContract

| 字段 | 类型 | 必需 | 说明 |
|---|---|---|---|
| `contract_version` | string | 是 | 恒为 `resumematrix/v1` |
| `graph_id` | string | 是 | 稳定图标识，模式 `^[A-Za-z][A-Za-z0-9_-]{0,63}$` |
| `graph_version` | string | 是 | 语义版本 `MAJOR.MINOR.PATCH` |
| `nodes` | array | 是 | 1–64 个 `GraphNode` |
| `edges` | array | 是 | 0–128 条 `GraphEdge` |
| `entry_node` | string | 是 | 入口 `node_id`，必须是已声明节点 |

### 2.2 GraphNode

| 字段 | 类型 | 必需 | 说明 |
|---|---|---|---|
| `node_id` | string | 是 | 节点唯一标识，模式 `^[a-z][a-z0-9_.-]{0,63}$`；图内唯一 |
| `semantic_key` | string | 是 | 稳定语义标识；改名（M01）后不变，是节点身份的依据 |
| `kind` | string | 是 | 枚举见 §3 |
| `reads` | string[] | 是 | 允许读取的状态键（≤32，去重；须在 State Schema 中声明） |
| `writes` | string[] | 是 | 允许写入的状态键（≤32，去重；须在 State Schema 中声明） |
| `next` | string \| null | 是 | 默认后继 `node_id`；`terminal` 必须为 `null` |
| `branches` | object | 否 | 仅 `conditional` 可用：`{"true": node_id, "false": node_id}` |

### 2.3 GraphEdge

| 字段 | 类型 | 必需 | 说明 |
|---|---|---|---|
| `from` | string | 是 | 源 `node_id`，必须是已声明节点 |
| `to` | string | 是 | 目标 `node_id`，必须是已声明节点 |
| `condition` | string \| null | 否 | 枚举 `"true"` / `"false"` / `null`；`null`（或缺省）为无条件边 |

## 3. 枚举

节点 `kind`（仅此六种，多一种即不支持）：

| kind | 含义 |
|---|---|
| `start` | 入口节点；每图恰好一个 |
| `task` | 确定性任务步骤（无工具调用） |
| `conditional` | 确定性条件分支；分支由 checkpoint 中已有的状态值决定，不调用模型 |
| `approval` | 人工审批状态；测试只用预置合成审批值，不要求真人审批 |
| `tool` | 调用一个 Mock Tool 的步骤 |
| `terminal` | 终点；`next` 必须为 `null`，每图至少一个 |

## 4. 四种冻结模板

| 模板 | `graph_id` | 结构 |
|---|---|---|
| G01-linear | `G01-linear` | 顺序任务路径：`start → prepare → tool.lookup → task.finalize → terminal` |
| G02-conditional | `G02-conditional` | 含确定性条件分支：`check.approved` 按 `approved` 分支到 `task.go` 或 `terminal` |
| G03-approval | `G03-approval` | 含审批节点：`start → approval.review → task.finalize → terminal` |
| G04-tool-chain | `G04-tool-chain` | 多个 Mock Tool 顺序调用：`tool.lookup → tool.enrich → task.finalize` |

每种模板生成六个不同暂停位置的 checkpoint，共 24 个（见
`COMPATIBILITY_ENUMS.json` 的 `pause_positions`）。
新模板需修订本契约并提升版本，不得私自扩展 `graph_id` 含义。

## 5. 语义规则（JSON Schema 表达不了的，校验器必须另行检查）

1. `node_id` 在图内唯一；`semantic_key` 在图内唯一（同一语义步骤
   不得出现两次）。
2. `entry_node` 必须是 `nodes` 中的 `node_id`。
3. 每条边的 `from` / `to` 必须是已声明节点。
4. 恰好一个 `kind=start` 节点；至少一个 `kind=terminal` 节点。
5. `terminal` 节点的 `next` 必须为 `null`；非终点节点必须有非空
   `next`，或（仅 `conditional`）有 `branches`。
6. `branches` 只允许出现在 `kind=conditional` 的节点上；其键只能是
   `"true"` / `"false"`；其目标必须是已声明节点。
7. `reads` / `writes` 的每个键必须在配对的 State Schema 中声明。
8. 条件分支只允许由 checkpoint 中已存在的确定性状态值决定；
   不调用模型、不读取未声明的外部状态。
9. 节点数 ≤64、边数 ≤128、单节点读写键各 ≤32；超出即拒绝，
   不得截断后继续。

## 6. 有效样例（G01-linear，完整）

```json
{
  "contract_version": "resumematrix/v1",
  "graph_id": "G01-linear",
  "graph_version": "1.0.0",
  "nodes": [
    {"node_id": "start", "semantic_key": "start", "kind": "start",
     "reads": [], "writes": ["request_id"], "next": "prepare"},
    {"node_id": "prepare", "semantic_key": "prepare", "kind": "task",
     "reads": ["request_id"], "writes": ["lookup_key"], "next": "tool.lookup"},
    {"node_id": "tool.lookup", "semantic_key": "lookup", "kind": "tool",
     "reads": ["lookup_key"], "writes": ["lookup_result"], "next": "task.finalize"},
    {"node_id": "task.finalize", "semantic_key": "finalize", "kind": "task",
     "reads": ["lookup_result"], "writes": [], "next": "terminal"},
    {"node_id": "terminal", "semantic_key": "terminal", "kind": "terminal",
     "reads": [], "writes": [], "next": null}
  ],
  "edges": [
    {"from": "start", "to": "prepare"},
    {"from": "prepare", "to": "tool.lookup"},
    {"from": "tool.lookup", "to": "task.finalize"},
    {"from": "task.finalize", "to": "terminal"}
  ],
  "entry_node": "start"
}
```

条件节点样例（G02-conditional 的分支节点）：

```json
{"node_id": "check.approved", "semantic_key": "check-approved",
 "kind": "conditional", "reads": ["approved"], "writes": [], "next": null,
 "branches": {"true": "task.go", "false": "terminal"}}
```

## 7. 无效样例（必须拒绝）

- 缺 `entry_node`；`nodes` 为空；`contract_version` 不是
  `resumematrix/v1`；`graph_version` 不是语义版本（如 `"1.0"`）。
- `kind` 为 `"agent_loop"` 等未枚举值；`node_id` 含大写或空格。
- 两个节点同名 `prepare`；`entry_node` 指向不存在的节点；
  边指向不存在的节点；终点节点 `next` 非空；非终点节点既无
  `next` 又无 `branches`；`task` 节点带有 `branches`。
- 顶层出现 `contract_version` 等六字段之外的字段（`additionalProperties: false`）。
- 节点数 65 个、边数 129 条、单节点 `reads` 33 个（超界即拒绝）。

## 8. 版本规则

`graph_version` 遵循语义版本：节点改名/删除、边变化、读写变化
均须提升版本；`contract_version` 只有在契约本身变化时才变。
Checkpoint 记录的是它暂停时的 `graph_version`，恢复时用新版本
Graph 对照，差异由分类器判定，不得在读取时静默“修正”。
