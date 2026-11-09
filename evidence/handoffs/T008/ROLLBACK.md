# T008 ROLLBACK

T008 只修改 UI 层（`ui/src/`、`ui/tests/`、`ui/public/data/` 新增一份后端 JSON
复制、`ui/README.md`）与 `.gitignore` 追加两行；未修改
`src/resumematrix/compare/`、`classifier/`、`witness/`、`oracle/`、
`contracts/`、`fixtures/s0/`、任何后端文件与 S0 冻结文件。

回退（工作树干净的前提下）：

```bash
cd ~/workspace/p019-resumematrix
git revert 0e4be5d        # 或：git reset --hard 9f99ec8（丢弃 T008 全部提交）
```

回退后验证：

```bash
.venv/bin/python -m pytest -q            # 应为 220 passed
.venv/bin/python -m resumematrix.cli verify-s0   # 应仍 PASS
```

S0 冻结文件与三哈希不受 T008 影响（本任务中已复核不变）。
