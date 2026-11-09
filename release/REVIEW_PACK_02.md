# T013 审查包 02 — 持久化 / CLI / UI / 测试真值 / 合规 / 打包

审查对象提交：`76f5699`。审查员独立会话，未参与构建。本包只记录审查员自己读代码、跑命令、做探针的结果。

## 1. 覆盖文件与逐项结论

### 1.1 SQLite（src/resumematrix/repository/ + migrations/）

- `src/resumematrix/repository/repository.py`（670 行）、`src/resumematrix/repository/migrations.py`（145 行）、`migrations/001_initial.sql`：已读。
- SQL 全部参数化：`counts()` 中 `IN (...)` 的占位符由 `"?" * len(run_ids)` 生成、值走参数绑定（`repository.py:308-311`）；其余查询均为 `?` 占位符。未发现字符串拼接 SQL。
- 级联删除：`PRAGMA foreign_keys = ON`（`repository.py:199`）+ 各子表 `ON DELETE CASCADE`；`delete_workspace` 单事务删除；`tests/repository/test_cascade.py` 3 项在全量回归中通过。
- 合成数据守卫 `assert_synthetic`：拒收非 `resumematrix/v1` 契约、非合成 id、超 1 MB payload、禁 key（真实会话标记）；`seed_workspace_from_fixtures` 只读冻结 fixture。
- 未发现问题。唯一注意：fixture JSON 以 `read_text` + `json.loads` 加载、无文件大小上限（T012 L-01 已记；本地文件、非远程风险）。

### 1.2 CLI / 批处理 / 报告（src/resumematrix/cli/ + src/resumematrix/report/）

- `src/resumematrix/cli/__init__.py`（1330 行）、`src/resumematrix/cli/batch.py`（451 行）、`src/resumematrix/cli/verify_release.py`（196 行）、`src/resumematrix/cli/__main__.py`、`src/resumematrix/report/report.py`（328 行）：全部已读。
- `verify-release`：依次跑全量 pytest、verify-s0（100 次）、UI vitest、UI build，最后核对 `S0_METRICS.json` 三哈希与硬编码冻结值一致且 verdict PASS；任一步失败 exit 1 并打印失败步骤尾部。审查员实测通过（见 INDEPENDENT_REVIEW.md）。
- `run-matrix`：矩阵跑两遍比对三哈希；`--db` 时先建/验工作区、查重 run_id，再写导出文件；`run_id` 以正则 `[A-Za-z0-9][A-Za-z0-9_-]{0,127}` 校验（亦作导出文件名，防路径穿越）。
- `export-report`：审查员实测（`/tmp/t013db`）：run-matrix PASS 后导出，`oracle_comparison` 为 null、`old_path_hash`/`new_path_hash` 为 null，但 verdict 仍为 PASS——verdict 只由矩阵单元门控计算，不依赖终态；JSON 中 `oracle_comparison_note` 明文说明原因（见 P2-09）。行为诚实、已披露。
- `canonical_bytes`：按 `CANONICAL_HASH.md` R1–R7 规范化，拒收 UUID/绝对路径字符串与非有限浮点（抛 ValueError）；但深嵌套输入抛 `RecursionError`（P2-01）。
- `validate-fixtures` 的迷你 checkpoint 校验器与 `tests/contracts/helpers.py` 均为冻结子集实现，文档已明说不能当通用校验器用；生产校验在 T004 `validation.py`。
- `verify-review-pack` 不存在于冻结候选（`--help` 无此子命令），由审查员最小实现（见 INDEPENDENT_REVIEW.md §5 与 `src/resumematrix/cli/verify_review_pack.py` 文件头）。

### 1.3 UI（ui/src/，1326 行）

- `ui/src/App.tsx`、`ui/src/main.tsx`、`ui/src/data/backend.ts`、`ui/src/graph-compare/GraphCompare.tsx`、`ui/src/graph-compare/deriveGraph.ts`、`ui/src/components/graph/GraphView.tsx`、`ui/src/components/graph/layout.ts`、`ui/src/compatibility-matrix/CompatibilityMatrix.tsx`、`ui/src/compatibility-matrix/matrixModel.ts`、`ui/src/case-evidence/CaseEvidence.tsx`：全部已读。
- UI 不推断分类：`backend.ts` 声明分类/first_fork/blocking_reason/witness_id 一律照抄后端矩阵原文；`matrixModel.ts` 的计数、筛选、排序均由后端 `actual_class` 派生；单元格文字分类 + 短码 + title/aria-label，颜色不是唯一信号。
- `ui/dist/data/COMPATIBILITY_MATRIX.json` 与 `artifacts/s0/COMPATIBILITY_MATRIX.json` 审查员比对逐字节内容相等（168 例、72/48/48/0）；`WITNESS_MATRIX.json` 含 168 例见证矩阵。
- vitest 55/55 通过（审查员实测）；`npm run build` 由 verify-release 覆盖。

