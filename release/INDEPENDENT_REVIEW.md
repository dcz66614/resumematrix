# P019 ResumeMatrix — T013 独立审查结论

- 审查对象提交：`76f5699`（T012 完成时 HEAD；审查开始时工作树干净）
- 审查员：与 T001–T012 施工会话完全独立的全新会话，未参与任何构建工作；结论只依据审查员自己读代码、跑命令、复现探针的结果，不复用施工员自评，不只读交接 SUMMARY。
- 审查日期：2026-11-08 GMT。审查会话标识：T013 独立审查（subagent session `e6eac8db-cb4f-4e80-8f02-16d6d62bc9b8`）。
- 审查包：`review/REVIEW_INDEX.md`、`review/REVIEW_PACK_01.md`、`review/REVIEW_PACK_02.md`、本文件。

## 结论：NOT PASS

- P0：**0 项**。
- P1：**3 项未解决**（P1-01、P1-02、P1-03），必须修复并复审后才能进入 T014 冻结。
- P2：**11 项**，已登记影响、复现方法与处置建议，可延期但须按处置执行。
- S0 五门与全量门禁本身仍全部通过（见 §4 验收数字）；本次 NOT PASS 的原因是审查发现的 3 个 P1 缺陷，不是 S0 结论被推翻。

## 发现总表

| 发现 | 级别 | 概要 | 详见 |
|---|---|---|---|
| P1-01 | P1 | `build_new_contracts` 已知 code 配不一致 change 时静默 no-op（T011 修复的旁路） | REVIEW_PACK_01 §3 |
| P1-02 | P1 | `build_recorded_calls` 在派生依据双缺时静默丢弃已完成工具调用 | REVIEW_PACK_01 §3 |
| P1-03 | P1 | `pytest -q tests/regression tests/security` 收集失败（conftest 命名冲突，次序敏感） | REVIEW_PACK_02 §3 |
| P2-01 | P2 | 约 1500 层嵌套抛 RecursionError，无 MAX_DEPTH | REVIEW_PACK_02 §3 |
| P2-02 | P2 | 发运管线跑 S0 引擎 + 内联比较 + fixture 见证，非 T004/T005/T006 | REVIEW_PACK_02 §3 |
| P2-03 | P2 | G02 false 分支仍无 golden 覆盖 | REVIEW_PACK_02 §2–§3 |
| P2-04 | P2 | 哈希目标未单独落盘（内嵌于 RESUME_ORACLE_REPORT.json） | REVIEW_PACK_02 §2–§3 |
| P2-05 | P2 | 事件顺序与项目书 §8.1 字面不同 | REVIEW_PACK_02 §2–§3 |
| P2-06 | P2 | npm audit 未能运行，207 包漏洞状态 NOT_TESTED | REVIEW_PACK_02 §3 |
| P2-07 | P2 | 项目自身许可证未声明 | REVIEW_PACK_02 §3 |
| P2-08 | P2 | Windows NOT_TESTED | REVIEW_PACK_02 §3 |
| P2-09 | P2 | export-report 的 Oracle 对照终态为 null（已披露） | REVIEW_PACK_02 §3 |
| P2-10 | P2 | compare 空路径边缘：wrong_recovery_node 与 resume_start_equal 不一致 | REVIEW_PACK_02 §3 |
| P2-11 | P2 | T004 validate_checkpoint 不校验版本/图字段缺失 | REVIEW_PACK_02 §3 |

## P0

无 P0 发现。审查员的探针未发现错误分类、静默状态丢失、数据损坏、安全绕过或证据造假：168 例独立管线 0 偏差；静默丢失 0；错误恢复节点 0；误阻断 0/72；三哈希与冻结值一致。

## P1

### P1-01 — build_new_contracts 已知 code 配不一致 change 时静默 no-op

