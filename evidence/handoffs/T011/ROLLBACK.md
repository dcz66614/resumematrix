# T011 回滚

## 回滚到 T010 状态

T011 只新增了回归测试、验证报告与 `verify-release` 命令，并修了
`build_new_contracts` 的一处未知 code 透传；未改契约、fixture、
Golden 标签、Oracle、引擎、UI、数据库。回滚只需：

```bash
cd ~/workspace/p019-resumematrix
git log --oneline -3          # 找到 T011 的两个提交
git revert <T011-handoff-commit> <T011-code-commit>
# 或：git reset --hard fe7858c   # 回到 T010 的 HEAD（丢弃 T011 全部工作）
```

回滚后验证：

```bash
.venv/bin/python -m pytest -q            # 应回 284 passed
.venv/bin/python -m resumematrix.cli verify-s0   # 应仍 PASS（168/168；48/48；0；0；0/72；100 次一致）
```

## 回滚影响

- `verify-release` 命令消失；`tests/regression/` 与
  `artifacts/verification/` 消失。
- 未知 mutation code 恢复为静默透传行为（T011 修复前状态）——
  回滚后若有未知 code 的 case 被跑，会按旧行为处理；冻结 fixture
  里只有已知 code，所以 168 案例矩阵不受影响。
- T010 及之前的功能不受影响：回滚不碰 `src/resumematrix/engine/`、
  `compare/`、`classifier/`、`witness/`、`repository/`、
  `fixtures/s0/`、`oracle/`、`artifacts/s0/`、`ui/`。
- `artifacts/s0/` 在 T011 验收中被 `verify-s0` 重写过，但内容逐字
  节一致（`git status` 无改动），回滚不影响它。
- `evidence/handoffs/T011/` 交接包随回滚删除；如需保留审计痕迹，
  回滚前先把它复制到别处。
