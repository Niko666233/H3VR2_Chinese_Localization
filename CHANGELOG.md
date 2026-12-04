# 更新日志

## 0.1.5 — 2026-12-04

适配 12 月 4 日的游戏更新（Venture 版本 `200578`，APK 与 `.hdog` 都是新版）。工具逻辑与运行时 `.so`（仍是 0.1.4）没有改动，只换文本与一处备份判断。

### 文本（新增 38 条词条 + 1 条规则）

- **弹药显示名换了写法**：新版把弹种提到前面（`.22 Hornet M196 Tracer FMJ`、`5.56x45mm Subsonic 77gr OTM`、
  `7.62x51mm M118LR Match OTM`），旧词条全是 `… FMJ Tracer` 的顺序，一条也命中不了 → 13 条全部按新写法补齐。
- **新系统「肉体强化」**：`Augmeatations` → 肉体强化、`Augmeatations: Offense` → 肉体强化：进攻。
- **新敌人 / 新挑战**：`Greydog Exploding` → 爆炸灰狗香肠人、`Greydog Mini` → 迷你灰狗香肠人、
  `SoSec Sweeper` → 香肠安保清扫者、`Festive Meat` → 节日肉，以及 6 条设施回收/强化道具类挑战。
- **VendO 资源整取**：`All Meat` / `All Metal` / `All Mustard` → 全部肉料 / 全部金属 / 全部芥末，
  `Withdraw Everything` → 全部取出、`Minimum withdrawable amount is 200 Units!` → 最少只能取出 200 单位！，
  以及取出失败那条长提示。
- **杂项**：`(Hold)` → （按住）、`CalibrateSeatedHeight` → 校准坐姿高度、`Noisemaker` → 噪音制造器、
  `M1917 Bayonet` → M1917 刺刀、`Trapdoor 1884 Bayonet` → 活门式 1884 刺刀。
- **射速靶读数**：`[Shot N]` 那段多行读数（m/s、g、J、RPM）加规则 → `[第 N 发]` + 米/秒、克、焦耳、转/分。
- 仍未译、且是有意保留的：6 个纯口径名（`.450 Bushmaster`、`.458 SOCOM`、`.50 Beowulf`、`6.5mm Grendel`、
  `6.8mm SPC`、`6mm ARC`）与约 40 条资产名/内部 ID/占位符。
- 词表现在 **2839 条 + 59 条规则**（部署到游戏的运行时词表 2834 条：5 条走 `global-metadata` 字面量）。

### 工具

- **修掉「游戏更新后原版数据包不进备份」的坑**：以前用「同名备份尺寸不同 = 汉化版」判断，
  游戏一更新（原版 `.hdog` 尺寸也变了）就会把**新版原版**当成我们的产物跳过备份，
  `restore` 于是把上一版 2.6GB 数据包装进新版本目录。现在只认「与 `out/obb/<同名>` 逐字节相同」才算我们的。
- 字体没有重建：临时跑 `cli font` 会把字体从霞鹜文楷换成思源黑体，已还原并核对字形覆盖（只缺私用区图标码位）。

## 0.1.4 — 2026-12-01

### 文本

- **`地堡 2 - Offices` 一直不翻的原因找到了**：日志里真实字符串是 `地堡 2 - Offices:`（**结尾带冒号**），
  而 0.1.3 的规则要求整串以房间名结尾 → 永远不匹配。现在结尾冒号可选，两侧都查表：
  `地堡 2 - Offices:` → `地堡 2 - 办公区:`、`地堡 4 - Habs:` → `地堡 4 - 居住区:`。
- `Destination: Bridge`：日志里缺的是 `Bridge` 本身 → 补 `Bridge` → 桥（顺带 `Bridge 1`–`Bridge 6`）。
- 回收器回收弹匣的 `(+30 rounds)`：旧规则要求 `名字 (` 中间有空格 → 补上「无空格」与「被 `<color>` 包住」两种写法，
  `PPC .32 ACP (+30 rounds)` → `PPC .32 ACP（+30 发）`。
- 存档选择界面的 `Work Orders` / `Playtime` → 工单 / 时长（含 `Work Orders:`、`Playtime:` 变体），
  SpawnR 的文件夹名随之正常。
- 词表 2800 条 + 58 条规则。

## 0.1.3 — 2026-11-30

### 工具

- **运行时层的 `.so` 只保留一份**：以前编译产物先落在 `scotland2-zh/build/`、再复制一份到 `scotland2-zh/prebuilt/`，
  工具却只读 `build/`，发布包又只带 `prebuilt/` —— 玩家点「② 生成补丁」就报错，而且两份会悄悄不同步
  （0.1.2 的包里 `prebuilt/libmain.so` 还是 0.1.1 的旧代理）。现在删掉 `prebuilt/`，
  `build/` 就是唯一产物位置，仓库和发布包都直接带它。
