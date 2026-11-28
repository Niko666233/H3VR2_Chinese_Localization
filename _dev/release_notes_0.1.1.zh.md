H3VR2 简体中文补丁的修复更新。安装流程和 0.1.0 一样：解压到任意目录，运行 `启动.bat`，点「② 生成补丁」→「③ 安装」。

> **测试范围：** 以下内容仅在 **Venture 模拟器** 上验证过，**尚未在 Quest 头显上安装运行**。

## 修复内容

- **死亡结算界面**
  - 地图 / 关卡名显示为中文（`上层区域`、`高跷` ……）——资产里的 `displayName` 字段做了就地替换。
  - 击杀者行改为 `击杀者：香肠安保警卫 T2（使用AK-74）`，不再是 `… T2 armed with AK-74`
    （C# 字面量 `" armed with {0}"` 在 `global-metadata` 里做了等字节替换）。
  - `Time:` → `时间：`，得分行与环境伤害名（`安保激光`、`肉锯` ……）已汉化。
- **RecyclR / 物品标签**
  - 弹匣后缀 `（+30 发）`，弹匣名也翻了：`Škorpion 20 发 .32ACP 弹匣`、
    `STANAG 聚合物弹匣 10发`、`STANAG 30发可视窗聚合物并联弹匣` ……
  - `Object 1` → `对象 1`；标签里的物品名同样会翻。
- **VendOS 面板** —— 售货机警报正文、ChipR / RecyclR / UpgradR 文案、重量行（`36.1kg | 重`）。

## 实现要点

- 静态层：`displayName` / `_displayName` / `ItemSpawnerDef._itemName` 采用等字节就地替换；
  每个候选改动都会把整个对象按字段重读校验一遍，只要偏移或相邻值有变动就丢弃这次改动。
- 运行时层：钩住 `TMP_Text.set_text` / `SetText` / `SetTextInternal` / `SetCharArray` 两个重载、
  `UI.Text`、旧版 `TextMesh`，并加了渲染前兜底（`OnPreRenderCanvas` / `OnPreRenderObject`）。
  富文本串按段翻译、标签保留；全大写横幅有全小写兜底。
- 仓库自带预编译 `libh3vr2zh.so`（`scotland2-zh/prebuilt/`），**生成补丁不需要 Android NDK**。
  译文与规则外置在 `scotland2-zh/translations/zh-CN.json`，改文案不用重编 `.so`。

## 已知遗留

- 拔掉 Vendo 芯片后出现的滚动警报条仍是英文：这段文字在游戏文件里完全不存在（APK 与两个 `.hdog`
  都查过），应是烘焙进贴图的。
- 少数弹匣名英文比中文短、又必须保持字段位置，放不下时会保留原文。

## 回滚

```
cd h3vr2zh
python -m h3vr2zh.cli restore
```
