# Unity Android / Meta Quest VR 游戏无源码全量汉化标准作业手册 (SOP)

> **适用范围**：Unity 2019 ~ Unity 6 (`6000.x`) 构建的 Android 手游及 Meta Quest / PICO 一体机 VR 游戏（含 IL2CPP、TextMeshPro、I2 Localization、Addressables 及自定义分包格式）。
> **核心理念**：零 Unity 工程源码、零 Java / Android SDK 环境依赖、全文本三层无死角提取、多智能体标签安全并发翻译、动态多图集 SDF 中文字体回退注入、位级精确重打包与密码学验签闭环。

---

## 目录

1. [全流程架构图与工具矩阵](#一全流程架构图与工具矩阵)
2. [阶段 1：APK、IL2CPP 与扩展容器架构侦察](#二阶段-1apkil2cpp-与扩展容器架构侦察)
3. [阶段 2：三层文本发现清单与无遗漏提取](#三阶段-2三层文本发现清单与无遗漏提取)
4. [阶段 3：领域术语表构建与安全分片](#四阶段-3领域术语表构建与安全分片)
5. [阶段 4：多智能体并行翻译与富文本标签强校验](#五阶段-4多智能体并行翻译与富文本标签强校验)
6. [阶段 5：动态 SDF 中文字体生成与 TMP 全局回退链注入配方](#六阶段-5动态-sdf-中文字体生成与-tmp-全局回退链注入配方)
7. [阶段 6：位级无损重打包、APK v1+v2+v3 签名校验与真机部署](#七阶段-6位级无损重打包apk-v1v2v3-签名校验与真机部署)
8. [四大高频致命深坑与排障指南](#八四大高频致命深坑与排障指南)
9. [实战案例复盘：H3VR2 (Unity 6 + Quest) 完整命令实录](#九实战案例复盘h3vr2-unity-6--quest-完整命令实录)

---

## 一、全流程架构图与工具矩阵

### 1.1 六阶段端到端工作流（Mermaid 架构图）

```mermaid
flowchart TD
    Input["原始安装包输入：Game.apk + OBB / 自定义扩展包"] --> S1["阶段 1：包体、IL2CPP 与字体资产侦察"]
    S1 --> S2["阶段 2：三层全量文本扫描与双格式导出"]

    subgraph LayerScan["三层文本全覆盖体系"]
        L1["第 1 层：本地化中间件表 - I2Languages / StringTable"]
        L2["第 2 层：数据资产库 - ScriptableObjects / UABP"]
        L3["第 3 层：场景与预制体硬编码 UI - TMP_Text / UABR"]
    end

    S2 --> L1
    S2 --> L2
    S2 --> L3

    L1 --> S3["阶段 3：领域术语表对齐与均衡分片 shard_and_merge.py"]
    L2 --> S3
    L3 --> S3

    S3 --> S4["阶段 4：多通道并行翻译与标签强校验 validate-tags"]
    S4 --> Merged["合并译文词库：UTF-8 JSON + Excel UTF-8-SIG CSV"]

    Merged --> S5A["阶段 5A：静态子集 TTF 构建 chinese_sdf_font.py"]
    S5A --> S5B["阶段 5B：五点联动注入 Font + Material + Dynamic SDF + TMP_Settings 0xAC"]
    Merged --> S6A["阶段 6A：位级无损重建 SerializedFile v22 与 UnityFS 128KB LZ4"]
    S5B --> S6A

    S6A --> S6B["阶段 6B：4B zipalign + JAR v1 + APK v2/v3 + 4096B Verity 签名"]
    S6B --> S6C["阶段 6C：密码学验签、字形 cmap 断言、序列化抽检与 Quest ADB 部署"]
```

### 1.2 核心脚本与阶段映射矩阵

所有可复用工具均位于 `.agents/skills/unity-apk-localize/scripts/`（仅依赖 Python 3.10+ 及 `pip install cryptography fonttools`）：

| 阶段 | 核心任务 | 对应脚本 / 文件 | 关键产出与质量门禁 |
| :--- | :--- | :--- | :--- |
| **阶段 1** | 引擎版本、UnityFS 节点、字体与脚本类映射侦察 | `unity_bundle_lib.py` (`info`, `unpack-unityfs`, `inspect-assets`) | 摸清 Unity 版本、`TMP_FontAsset` / `TMP_Settings` / `Font` 的 `PathID` |
| **阶段 2** | 三层文本提取与去重清洗 | `unity_bundle_lib.py` Python API + 项目提取脚本 | 导出 `extracted/*.json` 与 Excel 兼容 `*.csv` |
| **阶段 3** | 核心术语表制定与分片切分 | `shard_and_merge.py shard` + `translation_glossary_and_markup_rules.md` | 锁定专有名词译法，生成均衡翻译分片 |
| **阶段 4** | 多 Agent 并行翻译、占位符校验与合并 | `localize_apk_workflow.py` + `shard_and_merge.py` (`validate-tags`, `merge`) | 100% 富文本/自定义标签多重集一致，输出 `zh-CN/` |
| **阶段 5** | 可变字体固化、全字符子集化与动态 SDF 回退注入 | `chinese_sdf_font.py` + `typetrees_unity6_tmp.json` | 100% 译文字符 + GB2312 零缺字 `.ttf`；`TMP_Settings` 全局回退生效 |
| **阶段 6** | 序列化资产重打包、APK v1/v2/v3 签名与设备安装 | `unity_bundle_lib.py` + `apk_v2_v3_signer.py` + `quest_install_template.bat` | 通过 v2/v3 摘要验签、`4B zipalign`、`4096B` 对齐与二次反序列化校验 |

---

## 二、阶段 1：APK、IL2CPP 与扩展容器架构侦察

拿到一款陌生的 Unity Android / VR 游戏后，切勿直接盲目改包，先按以下顺序在 5 分钟内完成体检：

1. **检查 APK 清单与包体布局**
   - 用 `zipfile` 或 `aapt dump badging` 查看包名（`package`）、`minSdkVersion` 与 `targetSdkVersion`（Android 11+ 即 `targetSdk >= 30` 强制要求 APK v2/v3 签名以及未压缩 `resources.arsc` 4 字节对齐）。
   - 检查 `assets/bin/Data/`：
     - 若存在单一大文件 **`data.unity3d`**（头魔数为 `UnityFS\x00`），说明启用了压缩数据包模式，内部打包了 `globalgamemanagers`、`resources.assets`、`level0` 等节点。
     - 若为散装 `globalgamemanagers` + `resources.assets` + `sharedassets0.assets`（可能拆分为 `.split0`, `.split1`），可先拼接后直接交由 `parse_serialized_file()` 解析。
   - 检查 `lib/arm64-v8a/libil2cpp.so` 与 `assets/bin/Data/Managed/Metadata/global-metadata.dat`：确认是否为 IL2CPP 编译（例如 Unity 6 对应 `global-metadata.dat` v39）。优先排查资产层文本，仅当确认存在 C# 硬编码字符串常量时才需动用 Metadata 字符串表。

2. **排查外部扩展包（OBB / Addressables / 自定义 VFS 容器）**
   - 大型 VR 游戏（2 GB ~ 20 GB）通常将主内容放在 `/sdcard/Android/obb/<package_name>/` 下，形式包括标准 `.obb`、Addressables `.bundle`，或工作室自定义的归档容器。
   - **自定义容器逆向要诀**：读取文件首尾 64 字节即可迅速判断结构。例如 H3VR2 的 `.hdog` 容器：
     - 头部 5 字节固定魔数：`HDOG\x00`；
     - 文件末尾 8 字节为小端 `<II`：`entry_count`（条目总数）与 `dir_offset`（目录表起始偏移）；
     - 目录表每项结构：`uint32 offset` + `uint32 length` + `7-bit 变长整数长度前缀 UTF-8 名称` + `4 字节 ASCII 类型码`（`INFO` 为 gzip JSON 清单、`UABP` 为核心数据资产 UnityFS 包、`UABR` 为场景/UI 预制体 UnityFS 包）。

3. **盘点全局字体与本地化核心对象 ID**
   使用 `unity_bundle_lib.py` 解包并扫描 `resources.assets`：
   ```bash
   python .agents/skills/unity-apk-localize/scripts/unity_bundle_lib.py unpack-unityfs data.unity3d --out-dir ./recon_data
   python .agents/skills/unity-apk-localize/scripts/unity_bundle_lib.py inspect-assets ./recon_data/resources.assets
   ```
   重点记录以下 5 个关键对象的 `m_PathID`：
   - 可复用的原始 TrueType `Font` 对象（`ClassID = 128`，如 `LiberationSans`，在 H3VR2 中为 `PathID = 238`）；
   - 默认回退 `TMP_FontAsset`（`MonoBehaviour ClassID = 114`，如 `LiberationSans SDF - Fallback`，在 H3VR2 中为 `PathID = 1672`）及其关联图集材质 `Material`（`ClassID = 21`，`PathID = 50`）；
   - 页面上任何独立位图/艺术主 `TMP_FontAsset`（如 `Commodore 8px`，`PathID = 1643`）；
   - 全局单例 **`TMP_Settings`**（`MonoBehaviour ClassID = 114`，`PathID = 1676`）；
   - 本地化词典对象（如 `I2Languages` `LanguageSourceAsset`，`PathID = 1664`）。

---

## 三、阶段 2：三层文本发现清单与无遗漏提取

> [!IMPORTANT]
> **为什么很多汉化补丁会出现“半英半中”？**
> 绝大多数现代 Unity 游戏并非把所有文字都放进同一张表里，而是横跨 **「本地化插件词库 + ScriptableObject 业务资产 + 场景/Prefab 硬编码 UI 组件」** 三层。逐层核查下方清单可确保接近 100% 的可见文本覆盖率！

### 三层文本排查 Checklist

- [ ] **第 1 层：官方本地化中间件词表（I2 Localization / Unity Localization）**
  - **特征**：`resources.assets` 或首包中的 `I2Languages` (`LanguageSourceAsset`) 或 `StringTable`。
  - **解析细节**：I2 资产在 56 字节对象头后紧跟 `terms` 数组，每个词条包含 `term` 键路径（如 `WienRpedia/Sosig_Desc`）与多语言字符串数组 `langs[]`。注意同一游戏可能把标题、正文、描述拆成不同语言列槽位（例如 H3VR2 中 `langs[2]` 为 `English`、`langs[8]` 为 `Title_English`、`langs[14]` 为 `Desc_English`，而 `langs[3]` 法语列可一并提取作为多义词翻译参考 `fr_ref`！）。
  - **推荐回写方式**：直接将中文译文写入默认语言槽位（如英文槽），游戏无需切换语言设置即可默认加载中文，且彻底规避新增语言列引发的枚举越界风险。

- [ ] **第 2 层：数据驱动业务资产（ScriptableObjects / Content Databases）**
  - **特征**：武器名称与简介、弹药口径、配件分类、NPC 档案、肉鸽/战役工单任务目标等，往往直接序列化在自定义 `ScriptableObject` (`MonoBehaviour ClassID = 114`) 字段中。
  - **提取方法**：
    1. 先遍历包内 `MonoScript` (`ClassID = 115`)，构建 `script_path_id -> Namespace.ClassName` 字典；
    2. 遍历所有 `ClassID = 114` 对象，读取偏移 `+20` 处的 `m_Script` `PPtr`（或根据 TypeTree 结构读取），筛选包含玩家可见文本的业务类；
    3. 调用 `read_typetree_value()` 解析完整字典，提取目标字符串字段（支持嵌套结构如 `workOrderData.objectives[0].description`），**务必跳过内部路径引用键**（如以 `WorkOrders/`、`Objectives/` 开头的非自然语言键）。

- [ ] **第 3 层：场景与预制体硬编码 UI 文本（`TMPro.TextMeshProUGUI` / `TMPro.TextMeshPro`）**
  - **特征**：主菜单按钮、训练场墙面标牌、终端机固定提示语等，开发者直接在场景编辑器里写在 `m_text` 字段中而未挂本地化脚本。
  - **极速流式提取技巧**：扫描数千个 AssetBundle 时，解析 UnityFS 节点表后**仅解压 `flags == 4` 且后缀不为 `.resS` / `.resource` 的序列化主文件**（按 `max_needed` 字节截断读取 LZ4 数据块），无需解压几 GB 的贴图与音频流，数秒即可扫完数千个包！
  - **四大防误伤过滤铁律**：
    1. **去重已挂载 `Localize` 的节点**：记录同一 `SerializedFile` 内所有挂载了 `*Localize*` 组件的 `m_GameObject` `path_id` 集合 `go_localized`；若某 `TMP_Text` 所属 `go_p in go_localized`，必须跳过（它运行时由第 1 层词库接管）。
    2. **跳过开发测试场景**：过滤包名含 `DevScene`、`Test`、`SandboxDebug` 的未开放废案场景。
    3. **剥离标签后检测有效字母**：先用 `re.sub(r"<[^>]+>", "", txt)` 去掉富文本标签，确认剩余纯文本含拉丁字母。
    4. **排除纯符号、字体图标与占位符**：用正则排除纯数字/单位（`0.0kg`、`100%`）、Unicode 私有区字体图标（`\uE000-\uF8FF`）、版本号及编辑器默认占位词（`New Text`、`Sample text`、`Debug Text`、`Lorem ipsum`、`ABCDEFGHIJKLMNOPQRSTUVWXYZ`）。

### 双格式词库设计（JSON + Excel UTF-8-SIG CSV）

每次提取与合并均同时输出两份同源词库：
- **`*.json`（UTF-8 无 BOM）**：保留完整类型（整数 `path_id`、`index`），供自动化脚本与 AI 工作流精确处理。
- **`*.csv`（`utf-8-sig` 带 BOM）**：供校对人员直接双击用 Microsoft Excel 或 WPS 表格打开润色而绝不乱码；构建脚本对比 `.csv` 与 `.json` 的文件修改时间（`mtime`），一旦发现用户保存过 `.csv` 即自动优先加载 `.csv`！

---

## 四、阶段 3：领域术语表构建与安全分片

在大规模翻译启动前，先抽样高频词建立项目专属 **《领域术语与风格规范表》（Glossary）**，否则并发翻译极易出现前后译名分裂（例如同一敌人一会儿叫“香肠人”，一会儿叫“肉肠兵”）。

### 4.1 术语分层原则
1. **核心世界观/机制词固定译名**：例如 H3VR2 中统一 `Sosig` → `烤肠兵`、`WienRpedia` → `香肠百科`、`Work Order` → `工单`、`Item Spawner` → `物品生成器`、`Supply Point` → `补给点`。
2. **枪械口径与制式型号遵循军迷规范**：如 `Picatinny` → `皮卡汀尼导轨`、`Reflex Sight` → `反射式瞄具`、`Hollow Point` → `空尖弹`，虚构戏谑武器品牌名（如 `ChipR`）保留英文型号或采用固定译法。
3. **VR 交互动词短促有力**：VR 面板空间紧凑按钮字数受限，如 `Grab` → `抓取`、`Rack Slide` → `拉动套筒`、`Toggle Fire Selector` → `切换快慢机`、`Holster` → `收入枪套`。

### 4.2 均衡分片切分
使用 `shard_and_merge.py` 将数千条待译词条切分为每片 150 ~ 300 条的均衡分片，便于多 Agent 并行处理且避免单次上下文过长导致漏译：

```bash
python .agents/skills/unity-apk-localize/scripts/shard_and_merge.py shard \
  --input localization/extracted/uabp_content_strings.json \
  --out-dir localization/shards/uabp \
  --num-shards 6
```

---

## 五、阶段 4：多智能体并行翻译与富文本标签强校验

### 5.1 严禁破坏的五类标记语法（Markup Preservation Rules）

翻译提示词与人工润色必须严格遵守以下标记零改动规则：

| 标记类别 | 原文示例 | 正确中译示例 | 错误示例（会导致崩溃或链接失效） |
| :--- | :--- | :--- | :--- |
| **百科/物品超链接标签** | `Watch out for <d:sosig>Sosigs</d> with <p:chipr>ChipR</p>!` | `小心携带 <p:chipr>ChipR</p> 的 <d:sosig>烤肠兵</d>！` | `<d:烤肠兵>烤肠兵</d>`（篡改了冒号后的 ID！） |
| **动作/按键绑定标签** | `Press <a:interact>Interact</a> to open` | `按下 <a:interact>互动</a> 打开` | `<a:互动>互动</a>` |
| **禁译保护块** | `Manufactured by <nt>Rust Ltd.</nt>` | `由 <nt>Rust Ltd.</nt> 制造` | 删除了 `<nt>` 标签 |
| **TMP 富文本控制符** | `<color=#FFCC00><b>WARNING:</b></color>\nHot!` | `<color=#FFCC00><b>警告：</b></color>\n高温烫手！` | `</color>` 与 `</b>` 闭合缺失或颜色码被改 |
| **I2 动态变量与单复数** | `{[Count]} [i2p_One]item[i2p_Many]items` | `{[Count]} 件物品[i2p_One]{[Count]} 件物品`（或按列规则保留标记） | `{[数量]}`（翻译了花括号内的变量名！） |

### 5.2 自动化标签校验与合并

在 Antigravity 中可通过 `localize_apk_workflow.py` 自动利用 `parallel(...)` 扇出多个带 JSON Schema 约束的翻译 Agent 并行完成所有分片；随后务必执行标签一致性强校验与合并：

```bash
# 逐条校验译文中的 XML/TMP/自定义链接标签与变量占位符是否与原文 100% 匹配
python .agents/skills/unity-apk-localize/scripts/shard_and_merge.py validate-tags \
  --input localization/shards/uabp --source-field en --target-field zh

# 校验通过后合并输出 JSON 与 Excel CSV
python .agents/skills/unity-apk-localize/scripts/shard_and_merge.py merge \
  --shards-dir localization/shards/uabp \
  --out-json localization/zh-CN/uabp_content_strings.json \
  --out-csv localization/zh-CN/uabp_content_strings.csv
```

---

## 六、阶段 5：动态 SDF 中文字体生成与 TMP 全局回退链注入配方

如果只替换了中文字符串而不注入中文字体，进入游戏后所有汉字都会显示为空心方框 `□□□`。传统做法需要安装对应版本的 Unity Editor 烘焙超大静态 SDF 贴图再导出 AssetBundle，不仅繁琐且极易因版本差异导致 Shader 粉屏或 VR 显存暴涨。

本工作流采用 **「精简静态 TrueType 底包 + 运行时 `1024×1024` 多页动态 SDFAA 图集 + `TMP_Settings` 全局回退」** 方案，无需 Unity Editor，包体增量不足 2 MB，VR 近距离阅读边缘锐利无锯齿！

### 6.1 构建 100% 覆盖的静态中文 `.ttf`（`chinese_sdf_font.py`）

1. **可变字体固化（Variable Font Instancing）**：Windows 11 自带的 `C:\Windows\Fonts\NotoSansSC-VF.ttf` 等现代字体属于可变字体，必须通过 `instantiateVariableFont(tt, {"wght": 500})` 实例化为 `Medium (500)` 字重静态轮廓（VR 中常规 `400` 偏细易闪烁，`500` 最清晰耐看）。
2. **全量字符并集子集化**：收集「ASCII + 拉丁扩展 + 希腊字母 + 数理几何箭头符号 + 全角标点 + **GB2312 全集 6,763 汉字** + **`zh-CN/` 全部译文实际出现的每一个字符**」，剔除 `vhea`/`vmtx`/`BASE`/`STAT` 冗余表。
3. **100% `cmap` 覆盖率断言**：构建完成后用 `TTFont.getBestCmap()` 反向核查译文字符集，确保零漏字（除游戏自有 PUA 图标区 `U+E000..U+F8FF` 外）。

```bash
python .agents/skills/unity-apk-localize/scripts/chinese_sdf_font.py \
  --texts-dir localization/zh-CN \
  --out-ttf build/NotoSansSC-Medium-Subset.ttf \
  --weight 500
```

### 6.2 `resources.assets` 五点联动注入标准配方

通过 `unity_bundle_lib.py` 与 `typetrees_unity6_tmp.json` 对 `resources.assets` 执行以下五步原地对象替换：

1. **注入 `Font` (`ClassID = 128`，如 `PathID = 238`)**
   - `m_FontData` = 子集化 `.ttf` 原始字节流
   - `m_FontNames` = `["Noto Sans SC"]`
   - `m_FontSize` = `16.0`, `m_Ascent` = `14.08`, `m_Descent` = `-3.2`, `m_LineSpacing` = `19.2`
   - `m_ConvertCase` = `-2`（标记为动态加载 TrueType 字体）
   - `m_CharacterRects` = `[]`, `m_KerningValues` = `[]`

2. **同步扩展回退图集 `Material` (`ClassID = 21`，如 `PathID = 50`)**
   - 遍历 `m_SavedProperties.m_Floats`，将 `_TextureWidth` 与 `_TextureHeight` 均设为 **`1024.0`**，与下方动态图集分辨率一致。

3. **改造回退 `TMP_FontAsset` (`MonoBehaviour`，如 `PathID = 1672`) 为动态多图集 SDFAA**
   - `m_SourceFontFile` = `{"m_FileID": 0, "m_PathID": 238}`（指向第 1 步的 `Font`）
   - `m_AtlasPopulationMode` = **`1`**（`Dynamic` 动态按需渲染字形）
   - `m_IsMultiAtlasTexturesEnabled` = **`1`**（开启多页图集自动扩容，超过一页自动分配新贴图，绝不爆图集吞字！）
   - `m_ClearDynamicDataOnBuild` = `1`
   - `m_AtlasWidth` = `1024`, `m_AtlasHeight` = `1024`, `m_AtlasPadding` = `9`, `m_AtlasRenderMode` = **`4169`** (`SDFAA`)
   - 清空预烘焙残余数据：`m_GlyphTable = []`, `m_CharacterTable = []`, `m_UsedGlyphRects = []`
   - 重置整页可用空间：`m_FreeGlyphRects = [{"m_X": 0, "m_Y": 0, "m_Width": 1023, "m_Height": 1023}]`
   - 同步更新 `m_CreationSettings`（`pointSize=64, padding=9, atlasWidth=1024, atlasHeight=1024, renderMode=4169`）与 `m_FaceInfo`（`m_FamilyName="Noto Sans SC"`, `m_StyleName="Medium"`, `m_PointSize=64.0`, `m_Scale=0.95`, `m_UnitsPerEM=1000`, `m_AscentLine=56.32`, `m_DescentLine=-12.8`, `m_LineHeight=76.8`, `m_CapLine=46.912`, `m_MeanLine=34.752`）。

4. **挂载特殊像素/艺术字体的局部回退表（如 `PathID = 1643`）**
   - 若游戏内电子屏或复古终端使用了独立的点阵 `TMP_FontAsset`，向其 `m_FallbackFontAssetTable` 追加 `{"m_FileID": 0, "m_PathID": 1672}`。

5. **注册 `TMP_Settings` 全局回退字体列表（如 `PathID = 1676`）**
   - 在 `TMP_Settings` 序列化数据的 `m_fallbackFontAssets` 数组偏移处（Unity 6 中为 **`0xAC`**，详见第八章深坑 1）写入 `struct.pack("<iiq", 1, 0, 1672)`（数组长度 `1`、`m_FileID = 0`、`m_PathID = 1672`）。自此，全游戏任意场景、任意 AssetBundle 内的 `TMP_Text` 只要遇到主字体缺失的汉字，都会自动回退到 `1672` 实时渲染！

---

## 七、阶段 6：位级无损重打包、APK v1+v2+v3 签名校验与真机部署

### 7.1 `SerializedFile` v22 与 `UnityFS` v7/v8 重建准则

1. **`SerializedFile` v22 对齐守恒**：
   - 保留原文件从 `0` 到 `data_offset` 的全部元数据头与 TypeTree 定义，仅原地更新 ObjectInfo 表中每个对象的 `byte_start` 与 `byte_size`（`<qQIi` 24 字节），并更新偏移 `20` 处的大端 `>Iqqq` 中的 64 位 `file_size`。
   - 数据区严格按照原对象物理起始位置排序拼接，且**保留每个对象的原始对齐阶数**（若原 `b_start % 16 == 0` 则按 16 字节补零对齐，否则按 8 字节补零对齐）。
2. **`UnityFS` 128 KB 分块 LZ4 封装**：
   - 将所有内部节点拼接为连续字节流，以 **`131,072` 字节（128 KB）** 为单位切块执行 LZ4 Block 压缩；若某块不可压缩（压缩后长度 `>=` 原长度），自动将该块标记为未压缩（`block_flags = 0`）原样写入。
   - 严格执行 UnityFS v7/v8 的两处 16 字节边界对齐（文件头后 `(pos + 15) & ~15` 以及压缩块信息表后 `flags & 0x200` 时的 `(pos + 15) & ~15`）。

### 7.2 纯 Python Android 14 / Meta Quest (`targetSdk=34`) 签名闭环

使用 `apk_v2_v3_signer.py` 一步完成 APK 打包与全方案签名：
- **`ZIP_STORED` 4 字节对齐（内置 `zipalign`）**：所有未压缩条目（`compress_type == 0`，如 `resources.arsc`、`assets/bin/Data/data.unity3d`、`lib/arm64-v8a/*.so`）自动计算 Local File Header 长度并在 `extra` 字段补齐 `0~3` 字节 `\x00`，确保文件数据起始偏移 `% 4 == 0`。
- **三代签名全覆盖**：
  - **JAR v1**：生成 `META-INF/MANIFEST.MF`、`CERT.SF`（含 `X-Android-APK-Signed: 2, 3` 防降级头）与 PKCS#7 DER `CERT.RSA`；
  - **APK Signature Scheme v2 (`0x7109871A`)**：按 1 MB 分块计算 SHA-256 Merkle Tree 根摘要并附带防剥离属性 `0xBEEFF00D = 3`；
  - **APK Signature Scheme v3 (`0xF05368C0`)**：覆盖 `minSdk=24` 至 `maxSdk=0x7FFFFFFF`；
  - **Verity 4096 字节页对齐填充 (`0x42726577`)**：自动填充 `APK Sig Block 42` 使其总长令后续 Central Directory 起始偏移满足 `cd_offset % 4096 == 0`。

### 7.3 上机前必跑的五道自动化校验门禁

每次构建产物交付前，验证脚本必须全部跑通以下断言：
1. `apk_v2_v3_signer.py verify`：重算全包 1 MB 分块 Merkle 摘要、公钥验签 v2 与 v3 签名块、逐项检查 `ZIP_STORED` 4 字节对齐；
2. `aapt dump badging`（若环境含 `aapt`）：确认 Android 清单与 `resources.arsc` 可正常解析；
3. 字体 `cmap` 校验：从输出 APK 中逆向解包出 `Font` 对象，断言字形数 `> 7,000` 且译文字符 100% 命中；
4. `TMP_Settings` 偏移位移完好性校验：确认注入回退字体后，后续字段（如 `m_defaultSpriteAsset`）未被错位覆盖；
5. 全量重打包容器反序列化抽检：重新遍历修改后的 `.hdog` / `.obb` / AssetBundle 目录表与关键场景（如 `StartScreen`、`Hub`），确认 `parse_unityfs` 与 `parse_serialized_file` 零异常通过。

---

## 八、四大高频致命深坑与排障指南

### 深坑 1：`TMP_Settings` 的 C# 4 字节 `bool` 对齐导致 `m_fallbackFontAssets` 在 `0xAC` 而非 `0xA8`！

> [!CAUTION]
> **错误症状**：往 `TMP_Settings` 注入全局回退字体后，进游戏立刻闪退，或者手柄按键图标（Sprite Asset）全部消失！

- **底层根因**：当 `resources.assets` 关闭了完整 TypeTree 或手动按字段偏移修补 `TMP_Settings` 时，初学者容易把前面的若干 `bool` 配置项（如 `m_warningsDisabled`、`m_enableTintAllSprites`、`m_parseEscapeCharacters` 等）按 1 字节紧凑累加，误以为 `List<TMP_FontAsset> m_fallbackFontAssets` 的数组长度字段在 `0xA8`。实际上 Unity 序列化对 C# `bool` 组末尾执行 **4 字节边界对齐（`Align4`）**，真正的空列表长度字段（`00 00 00 00`）位于偏移 **`0xAC`**！
- **精确修补公式**：
  - 原 `TMP_Settings` 长度为 `300` 字节，`raw[0xAC:0xB0] == b"\x00\x00\x00\x00"`（空数组 `size = 0`），而 `0xB8` 处存放着默认表情图标资产 `m_defaultSpriteAsset` 的 `PPtr`（例如 `(0, 1674)`）。
  - 将 `raw[0xAC:0xB0]` 替换为 `struct.pack("<iiq", 1, 0, fallback_path_id)`（16 字节 = 4 字节数组长度 `1` + 4 字节 `m_FileID` + 8 字节 `m_PathID`）：
    ```python
    assert len(raw_1676) == 300 and raw_1676[0xAC:0xB0] == b"\x00\x00\x00\x00"
    patched_1676 = raw_1676[:0xAC] + struct.pack("<iiq", 1, 0, 1672) + raw_1676[0xB0:]
    # 注入后总长变为 312 字节 (+12B)，原 0xB8 处的 m_defaultSpriteAsset 平移至 0xC4 完好无损！
    assert struct.unpack_from("<iq", patched_1676, 0xC4) == (0, 1674)
    ```
  - 针对不同大版本的 TextMeshPro，修补前务必先在 Hex 中核对相邻已知 `PPtr`（`m_defaultFontAsset` 与 `m_defaultSpriteAsset`）的位置后再下刀！

---

### 深坑 2：Windows `cmd.exe` 中文批处理（`.bat`）闪退、乱码与语法崩溃三连坑！

> [!WARNING]
> **错误症状**：给玩家分发的中文安装脚本（如 `install_to_quest.bat` 或 `install_skill_global.bat`）双击后窗口一闪而过，或在终端报 `'\xef\xbb\xbf@echo' 不是内部或外部命令`、`此时不应有 ...`。

- **底层根因与编写铁律**：Windows `cmd.exe` 是一个按**文件原始字节偏移**逐行 `fseek` 解析的上古解释器，编写包含中文的 `.bat` 必须同时满足以下 **四条铁律**：
  1. **严禁 UTF-8 BOM (`\xef\xbb\xbf`)**：若编辑器带 BOM 保存，`cmd.exe` 会把前 3 字节当成命令名前缀导致 `@echo off` 报错，紧接着 `chcp 65001` 失效引发后续中文乱码。
  2. **100% 纯正 CRLF (`\r\n`) 换行符**：切换 `chcp 65001 >nul`（UTF-8 多字节字符集）后，如果文件使用 Unix `LF (\n)` 换行，`cmd.exe` 在跳转标签或读取下一行时字节计数错位，会把中文字符劈成两半导致吞命令闪退！
  3. **零圆括号复合块（严禁 `if (...) else (...)`）**：在 `if exist "..." ( echo ... )` 块内，一旦路径或中文提示里出现半角括号 `(2.59 GB)` 或环境变量含特殊字符，预解析器直接语法崩溃。**必须 100% 写成扁平单行 `if ... goto :label` 跳转结构！**
  4. **始终用 Python 二进制模式生成 `.bat`**：
     ```python
     payload = "\r\n".join(lines).encode("utf-8")
     assert not payload.startswith(b"\xef\xbb\xbf")
     assert b"\n" not in payload.replace(b"\r\n", b"")
     open("install_script.bat", "wb").write(payload)
     ```

---

### 深坑 3：Android 14 / Quest OS 安装失败与签名覆盖冲突

- **`INSTALL_PARSE_FAILED_NO_CERTIFICATES`**：目标 APK 的 `targetSdk >= 30`（如 Unity 6 默认 `targetSdk = 34`），但工具只打了旧版 JAR `jarsigner` v1 签名。**解法**：使用本工具包的 `apk_v2_v3_signer.py`，同时写入 v1 + v2 + v3 签名块及 4096B Verity 填充。
- **`INSTALL_PARSE_FAILED_MANIFEST_MALFORMED` / `Failed to extract native libraries`**：修改 APK 时误用压缩模式（`ZIP_DEFLATED`）写入了 `resources.arsc` 或未做 4 字节对齐。**解法**：保持原条目压缩方式（`resources.arsc` 与未压缩 `.so`/`data.unity3d` 必须 `ZIP_STORED` 且数据偏移 `% 4 == 0`）。
- **`INSTALL_FAILED_UPDATE_INCOMPATIBLE`**：头显里已装有正版/原版签名的同名包，Android 禁止不同证书直接 `adb install -r` 覆盖。**解法**：安装脚本先尝试 `adb install -r`，若返回非零错误码，自动提示并执行 `adb uninstall <pkg>` 后再执行全新 `adb install`（注意提醒玩家如需要可先通过 `adb pull /sdcard/Android/data/<pkg>/` 备份存档）。

---

### 深坑 4：可变字体失效、`SerializedFile` 16 字节对齐与自定义分包 `4 GiB` 溢出

1. **直接塞入 `NotoSansSC-VF.ttf` 后字重极细或乱码**：切记先经 `chinese_sdf_font.py`（内部调用 `fontTools.varLib.instancer`）固化为单字重静态 TrueType，切勿直接将未实例化的 VF 塞进 `Font.m_FontData`。
2. **`SerializedFile` 重建后贴图/着色器花屏**：部分 Unity 资产对象要求 16 字节对齐而非默认 8 字节对齐，重建时务必检查原对象的 `orig_byte_start % 16 == 0` 并按原粒度补齐。
3. **超过 4 GiB 的 `uint32` 容器偏移溢出**：修改大型分包（如 `.hdog`）时，若目录表采用 32 位无符号整数 `<II` 记录偏移，必须在写目录前断言 `assert dir_offset <= 0xFFFFFFFF`。

---

## 九、实战案例复盘：H3VR2 (Unity 6 + Quest) 完整命令实录

在 **《Hot Dogs, Horseshoes & Hand Grenades 2》(`com.rustltd.h3vr2`，Unity `6000.3.3f1`，IL2CPP v39，Meta Quest `targetSdk=34`)** 汉化工程中，我们运用本手册标准流程在无源码、无 Java/SDK 环境下一次性跑通全量构建：

### 9.1 项目数据规模一览
- **第 1 层（`I2Languages` 核心词库，`resources.assets` `PathID=1664`）**：提取并汉化 **792 条** 复合词条（涵盖 `WienRpedia` 香肠百科、枪械操作教学、基地升级与挑战）。
- **第 2 层（`UABP` 数据资产包，24 类 `Footlong.*` `ScriptableObject`）**：提取并汉化 **1,646 条** 武器、弹药、口径、导轨配件、烤肠兵档案与动态工单词条。
- **第 3 层（`UABR` 场景与 UI 包，扫描 2,514 个包命中 72 个 UI 包）**：精准过滤 `Localize` 与开发废案后，提取并汉化 **3,861 处** 硬编码 `TMP_Text` 界面文本。
- **总计汉化规模**：**6,299 处** 游戏文本全覆盖；动态 SDF 中文字库包含 **7,000+ 字形**（100% 译文字符零缺失）；2.59 GB 双 `.hdog` + APK 全量重打包与 v1/v2/v3 签名总耗时仅约 **25 秒**！

### 9.2 复现与日常维护标准命令集

```powershell
# 1. 从原版 APK 与 .hdog 提取全部三层语言词库（生成 extracted/*.json 与 *.csv）
python localization\extract_all.py

# 2. 对提取词条进行分片、校验标签完整性（使用通用工具箱脚本）
python .agents\skills\unity-apk-localize\scripts\shard_and_merge.py validate-tags `
  --input localization\zh-CN\uabp_content_strings.json --source-field en --target-field zh

# 3. 一键构建静态中文字体、注入 TMP_Settings (0xAC) 动态 SDF 回退链、重打包 .hdog 并完成 APK v1+v2+v3 签名
python localization\apply_translation.py

# 4. 运行端到端验证（检验 v2/v3 密码学签名、4B zipalign、aapt badging、7000+ 字形覆盖率及 2568 个 .hdog 条目完整性）
python localization\verify_build.py

# 5. 使用通用签名工具独立复核输出 APK 的 Android 14 签名合规性
python .agents\skills\unity-apk-localize\scripts\apk_v2_v3_signer.py verify `
  "Hot Dogs, Horseshoes Hand Grenades 2_zh-CN.apk"

# 6. 连接 Meta Quest 头显一键安装 APK 并推送 2.59 GB 汉化版 .hdog 扩展包
localization\install_to_quest.bat
```

---

*本手册与配套 `.agents/skills/unity-apk-localize` 工具链旨在帮助更多独立开发者与本地化团队跨越底层二进制与签名门槛，高效产出高质量的 Unity 游戏中文版本。*
