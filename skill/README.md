# 丹青 · Orca Danqing 生图 Skill

本目录是 [Orca Danqing（丹青）](https://github.com/suyn231-sudo/orca-danqing) 的 `skill/` 子目录，提供可复用的 Agent Skill（兼容名 `orca-danqing-skill`）：把丹青的本机生图与参考图编辑能力交给能执行命令的 AI 或用户。丹青的 Orca 插件源码位于仓库根目录，本目录只保留 Skill 文档、脚本与离线测试；原独立仓库 `orca-danqing-skill` 已合并到这里。

> 兼容性：Skill 名 `orca-danqing-skill`、脚本路径 `scripts/danqing_image.py` 与 `scripts/cli_run.py`、环境变量 `DANQING_*`、输出前缀 `danqing-` 均保留，已有调用不需要改。

**首选路线**：本机 Antigravity CLI 的 `image-generator` 子代理（Nano Banana）；**备用路线**：OpenAI 兼容 `gpt-image` 中转 + 自动回退；也可在 Orca 右侧栏直接使用「丹青」面板。

## 导航

- [SKILL.md](SKILL.md)：完整操作规范（路线、六档尺寸、参考图、输出、提示词、排错、脚本参数）
- [pitfalls.md](pitfalls.md)：失败排查与常见坑
- [examples/prompts.md](examples/prompts.md)：典型提示词与改图示例
- [scripts/danqing_image.py](scripts/danqing_image.py)：可复用生图脚本
- [scripts/cli_run.py](scripts/cli_run.py)：OpenAI imagegen CLI 尺寸校验包装器
- [tests/test_danqing_image.py](tests/test_danqing_image.py)：离线单元测试

## 目录结构

```text
orca-danqing/                    # 仓库根目录：Orca 插件（orca-plugin.json、src/、docs/...）
└── skill/
    ├── SKILL.md
    ├── README.md
    ├── pitfalls.md
    ├── examples/
    │   └── prompts.md
    ├── scripts/
    │   ├── danqing_image.py
    │   └── cli_run.py
    └── tests/
        └── test_danqing_image.py
```

## 安装与使用位置

下文命令默认当前目录为 `skill/`；若在仓库根目录执行，请把 `scripts/` 前缀改为 `skill/scripts/`（离线测试请先 `cd skill`）。安装为项目级或全局 Skill 后，直接在本 Skill 目录内执行 `python scripts/...` 即可。

项目级（复制或链接 `skill/` 到 `.agents/skills/orca-danqing-skill`）：

```bash
git clone https://github.com/suyn231-sudo/orca-danqing.git
cp -r orca-danqing/skill .agents/skills/orca-danqing-skill
```

全局（Codex 等）：

```bash
git clone https://github.com/suyn231-sudo/orca-danqing.git
cp -r orca-danqing/skill ~/.codex/skills/orca-danqing-skill
```

Windows 可用资源管理器或 PowerShell 复制；也可以把本目录内容直接交给 AI 执行者，按 `SKILL.md` 调用本机 `agy` 或 `imagegen` CLI。

## 快速开始

环境要求：

- Python 3.9+（脚本只用标准库；`cli_run.py` 依赖本机 imagegen CLI 环境）；Windows 没有 `python` 命令时改用 `py -3` 或解释器路径。
- 路线 A：本机已安装并登录 Antigravity CLI（`agy --version`、`agy models` 正常；`agy` 在 PATH 或 `~/.gemini/bin/agy(.exe)`）。
- 路线 B（可选）：已设置 `OPENAI_BASE_URL`、`OPENAI_API_KEY`，并安装 imagegen CLI（默认 `~/.codex/skills/.system/imagegen/scripts/image_gen.py`，可用 `CODEX_HOME` / `DANQING_IMAGEGEN_CLI` 指定）。

```bash
# 文本生图（默认先 Antigravity，失败且已配置中转时回退 OpenAI）
python scripts/danqing_image.py --prompt "水墨国风插画，一只绿毛小狐狸坐在青石案前研墨，留白充足，柔和晨光，1:1" --size 1:1 --out ./out

# 参考图编辑（Nano Banana 最多 3 张）
python scripts/danqing_image.py --prompt "只把围巾颜色改为深蓝色，其他保持不变，3:4" --ref ./refs/character.png --size 3:4 --out ./out/edit.png

# 使用 OpenAI gpt-image 中转
python scripts/danqing_image.py --provider openai --model gpt-image-2.6-sunburst --prompt "雨后的山间茶铺，手绘水彩，16:9" --size 16:9 --out ./out/teahouse.png
```

默认 `--provider auto`；`--out` 决定输出位置，默认 `$DANQING_OUT_DIR` 或 `./danqing-output/`。密钥只从环境变量读取，不要写进提示词或仓库。

## 六档尺寸

自动、1:1（1024×1024）、3:4（960×1280）、4:3（1280×960）、16:9（1536×864）、9:16（864×1536）；所有模型共用同一顺序，提示词中只写一组比例或尺寸。

## 测试

离线测试不访问网络、不调用真实生图、不消耗额度。在本目录（`skill/`）运行：

```bash
cd skill
python -m unittest discover -s tests -v
# Windows 没有 python 命令时改用：
py -3 -m unittest discover -s tests -v
```

## 面板自动保存位置

插件默认保存到 `STUDIO_OUTPUT_DIR`，未设置时为 `~/Pictures/ImageStudio`，文件名 `绘图-<任务UUID>-<序号>.png`；可在面板中「另存为」或「删除」，并用历史翻页查看。任务缓存位于 `%LOCALAPPDATA%\OrcaImageStudio\jobs-v2`，7 天清理（最近任务除外）。

## 隐私与安全

- 本目录只包含通用 Skill 文档、脚本与测试，不包含 API key、cookie、token、私人邮箱/电话/凭据、个人记忆或本机绝对路径。
- 脚本只从环境变量读取 `OPENAI_API_KEY` / `OPENAI_BASE_URL`，不打印密钥、不发遥测；`--json` 输出不含凭据。
- 参考图与生成图只在本机处理；公开分享前请自行确认版权、肖像权与隐私信息，并遵守相关服务条款。

## License

[MIT](../LICENSE)（与仓库根目录一致）
