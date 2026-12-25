# 隐私与安全说明

## 数据流概览

```text
Orca 面板（src/panel.*）
   │  window.orca.plugin.request(...)  （Orca 面板桥，无本地端口）
   ▼
worker.mjs（trusted-worker 后台）
   ├─ 读取/写入本地任务目录、偏好、历史位置
   ├─ 读取输出目录中的结果 PNG
   ├─ 复制图片（Windows：PowerShell；macOS：`/usr/bin/osascript` 写剪贴板）
   └─ 启动 Python：render.py / models.py
         ├─ gpt-image 路线：调用本机 imagegen CLI → 用户配置的 OPENAI_BASE_URL
         └─ Nano Banana 路线：调用本机 Antigravity CLI（agy）→ 对应服务
```

- 插件不运行 HTTP/WebSocket 服务，不监听任何端口。
- 插件没有自建遥测、统计、崩溃上报或远程配置；没有向本项目维护者发送数据的代码。
- 除 Orca 自身的插件机制外，所有对外网络请求都由用户配置的 CLI/接口发出。

## 凭据处理

- `OPENAI_API_KEY` 只从环境变量（或 Windows 当前用户环境变量）读取，在 `models.py` 与 `render.py` 中直接传给接口/子进程。
- API Key 不写入仓库、不写入任务目录、不写入日志、不通过面板桥返回给前端。
- 面板只接收固定错误文案与任务状态；上游 stderr 仅在后台解析错误类型，不原样展示。
- 本仓库不包含任何真实密钥、Cookie、Token、个人邮箱或账号。

## 参考图与生成内容

- 参考图在提交前用 Pillow 重新解码：限制单帧、≤ 1600 万像素、PNG/JPEG/WebP，按 EXIF 方向转正后转为 RGBA，清除原元信息，保存为临时 `clean-*.png`。
- 提示词、临时参考图与清理图在任务结束后删除（无论成功失败）。
- 预览缩略图为 WebP（≤ 36 KiB）；原图保存在输出目录。
- 生成的图片、提示词与参考图会发送到用户选择的图像服务（OPENAI_BASE_URL 或 Antigravity/Nano Banana 对应服务），请遵守相应服务条款并自行评估敏感内容。

## 本地文件与保留策略

| 路径 | 内容 | 保留/清理 |
| --- | --- | --- |
| `%LOCALAPPDATA%\OrcaImageStudio\jobs-v2\` | 每个任务一个 UUID 目录：`state.json`、`settings.json`、`prompt.txt`、`ref-*.bin`、`clean-*.png`、`preview-*.webp`、`image_*.png`、`latest` | 提示词/参考图/清理图在任务结束后删除；启动时清理 7 天前的非最近 UUID 任务目录中的已知文件；不触碰输出目录的 PNG |
| `%LOCALAPPDATA%\OrcaImageStudio\panel-prefs.json` | 最近选择的模型 | 手动删除可重置 |
| `%LOCALAPPDATA%\OrcaImageStudio\panel-history.json` | 历史翻页位置 key | 手动删除可重置 |
| `%LOCALAPPDATA%\OrcaImageStudio\panel-language.json` | 界面语言偏好（保留接口） | 手动删除可重置 |
| `STUDIO_OUTPUT_DIR`（默认 `~/Pictures/ImageStudio`） | `绘图-<任务UUID>-<序号>.png` 原图 | 不自动清理，由用户管理 |
| Antigravity 状态目录（默认 `~/.gemini/antigravity-cli`） | 任务创建的 `brain/<id>` 与 `conversations/<id>.db*` | 每次任务结束后仅清理本次新建的记录 |

> 任务数据根目录按平台区分：Windows 使用 `%LOCALAPPDATA%\OrcaImageStudio\jobs-v2`（未定义时退回系统临时目录）；macOS 使用 `~/Library/Application Support/OrcaImageStudio/jobs-v2`；Linux 使用 `${XDG_DATA_HOME:-~/.local/share}/OrcaImageStudio/jobs-v2`。

## 安全控制与边界

- **面板来源校验**：worker 只接受来自 `panel` 表面且 `contributionId === image-studio` 的请求。
- **输入校验**：任务 id/历史 key 使用 UUID 正则校验；提示词长度、参考图数量/大小/总大小、分块偏移与 base64 内容均校验；模型与尺寸走白名单校验。
- **路径安全**：结果文件路径由输出目录 + UUID + 序号拼接，读取前用 `realpath` 与 `lstat` 确认仍在预期位置；复制/导出/删除前校验 SHA-256。
- **删除确认**：删除需要 60 秒内有效的随机 token，避免误删；一次只删除 `state.json` 中记录的当前结果 PNG 与对应预览图。
- **链接安全**：模型目录请求只允许 HTTPS（或本机 HTTP），拒绝重定向、URL 内嵌凭据、查询串/片段，限制响应体大小与超时。
- **子进程**：Python 以 `-B` 运行；`render.py` 通过参数列表调用 CLI（`shell=false`）；Nano Banana 临时目录用后删除。
- **边界**：`execution: "trusted-worker"` 不是操作系统沙箱，插件代码以当前用户权限运行，能够访问当前用户可访问的文件与进程。安装前请审阅代码并核对批准指纹；不要安装来源不明的修改版。

## 不收集什么

- 不收集账号、设备指纹、使用统计或崩溃报告；
- 不读取或上传用户的生成结果历史（只在本地输出目录中读取，用于显示预览与导出）；
- 不清空、不修改用户已有生成结果；删除操作仅针对用户确认的单个结果文件；
- 不读取 Antigravity 的其他会话内容，只在本次任务创建的会话目录中查找本次生成的图片并在结束后清理。

## 用户责任与安全报告

- 请勿把 `OPENAI_API_KEY`、Cookie、账号信息写进提示词、参考图或提交到 Git；`.gitignore` 已忽略 `.env*`，但仍需自行检查。
- 生成内容与第三方服务的使用受相应服务条款、版权与当地法律约束。
- 发现安全问题：请使用 GitHub 私密安全公告（Security Advisories）报告；不要在公开 Issue 中附带密钥、接口地址或个人路径。本仓库不在代码或文档中公开个人联系方式。
