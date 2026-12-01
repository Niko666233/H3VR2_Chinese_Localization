这一版只修工具，游戏内文本与 0.1.2 相同（词表 2775 条 + 49 规则）。安装流程不变：解压 → `启动.bat` → 「② 生成补丁」→「③ 安装」。

## 修了什么

### 1. 「生成补丁」报错：`.so` 有两份，工具只认其中一份

以前编译产物先落在 `scotland2-zh/build/`，脚本再复制一份到 `scotland2-zh/prebuilt/`；**工具和 `build` 命令只读 `build/`，发布包却只带 `prebuilt/`** —— 所以玩家解压后点「② 生成补丁」直接报「缺少运行时层产物」。

更糟的是两份会悄悄不同步：0.1.2 的包里 `prebuilt/libmain.so` 还是 **0.1.1** 的旧代理。

现在 `prebuilt/` 删掉，`scotland2-zh/build/` 是唯一产物位置，仓库和发布包都直接带它：

```
scotland2-zh/build/proxy/libmain.so    libmain 代理
scotland2-zh/build/libh3vr2zh.so       mod 本体
```

### 2. 游戏来源可以手动选了

顶上新加一行 **「游戏来源」**：

| 选项 | 行为 |
| :--- | :--- |
| 自动检测（推荐） | 跟以前一样：当前目录 → Venture 模拟器 |
| 已连接的一体机（adb） | 用 adb 把头显里的 APK 与 `.hdog` 数据包拉到 `work/adb/<设备序列号>/`（约 2.6 GB，第一次要等），多台设备会弹窗让你选 |
| Venture 模拟器 | 列出 `%LOCALAPPDATA%\Venture\games\com.rustltd.h3vr2` 下装好的版本，多个版本弹窗选 |
| 本地 APK / 文件夹 | 直接挑 `com.rustltd.h3vr2.apk`；同目录没有 `.hdog` 会先问你要不要继续 |

### 3. 自带 adb，不用再折腾 PATH

`h3vr2zh/tools/adb/` 里随包带了 `adb.exe`（platform-tools **37.0.3**，Apache-2.0，附 `NOTICE.txt`），玩家不用装 platform-tools、也不用把目录塞进 PATH。

探测顺序：`data/config.json` 里记的 → `ADB` 环境变量 → **随包自带** → `%LOCALAPPDATA%\Android\Sdk\platform-tools` → `C:\platform-tools` → PATH。
想换别的版本就点 **「adb 设置…」** 手选 `adb.exe`（会先跑一次 `adb version` 验证），路径记进 `data/config.json`；「自检」里会显示当前用的是哪个。

### 4. Venture 装在别的盘也能找到

以前把游戏目录写死成 `%LOCALAPPDATA%\Venture\games`，把游戏放到 `D:\VentureGames` 的人工具就报「没找到游戏」。现在按顺序找：

1. `Venture\settings.json` 里的 `gamesDirectory`（Venture 设置里改游戏目录，写的就是这里）
2. 注册表 `HKCU\Software\Venture` 记的安装位置（便携版把 settings 放 exe 旁边也认）
3. 环境变量 `VENTURE_GAMES_DIR`
4. 默认位置 `%LOCALAPPDATA%\Venture\games`

多个版本按 APK 修改时间排，新的在前。上次用过的目录记进 `data/config.json`，下次开工具直接沿用；目录被删了才重新检测。「自检」里会写明这次是从哪儿读出来的。

### 5. 结算界面剩下的英文

- 「战役得分」下面 `Bunker 4 - Habs` 这种：新增 `Bunker N` / `Habs N` / 「设施 + 编号 - 房间」三条规则，整串翻成「地堡 4 - 居住区」；破折号是 `–` / `—` 也认（以前只认 ASCII `-`）。
- 「得分」下面 `Weather Bonus`、`Explorer`：这些是带 `<b>` 标签送进来的，整串查表查不到。现在 `<b>…</b>` 标签会被剥掉再查 → 天气奖励 / 探索者。
- 「转运中」下面的 `Destination: ` 只有去纯英文字母关卡名时才变中文（规则写的是 `[A-Za-z ]+`，遇到 `Bunker 2` 这种带数字的就失效）→ 改成任意关卡名，`Destination: Bunker 2 - Offices` → 目的地：地堡 2 - 办公区。

## 顺手修的

- 运行时层缺文件时给的是人话提示（列出缺哪个文件），不再是一串堆栈。
- 发布包里不再夹带开发机的 `data/config.json` 和 `work/` 扫描产物。

## 回滚

```
cd h3vr2zh
python -m h3vr2zh.cli restore
```
