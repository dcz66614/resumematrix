# T004 回退方案

## 回退目标

回到 S0 PASS 的最近提交（`216ba24`，T004 之前的工作树干净状态）。
T004 只新增了两个目录，没有修改任何已有文件，因此回退是纯删除，
不影响任何冻结内容。

## 回退步骤

```bash
cd ~/workspace/p019-resumematrix
git log --oneline -3          # 确认 T004 commit 在顶
git revert --no-edit <T004-commit>   # 首选：保留历史的可逆回退
# 或（仅当 revert 不适用时）：
git reset --hard 216ba24
```

等价的手动回退（不碰 git 历史）：

```bash
rm -rf src/resumematrix/engine tests/engine evidence/handoffs/T004
git status --short   # 应为空（工作树干净，回到 216ba24 状态）
```

## 回退后验证

```bash
.venv/bin/python -m pytest -q tests/contracts tests/fixtures tests/s0
# 应为 71 passed，退出码 0
.venv/bin/python -m resumematrix.cli verify-s0
# 应为 PASS：168/168；48/48；0；0；0/72；100 次一致
```

## 不可回退项

无。T004 未改 `contracts/`、`fixtures/s0/`、`oracle/`、
`src/resume_engine_s0/`、`src/resumematrix/cli.py`、`ui/`、
`artifacts/s0/` 及任何 Golden 标签；S0 引擎仍在原位，可直接使用。
