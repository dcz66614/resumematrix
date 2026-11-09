# T005 诚实局限与未测项

## 局限

1. **分类依赖调用方提供正确的保护状态路径。** `compare_traces`
   只检查调用方传入的 `protected_state_paths`（本任务取自冻结
   `EXPECTED_LABELS.json` 的每案例字段）。若调用方漏传某条受
   保护路径，该丢失不会被发现。比较器本身不推导“哪些状态键受
   保护”（那是引擎/契约的职责）。
2. **MIGRATION_REQUIRED 的见证验证分两段。** 原始运行 blocked
   时，分类要求调用方提供见证后重跑的轨迹（`witnessed_trace`）；
   本任务只比较该轨迹，不负责应用见证本身——见证应用与重跑的
   正确性属于 T006，T005 测试中使用的是冻结 `cli.apply_witness`。
   原始运行为 `ok` 的见证案例（10 例：8 例 M05 + 2 例 M06），
   分类依据的是见证映射下的语义相等，未做“应用见证后重跑”的
   第二重验证（原始运行已成功，映射只是重命名回标）。
3. **语义相等是基于冻结 DSL 的事件投影。** 节点按
   `semantic_key`、工具按 `operation_id`、状态值按严格相等比较；
   若未来出现 `semantic_key` 相同但行为不同的节点，比较器无法
   发现（契约层面假定 `semantic_key` 即语义身份）。
4. **`summarise_results` 的工具误路由只计 `ok` 轨迹。**
   blocked 轨迹因 walk 未达工具节点而无 tool intent，其原始
   diff 的路由错误计数不计入误路由——这是有意的定义（见
   `classifier.py` 注释），不是漏计；blocked 案例以其 block
   原因作为 INCOMPATIBLE 的理由。
5. **数值相等按 Python 数值语义。** `4 == 4.0` 判相等（对应
   `cast_state_value` 的 int/float 转换）；`True == 1` 判不等
   （bool 严格）。嵌套结构递归比较；非 JSON 标量类型不在轨迹
   中出现。
6. **G02 false 分支仍无金标签覆盖。** 沿用 S0 诚实记录：冻结
   24 checkpoint 的 `approved` 全为 true，false 分支只在合成
   单元层面可达，不在 168 案例矩阵中。

## 未测项（NOT_RUN / 未覆盖）

- 无 NOT_RUN：任务卡验收命令与全量回归、verify-s0 均已实际运行
  （见 `TEST_COMMANDS.txt` 与 `TEST_LOGS/`）。
- 未测：UI 呈现（T007/T008 范围外）；SQLite/CLI 批处理
  （T009/T010 范围外）；`repeat-s0 --runs 100` 本任务未单独重跑，
  但 `verify-s0` 内含 100 次重复哈希一致性检查且 PASS，三哈希
  已重新计算并与冻结值逐字比对一致。
- 未测：非冻结输入上的表现，如真实 Agent 会话 checkpoint、真实
  MCP 工具调用、任意代码节点——按规格不在本项目范围内；遇到此
  类输入时比较器/分类器按 fail-closed 返回 UNVERIFIABLE（单元
  测试覆盖了畸形与未知 status 输入）。
