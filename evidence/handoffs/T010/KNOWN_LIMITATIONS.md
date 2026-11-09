# T010 已知局限与未测项（诚实记录）

## 局限

1. **批处理确定性复核是 2 次，不是 100 次**。`run-matrix` 为控制
   耗时只跑两次矩阵并比对三哈希；100 次重复哈希仍由
   `verify-s0` / `repeat-s0` 负责（本次验收中 verify-s0 仍为
   100 次一致 PASS）。
2. **`export-report` 不含 Oracle 对照的终态**。T009 仓库只存矩阵
   单元与已验证见证，不存 oracle comparison 的终态；重导出的
   JSON 报告中 `oracle_comparison` 为 null，`matrix.cases` 的
   `old_path_hash` / `new_path_hash` 为 null，并附有解释 note。
   需要完整 Oracle 对照时从冻结 fixture 重跑 `run-matrix`。
   每案例的 oracle/engine 路径本身在矩阵单元里，仍可对照。
3. **批处理门不含 repeat 门**。`batch_gates` 只算四项非 repeat
   门（不兼容检出、静默丢失、错误节点、误阻断率），与
   `compute_metrics` 的分子/分母/阈值一致；报告的
   `determinism` 节单独记录两次重跑结果。
4. **默认 run_id `batch-001` 会冲突**。同一数据库里重复使用默认
   run_id 会被干净拒绝（exit 1），需显式换 `--run-id`；这是有
   意的 fail-closed，不是自动改名。
5. **`--create-workspace` 的工作区名等于工作区 id**。`run-matrix
   --create-workspace` 不接受自定义显示名（`init-workspace`
   接受 `--name`）；如需自定义名，先用 `init-workspace` 建好再跑。
6. **导出文件本身不进数据库**。与 T009 设计一致：库里只存导出
   索引（文件名、格式、字节数、SHA-256），报告正文只在文件系统
   上；删除工作区会删索引行，不删已导出的文件。
7. **无并发保护**。两个进程同时往同一数据库写同一 run_id 时，
   后者会被干净拒绝（预查 + 主键约束）；没有加锁排队。单机批
   处理场景下可接受。

## 未测项

- Windows / macOS：只在 Linux（本 VM，Python 3.12.3、Node
  v24.22.1）实测；路径处理均为 `pathlib`，无已知的平台相关
  代码，但未在 Windows 上跑过（NOT_TESTED）。
- 超大导出 / 性能边界：168 案例单次矩阵约 0.06 秒，两次重跑
  加渲染在 1 秒内；未测非冻结 fixture（fixture 目录本身是
  只读金标准，`run-matrix --fixtures` 只用于指向其他同结构
  目录，未做大规模性能测试）。
- `verify-s0 --runs <100` 的 FAIL 语义未变：repeat 门要求
  ≥100 次，`--runs 2` 仍会判 FAIL（既有行为，非本任务引入，
  未在测试中另作断言）。
- argparse 用法错误 exit 2 未单列测试（argparse 标准行为，
  仅在帮助测试中覆盖 `--help` exit 0）。
