# T013 已知局限（诚实记录）

## L-01 — 未在 Windows 上验证

全部检查在 Linux 云 VM（Python 3.12.3，Node v24.22.1）上运行；Windows 下同等代码路径为 NOT_TESTED。见 P2-08。

## L-02 — npm audit 未能运行（NOT_TESTED）

`npm audit --omit=dev` 被环境代理策略拦截（403 policy_denied，退出码 1；日志见 `EVIDENCE/npm-audit.log`）。207 个 npm 包的已知漏洞状态未知，未伪造任何结果。见 P2-06。

## L-03 — 未跑 Playwright e2e

UI e2e 未重跑（T011 亦未重跑）；UI 审查以源码阅读 + vitest（55/55）+ dist 数据比对为准。

## L-04 — 无第三方隐私/安全审计

本任务为第一方代码审查；无外部审计、无渗透测试。

## L-05 — 探针脚本不随包提交

审查员自写探针在 `/tmp/t013_probes.py` 与 `/tmp/t013_probes2.py`；输出存于 `EVIDENCE/probe-p-a-to-p-h.log` 与 `EVIDENCE/probe-q1-q2.log`，方法与关键输入已完整写入两个审查包，可重跑。

## L-06 — 审查命令实现改动了源码树

`verify-review-pack` 由审查员新实现（`src/resumematrix/cli/verify_review_pack.py` + `src/resumematrix/cli/__init__.py` 2 行注册），与“审查者不得直接修改源码”的一般规则冲突，但任务书明确授权（“该命令目前可能还不存在——若不存在，由你最小实现它”）。改动单独提交，复审时可单独回滚（见 ROLLBACK.md）；审查结论本身针对提交 `76f5699`。
