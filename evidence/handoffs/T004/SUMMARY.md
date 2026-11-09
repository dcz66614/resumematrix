# T004 交接 — 完整受限 Graph / Checkpoint 恢复引擎

- 任务：P019 ResumeMatrix T004（S1），将 S0 最小解释器整理为可复用的受限
  Graph/Checkpoint 执行模块，覆盖四种 Graph 模板和六种暂停位置。
- 日期：2026-11-08（UTC 约 01:51–02:00）。真人参与：0。
- 基线：HEAD 216ba24（S0 PASS），工作树干净开始；完成后一个 commit（见 COMMIT.txt）。
- 模型调用：本次施工未调用任何外部模型（WorkBuddy/Qoder/Copilot 均未使用），
  代码由施工员本地直接编写；Qoder 路线更新（Auto 停用、Qwen3.8-Flash 第一、
  Sonus 仅按需）已收到，与本次工作无关，未使用。

## 目标

按 `IMPLEMENTATION_PLAN.md` §4 T004：输出 `src/resumematrix/engine/`、
`tests/engine/`；不执行任意代码；不支持节点显式返回 `UNVERIFIABLE`；
所有轨迹可复现；每个 pause point 有执行轨迹、受限节点白名单、Mock Tool
调用记录。禁止修改 `oracle/`、`contracts/`、`fixtures/s0/`、`ui/`，
不得改 Golden 标签与 S0 已冻结文件。

## 实现内容

`src/resumematrix/engine/`（新增 5 个文件，stdlib only）：

| 文件 | 内容 |
|---|---|
| `__init__.py` | 公共导出与设计规则说明 |
| `engine.py` | `ResumeEngine` + 与 S0 同签名的 `resume_new(checkpoint, graph, state_schema, tool_contracts, node_tool_ops, recorded_calls=None)`；恢复起点规则（AFTER_* 从后继开始，其余从暂停节点开始）、受保护状态检查、已记录工具调用重验、Graph 步进、终态；`canonical_trace_bytes/sha256` |
| `validation.py` | 冻结白名单校验：6 种节点 kind、6 种暂停位置、7 种状态类型、界限（64 节点/128 边/每节点 32 读写）；`build_whitelist()`；`validate_graph/checkpoint/state_schema/tool_contracts` |
| `values.py` | 确定性冻结子集 Schema 检查（状态值与工具参数） |
| `mock_tools.py` | `MockToolRegistry`：工具只读冻结 `mock_result`，身份是稳定 `operation_id`；每次调用记入 `MockToolCall`（seq、节点、工具名、operation_id、参数、mock 状态/payload、writes） |
| `README.md` | 模块说明、规则、轨迹字段、S0 等价性、已知局限 |

关键语义（与 S0/Oracle 一致，见 S0 报告诚实说明第 3 条）：每节点事件顺序
`node_enter → state_read → tool_intent → state_write → terminal`
（`tool_intent` 在工具的 `state_write` 之前，写值即 Mock 结果）。
条件分支只由 checkpoint 已有状态值决定；受保护状态 = 暂停节点 +
剩余恢复路径读取的键（首次读取顺序）；受保护键丢失/类型违规/工具
身份无法解析/待执行或已记录工具调用无效/恢复节点缺失 → `blocked`
（带原因 + `first_fork`），不猜测。

两条硬规则的实现：

1. **不执行任意代码**：引擎只解释冻结受限 DSL（6 种 kind、显式
   `next`/`branches`、已声明读写、Mock Tool）。节点带有 code-like 字段
  （`code`/`expression`/`script`/`eval`/`function`/…）或冻结字段集之外
   的任何字段 → 执行前拒绝，轨迹状态 `unverifiable`。源码经 AST 测试
   确认无 `eval`/`exec`/`__import__`/`compile` 调用。
2. **节点不得显式返回 `UNVERIFIABLE`**：`UNVERIFIABLE` 是引擎在轨迹层
   的 fail-closed  verdict（契约缺失或遇到不支持构造时）。节点声明
   `returns`/`outcome`/`result`（尤其值为 `"UNVERIFIABLE"`）→ 拒绝为
   `unverifiable`，节点没有任何"返回"通道；测试覆盖两种字段。

校验分层（实现中发现并记录的设计决策）：`validate_graph()` 报告全部
契约形状问题，但引擎只把 `RESUME_HARD_PROBLEM_CODES` 当作
`unverifiable`。图形状问题（start 数量、entry_node、边指向、terminal
`next`）由 walk 按 S0 语义处理——因为冻结变异案例本身合法地产生它们
（M02 删除已完成的 `start` 节点后图剩 0 个 start，S0 仍可恢复；
被删节点的直接前驱留 `next=None`，walk 阻断）。若把它们当硬问题，
168 案例等价性会破（初版实测 48 项不符，均属此类，已修）。

