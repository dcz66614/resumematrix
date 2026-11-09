# FIX-N01-N02 已知局限（诚实记录）

## L-01 — contracts / fixtures 仍有裸同级导入（无同名冲突，未动）

`tests/contracts/test_contracts.py` 的 `from helpers import ...` 与
`tests/fixtures/test_fixtures.py` 的 `import generate_fixtures as gen`
仍是顶层模块导入。`helpers.py` 与 `generate_fixtures.py` 在 `tests/`
下各自唯一，无同名模块可冲突，联合运行已验证通过（45 passed），故
按最小改动原则未包化。若后续在另一测试目录新增同名 `helpers.py` /
`generate_fixtures.py`，同类槽位之争会复发；届时应按本修复同法包化。

## L-02 — 包导入依赖从仓库根运行 pytest

`from tests.<dir>.conftest import ...` 要求仓库根在 `sys.path` 上。
验收命令均从仓库根运行（`python -m pytest` 自带 cwd 在 `sys.path[0]`），
与 `tests/engine/`、`tests/repository/` 已有的包导入先例完全一致。
从其他目录直接 `pytest <绝对路径>/tests/compare` 会与
engine/repository 的既有测试同样失败——这是仓库既有约定，不是本
修复引入的。

## L-03 — M06 参数形态校验仍不完整（超出 N-02 范围，未动）

N-02 guard 只覆盖“未命名任何参数操作”的情形。以下形态仍未做
fail-closed 校验，留待后续：

- `renamed_parameter: {"old": "key"}` 缺 `new` 键：现行代码在
  `change["renamed_parameter"]["new"]` 处抛 `KeyError`（ loud，但不
  是有意的 ValueError fail-closed）。
- `renamed_parameter: {"old": "", "new": "x"}`、`added_parameter: {}`
  或缺 `name`/`type` 键：同样会走到 `KeyError` 或静默写坏字段，
  未逐一收紧。
- `removed_parameter: "key"` 存在性校验已由 FIX-P1-01 覆盖（不在
  properties 中即 ValueError），不受本修复影响。

## L-04 — N-02 guard 的报错优先级

若一个 M06 change 同时满足“无参数操作”与“target_tool 不存在”，
先触发的是 no-parameter-operation 的 ValueError，而非 P1-01 的
target_tool 不存在错误。两者都是 M06 的 ValueError fail-closed，
无静默通过风险，仅错误信息指向不同；认为可接受，未做排序调整。

## L-05 — 任务书字面条件与实际实现的差异（已在 SUMMARY.md 说明）

任务书 N-02 写的是“removed_parameter 与 renamed_parameter 均缺失/
为空时抛 ValueError”。按字面实现会误杀 8 个冻结合法 added-only
M06 用例（CASE-CP-G0*-P02/P05-M06），打破 verify-s0 168/168。
实际 guard 计入 `added_parameter`（三者全空才抛）。复审时请确认
这一修正；若复审坚持字面两字段条件，需先修订冻结数据或接受
verify-s0 破损——本修复员认为不应如此。
