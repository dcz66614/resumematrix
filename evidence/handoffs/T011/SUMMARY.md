# T011 交接 — 全量回归、边界和确定性验证

## 目标

实施计划 §4 T011：统一运行 168 个核心样本、额外未知构造、路径
边界、状态保护和 100 次重复哈希；输出 `tests/regression/`、
`artifacts/verification/REGRESSION_REPORT.md`、
`artifacts/verification/DETERMINISM_REPORT.md`；实现验收命令里尚不
存在的 `verify-release` 全量回归门禁；另补做 S0 报告第 5 条留下的
专项离线检查（源码/配置无外部 URL、无真实 key 特征、无外连调用、
服务只绑回环）。

## 实现内容

- `src/resumematrix/cli/verify_release.py`（新）— `verify-release`
  命令：依次跑 pytest 全量、verify-s0（100 次重复哈希门）、UI
  vitest、UI 构建，最后核对 `artifacts/s0/S0_METRICS.json` 里的三
  哈希与 S0 冻结值一致且 verdict 为 PASS；全部通过才 exit 0，
  任一步失败 exit 1 并打印失败步骤的输出尾部。`--runs` 可改重复
  次数（默认 100）；`--skip-ui` 只跳过 UI 两步并明确记为 SKIPPED。
  注册进 `src/resumematrix/cli/__init__.py` 的 `main()`。
- `src/resumematrix/cli/__init__.py`（一处真实 fail-open 修复）—
  `build_new_contracts` 对未知 mutation code 原先静默透传（只改
  版本号，会被判 COMPATIBLE）；现显式处理 `CTRL`，其余 code 一律
  `raise ValueError`。已知 code（CTRL、M01–M06）行为不变；契约、
  fixture、Golden 标签、Oracle 均未动。
- `tests/regression/`（新，41 个测试）：
  `test_regression_matrix.py`（168 矩阵、S0 五门、混淆矩阵、三哈希、
  每类 8/8/8、G02 false 分支合成对照）、
  `test_unknown_constructs.py`（11 项未知构造 fail-closed）、
  `test_boundaries.py`（8 项：节点 64/65、状态键 128/129、
  completed_path 64/65、工具参数 64/65、六种暂停位置、空路径、
  空状态、首/末节点暂停）、`test_state_protection.py`（4 项）、
  `test_regression_determinism.py`（5 项：100 次重复、两次运行字
  节一致、报告渲染确定性、canonical 哈希拒收时间戳/UUID/绝对路径/
  非有限浮点）、`test_offline.py` + `offline_scan.py`（离线扫描，
  3 项测试 + 可独立运行的扫描脚本）。
- `artifacts/verification/REGRESSION_REPORT.md`、
  `artifacts/verification/DETERMINISM_REPORT.md`、
  `artifacts/verification/OFFLINE_SCAN.md`（新）— 回归结论、确定性
  与性能摘要、离线扫描命令与结果（含显式 allow-list 及理由）。

## 实施中发现并修正的真实问题

1. 未知 mutation code 静默透传（见上）。已修复并加回归测试
   （`test_unknown_mutation_code_raises`，含 `M99`/`M07`/空串/
   大小写/尾空格五种坏 code）。
2. 回归测试初版 3 项失败，均为测试断言与真实行为不符，已按实测
   修正并记录在报告里，未改生产代码去迎合测试：
   - 受保护键从 schema 删除时，若同时仍在 `required` 里，schema
     本身先判无效（`unverifiable`）；测试改为 properties 与
     required 同时去掉，走到受保护读检查（`blocked`，
     `state_loss_paths == ["$.state.request_id"]`）。
   - 离线扫描初版把 contracts 的 JSON Schema 方言 URI 与
     Playwright 回环地址当作外部 URL；二者已写入显式 allow-list
     并说明理由（命名空间标识 / 回环地址，从不实际请求）。
   - `verify-release` 的失败步骤输出尾部在无输出命令时为空串是
     正常行为；测试改用向 stderr 打印后退出的命令断言。
3. `tests/regression/test_determinism.py` 与已有的
   `tests/engine/test_determinism.py` 同名导致 pytest 收集冲突，
   已改名为 `test_regression_determinism.py`。

## 未完成项

无未完成的 T011 验收项。遗留给 T013/T014 的见
`KNOWN_LIMITATIONS.md`（G02 false 分支仍无 golden 覆盖，本任务
未扩 fixture、未改预期标签；Windows 未测；Playwright e2e 未重跑）。

## 实际测试命令和退出码（全部由 T011 本人实际运行）

| 命令 | 结果 | 退出码 |
|---|---|---|
| `.venv/bin/python -m pytest -q` | 325 passed, 70.75s | 0 |
| `.venv/bin/python -m pytest -q tests/regression/` | 41 passed, 16.23s | 0 |
| `.venv/bin/python -m resumematrix.cli verify-release` | PASS, 119s | 0 |
| `.venv/bin/python -m resumematrix.cli verify-s0` | PASS (168/168; 48/48; 0; 0; 0/72; 100 identical) | 0 |
| `.venv/bin/python -m resumematrix.cli repeat-s0 --runs 100` | 100 runs, all_identical=True, 三哈希与 S0 一致 | 0 |
| `npm run test`（cwd `ui/`） | 55 passed (55) | 0 |
| `npm run build`（cwd `ui/`） | built in 3.45s | 0 |
| `.venv/bin/python tests/regression/offline_scan.py` | PASS, 0 findings | 0 |
| `run-matrix` 同 run-id 两次导出 `diff -r` | 逐字节一致 | 0 |

完整日志见 `TEST_LOGS/`；性能数字见
`artifacts/verification/DETERMINISM_REPORT.md` §5。

## 验收数字摘要

- S0 五门在集成版本仍全部满足；三哈希不变（compatibility
  `8ea8ccea…a2d75`、oracle `e53dfb7f…170c4`、witnesses
  `37243bcd…3fc91`）。
- 未知构造全部 fail-closed（unverifiable / blocked / ValueError，
  无一判 COMPATIBLE）。
- 168 案例批处理单次约 0.115s；100 次重复 10–21s。
