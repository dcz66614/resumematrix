# P019 ResumeMatrix — 审查修复处置说明（T014 冻结附录）

> 本文件只做处置摘要，不重写审查结论。审查结论以 `REVIEW_INDEX.md`、
> `REVIEW_PACK_01.md`、`REVIEW_PACK_02.md`、`INDEPENDENT_REVIEW.md`（首轮）
> 与 `REVIEW_PACK_03-RE-REVIEW.md`（复审）为准。

## 首轮审查（T013，NOT PASS）

- 结论：P0 0 / P1 3 / P2 11，NOT PASS。记录：`review/INDEPENDENT_REVIEW.md`、
  `review/REVIEW_PACK_01.md`、`review/REVIEW_PACK_02.md`。

## FIX-P1-01 — build_new_contracts 悬空引用 fail-closed

- 处置：`src/resumematrix/cli/__init__.py` 中 M01–M06 各分支在引用目标缺失时
  抛 `ValueError`（M06 校验先于任何变更）。
- 交接包：`evidence/handoffs/FIX-P1-01/`。复审：独立复现 7 类缺失引用全部抛错，
  正向对照真实案例全部正常构建，P1-01 清零。

## FIX-P1-02 — build_recorded_calls 双缺 fail-closed

- 处置：`build_recorded_calls` 中原静默 `continue` 改为抛 `ValueError`；
  顺带修正原条件 `a or b and c` 的优先级歧义（现显式括号）。
- 交接包：`evidence/handoffs/FIX-P1-02/`。复审：双缺复现抛错，单缺行为与冻结
  基线一致，矩阵层面 fail-loud，P1-02 清零。

## FIX-P1-03 — 子集次序敏感的 conftest 冲突

- 处置：`tests/regression/` 5 个测试文件的裸导入改为包导入；新增空
  `tests/regression/__init__.py`、`tests/security/__init__.py`；
  `test_offline.py` 的 `import offline_scan` 改为包导入。两个 conftest.py
  内容一字未动，无 `src/` 改动。
- 交接包：`evidence/handoffs/FIX-P1-03/`。复审：两条任务书指定子集命令均
  90 passed，P1-03 清零；但同一缺陷类在其他目录对上仍存在，见复审新发现 N-01。

## T013 复审（PASS）

- 结论：P0 0 / P1 0 / P2 13，PASS。记录：`evidence/review/re-review.md`
  （本包内为 `REVIEW_PACK_03-RE-REVIEW.md`）。首轮 11 个 P2 处置全部仍成立；
  复审新发现 2 个 P2（N-01、N-02）。
- 复审对象：HEAD `563a428`；复审员与施工、修复、首轮审查全部独立的全新会话。

## FIX-N01-N02 — 复审新发现的 2 个 P2（T014 前处置）

- N-01：与 P1-03 同根因，`tests/compare/`、`tests/classifier/`、
  `tests/witness/` 的 5 个测试文件仍用裸 `from conftest import ...`，
  子集次序决定拿到哪个目录的 conftest（实测 4 组次序报错）。
  处置：同法包化导入 + 新增 3 个空 `__init__.py`；断言与 conftest 内容未动。
- N-02：M06 对“未命名任何参数操作”的 change 静默按无变更处理。
  处置：三者（added / removed / renamed 参数操作）全空时抛 `ValueError`
  fail-closed；并包化剩余 conftest。注：任务书字面条件（仅 removed +
  renamed）会误杀 8 个冻结合法 added-only M06 用例，故 guard 计入
  `added_parameter`（见交接包 L-05 说明）。
- 交接包：`evidence/handoffs/FIX-N01-N02/`。验收：全量 pytest 380 passed；
  verify-s0 仍 PASS，三哈希不变；verify-release PASS。
- 冻结 HEAD：`c1c8539`（FIX-N01-N02 提交），工作树干净。

## 未处置的 P2（共 13 项，全部登记在 RELEASE_NOTES.md）

首轮 P2-01–P2-11 与复审 N-01、N-02：N-01/N-02 已按上条修复；
P2-01–P2-11 未修复，处置与复现方法见复审报告 §4，摘要见
`RELEASE_NOTES.md`“已知局限”一节。
