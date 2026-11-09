# Trace对照：图节点 vs 后端 trace（T007）

来源：artifacts/s0/COMPATIBILITY_MATRIX.json（168 cases：144 mutation + 24 control）与 fixtures/s0/CHECKPOINT_GOLDENS.json。
对照规则（见 ui/tests/graph-compare/trace-conformance.test.ts，全量断言通过）：
- old_path 每个节点都在旧图节点集中；new_path 每个节点都在按 mutation change 推导的新图节点集中；
- completed_path / paused_node_id 都在旧图中；first_fork（非空时）是 old_path 节点、暂停节点或被改动的节点；
- 后端 actual_class 与冻结 expected_class 全量一致（match 168/168）。

总数：168 cases；分类 COMPATIBLE 72 / MIGRATION_REQUIRED 48 / INCOMPATIBLE 48；match 168/168。

## 抽样三例（与 Playwright 截图一一对应）
### CASE-CP-G01-P01-M01 — M01_NODE_RENAME — COMPATIBLE
- checkpoint CP-G01-P01，暂停：BEFORE_NODE at prepare，已完成：start
- 旧图节点：start, prepare, tool.lookup, task.finalize, terminal
- old_path（Oracle）：prepare → tool.lookup → task.finalize → terminal
- new_path（engine）：prepare → tool.lookup → task.finalize → terminal
- first_fork（后端）：None
- blocking_reason：None

### CASE-CP-G01-P01-M02 — M02_NODE_DELETE — MIGRATION_REQUIRED
- checkpoint CP-G01-P01，暂停：BEFORE_NODE at prepare，已完成：start
- 旧图节点：start, prepare, tool.lookup, task.finalize, terminal
- old_path（Oracle）：prepare → tool.lookup → task.finalize → terminal
- new_path（engine）：prepare.replacement → tool.lookup → task.finalize → terminal
- first_fork（后端）：None
- blocking_reason：None

### CASE-CP-G01-P01-M03 — M03_STATE_KEY_RENAME — INCOMPATIBLE
- checkpoint CP-G01-P01，暂停：BEFORE_NODE at prepare，已完成：start
- 旧图节点：start, prepare, tool.lookup, task.finalize, terminal
- old_path（Oracle）：prepare → tool.lookup → task.finalize → terminal
- new_path（engine）：（空：resume 被阻断）
- first_fork（后端）：prepare
- blocking_reason：protected state key(s) $.state.request_id not present in the new state schema; value would be lost
