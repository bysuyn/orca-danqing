---
name: orca-danqing-skill
description: 使用丹青 / Orca Danqing 的本机生图与参考图编辑能力出图：优先调用本机 Antigravity CLI 的 image-generator 子代理（Nano Banana，需已登录 Antigravity），支持文本生图、最多 3 张参考图和比例提示，也可使用 OpenAI gpt-image 兼容中转并自动回退；支持自动、1:1、3:4、4:3、16:9、9:16 六档尺寸，覆盖输出与自动保存、提示词写法、耗时、额度与失败排查。
license: MIT
metadata:
  version: "1.0.0"
  short-description: 丹青 / Orca Danqing 生图与参考图编辑 Agent Skill
---

# 丹青 / Orca Danqing 生图与参考图编辑

把「丹青 / Orca Danqing」的本机生图能力交给任何能执行命令的 AI 或用户：用提示词出图、用参考图改图，并把结果保存到本地。本 Skill 不绑定某台电脑的绝对路径，所有路径都通过参数、环境变量或 `~` 相对路径确定。

> 名称：中文「丹青」，英文「Orca Danqing」；仓库为 `suyn231-sudo/orca-danqing`，本 Skill 位于 `skill/` 子目录，Skill 名保留 `orca-danqing-skill` 以兼容已有调用。脚本文件名 `scripts/danqing_image.py`、环境变量 `DANQING_*`、输出前缀 `danqing-` 等也保留原样。
>
> 路径约定：下文命令默认在 `skill/` 目录内执行；若从仓库根目录执行，请把 `scripts/` 改为 `skill/scripts/`（离线测试请先 `cd skill` 再运行 `python -m unittest discover -s tests -v`）。安装到 `.agents/skills/orca-danqing-skill` 或 `~/.codex/skills/orca-danqing-skill` 后，直接在 Skill 目录内运行即可。

## 1. 何时使用

适用：

- 用户要求「画一张 / 生成配图 / 做封面 / 出角色立绘 / 改图 / 按参考图生成」。
- 需要把文本生图或参考图编辑整理成可复现的命令，交给本机执行。
- 用户明确提到「丹青」「Orca Danqing」「orca-danqing-skill」「orca-danqing」「Nano Banana」「Antigravity 生图」或本仓库。

不适用：

- 需要精确像素级排版、矢量图或可编辑源文件（本流程只输出位图，排版文字需生成后另行处理）。
- 需要透明背景素材（Nano Banana 不接收背景参数；OpenAI gpt-image 转发的透明能力也随模型/接口变化，不能默认保证）。
- 视频生成、3D 建模或音频生成。

## 2. 出图路线与优先级

### 路线 A（首选）：本机 Antigravity CLI 的 image-generator 子代理

前提：本机已安装 Antigravity CLI（`agy`），且已完成登录。满足以下条件才算可用：

- `agy` 可执行（在 `PATH` 中，或位于 `~/.gemini/bin/agy` / `~/.gemini/bin/agy.exe`，或用 `DANQING_AGY_BIN` / `AGY_BIN` 指定）。
- `~/.gemini/antigravity-cli` 配置目录存在。
- `agy --version` 返回成功。
- `agy models` 返回成功且有输出（说明已登录且能取到模型）。

调用方式：让 Antigravity 调用内置 `generate_image` 工具（Nano Banana，不是模型目录里的独立模型），并等待子代理完成：

```text
agy -p "<组装后的提示词>" --output-format stream-json --print-timeout 230s
```

组装后的提示词必须按以下顺序拼接：

1. 固定前缀（不要省略，否则代理可能只回复文字或把图片另存到别处）：
   `Use the image-generator subagent for this and wait for it to finish. Do not copy, move or save the image yourself.`
2. 参考图（0–3 张，本地文件绝对路径或可解析路径）：
   `Use these reference image files as input: "<ref1>", "<ref2>".`
3. 比例提示（仅当不是「自动」时）：
   `Use a 3:4 aspect ratio.`（把 `3:4` 换成所选比例）
4. 用户的提示词正文。

输出位置与提取：图片由子代理写到 `~/.gemini/antigravity-cli/brain/<conversation_id>/`。从命令的 NDJSON 输出中解析 `conversation_id`、`result.conversation_id` 或 `step_update.subagent_info.subagents[].conversation_id`，在该次运行开始后新增的 PNG / JPG / JPEG / WebP 中取最新一张（1 字节至 10 MiB），保存到目标位置。只清理本次新建的会话记录与临时目录，不碰其他会话。

