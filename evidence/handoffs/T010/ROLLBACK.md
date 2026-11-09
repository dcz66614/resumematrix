# T010 回滚

## 回滚到 T009 状态

T010 只新增/移动了 CLI 与报告文件，未改任何 T004–T009 模块、
契约、fixture、Oracle 或 UI。回滚只需：

```bash
cd ~/workspace/p019-resumematrix
git log --oneline -3          # 找到 T010 的两个提交
git revert <T010-handoff-commit> <T010-code-commit>
# 或：git reset --hard 47f08cf   # 回到 T009 的 HEAD（丢弃 T010 全部工作）
```

回滚后验证：

```bash
.venv/bin/python -m pytest -q            # 应回 256 passed
.venv/bin/python -m resumematrix.cli verify-s0   # 应仍 PASS（168/168；48/48；0；0；0/72；100 次一致）
```

## 回滚影响

- `run-matrix` / `export-report` / `list-runs` / `init-workspace`
  四个命令消失；`src/resumematrix/report/` 消失；`cli.py`
  恢复为单模块文件。
- T009 及之前的功能不受影响：回滚不碰 `src/resumematrix/repository/`、
  `migrations/`、`fixtures/s0/`、`oracle/`、`artifacts/s0/`。
- 回滚前用 T010 命令写入的 SQLite 数据库文件不受影响：库的
  schema 是 T009 的 v1，run 行（run_kind=batch）与导出索引行
  仍可由 T009 `Repository` 读取（`list_runs` / `get_run` /
  `list_exports` 均可）；只是没有 T010 命令可以再导出它们。
  如需清理，删数据库文件即可（运行时文件在 `.gitignore` 中，
  不在仓库内）。
- `evidence/handoffs/T010/` 交接包随回滚删除；如需保留审计
  痕迹，回滚前先把它复制到别处。
