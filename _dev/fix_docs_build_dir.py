"""文档同步：prebuilt/ → build/；补「游戏来源」与随包 adb 的说明。"""
import io
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def sub(path, pairs, must=True):
    p = os.path.join(ROOT, path)
    s = io.open(p, encoding="utf-8").read()
    for old, new in pairs:
        if old not in s:
            if must:
                print(f"  ✗ {path}: 没找到 -> {old.splitlines()[0][:60]}")
            continue
        s = s.replace(old, new, 1)
    io.open(p, "w", encoding="utf-8", newline="").write(s)
    print(f"  ✓ {path}")


print("README.md")
sub("README.md", [
    ("运行时层的 `.so` 是**预编译好放在仓库里**的（`scotland2-zh/prebuilt/`），玩家不需要 NDK。",
     "运行时层的 `.so` 是**编译好放在仓库里**的（`scotland2-zh/build/`，就一份，发布包直接带它），"
     "玩家不需要 NDK。"),
    ("│  ├─ prebuilt/                ★ 玩家用这个：libmain.so（代理）+ libh3vr2zh.so（mod）",
     "│  ├─ build/                   ★ 运行时层产物（工具只读这里，发布包也带它）\n"
     "│  │   ├─ proxy/libmain.so       libmain 代理（原版改名 libmain_orig.so）\n"
     "│  │   └─ libh3vr2zh.so          mod 本体"),
    ("游戏位置一般会自动认出：",
     "游戏位置一般会自动认出（「游戏来源」下拉里也可以手动指定）："),
    ("- 也可以点「浏览…」手动选择放着 `com.rustltd.h3vr2.apk` + `*.hdog` 的目录",
     "- 「已连接的一体机（adb）」：工具自带 `h3vr2zh/tools/adb/adb.exe`，不用自己装 platform-tools；\n"
     "  拉到的文件放在 `h3vr2zh/work/adb/<设备序列号>/`（约 2.6 GB，第一次要等）\n"
     "- 「Venture 模拟器」：列出 `%LOCALAPPDATA%\\Venture\\games\\com.rustltd.h3vr2` 下的版本，选一个\n"
     "- 「本地 APK / 文件夹」：直接挑 `com.rustltd.h3vr2.apk`，或点「浏览…」选放着 APK + `*.hdog` 的目录\n"
     "- adb 找不到或有多个版本时，点「adb 设置…」手动指定 `adb.exe`，路径记在 `h3vr2zh/data/config.json`"),
    ("# 记得同步到 prebuilt/（GUI 的「重建运行时层」会自动做）",
     "# 产物直接落在 build/，不用再同步（GUI 的「重建运行时层」也是原地 strip）"),
])

print("h3vr2zh/README.md")
sub("h3vr2zh/README.md", [
    ("- **Quest 头显**：装好 adb、USB 连头显并允许调试，工具会自动 `adb pull` 出来再装回去\n"
     "- 也可以点「浏览…」自己选一个放着 `com.rustltd.h3vr2.apk` + `*.hdog` 的文件夹",
     "- **Quest 头显**：USB 连头显并允许调试，选「已连接的一体机（adb）」即可 `adb pull`。"
     "工具自带 `tools/adb/adb.exe`，不用自己装 platform-tools\n"
     "- **Venture 模拟器**：选「Venture 模拟器」会列出装好的版本让你挑\n"
     "- **本地 APK / 文件夹**：选「本地 APK / 文件夹」直接挑 `com.rustltd.h3vr2.apk`，"
     "或点「浏览…」选放着 APK + `*.hdog` 的文件夹\n"
     "- adb 没装/装了多个：点「adb 设置…」手动指定 `adb.exe`，会记进 `data/config.json`"),
    ("运行时层的 `.so` 和市场版一起发布在 `scotland2-zh/prebuilt/`，**玩家不需要装 NDK**；",
     "运行时层的 `.so` 就在 `scotland2-zh/build/`（工具只读这一份，发布包也直接带它），**玩家不需要装 NDK**；"),
])

print("scotland2-zh/README.md")
sub("scotland2-zh/README.md", [
    ("adb push libh3vr2zh.so        /sdcard/ModData/com.rustltd.h3vr2/Mods/",
     "# 产物在 build/（libh3vr2zh.so）与 build/proxy/libmain.so，工具和发布包都只认这一份\n"
     "adb push build/libh3vr2zh.so  /sdcard/ModData/com.rustltd.h3vr2/Mods/"),
])
