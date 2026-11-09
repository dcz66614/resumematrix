# P019 ResumeMatrix「续程矩阵」— RELEASE NOTES（T014 冻结）

- 版本：1.0.0（冻结版）
- 冻结提交：`c1c8539`（FIX-N01-N02；工作树干净）
- 冻结日期：2026-11-08 GMT
- 冻结员：T014 全新会话（独立于施工、修复与审查会话）

## 产品

本地兼容性实验室：对 24 个旧版本合成 checkpoint 分别应用六类版本变更，
形成 144 个案例（另 24 个未变更控制案例）；独立 Python Reference Oracle
计算旧版预期恢复路径，新版受限执行器计算实际恢复路径；生成兼容性矩阵
与最小迁移见证；100 次重复运行 SHA-256 完全一致。0 真人，全程合成数据，
离线可验，无 LLM、无外部 API、无真实会话。

## 冻结包哈希

| 文件 | 字节数 | SHA-256 |
|---|---|---|
| `source.zip` | 5,829,059 | `f7eb1977bb0792c221c6c4d726cc5169256339a1311635e1f24952f2d2e54344` |
| `dist.zip` | 100,608 | `d7a3a195ad36fc9e9558cd32af6a120ddf834037586dd42496b99017f7279f13` |

- `source.zip`：454 个文件（仓库 HEAD 全部已跟踪文件，减去 `00_spec/` 3 个
  规格文件——规格已在 Drive `00_spec`；另排除 `.venv/`、`node_modules/`、
  `dist/`、`*.sqlite3`/`*.db`、`.git/`、`__pycache__/`）。清单见
  `FILE_MANIFEST.csv`（相对路径 + 字节数 + SHA-256）。
- `dist.zip`：`npm run build` 产物 `ui/dist/`（7 个文件）+ `RUNNING.md`。
- `SHA256SUMS.txt`：本 `release/` 目录下全部文件的 SHA-256（`sha256sum -c`
  全 OK，见验收）。

## 规范哈希（S0 冻结值，100 次重复运行一致）

- `compatibility_matrix_sha256`：
  `8ea8cceaa257bccf81d62c598c7a0a336a2646d8ef8c433d12b95c13970a2d75`
- `migration_witnesses_sha256`：
  `37243bcd7abe60c21068b96f55b8d6fd8c45744545ff2e8811c8e3a3c953fc91`
- `oracle_comparison_sha256`：
  `e53dfb7f8eb8dfb778c9203aa06f4f109d0874869f5741b8476076fbe4c170c4`
- 来源：`artifacts/s0/REPEAT_HASHES.json`（`all_identical: true`）。

## 验收（冻结员本人实际运行，2026-11-08 GMT）

| 命令 | 结果 | 退出码 |
|---|---|---:|
| `.venv/bin/python -m resumematrix.cli verify-release` | PASS（pytest / verify-s0 / ui-tests / ui-build / hash-check 五项全 PASS） | 0 |
| `.venv/bin/python -m pytest -q` | 380 passed | 0 |
| `cd ui && npm run build` | 通过（37 modules，`dist/index.html` + assets + data） | 0 |
| `.venv/bin/python -m resumematrix.cli verify-s0` | PASS（标签 168/168；不兼容 48/48；静默丢失 0；错误节点 0；误阻断 0/72；100 次重复一致） | 0 |
| `sha256sum -c release/SHA256SUMS.txt` | 全 OK | 0 |
| source.zip 解压后与工作树逐文件比对 | 清单、字节数、SHA-256 全一致（454/454） | — |
| dist.zip 内容与 `ui/dist/` 比对 | 一致（7 个文件 + RUNNING.md） | — |

完整日志见 `TEST_LOGS/`（`verify-release.log`、`pytest.log`、
`npm-build.log`、`verify-s0.log`）。

环境：Python 3.12.3（`.venv`），Node v24.22.1，Linux 云 VM。

## 审查状态

- T013 首轮审查：NOT PASS（P0 0 / P1 3 / P2 11），见 `REVIEW_PACK_01.md`、
  `REVIEW_PACK_02.md`、`INDEPENDENT_REVIEW.md`。
- FIX-P1-01 / FIX-P1-02 / FIX-P1-03：三项 P1 全部修复，处置摘要见 `FIX_NOTES.md`，
  交接包 `evidence/handoffs/FIX-P1-01/`、`FIX-P1-02/`、`FIX-P1-03/`。
- T013 复审：**PASS**（P0 0 / P1 0 / P2 13），见 `REVIEW_PACK_03-RE-REVIEW.md`
  （源文件 `evidence/review/re-review.md`）；首轮 11 个 P2 处置全部仍成立，
  复审新发现 2 个 P2（N-01、N-02）。
