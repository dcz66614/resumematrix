# T014 冻结与 Drive 归档 — 交接总结

## 目标

整合已验收模块（S0 PASS、T004–T012、T013 复审 PASS、FIX-P1-01/02/03、
FIX-N01-N02），复跑门禁，冻结源代码与发布包，导出完整证据，归档到
Google Drive。做完即停，不做任何修复。

## 实现内容

- 冻结基线：HEAD `c1c8539`（FIX-N01-N02），冻结开始时工作树干净。
- 验收（本人实际运行，2026-11-08 GMT，命令与退出码见 TEST_COMMANDS.txt，
  真实日志见 TEST_LOGS/）：
  - `verify-release`：PASS（pytest / verify-s0 / ui-tests / ui-build /
    hash-check 五项全 PASS），退出码 0。
  - 全量 pytest：**380 passed**，退出码 0。
  - `npm run build`（ui/）：通过，退出码 0（37 modules）。
  - `verify-s0`：PASS（标签 168/168；不兼容 48/48；静默丢失 0；
    错误节点 0；误阻断 0/72；100 次重复一致），退出码 0。
  - `sha256sum -c release/SHA256SUMS.txt`：31 个文件全 OK，退出码 0。
  - source.zip 解压比对：454/454 文件清单、字节数、SHA-256 与工作树一致；
    dist.zip 与 `ui/dist/` 内容一致（7 文件 + RUNNING.md）。
- `release/`（冻结提交 `aad5d4f`，32 个文件）：
  - `source.zip`：454 个文件，5,829,059 字节，
    SHA-256 `f7eb1977bb0792c221c6c4d726cc5169256339a1311635e1f24952f2d2e54344`
    （仓库 HEAD 全部已跟踪文件，减去 `00_spec/` 3 个规格文件——规格已在
    Drive `00_spec`；`.venv/`、`node_modules/`、`dist/`、`*.sqlite3`/`*.db`、
    `.git/`、`__pycache__/` 均排除）。清单 `FILE_MANIFEST.csv`（454 行）。
  - `dist.zip`：7 个文件 + RUNNING.md，100,608 字节，
    SHA-256 `d7a3a195ad36fc9e9558cd32af6a120ddf834037586dd42496b99017f7279f13`。
  - `SHA256SUMS.txt`：release/ 下 31 个文件（除自身外）的 SHA-256。
  - `REVIEW_INDEX.md`、`REVIEW_PACK_01.md`、`REVIEW_PACK_02.md`、
    `INDEPENDENT_REVIEW.md`：从 `review/` 逐字节复制（cmp 核对一致）；
    `REVIEW_PACK_03-RE-REVIEW.md`：从 `evidence/review/re-review.md`
    逐字节复制。
  - `FIX_NOTES.md`：FIX-P1-01/02/03 与 FIX-N01-N02 处置摘要（只摘要，
    不重写审查结论，引用交接包路径）。
  - `SCREENSHOTS/`：16 张 PNG（T007 4 张 + T008 12 张，逐字节复制，
    SHA 核对一致；同名文件以 `t007-`/`t008-` 前缀区分，两组哈希不同，
    均为独立拍摄）。未补拍（无需补拍）。
  - `TEST_LOGS/`：4 份真实日志（verify-release、pytest、npm-build、
    verify-s0）。
  - `RELEASE_NOTES.md`：版本、commit、测试汇总、三哈希、P2 13 项摘要、
    未测项、USER_VALUE_NOT_MEASURED、明确写“未终审 PASS，等待独立终审”。
  - `RUNNING.md`：dist 运行说明（同时打进 dist.zip）。
- 打包方法：确定性 zip（固定时间戳 1980-01-01、排序路径），脚本副本见
  `EVIDENCE/freeze.py`。注：`zip-verify.log` 中“tracked missing from zip”
  列出的 32 个 `release/` 文件是预期现象——source.zip 冻结的是冻结前
  工作树（HEAD `c1c8539`），`release/` 本身是冻结产物，不应包含自身。
- Drive 归档：**已完成**（见 `EVIDENCE/drive-archive.json`）。
  - 项目文件夹 P019-resumematrix（`1QFMdm_C_Ou0qtk6SozZVBst44Kx54ecL`）；
    事先拉取确认只有 `00_spec` 与 `P019_FULL_REPLY.md`，未覆盖、未删除
    任何既有文件。
  - 新建 `01_release`（`10z1wVRyY8-4ISgAihrJxWa8BDAni1aC5`），下设
    `TEST_LOGS`（`1FTC1RKq09VGyx7RlCT2pvXJSJvvWYNSX`）与 `SCREENSHOTS`
    （`166VtNSjAdzCxbPqcMrmuOGlJ01KRB0Gy`）子文件夹，保留目录结构。
  - 上传 32/32 个文件（各文件 id、字节数、SHA 见 drive-archive.json）。
  - 核对：source.zip 与 dist.zip 从 Drive 下载回读，SHA-256 与本地冻结值
    完全一致；其余 30 个文件 Drive 字节数与本地一致，0 不匹配。

## 未完成项

无。T014 全部完成：冻结、验收、Drive 归档、交接包。

## 冻结后修改

冻结后无任何文件修改。冻结提交 `aad5d4f` 后唯一新增内容是本交接包
（`evidence/handoffs/T014/`），不属于冻结产物，不影响任何哈希。
工作树在交接提交后干净。

## 已知局限与未测项

见 KNOWN_LIMITATIONS.md（P2-01–P2-11、N-01/N-02、FIX-N01-N02 L-01–L-05、
Windows NOT_TESTED、npm audit NOT_TESTED、许可证未声明、export-report
Oracle 终态 null、USER_VALUE_NOT_MEASURED）。终审状态：未终审 PASS，
等待独立终审。

## 实际测试命令和退出码

见 TEST_COMMANDS.txt（全部为本人实际运行；无 NOT_RUN 项）。
