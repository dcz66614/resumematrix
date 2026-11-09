# 规范化哈希规则（Canonical Hash）— resumematrix/v1

> 契约标识：`resumematrix/v1` · 契约版本：`1.0.0` · 状态：已冻结（T001）
> 适用范围：`compatibility_matrix.json`、`oracle_comparison.json`、
> `migration_witnesses.json`，以及任何需要跨运行比较的 canonical result。
> 依据：项目书 §8.6；实施计划 §8.1（`canonicalize_result` / `sha256`）。

## 1. 目标

同一输入在任意机器、任意时间重复运行，必须得到逐字节相同的
canonical bytes，从而得到完全相同的 SHA-256。S0 硬门要求 100 次
重复运行输出 SHA-256 完全一致。

## 2. 规范化规则（缺一不可）

| # | 规则 | 说明 |
|---|------|------|
| R1 | UTF-8 编码 | Canonical bytes 一律 UTF-8；非 ASCII 字符直接编码，**不**转义为 `\uXXXX`。 |
| R2 | 键排序 | 每个 JSON 对象按键的 Unicode 码点升序排列（`sort_keys` 语义）。 |
| R3 | 固定数字表达 | 整数按十进制写出（`1`）；浮点数用最短往返表示（`repr` 语义，`1.0` 写 `1.0`，`0.1` 写 `0.1`）；`1` 与 `1.0` 是不同值，哈希不同。`NaN` / `Infinity` / `-Infinity` 禁止出现，遇到即报错，**不得**静默替换。 |
| R4 | 固定数组顺序 | 语义有序的数组（`completed_path`、路径事件序列、矩阵行）**保持原顺序**，不得重排；集合语义的数组在哈希前排序：`required`、`reads`、`writes` 按元素 canonical 形式排序；`nodes` 按 `node_id` 排序；`edges` 按 `(from, to, condition)` 排序。 |
| R5 | 无非确定性空白 | 分隔符固定为 `,` 与 `:`，不插入空格、换行或缩进；文件末尾不追加换行。 |
| R6 | 布尔与 null | `true` / `false` / `null` 小写；布尔与数字严格区分（`true != 1`）。 |
| R7 | 字符串 | JSON 转义只保留必需的控制字符与引号转义；不做额外转义。 |

## 3. 禁止写入 canonical result 的内容

以下内容**不得**出现在 canonical result 中；规范化时按第 4 节处理。
把它们写入结果即属违规，不得以“只是元数据”为由保留：

- 墙钟时间：任何 `created_at` / `updated_at` / `timestamp` / `wall_clock` /
  `*_at` 时间戳、运行开始/结束时间。
- 随机 UUID：任何符合 UUID 格式的字符串值。
- 机器路径：绝对路径（`/home/...`、`C:\...`、`\\server\...`、`~/...`）。
- UI 状态：选中项、滚动位置、窗口尺寸、主题等前端状态。
- 进程信息：`pid`、主机名、`cwd`、临时目录。

## 4. 处理方式：排除或拒绝

- **排除（drop）**：键名属于排除清单的字段（见下）在规范化时直接丢弃，
  丢弃后哈希与“从未写入该字段”完全相同。
  排除键：`created_at`、`updated_at`、`run_started_at`、`started_at`、
  `finished_at`、`wall_clock`、`timestamp`、`generated_at`、`exported_at`、
  `ui_state`、`machine_path`、`hostname`、`pid`、`cwd`。
- **拒绝（reject）**：字符串值符合 UUID 格式、或符合绝对路径格式、
  或数值为非有限数时，规范化函数必须抛错（`ValueError`），
  **不得**静默丢弃该值——因为值本身是语义内容，丢弃会掩盖数据丢失。
  拒绝是 fail-closed：一次失败即阻断该次哈希，不产生任何摘要。

## 5. 哈希对象

对以下三个文件的**规范化字节**计算 SHA-256（`hashlib.sha256`）：

| 文件 | 内容 |
|---|---|
| `compatibility_matrix.json` | 168 案例（144 变更 + 24 控制）的分类矩阵 |
| `oracle_comparison.json` | Oracle 预期路径与新版实际路径的逐案例对照 |
| `migration_witnesses.json` | 全部 `MIGRATION_REQUIRED` 案例的最小迁移见证 |

不在此列的文件不参与 S0 的 100 次哈希一致性门；新增哈希目标需修订
本契约并提升版本。

## 6. 算法（参考实现语义）

```text
canonical(value):
  null    -> "null"
  true    -> "true"      false -> "false"
  int     -> 十进制字符串
  float   -> repr(value)，须有限，否则抛错
  string  -> JSON 字符串（UTF-8）；UUID/绝对路径 -> 抛错
  array   -> "[" + ",".join(canonical(item)) + "]"
             （集合语义数组先按 R4 排序；语义有序数组保持原序）
  object  -> "{" + ",".join("key":canonical(value)) + "}"
             （丢弃排除键；其余键按码点升序）
sha256_hex = hex(sha256(canonical(value).encode("utf-8")))
```

## 7. 工作示例（可复算）

输入（键已按升序排列展示；输入键顺序不影响结果）：

```json example
{
  "case_id": "CASE-CP-G01-P04-M05",
  "classification": "MIGRATION_REQUIRED",
  "new_path": ["tool.find_item", "task.finalize", "terminal"],
  "old_path": ["tool.lookup", "task.finalize", "terminal"],
  "state_loss_paths": [],
  "wrong_recovery_node": false
}
```

规范化字节（单行、无空格）：

```text
{"case_id":"CASE-CP-G01-P04-M05","classification":"MIGRATION_REQUIRED","new_path":["tool.find_item","task.finalize","terminal"],"old_path":["tool.lookup","task.finalize","terminal"],"state_loss_paths":[],"wrong_recovery_node":false}
```

SHA-256: 987d253305a4c631b47508c00db69d453cf3e22c7d2da552359b072301ea5c61

验收测试 `tests/contracts/test_contracts.py::test_canonical_hash_matches_documented_example`
从本文件解析该示例与该哈希并重新计算，二者必须一致。

## 8. 有效 / 无效样例

有效：同一矩阵对象以不同键顺序构造，两次哈希相同；
含 `created_at` 的结果与不含它的结果哈希相同（字段被排除）。

无效：结果中出现随机 UUID 字符串（规范化抛错）；
结果中出现绝对路径（规范化抛错）；
浮点数出现 `NaN`（规范化抛错）；
`completed_path` 被排序后哈希——顺序是语义，排序即篡改，
排序前后的哈希**必须**不同。

## 9. 版本规则

规范化规则变更即契约变更：提升 `contract_version`，旧版本哈希
不再与新版本比较；历史运行的哈希值随其契约版本一同归档。