- 严重级别：P1（fail-open）
- 文件：`src/resumematrix/cli/__init__.py:489`；分支见 `src/resumematrix/cli/__init__.py:507`（M01）、`src/resumematrix/cli/__init__.py:525`（M02）、`src/resumematrix/cli/__init__.py:570`（M03）、`src/resumematrix/cli/__init__.py:579`（M04）、`src/resumematrix/cli/__init__.py:584`（M05）、`src/resumematrix/cli/__init__.py:590`（M06）
- 复现步骤：取 `CASE-CP-G01-P01-M01`，把 `change.old_node_id` 改为不存在的节点（如 `no.such.node`）后调 `build_new_contracts`；同理 M03 改 `old_state_key`、M05/M06 改工具名、`M04` 改 `field` 为不存在者。审查员探针 P-C 实测五种变体均不抛错且 `real_change=False`。
- 实际行为 vs 预期：实际返回除版本号外与旧版相同的契约，下游判 COMPATIBLE；预期应抛 `ValueError`（与 T011 对未知 code 的处理一致）。
- 影响：冻结 168 例不受影响；风险在未来变更记录出错时静默错判。
- 建议处置：各分支在引用目标缺失时抛 `ValueError`；补六类分支的回归测试。详见 `review/REVIEW_PACK_01.md` §3。

### P1-02 — build_recorded_calls 在 lookup_key 与 lookup_result.item 双缺时静默丢弃已完成工具调用

- 严重级别：P1（fail-open：应重验的历史调用被跳过）
- 文件：`src/resumematrix/cli/__init__.py:429`（`_tool_params_for`）、`src/resumematrix/cli/__init__.py:461`（`build_recorded_calls`）
- 复现步骤：取 `CP-G01-P03`（`completed_path` 含 `tool.lookup`），删 `state.lookup_key` 并删 `state.lookup_result`，调 `build_recorded_calls`：审查员探针 P-D 实测返回 `[]`（原来 1 条调用被跳过，无告警）。
- 实际行为 vs 预期：实际当作“没有已完成调用”继续跑，M05/M06 重验被跳过；预期应显式标记不可解析并使引擎 blocked/unverifiable。
- 影响：冻结 168 例不受影响（`lookup_key` 恒在）；风险在 checkpoint 缺失派生依据时。
- 建议处置：无法派生参数时返回不可解析标记并由引擎侧 blocked，或抛 `ValueError`；补回归测试。详见 `review/REVIEW_PACK_01.md` §3。

### P1-03 — 子集调用 pytest -q tests/regression tests/security 收集失败

- 严重级别：P1（任务书指定的回归抽查命令本身跑不通）
- 文件：`tests/regression/conftest.py`、`tests/security/conftest.py`；引用方 `tests/regression/test_boundaries.py:19`、`tests/regression/test_regression_determinism.py:16`、`tests/regression/test_regression_matrix.py:12`、`tests/regression/test_state_protection.py:16`
- 复现步骤：`cd ~/workspace/p019-resumematrix && .venv/bin/python -m pytest -q tests/regression tests/security` → `4 errors during collection`，`ImportError: cannot import name 'control_setup' / 'EXPECTED_HASHES' from 'conftest' (.../tests/security/conftest.py)`。反向次序通过（74 passed），单独跑各通过（41 / 33），全量通过（358 passed）。
- 实际行为 vs 预期：实际该次序下 4 个回归模块收集失败、0 用例执行；预期任一次序/子集组合都应收集运行。
- 根因：各目录 `conftest.py` 共享顶层模块名 `conftest` 且 tests/ 下无 `__init__.py`，`from conftest import` 的解析依赖收集次序。
- 建议处置：加包化导入或隔离 conftest 导入方式；补两种次序子集调用均通过的检查。详见 `review/REVIEW_PACK_02.md` §3。

## P2

### P2-01 — 嵌套深度无显式上限：约 1500 层抛 RecursionError

