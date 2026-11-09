# T007 ROLLBACK

T007 只新增 `ui/`、`.gitignore` 追加三行、`evidence/handoffs/T007/`；未修改
`src/resumematrix/engine/`、`oracle/`、`contracts/`、`fixtures/s0/`、任何后端文件。

回退（工作树干净的前提下）：

```bash
cd ~/workspace/p019-resumematrix
git revert <T007-commit>        # 或：git reset --hard 89ba359（丢弃 T007 全部提交）
```

回退后验证：

```bash
.venv/bin/python -m pytest -q            # 应为 220 passed
.venv/bin/python -m resumematrix.cli verify-s0   # 应仍 PASS
```

S0 冻结文件与三哈希不受 T007 影响（本任务中已复核不变）。
