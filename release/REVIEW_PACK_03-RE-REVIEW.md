# P019 ResumeMatrix — T013 复审报告（独立复审，PASS）

- 复审对象：HEAD `563a428`（FIX-P1-02 交接包提交；工作树干净），含三项 P1 修复提交 `190f00f`（P1-01）、`bb2069d`（P1-03）、`5bc3bf1`（P1-02）。
- 复审员：与 T001–T012 施工、FIX-P1-01/02/03 修复、T013 首轮审查（会话 `e6eac8db`）全部独立的全新会话（`0d6552b1`）；未参与任何构建与修复；结论只依据复审员自己读代码、跑命令、写探针复现的结果，不只采信修复报告。
- 复审日期：2026-11-08 GMT。
- 首轮审查记录未动：`review/INDEPENDENT_REVIEW.md`、`review/REVIEW_PACK_01.md`、`review/REVIEW_PACK_02.md`、`review/REVIEW_INDEX.md` 均未修改；本文件为新增的复审记录。
- 交接包：`evidence/handoffs/T013-REVIEW/`（SUMMARY、CHANGED_FILES、COMMIT、TEST_COMMANDS、TEST_LOGS 真实日志、EVIDENCE、SHA256SUMS、KNOWN_LIMITATIONS、ROLLBACK）。

## 结论：T013 复审 PASS

- P0：**0 项**（无新 P0）。
- P1：**0 项**——首轮 3 个 P1（P1-01、P1-02、P1-03）经复审员独立复现，**全部清零**。
- P2：**13 项**——首轮 11 个 P2 处置**全部仍成立**（逐项见 §4）；复审新发现 **2 个 P2**（N-01、N-02，见 §3），均不阻塞，可延期至 T014 或之后按处置执行。
- 全量门禁与三哈希全部通过且与冻结值一致（见 §5）。

## 1. P1 复核（方法与结果）

复审员自写探针 `/tmp/t013_rereview_probes.py`（与三份修复报告的复现脚本无关，方法与输入独立构造；副本存于交接包 `EVIDENCE/rereview-probes.py`），在 HEAD `563a428` 上运行：**27 项检查，0 失败**（日志 `TEST_LOGS/rereview-probes.log`）。探针只用深拷贝的合成输入，不触碰任何冻结 fixture/契约/Oracle 文件。

### P1-01 — build_new_contracts 悬空引用现抛 ValueError：清零 ✓

- 修复位置：`src/resumematrix/cli/__init__.py`，M01–M06 各分支在引用目标缺失时抛 `ValueError`（M06 校验先于任何变更）。
- 复审员复现（均应抛 `ValueError`，实测全部抛出，消息含 code 与缺失引用）：
  - 任务指定：`CASE-CP-G01-P01-M01`，`change.old_node_id` → `no.such.node` → `ValueError: M01: old_node_id 'no.such.node' not found in graph 'G01-linear'`。
  - 任务指定抽查：M03 `old_state_key` → `no_such_key` → `ValueError: M03: old_state_key 'no_such_key' not found in state schema properties`；M05 `old_tool_name` → `no_such_tool` → `ValueError: M05: old_tool_name 'no_such_tool' not found in tool contracts`；M06 `target_tool` → `no_such_tool` → `ValueError: M06: target_tool 'no_such_tool' not found in tool contracts`。
  - 额外覆盖：M02 `target_node` → `no.such.node` 抛错；M04 `field` → `no_such_field` 抛错；M06 `removed_parameter` → `no_such_param`（目标工具 `lookup` 存在、参数不存在）抛错。
  - M06 `renamed_parameter`：冻结 M06 案例无此字段，复审员未就此单独构造（修复方回归测试以合成 `{"old": "no_such_param", "new": "query_key"}` 覆盖，见 §2 检查，方法合法）。
- 正向对照（修复不得破坏正常矩阵）：M01–M06 各取 CP-G01-P01 真实案例 + 1 个 CTRL 案例，全部正常构建、无抛错。
- 结论：P1-01 清零。冻结 168 例不受影响（全量门禁 374 通过、verify-s0 168/168 佐证）。

