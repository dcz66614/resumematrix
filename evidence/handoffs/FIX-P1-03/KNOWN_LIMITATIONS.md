# FIX-P1-03 已知局限（诚实记录）

## L-01 — 其余目录的裸 `from conftest import` 仍在（超出 P1-03 范围，未动）

`tests/compare/`、`tests/classifier/`、`tests/witness/` 的测试文件
仍用裸 `from conftest import ...`，顶层 `conftest` 槽位之争在它们
之间依然存在。全量 367 passed 说明当前组合下名字重叠恰好无害
（`compare` 与 `classifier` 的 conftest 内容基本相同；
`witness` 的测试只导入两边都有的名字），但这仍是运气，不是保证。
P1-03 任务书限定只修 regression/security 子集次序问题，故未动
这些文件；若后续要根治，应把这三个目录也改成
`from tests.<dir>.conftest import ...`（同本修复模式），并补
`__init__.py`，然后对相关子集做双向次序回归。

## L-02 — 包导入依赖从仓库根运行 pytest

`from tests.regression.conftest import ...` 要求仓库根在
`sys.path` 上。验收命令均从仓库根运行（`python -m pytest`
自带 cwd 在 `sys.path[0]`），与 `tests/engine/`、
`tests/repository/` 已有的包导入先例完全一致。从其他目录直接
`pytest <绝对路径>/tests/regression` 会与 engine/repository 的
既有测试同样失败——这是仓库既有约定，不是本修复引入的。

## L-03 — `verify-release` / UI 测试未重跑

P1-03 只涉及 pytest 收集次序，未改任何生产代码、契约、fixture
或 UI；`verify-s0` 与全量 pytest 已通过，故未重跑
`verify-release` 与 `npm run test`。复审如需，可直接重跑。

## L-04 — 提交时并行 FIX-P1-01 的改动仍在工作区未提交

见 SUMMARY.md“并行会话说明”。本修复提交只含 P1-03 的 8 个文件
（`git diff --cached` 见 `EVIDENCE/fix-diff.patch`）；
`src/resumematrix/cli/__init__.py` 与
`tests/regression/test_unknown_constructs.py` 的 P1-01 测试体仍
是另一会话的未提交工作，不属于本修复。
