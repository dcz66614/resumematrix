# T011 已知局限与未测项（诚实记录）

## 局限

1. **G02 false 分支仍无 golden 覆盖**。S0 报告的遗留问题原样保留：
   冻结 graph 里的 G02 false 分支（`approved` 为 false）没有 golden
   checkpoint 走到它（S0 goldens 里 `approved` 恒为 true）。T011 只在
   `tests/regression/test_regression_matrix.py` 里加了一个合成对照
   测试（Oracle 与生产引擎在 false 分支上路径一致，均走到
   `['check.approved', 'terminal']`），**没有**扩 Golden fixture、
   没有改任何预期标签。是否补 golden fixture、由谁定夺，交 T013/T014。
2. **受保护键删除场景只测了 schema 层**。`test_unknown_state_key_in_protected_read_blocks`
   删的是新 schema 里的 `request_id`；真实“旧 checkpoint 里受保护键
   在新版语义下丢失”的全路径覆盖仍以 168 案例矩阵为准。
3. **`verify-release` 的 UI 步骤依赖本机 npm**。本机 Node v24.22.1
   可用所以全跑了；无 Node 的环境需 `--skip-ui`，此时 UI 两步记为
   SKIPPED 而不是 PASS，门禁仍可能 exit 0——这是显式操作员选择，
   不是静默跳过。
4. **离线扫描是静态扫描**。它检查源码/配置里的 URL、key 特征、外连
   import 与监听地址，不做运行时网络抓包；产品本身无网络客户端、
   无遥测，运行时外连面与静态面一致，但未用抓包工具再证一次。
5. **`USER_VALUE_NOT_MEASURED` 保留**。回归 PASS 只说明技术行为与
   S0 一致，不等于用户价值得到验证，不等于终审 PASS。

## 未测项（NOT_RUN / 未覆盖）

- **Windows**：本任务全程在 Linux VM 上跑；Windows 上的 pytest /
  npm / CLI 均 NOT_RUN。
- **Playwright e2e**：T011 只跑了 vitest（55/55）与 `npm run build`；
  Playwright 端到端（含截图）NOT_RUN，未重跑。
- **真实模型 / MCP / 账号 / key**：按任务约束，零真人、不接真实
  模型，未测（也不应测）。
- **并发 / 压力**：未做并发写入、超大工作区或长时间运行测试；168
  案例批处理很快（~0.115s），未发现性能瓶颈，未做优化。
- **依赖审计**：许可证 / SBOM / `npm audit` 是 T012 的范围，本任务
  未做。
- **100 次重复之外的确定性**：100 次是计划上限；未跑 1000 次。