### P1-02 — build_recorded_calls 双缺现抛 ValueError：清零 ✓

- 修复位置：`src/resumematrix/cli/__init__.py:461` 起（`build_recorded_calls`），原 `continue` 改为抛 `ValueError`，并顺带修正原条件 `a or b and c` 的优先级歧义（现显式括号）。
- 复审员复现：
  - 任务指定：取 `CP-G01-P03`（基线已完成 `tool.lookup` 调用 1 条，参数 `{"key": "synthetic-item-03"}`），删 `state.lookup_key` 与 `state.lookup_result` → `ValueError: build_recorded_calls: cannot derive parameters for completed 'tool.lookup' in checkpoint 'CP-G01-P03': both state['lookup_key'] and state['lookup_result'].item are missing`，不再静默返回 `[]`。
  - 单缺行为与冻结基线一致：只删 `lookup_key` 或只删 `lookup_result`，调用仍被派生，参数与基线逐字相同（`{"key": "synthetic-item-03"}`）。
  - `lookup_result` 存在但无 `item`：与双缺同等处理，抛 `ValueError`。
  - 矩阵层面：对双缺的 CP-G01-P03 跑 `run_matrix_data`，`ValueError` 向上传播、矩阵未静默完成（fail-loud，符合修复方 Scheme A 的设计；`run_matrix_data` 无 try/except 包裹该调用，复审员已核对调用链）。
- 结论：P1-02 清零。冻结 168 例不受影响（`lookup_key` 恒在，全量门禁佐证）。

### P1-03 — 子集次序敏感的 conftest 冲突：清零 ✓（限任务书指定命令）

- 修复位置：`tests/regression/` 5 个测试文件的裸导入改为 `from tests.regression.conftest import ...`；新增空 `tests/regression/__init__.py`、`tests/security/__init__.py`；`test_offline.py` 的 `import offline_scan` 改为包导入。两个 conftest.py 内容一字未动，无 `src/` 改动。
- 复审员复现（实测，非采信报告）：
  - `.venv/bin/python -m pytest -q tests/regression tests/security` → **90 passed**，退出码 0（修复时 83，+7 为 FIX-P1-02 新增测试）。
  - `.venv/bin/python -m pytest -q tests/security tests/regression` → **90 passed**，退出码 0。
  - 全量 `.venv/bin/python -m pytest -q` → **374 passed**，退出码 0。
- 结论：任务书指定的两条子集命令均通过，P1-03 清零。但同一缺陷类在其他目录对上仍存在，见新发现 N-01（P2）。

## 2. 修复引入新问题的检查（回归、行为变更、测试真值）

复审员逐行读过三份修复 diff（`190f00f`、`bb2069d`、`5bc3bf1` 对 `src/resumematrix/cli/__init__.py` 与测试文件的改动），并核对新增回归测试：

- `cli/__init__.py` 两处改动：
  - P1-01 的 6 处 guard 只在引用缺失时抛错，正向对照（§1）证明所有真实案例与 CTRL 仍正常构建；M06 校验在变更前执行，同一工具内无“先改一半再抛错”的路径；`CTRL` 分支未动。
  - P1-02 的 `continue` → `raise` 只影响此前静默丢弃的分支；可派生情形的参数构造代码一字未动，单缺对照（§1）证明行为与基线一致。原优先级歧义的修正使条件语义与注释一致，无行为外溢。
  - 未发现新的 fail-open 路径：两处改动均为 fail-closed 方向，且全量 374 测试 + verify-s0/verify-release 全部通过。
