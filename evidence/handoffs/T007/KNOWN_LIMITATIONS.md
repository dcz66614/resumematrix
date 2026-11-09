# T007 KNOWN_LIMITATIONS

诚实记录的局限与未测项（未伪造任何结果）：

1. **新图是推导图，不是后端文件**：后端没有单独的“新图”文件；新图由旧图 + 每案例
   mutation `change` 机械推导（M01 改名 / M02 删除或替换 / M05 工具改名；其余拓扑不变）。
   推导规则见 `ui/src/graph-compare/deriveGraph.ts`，trace 对照测试覆盖全部 168 cases。
   若未来后端提供显式新图文件，应改为直接消费该文件。
2. **first_fork 的显示含义**：分叉点以后端 `first_fork` 字段为准；当新路径为空
   （resume 被阻断）时，图中无新路径可标，阻断原因以文字显示。
3. **布局为线性分层**：BFS 深度布局对 4 个模板图（线性/条件/审批/并行）均适用；
   条件分支的 false 边只以文字 `if false` 标注，未做分支高亮。更复杂的图可能需要
   更强的布局算法（T008 或后续任务评估）。
4. **图内状态为短标签**：SVG 节点内只放短状态词（Completed / PAUSED HERE / Pending 等，
   避免文字溢出）；完整状态句子在图下文字列表与 aria-label 中。颜色永不作为唯一信息。
5. **未测项**：
   - Windows 浏览器 / 真实用户操作未测（仅本机 headless Chromium Playwright + jsdom）。
   - 移动端窄屏只做了单列回退（CSS media query），未做真机截图。
   - 无障碍只做了键盘操作与 aria-label 的自动化断言，未做读屏器人工验证。
6. **USER_VALUE_NOT_MEASURED**：与项目口径一致，未测量真实用户价值。