### 1.4 测试真值（tests/，1049 个 assert，全量 358 passed）

- 抽查方法：grep `Mock|mock|monkeypatch|patch(`——测试中无 `unittest.mock` 打补丁、无 monkeypatch；“mock”只出现在工具 Mock 合约数据（`mock_result`）本身，那是被测契约的一部分，不是测试替身。未发现断言恒真（`assert True` 类）或“实际值与自身比较”的自指断言；1049 个 assert 中绝大多数对照冻结标签/冻结路径/显式构造的期望值。
- 168 例矩阵测试对照冻结 `EXPECTED_LABELS.json`（非生产代码反推）；Oracle 测试对照冻结 `expected_old_path`；见证矩阵测试对照 fixture 见证的 operation/from/to；边界测试用显式 64/65、128/129 阈值。
- 两处诚实钉住而非掩盖：`tests/security/test_security.py:269-275` 把约 1500 层嵌套抛 `RecursionError` 的行为钉为预期（P2-01 的现状）；`tests/regression/test_unknown_constructs.py:61-65` 覆盖未知 mutation code 抛错（T011 修复）。
- 缺陷：子集调用次序敏感（P1-03）。另：T011 交接记录回归初版 3 项失败均为“测试断言与真实行为不符，已按实测修正测试、未改生产代码迎合测试”，做法正确，有书面记录。

### 1.5 隐私 / 安全 / 许可证 / 文档（docs/ + SBOM + THIRD_PARTY_NOTICES）

- `docs/PRIVACY.md`、`docs/SECURITY.md`、`docs/DEPENDENCIES.md`、`SBOM.json`、`THIRD_PARTY_NOTICES.md`、`README.md`：已读。内容与实测一致：全合成数据、无外连、无遥测、回环绑定；207 个 npm 包许可证经锁文件 + 本地包元数据逐项核验（0 UNKNOWN，均为 MIT/ISC/Apache-2.0/BSD 类宽松许可证）；项目自身许可证未声明（README 与 DEPENDENCIES §5 明说不代选，见 P2-07）。
- `npm audit --omit=dev` 审查员实测仍被拦截（审计端点 403 policy_denied），207 个包已知漏洞状态 NOT_TESTED（P2-06）。
- Windows NOT_TESTED（P2-08）；离线扫描 `tests/regression/offline_scan.py` 实测 0 findings（T011 报告；审查员未重跑该脚本，但全量 pytest 含 `tests/regression/test_offline.py` 3 项并通过）。

### 1.6 打包脚本与发布流程

- 本仓库尚无 `release/` 目录与打包脚本（T014 任务）；发布清单在实施计划 §12.2，T014 待做。`verify-release` 的冻结哈希硬编码在 `verify_release.py:EXPECTED_HASHES`，与 S0 冻结值一致（审查员核对三哈希与 S0 报告一致）。
- `pyproject.toml`（setuptools editable 安装，`requires-python >=3.12,<3.13`）与 `ui/package.json`（private，React 19、vitest 3、vite 6）已读；无 license 字段（P2-07）。

## 2. 已知遗留项逐项复核（不照抄施工员说法，审查员自己验证）