- **「游戏来源」下拉**：自动检测之外，可以手动选「已连接的一体机（adb）」「Venture 模拟器」「本地 APK / 文件夹」。
  一体机拉取按设备序列号分目录放进 `work/adb/<序列号>/`；模拟器有多个版本会弹窗让你挑。
- **Venture 装在别的盘也能找到**：以前写死 `%LOCALAPPDATA%\Venture\games`。现在按顺序读
  `settings.json` 的 `gamesDirectory`（Venture「设置 → 游戏目录」改过的位置就在这里）、注册表
  `HKCU\Software\Venture` 的安装目录、环境变量 `VENTURE_GAMES_DIR`，再退到默认位置；多个版本按 APK 修改时间排序，
  新的在前。上次用过的目录也会记进 `data/config.json`，下次开工具直接沿用。
- **随包自带 adb**：`h3vr2zh/tools/adb/` 里带了 `adb.exe`（platform-tools 37.0.3，Apache-2.0，附 `NOTICE.txt`），
  玩家不用自己装 platform-tools、也不用改 PATH。找不到或想用别的版本时，点「adb 设置…」手动指定，
  路径记在 `data/config.json`；「自检」里会显示当前用的是哪一个。

### 文本

- **结算界面补漏**：
  - 得分项原来带 `<b>` 标签（`<b>Weather Bonus</b>`）时整串查不到 → 现在 `Weather Bonus` → 天气奖励、`Explorer` → 探索者。
  - 「转运中」下面的 `Destination: ` 只有去纯字母关卡名时才是中文（规则只认 `[A-Za-z ]+`）→ 改成任意关卡名，
    `Destination: Bunker 2 - Offices` → 目的地：地堡 2 - 办公区。
  - 「战役得分」下 `Bunker 4 - Habs` 这类「设施 + 编号 - 房间」：新增 `Bunker N` / `Habs N` / 整串三条规则，
    顺带让破折号是 `–`/`—` 也能命中（以前只认 ASCII `-`）。

## 0.1.2 — 2026-11-29

### 运行时

- 去掉 `[hit] 累计替换 N 条` 的定期日志（排查已经不需要，还会把 `[miss]` 样本挤出日志窗口）。

### 工具

- 修掉一个会「大面积回退成英文」的坑：命令行 `build` 的 `--runtime` 默认是关的（GUI 里是开的），
  于是用命令行重打包出来的 APK 里没有 `libh3vr2zh.so` 与 libmain 代理，装上去运行时层整层失效。
  现在 `build` 默认包含运行时层，要关得显式写 `--no-runtime`。

### 本地化

- 第三批词条：室内靶场读数（`0m` / `0/100pts` / `0.0mm deviation` / `0.0mm spread`）、近战武器的
  Handiness（单手/双手）、Damage Types（刃击/穿刺/钝击）、Weapon Type、枪口配件 Bore Diameter、
  手榴弹 Fuse Type（拔销/撞击）与 Functions（伤害/超压/破片/感官/致盲/致聋/干扰/温度/冷冻）、
  枪机动作 Rolling Block / Internal Piston、Full Auto，以及存档界面的 `Facility Run in Progress`。
  来源变体按规则处理：`Sweden (meme)` → 瑞典（梗）、`United States Of America (sci-fi)` → 美国（科幻）。
- 撤离点灯牌「地堡 02 - Offices」这类运行时拼接的「前缀 - 房间名」加了规则，后半段跟着词表翻。
- **LED 灯牌字号统一**：灯牌用的是独立位图字体 `Pet Me`（pointSize 8、128×128 图集、只有 ASCII），
  中文来自回退字体、等效 pointSize 10.75，所以只有拉丁的 3/4 高。现在把 `Pet Me` 的
  `m_FaceInfo.pointSize` 与引用它的 TMP 组件 `m_fontSize` 一起改成 10.75：两边比例都变成 1，
  拉丁看起来和以前一样，中文满高，混排文案也不会再出现「中文矮一截」。
  同时去掉了原先给中文包 `<size=10.75>` 的做法（它只对静态写死的纯中文生效）。
