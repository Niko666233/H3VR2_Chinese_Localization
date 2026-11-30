# H3VR2 简体中文补丁工具（自带提取 / 翻译库 / 打包 / 安装）

给 **Hot Dogs, Horseshoes & Hand Grenades 2**（`com.rustltd.h3vr2`，Unity 6 / Quest / Venture 模拟器）用的汉化工具。
它**不携带任何游戏文件**：补丁在你自己的机器上、用你自己已购买的游戏生成，所以发出去不涉及盗版。

只要 30 秒左右就能从"原版游戏"变成"中文游戏"。

---

## 一、玩家：三步

1. 解压本工具到任意文件夹（建议非中文路径，磁盘留出 **6 GB** 空闲）。
2. 双击 **`启动.bat`**（解压后文件名乱码就双击同一目录下的 `start.bat`）。
   需要 Python 3.8+；没装会提示下载地址，装完再双击一次。
3. 窗口里依次点：

   | 按钮 | 作用 | 耗时 |
   | :--- | :--- | :--- |
   | ① 提取文本 | 从你自己的游戏里读出全部文本 | 约 10 秒 |
   | ② 生成补丁 | 打包中文 APK + 中文数据包 | 约 30 秒 |
   | ③ 安装 | 写回游戏目录（自动备份原版） | 约 1 分钟 |
   | ④ 校验 | 验签 / 验字体 / 验文本 | 约 15 秒 |

玩游戏的位置一般会被自动认出来：

