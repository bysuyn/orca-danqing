# 配置说明

本插件不读取 `.env` 文件，只读取进程环境变量（Windows 下部分 Python 代码也会尝试读取当前用户注册表中的环境变量）。修改用户环境变量后，请重启 Orca 或重新打开面板/插件使其生效。

## 环境变量总表

| 变量 | 必需性 | 默认值 | 说明 |
| --- | --- | --- | --- |
| `OPENAI_BASE_URL` | 使用 gpt-image 路线时必需 | 无 | OpenAI 兼容接口基础地址。只允许 `https://`；也允许本机 `http://localhost`、`http://127.0.0.1`、`http://[::1]`。不能包含用户名/密码、查询串或片段。 |
| `OPENAI_API_KEY` | 使用 gpt-image 路线时必需 | 无 | 对应接口的 API Key；只保存在本机环境变量中，不要提交到仓库。 |
| `STUDIO_IMAGEGEN_CLI` | 可选 | `${CODEX_HOME:-~/.codex}/skills/.system/imagegen/scripts/image_gen.py` | 兼容 `imagegen` CLI 的脚本路径。 |
| `STUDIO_PYTHON` | 可选 | 自动探测 | Python 解释器路径（最高优先级）；插件需要 Pillow。未设置时：Windows 探测 `%LOCALAPPDATA%\Python` / `Programs\Python` 与 PATH；macOS 探测 PATH 及 `/opt/homebrew/bin/python3`、`python3.12`、`python3.11`、`/usr/local/bin/python3` 等候选；多候选时优先选能 `import PIL` 的解释器。 |
| `STUDIO_OUTPUT_DIR` | 可选 | `~/Pictures/ImageStudio` | 原图 PNG 的保存目录；历史列表也从这里读取 `绘图-<任务UUID>-<序号>.png`。 |
| `STUDIO_AGY_BIN` | 可选 | PATH 中 `agy`、`~/.gemini/bin/agy(.exe)`，以及 macOS/Linux `/opt/homebrew/bin/agy`、`/usr/local/bin/agy`、`~/.local/bin/agy` | Antigravity CLI 可执行文件。 |
| `STUDIO_AGY_HOME` | 可选 | `~/.gemini/antigravity-cli` | Antigravity CLI 状态目录（含 `brain/`、`conversations/`）。 |
| `GEMINI_API_KEY` / `GOOGLE_API_KEY` / `GOOGLE_APPLICATION_CREDENTIALS` | 可选 | 无 | 仅在模型目录中提示 Google 凭据是否已配置；当前 Nano Banana 路线实际通过本机 Antigravity CLI 登录态运行，不直接使用这些变量。 |

> 路径中的 `~` 指当前用户主目录。插件任务缓存与偏好目录按平台区分：Windows 使用 `%LOCALAPPDATA%\OrcaImageStudio\jobs-v2`（未定义时退回系统临时目录）；macOS 使用 `~/Library/Application Support/OrcaImageStudio/jobs-v2`；Linux 使用 `${XDG_DATA_HOME:-~/.local/share}/OrcaImageStudio/jobs-v2`。
>
> macOS 平台说明：已在 macOS 27.0 (arm64) / Orca 1.4.320 完成离线校验、语法与单测实测（未在 Mac 发起真实生图消耗额度）。macOS 复制图片使用 `/usr/bin/osascript`，建议安装 Homebrew Python 与 Pillow（`pip3 install -r requirements.txt` 或虚拟环境配合 `STUDIO_PYTHON`）。

## 设置环境变量（PowerShell 示例）

临时设置（只对当前终端及从该终端启动的 Orca 生效）：

```powershell
$env:OPENAI_BASE_URL = 'https://your-openai-compatible.example/v1'
$env:OPENAI_API_KEY  = '<YOUR_API_KEY>'
$env:STUDIO_OUTPUT_DIR = Join-Path $env:USERPROFILE 'Pictures\Studio'
```

持久化到当前用户（写入后需要重启 Orca）：