推荐直接用本 Skill 的脚本 `scripts/danqing_image.py`（仓库路径 `skill/scripts/danqing_image.py`；已实现上述调用、解析、选图和清理）：

```bash
python scripts/danqing_image.py --prompt "一只绿毛小狐狸在桌前研墨，水墨国风，留白充足，1:1" --size 1:1 --out ./out
python scripts/danqing_image.py --prompt "只把围巾从红色改成深蓝色，保持人物脸部、姿势和背景不变" --ref ./ref.png --size 3:4 --out ./out/edit.png
```

Nano Banana 特性：

- 支持文本生图和参考图编辑（最多 3 张参考图）。
- 支持比例提示，实际分辨率由 Antigravity 决定（可能输出 1024×1024、1344×756 等），不是像素级精确尺寸承诺。
- 每次只生成 1 张；不支持质量档、背景/透明参数、批量多张。
- 单张耗时约 30 秒（受排队、额度和网络影响）；脚本默认超时 250 秒，内部 `--print-timeout 230s`。
- 消耗当前 Antigravity 账户额度。遇到 429 / `RESOURCE_EXHAUSTED` / `quota` 时提示「Nano Banana 额度或频率受限，请稍后重试。」；等待额度重置后再试，不要连续重试。

### 路线 B：OpenAI gpt-image 兼容中转（本机已配置时）

前提：本机设置了 `OPENAI_BASE_URL` 与 `OPENAI_API_KEY`，并安装有 imagegen CLI（默认 `~/.codex/skills/.system/imagegen/scripts/image_gen.py`，或用 `CODEX_HOME` / `DANQING_IMAGEGEN_CLI` 指定；Windows 下也可从当前用户环境变量读取）。

中转型号系列（是否可选以实时 `/models` 目录为准，目录未列出的型号不要手写假选项）：

- `gpt-image-2.6-sunburst`、`gpt-image-2.6-flare`
- `gpt-image-2.5-sunburst`、`gpt-image-2.5-flare`、`gpt-image-2.5`
- `gpt-image-2`

命令示例（提示词放文件，避免命令行转义问题；密钥只从环境变量读取，绝不打印）：

```bash
python scripts/cli_run.py "$CODEX_HOME/skills/.system/imagegen/scripts/image_gen.py" generate \
  --model gpt-image-2.6-sunburst --no-augment --prompt-file ./prompt.txt \
  --size 960x1280 --quality auto --background auto --n 1 \
  --output-format png --out ./out/image.png
```

参考图编辑把子命令换成 `edit`，并为每张参考图加 `--image <路径>`（可重复，面板侧最多 16 张）。`scripts/cli_run.py` 包装器的作用：本机旧 imagegen CLI 只对字面 `gpt-image-2` 放行灵活尺寸，会以 `size must be one of ...` 在本地拦截 2.5/2.6 的 4:3、3:4、16:9、9:16；包装器让 `gpt-image-2 / 2.5 / 2.6` 系列共用 `gpt-image-2` 的尺寸校验（最大边 3840、16 的倍数、长短边比 ≤3:1、总像素限制），无效尺寸仍会在本地被拒绝。

也可用脚本直接走中转：

```bash
python scripts/danqing_image.py --provider openai --model gpt-image-2.6-sunburst \
  --prompt "..." --size 16:9 --out ./out/cover.png
```

中转路由规则：

- 手动指定 gpt-image 型号时精确路由，失败不回退。
- 自动模式下，只有上游**明确拒绝模型**（如 400/403/404/422 且代码为 `model_not_found`、`unsupported_model`、`model_not_supported`、`invalid_model`、`model_access_denied`，或明确说明模型不存在/不支持）才按目录顺序换下一个型号。
- 429 限流/额度不足、超时、认证失败等不换型。
- 中转返回 503 `No available compatible accounts` 时，提示「图像接口暂时不可用（中转暂无可用账号），请检查配置或稍后重试。」；丹青面板的「自动」模式下若 Nano Banana 可用，会自动改用 Nano Banana 并提示「已自动改用 Nano Banana 生成。」。脚本 `--provider openai` 或手动固定型号遇到 503 时直接失败，不切换。

### 路线 C：Orca 右侧栏「丹青」面板（给用户直接操作）

