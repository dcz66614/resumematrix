# T012 交接 — 隐私、安全、许可证与运行文档

## 目标

实施计划 §4 T012：核对本地边界、输入限制、路径安全、依赖许可证、
安装和运行说明。输出 `docs/PRIVACY.md`、`docs/SECURITY.md`、
`docs/DEPENDENCIES.md`、`THIRD_PARTY_NOTICES.md`、`SBOM.json`、
`README.md`，并新建 `tests/security/` 覆盖回环绑定、路径穿越、
输入大小/深度限制、无任意代码执行、合成守卫。

## 实现内容

- `tests/security/conftest.py` + `tests/security/test_security.py`
  （33 项，全部通过）：
  - 无任意代码执行：10 个代码类字段（code/expression/script/eval/
    exec/function/command/shell/source/lambda）逐个验证——节点带此类字段时校验报 `node_code_field`，`resume_new`
    返回 `unverifiable` 且 `mock_tool_calls == []`、`events == []`；
    另有 `src/`/`oracle/` 无 `eval(`/`exec(`/socket/urllib/requests/
    httpx 的源码扫描测试。
  - 回环实测：启动真实 `vite preview`（4173），回环 GET 200，
    `ss -tln` 只见 `127.0.0.1:4173`，主机外网 IP `198.19.0.2:4173`
    连接被拒（000）；dev 配置 `host: '127.0.0.1'`。
  - 路径安全：`run_id` 白名单拒绝 `../escape`、`..\escape`、
    `a/b`、`/abs`、`..`、空串、含空格；导出文件名永不含分隔符；
    repository 只读三个固定 fixture 文件名。
  - 输入限制：节点数 >64、状态键 >128、存储 payload >1 MB、
    非合成 payload（含 user_id/email/api_key、非 v1 版本、
    非冻结 id）均被拒绝。
  - 深度边界：嵌套 100/500/900 层正常校验；约 1500 层抛
    `RecursionError`（fail-loud，绝不静默接受）——已钉为测试。
- `docs/PRIVACY.md`：只处理合成数据；永不收集真实会话/个人信息/
  遥测；本地回环边界；删除级联证明**引用复用 T009 证据**
  （`evidence/handoffs/T009/EVIDENCE/02-cascade-proof.txt`，删除后
  7 张子表 0 行残留），未重复造数。
- `docs/SECURITY.md`：威胁模型、fail-closed、无代码执行、输入边界
  表、路径安全、回环验证、依赖审计状态、诚实缺口（§4.1 无显式嵌套
  深度上限；§7 npm audit 未能运行）。
- `docs/DEPENDENCIES.md`：Python 运行时零第三方依赖（仅 stdlib）；
  venv 仅 7 个开发/测试包；npm 锁定 207 个包（生产仅 react /
  react-dom / scheduler，均为 MIT）；许可证逐项核验，0 UNKNOWN；
  无 copyleft 依赖；项目自身许可证未声明（诚实缺口）。
- `THIRD_PARTY_NOTICES.md`：207 个 npm 包 + 7 个 Python 包逐项
  表格，附 MIT 全文与非 MIT 许可证摘要。
- `SBOM.json`：CycloneDX 1.6，215 个组件（项目自身 + 7 Python +
  207 npm），含审计状态备注。
- `README.md`（新建）：安装/运行、布局、隐私安全一句话、S0 结果、
  未完成项（许可证未声明、npm audit 未跑）。

未修改任何后端逻辑、Golden 标签、S0 冻结文件、契约或 fixture。
工作树在提交前除新增文件外无任何修改（`git status` 只有 `??`）。

## 未完成项

- `npm audit --omit=dev` 未能运行：审计端点被环境代理策略拦截
  （403 policy_denied，退出码 1）；未伪造结果，日志见
  `EVIDENCE/npm-audit-omit-dev.log`。207 个 npm 包的已知漏洞状态
  为 NOT_TESTED，需在未拦截网络上重跑。
- 项目自身许可证未声明（`pyproject.toml` / `ui/package.json` 均无
  license 字段，无 `LICENSE` 文件）；T012 不代选许可证，留给
  Sam / T014 冻结时决定。
- 嵌套深度无显式上限（见 KNOWN_LIMITATIONS.md L-01）：T012 按禁令
  未改后端逻辑，仅钉住 fail-loud 行为并记录；建议 T013 复审时
  要求加 `MAX_DEPTH`。

## 实际测试命令和退出码

（完整命令见 TEST_COMMANDS.txt；日志见 TEST_LOGS/）

| 命令 | 结果 |
|---|---|
| `.venv/bin/python -m pytest -q tests/security` | 33 passed，退出码 0 |
| `.venv/bin/python -m pytest -q` | 358 passed（325 + 33 新增），退出码 0 |
| `.venv/bin/python -m resumematrix.cli verify-s0` | PASS（168/168；48/48；0；0；0/72；100 次一致），退出码 0 |
| `.venv/bin/python -m resumematrix.cli verify-release` | PASS（pytest / verify-s0 / ui-tests / ui-build / hash-check 全 PASS），退出码 0 |
| `cd ui && npm run test` | 55 passed（7 文件），退出码 0 |
| `cd ui && npm run build` | 通过，退出码 0 |
| `.venv/bin/python tests/regression/offline_scan.py` | 0 findings，退出码 0 |
| `cd ui && npm audit --omit=dev` | **未运行成功**：403 policy_denied，退出码 1（NOT_RUN，非失败伪装） |

三哈希（verify-release hash-check PASS，与冻结值一致）：
compatibility `8ea8ccea…a2d75`、oracle `e53dfb7f…170c4`、
witnesses `37243bcd…3fc91`（全值见 `artifacts/s0/REPEAT_HASHES.json`）。
