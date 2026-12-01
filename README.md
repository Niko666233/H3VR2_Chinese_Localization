# H3VR2 简体中文本地化

`Hot Dogs, Horseshoes & Hand Grenades 2`（包名 `com.rustltd.h3vr2`，Unity 6 + IL2CPP + arm64）的
简体中文补丁工程：一个**在你自己的机器上、用你自己已购买的游戏**生成中文补丁的工具。

仓库里**不包含任何游戏文件**，也没有打过补丁的 APK —— 补丁由工具从原版游戏现场生成。

---

## 一、两层架构

补丁由两层组成，缺一层都会掉文本：

| 层 | 内容 | 载体 | 什么时候要重新生成 |
| :--- | :--- | :--- | :--- |
| **静态层** | TMP 字体注入（霞鹜文楷）、I2 语言表、预制体/UI 文本、`global-metadata.dat` 字面量 | 改写 APK + `.hdog` 数据包 | 游戏更新，或换了字体 |
| **运行时层** | 预编译 `libh3vr2zh.so` + 外置词表 `zh-CN.json` | `lib/arm64-v8a/` 两个 `.so` + 一个 JSON | 只有改 C++ 才需要；**改文案只换 JSON** |

为什么必须两层：一部分文本（存档卡片、ChipR 面板、游戏内键盘等）序列化在预制体字段里，
不会经过 `TMP_Text.set_text`，只能静态改；另一部分是运行时拼出来的（`100 MONEY`、`Slot {0}`、
WienRpedia 分类计数），只能靠运行时钩子。

运行时层的 `.so` 是**编译好放在仓库里**的（`scotland2-zh/build/`，就一份，发布包直接带它），玩家不需要 NDK。

---

## 二、目录结构

```
H3VR2_Chinese_Localization/
├─ 启动.bat / start.bat        ← 玩家双击这个
├─ README.md                   本文件
├─ CHANGELOG.md                版本记录（英文）
│
├─ h3vr2zh/                    静态补丁工具（Python，纯标准库）
│  ├─ 启动.bat / start.bat      GUI 入口
│  ├─ README.md                工具详细说明（玩家向）
│  ├─ data/                    词库与素材：tm.json / patterns.json / zh-CN.ttf / 字体许可 / 签名密钥
│  └─ h3vr2zh/                 代码
│     ├─ scan.py               提取文本（APK 的 I2 + .hdog 的资产/UI/自定义字段）
│     ├─ build.py              生成补丁（字体注入、文本替换、字面量替换、签名）
│     ├─ font.py               字体子集化与字体度量（保留游戏 FaceInfo）
│     ├─ literals.py           global-metadata 字面量等长替换
│     ├─ verify.py             端到端校验（签名 / 字体 / I2 / 结构对照）
│     ├─ install.py            装进 Venture 或头显、按校验和去重备份、还原
│     ├─ runtime.py            运行时层就绪检查、词表 JSON 生成与部署
│     ├─ proof.py              校对窗口（实时搜索 / 逐行自动保存 / 批量替换 / 漏译导入）
│     ├─ gui.py                GUI 主窗口
│     └─ unity.py game.py tm.py …  底层读写与词库
│
├─ scotland2-zh/               运行时覆盖层（C++ / NDK 交叉编译到 arm64-v8a）
│  ├─ build/                   ★ 运行时层产物（工具只读这里，发布包也带它）
│  │   ├─ proxy/libmain.so       libmain 代理（原版改名 libmain_orig.so）
│  │   └─ libh3vr2zh.so          mod 本体
│  ├─ translations/zh-CN.json  ★ 外置词表 + 规则（改文案只动这里）
│  ├─ proxy/proxy.cpp          libmain 代理：转发原版 JNI_OnLoad，再拉我们的 mod
│  ├─ src/
│  │  ├─ main.cpp              钩子安装、词表/规则加载、翻译逻辑
│  │  ├─ dict.cpp/.h           词表 JSON 解析（strings + patterns 两种格式都认）
│  │  ├─ il2cpp.cpp/.h         il2cpp 运行时解析（按类名/方法名找，不写死 RVA）
│  │  ├─ flamingo.cpp/.h       内联 hook（flamingo 的 C API 薄封装）
│  │  └─ log.cpp/.h            写 zh-cn.log
│  ├─ CMakeLists.txt           构建定义（NDK 工具链）
│  └─ build_ndk.sh             一把梭：CMake 配置 + Ninja 构建 + 输出到 build/
│
├─ third_party/                构建运行时层用的第三方源码/预编译库（不入库）
├─ dist/                       发布包产物（不入库）
└─ _dev/                       开发期一次性脚本（打包、探针、对照检查等）
```