| # | 遗留项 | 审查员复核结论 |
|---|---|---|
| G02 | false 分支无 golden 覆盖 | 属实。24 checkpoint 的 `approved` 仅 True/缺失；但 Oracle 与 T004 在合成 `approved=False` 探针上路径/终态一致（P-B）。见 P2-03 |
| HASH | oracle_comparison / migration_witnesses 未单独落盘 | 属实。两者以内嵌对象存于 `RESUME_ORACLE_REPORT.json`，哈希按规范化字节算并记于 `S0_METRICS.json` / `REPEAT_HASHES.json`；审查员重算三哈希与冻结值一致。见 P2-04 |
| ORDER | 事件顺序与项目书 §8.1 字面不同 | 属实。`tool_intent` 先于 `state_write`；Oracle、S0 引擎、T004 引擎三方一致，比较不受影响；三处 docstring 均写明因果顺序。见 P2-05 |
| DEPTH | 约 1500 层嵌套抛 RecursionError 而非干净校验问题 | 属实，审查员复现。fail-loud（不静默接受、不产生错误 PASS），但中止运行而非产出 `UNVERIFIABLE`。见 P2-01 |
| AUDIT | npm audit 未能运行，207 包漏洞状态 NOT_TESTED | 属实，审查员重跑仍 403 拦截。见 P2-06 |
| LICENSE | 项目自身许可证未声明 | 属实。无 LICENSE 文件；`pyproject.toml` 与 `ui/package.json` 均无 license 字段；文档明说不代选，须 Sam 决定。见 P2-07 |
| WINDOWS | Windows NOT_TESTED | 属实。全部检查在 Linux 云 VM；路径穿越测试含 `..\escape` 输入形式，但未在 Windows 上执行。见 P2-08 |
| EXPORT | export-report 的 Oracle 对照终态为 null | 属实，审查员实测。仓库只存矩阵单元与见证；导出 JSON 的 `oracle_comparison_note` 明文说明；verdict 由矩阵门控计算。见 P2-09 |

## 3. 本包发现

### P1-03 — 子集调用 `pytest -q tests/regression tests/security` 收集失败（4 个错误；次序敏感的 conftest 命名冲突）

- 严重级别：P1（测试真值/可运行性：任务书指定的回归抽查命令本身跑不通）
- 文件：`tests/regression/conftest.py`、`tests/security/conftest.py`；引用方 `tests/regression/test_boundaries.py:19`、`tests/regression/test_regression_determinism.py:16`、`tests/regression/test_regression_matrix.py:12`、`tests/regression/test_state_protection.py:16`（另有 `tests/classifier/test_classifier.py`、`tests/compare/test_compare.py`、`tests/compare/test_matrix.py`、`tests/witness/test_witness.py`、`tests/witness/test_witness_matrix.py` 同样用裸 `from conftest import ...`）
- 复现步骤（审查员实测，退出码非 0）：`cd ~/workspace/p019-resumematrix && .venv/bin/python -m pytest -q tests/regression tests/security` → `4 errors during collection`：`ImportError: cannot import name 'control_setup' / 'EXPECTED_HASHES' from 'conftest' (/home/hatch/workspace/p019-resumematrix/tests/security/conftest.py)`。即裸 `from conftest import X` 解析到了 `tests/security/conftest.py`，而非 `tests/regression/conftest.py`。
- 实际行为 vs 预期：实际——该次序下 4 个回归测试模块收集失败、0 个用例执行；预期——任一次序/子集组合都应收集并运行。反向次序 `pytest -q tests/security tests/regression` 通过（74 passed）；单独跑各通过（regression 41、security 33）；全量 `pytest -q` 通过（358 passed）。
- 根因：各测试目录的 `conftest.py` 共享顶层模块名 `conftest`，且 tests/ 下无 `__init__.py`；pytest 缓存的 `conftest` 模块以先导入者为准，`from conftest import` 的解析结果依赖收集次序。
- 影响范围：全量门禁与 verify-release 不受影响（它们跑全量）；但任务书写明的抽查命令与任何“先 regression 后 security”的子集调用都会失败，回归抽查不可按文档执行。
- 建议处置：给 tests 各子目录加 `__init__.py` 并改用包内相对导入，或把裸 `from conftest import` 改为按目录隔离的导入方式；补一条“两种次序的子集调用均通过”的回归检查。

### P2-01 — 嵌套深度无显式上限：约 1500 层抛 RecursionError

- 严重级别：P2（fail-loud，非 fail-open；本地输入，无远程风险）
- 文件：`src/resumematrix/engine/validation.py:398`（`validate_state_schema` 内 `_check_prop` 递归）、`src/resumematrix/cli/__init__.py:355`（`canonical_bytes` 递归）、另 `src/resume_engine_s0/engine.py` 的 `_value_ok` 与 `src/resumematrix/cli/__init__.py:117` 的 `_check_value` 同为无界递归
- 复现步骤：构造 1500 层嵌套 object 的 state schema，调 `validate_state_schema({"properties": {"a": <deep>}})`；或对等深嵌套值调 `canonical_bytes`。审查员实测（探针 P-E）：两者均抛 `RecursionError`；深度 100/500/900 按 T012 记录可正常校验。
- 实际行为 vs 预期：实际——未捕获异常，中止运行；预期——返回干净校验问题（如 `too_deep`），引擎产出 `unverifiable` trace。现状已被 `tests/security/test_security.py:269-275` 钉住（测试名 `test_extreme_nesting_fails_loud_not_silent`）。
- 建议处置：加 `MAX_DEPTH`（如 100）并在超限时返回校验问题；`canonical_bytes` 同理；更新钉住测试。T014 前完成即可，不阻塞本次审查结论之外的发布判断。