- 严重级别：P2（fail-loud，非 fail-open）
- 文件：`src/resumematrix/engine/validation.py:398`（`_check_prop` 递归）、`src/resumematrix/cli/__init__.py:355`（`canonical_bytes` 递归）
- 复现步骤：1500 层嵌套 object 的 state schema 调 `validate_state_schema`，或等深嵌套值调 `canonical_bytes`；审查员探针 P-E 实测均抛 `RecursionError`。
- 实际行为 vs 预期：实际未捕获异常、中止运行；预期返回干净校验问题、引擎产出 `unverifiable` trace。现状已被 `tests/security/test_security.py:269` 钉住。
- 建议处置：加 `MAX_DEPTH` 并返回校验问题；更新钉住测试。详见 `review/REVIEW_PACK_02.md` §3。

### P2-02 — 发运管线跑 S0 引擎 + 内联比较 + fixture 见证，非 T004/T005/T006

- 严重级别：P2（架构债；等价性已证明）
- 文件：`src/resumematrix/cli/__init__.py:859`、`src/resumematrix/cli/__init__.py:904`（`run_matrix_data` 调用 S0 引擎）；`src/resumematrix/cli/__init__.py:890`（直接取用 fixture `migration_witness`）
- 复现步骤：grep 证明除测试注入外无模块 import `resumematrix.engine` / `compare` / `classifier` / `witness`；`run-matrix` / `verify-s0` 均走 S0 路径。
- 实际行为 vs 预期：T004/T005/T006 只在测试中被调用；发运分类依赖 fixture 自带见证做应用后重跑验证。等价性证据：审查员 P-A（168/168）与 Q2（181 对差分 fuzz 0 分歧）。
- 建议处置：T014 前切管线到 T004/T005/T006 并重跑三哈希核对，或书面确认 S0 路径为发运路径并把等价断言列为必跑门禁。详见 `review/REVIEW_PACK_02.md` §3。

### P2-03 — G02 false 分支仍无 golden 覆盖

- 严重级别：P2
- 文件：`fixtures/s0/CHECKPOINT_GOLDENS.json`、`fixtures/s0/EXPECTED_LABELS.json`、`fixtures/s0/README.md:74`
- 复现步骤：统计 24 个 checkpoint 的 `state.approved` 仅为 `True`/缺失；合成 `approved=False` 探针上 Oracle 与 T004 路径/终态一致（`['check.approved', 'terminal']`）。
- 建议处置：后续 fixture 扩展加 `approved=false` 的 G02 golden checkpoint；此前不得宣称覆盖。详见 `review/REVIEW_PACK_02.md` §2–§3。

### P2-04 — 哈希目标 oracle_comparison / migration_witnesses 未单独落盘

- 严重级别：P2
- 文件：`artifacts/s0/RESUME_ORACLE_REPORT.json`（内嵌对象）、`contracts/CANONICAL_HASH.md:57`
- 复现步骤：列 `artifacts/s0/`，无 `oracle_comparison.json` / `migration_witnesses.json`；但三哈希与冻结值一致（审查员 verify-s0 重跑确认）。
- 建议处置：T014 补写两个独立文件，或书面接受内嵌形态并更新 `CANONICAL_HASH.md`。详见 `review/REVIEW_PACK_02.md` §2–§3。

### P2-05 — 事件顺序与项目书 §8.1 字面不同

- 严重级别：P2
- 文件：`~/workspace/P019_PROJECT_BOOK.md` §8.1；`oracle/reference_oracle/oracle.py:20`、`src/resumematrix/engine/engine.py:22`
- 复现步骤：任取含工具节点的案例 trace，`tool_intent` 先于该工具的 `state_write`；Oracle、S0 引擎、T004 引擎三方一致。
- 建议处置：以 ADR 或修订项目书文字为准。详见 `review/REVIEW_PACK_02.md` §2–§3。

### P2-06 — npm audit 未能运行，207 个 npm 包已知漏洞状态 NOT_TESTED

- 严重级别：P2
- 文件：`ui/package-lock.json`；`docs/DEPENDENCIES.md:84`
- 复现步骤：`cd ui && npm audit --omit=dev` → 审计端点 403（`POST /-/npm/v1/security/audits/quick` 被拒）；审查员 2026-11-08 ~03:53 GMT 重跑同样拦截。
- 建议处置：在未拦截网络上重跑并归档。详见 `review/REVIEW_PACK_02.md` §3。

