# P019 ResumeMatrix — T013 独立审查索引

- 审查对象提交：`76f5699`（T012 完成时 HEAD；审查开始时工作树干净）
- 审查员：与 T001–T012 施工会话完全独立的全新会话；未参与任何构建工作；结论只依据审查员自己读代码、跑命令、复现探针的结果，不复用施工员自评。
- 审查日期：2026-11-08（GMT；Sam 的电脑约 08:20 GMT 关机，审查在关机前完成）
- 审查命令（审查员新实现，非构建者提供）：`verify-review-pack`，见 `src/resumematrix/cli/verify_review_pack.py`；注册仅为 `src/resumematrix/cli/__init__.py` 的 2 行追加。该命令只读 `review/`，不改源码、契约或 fixture。
- 结论：**NOT PASS** —— P0 0 项；**P1 3 项未解决**（P1-01、P1-02、P1-03），须移交协调员派发 FIX 并复审；P2 11 项已登记处置。详见 `review/INDEPENDENT_REVIEW.md`。

## 审查包

| 包 | 覆盖 |
|---|---|
| `review/REVIEW_PACK_01.md` | 契约、fixture 标签、Oracle 独立性、S0 引擎、T004 引擎、路径比较、分类器、迁移见证；独立探针 P-A–P-H；发现 P1-01、P1-02 |
| `review/REVIEW_PACK_02.md` | SQLite、CLI/批处理/报告导出、UI、测试真值、隐私/安全/许可证/文档、打包与发布流程；已知遗留项逐项复核；发现 P1-03、P2-01–P2-11 |
| `review/INDEPENDENT_REVIEW.md` | 审查结论总表、P0/P1/P2 逐项列表、验收数字、局限与未测项 |

## 关键文件清单（verify-review-pack 核对用；审查员逐项读过或跑过）

### 契约 / 环境 / Fixture

- contracts/GRAPH_CONTRACT.md
- contracts/GRAPH_SCHEMA.json
- contracts/STATE_SCHEMA.json
- contracts/TOOL_CONTRACT.json
- contracts/CHECKPOINT_SCHEMA.json
- contracts/COMPATIBILITY_ENUMS.json
- contracts/CANONICAL_HASH.md
- environment/ENVIRONMENT_BASELINE.md
- fixtures/s0/CHECKPOINT_GOLDENS.json
- fixtures/s0/MIGRATION_MUTATIONS.json
- fixtures/s0/EXPECTED_LABELS.json
- fixtures/s0/FIXTURE_MANIFEST.json
- fixtures/s0/README.md

### Oracle / 引擎

- oracle/reference_oracle/oracle.py
- src/resume_engine_s0/engine.py
- src/resumematrix/engine/engine.py
- src/resumematrix/engine/mock_tools.py
- src/resumematrix/engine/validation.py
- src/resumematrix/engine/values.py

### 比较 / 分类 / 见证

- src/resumematrix/compare/compare.py
- src/resumematrix/classifier/classifier.py
- src/resumematrix/witness/witness.py

### 持久化 / 迁移

- src/resumematrix/repository/repository.py
- src/resumematrix/repository/migrations.py
- migrations/001_initial.sql

### CLI / 报告

- src/resumematrix/cli/__init__.py
- src/resumematrix/cli/__main__.py
- src/resumematrix/cli/batch.py
- src/resumematrix/cli/verify_release.py
- src/resumematrix/report/report.py

### UI

- ui/src/App.tsx
- ui/src/main.tsx
- ui/src/data/backend.ts
- ui/src/graph-compare/GraphCompare.tsx
- ui/src/graph-compare/deriveGraph.ts
- ui/src/components/graph/GraphView.tsx
- ui/src/components/graph/layout.ts
- ui/src/compatibility-matrix/CompatibilityMatrix.tsx
- ui/src/compatibility-matrix/matrixModel.ts
- ui/src/case-evidence/CaseEvidence.tsx

### 文档 / 打包

- README.md
- docs/PRIVACY.md
- docs/SECURITY.md
- docs/DEPENDENCIES.md
- SBOM.json
- THIRD_PARTY_NOTICES.md
- pyproject.toml
- ui/package.json

### 测试目录

- tests/contracts
- tests/fixtures
- tests/s0
- tests/engine
- tests/compare
- tests/classifier
- tests/witness
- tests/repository
- tests/cli
- tests/report
- tests/security
- tests/regression

## 审查员独立运行的验收命令（真实退出码，见 INDEPENDENT_REVIEW.md）

- `.venv/bin/python -m pytest -q` → 358 passed，退出码 0
- `.venv/bin/python -m pytest -q tests/regression` → 41 passed，退出码 0
- `.venv/bin/python -m pytest -q tests/security` → 33 passed，退出码 0
- `.venv/bin/python -m pytest -q tests/security tests/regression` → 74 passed，退出码 0
- `.venv/bin/python -m pytest -q tests/regression tests/security` → **4 个收集错误**（P1-03）
- `.venv/bin/python -m resumematrix.cli verify-s0` → PASS（168/168；48/48；0；0；0/72；100 次 identical），退出码 0
- `.venv/bin/python -m resumematrix.cli verify-release` → 见 INDEPENDENT_REVIEW.md（后台运行结果）
- `npm run test`（cwd `ui/`）→ 55 passed，退出码 0
- `npm audit --omit=dev` → 审计端点 403 拦截，NOT_TESTED（P2-06）
- `.venv/bin/python -m resumematrix.cli verify-review-pack` → 审查员实现后运行，见 INDEPENDENT_REVIEW.md

## 审查探针（审查员自写，`/tmp/t013_probes.py`、`/tmp/t013_probes2.py`，不随包提交）

- P-A：168 例经 T004 引擎 + T005 比较 + T006 见证的独立管线 vs 冻结标签：0 偏差
- P-B：G02 false 分支（`approved=False`）合成对照：Oracle 与 T004 路径/终态一致
- P-C：`build_new_contracts` 未知 code 与已知 code 不一致 payload：未知 code 抛 ValueError；已知 code 不一致 payload 静默 no-op（P1-01）
- P-D：`build_recorded_calls` 在 `lookup_key` 与 `lookup_result.item` 双缺时静默丢弃已完成工具调用（P1-02）
- P-E：约 1500 层嵌套：`validate_state_schema` 与 `canonical_bytes` 抛 `RecursionError`（P2-01）
- P-F：有损收窄（`score=2.5` number→integer）：正确 blocked
- P-G：待执行工具误路由（operation_id 不符 / 参数非法）：正确 blocked
- P-H：分类器合成 trace：换 operation_id 与多余终态键均判 INCOMPATIBLE
- Q1：Oracle 路径 vs 冻结 `expected_old_path`（第三实现：fixture 生成器）：168/168 一致
- Q2：S0 引擎 vs T004 引擎差分 fuzz（24 checkpoint × 8 扰动 = 181 对）：0 分歧
