# T009 ROLLBACK

T009 只新增 `migrations/`、`src/resumematrix/repository/`、
`tests/repository/`，并在 `.gitignore` 追加四行（`*.sqlite3` /
`*.sqlite3-wal` / `*.sqlite3-shm` / `*.db`）；未修改 `oracle/`、
`contracts/`、`fixtures/s0/`、`artifacts/`、任何 T004–T008 模块、
`src/resumematrix/cli.py` 或 UI 文件。S0 冻结文件与三哈希不受
影响（本任务中已复核不变）。

回退（工作树干净的前提下）：

```bash
cd ~/workspace/p019-resumematrix
git revert db05023        # 或：git reset --hard 63df6a7（丢弃 T009 实现提交）
```

回退后验证：

```bash
.venv/bin/python -m pytest -q            # 应为 220 passed
.venv/bin/python -m resumematrix.cli verify-s0   # 应仍 PASS
```

注意：回退只影响代码与 `.gitignore`。T009 不产生任何提交到
仓库的数据库文件（测试与证据脚本用的都是 `/tmp` 下的临时库，
已随脚本结束删除）；若调用方在其他位置建过 `.sqlite3` 文件，
需自行删除（`delete_database_file` 可做此事）。
