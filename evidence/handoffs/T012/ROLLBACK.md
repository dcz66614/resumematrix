# T012 回滚

T012 只新增了文件，未修改任何已有文件（提交前 `git status` 只有
`??` 新增项，无 `M` 修改项）。回滚只需撤销 T012 的两个提交：

```bash
cd ~/workspace/p019-resumematrix
git log --oneline -3          # 找到 T012 的两个提交（代码提交 + 交接提交）
git revert <T012-交接提交> <T012-代码提交>
# 或：git reset --hard 2b36eab   # 回到 T011 的 HEAD（丢弃 T012 全部工作）
```

回滚后验证：

```bash
.venv/bin/python -m pytest -q            # 应回 325 passed
.venv/bin/python -m resumematrix.cli verify-s0   # 应仍 PASS（168/168；48/48；0；0；0/72；100 次一致）
```

注意：回滚会删除 `README.md`、`SBOM.json`、
`THIRD_PARTY_NOTICES.md`、`docs/` 与 `tests/security/`（T012
新建的全部内容），以及 `evidence/handoffs/T012/` 交接包。
