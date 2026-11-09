# T014 — known limitations (honest record; nothing hidden)

## From the T013 re-review (P2-01–P2-11, all still standing; N-01/N-02 fixed by FIX-N01-N02)

- **P2-01** — 嵌套无上限 RecursionError：1500 层嵌套 schema 调
  `validate_state_schema`、同深嵌套值调 `canonical_bytes` 均抛
  `RecursionError`；`tests/security/test_security.py:269` 钉住该行为。
- **P2-02** — 发运管线走 S0 引擎 + 内联比较 + fixture 见证：
  `run_matrix_data` 调用 S0 引擎、内联 `exact_diff`、fixture 见证；
  T004–T006 的正式引擎/比较器/分类器/见证器未接入发运矩阵路径。
- **P2-03** — G02 false 分支无 golden 覆盖：24 个 checkpoint 的
  `state.approved` 仅 `True`/缺失，无 `False`。
- **P2-04** — 哈希目标未单独落盘：无 `oracle_comparison.json` /
  `migration_witnesses.json`；三哈希嵌在 `RESUME_ORACLE_REPORT.json` 内。
- **P2-05** — 事件顺序与项目书 §8.1 字面不同：`tool_intent` 先于
  `state_write`。
- **P2-06** — npm audit NOT_TESTED：审计端点 403 拦截，207 包漏洞状态未验证。
- **P2-07** — 项目许可证未声明：仓库无 `LICENSE*` 文件。
- **P2-08** — Windows NOT_TESTED：全部验证在 Linux 云 VM。
- **P2-09** — export-report Oracle 终态 null：导出 JSON 的
  `oracle_comparison` 为 `None`，`verdict` 仍为 `PASS`。
- **P2-10** — compare 空路径边缘不一致：`resume_start_equal=False` 而
  `wrong_recovery_node=False`。
- **P2-11** — `validate_checkpoint` 不校验版本/图字段缺失。
- **N-01（已修复）** — conftest 顶层同名冲突在 compare/witness/classifier
  目录对上仍存在；FIX-N01-N02 已包化修复。
- **N-02（已修复）** — M06 无参数操作曾静默按无变更处理；FIX-N01-N02 已加
  fail-closed guard；但 M06 参数形态校验仍不完整（`renamed_parameter`
  缺 `new` 键抛 `KeyError` 而非有意 `ValueError`；guard 报错优先级上
  “无参数操作”先于“target_tool 不存在”）。

## From FIX-N01-N02 (L-01–L-05, still applicable)

- L-01：`tests/contracts` 与 `tests/fixtures` 仍有裸同级导入（各自唯一、
  无冲突，未动）；后续新增同名模块会复发同类槽位之争。
- L-02：包导入要求从仓库根运行 pytest（仓库既有约定）。
- L-03/L-04：见上条 N-02。
- L-05：N-02 guard 计入 `added_parameter` 是对任务书字面条件的修正
  （否则误杀 8 个冻结合法 added-only M06 用例）。

## T014 freeze scope limits

- T014 只做冻结与归档，未修复任何 P2；冻结后无任何文件修改。
- Playwright 端到端未在冻结轮重跑；T007/T008 截图为当时真实 Playwright
  截图，逐字节复制并核对 SHA，未补拍。
- 无第三方安全审计；无 Windows/macOS 实测。
- 复审只复核了三份 P1 修复与 11 个 P2 处置，未对首轮审查覆盖的全部领域
  （Oracle 独立性、测试真值全量审计、UI、SQLite、隐私/安全文档）做第二轮
  全量重审（见 T013-REVIEW 交接包）。
- `source.zip` 冻结的是冻结前工作树（HEAD `c1c8539`），不含 `release/`
  本身与 `00_spec/`（规格已在 Drive `00_spec`）——这是设计，不是遗漏。

## USER_VALUE_NOT_MEASURED

所有案例均为合成 checkpoint，未经过真实 Agent 会话或真实用户验证。