### P2-07 — 项目自身许可证未声明

- 严重级别：P2
- 文件：仓库根（无 `LICENSE` 文件）；`pyproject.toml`、`ui/package.json`（均无 license 字段）；`docs/DEPENDENCIES.md:105`
- 复现步骤：`ls LICENSE*` 不存在；文档 `docs/DEPENDENCIES.md` §5 明说不代选。
- 建议处置：冻结/分发前由 Sam 选定许可证并补 LICENSE 文件。详见 `review/REVIEW_PACK_02.md` §3。

### P2-08 — Windows NOT_TESTED

- 严重级别：P2
- 文件：`environment/ENVIRONMENT_BASELINE.md:16`
- 复现步骤：全部检查在 Linux 云 VM（Python 3.12.3、Node v24.22.1）上运行；无 Windows 实测记录。
- 建议处置：发布 Windows 相关声明前在 Windows 上跑通门禁。详见 `review/REVIEW_PACK_02.md` §3。

### P2-09 — export-report 的 Oracle 对照终态为 null（已披露）

- 严重级别：P2
- 文件：`src/resumematrix/cli/batch.py:231`（`cmd_export_report` 以 `comparison=None` 调用）、`src/resumematrix/report/report.py`（`oracle_comparison_note`）
- 复现步骤：`run-matrix --db /tmp/t013db/repo.sqlite --workspace ws1 --create-workspace` 后 `export-report`，导出 JSON 的 `oracle_comparison` 为 null、矩阵单元 `old_path_hash`/`new_path_hash` 为 null，`verdict` 仍 PASS，`oracle_comparison_note` 明文说明原因（审查员实测）。
- 建议处置：接受为已披露行为；如需完整对照，重新 `run-matrix`。详见 `review/REVIEW_PACK_02.md` §3。

### P2-10 — compare 空路径边缘：wrong_recovery_node 与 resume_start_equal 不一致

- 严重级别：P2
- 文件：`src/resumematrix/compare/compare.py:367`
- 复现步骤：以 `node_path=[]`、`events=[]` 的 reference trace 与正常 actual trace 调 `compare_traces`：`resume_start_equal=False`，`wrong_recovery_node` 保持 `False`（审查员探针 P-H）。
- 实际行为 vs 预期：仅畸形/blocked trace 可达；分类器 fail-closed 规则主导，不误判。
- 建议处置：统一两处标志或加注释；低优先级。详见 `review/REVIEW_PACK_02.md` §3。

### P2-11 — T004 validate_checkpoint 不校验 graph_version / state_schema_version / graph_id 缺失

- 严重级别：P2
- 文件：`src/resumematrix/engine/validation.py:331`
- 复现步骤：取 `CP-G01-P01` 分别删 `graph_version`、`state_schema_version`、`graph_id` 后调 `validate_checkpoint`，均返回 valid、无问题（审查员实测）。
- 实际行为 vs 预期：恢复执行不使用这些字段，无误判；但与契约必需字段口径及 CLI 迷你校验器行为不一致。
- 建议处置：补必需字段存在性检查，或书面说明引擎层不负责版本字段校验。详见 `review/REVIEW_PACK_02.md` §3。

## 1. 审查覆盖

