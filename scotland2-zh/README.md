# H3VR2 简中运行时覆盖层（Scotland2 + flamingo）

在 **不动游戏资源包** 的前提下，把 `TMPro.TMP_Text.set_text` / `SetText` / `UGUI.Text.set_text`
收到的英文换成中文。目的是解决静态补丁覆盖不到的那一类文本：

- 代码里拼出来的 UI（存档卡片的 `Playtime: `、`Level: {0}`）
- NPC 对话（`SosigNPCConversation.DialogNode` 存在管理引用块里，静态改会崩）
- 以后游戏更新新增的界面文本（只改词表，不用重新打包 2.6 GB）

## 状态

**已用 NDK r27c 编译通过**（2026-11-27）：

```
build/libh3vr2zh.so   981,248 字节
ELF64 / AArch64       NEEDED: liblog libdl libandroid libm libc（无第三方依赖）
导出：setup / load / late_load（T = 全局符号）
```

**已改为自写 libmain 代理，不再需要 Scotland2 本体**（2026-11-27）：

- `build/libh3vr2zh.so` 2.1 MB（flamingo + capstone 静态链入，词表编进 .so）
- `build/proxy/libmain.so` 369 KB（JNI_OnLoad 转发给 libmain_orig.so，等 il2cpp 就绪后 dlopen 我们的 mod）
- 一键打包：`python -m h3vr2zh.cli build --runtime` —— 会把 APK 里的 `libmain.so` 换成代理、
  原版存为 `libmain_orig.so`、并加进 `libh3vr2zh.so`，然后正常签名。

**尚未上机验证**：第一次启动如果黑屏/闪退，说明代理转发有问题，`restore` 回原版即可。

编译需要：

1. Android NDK r27c（已装：`%LOCALAPPDATA%\Android\ndk\android-ndk-r27c`）
2. CMake 3.22+、Ninja（用 Visual Studio 自带的即可）
3. 一键编译：`bash build_ndk.sh`

## 编译

```powershell
# Windows（NDK 路径按自己的改）
.\build.ps1 -Ndk "C:\Android\ndk\26.1.10909125"
# 产物：build/libh3vr2zh.so
```

## 安装到 Quest

前置：**游戏 APK 必须已经装好 Scotland2 的 libmain 代理**（Scotland2 是 LibProxyMain 式加载器，
它需要替换/代理游戏自己的 `libmain.so` 才会在 `dlopen` 时去拉 `libsl2.so`）。这一步和我们做汉化
补丁是同一类操作：改的是玩家自己那份 APK，不涉及分发整包。

```bash
adb push libsl2.so            /sdcard/ModData/com.rustltd.h3vr2/Modloader/libsl2.so
# 产物在 build/（libh3vr2zh.so）与 build/proxy/libmain.so，工具和发布包都只认这一份
adb push build/libh3vr2zh.so  /sdcard/ModData/com.rustltd.h3vr2/Mods/
adb push translations/zh-CN.json /sdcard/ModData/com.rustltd.h3vr2/zh-CN.json
```

进游戏后看 `/sdcard/ModData/com.rustltd.h3vr2/zh-cn.log`：

- `词表 ...：2096 条` → 词表读到
- `文本钩子：已安装` → 钩上了；若是 `全部失败`，说明类名/方法名解析不到，见下

## 关键设计（为什么这样写）

| 决定 | 原因 |
|---|---|
| 方法用 **名字** 解析（`il2cpp_class_from_name` + `il2cpp_class_get_method_from_name`），不写 RVA | fuchcar 的 h3vr2-infinite-ammo 用 RVA，游戏一更新（`20261115D` → 新版）全部失效；按名字解析跟版本无关 |
| 只 hook setter，不逐帧扫描 | set_text 是唯一的写入口；逐帧遍历 TMP 组件在 VR 里帧预算扛不住 |
| 命中词表才 `il2cpp_string_new` | 未命中的文本零分配，避免 GC 压力 |
| 含 CJK 的目标串直接放行 | 防止把已经汉化好的文本再套一次（静态补丁与运行时层共存时必要） |
| 词表放 `/sdcard` 而不是塞进 .so | 改翻译不用重编、不用重推 APK |
| 词表是扁平 `{"en": "zh"}` | 运行时只有字符串，没有对象上下文；静态补丁那套按 pathID 的覆盖键在这里没有意义 |

## 已知风险 / 待验证

1. **TMP_Text.set_text 是否被调用**：TMP 里 `text` 是属性；有些 UI 走 `SetText(char[], int, int)`
   重载。目前 hook 了 `set_text(string)` 与 `SetText(string)` 两个一参重载，若日志显示钩子装上但
   文本没变，优先怀疑调的是别的重载（把找到的 `MethodInfo` 名字打日志再补）。
2. **内联**：IL2CPP 可能把属性 setter 内联进调用方（尤其同一程序集内）。TMP 的 setter 在
   `Unity.TextMeshPro` 里、调用方在 `Assembly-CSharp`，跨程序集一般不内联。
3. **flamingo 导出名**：不链接 flamingo，运行时用 `dlsym(RTLD_DEFAULT)` 按候选名找
   （`flamingo_install_hook` / `install_hook` / mangled 名）；命中哪个会打印在 `zh-cn.log` 的
   `flamingo 符号命中：…` / `flamingo 命中符号：…` 两行里。一个都没命中时钩子装不上但游戏不受影响，
   这时去看 `libs/flamingo/include/flamingo.h` 的 `INSTALL_HOOK*` 宏展开成什么，补进候选表即可。
4. **首次启动**：`late_load` 在第一次 `DestroyObjectHighLevel` 时执行（Scotland2 的时机），
   此时 il2cpp 已初始化，可以安全取类与方法。

## 和静态补丁的关系

两者可以叠加：静态补丁负责资源里的文本 + 字体 + IL2CPP 字面量；本层负责运行时拼出来的文本。
**字体仍然是静态补丁负责的**（把中文字体塞进 APK 的 Font 资产），运行时层不解决字形问题。