- `conftest` 包化：只改 import 行与新增两个空 `__init__.py`；复审员 grep 确认 `tests/regression` 与 `tests/security` 内已无裸 `from conftest import`；断言一字未动。`tests/` 根目录仍无 `__init__.py`，未改变其他包的模块名。
- 测试真值检查：
  - `test_unknown_mutation_code_raises` 的循环改动（每 code 取各自真实案例）是**加强而非放水**：旧写法复用 M01 change 字典，P1-01 修复后对 M03/M04/M05/M06 本应抛错，旧断言“已知 code 仍能构建”在新语义下是错的；新写法逐 code 取真实案例，断言仍为“已知 code 能构建、未知 code 抛错”，语义与 T011 原意一致。复审员正向对照独立验证了同一结论。
  - FIX-P1-01 的 M06 `renamed_parameter` 回归测试先把 `removed_parameter`/`renamed_parameter` 置 `None` 再单设其一，是合法的合成输入构造（冻结案例本身无 renamed 字段），不构成真值问题。
  - 374 测试中未发现 mock/patch 掩盖、自指断言等新真值问题（复审范围限于三份修复 diff 涉及的文件；全量测试真值首轮已审过）。
- **无新 P0/P1。** 新发现 2 个 P2，见 §3。

## 3. 新发现（复审期间发现，按级别分级）

### N-01（P2）— conftest 顶层同名冲突在 compare / witness / classifier 目录对上仍存在

- 文件：`tests/compare/test_compare.py:17`、`tests/compare/test_matrix.py:22`、`tests/witness/test_witness.py:28`、`tests/witness/test_witness_matrix.py:38`、`tests/classifier/test_classifier.py:18`（仍用裸 `from conftest import ...`）；`tests/compare/conftest.py`、`tests/witness/conftest.py`、`tests/classifier/conftest.py`（仍以顶层模块名 `conftest` 加载）。
- 复现步骤（复审员实测，HEAD `563a428`）：
  - `.venv/bin/python -m pytest -q tests/compare tests/witness` → **2 errors during collection，退出码 2**：`ImportError: cannot import name 'enter' from 'conftest' (.../tests/witness/conftest.py)`（`test_compare.py`）、`cannot import name 'run_witnessed'`（`test_matrix.py`）。反向次序同样 2 errors。
  - `.venv/bin/python -m pytest -q tests/witness tests/classifier` → **2 errors，退出码 2**：`cannot import name 'case_by_id'`、`cannot import name 'raw_diff_for'` 均解析到 `tests/classifier/conftest.py`。反向次序同样失败（复审员在组合扫描中确认双向均失败，日志见 `TEST_LOGS/subset-witness-classifier.log`）。
  - 对照：`tests/compare tests/classifier` 双向均 74 passed——仅因两份 conftest 内容逐字节相同（`diff` 无输出），属于运气，与首轮 P1-03 反向通过的原因相同；`tests/engine tests/witness` 75 passed、`tests/engine tests/compare` 86 passed（engine 已用包导入）。
- 根因：与 P1-03 同一根因（pytest prepend 模式下各目录 `conftest.py` 共享顶层 `conftest` 槽位），FIX-P1-03 只包化了 regression/security 两处，残留的 5 个裸导入文件未处理。
- 定级 P2 而非 P1：任务书指定的子集命令与全量门禁均通过；失败是 loud 的收集错误（不静默、不误判、不影响冻结矩阵与三哈希）；无任何门禁依赖这些组合。
- 建议处置：与 FIX-P1-03 同法包化 `tests/compare`、`tests/witness`、`tests/classifier` 的导入（或加 `__init__.py`），并补“全部两两子集组合均能收集”的检查；T014 前或 T014 内完成。

### N-02（P2）— M06 对“无参数操作”的 change 静默按无变更处理

