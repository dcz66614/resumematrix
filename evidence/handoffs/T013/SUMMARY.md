# T013 交接 — 独立代码审查

## 目标

实施计划 §4 T013：由与主要构建者不同的模型和全新会话，独立审查关键实现、契约、Oracle 独立性、测试真值、数据隐私和发布脚本。审查对象提交 `76f5699`（T012 完成时 HEAD；审查开始时工作树干净）。

## 审查员独立性声明

审查员未参与 T001–T012 的任何构建工作；结论只依据自己读代码、跑命令、复现探针的结果，不复用施工员自评，不只读交接 SUMMARY。审查员自写探针脚本在 `/tmp/t013_probes.py` 与 `/tmp/t013_probes2.py`（输出存于本交接包 `EVIDENCE/`，脚本本身不随包提交；方法与关键输入已完整写入审查包，可重跑）。

## 结论：NOT PASS

- P0：0 项。
- P1：3 项未解决（P1-01、P1-02、P1-03），须移交协调员派发 FIX 并复审后才能进入 T014 冻结。审查员自己不修。
- P2：11 项，已登记影响、复现方法与处置建议。

## 发现摘要

| 发现 | 级别 | 概要 |
|---|---|---|
| P1-01 | P1 | `build_new_contracts` 已知 code 配不一致 change 时静默 no-op（T011 fail-open 修复的旁路）；`src/resumematrix/cli/__init__.py:489` |
| P1-02 | P1 | `build_recorded_calls` 在派生依据双缺时静默丢弃已完成工具调用；`src/resumematrix/cli/__init__.py:429`、`:461` |
| P1-03 | P1 | `pytest -q tests/regression tests/security` 收集失败（conftest 命名冲突，次序敏感）；`tests/regression/conftest.py`、`tests/security/conftest.py` |
| P2-01 | P2 | 约 1500 层嵌套抛 RecursionError，无 MAX_DEPTH（fail-loud） |
| P2-02 | P2 | 发运管线跑 S0 引擎 + 内联比较 + fixture 见证，非 T004/T005/T006（等价性已证明） |
| P2-03 | P2 | G02 false 分支仍无 golden 覆盖 |
| P2-04 | P2 | 哈希目标未单独落盘（内嵌于 RESUME_ORACLE_REPORT.json） |
| P2-05 | P2 | 事件顺序与项目书 §8.1 字面不同 |
| P2-06 | P2 | npm audit 未能运行，207 包漏洞状态 NOT_TESTED |
| P2-07 | P2 | 项目自身许可证未声明（须 Sam 决定） |
| P2-08 | P2 | Windows NOT_TESTED |
| P2-09 | P2 | export-report 的 Oracle 对照终态为 null（已披露） |
| P2-10 | P2 | compare 空路径边缘标志不一致 |
| P2-11 | P2 | T004 validate_checkpoint 不校验版本/图字段缺失 |

## 必须检查的三项（任务书要求）

1. Oracle 是否错误复用生产代码或生产输出：**否**。`oracle/` 只 import 标准库 `copy`；Oracle 路径与冻结 `expected_old_path` 168/168 一致；181 对差分 fuzz 0 分歧。
2. 静默状态丢失 / 错误恢复节点 / 待执行工具误路由：冻结 168 例上无（0/0/0/72）；自构造反例均被正确阻断；但 P1-02 是一个静默跳过重验的缺口。
3. T011 的 fail-open 缺口是否堵住：未知 code 已堵住（M99/m01/`M01␣`/None 均抛 ValueError）；**旁路 P1-01 存在**。

## 审查员独立复核的验收数字

| 命令 | 结果 | 退出码 |
|---|---|---|
| `.venv/bin/python -m pytest -q` | 358 passed | 0 |
| `.venv/bin/python -m pytest -q tests/regression` | 41 passed | 0 |
| `.venv/bin/python -m pytest -q tests/security` | 33 passed | 0 |
| `.venv/bin/python -m pytest -q tests/security tests/regression` | 74 passed | 0 |
| `.venv/bin/python -m pytest -q tests/regression tests/security` | 4 errors during collection（P1-03） | 2 |
| `.venv/bin/python -m resumematrix.cli verify-s0` | PASS（168/168；48/48；0；0；0/72；100 次 identical） | 0 |
| `.venv/bin/python -m resumematrix.cli verify-release` | PASS（5 步全 PASS） | 0 |
| `npm run test`（cwd `ui/`） | 55 passed | 0 |
| `npm audit --omit=dev` | 审计端点 403 拦截，NOT_TESTED | 1 |
| `.venv/bin/python -m resumematrix.cli verify-review-pack` | PASS（审查员实现后运行） | 0 |

三哈希与冻结值一致（见 `review/INDEPENDENT_REVIEW.md` §4）。

## 审查员新实现：verify-review-pack（非构建者提供）

冻结候选中不存在该命令，审查员最小实现：新文件 `src/resumematrix/cli/verify_review_pack.py`（只读 `review/`）+ `src/resumematrix/cli/__init__.py` 追加 2 行注册。该命令是审查工具，不是产品逻辑。实现过程曾真实报出 12 项失败（发现块缺 file:line 引用），补正后重跑才 PASS。改动与审查结论分离提交（见 ROLLBACK.md）。

## 输出文件

- `review/REVIEW_INDEX.md`、`review/REVIEW_PACK_01.md`、`review/REVIEW_PACK_02.md`、`review/INDEPENDENT_REVIEW.md`
- 本交接包 `evidence/handoffs/T013/`（按实施计划 §10）

## 未完成项

- P1-01、P1-02、P1-03 的修复不在审查员职责内；已移交协调员派发 FIX，修复后须重新派发独立复审，不得覆盖原审查记录。
- `release/` 冻结包（T014）待 P1 修复复审后进行。

## 实际测试命令和退出码

见上表与 `TEST_COMMANDS.txt`、`TEST_LOGS/`。没有未实际运行却写 PASS 的测试。
