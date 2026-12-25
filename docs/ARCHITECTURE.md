# 架构与实现说明

## 文件职责

| 文件 | 职责 |
| --- | --- |
| `orca-plugin.json` | 插件清单：id `image-studio`、版本 0.10.1、`execution: trusted-worker`、`capabilities: []`、一个 HTML 面板、入口 `src/worker.mjs` |
| `src/worker.mjs` | 后台入口 `activate(orca)`：注册 `orca.panels.handle` 处理器，管理任务草稿/分块上传/启动、任务状态、模型偏好、历史位置、结果预览/导出/复制/删除、历史列表 |
| `src/platform.mjs` | 跨平台辅助：任务数据目录（Windows / macOS / Linux）、macOS `osascript` 剪贴板参数构造、Python 候选与 Pillow 探测 |
| `src/platform.test.mjs` | 跨平台数据目录、剪贴板参数与 Python 探测单元测试（`orca plugin test . --json`） |
| `src/options.mjs` | 模型与尺寸的唯一校验来源：`imageModels`、6 项 `sizes`、提示词中的尺寸/比例覆盖规则 |
| `src/options.test.mjs` | 基础选项单元测试，通过 `orca plugin test . --json` 运行 |
| `src/panel.html` / `panel.js` / `studio.css` | 面板 UI：提示词、参考图、模型/尺寸弹层、结果卡片、预览、删除确认、历史翻页、语言同步 |
| `src/i18n.js` | 中文原文 → 英文映射及动态规则；根据 Orca 语言/浏览器语言自动选择 |
| `src/render.py` | 单任务执行器（由 worker 以独立进程启动）：解码参考图、读取设置、选择模型、调用 gpt-image 路线或 Nano Banana 路线、保存结果与缩略图 |
| `src/models.py` | 读取 OpenAI 兼容模型目录（`/models`）、判断主/备模型、列出其他图像模型与 Nano Banana 可用性；可单独运行输出 JSON |
| `src/nano_banana.py` | 探测并调用本机 Antigravity CLI（`agy`），提取本次子代理生成的图片并清理本次会话 |
| `src/cli_run.py` | 包装 `imagegen` CLI，为 gpt-image 2.5/2.6 型号替换尺寸校验函数 |

## 任务流程

1. 面板提交 `studio.prepare`：校验提示词、参考图大小列表与选项（`options.mjs`），生成 UUID 草稿；模型目录 `lastCatalog` 需已加载（`studio.models`），非 `auto` 模型必须在目录中可用。
2. 面板按 40 KiB 分块调用 `studio.chunk` 上传参考图；worker 校验序号、偏移、base64 合法性、总大小与草稿超时（120 秒）。
3. `studio.start`：检查没有运行中的任务、分块完整；写入 `prompt.txt`、`settings.json`、`ref-NN.bin`、初始 `state.json` 与 `latest`，启动 `render.py <job-dir> <output-dir>` 后立即返回。
4. 面板轮询 `studio.status`；`render.py` 更新 `state.json`（`running`/`done`/`failed`），完成后面板刷新历史并显示结果。
5. 历史：`studio.history` 扫描任务目录的 `state.json` 与输出目录中的对应 PNG；`studio.historyRead/Write` 持久化翻页位置。
6. 结果操作：`studio.preview` 返回缩略图 base64；`studio.exportChunk` 分块导出原图；`studio.copy` 在 Windows 通过 PowerShell、在 macOS 通过 `/usr/bin/osascript` 写剪贴板（其他平台返回清晰不支持提示）；`studio.confirmDelete` + `studio.delete` 二次确认删除。

## 模型路由（render.py）

- `selected == "google-nano-banana"`：直接走 Nano Banana。
- `selected == "auto"`：
  - 读取 OpenAI 配置（`OPENAI_BASE_URL`、`OPENAI_API_KEY`）。未配置时，若 Nano Banana 可用则改用 Nano Banana；
  - 否则读取模型目录，按 `AUTO_PRIORITY` 过滤；若目录不可用但配置完整，直接按 `AUTO_PRIORITY` 顺序尝试；
  - 对每个候选模型调用 `imagegen` CLI；成功即保存结果并停止；只有 `model_rejected()` 识别到明确的模型错误才继续下一个；
  - 遇到 `service_unavailable()`（503 且 “no available compatible accounts”）时跳出循环，若 Nano Banana 可用则回退；
  - 其他失败（429、401、超时、参数错误等）直接失败，不自动切换。
- 手动指定模型：严格按该模型调用一次，失败即失败。
- 失败文案只含固定类别（认证/拒绝/限流/参数/未找到/503/超时/未找到 CLI/配置不完整/后台未完成），不包含上游原始响应。

## 结果保存与校验

- `render.py` 读取 `image_1.png`，用 Pillow 校验单帧，转为 RGBA/RGB 保存预览缩略图（WebP ≤ 36 KiB），然后把原 PNG 以独占方式复制为 `绘图-<job-uuid>-<index>.png`，并记录 `width`、`height`、`sha256`。
- 对 OpenAI 路线，若所选尺寸不是 `auto` 且实际比例偏差 > 3%，或背景与请求不符，会在 `state.json.message` 中给出警告文案。
- 对 Nano Banana，若请求比例与实际偏差 > 3%，给出「请求比例 …，实际为 …」提示。
- worker 在 `studio.exportChunk`（offset=0）、`studio.copy`、`studio.delete` 前校验文件真实路径与 SHA-256，防止结果被替换或移动到别处。

## 安全设计要点

- 仅接受来自 `image-studio` 面板的请求。
- 任务 id、历史 key 严格正则校验；任务草稿 120 秒过期；同一时间仅一个任务；运行中任务超过 18 分钟视为中断。
- 参考图分块大小、总大小、base64 规范性与偏移严格校验；解码端限制像素与单帧并清除元信息。
- 模型目录请求拒绝重定向、内嵌凭据、查询串/片段；仅 HTTPS 或本机回环 HTTP；响应上限 2 MB。
- Nano Banana 只查找本次 `conversation_id` 的新增图片并在 finally 中清理本次新建记录与临时目录；失败路径同样清理。
- 启动时清理 7 天前非最近任务目录中的已知文件；只匹配固定的文件名模式，不触碰输出目录。

## 界面与本地化

- 面板使用 Orca 提供的主题变量（`--orca-*`）自动适配明暗主题，并在窄/宽容器下切换布局。
- `i18n.js` 遍历 DOM 文本与 `title`/`placeholder`/`aria-label` 绑定；语言模式 `auto` 时跟随 `window.orca.locale` 或 `navigator.language`，`zh*` 用中文，其余用英文；监听 theme/focus/languagechange/visibility 与定时同步。
- 英文缺失时若文本含中文，会按规则拆分已有中文提示并翻译；仍无法翻译时显示兜底句。

## 已知边界

- 已在 Windows 与 macOS 27.0 (arm64) / Orca 1.4.320 完成离线校验/单测验证（未在 Mac 发起真实生图消耗额度）；Linux 暂不支持系统图片剪贴板复制。
- 不包含 `imagegen` CLI 与 Antigravity CLI 本体，也不包含任何 API 密钥。
- 不包含 TypeScript 源码与 `.orca/types`（原目录中的生成类型文件未纳入开源仓库）。
- 0.10.0 每次只生成 1 张，质量/背景/数量不在界面暴露。
- 任务缓存与输出文件清理策略见 `docs/PRIVACY.md`。