### P2-02 — 发运管线跑的是 S0 引擎 + 内联比较 + fixture 见证，而非 T004/T005/T006

- 严重级别：P2（架构债；等价性已在冻结集上证明）
- 文件：`src/resumematrix/cli/__init__.py:859`、`src/resumematrix/cli/__init__.py:904`（`run_matrix_data` 调用 S0 `_engine_resume_new`）；`src/resumematrix/cli/__init__.py:859` 附近内联 `exact_diff` / `semantic_equal` / `_protected_loss`；`src/resumematrix/cli/__init__.py:890` 起直接取用 `case["migration_witness"]`
- 复现步骤：grep 证明 `src/`（除测试注入外）无任何模块 import `resumematrix.engine` / `resumematrix.compare` / `resumematrix.classifier` / `resumematrix.witness`；`run-matrix` / `verify-s0` / `verify-release` 均走 `run_matrix_data`（S0 路径）。
- 实际行为 vs 预期：实际——T004 引擎、T005 比较/分类、T006 见证派生只在测试中被调用；发运分类依赖 fixture 自带的见证做“应用后重跑验证”（见证本身来自同一 fixture 包，非独立派生）。预期——按实施计划 §8.2 第 4 步，T004–T006 应“接管”核心逻辑。等价性证据：审查员 P-A（T004/T005/T006 管线 168/168 与标签一致）+ Q2（S0 vs T004 差分 fuzz 181 对 0 分歧）+ `tests/witness/test_witness_matrix.py` 全矩阵测试。
- 建议处置：T014 前二选一——（a）把发运管线切到 T004/T005/T006 并重跑三哈希核对不变；或（b）书面确认 S0 路径为发运路径、T004–T006 为平行验证实现，并把 `test_witness_matrix` 的等价断言列为必跑门禁。

### P2-03 — G02 false 分支仍无 golden 覆盖

- 严重级别：P2（覆盖缺口；逻辑本身已验证）
- 文件：`fixtures/s0/CHECKPOINT_GOLDENS.json`（全部 24 个 checkpoint 的 `state.approved` 仅为 `true` 或缺失）、`fixtures/s0/EXPECTED_LABELS.json`（无 `approved=false` 案例）、`fixtures/s0/README.md:74`
- 复现步骤：统计 24 个 checkpoint 的 `state.approved` 取值（审查员探针 P-B：仅 `True`/`None`）；另取任一 G02 checkpoint 置 `approved=False`，Oracle 与 T004 均走 `check.approved → terminal` 且终态一致。
- 建议处置：后续 fixture 扩展任务加一个 `approved=false` 的 G02 golden checkpoint；在此之前不得宣称 golden 覆盖了该分支。

### P2-04 — 哈希目标 oracle_comparison / migration_witnesses 未单独落盘

- 严重级别：P2（文件形态缺口；哈希值本身已验证）
- 文件：`artifacts/s0/RESUME_ORACLE_REPORT.json`（两者为内嵌对象）、`contracts/CANONICAL_HASH.md:57`（§5 定义三目标）
- 复现步骤：列 `artifacts/s0/`，无 `oracle_comparison.json` / `migration_witnesses.json`；但 `S0_METRICS.json` / `REPEAT_HASHES.json` 所记三哈希与冻结值一致（审查员 verify-s0 重跑确认）。
- 建议处置：T014 冻结时补写两个独立文件，或书面接受内嵌形态并更新 `CANONICAL_HASH.md`。

### P2-05 — 事件顺序与项目书 §8.1 字面不同

- 严重级别：P2（文档与实现字面不一致；三方实现一致）
- 文件：`~/workspace/P019_PROJECT_BOOK.md` §8.1（字面 `state_write → tool_intent`）；`oracle/reference_oracle/oracle.py:20`、`src/resumematrix/engine/engine.py:22`、`src/resume_engine_s0/engine.py`（实现均为 `tool_intent` 先于该工具的 `state_write`，因写值即 mock 结果）
- 复现步骤：任取含工具节点的案例 trace，检查事件顺序。
- 建议处置：以 ADR 或修订项目书文字为准（实现为准已写入 S0 报告诚实说明第 3 条）。

