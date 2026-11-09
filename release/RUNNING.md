# P019 ResumeMatrix — dist 运行说明

本包（`dist.zip`）是 `ui/dist/` 的构建产物（`npm run build`，tsc + vite），
加本说明文件。内容：`index.html`、`assets/`（JS/CSS）、`data/`（矩阵与
fixture 数据 JSON）。

## 运行

```bash
# 任意静态服务器，例如：
npx serve .
# 或
python3 -m http.server 8000
```

然后打开 `http://localhost:8000`（或对应端口）。纯静态页面，无后端、
无网络请求、无模型调用，数据全部来自 `data/` 内的本地 JSON。

## 注意

- 这只是前端构建产物；完整源码、测试、Oracle 与证据在 `source.zip`。
- 构建环境：Node v24.22.1，`npm run build` 退出码 0。
- Windows 未测试（见 `RELEASE_NOTES.md`）。
