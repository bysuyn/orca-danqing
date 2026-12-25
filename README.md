# 丹青 · Orca Danqing

> **状态：已发布。** 中文名「丹青」，英文名「Orca Danqing」，GitHub 公开仓库：[bysuyn/orca-danqing](https://github.com/bysuyn/orca-danqing)，许可证 MIT。当前版本 0.10.1。

**English abstract:** Orca Danqing (丹青) is a local-first Orca plugin (version 0.10.1) for prompt-to-image generation and reference-image editing. It provides six fixed size presets, reference-image editing (up to 16 images; up to 3 for Nano Banana), result history paging, save-as/export, clipboard copy on Windows and macOS, and automatic Chinese/English UI. Image generation runs either through an OpenAI-compatible `gpt-image` relay using an installed `imagegen` CLI, or through Google Nano Banana using the local Antigravity CLI. The plugin talks to Orca only through the plugin bridge, opens no ports, collects no telemetry, and stores its own local state. The same repository also bundles a reusable Agent Skill under `skill/` for command-line agents. This repository is the public open-source release under the GitHub repository `bysuyn/orca-danqing`.

---

## 目录

- [项目简介](#项目简介)
- [功能特性](#功能特性)
- [Agent Skill](#agent-skill)
- [界面与截图](#界面与截图)
- [环境要求与依赖清单](#环境要求与依赖清单)
- [安装到 Orca](#安装到-orca)
- [权限与数据存储](#权限与数据存储)
- [模型配置](#模型配置)
- [尺寸与比例（固定 6 项）](#尺寸与比例固定-6-项)
- [使用说明](#使用说明)
- [限制与常见问题](#限制与常见问题)
- [隐私与安全声明](#隐私与安全声明)
- [目录结构](#目录结构)
- [项目名称与开源协议](#项目名称与开源协议)

## 项目简介

本项目是一个运行在 Orca 右侧栏中的原生插件：在 Orca 面板里输入提示词即可生成图片，也可以拖入、粘贴或选择参考图来编辑图片。它使用 Orca 官方插件接口（`manifestVersion: 2`、`pluginApi: 1`、`execution: "trusted-worker"`），不启动网页服务、不监听端口。

当前版本（0.10.1）在 0.10.0 开源版基础上补充了 macOS 剪贴板（`osascript`）、跨平台数据目录（Windows `LOCALAPPDATA` / macOS `Application Support` / Linux `XDG_DATA_HOME`）以及 macOS Homebrew Python 与 `agy` 自动探测支持，并已在 macOS 27.0 (arm64) / Orca 1.4.320 完成离线校验、语法检查与单元测试实测（未在 Mac 发起真实生图消耗额度）。

项目中文名为「丹青」，英文名为「Orca Danqing」，GitHub 仓库为 `bysuyn/orca-danqing`；命名审核记录与候选历史见 [docs/NAMING.md](docs/NAMING.md)。

## 功能特性

- **提示词生图**：输入中文或英文提示词，一键生成 PNG（每次生成 1 张）。
- **参考图编辑**：支持拖入、粘贴或文件选择；参考图会被重新解码、去除元信息并转为干净的 PNG 再提交。
- **固定 6 项尺寸**：`自动`、`1:1`、`3:4`、`4:3`、`16:9`、`9:16`，所有模型共用同一列表与顺序。
- **模型自动与手动选择**：`自动` 优先选择当前接口目录中可用的高质量模型，并仅在明确“模型被拒绝/不可用”时切换；手动选择模型时严格按所选模型请求，不静默回退。
- **OpenAI 兼容 gpt-image 路线**：通过本机 `imagegen` CLI 调用 OpenAI 兼容接口（模型目录实时读取 `/models`）。
- **Google Nano Banana 路线**：通过本机 Antigravity CLI 的 `image-generator` 子代理生成；依赖本机 Antigravity 登录状态，不需要在插件里填 Google 密钥。
- **结果历史翻页**：浏览历史生成结果（最多 500 条），记忆上次查看的位置；上一张/下一张逐张翻页。
- **结果操作**：在当前窗口预览、复制图片（Windows / macOS）、另存为、删除（带 60 秒二次确认，只删除选中的那一张 PNG）。
- **中英文界面**：跟随 Orca 语言自动切换中文/英文文案。
- **本地优先**：提示词、参考图临时文件在任务完成后清除；任务缓存超过 7 天自动清理（最近一次任务除外）；无遥测、无端口。

## Agent Skill

仓库的 `skill/` 子目录提供可复用的 Agent Skill（兼容名 `orca-danqing-skill`，原独立仓库已合并到这里）：让能执行命令的 AI 或用户通过脚本调用本机 Antigravity Nano Banana 或 OpenAI gpt-image 中转来生图、按参考图改图。Skill 保留兼容脚本名 `scripts/danqing_image.py`、`scripts/cli_run.py`，以及环境变量 `DANQING_*` 和输出前缀 `danqing-`。

- 完整规范：[skill/SKILL.md](skill/SKILL.md)
- 安装与快速开始：[skill/README.md](skill/README.md)
- 失败排查：[skill/pitfalls.md](skill/pitfalls.md)
- 示例提示词：[skill/examples/prompts.md](skill/examples/prompts.md)

离线单元测试（不访问网络、不调用真实生图、不消耗额度；在 `skill/` 目录内运行）：

```bash
cd skill
python -m unittest discover -s tests -v
```

## 界面与截图

本仓库**暂不附带**真实界面截图：现有截图来自本机验收记录，可能包含本机历史或生成结果，为避免带入个人数据，未复制到本仓库。后续可在 `screenshots/` 下补充只含演示数据的界面截图（主面板、尺寸弹层、模型弹层、历史翻页、英文界面），并在本节引用。

界面主要区域：

1. 顶部提示词输入框，下方为参考图添加按钮、模型选择、尺寸选择和「生成图片」按钮。
2. 下部「生成结果」卡片：预览图与「在 Orca 打开 / 复制图片 / 另存为 / 删除」操作。
3. 底部翻页条：`上一张` `当前页 / 总数` `下一张`。

## 环境要求与依赖清单

| 项目 | 要求 | 说明 |
| --- | --- | --- |
| Orca | `>= 1.4.291` | 见 `orca-plugin.json` 的 `engines.orca` |
| Node.js | 由 Orca 宿主提供 | 插件本身不依赖任何 npm 包，无需 `npm install` |
| Python | 3.10+（已在 Windows 3.14 及 macOS 3.9/3.12 校验） | 渲染与模型目录探测脚本使用；macOS 建议安装 Homebrew Python（如 `python3.12`），可用 `STUDIO_PYTHON` 指定 |
| Python 包 | `Pillow`（见 `requirements.txt`） | 图像解码、预览缩略图、PNG 保存；macOS 默认 Python 不预装 Pillow，请先 `pip3 install -r requirements.txt`（或使用虚拟环境） |
| OpenAI 兼容接口 | 可选 | 使用 gpt-image 路线时需配置 `OPENAI_BASE_URL`、`OPENAI_API_KEY`，并安装兼容的 `imagegen` CLI |
| `imagegen` CLI | 可选 | 外部 CLI，不随本仓库分发；默认从 Codex 目录查找，可用 `STUDIO_IMAGEGEN_CLI` 指定 |
| Antigravity CLI（`agy`） | 可选 | 使用 Nano Banana 路线时需要，且需已登录 Antigravity；macOS 自动探测 `/opt/homebrew/bin/agy` 与 `/usr/local/bin/agy` |
| 剪贴板工具 | Windows / macOS 下「复制图片」需要 | Windows 使用系统自带 PowerShell（`System.Windows.Forms` / `System.Drawing`）；macOS 使用系统自带 `/usr/bin/osascript`；Linux 暂不支持复制图片，请使用「另存为」 |

> 两条生图路线互不强制：只配置 OpenAI 接口也能使用；只登录了 Antigravity 时，「自动」在检测到 OpenAI 未配置时会改用 Nano Banana。

## 安装到 Orca

> 本次开源发布没有安装插件、没有重启 Orca，也没有改动当前已安装的 `local.image-studio 0.10.0`。如需安装本仓库版本，请先自行备份现有安装与插件数据，避免覆盖。

1. 取得代码：`git clone https://github.com/bysuyn/orca-danqing.git`，然后进入克隆后的目录。
2. 校验插件：

   ```sh
   orca plugin validate <本目录> --json
   ```

3. 安装（会显示权限与批准指纹，确认后再批准）：

   ```sh
   orca plugin install <本目录> --json
   ```

4. 打开面板：

   ```sh
   orca plugin open local.image-studio --panel image-studio --json
   ```

   也可以在 Orca 右侧栏点击对应图标打开。插件 id 固定为 `image-studio`，本机安装后通常显示为 `local.image-studio`。

详细步骤、升级/卸载注意事项与排错见 [docs/INSTALL.md](docs/INSTALL.md)。

## 权限与数据存储

`orca-plugin.json` 当前声明：

- `manifestVersion: 2`、`pluginApi: 1`
- `execution: "trusted-worker"`：插件的后台代码以当前系统用户权限执行，**不是操作系统沙箱**。安装前请自行审阅 `src/` 代码。
- `capabilities: []`：未申请额外 Orca 能力。当前版本**没有**声明 `storage:own`，也没有使用 Orca 的 `orca.storage` API；如果后续改用 Orca 内置存储，需要在 manifest 中增加 `storage:own` 并在安装/升级时重新确认权限。
- 仅贡献一个面板 `image-studio`（`src/panel.html`），不注册命令、快捷键、自定义编辑器或 MCP 服务。

本插件写入的本地位置：

| 位置 | 内容 |
| --- | --- |
| 任务与缓存目录（`<数据根目录>/OrcaImageStudio/jobs-v2/`）<br>Windows：`%LOCALAPPDATA%`（缺省时为系统临时目录）<br>macOS：`~/Library/Application Support`<br>Linux：`$XDG_DATA_HOME` 或 `~/.local/share` | 任务状态、提示词、参考图分块、设置、预览缩略图；`latest` 记录最近任务 |
| `<数据根目录>/OrcaImageStudio/panel-prefs.json` | 最近选择的模型 |
| `<数据根目录>/OrcaImageStudio/panel-history.json` | 历史翻页记住的位置 |
| `<数据根目录>/OrcaImageStudio/panel-language.json` | 界面语言偏好（保留的接口） |
| `STUDIO_OUTPUT_DIR`，未设置时默认为 `~/Pictures/ImageStudio` | 原图结果 PNG，命名 `绘图-<任务UUID>-<序号>.png` |
| Antigravity 自身目录（默认 `~/.gemini/antigravity-cli`） | 仅在调用 Nano Banana 时读写；任务创建的会话记录在任务结束后清理 |

完整说明见 [docs/PRIVACY.md](docs/PRIVACY.md) 与 [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)。

## 模型配置

所有配置通过环境变量或 Windows 当前用户环境变量提供，**不要把密钥写进代码或提交到仓库**。示例模板见 [examples/env.example.ps1](examples/env.example.ps1)。

| 环境变量 | 作用 | 默认值 |
| --- | --- | --- |
| `OPENAI_BASE_URL` | OpenAI 兼容接口地址（必须以 `/` 结尾与否均可；仅允许 `https://`，或本机 `http://localhost` / `127.0.0.1` / `::1`；不允许内嵌用户名密码、查询串或片段） | 无 |
| `OPENAI_API_KEY` | 对应接口的 API Key | 无 |
| `STUDIO_IMAGEGEN_CLI` | `image_gen.py` 的完整路径 | `%CODEX_HOME%\skills\.system\imagegen\scripts\image_gen.py`（未设 `CODEX_HOME` 时为 `~/.codex/...`） |
| `STUDIO_PYTHON` | Python 可执行文件路径 | 自动探测（最高优先级；Windows 优先 `%LOCALAPPDATA%\Python` / `Programs\Python` 与 PATH；macOS 探测 `/opt/homebrew/bin/python3`、`python3.12`、`python3.11`、`/usr/local/bin/python3` 及 PATH；多候选时优先选已安装 Pillow 的解释器） |
| `STUDIO_OUTPUT_DIR` | 原图保存目录 | `~/Pictures/ImageStudio` |
| `STUDIO_AGY_BIN` | Antigravity CLI 可执行文件路径 | PATH 中的 `agy`、`~/.gemini/bin/agy(.exe)`，以及 macOS/Linux 下的 `/opt/homebrew/bin/agy`、`/usr/local/bin/agy`、`~/.local/bin/agy` |
| `STUDIO_AGY_HOME` | Antigravity CLI 状态目录 | `~/.gemini/antigravity-cli` |

### OpenAI 兼容 gpt-image 路线

- 使用前设置 `OPENAI_BASE_URL` 与 `OPENAI_API_KEY`。在 Windows 上，若只在环境变量界面里写入“用户环境变量”，插件的 Python 也会尝试读取 `HKCU\Environment`。
- 模型目录通过 `GET {OPENAI_BASE_URL}/models` 读取（12 秒超时、不跟随重定向、响应上限 2 MB），只把形如 `gpt-image-*` 的 id 视为候选。
- 默认内置模型 id（取决于你的中转/接口是否提供；它们是示例性的中转型号名）：
  `gpt-image-2.6-sunburst`、`gpt-image-2.6-flare`、`gpt-image-2.5-sunburst`、`gpt-image-2.5-flare`、`gpt-image-2.5`、`gpt-image-2`。
  如果你的接口使用其他名字，请同时修改 `src/options.mjs` 的 `imageModels` 与 `src/models.py` 的 `KNOWN` / `AUTO_PRIORITY`。
- `自动` 的尝试顺序以 `src/models.py` 的 `AUTO_PRIORITY` 为准：先 `gpt-image-2.6-sunburst`，再 `gpt-image-2.5-sunburst`、`gpt-image-2.6-flare`、`gpt-image-2.5-flare`、`gpt-image-2.5`、`gpt-image-2`，最后才会在可用时回退到 Nano Banana。只有上游明确返回“模型不存在/不支持”时才切换下一个型号；限流 429、认证 401/403、超时或 503 不会当作模型拒绝。
- 本仓库不包含 `imagegen` CLI。默认路径沿用 Codex 自带的 imagegen skill；如果你有同类 CLI，只要兼容这些参数即可用 `STUDIO_IMAGEGEN_CLI` 指向它：
  `generate|edit --model <id> --no-augment --prompt-file <file> --size <WxH|auto> --quality auto --background auto --n 1 --output-format png --out-dir <dir> [--image <clean-ref.png> ...]`
- `src/cli_run.py` 会为 `gpt-image-2.5/2.6` 系列绕过旧 CLI 只认 `gpt-image-2` 的尺寸白名单，让 6 项尺寸都能提交到上游。若你的 CLI 版本已有等价能力，可自行调整或移除这层包装。

### Google Nano Banana 路线

- 先在 Orca 中登录 Antigravity 账户，并确保本机可以使用 Antigravity CLI（`agy --version`、`agy models` 均成功）。
- 插件通过 `agy -p <指令> --output-format stream-json --print-timeout 230s` 调用 `image-generator` 子代理，并在 Antigravity 的会话记录中查找本次新生成的图片，读取后清理本次创建的会话记录。
- 该路线不需要在插件里配置 `GEMINI_API_KEY`；`models.py` 中的 `GEMINI_API_KEY` / `GOOGLE_API_KEY` / `GOOGLE_APPLICATION_CREDENTIALS` 仅用于在模型目录里提示“是否已配置 Google 凭据”，当前 CLI 路线不会直接使用它们。
- Nano Banana 每次只生成 1 张、最多 3 张参考图、提示词上限 15000 字符；比例通过提示词控制，实际比例与请求偏差超过 3% 时会在结果中给出提示。

更完整的参数与故障码说明见 [docs/CONFIGURATION.md](docs/CONFIGURATION.md)。

## 尺寸与比例（固定 6 项）

0.10.0 将所有模型统一收敛为以下 6 项，顺序固定，切换模型不会改变列表：

| 选项 | 传给接口的尺寸 | 说明 |
| --- | --- | --- |
| 自动 | `auto` | 由上游/子代理决定；Nano Banana 不额外指定比例 |
| 1:1 | `1024x1024` | |
| 3:4 | `960x1280` | 竖图 |
| 4:3 | `1280x960` | 横图 |
| 16:9 | `1536x864` | 宽屏横图 |
| 9:16 | `864x1536` | 竖屏 |

- 提示词中如果只出现**一组**明确的尺寸（如 `1280x960`）或比例（如 `4:3`），会覆盖下拉选择；出现多组冲突时报错要求只保留一个。
- 只支持上表 5 种比例与 5 个数值尺寸；`3:2`、`2:3`、`1536x1024`、`1024x1536`、`2048x2048`、`3840x2160` 等旧尺寸会被明确拒绝，不会静默缩放。
- 界面不提供质量、背景、数量切换；后端统一使用 `quality: auto`、`background: auto`、每次 1 张。

## 使用说明

### 参考图

- 支持拖入、粘贴或点击添加；格式限单帧 PNG、JPEG、WebP。
- 最多 16 张，单张 ≤ 8 MiB，合计 ≤ 16 MiB；单张像素上限 1600 万；Nano Banana 最多 3 张。
- 参考图按 40 KiB 分块上传给插件后台；后台用 Pillow 重新解码、按 EXIF 方向转正、转为 RGBA 并清除元信息后再提交；任务结束后删除临时参考图与清理后的副本。
- 解码失败会给出明确提示，且本次不会提交到图像接口。

### 历史与结果操作

- 每次生成 1 张，原图自动保存到输出目录，文件名 `绘图-<任务UUID>-<序号>.png`；历史列表只显示状态完成、未被删除且文件仍存在的记录（最多 500 条，按时间倒序）。
- 底部翻页条可逐张浏览历史，并记住上次位置；手动移动或删除输出文件后，对应记录将不再出现在历史中。
- 「在 Orca 打开」实际是在面板内弹出当前窗口预览；「复制图片」在 Windows 下通过 PowerShell、在 macOS 下通过 `/usr/bin/osascript` 把 PNG 写入剪贴板（Linux 暂不支持复制图片，请使用另存为）；「另存为」通过 Orca 的保存对话框导出（导出前会校验原文件 SHA-256，若原文件被改动会拒绝）；「删除」需要 60 秒内二次确认，只删除当前这张 PNG 及其缩略图，不影响其他结果。
- 同一时间只允许一个任务运行；上次任务若因异常中断超过 18 分钟，会被视为失败并允许重新生成。
- 界面语言跟随 Orca 语言（中文/英文）自动切换。

## 限制与常见问题

**项目名称和仓库地址是什么？**
中文名「丹青」，英文名「Orca Danqing」，GitHub 公开仓库 `bysuyn/orca-danqing`（MIT）。命名过程、候选名称与改名工具说明见 [docs/NAMING.md](docs/NAMING.md)。

**支持 macOS / Linux 吗？**
已支持 Windows 与 macOS：
- **macOS**：已在 **macOS 27.0 (arm64) / Orca 1.4.320** 完成插件校验（`orca plugin validate`）、JS/Python 语法与 AST 检查、插件单元测试与 Skill 22 项离线单元测试，并实测 `osascript` 剪贴板环境可用；为避免消耗额度，未在 Mac 上发起真实生图 API 调用。macOS 复制图片使用 `/usr/bin/osascript`，任务数据保存在 `~/Library/Application Support/OrcaImageStudio/jobs-v2`，并自动探测 Homebrew Python 与 `/opt/homebrew/bin/agy`、`/usr/local/bin/agy`。注意 macOS 系统与 Homebrew Python 默认不预装 Pillow，建议安装 Homebrew Python（3.12+）并在虚拟环境或对应 Python 中运行 `pip3 install -r requirements.txt`（必要时通过 `STUDIO_PYTHON` 指定解释器）。
- **Linux**：任务数据保存在 `$XDG_DATA_HOME/OrcaImageStudio/jobs-v2`（默认 `~/.local/share/OrcaImageStudio/jobs-v2`）；当前暂不支持「复制图片」到系统剪贴板，请使用「另存为」导出 PNG。

**提示“当前接口配置不完整”**
检查 `OPENAI_BASE_URL`、`OPENAI_API_KEY` 是否同时设置，且地址满足 HTTPS/本机 HTTP 限制；修改用户环境变量后请重启 Orca 或重新打开面板/插件，让新环境变量生效。

**提示“未找到已安装的 imagegen CLI”**
默认查找 `%CODEX_HOME%\skills\.system\imagegen\scripts\image_gen.py`（或 `~/.codex/...`）。请安装兼容的 imagegen CLI，或设置 `STUDIO_IMAGEGEN_CLI` 指向实际脚本路径。

**提示“本机 Python 后台未能完成任务”/“缺少 Python 依赖 Pillow”/“未能连接绘图后台”**
确认已安装 Python 3.10+ 与 Pillow（Windows：`py -m pip install -r requirements.txt`；macOS/Linux：`pip3 install -r requirements.txt` 或在虚拟环境中安装并设置 `STUDIO_PYTHON`），并确认 `STUDIO_PYTHON` 或 PATH 可用；任务等待超过 10 分钟会超时失败。

**Nano Banana 不可用或提示未登录**
先在 Orca 的 Antigravity 账户中完成登录，并确认终端里 `agy --version`、`agy models` 能正常返回；如果 CLI 不在默认位置，设置 `STUDIO_AGY_BIN`。额度/频率限制（429/配额）会映射为明确提示，过一会再试。

**接口返回 503 / “中转暂无可用账号” / 429**
这是上游接口或中转的账号/额度问题，插件不会把它当作模型拒绝，也不会自动切换模型；请稍后重试或更换可用接口。

**模型目录为空 / 刷新后没有模型**
确认接口支持 `GET /models` 且返回 OpenAI 格式的 `data` 列表，key 有权限；`gpt-image-*` 之外的型号不会进入 gpt-image 模型列表（Nano Banana 由本机 Antigravity 可用性决定）。

**为什么没有 3:2、2:3、2048×2048、3840×2160？**
0.10.0 按确认结果把尺寸收敛为 6 项；旧尺寸会明确报错而不是静默替换，以避免结果与选择不一致。

**输出文件在哪里？会占满磁盘吗？**
原图保存在 `STUDIO_OUTPUT_DIR`（默认 `~/Pictures/ImageStudio`），不会自动清理，请自行管理；任务缓存（提示词、参考图、缩略图）在 Windows 位于 `%LOCALAPPDATA%\OrcaImageStudio\jobs-v2`、macOS 位于 `~/Library/Application Support/OrcaImageStudio/jobs-v2`、Linux 位于 `${XDG_DATA_HOME:-~/.local/share}/OrcaImageStudio/jobs-v2`，超过 7 天的非最近任务会在插件启动时清理。

**英文界面不完整？**
英文文案由 `src/i18n.js` 的中文原文映射而来；若新增中文提示而漏加映射，会显示英文兜底句。欢迎通过 Issue/PR 补充。

**有哪些基础检查？**
本仓库包含基础选项单元测试 `src/options.test.mjs` 与跨平台路径/剪贴板/Python 探测测试 `src/platform.test.mjs`（均可通过 `orca plugin test . --json` 运行），以及 `node --check`、`python -B -c "compile(...)"`、`skill/` 22 项离线测试、`orca plugin validate . --json` 与 `tools/check-release.ps1`。原验收脚本涉及本机路径与真实接口调用，不适合直接公开，未纳入仓库。

## 隐私与安全声明

- **无遥测、无统计、无自建服务器**：插件只通过 Orca 面板桥与本地后台通信，不监听端口，不向本项目维护者发送任何数据。
- **数据去向**：使用 gpt-image 路线时，提示词与处理后的参考图会发送到**你配置的 `OPENAI_BASE_URL`**；使用 Nano Banana 路线时，会通过本机 Antigravity CLI 发送给对应服务。请自行确认这些服务的数据条款。
- **凭据处理**：API Key 只从环境变量/Windows 用户环境变量读取，仅用于调用接口；不会写入仓库、不会写入日志、不会传给面板前端，状态消息只包含固定的中文/英文错误文案。
- **元数据清理**：参考图在提交前会重新解码并去除 EXIF/元信息；预览缩略图保存为 WebP ≤ 36 KiB；任务完成后清理提示词、参考图与清理图。
- **本机数据**：任务缓存、偏好与历史位置保存在本插件自己的本地目录；Antigravity 会话记录只读取本次创建的会话并清理，不主动读取其他会话或用户文件。
- **安装信任**：`trusted-worker` 会以你的用户权限执行代码，安装前请审阅源码并确认批准指纹；不要从不可信来源安装修改版。
- **报告安全问题**：请使用 GitHub 私密安全公告（Security Advisories）报告，不要在公开 Issue 中贴出密钥、Cookie、接口地址或个人路径。本仓库不在代码或文档中公开个人联系方式。

详见 [docs/PRIVACY.md](docs/PRIVACY.md)。

## 目录结构

```text
.
├─ orca-plugin.json          # Orca 插件清单（丹青 / Orca Danqing）
├─ src/
│  ├─ worker.mjs             # 后台入口：任务、偏好、历史、导出、复制、删除
│  ├─ platform.mjs           # 跨平台数据目录、macOS 剪贴板参数、Python 探测
│  ├─ platform.test.mjs      # 跨平台缓存目录、剪贴板参数与 Python 探测单测
│  ├─ options.mjs            # 模型与 6 项尺寸校验
│  ├─ options.test.mjs       # 基础尺寸/选项单元测试（orca plugin test）
│  ├─ panel.html             # 面板结构
│  ├─ panel.js               # 面板交互与历史翻页
│  ├─ i18n.js                # 中英文界面文案
│  ├─ studio.css             # 面板样式
│  ├─ render.py              # 单任务渲染：OpenAI 路线 / Nano Banana 路线
│  ├─ models.py              # 读取 OpenAI 兼容模型目录
│  ├─ nano_banana.py         # 调用本机 Antigravity CLI
│  └─ cli_run.py             # 兼容 gpt-image 2.5/2.6 的尺寸校验包装
├─ skill/                    # Agent Skill（兼容名 orca-danqing-skill）
│  ├─ SKILL.md               # Skill 操作规范
│  ├─ README.md              # Skill 导航与安装
│  ├─ pitfalls.md            # 失败排查与常见坑
│  ├─ examples/prompts.md    # 示例提示词
│  ├─ scripts/
│  │  ├─ danqing_image.py    # 可复用生图脚本
│  │  └─ cli_run.py          # imagegen CLI 尺寸校验包装
│  └─ tests/test_danqing_image.py  # 离线单元测试
├─ docs/
│  ├─ NAMING.md              # 名称审核记录与改名说明
│  ├─ INSTALL.md             # 安装、升级、卸载、排错
│  ├─ CONFIGURATION.md       # 环境变量与模型配置
│  ├─ PRIVACY.md             # 数据流与隐私说明
│  ├─ ARCHITECTURE.md        # 结构与安全控制
│  └─ RELEASE_CHECKLIST.md   # 发布步骤与发布记录
├─ examples/
│  ├─ prompts.md             # 中英文示例提示词
│  └─ env.example.ps1        # 环境变量模板（不含真实密钥）
├─ tools/
│  ├─ apply-name.ps1         # 一键替换名称占位符（保留供后续改名使用）
│  └─ check-release.ps1      # 发布前敏感信息/绝对路径检查
├─ requirements.txt          # Python 依赖（Pillow）
├─ CHANGELOG.md
├─ LICENSE                   # MIT（代码）
├─ .gitignore
└─ .gitattributes
```

## 项目名称与开源协议

- **项目名称**：中文「丹青」，英文「Orca Danqing」；GitHub 仓库 `bysuyn/orca-danqing`。命名审核记录与候选历史见 [docs/NAMING.md](docs/NAMING.md)。
- **许可证**：代码采用 **MIT License**（见 [LICENSE](LICENSE)，版权主体见 LICENSE）。生成的图片、以及 `imagegen` CLI、Antigravity CLI、OpenAI 兼容接口等第三方服务受其各自条款约束，不在本项目许可范围内。
- 如未来希望加入明确的专利授权，可选 Apache-2.0；如希望衍生作品保持开源，可选 GPL-3.0；当前版本采用 MIT。