1. 在 Orca 右侧栏打开「丹青」（本地插件 `local.image-studio`，面板 `丹青`）。
2. 在提示词框写画面或修改要求；需要改图时拖入、粘贴或选择参考图。
3. 在模型胶囊选择「自动」「Nano Banana」或中转实际列出的 gpt-image 型号；在比例胶囊选择六档之一。
4. 点「生成图片」，等待约 30 秒/张；生成后结果卡提供：在 Orca 打开（当前窗口预览）、复制图片、另存为、删除，以及历史上一张/下一张翻页。
5. 面板会把模型选择记到本机偏好文件，下次打开沿用；模型列表可通过刷新重新读取。

### 面板「自动」模型的路由

- 优先尝试已配置的 OpenAI 兼容中转（按实时目录排序）；中转未配置、目录没有可用图像型号，或返回 503 时，如果 Nano Banana 可用，则自动改用 Nano Banana 并提示。
- 中转型号被明确拒绝时，按目录顺序尝试下一个中转型号；全部被拒且 Nano Banana 不可用时才失败。
- 429/额度、超时、认证失败等不换型；所有候选都失败时任务以失败结束，不会残留「运行中」。
- 面向 AI 执行者时，优先用路线 A（Antigravity）；Antigravity 不可用或本次失败时，再用 `--provider openai` 或脚本 `--provider auto` 回退到中转。脚本默认 `auto` 即「先 Antigravity，再 OpenAI 中转」。

## 3. 尺寸与比例（最终 6 档，顺序固定）

所有模型共用以下 6 档，**顺序为：自动、1:1、3:4、4:3、16:9、9:16**。不要提供 3:2、2:3、2048×2048、3840×2160 等列表外选项。

| 顺序 | 选项 | 对应像素（OpenAI 传参） | Antigravity 比例提示 |
| --- | --- | --- | --- |
| 1 | 自动 | `auto` | 不加比例提示 |
| 2 | 1:1 | `1024x1024` | `1:1` |
| 3 | 3:4 | `960x1280` | `3:4` |
| 4 | 4:3 | `1280x960` | `4:3` |
| 5 | 16:9 | `1536x864` | `16:9` |
| 6 | 9:16 | `864x1536` | `9:16` |

提示词内的比例/尺寸规则：

- 提示词里只允许出现一组明确的比例或尺寸；多组并存会报错「提示词含多组尺寸，请只保留一个输出尺寸。」。
- 支持的比例只有 `1:1`、`3:4`、`4:3`、`16:9`、`9:16`；支持的像素写法只有 `1024x1024`、`960x1280`、`1280x960`、`1536x864`、`864x1536`（`x` 也接受 `×`、`*`、`＊`）。
- 提示词中的单一明确比例/尺寸优先于下拉/参数选择；不在列表内或冲突时直接拒绝，不做静默裁切或缩放。
- 建议：把比例交给 `--size`（脚本）或比例胶囊（面板）控制，提示词正文不要重复写多组数字；如需在提示词中强调画幅，只在结尾写一次，例如 `16:9`。

实际像素：

- 上游不保证精确像素。Nano Banana 由 Antigravity 决定实际分辨率；OpenAI 中转也可能返回相近比例的其它像素（例如请求 16:9 得到 1672×941）。
- 面板与脚本会核对实际宽高比：与请求比例偏差超过约 3% 才提示警告；比例一致但像素不同不提示。以实际输出为准，必要时自行裁切，不要声称已精确输出指定像素。

## 4. 参考图

- Nano Banana：最多 **3 张**；超过会提示「Nano Banana 最多使用 3 张参考图；请移除多余图片或换用其他模型。」。文本生图不带参考图；编辑时把参考图本地路径放进提示词（脚本用 `--ref` 自动拼入）。
- OpenAI 中转：面板侧最多 16 张；脚本侧每个参考图一个 `--ref` / `--image`。
- 格式与体积（面板校验）：单帧 PNG、JPEG、WebP；单张 ≤ 8 MiB，合计 ≤ 16 MiB，每张 ≤ 1600 万像素。参考图会去掉 EXIF 等元信息后再提交；不支持多帧/动图。
- 参考图编辑的提示词要同时写清「改什么」和「保持什么」，一次只改少量目标；多张参考图时说明每张的用途（如人物、服装、场景）。
- 如果面板上传报错「未能连接绘图后台」或「请求内容过大」，先缩小参考图、减少张数或缩短提示词再试；命令行脚本直接传路径，不经过面板的分块上传。

