# T009 KNOWN_LIMITATIONS

诚实记录的局限与未测项（未伪造任何结果）：

1. **无 CLI 入口**：本任务只提供 `Repository` Python API 与迁移，
   没有命令行命令；通过 CLI 建工作区 / 导数据库是 T010 的工作。
   协调员 / T010 可直接 `from resumematrix.repository import
   Repository` 使用。
2. **单写者假设**：SQLite 以 WAL 模式打开，未做多进程并发写入
   的锁竞争测试；同一数据库文件同一时刻只应有一个写入者。
   并发写入冲突时 sqlite3 会抛 `OperationalError: database is
   locked`（未在测试中覆盖超时 / 重试行为）。
3. **迁移分文件演进未实测**：迁移器支持多文件顺序应用与篡改
   拒绝（已测），但真实的 v1 → v2 schema 演进尚未发生，无
   实际 v2 迁移可验证。
4. **合成守卫是关键词 + 模式检查，不是内容审查**：`assert_synthetic`
   拒绝已知的真实会话标记键与非冻结 id 模式；一个精心构造的、
   键名全在白名单内但内容来自真实会话的 payload 无法被识别。
   本项目只存冻结合成 fixture，守卫是第二道防线，不是
   第一道（第一道是不导入真实会话）。
5. **导出索引不存正文、不校验文件存在**：`record_export` 只按
   调用方传入的字节算哈希与大小；之后文件被改动或删除，索引
   行不会自动失效。导出文件的真实性校验是 T010 / T014 的事。
6. **未测项**：
   - Windows 下 SQLite 行为未测（仅本机 Linux + Python 3.12.3）。
   - 超大 payload（接近 1,000,000 字节上限）的性能未测；
     168 案例全量入库为毫秒级（见测试耗时），但未做压力测试。
   - 数据库文件损坏 / 磁盘满等故障恢复未测；损坏时读取
     fixture / witness 的哈希校验会抛 `RepositoryError`，
     但无自动修复路径（按计划失败回退：从合成 fixture 重建）。
7. **USER_VALUE_NOT_MEASURED**：与项目口径一致，未测量真实用户价值。
