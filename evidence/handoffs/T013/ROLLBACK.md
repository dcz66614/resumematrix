# T013 回滚

T013 的改动分两个提交（与 T011/T012 惯例一致：代码提交 + 交接提交）：

1. 审查工具提交：`src/resumematrix/cli/verify_review_pack.py`（新）+ `src/resumematrix/cli/__init__.py`（2 行注册）。提交哈希见 `COMMIT.txt`。
2. 审查包提交：`review/REVIEW_INDEX.md`、`review/REVIEW_PACK_01.md`、`review/REVIEW_PACK_02.md`、`review/INDEPENDENT_REVIEW.md` + 本交接包 `evidence/handoffs/T013/`。

回滚只需撤销这两个提交：

```bash
cd ~/workspace/p019-resumematrix
git log --oneline -3          # 找到 T013 的两个提交
git revert <T013-审查包提交> <T013-审查工具提交>
# 或：git reset --hard 76f5699   # 回到审查对象提交（丢弃 T013 全部工作）
```

回滚后验证：

```bash
.venv/bin/python -m pytest -q            # 应回 358 passed
.venv/bin/python -m resumematrix.cli verify-s0   # 应仍 PASS（168/168；48/48；0；0；0/72；100 次一致）
```

注意：只回滚审查工具提交会使 `verify-review-pack` 命令消失（回到冻结候选状态）；审查包文件本身不影响任何产品行为（纯文档）。
