# FIX-P1-03 回滚

本修复只改测试脚手架（6 行 import + 2 个空 `__init__.py`），
未动生产代码、契约、fixture、Oracle。回滚只需撤销本修复提交：

```bash
cd ~/workspace/p019-resumematrix
git log --oneline -3          # 找到 FIX-P1-03 的修复提交（见 COMMIT.txt）
git revert <FIX-P1-03-修复提交>
# 或：git reset --hard 0572002   # 回到 T013 的 HEAD（丢弃本修复；
#                                 注意：会同时丢弃工作区其他未提交改动，
#                                 包括并行 FIX-P1-01 的工作，慎用）
```

回滚后验证（应回到修复前状态）：

```bash
.venv/bin/python -m pytest -q tests/regression tests/security
# 应复现 4 errors during collection，退出码 2（P1-03 原状）
.venv/bin/python -m pytest -q tests/security tests/regression
# 应仍 74 passed（修复前基线；若 P1-01 的 9 个新测试已提交则为 83）
.venv/bin/python -m resumematrix.cli verify-s0
# 应仍 PASS（168/168；48/48；0；0；0/72；100 次一致）
```

注意：不要用 `git reset --hard`，除非已确认并行 FIX-P1-01 会话的
未提交工作已另行提交或备份。
