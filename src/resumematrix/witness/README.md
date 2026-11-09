# P019 T006 — 最小迁移见证生成器

## 目标

对可迁移案例生成最小、可审计的迁移操作列表（恰好一个见证操作），
并在临时合成副本上验证：应用见证后重跑 T004 引擎，语义路径与
Oracle 一致。只输出建议；不写回真实 checkpoint；不改 Golden 标签；
不改 T004/T005 模块的公开行为。

## 模块

- `src/resumematrix/witness/witness.py` — 全部实现（标准库 +
  T005 `compare`/`classifier`；不 import `oracle/`、S0 引擎、T004
  引擎或 CLI，引擎通过注入的 `resume_new_fn` 调用）：
  - `build_minimal_witness(diff, ...)` / `build_minimal_witness_detailed(...)`
    — 从 T005 `PathDiff` + 新旧契约 + checkpoint 推导单操作见证；
  - `apply_witness(witness, checkpoint, graph, schema, tools, recorded)`
    — 在传入对象（调用方给深拷贝）上应用一个见证操作，语义与冻结
    的 S0 应用逐操作一致；
  - `verify_witness(...)` — 深拷贝 → 应用 → 重跑 → T005 比较 →
    T005 分类；仅当见证后运行语义相等且无保护丢失/错误节点/路由
    错误时 `validated=True`；
  - `witness_for_case(...)` — 单案例全流程：推导 → 验证 → 分类；
  - `check_minimal(witness, raw_diff, verification)` — 最小性判定。

## 推导规则（与类别无关，逐条尝试，结果必须唯一）

| 见证操作 | 推导依据 | 诚实门槛 |
|---|---|---|
| `map_node` | 参考路径/暂停节点中某节点不在新图中，且恰好一个新图节点有相同 `semantic_key` | 语义键是契约内的稳定身份；改键则无候选 |
| `map_state_key` | 保护键丢失 + 新版本声明了映射 + schema 差异恰好一删一增 | **无声明映射时绝不按名字猜测**（验证会按构造通过，故声明是唯一依据） |
| `cast_state_value` | 恰好一个字段 number→integer 且 checkpoint 值是整数 | 有损值（2.5）无候选 |
| `map_tool_name` | 恰好一个工具保持 `operation_id` 改名，且被参考 intent/待执行/已记录调用牵连 | 身份是 `operation_id`；改 operation_id 则无候选 |
| `map_tool_parameter` | 恰好一个工具必填参数一删一增 + 新版本声明了映射 + 旧参数被牵连 | 无声明映射时不桥接；只删不增无候选 |

Fail-closed：原始运行已精确相等 → 无见证；diff 不可验证/参考轨迹
非 ok → 无见证；零候选 → 无见证；多候选（歧义）→ 无见证；
推导出的见证验证失败 → 丢弃，不信任。

## 读什么、不读什么

- 读：T005 `PathDiff`、新旧契约、checkpoint、案例 `change` 记录中
  的**声明信息**（`mapping_provided` 等版本变更描述）。
- 不读：冻结的 `migration_witness`（那是期望输出，测试只用它做
  交叉核对）、`EXPECTED_LABELS.json` 金标签。测试
  `test_generator_never_reads_fixture_witness` 会删掉案例的
  `migration_witness` 后重跑，推导结果必须不变。

## 输出

- `src/resumematrix/witness/`（本模块）
- `tests/witness/`（单元 + 全矩阵测试）
- `artifacts/witness/WITNESS_MATRIX.json`（168 案例见证矩阵，
  由 `tests/witness/test_witness_matrix.py` 确定性生成）

## 验收

```console
.venv/bin/python -m pytest -q tests/witness
.venv/bin/python -m pytest -q
.venv/bin/python -m resumematrix.cli verify-s0
.venv/bin/python -m resumematrix.cli validate-fixtures --path fixtures/s0
```