## 5. 输出、另存为与自动保存

- 面板每次成功生成 1 张，结果统一转存为 PNG。
- **自动保存位置**：丹青插件默认保存到 `STUDIO_OUTPUT_DIR` 环境变量指定的目录，未设置时为 `~/Pictures/ImageStudio`（具体以本机部署配置为准），文件名 `绘图-<任务ID>-1.png`（`<任务ID>` 是随机 UUID；当前 0.10.0 每次 1 张，序号为 1）。每张原图在生成完成后落盘，生成结果不会被 7 天任务缓存清理影响；任务缓存（提示词、参考图、预览等）位于 `%LOCALAPPDATA%\OrcaImageStudio\jobs-v2`，正常结束会删除提示词与参考图，7 天前的非最近任务会被清理。
- **另存为**：点击「另存为」会打开系统原生保存对话框，把当前结果复制到用户选择的位置；不会移动或覆盖自动保存的原图。取消、保存或失败都有对应提示。
- **其它结果操作**：在 Orca 打开（只在当前面板内预览，不跳转其他窗口）、复制图片（真实剪贴板位图）、删除（仅删当前这一张已保存 PNG，需二次确认，不影响其他结果）、上一张/下一张翻页（重开恢复上次浏览位置）。
- 删除结果后再翻页，页码会收敛到相邻结果；最后一张删除后显示空状态。
- **脚本输出**：用 `--out <文件或目录>` 指定。给目录或无后缀路径时自动生成 `danqing-<时间戳>-<短ID>.<实际扩展名>`；默认目录为 `$DANQING_OUT_DIR`，未设置时使用当前目录下的 `danqing-output/`。目标文件已存在时默认拒绝覆盖，需显式加 `--force`。
- 不要把本机绝对路径写进共享文档或提交到仓库；脚本用参数/环境变量，文档用相对路径与 `~` 占位。

## 6. 典型提示词写法

推荐结构：**主体 + 关键特征 + 动作/表情 + 场景 + 构图/视角 + 光线/色调 + 风格/媒介 + 画幅（只写一次）**。先保证主体与构图清楚，再加风格词；文字要入画时用引号给出确切内容并控制字数。

文本生图示例：

- 1:1 水墨插画：
  `水墨国风插画，一只绿毛小狐狸坐在青石案前研墨，身后是半开的木窗与远山云雾；中景平视，留白充足，柔和晨光，朱砂红与墨青为主色，纸纹细腻，干净构图，1:1`
- 3:4 角色立绘：
  `角色立绘，绿发狐耳少女，身穿青白色国风长衫，正面全身站姿，双手捧着一卷竹简；浅米色宣纸纹理背景，少量竹叶点缀，柔和均匀光，干净线稿加淡彩，3:4`
- 16:9 视频封面：
  `视频封面，16:9；左侧是站在窗边的绿发狐耳少女，右侧保留大块留白给标题；左上角放置粗体标题文字「今晚不熬夜」，字要大而清晰，不要其他小字；冷暖对比光，电影感`
- 9:16 竖屏封面：
  `竖屏短视频封面，9:16；主体居中偏下，顶部留出标题区，背景是夜色下的青石小巷，暖黄灯笼光，画面干净，不要文字`
- 4:3 场景：
  `4:3 横向场景插画，雨后的山间茶铺，木桌上摆着两只青瓷茶杯，远处有云雾和松树，低饱和青绿色调，柔和漫射光，手绘水彩质感`

参考图编辑示例：

- 单图局部修改：
  `以参考图中的角色为主体，只把围巾颜色从红色改为深蓝色；保持脸部、发型、姿势、服装剪裁、背景、光线和构图完全不变，不要添加文字或新元素，3:4`
- 多参考图（最多 3 张）：
  `参考图 1 是角色外观，参考图 2 是服装款式，参考图 3 是场景。让参考图 1 的角色穿上参考图 2 的服装，站在参考图 3 的场景里；保持角色脸部与发色一致，16:9`
- 风格迁移：
  `把参考图 1 的构图和人物动作保留，将画面风格改为参考图 2 的水彩绘本风格，保持主体位置不变，9:16`

不推荐的写法：

