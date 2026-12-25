# 发布清单与发布记录

> **本次发布已完成（2026-12-26）。** 名称审核通过：中文「丹青」，英文「Orca Danqing」；GitHub 公开仓库 `suyn231-sudo/orca-danqing`；许可证 MIT，版权主体 Suyn（苏烟）。本次发布未修改 `suyn231-sudo/suyn231-sudo` 的 profile README，也未改动当前已安装插件与用户生成结果。

## 本次发布记录

- 名称：中文「丹青」 / 英文「Orca Danqing」
- 仓库：<https://github.com/suyn231-sudo/orca-danqing>（public）
- 分支：`main`
- 许可证：MIT；`LICENSE` 版权主体 `Suyn (苏烟)`
- 发布前检查：
  - `tools/check-release.ps1`：25 个文本文件，0 处敏感信息、绝对路径、个人标识或禁止文件；
  - `node --check`（`worker.mjs`、`options.mjs`、`panel.js`、`i18n.js`）通过，Python 源码编译通过；
  - `orca plugin validate . --json`：`valid: true`，`errors: []`；插件名「丹青」，版本 `0.10.0`；
  - `orca plugin test . --json`：7 项测试全部通过（`src/options.test.mjs`）。
- 未改动：`suyn231-sudo/suyn231-sudo` profile README、当前已安装的 `local.image-studio 0.10.0`、用户 `生成结果` 数据。
- 提交哈希：见本仓库 `git log` 与发布时的交付报告。

## Skill 合并记录（2026-12-26）

- 将原独立仓库 `suyn231-sudo/orca-danqing-skill` 的 Skill 内容合并到 `skill/` 子目录；保留兼容 Skill 名 `orca-danqing-skill`、脚本名 `scripts/danqing_image.py` / `scripts/cli_run.py`、环境变量 `DANQING_*` 与输出前缀 `danqing-`。
- 检查：`tools/check-release.ps1` 扫描 32 个文本文件，0 处问题；Skill 离线单元测试 22 项全部通过；`orca plugin validate . --json` 通过（名称「丹青」，版本 `0.10.0`）；`orca plugin test . --json` 7 项全部通过。
- 本次合并验证后删除重复仓库 `suyn231-sudo/orca-danqing-skill`，并把 profile README 中两条 Danqing 链接合并为一条：[Orca Danqing · 丹青插件与生图 Skill](https://github.com/suyn231-sudo/orca-danqing)。
- 提交哈希：见本仓库 `git log` 与当次交付报告。

## 后续发布流程（供新版本复核）

### 0. 发布前确认

- [ ] 显示名与英文名（用于 `orca-plugin.json`、面板标题、`src/i18n.js`、README、LICENSE）
- [ ] GitHub 仓库名与 owner
- [ ] 许可证（默认 MIT；可选 Apache-2.0 或 GPL-3.0，由维护者决定）
- [ ] 是否公开仓库、是否添加描述/topics/截图
- [ ] 是否明确授权修改 profile README（**需单独授权；本次未改**）

### 1. 更新名称与信息

- 修改 `orca-plugin.json` 的 `name` 与面板 `title`、`src/panel.html` 的 `<title>`、`src/i18n.js` 的英文映射；
- 同步 README、docs、CHANGELOG、LICENSE 中的名称与链接；
- 更新 `docs/NAMING.md` 的审核结论记录与日期；
- 如新增截图，只使用新生成的演示数据放入 `screenshots/`，不要复制本机用户历史或真实生成结果。

### 2. 本地检查

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File tools/check-release.ps1
node --check src/worker.mjs
node --check src/options.mjs
node --check src/panel.js
node --check src/i18n.js
py -B -c "import pathlib; [compile(p.read_text('utf-8'), str(p), 'exec') for p in pathlib.Path('src').glob('*.py')]"
orca plugin validate . --json
orca plugin inspect . --json
orca plugin test . --json
```

- `check-release.ps1` 退出码必须为 0；若发现绝对路径、用户名/主目录、邮箱、手机号或密钥形态字符串，逐一确认并清理。
- `tools/` 内的正则表达式与占位符说明不参与敏感扫描；不要为了“通过扫描”而删掉检查逻辑。
- 提交前用 `git status` / `git diff --cached` 确认没有带入输出图片、缓存、`.env`、日志或本机路径。

### 3. 本地提交

```powershell
git init -b main
git add -A
git status
git commit -m "Release 0.10.0"
```

### 4. 创建仓库并推送（需明确授权）

- 确认仓库名可用后，在授权账号下创建公开仓库（本次为 `suyn231-sudo/orca-danqing`）：
  ```sh
  gh repo create suyn231-sudo/orca-danqing --public --source . --remote origin --push
  ```
- 不要同时修改或推送 `suyn231-sudo/suyn231-sudo` 的 profile README。
- 按需在仓库设置中补充描述、topics 与 License 标识。

### 5. 发布后验证

```sh
git clone https://github.com/suyn231-sudo/orca-danqing.git fresh-clone
orca plugin validate ./fresh-clone --json
```

- 确认 README、源码与 LICENSE 可在未登录浏览器访问；
- 确认 profile README、已安装插件与用户生成结果保持原样。

### 6. 禁止事项

- 名称未批准前创建 GitHub 仓库、推送、发布 Release 或修改 profile README。
- 把用户真实生成结果、`生成结果` 目录、任务缓存、`panel-prefs.json`、Antigravity 会话/凭据、API Key、Cookie、本机绝对路径或个人账号信息提交到仓库。
- 未经明确要求修改当前已安装的 `local.image-studio 0.10.0` 或重启 Orca。
- 为“方便”在仓库里写入个人邮箱/电话作为联系方式。
