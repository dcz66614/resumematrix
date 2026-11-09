# FIX-N01-N02 交接 — 包化剩余 conftest；M06 空参数操作 fail-closed

## 目标

修复 T013 复审新发现的 N-01 与 N-02（均为 P2 建议，T014 前处置）。
起始 HEAD `8261002`，工作树干净（修复开始时）。只修这两项，未碰
其他 P1/P2 项，未动 P1-01/P1-02/P1-03 已修的部分。

## N-01 — 根因（已复现确认）

与 P1-03 同一根因：pytest 默认 prepend 导入模式下，每个目录的
`conftest.py` 都以顶层模块名 `conftest` 导入，`sys.modules["conftest"]`
只有一个槽位，后加载者覆盖前者。`tests/compare/`、
`tests/classifier/`、`tests/witness/` 的 5 个测试文件仍用裸导入
`from conftest import ...`，子集次序决定它们拿到哪个目录的 conftest。

修复前实测（HEAD `8261002`，真实命令与退出码见 TEST_COMMANDS.txt，
日志见 `TEST_LOGS/pre-*.log`）：

| 子集次序 | 结果 | 退出码 |
|---|---|---|
| `tests/compare tests/witness` | 2 errors（`enter` / `run_witnessed` 不存在于 witness conftest） | 2 |
| `tests/witness tests/compare` | 2 errors（`case_by_id` / `raw_diff_for` 不存在于 compare conftest） | 2 |
| `tests/witness tests/classifier` | 2 errors（`case_by_id` / `raw_diff_for` 不存在于 classifier conftest） | 2 |
| `tests/classifier tests/witness` | **1 error**（`enter` 不存在于 witness conftest；witness 两文件恰好通过） | 2 |
| `tests/compare tests/classifier` | 74 passed | 0 |
| `tests/classifier tests/compare` | 74 passed | 0 |

注：任务书称 witness/classifier 双向均为 2 errors；实测
classifier→witness 为 1 error（witness 的两个测试文件在该次序下
恰好拿到 witness 自己的 conftest 而通过）。其余与任务书一致。
compare/classifier 双向通过只因两份 conftest 逐字节相同（`cmp` 验证
IDENTICAL，见 `EVIDENCE/conftest-audit.txt`），属运气。

## N-01 — 修复方案（与 FIX-P1-03 同法，改动最小）

1. 5 个测试文件的裸导入改为包导入（只改 import 行，不动任何断言）：
   - `tests/compare/test_compare.py`、`tests/compare/test_matrix.py`：
     `from conftest import ...` → `from tests.compare.conftest import ...`
   - `tests/classifier/test_classifier.py`：
     → `from tests.classifier.conftest import ...`
   - `tests/witness/test_witness.py`、`tests/witness/test_witness_matrix.py`：
     → `from tests.witness.conftest import ...`
2. 新增空 `tests/compare/__init__.py`、`tests/classifier/__init__.py`、
   `tests/witness/__init__.py`（0 字节，与 FIX-P1-03 为 regression /
   security 所加的两个空 `__init__.py` 同法），使三个 conftest 以唯
   一模块名加载，根除顶层 `conftest` 槽位之争。

没有动：任何测试断言、任何 conftest.py 的内容、`src/` 除 N-02 外
的部分、`contracts/`、`fixtures/`、`oracle/`。

### 全 tests/ 审计结论（任务书要求）

`tests/` 下共 8 个 conftest.py（classifier、compare、engine、
regression、repository、s0、security、witness）。修复前裸
`from conftest import` 共 5 处，全部在 compare / witness /
classifier（上表），修复后 grep 为 0 处。详见
`EVIDENCE/conftest-audit.txt`。

- **engine、repository**：早已用 `from tests.<dir>.conftest import ...`
  （无裸导入），已查无问题，未动。
- **cli、report**：无 conftest.py、无任何 conftest 引用，已查无问题，
  未动。
- **s0**：有 conftest.py + `__init__.py`；测试文件不从 conftest
  导入名字（只用 fixture），已查无问题，未动。
- **contracts、fixtures**（同级裸导入，非 conftest 槽位）：`tests/contracts/test_contracts.py`
  用 `from helpers import ...`（`helpers.py` 在 tests/ 下唯一），
  `tests/fixtures/test_fixtures.py` 用 `import generate_fixtures as gen`
  （tests/ 下唯一），无同名模块可冲突，故不是同类问题；联合运行
  `pytest -q tests/contracts tests/fixtures` 通过（45 passed）。
  按最小改动原则未动，记为已知局限 L-01。
- **regression、security**：FIX-P1-03 已包化，本次未动；双向复查仍
  通过（各 96 passed，见 TEST_COMMANDS.txt）。

## N-02 — 冻结数据审计结论（先查数据，后定行为）

审计 `fixtures/s0/MIGRATION_MUTATIONS.json`（144 个 mutation 案例；
另 24 个 CTRL 在 CHECKPOINT_GOLDENS.json 中，合计 168）：
24 个 M06 案例每个恰好命名一种参数操作——removed-only 8 个、
added-only 8 个、renamed-only 8 个（见
`EVIDENCE/frozen-m06-audit.txt`）。

- **无任何冻结 M06 案例是空参数操作**（removed + renamed + added
  三者全缺失/为空的案例数为 0）；
- **无任何冻结案例含 `renamed_parameter: {}`**（0 个）；
- 因此按任务书条件分支应走“若无”路径：改为 fail-closed，而非记为
  仍成立的 P2。