- 物品信息面板里的枚举值现在有中文了：来源国（`Czechoslovakia` → 捷克斯洛伐克）、枪机动作
  （`PumpAction` → 泵动式、`Blowback` → 自由枪机、`DoubleActionRevolver` → 双动转轮）、枪械类型
  （`PistolCaliberCarbine` → 手枪口径卡宾枪）、供弹方式、安保等级、弹药属性，以及 `FiringModes`
  这类字段标签（面板显示时会在大小写边界插空格，所以 `FiringModes` / `Firing Modes` 两种写法都补了）。
  这批值在游戏里是**枚举名 + ToString**，资源层根本没有字符串可改，只能进运行时词表；共 300+ 条，
  已写入 `data/tm.json` 并重建、部署运行时 `zh-CN.json`（不需要重打 APK 就能看到）。
- 新增挖掘工具 `python -m h3vr2zh.metalit`：从 `global-metadata` 里按「连续单词串」找出全部枚举名表
  （1787 块），输出 `work/meta_enum_blocks.json`。这就是这类「面板上有、资源里搜不到」的文本的来源，
  以后加新枚举照这个表补词条即可。

### 工具

- 修掉玩家机器上「双击启动不了」：有些机器装着 4096 字节的假 `.ttf`，字体枚举里的
  `struct.unpack_from` 会抛 `struct.error`，而 GUI 那时还没建好日志控件，异常处理里再抛
  `AttributeError: 'App' object has no attribute 'log'`，窗口根本不出现。现在字体解析全程做范围检查、
  逐文件 try/except，日志控件也提前建好，字体枚举失败只会退回内置字体。

### 校对工具

- 「词条」页新增**「新增词条…」**：手填原文 + 译文直接入库，用于那些根本不进 `zh-cn.log` 的文本
  （预制体字段、贴图旁的字）。
- 新增**排序下拉**：默认「原文」（按层 + 字母序，跟以前一样），可切到「添加顺序」按录入先后查看，
  新加的条目排在最后。为此 `tm.json` 不再按字母排序写盘，保留录入顺序。

- 「校对文本…」新增**规则页**：直接列出并编辑运行时 `data/patterns.json` 里的正则规则（`$1..$9` 捕获组、
  `{t:…}` 硬查表、`{T:…}` 软查表），可新增 / 删除 / 上移下移。带语法检查（编译不过的规则会标红，
  运行时本来也会跳过它们）和「测试」框：输入一句游戏原文，同时显示本条规则的结果与整条链路
  （查表 → 规则 → 富文本分段 → 多行拼串）的最终译文，判定逻辑与游戏内 `TranslateCore` 一致。
- 修掉译文改动丢失：原来是 600ms 防抖后自动保存，输入后 1 秒内切行（或批量替换、重建列表、直接关窗）
  这次改动就没了。现在改用 `<<Modified>>` + 按键**立刻写进内存词表**，切行 / 批量 / 关窗都会先提交，
  重建列表后光标还停原来那条。
- 「保存并重建词表」现在同时写 `data/patterns.json` 与 `data/literals.json`（规则有编译错误时先提醒），
  并在状态栏报出译文条数、规则条数与字面量条数。
- 新增**固定字面量页**：列出编译进 `global-metadata` 的 C# 字面量，实时显示「英文 / 中文」字节数，
  不等长直接标 ✗（build 会跳过），一键「补齐字节」补空格凑齐。

## 0.1.1 — 2026-11-28

针对死亡结算、RecyclR / 物品名、VendOS 面板的一批修复。
**仅在 Venture 模拟器上验证**，尚未在 Quest 头显上安装运行。

### 本地化

- RecyclR / 物品标签里的弹匣后缀改为 `名字（+30 发）`：C# 格式串 `"{0} (+{1} rounds)"`
  在 `global-metadata` 里做了等字节替换。
- 关卡 / 生态区 / 强化道具 / 香肠人的 `displayName` 字段改为**就地替换**（对象尺寸、4 字节对齐都不动）。
  这类资产末尾带 `ManagedReferencesRegistry`，严格 TypeTree 解析读不完，之前整类被跳过 —— 死亡界面的
  地图名一直显示英文就是这个原因。
- 运行时支持富文本分段翻译：`<color=#FFFFFF40>Free Play</color>`、
  `<color=#C30000>Killed By:  </color> Yourself` 这类串现在逐段翻译、标签原样保留，
  不再要求整串正好是词条。
- 词表加了全小写兜底，全大写横幅（`ACTIVE ALERT IN EFFECT`）也能命中。
- `Footlong Base` → `Footlong 基地`；漏译日志上限从 400 条放宽到 3000 条，后期（死亡界面、警报条）
  的样本不再被截掉。
- 中英混排串恢复翻译：不再把「含中文」当成已翻译（那会让 `Object 1| 名字（+30 发） |` 半英半中），
  只跳过完全没有英文字母的串。
