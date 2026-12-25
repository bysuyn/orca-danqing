# 名称审核记录与改名说明

## 审核结论（已生效）

- **状态**：已审核通过并发布（2026-12-26）
- **中文名**：丹青
- **英文名**：Orca Danqing
- **GitHub 仓库**：`suyn231-sudo/orca-danqing`（公开）
- **许可证**：MIT（版权主体见 `LICENSE`）
- **显示名统一范围**：`orca-plugin.json` 的 `name` 与面板 `title`、`src/panel.html` 的 `<title>`、`src/i18n.js` 的英文映射（丹青 → Orca Danqing）、`README.md`、`LICENSE`、`CHANGELOG.md` 与 `docs/`。
- 发布过程未修改 `suyn231-sudo/suyn231-sudo` 的 profile README；未改动当前已安装插件与用户生成结果。

## 历史候选名称

以下候选均保留作记录，最终选用 **丹青**：

| 编号 | 名称 | 拼音 | 气质与理由 | 备注 |
| --- | --- | --- | --- | --- |
| A | 丹青 | Dānqīng | 中国传统绘画的代称，简短、有文化辨识度；也是此前的工作代号 | **已选用**；英文名 Orca Danqing，仓库名 `orca-danqing` |
| B | 绘境 | Huìjìng | 「绘」点明生成与编辑，「境」强调画面意境；两字好记 | 未选用 |
| C | 妙笔 | Miàobǐ | 取自「妙笔生花」，强调提示词创作与参考图编辑 | 未选用 |

备选（未选用）：

| 名称 | 拼音 | 气质与理由 |
| --- | --- | --- |
| 映绘 | Yìnghuì | 「映」呼应参考图/图生图，「绘」点明绘制；偏简洁现代 |
| 设色 | Shèsè | 国画术语「设色」，专业、克制；辨识度稍偏小众 |

## 改名工具说明（本次已完成替换）

仓库保留 `tools/apply-name.ps1`，用于当时把占位名统一替换为批准名称（本次已执行，把显示名替换为「丹青」）。脚本行为：

1. 校验名称非空、不含路径分隔符/控制字符，且不是旧占位符；
2. 替换 `orca-plugin.json`、`src/panel.html`、`src/i18n.js`、`README.md`、`LICENSE`、`CHANGELOG.md` 中的旧占位符；
3. 跳过 `docs/`、`tools/` 与二进制文件，保留说明与工具本身可重复使用。

后续如果再次改名，请同步修改：

- `orca-plugin.json` 的 `name` 与面板 `title`；
- `src/panel.html` 的 `<title>`、`src/i18n.js` 的英文映射；
- `README.md`、`docs/`、`CHANGELOG.md`、`LICENSE`；
- GitHub 仓库名与文档中的链接（需单独审核与授权）。

## 审核结论记录

- 最终显示名：中文「丹青」，英文「Orca Danqing」
- 最终 GitHub 仓库名（含 owner）：`suyn231-sudo/orca-danqing`（公开）
- 审核人 / 日期：苏烟 / 2026-12-26
- 许可证与版权主体：MIT；Suyn（苏烟）
- 备注：候选名称记录保留；本次发布未修改 profile README。
