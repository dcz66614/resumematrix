# 根因说明：为什么两个 conftest 会打架

pytest（9.2.0）默认 prepend 导入模式：收集测试时，对每个包含
测试文件的目录，取其 `conftest.py`，按文件所在目录插进
`sys.path` 前端，再以顶层模块名 `conftest` 导入。
`tests/regression/conftest.py` 与 `tests/security/conftest.py`
因此得到同一个模块名；`sys.modules["conftest"]` 只能留一个，
后加载的覆盖先加载的。测试文件里的 `from conftest import X`
在收集时解析，拿到的是覆盖后的那个模块——与测试文件所在目录
无关。于是同一组测试，`pytest tests/regression tests/security`
与反向次序得到不同的 `conftest`，前者缺名字而收集失败。

修复后：两个目录有了 `__init__.py`，pytest 按包路径加载
conftest（`regression.conftest` / `security.conftest`，唯一模块名），
且测试文件显式写 `from tests.regression.conftest import ...`，
不再经过顶层 `conftest` 槽位。两种次序的收集结果因此相同。

参考：仓库内 `tests/engine/`、`tests/repository/` 早已用同一模式
（包导入 + `tests.<dir>.conftest`），本修复只是把 regression
补成同一模式；security 的测试文件不直接导入 conftest 名字，
只需 `__init__.py` 隔离其 conftest 模块名。
