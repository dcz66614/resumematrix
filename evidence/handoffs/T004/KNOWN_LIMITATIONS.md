# T004 已知局限与未测项（诚实记录）

1. **G02 false 分支无 golden 覆盖**（继承 S0 诚实说明第 1 条）。
   全部 24 个 checkpoint 的 `approved` 恒为 true；false 分支只由
   `tests/engine/test_engine.py::test_g02_false_branch_synthetic`
   以合成 `approved=False` 输入覆盖。不得谎称 golden 覆盖了它。
   如需 golden 覆盖，需另开 fixture 扩展任务（不属于 T004）。
2. **不做分类、不生成迁移见证。** 引擎只输出轨迹（`ok` / `blocked` /
   `unverifiable`）；兼容性分类是 T005，迁移见证是 T006。阻断轨迹
   本身不是分类结论。
3. **Mock `status == "error"` 的语义未建模。** 契约允许 mock 状态
   `ok`/`error`；引擎把状态记入调用日志，但仍按 S0 行为写入 payload。
   冻结 fixtures 中全部 mock 状态均为 `ok`，本局限无实际影响；
   error-status 的恢复语义留给后续任务明确。
4. **`reads`/`writes` 是否在 State Schema 中声明，由 walk 判定为
   `blocked`，而非校验硬问题。** 这是有意的（见 SUMMARY 校验分层），
   为保持 M02/M03 变异图与 S0 一致的状态；不要误读为"校验漏检"。
5. **校验的图形状问题不阻断恢复。** `validate_graph()` 会报告 start
   数量、entry_node、边指向、terminal `next` 等问题，但引擎只把
   `RESUME_HARD_PROBLEM_CODES` 当作 `unverifiable`；其余由 walk 按
   S0 语义处理（见 SUMMARY）。调用方如需严格的图准入校验，应直接
   用 `validate_graph()` 的完整报告，而不是只看轨迹状态。
6. **事件顺序与项目书 §8.1 字面不同**（继承 S0 诚实说明第 3 条）。
   工具节点按因果顺序发 `tool_intent` 再发该工具的 `state_write`，
   而非项目书字面的 `state_write → tool_intent`；Oracle 与两代引擎
   顺序一致，比较不受影响。
7. **Windows 未实测。** 全部测试在云端 VM（Python 3.12.3、pytest
   9.2.0、Node v24.22.1）运行；Sam 本地 Windows（`py -3.12`）未测。
8. **未做专项离线审计。** 引擎为纯标准库、无网络调用、无模型调用；
   但未像 P018 那样单跑 `verify:offline` 式扫描，建议 T011 补跑。
9. **性能未压测。** 168 案例等价测试约 0.3 秒、全量 pytest 约 29 秒
   （含 S0 的 100 次 repeat）；未做大规模输入或深图的性能测试。
   步数上限 64 与 S0 一致；超过即 `unverifiable`（防环路），不是
   可配置项。
10. **初版曾有 48 项等价性不符，已修复。** 原因是把 start 数量当作
    硬校验（M02 删除已完成 start 节点所致）。修复为校验分层后，
    168 案例 11 字段全部相等。修复过程未改任何冻结文件与 Golden 标签。