`tests/engine/`（新增 4 个文件，43 个测试）：

- `conftest.py`：复用 T003 冻结的 fixture 加载/新契约构造器（仅测试用；
  引擎本身不 import CLI、Oracle 或 S0 引擎）。
- `test_validation.py`（15）：白名单恰为 6 种 kind、四模板全通过、
  未知 kind、重复 id/语义键、code 字段、显式 outcome、`UNVERIFIABLE`
  值、branches 限制、terminal/start/entry、界限、checkpoint 六位置、
  状态类型、工具契约。
- `test_engine.py`（23）：24 个控制 checkpoint 全 `ok` 且与 Oracle
  路径及冻结 `expected_old_path` 一致；六暂停位置各有轨迹/白名单/
  Mock 记录；恢复起点规则；四模板；G02 false 分支合成覆盖
  （golden 无覆盖，见 S0 诚实说明第 1 条）；G04 双工具顺序与参数；
  阻断（删暂停节点、未映射受保护键、有损收窄、改 operation_id、
  删必需参数、待执行工具 op 不匹配、已记录调用重验）；工具按
  operation_id 解析；`unverifiable`（未知 kind、code 节点、显式
  `UNVERIFIABLE`、缺工具绑定、环路 64 步上限）；输入不被修改；
  源码 AST 无任意代码执行、无 Oracle/S0 import；**全部 168 案例与
  S0 引擎在全部 11 个 S0 轨迹字段上逐项相等**。
- `test_determinism.py`（5）：同一输入 100 次轨迹 SHA 相同；24 控制
  各 5 次相同；阻断轨迹 20 次相同；Mock 注册表记录顺序与防篡改、
  未知 operation_id 不编造结果。

## 未完成项

- 无。T004 任务卡的输出、完成定义与验收命令全部完成。
- 不属于 T004：分类（T005）、迁移见证（T006）、UI、持久化、CLI 报告。
  引擎只产轨迹，不做分类、不生成见证。

## 实际测试命令和退出码（均为施工员亲自运行，日志见 TEST_LOGS/）

| 命令 | 结果 | 退出码 |
|---|---|---|
| `.venv/bin/python -m pytest -q tests/engine` | 43 passed | 0 |
| `.venv/bin/python -m pytest -q tests/contracts tests/fixtures tests/s0` | 71 passed（S0 回归） | 0 |
| `.venv/bin/python -m pytest -q` | 114 passed（71 + 43） | 0 |
| `.venv/bin/python -m resumematrix.cli verify-s0` | PASS：label match 168/168；incompatible 48/48；silent loss 0；wrong node 0；false block 0/72；repeat 100 runs identical=True | 0 |
| `.venv/bin/python -m resumematrix.cli repeat-s0 --runs 100` | 100 runs, all_identical=True；三哈希与 S0 一致（见下） | 0 |

三哈希（`repeat-s0` 重跑，与 S0 报告完全一致）：

- compatibility `8ea8cceaa257bccf81d62c598c7a0a336a2646d8ef8c433d12b95c13970a2d75`
- oracle comparison `e53dfb7f8eb8dfb778c9203aa06f4f109d0874869f5741b8476076fbe4c170c4`
- migration witnesses `37243bcd7abe60c21068b96f55b8d6fd8c45744545ff2e8811c8e3a3c953fc91`

S0 回归后 `git status` 仅剩 T004 新增的两个目录；`verify-s0` /
`repeat-s0` 重写的 `artifacts/s0/*.json` 与提交版本逐字节一致，
无任何修改。`contracts/`、`fixtures/s0/`、`oracle/`、
`src/resume_engine_s0/`、`ui/` 零改动（`git diff` 为空）。

## 证据

- `EVIDENCE/PAUSE_POSITION_TRACES.json`：24 个控制案例逐暂停位置的
  轨迹摘要（暂停位置、恢复起点、node_path、受保护键、白名单、
  Mock 调用记录、轨迹 SHA-256）；六位置 × 四模板全覆盖，24/24 `ok`，
  Mock 调用共 18 次。
- `EVIDENCE/TRACE_CTRL-CP-G04-P01.json`：一条完整轨迹样例（G04 双工具链）。
- `TEST_LOGS/`：上述 5 条命令的真实日志。