- 只堆「超高清、8K、杰作、大师级」等空泛词，不写主体和构图。
- 在提示词里写多组比例/尺寸（如「做成 16:9 和 3:4」），或写列表外尺寸（如 `2048x2048`、`1536x1024`）。
- 要求 Nano Banana 输出透明背景、批量多张或调质量档（它不接收这些参数）。
- 要求模型在画面里排大量小字；文字多时先出图，再用排版工具加字。
- 把 API key、cookie、私人信息写进提示词。

更多完整示例见 [examples/prompts.md](examples/prompts.md)。

## 7. 耗时、额度与并发

- Nano Banana 约 **30 秒/张**，一次一张；OpenAI 中转视模型和队列，可能几十秒到数分钟（CLI 超时 600 秒）。
- Nano Banana 消耗 Antigravity 账户额度；遇到 **429** / `RESOURCE_EXHAUSTED` / `quota` / `usage limit` 提示「Nano Banana 额度或频率受限，请稍后重试。」，不要连续重试。额度恢复时间以账户为准（历史观测约数小时）。
- 中转 **503** `No available compatible accounts`：提示「图像接口暂时不可用（中转暂无可用账号），请检查配置或稍后重试。」。丹青面板的「自动」模型在 Nano Banana 可用时会自动改用 Nano Banana 并提示；手动固定型号不切换。脚本的 `--provider auto` 默认先走 Antigravity，仅在 Antigravity 失败且已配置中转时才尝试 OpenAI 中转；若中转也失败，会同时报告两条路线的错误。
- 面板同一时间只运行一个任务；已有任务运行时再提交会失败，等待完成即可。脚本不经过面板队列，可独立运行，但请避免同时发起大量生图请求。
- Antigravity 提示词上限约 15000 字符（面板与脚本都会检查）；脚本拼装后的总提示词上限 16000 字符；面板总提示词上限 32000 字符。

## 8. 失败排查（摘要）

| 现象/提示 | 原因与处理 |
| --- | --- |
| 未找到或无法使用本机 Antigravity CLI | `agy` 不在 `PATH` 或不可执行；设置 `DANQING_AGY_BIN`/`AGY_BIN`，或改用 `--provider openai`。 |
| Antigravity 尚未登录 | `~/.gemini/antigravity-cli` 未登录或 `agy models` 为空；先在 Orca 的 Antigravity 账户登录，再重试。 |
| Nano Banana 额度或频率受限（429） | Antigravity 额度/频率受限；等待重置，勿连环重试；或改用 OpenAI 中转。 |
| Nano Banana 生成超时 | 排队/网络慢；稍后重试，或增大脚本 `--timeout` 与 `--print-timeout`（后者要小于前者）。 |
| Nano Banana 没有生成图片 / 拒绝 | 提示词可能触发安全拒绝、参考图不可用或输出异常；调整提示词、减少参考图或换图后重试。 |
| 图像接口暂时不可用（中转暂无可用账号） | 中转 503；稍后重试；面板自动模式会回退 Nano Banana（可用时），手动固定型号不切换。 |
| 接口认证失败（401）/ 接口拒绝了请求（403） | 检查本机环境变量、登录与账号权限；不要打印或提交密钥。 |
| 接口未接受本次请求或所选参数（400/422）/ 未找到资源（404） | 模型不在实时目录、尺寸不在六档、参考图格式/数量不合规；刷新目录并修正参数。 |
| 接口限流或额度不足（OpenAI 429） | 不自动换型；稍后重试。 |
| 所有候选模型均被上游拒绝 | 目录里的中转型号都被明确拒绝；刷新模型列表或改用 Nano Banana。 |
| 提示词中的比例/尺寸不受支持，或含多组尺寸 | 只保留一组，且只用六档：自动、1:1、3:4、4:3、16:9、9:16。 |
| 参考图无法解码 / 过大 | 改用单帧 PNG、JPEG、WebP，缩小到 ≤ 8 MiB/张、≤ 16 MiB 总、≤ 1600 万像素；Nano Banana 最多 3 张。 |
| 实际尺寸与请求不同 | 上游决定实际分辨率；比例偏差 >3% 才警告；可裁切或重试，不要把请求像素当保证。 |
| 未能连接绘图后台 / 请求内容过大 / 操作过于频繁 | 面板连接或分块限制；缩小参考图、缩短提示词、重开面板后重试，避免并发提交。 |
| 上次任务已中断 | 任务超过 18 分钟无状态更新会被判为中断；重新生成。 |
| 未找到已安装的 imagegen CLI | 设置 `DANQING_IMAGEGEN_CLI` 或 `CODEX_HOME`，或改用 Antigravity。 |
| `size must be one of ...`（CLI 本地错误） | 旧 CLI 白名单拦截了 2.5/2.6 的新尺寸；使用 `scripts/cli_run.py` 包装或脚本 OpenAI 路由。 |