- FIX-N01-N02：复审的 2 个 P2 已在冻结前处置（交接包
  `evidence/handoffs/FIX-N01-N02/`），全量 380 测试通过，三哈希不变。

## 已知局限（P2 13 项摘要，全部如实列出）

- **P2-01 嵌套无上限 RecursionError**：1500 层嵌套 schema 调
  `validate_state_schema`、同深嵌套值调 `canonical_bytes` 均抛
  `RecursionError`；`tests/security/test_security.py:269` 钉住该行为。
- **P2-02 发运管线走 S0 引擎 + 内联比较 + fixture 见证**：
  `run_matrix_data` 仍调用 S0 引擎 `_engine_resume_new`、内联 `exact_diff`、
  fixture `migration_witnesses`；`cli/__init__.py` 全文无
  `import resumematrix.engine/compare/classifier/witness`，即 T004–T006 的
  正式引擎/比较器/分类器/见证器未接入发运矩阵路径。
- **P2-03 G02 false 分支无 golden 覆盖**：24 个 checkpoint 的
  `state.approved` 取值仅 `True`/缺失，无 `False`；G02 false 分支只有合成覆盖。
- **P2-04 哈希目标未单独落盘**：`artifacts/s0/` 无 `oracle_comparison.json` /
  `migration_witnesses.json`；三哈希嵌在 `RESUME_ORACLE_REPORT.json` 内。
- **P2-05 事件顺序与项目书 §8.1 字面不同**：Oracle docstring 明文写
  `tool_intent` 先于该工具的 `state_write`。
- **P2-06 npm audit NOT_TESTED**：审计端点 403 拦截
  （`POST /-/npm/v1/security/audits/quick`，policy
  `zz_managed_internal_spaces_package_registries`），207 包漏洞状态未验证。
- **P2-07 项目许可证未声明**：仓库无 `LICENSE*` 文件。
- **P2-08 Windows NOT_TESTED**：无 Windows 实测记录，全部验证在 Linux 云 VM。
- **P2-09 export-report Oracle 终态 null**：`export-report` 导出 JSON 的
  `oracle_comparison` 为 `None`（仓库只存矩阵单元与见证），`verdict` 仍为
  `PASS`，`oracle_comparison_note` 明文说明原因。
- **P2-10 compare 空路径边缘不一致**：reference `node_path=[]/events=[]`、
  actual 含 `node_enter` 事件时，`resume_start_equal=False` 而
  `wrong_recovery_node=False`。
- **P2-11 validate_checkpoint 不校验版本/图字段缺失**：删 `graph_version`、
  `state_schema_version` 或 `graph_id` 后仍返回 valid。
- **N-01（已修复）**：conftest 顶层同名冲突在 compare/witness/classifier
  目录对上仍存在——FIX-N01-N02 已包化修复（见 `FIX_NOTES.md`）。
- **N-02（已修复）**：M06 对“无参数操作”的 change 静默按无变更处理——
  FIX-N01-N02 已加 fail-closed guard；但 M06 参数形态校验仍不完整
  （如 `renamed_parameter` 缺 `new` 键抛 `KeyError` 而非有意 `ValueError`；
  见 FIX-N01-N02 交接包 L-03），且 guard 报错优先级上“无参数操作”先于
  “target_tool 不存在”（L-04）。
- 其他诚实记录（FIX-N01-N02 L-01/L-02/L-05）：`tests/contracts` 与
  `tests/fixtures` 仍有裸同级导入（各自唯一、无冲突，未动）；包导入要求
  从仓库根运行 pytest（仓库既有约定）；N-02 guard 计入 `added_parameter`
  是对任务书字面条件的修正（否则误杀 8 个冻结合法 added-only M06 用例）。

## 未测项

- Windows / macOS 未测试；Playwright 端到端未在冻结轮重跑（T007/T008 截图为
  当时真实 Playwright 截图，逐字节复制并核对 SHA）；无第三方安全审计；
  npm audit 未能运行（见 P2-06）；真实用户价值未测量。

## USER_VALUE_NOT_MEASURED

本项目至今未做真实用户价值测量：所有案例均为合成 checkpoint，分类、
矩阵与见证均未经过真实 Agent 会话或真实用户验证。此声明按规格要求保留。

## 终审状态

**未终审 PASS，等待独立终审。** 本冻结包只证明 S0–S4 验收与 T013 复审
PASS；最终产品只有在独立终审取得 `FINAL_VERDICT: PASS` 后，才可登记
ACCEPTED。不得把 S0 PASS、复审 PASS 或冻结完成误写成产品终审 PASS。
