适配 12 月 4 日的游戏更新（Venture 版本 `200578`）。工具逻辑与运行时 `.so`（仍是 0.1.4）没动，只换文本与一处备份判断。安装流程不变：解压 → `启动.bat` → 「② 生成补丁」→「③ 安装」。

## 这次更新游戏把我们之前的词条打散了

新版把弹药名换了写法 —— 弹种提到前面：

| 旧版（已失效） | 新版（已补） | 译文 |
| :--- | :--- | :--- |
| `.22 Hornet M196 FMJ Tracer` | `.22 Hornet M196 Tracer FMJ` | `.22 Hornet M196 全金属被甲曳光弹` |
| `5.56x45mm Mk262 Mod 1 FMJ` | `5.56x45mm Mk262 Mod 1 OTM` | `5.56x45mm Mk262 Mod 1 开尖竞赛弹` |
| `7.62x51mm M62 FMJ Tracer` | `7.62x51mm M62 Tracer FMJ` | `7.62x51mm M62 全金属被甲曳光弹` |

这类共 13 条，全部按新写法补齐（亚音速、开尖竞赛弹、M118LR 等）。

## 新增内容

| 类别 | 原文 | 译文 |
| :--- | :--- | :--- |
| 新系统 | `Augmeatations` / `Augmeatations: Offense` | 肉体强化 / 肉体强化：进攻 |
| 新敌人 | `Greydog Exploding` / `Greydog Mini` / `SoSec Sweeper` | 爆炸灰狗香肠人 / 迷你灰狗香肠人 / 香肠安保清扫者 |
| 新 NPC | `Festive Meat` | 节日肉 |
| 新挑战（6 条） | `Recycle Sosiguns in Facility` 等 | 在设施内回收香肠枪 等 |
| VendO 资源整取 | `All Meat` / `All Metal` / `All Mustard` / `Withdraw Everything` | 全部肉料 / 全部金属 / 全部芥末 / 全部取出 |
| VendO 提示 | `Minimum withdrawable amount is 200 Units!` | 最少只能取出 200 单位！ |
| 杂项 | `(Hold)` / `CalibrateSeatedHeight` / `Noisemaker` | （按住）/ 校准坐姿高度 / 噪音制造器 |
| 刺刀 | `M1917 Bayonet` / `Trapdoor 1884 Bayonet` | M1917 刺刀 / 活门式 1884 刺刀 |
| 射速靶读数 | `[Shot N]` + m/s、g、J、RPM | `[第 N 发]` + 米/秒、克、焦耳、转/分（新规则） |

词表 **2838 条 + 59 条规则**（游戏内运行时词表 2834 条，5 条走 `global-metadata` 等长字面量）。

**有意不译**：6 个纯口径名（`.450 Bushmaster`、`.458 SOCOM`、`.50 Beowulf`、`6.5mm Grendel`、`6.8mm SPC`、`6mm ARC`）和约 40 条资产名 / 内部 ID / 占位符（`skyworxx`、`assign_work_order`、品牌名等）。

## 顺手修掉一个会毁备份的工具 bug

游戏更新后原版 `.hdog` 尺寸会变，而旧逻辑用「同名备份尺寸不同 = 汉化版」判断，于是把**新版原版**当成我们自己的产物**跳过了备份**——之后点「还原原版」，塞回去的会是上一个版本 2.6 GB 的数据包。

现在只认「与构建产物 `out/obb/<同名>` 逐字节相同」才算汉化版，新版原版一定会进快照。

## 回滚

```
cd h3vr2zh
python -m h3vr2zh.cli restore
```

> 说明：预购奖励包 `footlong.preorder_meta.hdog` 每次 Venture 更新游戏都会被删掉，需要在游戏里重新下载一次；没有它也能正常打补丁和进游戏。