---

## 三、玩家：三步

1. 解压发布包（或克隆仓库）到任意**非中文路径**，磁盘留出 **6 GB** 空闲。
2. 双击根目录的 **`启动.bat`**（乱码就双击 `start.bat`）。需要 Python 3.8+。
3. 依次点：

   | 按钮 | 作用 | 耗时 |
   | :--- | :--- | :--- |
   | ① 提取文本 | 从你自己的游戏里读出全部文本 | ~10 秒 |
   | ② 生成补丁 | 打包中文 APK + 中文数据包（**默认含运行时层**） | ~30 秒～几分钟 |
   | ③ 安装 | 写回游戏目录（自动、按校验和去重备份） | ~1 分钟 |
   | ④ 校验 | 验签 / 验字体 / 验文本 / 结构对照 | ~15 秒 |
   | 还原原版 | 从 `out/backup/` 恢复 | ~1 分钟 |

游戏位置一般会自动认出（「游戏来源」下拉里也可以手动指定）：

- **Venture 模拟器**：默认 `%LOCALAPPDATA%\Venture\games\com.rustltd.h3vr2\<版本号>\`。
  目录改过也能找到——按顺序读 `Venture\settings.json` 的 `gamesDirectory`（Venture 里改游戏目录就写在这）、
  注册表 `HKCU\Software\Venture` 的安装位置、环境变量 `VENTURE_GAMES_DIR`，最后才退到默认位置
- **Quest 头显**：装好 adb、USB 连接并允许调试，工具会 `adb pull` → 改 → `adb push`
- 「已连接的一体机（adb）」：工具自带 `h3vr2zh/tools/adb/adb.exe`，不用自己装 platform-tools；
  拉到的文件放在 `h3vr2zh/work/adb/<设备序列号>/`（约 2.6 GB，第一次要等）
- 「Venture 模拟器」：列出 `%LOCALAPPDATA%\Venture\games\com.rustltd.h3vr2` 下的版本，选一个
- 「本地 APK / 文件夹」：直接挑 `com.rustltd.h3vr2.apk`，或点「浏览…」选放着 APK + `*.hdog` 的目录
- adb 找不到或有多个版本时，点「adb 设置…」手动指定 `adb.exe`，路径记在 `h3vr2zh/data/config.json`
- 上次用过的游戏目录也会记在同一个 `config.json`，下次开工具直接沿用（目录没了才重新检测）

**换字体**：GUI 的「中文字体」下拉框可选系统里任何中文字体（第一次会 `pip install fontTools` 做子集化）；
默认「内置」是预编译的**霞鹜文楷 LXGW WenKai**（SIL OFL 1.1，许可见 `h3vr2zh/data/FONT-LICENSE-OFL.txt`）。

**校对文本**：点 GUI 里的「校对文本…」——按层列出所有词条、实时搜索、逐行自动保存、
批量替换（如 `Remington → 雷明顿`）、以及把游戏日志里漏翻的串一键补进词库。

---

## 四、维护者：命令行

```powershell
cd h3vr2zh

python -m h3vr2zh.cli scan    --game "out/backup/<快照>" --out ../work   # 提取全部文本
python -m h3vr2zh.cli build   --game "out/backup/<快照>" --runtime       # 生成补丁（含运行时层）
python -m h3vr2zh.cli verify  --deep --extracted ../work/extracted.json  # 必须 --deep
python -m h3vr2zh.cli install                                            # 装进游戏
python -m h3vr2zh.cli restore                                            # 回滚