完整排查与安全注意事项见 [pitfalls.md](pitfalls.md)。

## 9. 脚本参考

`scripts/danqing_image.py`（Windows 若没有 `python` 命令，把 `python` 换成 `py -3` 或解释器完整路径）：

```bash
# 文本生图（默认 --provider auto：先 Antigravity，失败才回退 OpenAI 中转）
python scripts/danqing_image.py --prompt "水墨国风，绿毛小狐狸在窗前读书，1:1" --size 1:1 --out ./out

# 参考图编辑（最多 3 张）
python scripts/danqing_image.py --prompt "只把衣服颜色改成青色，其他保持不变" \
  --ref ./refs/character.png --size 3:4 --out ./out/edit.png

# 强制走 Antigravity / 强制走 OpenAI 中转
python scripts/danqing_image.py --provider antigravity --prompt "..." --size 9:16 --out ./out
python scripts/danqing_image.py --provider openai --model gpt-image-2.6-sunburst --prompt "..." --size 16:9 --out ./out

# 只看计划、不真正出图
python scripts/danqing_image.py --dry-run --prompt "..." --size 4:3
```

常用参数与环境变量：

| 名称 | 说明 |
| --- | --- |
| `--provider auto\|antigravity\|openai` | 路由；默认 `auto`（Antigravity 优先，失败时若配置了中转则回退）。也可用 `DANQING_PROVIDER`。 |
| `--model` | OpenAI 中转型号；`auto`（默认）按实时目录优先级选择；`google-nano-banana` 仅用于 Antigravity。 |
| `--size` | `auto`、`1:1`、`3:4`、`4:3`、`16:9`、`9:16`；也接受等价的 `1024x1024`、`960x1280`、`1280x960`、`1536x864`、`864x1536`。 |
| `--ref PATH` | 参考图，可重复；Nano Banana 路由最多 3 张，OpenAI 路由最多 16 张。 |
| `--out PATH` | 输出文件或目录；默认 `$DANQING_OUT_DIR` 或 `./danqing-output`。 |
| `--force` | 允许覆盖已存在的输出文件（默认拒绝）。 |
| `--dry-run` | 只打印将使用的路由、提示词/命令与参数，不发起生成。 |
| `--json` | 输出机器可读结果（成功含路径、宽高、字节数、耗时、路由；失败含错误代码与消息）。 |
| `DANQING_AGY_BIN` / `AGY_BIN` | 指定 `agy` 可执行文件路径。 |
| `DANQING_IMAGEGEN_CLI` / `CODEX_HOME` | 指定 imagegen CLI 脚本或 Codex 主目录。 |
| `OPENAI_BASE_URL` / `OPENAI_API_KEY` | OpenAI 兼容中转配置；仅在环境中读取，脚本不会打印。 |
| `DANQING_OUT_DIR` | 默认输出目录。 |

脚本退出码：`0` 成功；`1` 生成失败或上游错误；`2` 参数/输入校验错误。`scripts/cli_run.py` 是 OpenAI 路由使用的尺寸校验包装器。

## 10. 安全与隐私

- 本 Skill 目录只包含通用的 Skill 文档、脚本与离线测试，不包含 API key、cookie、token、私人邮箱/电话/凭据、个人记忆或本机账号信息；丹青插件源码位于仓库根目录。
- 脚本只从环境变量读取 `OPENAI_API_KEY` / `OPENAI_BASE_URL`；不会把密钥写入输出、日志或提示词，也不会发起与出图无关的遥测。
- 不要把密钥、Cookie、私人信息或内部路径写进提示词、示例或仓库；提交前检查 `git diff`。
- 参考图只提交给本机已配置的生图能力；公开分享前自行确认图片版权、肖像权与隐私信息；生成图内容本身可能包含敏感信息。
- 遵守 Antigravity、OpenAI 兼容中转及所在平台的使用条款与内容安全策略，不尝试绕过安全拒绝或额度限制。
