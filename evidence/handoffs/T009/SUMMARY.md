# T009 交接 — SQLite 本地持久化与工作区生命周期

## 目标

保存工作区、契约版本、fixture、分析运行、矩阵、见证和导出索引
（实施计划 §4 T009）。仅本地 SQLite；删除工作区后相关数据不残留；
不保存真实会话。

## 实现内容

- `migrations/001_initial.sql` — 唯一 schema 迁移（v1）：8 张表
  （`schema_migrations` / `workspaces` / `contract_versions` /
  `fixtures` / `runs` / `matrix_cells` / `witnesses` / `exports`）。
  全部子表 `ON DELETE CASCADE`；不存时间戳、UUID、机器路径，
  存储内容是输入的纯函数。`contract_version` 用 CHECK 约束钉死
  `resumematrix/v1`。
- `src/resumematrix/repository/migrations.py` —
  `apply_migrations`：按 `NNN_name.sql` 顺序应用、幂等、篡改可发现
  （已应用版本的 SHA-256 变化即拒绝重跑）。关键修正：Python
  sqlite3 默认隔离级别会在 DDL 前隐式提交，`executescript` 不能
  保证迁移原子性；改用 `isolation_level=None` + 显式 `BEGIN` /
  `COMMIT` / `ROLLBACK`，并逐条执行语句，失败迁移完整回滚
  （测试 `test_failing_migration_rolls_back` 覆盖，含 DDL 回滚）。
- `src/resumematrix/repository/repository.py` — `Repository`：
  - 工作区：创建/读取/列表/删除；id 与 name 唯一；非法 id、空名、
    非 v1 契约版本均拒绝；`delete_workspace` 单事务级联删除，
    返回逐表删除行数。
  - 契约版本：存储冻结的 `contract_versions`（graph/state 版本 +
    规范 JSON + SHA-256）。
  - Fixture：`store_fixture` / `get_fixture` / `list_fixtures`；
    规范 JSON（sort_keys、紧凑分隔符）+ SHA-256，读取时重算哈希
    校验；`seed_workspace_from_fixtures` 从冻结 `fixtures/s0`
    只读播种（24 checkpoint + 144 mutation + 24 control）。
  - 运行：`store_matrix_run` 单事务写入 run 行 + 全部 matrix cells
    + 全部见证；自算 matrix SHA-256、核对 counts 与 cells 总数及
    match/mismatch、拒绝未知分类与未验证（非 VALIDATED）见证，
    任一失败则什么都不存。`run_matrix_data` 的见证记录本身不带
    `case_id`（id 即 `WIT-<case_id>`），入库时从 witness_id 派生。
  - 导出索引：`record_export` 只存索引（文件名、格式、字节数、
    SHA-256），不存报告正文；格式仅 `json` / `md`。
  - 合成守卫 `assert_synthetic`：拒绝含真实会话标记的 payload
    （`user_id` / `email` / `api_key` / token / password 等，递归
    检查）、非 v1 契约版本、非冻结模式的 checkpoint/case id、
    超 1,000,000 规范字节的 payload。
  - `delete_database_file`：删除数据库文件及 -wal / -shm /
    -journal 伴生文件。
  - 本模块不 import `oracle/`、S0 引擎、engine/compare/
    classifier/witness，不碰 `contracts/` 与 `fixtures/s0/`；
    调用方传普通 dict（如 `run_matrix_data` 输出）。
- `src/resumematrix/repository/README.md` — 模块说明与用法。
- `src/resumematrix/repository/__init__.py` — 公开导出。
- `.gitignore` — 追加 `*.sqlite3` / `*.sqlite3-wal` / `*.sqlite3-shm` /
  `*.db`（运行时数据库文件不进仓库；仓库内无既有 .db 文件受影响）。
- `tests/repository/` — 36 项（conftest + 6 个测试文件，见下）。

## 未完成项

无。T009 完成定义全部满足（见下）。T010（CLI 与报告导出）不在
本任务范围内；本任务的 `record_export` 只提供导出索引存储，
导出文件本身的生成是 T010 的工作。

## 完成定义核对

- 仅本地 SQLite：是，无服务器、无网络；数据库文件路径由调用方指定。
- 删除工作区后相关数据不残留：是，`delete_workspace` 级联删除
  7 张子表全部相关行（证据 `EVIDENCE/02-cascade-proof.txt`：
  删除后 7 张表逐表 SQL 计数均为 0；另有兄弟工作区不受影响的测试）。
- 不保存真实会话：是，`assert_synthetic` 守卫 + 6 项拒绝测试；
  仓库内只存冻结合成 fixture。

## 实际测试命令和退出码（均为本人实际运行，日志见 TEST_LOGS/）

| 命令 | 结果 |
|---|---|
| `.venv/bin/python -m pytest -q tests/repository` | exit 0；**36 passed** |
| `.venv/bin/python -m pytest -q`（全量） | exit 0；**256 passed**（T008 基数 220 + 新增 36，只增不减） |
| `.venv/bin/python -m resumematrix.cli verify-s0` | exit 0；PASS（168/168；48/48；0；0；0/72；100 次一致） |
| `cd ui && npm run test` | exit 0；7 文件，**55 passed**（UI 未动，防回归） |
| `cd ui && npm run build` | exit 0；`tsc -b && vite build` |
| `.venv/bin/python /tmp/t009_evidence.py`（证据脚本，见 EVIDENCE/） | exit 0；迁移日志 + 级联删除证明 |

三哈希（`artifacts/s0/RESUME_ORACLE_REPORT.json` 的 `hashes`，与 S0
一致，未变）：compatibility `8ea8ccea…a2d75`、oracle
`e53dfb7f…170c4`、witnesses `37243bcd…3fc91`。证据脚本入库的真实
S0 运行算出的三哈希与之一致（见 `EVIDENCE/01-migration-log.txt`）。

## 实施中发现并修正的真实问题（均已写入测试）

1. **迁移原子性**：`executescript` 会在 DDL 前隐式提交，失败迁移
   会留下已建的表。改显式事务后 DDL 也能回滚。
2. **见证记录无 `case_id`**：`run_matrix_data` 的 witness 记录只
   有 `witness_id`（`WIT-<case_id>`），入库时从 id 派生 `case_id`
   （NOT NULL 约束此前导致真实 S0 运行入库失败）。
3. **测试文件名冲突**：`tests/repository/test_fixtures.py` 与既有
   `tests/fixtures/test_fixtures.py` 同名，pytest 全量收集报
   import file mismatch；已改名为 `test_fixture_store.py`。
4. **`contract_versions` 存储结构**：初版把包装后的 payload 存为
   `versions_json`，导致读回的 `versions` 与冻结文件不一致；改为
   `versions_json` 存原始 versions 对象、SHA-256 按完整 payload 算。

## 证据

- `EVIDENCE/01-migration-log.txt` — 迁移日志：v1 应用记录
  （sha256 `2c3c83b3…`）、重跑幂等（`[]`）、`foreign_keys=1`、
  8 张表清单；播种 24/144/24；真实 S0 运行入库（counts
  72/48/48/0、match 168/168）及三哈希与 S0 一致。
- `EVIDENCE/02-cascade-proof.txt` — 级联删除证明：删除前逐表
  计数（1/1/192/1/168/48/2），删除后 7 张表逐表 SQL 计数均为 0，
  `get_workspace` / `get_run` 均为 None；数据库文件删除后不存在。
- `TEST_LOGS/` — pytest-repository（36 passed）、pytest-full
  （256 passed）、verify-s0、vitest（55 passed）、npm-build 的
  真实日志。