```powershell
[Environment]::SetEnvironmentVariable('OPENAI_BASE_URL', 'https://your-openai-compatible.example/v1', 'User')
[Environment]::SetEnvironmentVariable('OPENAI_API_KEY', '<YOUR_API_KEY>', 'User')
```

仓库中的 [examples/env.example.ps1](../examples/env.example.ps1) 提供了可直接修改的模板。示例中的地址与密钥均为占位符，不代表任何真实服务。

## OpenAI 兼容 gpt-image 路线

### 1. 接口要求

- 实现 OpenAI 风格的 `GET {OPENAI_BASE_URL}/models`，返回 `{"data": [{"id": "..."}, ...]}`；插件只检查其中形如 `^gpt-image-[a-z0-9][a-z0-9._-]{0,63}$` 的模型 id。
- 实现图像生成与编辑接口，并支持插件通过 `imagegen` CLI 传入的参数（见下文）。
- 接口必须是 HTTPS（本机回环地址除外）；重定向会被拒绝；`/models` 响应限制 2 MB、超时 12 秒。

### 2. 默认内置模型 id

这些 id 来自 0.10.0 默认配置，属于**示例性中转模型名**，是否可用取决于你的接口：

| 顺序 | 模型 id | 备注 |
| --- | --- | --- |
| 1 | `gpt-image-2.6-sunburst` | `自动` 首选（`PRIMARY`） |
| 2 | `gpt-image-2.5-sunburst` | `FALLBACK`，`自动` 第二顺位 |
| 3 | `gpt-image-2.6-flare` | `自动` 第三顺位 |
| 4 | `gpt-image-2.5-flare` | `自动` 第四顺位 |
| 5 | `gpt-image-2.5` | `自动` 第五顺位 |
| 6 | `gpt-image-2` | `自动` 第六顺位 |

- 如果你的接口使用其他模型 id，请同步修改：
  - `src/options.mjs` 的 `imageModels`（允许手动选择的 id 列表）；
  - `src/models.py` 的 `KNOWN`、`EXTRA_KNOWN`、`CATALOG_IDS`、`AUTO_PRIORITY`、`TESTED`；
  - `src/panel.js` 的 `SHORT`（界面短名称，可选）；
  - 如 id 不符合 `gpt-image-*` 规则，还需调整 `src/models.py` 的 `MODEL_RE`。
- 手动选择某个模型时，该模型必须出现在 `/models` 目录中，否则面板会提示不可用；手动选择不会回退到其他模型。
- `自动` 模式的路由：
  1. 若接口目录可用，按 `AUTO_PRIORITY` 排序；若没有目录但 OpenAI 环境变量完整，则按 `AUTO_PRIORITY` 逐个尝试。
  2. 只有上游明确返回“模型不存在/不支持/无权限”（400/403/404/422 中的模型错误）才尝试下一个模型。
  3. 遇到 429 限流、401/403 认证失败、400/404 参数错误、超时不会切换模型；遇到 503 且提示没有可用账号时，若 Nano Banana 可用则改用 Nano Banana。
  4. 如果完全未配置 OpenAI，但 Nano Banana 可用，则自动改用 Nano Banana 并提示。

### 3. imagegen CLI 契约

本仓库不包含 CLI 本体。默认路径是 Codex 自带的 imagegen skill 脚本；你也可以把兼容脚本放到 `STUDIO_IMAGEGEN_CLI` 指向的位置。

插件会以当前 Python 解释器调用（有参考图时先调用 `src/cli_run.py` 包装尺寸校验）：

```text
generate|edit
  --model <model-id>
  --no-augment
  --prompt-file <prompt.txt>
  --size <auto|1024x1024|960x1280|1280x960|1536x864|864x1536>
  --quality auto
  --background auto
  --n 1
  --output-format png
  --out-dir <job-dir>
  [--image <clean-ref-0.png> ...]
```

