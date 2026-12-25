# 更新日志

## 0.10.0 — 开源首版（2026-12-26）

### 开源整理

- 从本机已安装的 `local.image-studio 0.10.0` 源码（`orca-plugin.json` 与 `src/`）整理出可公开的开源发布版。
- 移除源码中的本机绝对路径与个人引用：
  - 输出目录从固定本机路径改为 `STUDIO_OUTPUT_DIR` 环境变量，默认 `~/Pictures/ImageStudio`；
  - Python 路径改为 `STUDIO_PYTHON` / 自动探测（Windows 常见安装位置与 PATH），不再写死本机路径；
  - `imagegen` CLI 路径支持 `STUDIO_IMAGEGEN_CLI`；
  - Nano Banana 的 Antigravity CLI 与状态目录支持 `STUDIO_AGY_BIN`、`STUDIO_AGY_HOME`；
  - 清理了注释中的个人称呼与历史机器验证描述，内部日志前缀/临时目录前缀改为中性的 `image-studio`。
- 新增开源仓库文件：中文为主/英文摘要的 `README.md`、`LICENSE`（MIT）、`CHANGELOG.md`、`docs/`、`examples/`、`tools/apply-name.ps1`、`tools/check-release.ps1`、`requirements.txt`、`.gitignore`、`.gitattributes`，以及基础选项单元测试 `src/options.test.mjs`。
- 对外名称确定为中文「丹青」、英文「Orca Danqing」，GitHub 公开仓库 `suyn231-sudo/orca-danqing`（MIT，版权主体 Suyn（苏烟））；候选名称与命名过程见 `docs/NAMING.md`。

### 合并 Agent Skill（2026-12-26）

- 将原独立仓库 `suyn231-sudo/orca-danqing-skill` 的 Skill 内容合并到 `skill/` 子目录（`SKILL.md`、`pitfalls.md`、`README.md`、`examples/`、`scripts/`、`tests/`），保留兼容 Skill 名 `orca-danqing-skill`、脚本名 `scripts/danqing_image.py` / `scripts/cli_run.py`、环境变量 `DANQING_*` 与输出前缀 `danqing-`。
- 仓库统一为 `suyn231-sudo/orca-danqing`；合并验证后删除重复仓库 `orca-danqing-skill`，并把 profile README 中的两条 Danqing 链接合并为一条。
- 根 README 增加「Agent Skill」章节；根 `.gitignore` 合并 Skill 的输出/缓存忽略规则；Skill 文档中的插件自动保存位置更新为 `STUDIO_OUTPUT_DIR`（默认 `~/Pictures/ImageStudio`），不再写死本机工作区目录。

### 功能（与本地已安装 0.10.0 一致）

- 固定 6 项尺寸：`自动`、`1:1`（1024×1024）、`3:4`（960×1280）、`4:3`（1280×960）、`16:9`（1536×864）、`9:16`（864×1536）；所有模型共用同一列表与顺序。
- 提示词中的单一尺寸/比例可覆盖下拉选择；旧尺寸（3:2、2:3、1536×1024、1024×1536、2048×2048、3840×2160）明确拒绝。
- 参考图最多 16 张（单张 8 MiB、合计 16 MiB、单帧 PNG/JPEG/WebP、≤1600 万像素）；Nano Banana 最多 3 张、提示词上限 15000 字符。
- 历史翻页（最多 500 条、记忆位置）、在当前窗口预览、复制图片（Windows）、另存为、带二次确认的删除。
- 中英文界面自动切换；无本地端口、无遥测；任务缓存 7 天清理（最近任务除外）。

### 未纳入与限制

- 未纳入原目录的 `.orca/types` 生成类型与 `tsconfig.json`（无 TypeScript 源码）。
- 未纳入本机验收截图与测试脚本（可能包含本机路径、个人数据或真实接口调用）。
- 已创建 GitHub 公开仓库 `suyn231-sudo/orca-danqing` 并推送 `main`；未修改 `suyn231-sudo/suyn231-sudo` 的 profile README；当前已安装插件与用户生成结果未改动。
