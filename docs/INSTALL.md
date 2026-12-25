# 安装与排错

> 本次开源发布未执行任何安装，也未重启 Orca，未改动当前已安装的 `local.image-studio 0.10.0`。若在本机已有安装的基础上安装本仓库版本，请先备份再操作。

## 1. 准备依赖

1. 确认 Orca 版本满足 `>= 1.4.291`。
2. 准备 Python 3.10+ 并安装 Pillow：

   - **Windows**：

     ```sh
     py -m pip install -r requirements.txt
     ```

   - **macOS**（推荐 Homebrew Python 3.12+，系统默认 `/usr/bin/python3` 与 Homebrew Python 均不预装 Pillow）：

     ```sh
     # 建议使用独立虚拟环境，并通过 STUDIO_PYTHON 指向虚拟环境中的 python3
     /opt/homebrew/bin/python3.12 -m venv ~/.venvs/orca-danqing
     ~/.venvs/orca-danqing/bin/pip install -r requirements.txt
     # 或直接安装到你使用的 Python 3 环境：
     pip3 install -r requirements.txt
     ```

   如果 `python` 不在 PATH 中，或希望固定虚拟环境解释器，设置 `STUDIO_PYTHON` 指向对应的 `python.exe`（Windows）或 `python3`（macOS / Linux）。插件在多候选 Python 共存时会优先选用已安装 Pillow 的解释器。
3. 按需配置生图路线：
   - gpt-image：设置 `OPENAI_BASE_URL`、`OPENAI_API_KEY`，并安装兼容的 `imagegen` CLI（或用 `STUDIO_IMAGEGEN_CLI` 指定路径）；
   - Nano Banana：在 Orca 中登录 Antigravity，确认 `agy --version` 与 `agy models` 可用（macOS GUI 启动的 Orca 会自动探测 `/opt/homebrew/bin/agy` 与 `/usr/local/bin/agy`）。
4. 可选：设置 `STUDIO_OUTPUT_DIR` 指定原图保存目录（默认 `~/Pictures/ImageStudio`）。
5. 平台说明：已在 macOS 27.0 (arm64) / Orca 1.4.320 完成离线校验、语法与单元测试实测（未在 Mac 上发起真实生图消耗额度）。Windows 复制图片使用 PowerShell，macOS 使用 `/usr/bin/osascript`，Linux 请使用「另存为」。

## 2. 校验插件

在仓库根目录（包含 `orca-plugin.json` 的目录）执行：

```sh
orca plugin validate . --json
orca plugin inspect . --json
```

- `validate` 只校验清单与目录结构，不会安装或启动插件。
- `inspect` 显示插件贡献、所需权限与内容哈希，便于在安装前确认。

## 3. 安装到本机 Orca

```sh
orca plugin install . --json
```

安装时 Orca 会显示权限与批准指纹；确认内容与 `docs/PRIVACY.md` 描述一致后再批准。安装后插件通常以 `local.image-studio` 标识出现。

如果本机已经安装了同名插件（例如 0.10.0），请先评估是否需要保留现有版本；如需回退，先备份已安装目录与插件数据目录（Windows `%LOCALAPPDATA%\OrcaImageStudio`、macOS `~/Library/Application Support/OrcaImageStudio`、Linux `${XDG_DATA_HOME:-~/.local/share}/OrcaImageStudio`，以及你配置的 `STUDIO_OUTPUT_DIR`），再决定是否升级/替换。

## 4. 打开面板

```sh
orca plugin open local.image-studio --panel image-studio --json
```

也可以从 Orca 右侧栏点击对应图标打开。首次打开后：

1. 在模型菜单中选择「自动」或具体模型；
2. 点击尺寸按钮确认 6 项尺寸（自动 / 1:1 / 3:4 / 4:3 / 16:9 / 9:16）；
3. 输入提示词生成，或添加参考图后生成。

## 5. 卸载与回退

- 卸载前先确认原图已备份（默认在 `~/Pictures/ImageStudio` 或 `STUDIO_OUTPUT_DIR`），因为卸载可能清理插件数据目录。
- 如需回退到旧版本，恢复备份的插件目录并让 Orca 重新加载；谨慎直接删除本机数据目录。

## 6. 常见错误速查

| 提示/现象 | 可能原因 | 处理 |
| --- | --- | --- |
| 「当前接口配置不完整」 | 缺少 `OPENAI_BASE_URL` 或 `OPENAI_API_KEY`，或地址格式不合法 | 设置两个变量；地址需为 `https://` 或本机 `http://localhost`；重启 Orca |
| 「未找到已安装的 imagegen CLI」 | 默认路径没有 `image_gen.py` | 安装兼容 CLI，或设置 `STUDIO_IMAGEGEN_CLI` |
| 「本机 Python 后台未能完成任务」/「缺少 Python 依赖 Pillow」 | Python/Pillow 不可用、脚本异常、磁盘不可写 | 安装 Python+Pillow（`pip3 install -r requirements.txt` 或虚拟环境），设置 `STUDIO_PYTHON`；查看输出目录权限 |
| 「当前平台暂不支持复制图片，请使用另存为。」 | Linux 等平台暂未接入系统图片剪贴板 | 使用「另存为」导出 PNG |
| 「未能连接绘图后台」/超时 | 面板与后台通信失败、任务等待过久 | 重新打开面板；确认插件日志；缩短提示词或减少参考图 |
| 「Antigravity 尚未登录」/「未找到或无法使用本机 Antigravity CLI」 | `agy` 未安装、未登录或状态目录不对 | 在 Orca 登录 Antigravity；检查 `agy --version`、`agy models`；必要时设置 `STUDIO_AGY_BIN`、`STUDIO_AGY_HOME` |
| 「Nano Banana 额度或频率受限」 | 上游 429/额度用尽 | 稍后重试或换用 gpt-image 路线 |
| 「接口认证失败」/「接口拒绝了请求」 | Key 无效或接口无权限 | 检查 `OPENAI_API_KEY`、接口权限与余额 |
| 「接口限流或额度不足」 | 上游 429 | 稍后重试 |
| 「图像接口暂时不可用（中转暂无可用账号）」 | 上游 503 无可用账号 | 稍后重试或更换接口；自动模式会在 Nano Banana 可用时改用 Nano Banana |
| 模型菜单为空 | `/models` 不可达或没有 `gpt-image-*` 模型 | 检查地址、Key、网络；必要时按 `docs/CONFIGURATION.md` 调整内置模型 id |
| 参考图无法上传/解码 | 格式非 PNG/JPEG/WebP、多帧、超 8 MiB/1600 万像素、合计超 16 MiB | 压缩/转换参考图；Nano Banana 最多 3 张 |
| 「参考图未传完，本次没有提交给图像接口」 | 分块上传中断或超限 | 重新选择图片重试 |
| 「结果位置已改变」/「原文件已被更改」 | 输出文件被移动、替换或手动编辑 | 重新生成，或恢复原文件；历史仅引用当前存在的文件 |

## 7. 开发检查（不安装）

```sh
node --check src/worker.mjs
node --check src/platform.mjs
node --check src/options.mjs
node --check src/panel.js
node --check src/i18n.js
orca plugin test . --json
py -B -c "import pathlib; [compile(p.read_text('utf-8'), str(p), 'exec') for p in pathlib.Path('src').glob('*.py')]"
orca plugin validate . --json
```

发布前再运行 `powershell -NoProfile -ExecutionPolicy Bypass -File tools/check-release.ps1` 做敏感信息与绝对路径扫描（PowerShell 7 可用 `pwsh -File` 代替）。
