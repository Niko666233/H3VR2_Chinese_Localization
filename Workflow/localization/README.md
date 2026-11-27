# H3VR2 (Footlong) 简体中文本地化工具包与词库

本目录包含 **Hot Dogs, Horseshoes & Hand Grenades 2** (`com.rustltd.h3vr2`, 版本 `v200502+20261029D`, Unity `6000.3.3f1` IL2CPP) 的完整语言提取结果、简体中文汉化词库、动态 SDF 中文字体注入工具及 APK / `.hdog` 一键重打包与 Quest 安装脚本。

---

## 一、目录结构

- `extracted/` — 从原版 APK 与 `.hdog` 提取的原始英法对照词库（JSON + Excel 兼容 UTF-8 BOM CSV）：
  - `i2_languages_core.csv` / `.json`：**792 条** `I2Languages` 核心词条（含香肠百科 `WienRpedia`、枪械教学、基地升级、挑战、UI 文本）。
  - `uabp_content_strings.csv` / `.json`：**1,646 条** `UABP` 数据资产词条（武器、弹药、口径、配件、生成器目录、工单任务、烤肠兵与肉类 NPC 名称等）。
  - `uabr_ui_strings.csv` / `.json`：**3,861 处** 分布在 72 个场景/预制体 `UABR` 包中的硬编码 `TextMeshPro` UI 文本。
- `zh-CN/` — 完整简体中文翻译词库（支持直接用 Excel / WPS / 文本编辑器修改 `.csv` 或 `.json`）。
- `extract_all.py` — 从原版 APK 与 `com.rustltd.h3vr2/*.hdog` 重新提取全部三层语言文本。
- `apply_translation.py` — 一键读取 `zh-CN/` 翻译（若 `.csv` 比 `.json` 更新会自动优先采用 `.csv`），生成动态 SDF 中文字体，重打包并签名输出：
  - 根目录 `Hot Dogs, Horseshoes Hand Grenades 2_zh-CN.apk`（4 字节 `zipalign` 对齐 + APK Signature Scheme v1 + v2 + v3 + 4096B Verity 对齐）
  - 根目录 `com.rustltd.h3vr2_zh-CN/footlong.base.hdog` 与 `footlong.preorder_meta.hdog`
- `verify_build.py` — 对生成的汉化版 APK 与 `.hdog` 执行端到端密码学签名校验、`aapt` 清单校验、字库覆盖率校验及 Unity 序列化结构完整性校验。
- `install_to_quest.bat` — 使用内置 `adb` 一键将汉化版 APK 与 `.hdog` 资源推送安装至 Meta Quest 头显。

---

## 二、二次修改词条并重新打包

1. 用 Excel、WPS 或 VS Code 打开 `localization/zh-CN/` 下的任意 `.csv`（或 `.json`）文件修改中文译文：
   - 请保留富文本与百科标签格式，例如 `<d:sosig>烤肠兵</d>`、`<p:chipr>ChipR</p>`、`<b>...</b>`、`<color=...>...</color>`、`{[Count]}`、`[i2p_One]`。
2. 在仓库根目录运行构建脚本：
   ```powershell
   python localization\apply_translation.py
   ```
3. （可选）运行完整性验证：
   ```powershell
   python localization\verify_build.py
   ```

---

## 三、安装到 Meta Quest 头显

### 方法 A：一键脚本安装（推荐）
将 Quest 头显通过 USB 连接电脑并允许 USB 调试，双击运行：
```bat
localization\install_to_quest.bat
```

### 方法 B：手动 ADB 或文件管理器安装
1. 若头显内已安装不同签名的原版游戏，先卸载原版（注意按需备份存档），然后安装根目录下的：
   `Hot Dogs, Horseshoes Hand Grenades 2_zh-CN.apk`
2. 将 `com.rustltd.h3vr2_zh-CN/` 内的两个 `.hdog` 文件复制到头显的：
   `/sdcard/Android/obb/com.rustltd.h3vr2/footlong.base.hdog`
   `/sdcard/Android/obb/com.rustltd.h3vr2/footlong.preorder_meta.hdog`