| 领域 | 覆盖方式 | 结论 |
|---|---|---|
| 契约 | 7 个契约文件全读；与 fixture 逐项核对 | 通过（G03 偏差已记录，见 P2-03 相关说明与 PACK_01 §1.1） |
| Fixture 标签 | `validate-fixtures` 实测 + 独立重算分布/对应关系 | 通过 |
| Oracle 独立性 | import 图 grep + 全文读 + 第三腿对照（Q1）+ 差分 fuzz（Q2） | 未复用生产代码/输出 |
| S0 引擎 | 全文读 + 差分 fuzz | 通过 |
| T004 引擎 | 4 个模块全文读 + 探针 | 通过（P2-01、P2-11 除外） |
| 路径比较 | 全文读 + 合成 trace 探针 | 通过（P2-10 除外） |
| 分类器 | 全文读 + 合成 trace 探针 | 通过 |
| 迁移见证 | 全文读 + 全 168 例独立重跑 | 通过 |
| SQLite/迁移 | 2 模块 + 迁移 SQL 全文读；SQL 参数化核查 | 通过 |
| CLI/批处理/报告 | 4 模块全文读；run-matrix/export-report 实测 | 通过（P1-01、P1-02、P2-09 除外） |
| UI | 10 个源文件全文读；dist 数据与 artifacts 比对 | 通过 |
| 测试真值 | 1049 assert 抽查；mock/patch grep；自指断言检查 | 通过（P1-03 除外） |
| 隐私/安全/许可证/文档 | docs 全读；npm audit 实测重跑 | 通过（P2-06、P2-07、P2-08 除外） |
| 打包与发布流程 | `verify-release` 实测；发布清单核对 | T014 待做；`release/` 尚不存在 |

## 2. 必须检查的三项（任务书要求）

1. **Oracle 是否错误复用生产代码或生产输出**：否。`oracle/` 只 import 标准库 `copy`；不 import `src/`、不读生产引擎输出、不读冻结标签；Oracle 路径与冻结 `expected_old_path`（生成器第三实现）168/168 一致；Oracle 与 T004 引擎在 G02 false 分支合成探针与 181 对差分 fuzz 上 0 分歧。
2. **是否存在静默状态丢失、错误恢复节点或待执行工具误路由**：冻结 168 例上无（静默丢失 0、错节点 0、误阻断 0/72）；审查员自构造的反例探针（P-D 除外）均被正确阻断：有损收窄 blocked、pending 操作不符 blocked、pending 参数非法 blocked、换 operation_id 判 INCOMPATIBLE。**但 P1-02 是一个静默跳过重验的缺口**（已完成工具调用在派生依据双缺时被丢弃而不告警），须修复。
3. **T011 修的 fail-open 缺口是否真的堵住、有无旁路**：未知 mutation code 确已堵住（M99/m01/`M01␣`/None 均抛 `ValueError`，探针 P-C）；**但有旁路 P1-01**：已知 code 配不一致的 change payload 时静默 no-op，只改版本号，照样会被判 COMPATIBLE。

## 3. 已知遗留项复核结论

G02 false 分支无 golden 覆盖、哈希目标未单独落盘、事件顺序与项目书字面不同、约 1500 层嵌套 RecursionError、npm audit 未运行、许可证未声明、Windows NOT_TESTED、export-report Oracle 终态 null——**8 项全部属实**，审查员逐项独立验证（方法与证据见 `review/REVIEW_PACK_02.md` §2），其中嵌套深度一项定为 P2-01（fail-loud，不阻塞），其余定为 P2-03–P2-09。

## 4. 审查员独立复核的验收数字

| 命令 | 结果 | 退出码 |
|---|---|---|
| `.venv/bin/python -m pytest -q` | 358 passed（53.96s） | 0 |
| `.venv/bin/python -m pytest -q tests/regression` | 41 passed | 0 |
| `.venv/bin/python -m pytest -q tests/security` | 33 passed | 0 |
| `.venv/bin/python -m pytest -q tests/security tests/regression` | 74 passed | 0 |
| `.venv/bin/python -m pytest -q tests/regression tests/security` | **4 errors during collection**（P1-03） | 非 0 |
| `.venv/bin/python -m resumematrix.cli verify-s0` | PASS（168/168；48/48；0；0；0/72；100 次 identical=True） | 0 |
| `.venv/bin/python -m resumematrix.cli verify-release` | PASS（pytest / verify-s0 / ui-tests / ui-build / hash-check 全 PASS；50.9s+9.6s+10.0s+7.1s） | 0 |
| `npm run test`（cwd `ui/`） | 55 passed | 0 |
| `npm audit --omit=dev` | 审计端点 403 拦截，NOT_TESTED | — |
| `.venv/bin/python -m resumematrix.cli verify-review-pack` | 见 §5 | — |

