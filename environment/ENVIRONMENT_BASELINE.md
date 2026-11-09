# 环境基线（Environment Baseline）— P019 ResumeMatrix T001

> 记录时间：2026-11-08 ~01:40 GMT（T001 施工期间实测）
> 记录方式：本机直接实测，非规格推断；命令与输出见 §2。
> 状态：已冻结（T001）；后续环境变化须修订本文件并注明日期。

## 1. 实测版本

| 组件 | 实测版本 | 备注 |
|---|---|---|
| Python（系统 `python3` / venv） | 3.12.3 | 符合规格 `>=3.12,<3.13` |
| pytest（venv `.venv`） | 9.2.0 | 仅 venv 内安装；系统 `python3` 没有 pytest |
| Node.js | **v24.22.1** | 见 §3 差异说明 |
| npm | 10.9.4 | 随 Node 附带 |
| git | 2.43.0 | |
| 操作系统 | Linux htch-runtime 7.0.0-43-generic x86_64 | 云端 VM，非 Sam 本地 Windows PC |

测试解释器：`~/workspace/p019-resumematrix/.venv/bin/python`
（Python 3.12.3，pytest 9.2.0 已装）。
规格里的 `py -3.12` 是 Windows 命令，本机一律用
`.venv/bin/python` 或 `python3`；不得用 `--break-system-packages`
往系统 Python 装包。

## 2. 实测命令与输出

```console
$ .venv/bin/python --version
Python 3.12.3
$ .venv/bin/python -m pytest --version
pytest 9.2.0
$ node --version
v24.22.1
$ npm --version
10.9.4
$ git --version
git version 2.43.0
$ python3 --version
Python 3.12.3
$ uname -a
Linux htch-runtime 7.0.0-43-generic #1 SMP PREEMPT_DYNAMIC Fri Oct 23 11:56:57 UTC 2026 x86_64 x86_64 GNU/Linux
```

验收命令（T001）：

```console
$ cd ~/workspace/p019-resumematrix && .venv/bin/python -m pytest -q tests/contracts
```

## 3. 与规格的差异（必须如实记录）

**差异 D-01：Node.js 版本不是规格写的 22 LTS。**

- 规格项目书 §5 写“Node.js 22 LTS；Vite 稳定版本并锁定”。
- 本机实测 Node.js 为 **v24.22.1**（npm 10.9.4）。
- 处理：**如实记录实际版本，不降级，不谎称是 22。**
  本任务（T001）只冻结契约与环境，不做任何 UI/前端施工，
  Node 版本不影响本次验收；Node 22 与 24 的取舍留给后续
  任务（T007–T008 UI 施工时）在 `package.json` / lockfile 中
  锁定并记录 ADR，不得在 T001 擅自降级或升级本机 Node。

## 4. 环境边界（冻结）

- 本地服务只允许绑定回环地址 `127.0.0.1`，不监听公网网卡。
- 无外部模型 / API 依赖：测试与契约校验不调用任何 LLM、
  不访问外部服务、不需要 GPU、不需要联网。
- 不执行任意用户代码：Graph 只解释受限 DSL；工具只返回
  确定性 Mock 结果。
- 不支持的构造返回 `UNVERIFIABLE`（fail-closed），不得猜测兼容。
- 依赖安装只可使用已缓存的免费开源包；本任务未安装任何新依赖
  （venv 已有 pytest 9.2.0，直接使用）。

## 5. 已知局限

- 本基线只覆盖 T001 时点的云端 VM 环境；Sam 本地 Windows PC
  的环境（`py -3.12`、Windows 版 Node）**未实测**，后续任务
  在 Windows 上复跑验收命令时须另行记录。
- 浏览器版本本次未盘点（T001 不涉及 UI）；T007–T008 前补记。
