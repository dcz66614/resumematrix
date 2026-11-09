# FIX-P1-03 交接 — 隔离 conftest 导入，测试子集次序不再敏感

## 目标

修复 T013 审查 P1-03：`pytest -q tests/regression tests/security`
收集失败（4 errors，退出码 2），而反向次序通过。起始 HEAD
`0572002`，工作树干净（修复开始时）。

## 根因（已复现确认）

pytest 默认 prepend 导入模式下，每个目录的 `conftest.py` 都以顶层
模块名 `conftest` 导入；`tests/` 下无 `__init__.py`，所以
`tests/regression/conftest.py` 与 `tests/security/conftest.py`
共享同一个 `sys.modules["conftest"]` 槽位，后加载者覆盖前者。

`tests/regression/` 下 5 个测试文件用裸导入
`from conftest import ...`。`regression` 先、`security` 后时，
`sys.modules["conftest"]` 最终指向 security 的 conftest（它没有
`EXPECTED_HASHES` / `control_setup` / `fresh_matrix` /
`canonical_json_bytes`），4 个文件收集报错：

```
tests/regression/test_regression_matrix.py:12: in <module>
    from conftest import EXPECTED_HASHES, fresh_matrix
E   ImportError: cannot import name 'EXPECTED_HASHES' from 'conftest'
    (.../tests/security/conftest.py)
```

反向次序通过只是运气：security 的测试文件本身不从 conftest
导入名字（只用 conftest 定义的 fixture），而 regression 的
`test_unknown_constructs.py` 只导入 security conftest 恰好也有的
`case_setup`。复现日志见
`TEST_LOGS/prefix-repro-regression-then-security.log`（在 HEAD
`0572002` 的干净 tests/oracle 副本上重跑，退出码 2，4 errors，
与 T013 报告完全一致）。

## 修复方案（包化导入，改动最小）

沿用仓库已有先例（`tests/engine/`、`tests/repository/` 的测试文件
早已用 `from tests.<dir>.conftest import ...`）：

1. `tests/regression/` 的 5 个测试文件把裸导入改为包导入：
   `from conftest import ...` → `from tests.regression.conftest import ...`
   （`test_regression_matrix.py`、`test_boundaries.py`、
   `test_state_protection.py`、`test_regression_determinism.py`、
   `test_unknown_constructs.py`；只改 import 行，不动任何断言）。
2. 新增空 `tests/regression/__init__.py` 与
   `tests/security/__init__.py`：使 pytest 把两个 conftest 以
   `regression.conftest` / `security.conftest` 的唯一模块名加载，
   从根上消除顶层 `conftest` 槽位之争（同时让
   `tests.regression.conftest` 成为真正的包导入）。
3. `tests/regression/test_offline.py`：`import offline_scan` →
   `from tests.regression import offline_scan`。包化后 pytest 的
   basedir 是 `tests/`，`tests/regression/` 不再进 `sys.path`，
   原来的顶层导入会失败；只改 import，不动断言。
   （`offline_scan.py` 本身仍可独立运行：
   `.venv/bin/python tests/regression/offline_scan.py` 未动。）

没有动：任何测试断言、`src/`（含 `src/resumematrix/cli/__init__.py`，
那是 P1-01 的范围）、`contracts/`、`fixtures/`、`oracle/`、
两个 conftest.py 的内容（fixture 与 helper 定义一字未动）。

未采纳的备选：把两个 conftest 的导出名字并成超集（能过但治标，
仍留顶层同名冲突）；给 `tests/` 加 `__init__.py`（会改变
`tests/s0/` 等已有包的模块名，涟漪超出 P1-03 范围）。

## 验收（全部由修复员本人实际运行，见 TEST_LOGS/ 与 TEST_COMMANDS.txt）

| 命令 | 结果 | 退出码 |
|---|---|---|
| `.venv/bin/python -m pytest -q tests/regression tests/security` | 83 passed | 0 |
| `.venv/bin/python -m pytest -q tests/security tests/regression` | 83 passed | 0 |
| `.venv/bin/python -m pytest -q` | 367 passed | 0 |
| `.venv/bin/python -m resumematrix.cli verify-s0` | PASS（168/168；48/48；0；0；0/72；100 次 identical） | 0 |
| 三哈希（`canonical_sha256` 重算） | compatibility `8ea8ccea…a2d75`、oracle `e53dfb7f…170c4`、witnesses `37243bcd…3fc91`，与冻结值完全一致 | — |

全量 367 = T013 基线 358 + 9：多出的 9 项是并行 FIX-P1-01 会话
在 `tests/regression/test_unknown_constructs.py` 中新加的测试
（修复开始时已在其未提交工作区中，本修复未动它们）；本修复本身
新增 0 个测试、删除 0 个测试。

## 并行会话说明（重要）

提交本修复时，工作区另有并行 FIX-P1-01 会话的未提交改动：
`src/resumematrix/cli/__init__.py`（60 行）与
`tests/regression/test_unknown_constructs.py` 的测试体（84 行）。
本修复对 `test_unknown_constructs.py` 只动了 1 行 import；
为不混入他人工作，提交时用 `git apply --cached` 只暂存了该文件的
import 行 hunk，P1-01 的其余 hunk 仍留在工作区未提交。
本提交的 `git diff --cached`（见 `EVIDENCE/fix-diff.patch`）即为
本修复的全部内容：6 行 import 修改 + 2 个空 `__init__.py`。