三哈希（审查员 verify-s0 重跑，与冻结值一致）：

- `compatibility_matrix_sha256`：`8ea8cceaa257bccf81d62c598c7a0a336a2646d8ef8c433d12b95c13970a2d75`
- `oracle_comparison_sha256`：`e53dfb7f8eb8dfb778c9203aa06f4f109d0874869f5741b8476076fbe4c170c4`
- `migration_witnesses_sha256`：`37243bcd7abe60c21068b96f55b8d6fd8c45744545ff2e8811c8e3a3c953fc91`

审查员独立探针（自写脚本 `/tmp/t013_probes.py`、`/tmp/t013_probes2.py`，不随包提交）：P-A 168 例独立管线 0 偏差；Q1 Oracle vs 冻结 `expected_old_path` 168/168；Q2 S0 vs T004 差分 fuzz 181 对 0 分歧；P-B G02 false 分支一致；P-F/P-G/P-H 反例均被正确阻断/分类；P-C/P-D 发现 P1-01/P1-02；P-E 复现 RecursionError。

## 5. verify-review-pack（审查员新实现，非构建者提供）

冻结候选提交 `76f5699` 中不存在 `verify-review-pack` 命令（`--help` 无此子命令，审查员已核实）。按任务书要求，审查员最小实现了它：

- 新文件 `src/resumematrix/cli/verify_review_pack.py`（只读 `review/`，核对 REVIEW_INDEX 列出全部关键文件、关键文件存在、审查包存在、INDEPENDENT_REVIEW 含 P0/P1/P2 节与冻结提交、发现 ID 双向一致、每项发现有复现步骤与 file:line 引用）；
- `src/resumematrix/cli/__init__.py` 仅追加 2 行注册（T013 review gate 注释）。

该命令是审查工具，不是产品逻辑，不得被读作构建者证据。实现后审查员运行一次，结果（退出码 0）：

```text
$ .venv/bin/python -m resumematrix.cli verify-review-pack
verify-review-pack: ok - REVIEW_INDEX names all 60 key files
verify-review-pack: ok - all 60 key files exist on disk
verify-review-pack: ok - 2 review pack(s): REVIEW_PACK_01.md, REVIEW_PACK_02.md
verify-review-pack: ok - INDEPENDENT_REVIEW.md names frozen HEAD and has P0/P1/P2 sections
verify-review-pack: ok - finding IDs agree both ways (14 findings)
verify-review-pack: ok - every finding block has reproduction steps and a file:line reference
verify-review-pack: PASS (review index, packs and independent review are complete and cross-consistent)
```

审查员注：该命令在实现过程中曾真实报出 12 项失败（6 项发现块缺 file:line 引用，见 REVIEW_PACK_02 与本文件的补正过程），补正后重跑才 PASS；它不是走过场的摆设。

注意：实现该命令改动了源码树（2 个文件），与“审查者不得直接修改源码”的一般规则冲突，但任务书明确授权（“该命令目前可能还不存在——若不存在，由你最小实现它”）。改动与审查结论分离提交（见交接包 ROLLBACK.md），复审时可单独回滚该提交而不影响审查包。

## 6. 局限与未测项

- 未在 Windows 上验证（P2-08）；未跑 Playwright e2e（T011 亦未重跑）；未做第三方安全审计/渗透测试。
- npm 审计端点被拦截，207 个包的已知漏洞状态未知（P2-06）。
- 审查探针脚本在 `/tmp`，不随包提交；但探针方法与关键输入已完整写入两个审查包，可重跑。
- 审查员未碰 Drive、GitHub，未向 Sam 发消息，未修改冻结 fixture/契约/标签；除 §5 的审查命令实现外，未修改任何产品源码。
- 本审查结论针对提交 `76f5699`；P1 修复后须重新派发独立复审，不得覆盖原审查记录。
