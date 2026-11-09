# T006 回滚

## 回滚到 T005 基线

T006 只新增了四个目录，未修改任何已有文件，因此回滚是纯删除：

```console
cd ~/workspace/p019-resumematrix
git rm -r --cached src/resumematrix/witness tests/witness \
  artifacts/witness evidence/handoffs/T006   # 若已提交
rm -rf src/resumematrix/witness tests/witness \
  artifacts/witness evidence/handoffs/T006
git status --short   # 应为空（回到 HEAD b6d7f11 的干净树）
```

或直接回到基线提交：

```console
git reset --hard b6d7f11
```

## 回滚后验证（应与 T005 交接数字一致）

```console
.venv/bin/python -m pytest -q            # 应为 188 passed
.venv/bin/python -m resumematrix.cli verify-s0   # 应仍 PASS
.venv/bin/python -m resumematrix.cli validate-fixtures --path fixtures/s0
```

## 不可回滚项

无。T006 未修改冻结文件、未写回 checkpoint、未改 Golden 标签、
未产生任何外部副作用（无 Drive/GitHub/模型调用）。