- 文件：`src/resumematrix/cli/__init__.py`，`build_new_contracts` M06 分支。
- 复现步骤（复审员探针 `/tmp/t013_edge.py`，日志 `TEST_LOGS/edge-m06-noop.log`）：取 `CASE-CP-G01-P01-M06`，把 `renamed_parameter` 置为 `{}`（畸形：缺 `old`）→ **无错、正常构建**；把 `removed_parameter` 与 `renamed_parameter` 均置 `None` 且无 `added_parameter`（change 未命名任何参数操作）→ **无错、正常构建**，返回除版本号外与旧版相同的工具契约。
- 原因：guard 以 `if change.get("renamed_parameter"):` 判断，空 dict 为 falsy 而跳过校验；无参数操作时无任何分支触发，函数自然落到仅改版本号的返回。
- 定级 P2：引用目标（工具）存在，不是 P1-01 定义的悬空引用；空 change 在语义上确可读作“无操作”；冻结案例中无此形态，无实际误判。属于输入形态校验的残缺口，与 P1-01 同类但更弱。
- 建议处置：M06 在 `renamed_parameter`/`removed_parameter` 出现但形态非法（如 `{}`、缺 `old`）时抛 `ValueError`；或书面确认“无参数操作的 M06 change 等价于 CTRL”。低优先级，不阻塞 T014。

## 4. 首轮 11 个 P2 处置复核（逐项）

复审员对每项做了独立重验（方法见各条；未复验的记明原因）。**11 项全部仍成立**，无任何一项因三份修复而改变：

| P2 | 复核方法与结果 | 结论 |
|---|---|---|
| P2-01 嵌套无上限 RecursionError | 复审员重跑：1500 层嵌套 schema 调 `validate_state_schema` 抛 `RecursionError`；同深嵌套值调 `canonical_bytes` 抛 `RecursionError`（注：首轮探针的 schema 构造须为 `properties` 逐层嵌套，复审员初版用了错误形态未触发，已纠正重跑确认）。`tests/security/test_security.py:269` 钉住行为未动。 | 仍成立 |
| P2-02 发运管线走 S0 引擎+内联比较+fixture 见证 | grep + 读码：`run_matrix_data`（`cli/__init__.py:905` 起）仍调用 `_engine_resume_new`（S0 引擎，`:949`）、内联 `exact_diff`（`:957`）、fixture `migration_witness`（`:963`）；`src/resumematrix/cli/__init__.py` 全文无 `import resumematrix.engine/compare/classifier/witness`。三份修复未动该路径。 | 仍成立 |
| P2-03 G02 false 分支无 golden 覆盖 | 复审员重算：24 个 checkpoint 的 `state.approved` 取值仅 `True`/缺失，无 `False`。 | 仍成立 |
| P2-04 哈希目标未单独落盘 | 列 `artifacts/s0/`：仅 `COMPATIBILITY_MATRIX.json`、`REPEAT_HASHES.json`、`RESUME_ORACLE_REPORT.json`、`S0_METRICS.json`、`S0_VERDICT.md`，无 `oracle_comparison.json` / `migration_witnesses.json`；三哈希仍与冻结值一致（§5）。 | 仍成立 |
| P2-05 事件顺序与项目书 §8.1 字面不同 | `oracle/reference_oracle/oracle.py:18-19` docstring 仍明文写 `tool_intent` 先于该工具的 `state_write`；三份修复未动 Oracle/引擎。 | 仍成立 |
| P2-06 npm audit 未能运行 | 复审员重跑 `cd ui && npm audit --omit=dev`：审计端点仍 403 拦截（`POST /-/npm/v1/security/audits/quick`，policy `zz_managed_internal_spaces_package_registries`），207 包漏洞状态仍 NOT_TESTED（日志 `TEST_LOGS/npm-audit.log`，退出码 1）。 | 仍成立 |
| P2-07 项目许可证未声明 | `ls LICENSE*` 仍不存在；三份修复未动。 | 仍成立 |
| P2-08 Windows NOT_TESTED | 无新增 Windows 实测记录；复审全部在 Linux 云 VM（Python 3.12.3）上运行；三份修复未动。 | 仍成立 |
| P2-09 export-report Oracle 终态 null | 复审员实测（`/tmp/t013rr`）：`run-matrix` PASS 后 `export-report --run-id batch-001`，导出 JSON 的 `oracle_comparison` 为 `None`、`verdict` 仍为 `PASS`，`oracle_comparison_note` 明文说明原因（仓库只存矩阵单元与见证）。行为与首轮一致、已披露。 | 仍成立 |
| P2-10 compare 空路径边缘不一致 | 复审员以 reference `node_path=[]/events=[]`、actual 含 `node_enter` 事件的 trace 调 `compare_traces`：`resume_start_equal=False` 而 `wrong_recovery_node=False`，与首轮一致（注：语义路径取自 events 的 `node_enter`，复审员初版误用空 events 得到双空分支 `True`，已按源码纠正重跑）。`compare.py:367-370` 未动。 | 仍成立 |
| P2-11 validate_checkpoint 不校验版本/图字段缺失 | 复审员取 `CP-G01-P01` 分别删 `graph_version`、`state_schema_version`、`graph_id` 后调 `validate_checkpoint(cp)`（单参，首轮写法一致），均返回 valid、无问题。`validation.py:331` 未动。 | 仍成立 |

