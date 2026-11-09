# FIX-N01-N02 回滚

本修复共 10 个修复文件（7 改 + 3 新增空 `__init__.py`）加交接包，
未动冻结数据、契约、fixture、Oracle。回滚只需撤销本修复提交：

```bash
cd ~/workspace/p019-resumematrix
git log --oneline -3          # 找到 FIX-N01-N02 的修复提交（见 COMMIT.txt）
git revert <FIX-N01-N02-修复提交>
# 或：git reset --hard 8261002   # 回到修复前 HEAD（丢弃本修复；
#                                 注意：会同时丢弃工作区其他未提交改动，慎用）
```

回滚后验证（应回到修复前状态）：

```bash
.venv/bin/python -m pytest -q tests/compare tests/witness
# 应复现 2 errors during collection，退出码 2（N-01 原状）
.venv/bin/python -m pytest -q tests/witness tests/classifier
# 应复现 2 errors，退出码 2（N-01 原状）
.venv/bin/python -m pytest -q
# 应回到 374 passed（修复前基线；N-02 的 6 个新测试随回滚消失）
.venv/bin/python -m resumematrix.cli verify-s0
# 应仍 PASS（168/168；48/48；0；0；0/72；100 次一致）
# 注意：N-02 的空参数操作 M06 探针回滚后不再抛 ValueError，
# 而是静默按无变更处理（仅改版本号）——这正是 N-02 的原状。
```

注意：`git revert` 只撤销本提交；若 T014 冻结已基于本修复提交完成，
回滚后需重新冻结（source.zip / dist.zip 哈希会变），不要在已冻结
的树上直接回滚而不通知协调员。