- 渲染前兜底：`TMP_Text` / `TextMeshPro` / `TextMeshProUGUI` 的 `OnPreRenderCanvas` 在组件真正绘制前
  再读一次当前文本，绕过 `set_text` / `SetText` 写入的文本（死亡界面的 `Time:` 行、警报条）也能翻到。
- 弹匣名：`Škorpion 20rd .32ACP Magazine` → `Škorpion 20 发 .32ACP 弹匣`；`{T:…}` 里嵌套的查询
  现在会回退到其它规则，所以 `Object 1| 名字（+30 发） |` 里的物品名也能翻。
- 就地替换扩展到 `_displayName` 与弹匣的 `_itemName`（品牌/口径保留，`45rd` → `45 发`、
  `Magazine` → `弹匣`、`Bakelite` → `电木`）。两种写法：对齐槽位版（填满 4 字节槽）与等长版
  （长度前缀不变、空格补齐）。每个候选都会把整个对象按字段重读校验一遍，偏移或其它值有变动就丢弃这次改动。
- 校对工具里的词条优先于弹匣名公式，所以数据里落地的是校对过的名字。
- `Footlong.Content.ItemSpawnerDef._itemName` 改为整字段重写（中文可以比英文长）：这个字段只用于显示
  （RecyclR、手腕菜单），和会被当查表键的 `ItemDef._itemName` 不同，后者仍然不碰。裸 `NNrd` 与
  `NNrd Coupled` 形式的弹匣名（`STANAG Polymag 10rd`、`STANAG BBnB PentaMag 50rd`）也纳入公式。
- 香肠人击杀的死亡行：C# 字面量 `" armed with {0}"` 在 `global-metadata` 里换成 `（使用{0}）`（等字节），
  显示为 `击杀者：香肠安保警卫 T2（使用AK-74）` 而不是 `T2 armed with AK-74`。
  整串一起送进来时由规则 `^(.+?) armed with (.+)$` 兜底。
- 新增 `TMP_Text.SetTextInternal`、`OnPreRenderObject`（3D `TextMeshPro` 没有 `OnPreRenderCanvas`）与
  `SetCharArray` 两个重载的钩子 —— 最后这条直接从 `char[]` 生成文本、完全不经过字符串 setter，
  RecyclR 的列表行和警报条之前就是从这些路径漏过去的。只处理整块缓冲区，打字机效果不受影响。
- 新增 `名字（+N 发）` 的 `{T:…}` 递归规则，带后缀的标签里物品名也能翻。

## 0.1.0 — 2026-11-27

首个公开版本。在 Venture 模拟器上可用，**尚未在 Quest 头显上测试**。

### 本地化

- 用 **霞鹜文楷**（SIL OFL 1.1，`data/FONT-LICENSE-OFL.txt`）注入 TMP 字体；保留游戏原有的
  `FaceInfo` 度量，文本框不会裁字。
- I2 语言表、预制体/UI 文本、`global-metadata` 字符串字面量（等字节替换）。
- 运行时覆盖层 `libh3vr2zh.so` 翻译赋给 `TMP_Text` / `UnityEngine.UI.Text` 的字符串。
- 译文与正则规则外置为 `zh-CN.json`（`{"strings": …, "patterns": […]}`），改文案不必重编原生库。

### 工具

- GUI：提取 / 生成 / 校验 / 安装 / 还原，系统字体选择，以及汉化校对窗口。
- 校对窗口：实时搜索、逐行自动保存、`Ctrl+S` 写整张表、批量替换译文、从 `zh-cn.log` 导入游戏内漏译。
- 生成补丁默认带运行时层；只有维护者需要 NDK（仓库自带预编译 `.so`，位于 `scotland2-zh/prebuilt/`）。
- `build` 指向已打补丁的游戏时会自动回退到最新的原版快照。
- `install` 按校验和比对现有备份，跳过重复的 ~2.6 GB 拷贝，也不会把打过补丁的版本存成「原版」。

### 首次上传后的修复（同一份 v0.1.0 档案，重新上传）

- 根目录的 `启动.bat` / `start.bat` 会一闪而过：文件里有中文注释，而 `cmd` 按 OEM 代码页解析批处理，
  那些行变成乱码命令，`call` 根本没执行。启动器现已改为纯 ASCII，并调用 `h3vr2zh\start.bat`（ASCII 路径）。

### 已知问题

- WienRpedia 的侧注会显示词条路径（`WienRpedia/Definitions/shotshell`）：游戏本体只有 22 条
  `Definitions/*`，被引用的那些在原版里并不存在。
- 少数文本是烘焙进贴图的（例如拔芯片后的滚动警报条），无法用替换文字的方式翻译。
