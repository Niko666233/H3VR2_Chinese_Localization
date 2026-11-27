# H3VR2 简体中文本地化

`Hot Dogs, Horseshoes & Hand Grenades 2`（`com.rustltd.h3vr2`）的简体中文补丁工程。

- **`h3vr2zh/`** — 现行工具包：文本提取 → 翻译库 → 字体注入 → 重打包签名 → 安装/还原，
  玩家与维护者都用它。说明见 [`h3vr2zh/README.md`](h3vr2zh/README.md)。
- **`Workflow/`** — 上一版维护者留下的 SOP 与脚本（仅作参考）。其中的
  `localization/apply_translation.py`、`extract_all.py` **已弃用**：它们把
  `I2Languages` / `TMP Settings` / 字体资产的 PathID 写死了，而当前游戏版本里这些 ID 已经整体位移
  （1664→1667、1676→1679 等），照旧脚本运行会把回退字体写进别的对象。
- **`ApkBackup/`** — 原版 APK 与 `.hdog` 的本地备份（**不要外发**）。
- **`work/`** — `scan` 的产物：`extracted.json` + 可编辑 CSV。
- **`h3vr2zh/out/`** — `build` 的产物：汉化版 APK + `.hdog` + 安装前的原版备份。

## 快速开始

```powershell
cd h3vr2zh
python -m h3vr2zh.cli scan     # 提取（游戏更新后重跑）
python -m h3vr2zh.cli build    # 生成补丁
python -m h3vr2zh.cli verify   # 校验
python -m h3vr2zh.cli install  # 装进 Venture / 头显
python -m h3vr2zh.cli restore  # 还原原版
```

或者双击 `h3vr2zh/启动.bat` 用图形界面。

## 测试范围

目前**只在 Venture 模拟器上验证过**（游戏启动、界面、NPC 对话、WienRpedia、LED 牌等均正常）；
**尚未在 Quest 头显实机测试安装与运行**。头显首次使用前请确认 `restore` 能退回原版。
细节与已知问题见 [`h3vr2zh/README.md`](h3vr2zh/README.md) 第六节。
