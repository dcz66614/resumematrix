# T005 回滚

本任务只新增文件，未修改任何已有文件，回滚即删除新增内容并
恢复到提交 `c15b745`（T004）。

## 回滚命令（工作目录 `~/workspace/p019-resumematrix/`）

```bash
git log --oneline -3          # 确认 T005 commit 在顶端
git revert --no-edit <T005-commit>   # 保留历史的回滚（推荐）
# 或：彻底丢弃 T005 commit（仅当尚未推送/归档时）
git reset --hard c15b745
```

## 回滚删除的文件

- `src/resumematrix/compare/`（`compare.py`、`__init__.py`、`README.md`）
- `src/resumematrix/classifier/`（`classifier.py`、`__init__.py`、`README.md`）
- `tests/compare/`（`conftest.py`、`test_compare.py`、`test_matrix.py`）
- `tests/classifier/`（`conftest.py`、`test_classifier.py`）
- `evidence/handoffs/T005/`（本交接包）

## 回滚后验证

```bash
.venv/bin/python -m pytest -q
# 应回到 114 passed（T004 基线）
.venv/bin/python -m resumematrix.cli verify-s0
# 应仍 PASS：168/168；48/48；0；0；0/72；100 次一致
```

## 注意事项

- `oracle/`、`contracts/`、`fixtures/`、`artifacts/`、
  `src/resume_engine_s0/`、`src/resumematrix/engine/`、
  `src/resumematrix/cli.py` 在本任务中零改动，回滚不涉及它们。
- 若 T006 或后续任务已开始依赖 `resumematrix.compare` /
  `resumematrix.classifier`，回滚前需先确认依赖方已停用。
