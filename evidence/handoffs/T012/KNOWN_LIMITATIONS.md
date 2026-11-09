# T012 已知局限（诚实记录）

## L-01 — 嵌套深度无显式上限（真实缺口，未修复）

`validate_state_schema` 与 `value_problems` 对嵌套对象做无深度
上限递归。实测（Python 递归上限 1000）：深度 100/500/900 正常
校验；约 1500 层抛 `RecursionError`，而不是返回干净的校验问题；
引擎本身不捕获该异常，极端深度输入会中止运行而非产出
`UNVERIFIABLE` trace。行为是 fail-loud（绝不静默接受），已由
`tests/security/test_security.py::test_extreme_nesting_fails_loud_not_silent`
钉住。未在 T012 修复的原因：任务禁令不得改后端逻辑；建议 T013
复审要求加 `MAX_DEPTH` 并返回校验问题。另：fixture JSON 以
`read_text` + `json.loads` 加载，无文件大小上限；只有存入 SQLite
的 payload 才有 1 MB 上限。fixture 是操作员本地文件，故仅为本地
DoS 考量，非远程风险。

## L-02 — npm audit 未能运行（NOT_RUN）

`npm audit --omit=dev` 被环境代理策略拦截（403 policy_denied，
退出码 1）。207 个 npm 包的已知漏洞状态未知，未伪造任何结果。
需在未拦截网络上重跑。许可证层面已用锁文件 + 本地包元数据逐项
核验（0 UNKNOWN）作为补充。

## L-03 — 项目自身许可证未声明

`pyproject.toml`、`ui/package.json` 均无 license 字段，仓库无
`LICENSE` 文件。`SBOM.json` 与 `docs/DEPENDENCIES.md` §5 如实
记录，未代选许可证。冻结/分发前必须由 Sam 决定。

## L-04 — 未在 Windows 上验证

全部 T012 检查在 Linux 云 VM（Python 3.12.3，Node v24.22.1）上
运行；Windows 下同等代码路径的安全表现（路径分隔符、回环绑定、
审计命令）为 NOT_TESTED。注意：路径穿越测试覆盖了 `..\escape`
（Windows 分隔符）这一输入形式，但未在 Windows 上执行。

## L-05 — 无第三方隐私/安全审计

本任务为第一方代码与 fixture 审查；无外部审计、无渗透测试。
无加密存储、无鉴权、无审计日志——产品以“数据全合成 + 回环绑定”
作为边界，见 `docs/SECURITY.md` §8。

## L-06 — 级联删除证明为引用复用，非 T012 重测

`docs/PRIVACY.md` §5 的删除证据引用 T009 交接
（`evidence/handoffs/T009/EVIDENCE/02-cascade-proof.txt`），T012
未重复造数；但 `tests/repository/test_cascade.py`（3 项）在 T012
全量回归（358 passed）中已重跑通过。