## 5. 复审员独立跑的验收数字

全部命令在 `~/workspace/p019-resumematrix`、HEAD `563a428`、工作树干净下运行；Python 为 `.venv/bin/python`（3.12.3），日志见交接包 `TEST_LOGS/`。

| 命令 | 结果 | 退出码 |
|---|---|---|
| `.venv/bin/python -m pytest -q` | **374 passed**（47.58s；= 首轮基线 358 + P1-01 的 9 + P1-02 的 7） | 0 |
| `.venv/bin/python -m pytest -q tests/regression tests/security` | **90 passed**（10.41s） | 0 |
| `.venv/bin/python -m pytest -q tests/security tests/regression` | **90 passed**（10.25s） | 0 |
| `.venv/bin/python -m resumematrix.cli verify-s0` | **PASS**（168/168 标签；48/48 INCOMPATIBLE；静默丢失 0；错节点 0；误阻断 0/72；100 次 identical=True） | 0 |
| `.venv/bin/python -m resumematrix.cli verify-release` | **PASS**（pytest / verify-s0 / ui-tests / ui-build / hash-check 全 PASS） | 0 |
| `.venv/bin/python -m resumematrix.cli verify-review-pack` | **PASS**（60 个关键文件齐全；2 个审查包；14 项发现双向一致） | 0 |
| 复审员探针 `/tmp/t013_rereview_probes.py` | **27 项检查，0 失败** | 0 |
| `npm audit --omit=dev`（`ui/`） | 审计端点 403 拦截，NOT_TESTED（P2-06） | 1 |

三哈希（verify-release 的 hash-check PASS，且与冻结值逐字一致）：

- `compatibility_matrix_sha256`：`8ea8cceaa257bccf81d62c598c7a0a336a2646d8ef8c433d12b95c13970a2d75`
- `oracle_comparison_sha256`：`e53dfb7f8eb8dfb778c9203aa06f4f109d0874869f5741b8476076fbe4c170c4`
- `migration_witnesses_sha256`：`37243bcd7abe60c21068b96f55b8d6fd8c45744545ff2e8811c8e3a3c953fc91`

## 6. 局限与未测项

- 复审未碰 Drive、GitHub，未向 Sam 发消息，未修改任何产品源码（只写本复审报告与交接包）；除读代码、跑命令、写 `/tmp` 探针外，未改动仓库任何文件直至提交本报告与交接包。
- 未在 Windows 上验证（P2-08）；未跑 Playwright e2e；未做第三方安全审计。
- 复审探针脚本在 `/tmp`（`/tmp/t013_rereview_probes.py` 等），副本已存入交接包 `EVIDENCE/` 以便重跑；探针方法与关键输入已完整写入本报告 §1/§3/§4。
- N-01 的组合扫描覆盖了 compare/witness/classifier/engine/s0/regression/security 两两组合中有裸导入参与的 8 组；未穷举全部三目录以上的组合，但根因相同、结论不变。
- 本复审结论针对提交 `563a428`；N-01/N-02 的修复（如做）须经复核，不得覆盖首轮审查记录与本复审报告。