python -m h3vr2zh.cli report  --extracted ../work/extracted.json         # 覆盖率报告
python -m h3vr2zh.cli list-fonts                                         # 可用的系统中文字体
```

几点约定：

- `build` 发现输入已是汉化版时，会自动改用 `out/backup/` 里最新的**未汉化**快照；都没有才报错。
- `install` 按 md5 与已有备份比对，一致就跳过（省下 2.6 GB），且不会把我们自己的产物当原版备份。
- `--no-hdog` 只出 APK（静态层不带数据包），用于快速迭代，**不适合当发行版**：预制体文本会掉。
- `build --out X` 的产物 `install` 不认（它读 `out/obb`）。

### 词表与规则（改文案不用重编 .so）

运行时从 `/sdcard/Android/data/com.rustltd.h3vr2/files/zh-CN.json` 读取，格式：

```json
{
  "strings": { "Goodbye": "再见", "MONEY": "资金" },
  "patterns": [
    { "re": "^Slot ([0-9]+)$", "zh": "存档槽 $1" },
    { "re": "^([0-9][0-9,.:%]*) ([A-Za-z]+);?$", "zh": "$1 {t:$2}" }
  ]
}
```

- `$1..$9` = 正则捕获组；
- `{t:$1}` / `{t:WORD}` = 把这一组（或这个词）拿去 `strings` 里查，查不到这条规则就不命中；
- 规则源文件在 `h3vr2zh/data/patterns.json`，词条在 `h3vr2zh/data/tm.json`；
- 工具在 `build`/`install` 时会自动把这些合并生成 `scotland2-zh/translations/zh-CN.json` 并部署到游戏目录；
  真机手动更新就 `adb push zh-CN.json /sdcard/Android/data/com.rustltd.h3vr2/files/`。

⚠️ 老版本 `.so` 只认扁平 JSON；**换格式后 `.so` 与 JSON 必须同版本发布**。

---

## 五、运行时层是怎么工作的（scotland2-zh）

没有用 Scotland2 本体，而是**自己写了一个 `libmain.so` 代理**（少一层依赖，也不被 Beat Saber 那套路径约定绑架）：

1. 游戏的 `GameActivity` 加载 `libmain.so` → 代理的 `JNI_OnLoad` 先转发给原版（原名保存为 `libmain_orig.so`）；
2. 代理另起线程，等 `il2cpp_domain_get()` 可用（靠读 `/proc/self/maps` 判断，带 10 秒缓冲，
   避免在 il2cpp 初始化期间调用导致崩溃）；
3. `dlopen("libh3vr2zh.so")`，依次调用 `setup` / `load` / `late_load`；
4. `late_load` 里读取词表 JSON、按名字解析 `TMP_Text.set_text`、`TMP_Text.SetText`、`UI.Text.set_text` 并挂钩子；
5. 钩子里：命中词表才新建字符串；已是中文就放行；单字符（键盘键帽 `T`）一律不动；
   未命中的串写进 `zh-cn.log`，供「校对窗口 → 游戏里漏掉的」页导入。

日志：`/sdcard/Android/data/com.rustltd.h3vr2/files/zh-cn.log`
（Venture 里映射到 `%LOCALAPPDATA%\Venture\data\users\<uid>\com.rustltd.h3vr2\external-data\files\`）。

### 重新编译运行时层（只有改 C++ 才需要）

```bash
# 需要 Android NDK r27c；CMake/Ninja 用 Visual Studio 自带的即可
bash scotland2-zh/build_ndk.sh
# 产物：scotland2-zh/build/libh3vr2zh.so + build/proxy/libmain.so
# 产物直接落在 build/，不用再同步（GUI 的「重建运行时层」也是原地 strip）
```

第三方依赖放在 `third_party/`（flamingo 源码、capstone 静态库、fmt 头文件），不入库。

---

## 六、测试范围与已知问题

**目前只在 Venture 模拟器上验证过**（游戏启动、菜单/存档界面、NPC 对话、WienRpedia 正文、ChipR、
LED 走马灯、VendOS、回收站、存档卡片、游戏内键盘均正常）。
**尚未在 Quest 头显实机上测试安装与运行**，头显首次使用前请先确认 `restore` 能退回原版。

已知问题：

- **WienRpedia 右侧注释显示成词条路径**（如 `[1] WienRpedia/Definitions/shotshell`）：游戏本体只随包了
  22 条 `Definitions/*` 词条，正文引用的 `shot` / `gauge` / `shotshell` 并不存在，属原版数据缺口。
- **手腕菜单奖励行的 `MONEY` 仍为英文**（形如 `100 MONEY;`），其余奖励标签已中文。
- 极少数文本烘焙在贴图/位图里，无法翻译。

更细的工具说明、字段级注意事项见 [`h3vr2zh/README.md`](h3vr2zh/README.md)。

---

## 七、许可与致谢

- 内置字体 **霞鹜文楷 LXGW WenKai**：SIL Open Font License 1.1（`h3vr2zh/data/FONT-LICENSE-OFL.txt`），
  上游 https://github.com/lxgw/LxgwWenKai 。
- hook 框架：flamingo（Scotland2 生态）；反汇编辅助：capstone，均按其原始许可使用。
- 本工具只做文本替换与字体注入，不分发游戏本体；请自备正版游戏。
- 所有代码(以及文档)均由AI生成；译文由人类校对。