- CLI 需要在 `--out-dir` 生成名为 `image_1.png` 的 PNG（插件只读取该文件并重命名为结果）。
- `src/cli_run.py` 会为 `gpt-image-2.5` / `gpt-image-2.6` 的四个型号绕过旧 CLI 只接受 `gpt-image-2` 的尺寸白名单，使 6 项尺寸都能提交；它会寻找 CLI 中的 `_validate_size`、`_validate_gpt_image_2_size` 与 `ALLOWED_LEGACY_SIZES`。如果你的 CLI 没有这些符号，包装层会退化为调用原校验函数。
- 调用时传入的环境变量包含 `OPENAI_BASE_URL`、`OPENAI_API_KEY`、`PYTHONUTF8=1`、`OPENAI_LOG=error`；CLI 的 stderr 不会直接展示给面板，插件只根据 HTTP 状态/错误类型给出固定提示。

## Google Nano Banana 路线

- 前置：本机已安装并登录 Antigravity（在 Orca 的 Antigravity 账户中登录）。可用性探测顺序：
  1. `STUDIO_AGY_BIN` 指向的文件存在；
  2. PATH 中的 `agy`；
  3. `~/.gemini/bin/agy.exe`（Windows）或 `~/.gemini/bin/agy`；
  4. 非 Windows 平台继续探测 `/opt/homebrew/bin/agy`、`/usr/local/bin/agy`、`~/.local/bin/agy`（兼容 GUI 启动的 Orca 进程 PATH 不含 Homebrew 目录的情况）。
- 同时要求 Antigravity 状态目录存在（默认 `~/.gemini/antigravity-cli`，可用 `STUDIO_AGY_HOME` 覆盖）。
- 探测命令：`agy --version`（5 秒）与 `agy models`（10 秒）；任一失败视为不可用/未登录。
- 生成命令：`agy -p "<拼接后的指令>" --output-format stream-json --print-timeout 230s`，总超时 250 秒；工作目录为临时目录。
- 指令由固定前缀、参考图绝对路径（最多 3 张）、比例映射（`SIZE_RATIO`）与用户提示词组成；总长度上限 16000 字符（面板侧另限制用户提示词 15000 字符）。
- 结果查找：从 stdout 的 JSON 事件中提取本次 `conversation_id`，在 `brain/<conversation_id>/` 中查找本次开始后新增的 PNG/JPEG/WebP（单文件 ≤ 10 MiB，取最新一张）。
- 清理：任务结束后仅删除本次新建的 `brain/<id>` 目录与 `conversations/<id>.db*` 文件，以及临时工作目录；不会删除任务开始前已有的会话。
- 错误映射：`usage-limit`（额度/频率）、`signed-out`（未登录）、`timed-out`（超时）、`too-many-refs`（>3 张参考图）、`too-long`（提示词过长）、`refused`、`no-image`、`failed`、`unavailable`。

## 尺寸与提示词校验

- `src/options.mjs` 的 `sizes` 固定为：`auto`、`1024x1024`、`960x1280`、`1280x960`、`1536x864`、`864x1536`。
- 提示词扫描规则：
  - 尺寸写法 `数字x数字`（支持 `x`、`X`、`×`、`＊`、`*`）；
  - 比例写法 `数字:数字`（支持 `:`、`：`）；
  - 只支持比例 `1:1`、`3:4`、`4:3`、`16:9`、`9:16`，分别映射到 `1024x1024`、`960x1280`、`1280x960`、`1536x864`、`864x1536`；
  - 只支持上述 5 个数值尺寸；其他尺寸或比例直接报错；
  - 提示词里出现多组不同目标时报错（不静默取最后一个）；
  - 恰好一组目标时覆盖尺寸下拉框的选择。
- 质量、背景与数量在 0.10.0 面板中不暴露，后端固定 `quality: auto`、`background: auto`、每次 1 张。

## 输出与历史

- 原图：`STUDIO_OUTPUT_DIR/绘图-<任务UUID>-<序号>.png`。
- 缩略图：任务目录中的 `preview-<序号>.webp`（≤ 36 KiB，最长边 ≤ 720 px 逐级压缩）。
- 历史：扫描任务目录的 `state.json`，只保留 `status=done`、未删除、对应 PNG 仍存在的记录，最多 500 条；按文件修改时间倒序排列。
- 任务缓存默认 7 天后清理（`jobs-v2` 中除最近任务外的 UUID 目录），提示词/参考图/清理图在任务结束后删除。