### 对任务书字面条件的修正（重要，需复审确认）

任务书写的是“removed_parameter 与 renamed_parameter 均缺失/为空时
抛 ValueError”。**按字面实现会误杀 8 个冻结合法用例**：8 个
added-only M06 案例（CASE-CP-G01-P02/P05-M06、CASE-CP-G02-P02/P05-M06、
CASE-CP-G03-P02/P05-M06、CASE-CP-G04-P02/P05-M06）removed 与 renamed
均为空（None），但命名了 `added_parameter`（`limit` / `detail_level`），
是合法的 M06 变更；字面条件会让它们抛错，verify-s0 的 168/168 将被
打破，与验收第 4 项直接冲突。

故实际实现的 guard 是：**三者全缺失/为空时才抛 ValueError**
（removed_parameter、renamed_parameter、added_parameter 均 falsy，
含 `renamed_parameter: {}`、`removed_parameter: ""` 等形态）。
这仍完全覆盖任务书报告的漏洞形态——“未命名任何参数操作”的 change
静默按无变更处理（仅改版本号）——同时保住 8 个 added-only 合法用例。
任务书“若有合法用例不要强行改行为”的分支精神与此一致。

### N-02 — 修复

`src/resumematrix/cli/__init__.py` 的 `build_new_contracts` M06 分支
顶部新增 fail-closed 检查（在 FIX-P1-01 的目标存在性校验之前，
不改动其余 M06 逻辑）：

```python
if not (change.get("removed_parameter")
        or change.get("renamed_parameter")
        or change.get("added_parameter")):
    raise ValueError(
        "M06: change names no parameter operation "
        "(removed_parameter, renamed_parameter and "
        "added_parameter are all missing or empty) for tool "
        f"{change.get('target_tool')!r}")
```

Oracle（`oracle/reference_oracle/oracle.py` 的 `resume_old`）不处理
M06 change（只按旧契约跑旧轨迹），故无需同步改动。

回归测试（`tests/regression/test_unknown_constructs.py`，紧邻已有的
`test_m06_dangling_parameter_raises`；只加新测试，不动已有测试）：

- `test_m06_empty_parameter_op_raises`（3 个参数化形态：三者全 None；
  `renamed_parameter: {}`；`removed_parameter: ""` + `renamed: {}`）——
  均须抛 `ValueError`（匹配 `M06.*no parameter operation`）。
- `test_m06_single_parameter_op_still_builds`（3 个参数化用例：
  CASE-CP-G01-P01-M06 removed-only、CASE-CP-G01-P02-M06 added-only、
  CASE-CP-G01-P03-M06 renamed-only）——三者均须仍能构建，钉住
  guard 的边界（added-only 不得被误杀）。

## 验收（全部由修复员本人实际运行，真实命令与退出码见 TEST_COMMANDS.txt）

| # | 命令 | 结果 | 退出码 |
|---|---|---|---|
| 1 | `pytest -q tests/compare tests/witness` 及反向 | 75 passed / 75 passed | 0 / 0 |
| 1 | `pytest -q tests/witness tests/classifier` 及反向 | 63 passed / 63 passed | 0 / 0 |
| 1 | `pytest -q tests/compare tests/classifier` 及反向 | 74 passed / 74 passed | 0 / 0 |
| 1 | `pytest -q tests/regression tests/security` 及反向 | 96 passed / 96 passed | 0 / 0 |
| 2 | 空参数操作 M06 探针（3 形态，见 `TEST_LOGS/n02-probe.log`） | 均抛 ValueError；三合法形态均构建成功 | 0 |
| 2 | `pytest -q tests/regression/test_unknown_constructs.py -k m06` | 9 passed（含 6 个新增） | 0 |
| 3 | `pytest -q`（全量） | **380 passed**（基线 374 + 新增 6，只增不减） | 0 |
| 4 | `resumematrix.cli verify-s0` | PASS（168/168；48/48；0；0；0/72；100 次一致） | 0 |
| 4 | 三哈希重算 | compatibility `8ea8ccea…a2d75`、oracle `e53dfb7f…170c4`、witnesses `37243bcd…3fc91`，与冻结值完全一致 | 0 |
| 5 | `resumematrix.cli verify-release` | PASS（pytest / verify-s0 / ui-tests / ui-build / hash-check 五步全 PASS） | 0 |

附加核查：`pytest -q tests/contracts tests/fixtures` 45 passed；
`pytest -q tests/cli tests/report tests/s0 tests/engine tests/repository`
133 passed。

## 未动范围

- `contracts/`、`fixtures/`、`oracle/` 未动；冻结数据未动。
- 未动其他 P1/P2 项；未动 P1-01/P1-02/P1-03 已修的部分（除在
  P1-01 的 M06 校验前插入 N-02 guard 外，M06 其余逻辑逐行未变；
  `tests/regression/test_unknown_constructs.py` 只追加新测试）。
- 未改任何断言；N-01 只改 5 行 import + 新增 3 个空 `__init__.py`。
- 未碰 Drive / GitHub；未给 Sam 发消息；零真人；未调用外部模型
  API（本修复全部由修复员本地完成）。

## 文件清单

见 `CHANGED_FILES.txt`（修复文件 10 个）与 `SHA256SUMS.txt`。
交接包本身在 `evidence/handoffs/FIX-N01-N02/` 下。