### P2-06 — npm audit 未能运行，207 个 npm 包已知漏洞状态 NOT_TESTED

- 严重级别：P2（合规缺口；许可证层面已补核验）
- 文件：`ui/package-lock.json`（207 包）；`docs/DEPENDENCIES.md:84`（许可证逐项核验 0 UNKNOWN）
- 复现步骤：`cd ui && npm audit --omit=dev` → 审计端点返回 403（`policy: 'zz_managed_internal_spaces_package_registries'`，`POST /-/npm/v1/security/audits/quick` 被拒）。审查员 2026-11-08 ~03:53 GMT 重跑，同样拦截。
- 建议处置：在未拦截网络上重跑 `npm audit` 并归档结果；分发前完成。

### P2-07 — 项目自身许可证未声明

- 严重级别：P2（须 Sam 决定；不得代选）
- 文件：仓库根（无 `LICENSE` 文件）；`pyproject.toml`、`ui/package.json`（均无 license 字段）；`docs/DEPENDENCIES.md:105`
- 复现步骤：`ls LICENSE*` 不存在；grep license 字段为空（`docs/DEPENDENCIES.md` §5 已如实记录）。
- 建议处置：冻结/分发前由 Sam 选定许可证并补 LICENSE 文件；此前不得以已授权姿态分发。

### P2-08 — Windows NOT_TESTED

- 严重级别：P2（环境覆盖缺口）
- 文件：`environment/ENVIRONMENT_BASELINE.md:16`（仅云 VM）；`docs/SECURITY.md` 相关章节
- 复现步骤：全部审查员检查均在 Linux 云 VM（Python 3.12.3、Node v24.22.1）上运行；无 Windows 实测记录。
- 建议处置：发布 Windows 相关声明前在 Windows 上跑通门禁；路径穿越测试虽覆盖 `..\escape` 输入形式，但未在 Windows 上执行。

### P2-09 — export-report 的 Oracle 对照终态为 null（仓库只存矩阵单元与见证）

- 严重级别：P2（已披露的已知行为；verdict 计算不受影响）
- 文件：`src/resumematrix/cli/batch.py:231`（`cmd_export_report` 以 `comparison=None` 调用）、`src/resumematrix/report/report.py:build_report`（`oracle_comparison_note`）
- 复现步骤：`run-matrix --db /tmp/t013db/repo.sqlite --workspace ws1 --create-workspace` 后 `export-report`，读导出 JSON：`oracle_comparison` 为 null，矩阵单元 `old_path_hash`/`new_path_hash` 为 null，`verdict` 仍为 PASS，`oracle_comparison_note` 明文说明原因（审查员实测）。
- 建议处置：接受为已披露行为；如需完整对照，重新 `run-matrix`。

### P2-10 — compare_traces 空路径边缘：wrong_recovery_node 与 resume_start_equal 不一致

- 严重级别：P2（边缘不一致；无实际误判）
- 文件：`src/resumematrix/compare/compare.py:367-370`
- 复现步骤：以 `node_path=[]`、`events=[]` 的 reference trace 与正常 actual trace 调 `compare_traces`（审查员探针 P-H）：`resume_start_equal=False`，但 `wrong_recovery_node` 保持 `False`（仅当两侧语义路径均非空时才赋值）。
- 实际行为 vs 预期：仅畸形/blocked trace 可达；分类器规则 1（unverifiable）与规则 2（blocked）主导，不会把该情形判为 COMPATIBLE。
- 建议处置：把空路径分支的 `wrong_recovery_node` 置为与 `resume_start_equal` 一致，或加注释说明；低优先级。

### P2-11 — T004 validate_checkpoint 不校验 graph_version / state_schema_version / graph_id 缺失

- 严重级别：P2（校验不完备；无实际影响）
- 文件：`src/resumematrix/engine/validation.py:331`（`validate_checkpoint`）
- 复现步骤：取 `CP-G01-P01`，分别删 `graph_version`、`state_schema_version`、`graph_id` 后调 `validate_checkpoint`，均返回 valid、无问题（审查员实测；`run_id` 缺失亦然，但 `run_id` 在 CLI 迷你校验器中是允许的附加字段）。
- 实际行为 vs 预期：恢复执行不使用这些字段，故无误判；但与契约“必需字段”口径不一致，且与 `cli/__init__.py:117` 的迷你校验器（要求齐全）行为不同。
- 建议处置：在 `validate_checkpoint` 中补必需字段存在性检查，或书面说明引擎层不负责版本字段校验。