- **Venture 模拟器**：`%LOCALAPPDATA%\Venture\games\com.rustltd.h3vr2\<版本号>\`
- **Quest 头显**：USB 连头显并允许调试，选「已连接的一体机（adb）」即可 `adb pull`。工具自带 `tools/adb/adb.exe`，不用自己装 platform-tools
- **Venture 模拟器**：选「Venture 模拟器」会列出装好的版本让你挑
- **本地 APK / 文件夹**：选「本地 APK / 文件夹」直接挑 `com.rustltd.h3vr2.apk`，或点「浏览…」选放着 APK + `*.hdog` 的文件夹
- adb 没装/装了多个：点「adb 设置…」手动指定 `adb.exe`，会记进 `data/config.json`

### 换字体

GUI 里「中文字体」下拉框可以选**系统已安装的任何中文字体**（微软雅黑、等线、楷体、思源…），
选完直接点「② 生成补丁」，工具会按当前词库重新裁子集再注入。
第一次从系统字体生成子集需要 `fontTools`，会自动 `pip install`（之后走缓存）。
默认选项「内置」用的是预编译好的 **霞鹜文楷 LXGW WenKai**（SIL OFL 1.1，免费可商用，
许可全文见 `data/FONT-LICENSE-OFL.txt`），**不需要任何第三方库**。

命令行等价：

```powershell
python -m h3vr2zh.cli list-fonts                    # 列出可用的系统中文字体
python -m h3vr2zh.cli font --font "C:\Windows\Fonts\msyh.ttc" --index 0 --out data\custom\zh-CN.ttf
python -m h3vr2zh.cli build --font data\custom\zh-CN.ttf
```

### 装回原版

点「还原原版」，或命令行 `python -m h3vr2zh.cli restore`。安装时会把原 APK / 数据包
备份到 `out/backup/<时间戳>/`，随时可以退回。

> 注意：`build` 的输入**必须是原版游戏**。如果拿一个已经汉化过的目录当输入，工具会直接报错
> 拒绝（否则会在旧补丁上叠加）。要重做就先 `restore` 还原，或从原版备份/商店重新拉一份。
> `install` 也不会把“已经是这版补丁”的文件当原版备份。
>
> `build` 默认把产物写到 `out/`（`out/obb/*.hdog`、`out/*.apk`），`install` 也只认这个目录。
> 如果你用 `--out out/patch` 这类自定义目录，记得 `install` 前先把它挪回 `out/`，否则装的还是上一版。

### 校对自己的译文（校对窗口）

GUI 里点「校对文本…」，四个页签：

- **词条页**：按层列出全部待译串（`i2` / `uabp` / `uabr` / `override` / `strings`），边打字边筛，
  可按「未翻译 / 未校对 / 含标记标签 / 短文本」过滤。**每一笔改动立刻写进内存**（没有防抖延迟），
  切行、批量替换、关窗都不会丢；`Ctrl+S` 是「保存并重建词表」，写 `data/tm.json` 并重写运行时 `zh-CN.json`。
- **规则页**：直接看和改运行时 `data/patterns.json` 里的正则规则（`$1..$9` 捕获组、`{t:…}` 硬查表、
  `{T:…}` 软查表），可新增 / 删除 / 上移下移。底部「测试」框输入一句游戏原文，
  会同时显示「本条规则命中什么」和「整条链路（查表 → 规则 → 富文本分段）最终翻成什么」，
  与游戏内 `TranslateCore` 的行为一致。
- **固定字面量页**：`data/literals.json` 里那些编译进 `global-metadata` 的 C# 字面量。
  这些只能**等字节**替换，所以每行都标出「英文 / 中文」字节数，不等长会标 ✗（build 会跳过），
  点「补齐字节」自动补空格凑齐。
- **游戏里漏掉的页**：读 `zh-cn.log` 的 `[miss]`，按出现次数列出，双击直接补词条。
- **新增词条…**：有些文本根本不进日志（预制体字段、贴图旁的字），点它手填「原文 + 译文」即可入库。
- **排序**下拉：默认「原文」（按层 + 字母序），切到「添加顺序」就按你录入的先后排，新加的排在最后。

### 关于"要卸载原版"

补丁 APK 用的是本工具的证书（原版是 Rust Ltd. / Venture 的证书），Android 不允许换证书覆盖安装，
所以**第一次装汉化版会先卸载原版再安装**。工具会：

1. 先把 `/sdcard/Android/data/com.rustltd.h3vr2`（存档）拉到本地；
2. 卸载 → 安装汉化版；
3. 把存档推回去。

之后的汉化更新都用同一个证书，可以直接覆盖安装、不需要再卸载。

---

## 二、汉化了什么

三层文本全覆盖，来源分别是：

| 层 | 位置 | 规模 |
| :--- | :--- | :--- |
| I2 词库 | APK 内 `resources.assets` 的 `I2Languages` | 787 个 term（英文/标题/描述 三列，共 1536 个字段） |
| 数据资产 | `.hdog` 里的 `UABP` 包（ScriptableObject） | 1622 处：武器/弹药/配件/香肠人档案/工单/天气… |
| 场景与 UI | `.hdog` 里 2624 个 `UABR` 包 | 3895 处硬编码 TMP 文本，实际写入 4084 处（含重复引用） |

中文字体：**Noto Sans SC Medium** 子集（GB2312 全集 + 译文全部字符，约 8500 字形），
注入游戏自带的那个空的动态回退字体资产（`LiberationSans SDF - Fallback`），
只换字体轮廓与度量、**不改它原有的图集尺寸**（512，与贴图实际大小一致），
再通过 `TMP_Settings` 把它注册为全局回退，所以任何场景、任何包里的文字都能显示汉字。
字体度量（ascent/descent/pointSize/padding）由 `data/font_meta.json` 驱动，
换字体或想更清晰/更省显存时改这里再重建字体即可。

### 不翻译 / 翻不了的部分

- 贴在贴图里的文字（标语、包装、屏幕画面）——要重画贴图，不在文本层；
- 语音（VO）：I2 里 215 条 VO 只有音频 token，本身没有字幕文本；
- 纯占位符/调试串（`skyworxx`、`Lorem ipsum`、`0.0kg`、`New Text...`）——保留原样，改了反而出错；
- 预购 DLC 的 `footlong.preorder_meta.hdog`：放到同一个文件夹即可，工具会一起处理。

### 代码内文本（IL2CPP 字面量）：实验性等长替换，默认开启

有一小部分 UI 文本不是资源里的字符串，而是**编译进 IL2CPP 的 C# 字面量**（存在
`global-metadata.dat` 的字符串数据区里，运行时由代码 `text = "Resume"` 赋给 TMP），
资源层改了也会被覆盖。工具现在会做**等字节长度替换**：

- 只改字节内容，**长度表 / 数据区 / 段偏移全不动**，所以结构上绝对安全（改完长度断言不变）；
- 中文必须凑够同样的字节数（UTF-8 汉字 3 字节），不够用空格补齐（`15/17/22` 这类长度除不尽的只能补空格）；
- 只替换「句子型可打印文本区」里的出现，**NUL 分隔的标识符区、属性名区（如 `_Reticle1FOV_`）自动跳过**，
  并且按「最长优先 + 跨度不重叠」处理，`Reticle Color` 不会被 `Reticle` 拆坏；
- 每次替换都会在日志里打印前后 24 字节上下文，可逐条复核。

当前词表（`data/literals.json`，等长已校验）：

| 英文 | 中文 | 字节 |
| :--- | :--- | :--- |
| Resume | 继续 | 6 |
| Reticle Color | 准星颜色␣ | 13 |
| Reticle Intensity | 准星发光度␣␣ | 17 |
| Return To Menu | 返回菜单␣␣ | 14 |
| Restart Challenge | 重新挑战赛␣␣ | 17 |
| Reset Upgrades! | 重置升级！ | 15 |
| Reward: | 奖励␣␣ | 8 |
| Rewards for level {0}: | 等级{0}的奖励：␣ | 22 |

不想要这一步：GUI 里取消勾选「汉化代码内文本」，或 `build --no-literals`。
想补别的字面量：往 `data/literals.json` 加 `"英文": "中文"`（**必须字节数相同**，否则会被跳过并提示）。

---

## 三、术语约定（与 H3VR1 汉化 mod 对齐）

| 英文 | 译名 | 说明 |
| :--- | :--- | :--- |
| Sosig / Sosigs | 香肠人 | 与 H3VR1 汉化一致（早期模板里的"烤肠兵"已全量替换） |
| Sosigun | 香肠枪 | 香肠人手持的枪械 |
| Sosiggrenade | 香肠榴弹 | |
| Break Action | 中折式 | 旧译"折管式"已改 |
| Derringer | 德林格手枪 | 旧译"德林杰"已改 |
| Speedloader | 快速装弹器 | 与 H3VR1 一致 |
| WienRpedia | 香肠百科 | H3VR2 新内容，H3VR1 无对应 |
| Work Order | 工单 | |

型号名（AK-74、M1911、SCAR-H、ACOS、MiniPrism…）一律保留拉丁字母，符合军迷习惯。

---

## 四、维护者：更新翻译

```powershell
# 1. 从当前版本游戏提取（游戏更新后重跑这一步即可，旧译文靠英文原文自动复用）
python -m h3vr2zh.cli scan

# 2. 看覆盖率 + 导出待译表（UTF-8 BOM，Excel / WPS 直接改，不会乱码）
python -m h3vr2zh.cli report
python -m h3vr2zh.cli tm-export --missing

# 3. 改完存回 CSV，再合并进词库
python -m h3vr2zh.cli tm-import work\待翻译.csv

# 4. 译文新增了汉字时重建字体子集（需要 fontTools；玩家端不需要）
python -m h3vr2zh.cli font --extracted work\extracted.json

# 5. 生成 + 校验
python -m h3vr2zh.cli build
python -m h3vr2zh.cli verify
```

**为什么游戏更新不会打乱译文**：词库 `data/tm.json` 以**英文原文**为主键，I2 词条额外用
`term` 键（如 `WienRpedia/Pages/kittab`）。模板里那套"按 path_id / 数组下标"的写法在版本更新后
会整体错位（实测这一版 `I2Languages` 是 1667 而不是模板写的 1664，`TMP Settings` 是 1679 而不是
1676——照着老脚本跑会把回退表写进 `LiberationSans SDF` 里），所以本工具改成**按类名 + 字段名 +
长度吻合**来发现对象，找不到就报错而不是瞎写。

### 目录

```
启动.bat                 双击进 GUI
h3vr2zh/                 工具本体（纯标准库，无第三方依赖）
  scan.py                三层文本提取
  tm.py                  翻译记忆库（英文原文 → 译文）
  build.py               写回 APK / .hdog
  sign.py APK 打包 + v1/v2/v3 签名（自写 RSA/DER，不依赖 cryptography）
  font.py                中文字体子集（仅维护者，需要 fontTools）
  verify.py              端到端校验
  install.py             装进 Venture / 头显，含备份与还原
  der.py                 极简 ASN.1
data/
  tm.json                翻译库（唯一需要维护的数据）
  zh-CN.ttf              预构建中文字体（玩家端直接注入）
  h3vr2_zh_signing_*.pem 自签名证书与私钥（所有汉化版共用，保证能覆盖升级）
work/  out/              scan 与 build 的产物（不入包）
```

---

## 五、本工具相对旧模板修了什么

1. **不再硬编码 PathID**：按对象名/字段名发现，游戏更新不再"静默写错对象"；
2. **词库按原文匹配**：更新版本后旧译文自动复用，新增文本会在 `report` 里列出来；
3. **去掉了 `cryptography` / `fontTools` 的运行时依赖**（玩家只需要 Python，字体预编译、签名自实现）；
4. **TMP_Settings 注入改为锚点定位 + 结构自校验**（`Sprite Assets/` 锚点，写入后校验 PPtr 整体后移）；
5. **字体资产发现加了长度严格校验**：避免把 124 字节的普通组件当成 FontAsset 重写成 6KB；
6. **补上了旧版漏掉的字段类型**：`AttachmentFeatureDef`、`FacilityWeatherDef` 等新类，以及
   `_name` 这类被误屏蔽的字段；
7. **安装/还原闭环**：Venture 目录与 adb 两条路都支持，自动备份、自动修 `plan.json` 里的文件大小
   （Venture 用它判断安装完整性）。


### 已确认不能静态改的部分

- **NPC 对话内容**（`SosigNPCConversation.DialogNode`、以及存档统计里的 `Playtime:` 之类）：
  对话节点存在“管理引用（ManagedReferencesRegistry）+ TypelessData”里，没有 TypeSchema，
  内部又套着两层长度前缀。硬改会让 Unity 报
  `archive:/CAB-.../CAB-....sharedAssets is corrupted! [Position out of bounds!]` 并崩溃
  —— 所以 `build --managed` 是实验开关，默认关闭，正常流程别开。


### 默认字体

内置字体为 **霞鹜文楷（LXGW WenKai）**，SIL Open Font License 1.1，可自由使用与再分发（含子集化嵌入）。
版权与许可全文见 `data/FONT-LICENSE-OFL.txt`；上游：https://github.com/lxgw/LxgwWenKai 。
想换字体：GUI 里选系统字体，或 `python -m h3vr2zh.cli build --font <你的.ttf>`（同目录需有 font_meta.json）。

---

## 六、测试范围与已知问题（发布前必读）

### 测试范围

**目前只在 Venture 模拟器（`%LOCALAPPDATA%\Venture\games\com.rustltd.h3vr2542`）上验证过。**
**尚未在 Quest 头显实机上测试过安装与运行**——`install` 的 adb 分支、头显上的性能与字体渲染
都还没有实测数据。第一次上头显请先用 `restore` 确认能退回原版。

已在模拟器上确认可用的部分：游戏启动、菜单/存档界面、NPC 对话、WienRpedia 正文、ChipR、
LED 走马灯、VendOS、回收站、存档卡片、游戏内键盘。

### 运行时层（两级，玩家不需要 NDK）

补丁由两层组成，缺一层都会掉文本：

| 层 | 内容 | 需要重新生成的条件 |
| :--- | :--- | :--- |
| 静态层 | 字体注入、I2 语言表、预制体文本、`global-metadata` 字面量 | 游戏更新 |
| 运行时层 | 预编译 `libh3vr2zh.so`（仓库自带）+ 外置词表 `zh-CN.json` | 只有改 C++ 才需要 |

运行时层的 `.so` 就在 `scotland2-zh/build/`（工具只读这一份，发布包也直接带它），**玩家不需要装 NDK**；
文本与规则都从 `/sdcard/Android/data/com.rustltd.h3vr2/files/zh-CN.json` 读取，
以后只改文案时换这个 JSON 就行，不用重打包 APK。

### 已知问题

- **WienRpedia 右侧注释会显示词条路径**（如 `[1] WienRpedia/Definitions/shotshell`）：
  游戏本体只随包了 22 条 `Definitions/*` 词条，正文里引用的 `shot` / `gauge` / `shotshell`
  等并不存在，这是原版就有的数据缺口，不是补丁引入的。要修只能往 I2 表里新增词条。
- **手腕菜单奖励行的 `MONEY` 仍是英文**（形如 `100 MONEY;`）：该串由代码拼接且带分号，
  规则还没命中，其余奖励标签（XP / MEAT / METAL / MUSTARD）已中文。
- 极少数文本来自游戏内的位图/贴图，无法翻译。
