"""运行时层（libh3vr2zh.so + libmain 代理）的就绪检查与词表部署。

发行版不再需要玩家装 NDK：编译产物就放在 `scotland2-zh/build/`（`libh3vr2zh.so`
与 `proxy/libmain.so`），发布包和仓库都直接带这一份，不再另存 `prebuilt/`。
`.so` 里不再编词表 —— 文本与规则都从
`sdcard/Android/data/com.rustltd.h3vr2/files/zh-CN.json` 读，所以改文案只要换 JSON。

开发机想重编 .so 时：`bash scotland2-zh/build_ndk.sh`（需要 NDK），或让 GUI 的
「重建运行时层」按钮跑一次。
"""
import json
import os
import shutil
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
PKG_ROOT = os.path.dirname(HERE)
ROOT = os.path.dirname(PKG_ROOT)
RT_DIR = os.path.join(ROOT, "scotland2-zh")
BUILD_DIR = os.path.join(RT_DIR, "build")
BUILD_SCRIPT = os.path.join(RT_DIR, "build_ndk.sh")
DICT_JSON = os.path.join(RT_DIR, "translations", "zh-CN.json")
PATTERNS_JSON = os.path.join(PKG_ROOT, "data", "patterns.json")
DICT_NAME = "zh-CN.json"


def artifacts():
    return (os.path.join(BUILD_DIR, "proxy", "libmain.so"),
            os.path.join(BUILD_DIR, "libh3vr2zh.so"))


def have_artifacts():
    return all(os.path.exists(p) for p in artifacts())


def ensure_artifacts(log=print):
    """运行时层产物必须已经躺在 scotland2-zh/build/ 里（发布包自带）。"""
    if have_artifacts():
        return artifacts()
    proxy, so = artifacts()
    missing = [p for p in (proxy, so) if not os.path.exists(p)]
    listing = "\n  ".join(os.path.relpath(p, ROOT) for p in missing)
    raise FileNotFoundError(
        "缺少运行时层产物：\n  " + listing +
        "\n发布包应该带着它们；被删了就重新解压，或者开发机上跑 bash scotland2-zh/build_ndk.sh。")


def write_runtime_dict(tm, log=print):
    """把词表 + 规则写成一个 JSON（运行时从这里读，改文案不用重编 .so）。"""
    strings = {k.strip(): v for k, v in tm.strings.items() if k.strip() and v}
    patterns = []
    if os.path.exists(PATTERNS_JSON):
        try:
            patterns = json.load(open(PATTERNS_JSON, encoding="utf-8")).get("patterns", [])
        except Exception as e:
            log(f"  [warn] 读取 {PATTERNS_JSON} 失败：{e}")
    bundle = {"strings": strings, "patterns": patterns}
    os.makedirs(os.path.dirname(DICT_JSON), exist_ok=True)
    with open(DICT_JSON, "w", encoding="utf-8") as f:
        json.dump(bundle, f, ensure_ascii=False, indent=1)
    log(f"  运行时词表：{len(strings)} 条 + 规则 {len(patterns)} 条 → {os.path.relpath(DICT_JSON, ROOT)}")
    return DICT_JSON


def venture_dict_targets():
    """Venture 里每个用户目录下的 /sdcard/Android/data/<包名>/files/。"""
    base = os.path.join(os.environ.get("LOCALAPPDATA", ""), "Venture", "data", "users")
    out = []
    if not os.path.isdir(base):
        return out
    for uid in os.listdir(base):
        d = os.path.join(base, uid, "com.rustltd.h3vr2", "external-data", "files")
        if os.path.isdir(d):
            out.append(os.path.join(d, DICT_NAME))
    return out


def deploy_dict(log=print):
    """把 zh-CN.json 拷到游戏可读的位置（Venture 模拟器；真机用 adb push）。"""
    if not os.path.exists(DICT_JSON):
        raise FileNotFoundError(f"还没有生成 {DICT_JSON}")
    copied = []
    for dst in venture_dict_targets():
        shutil.copy2(DICT_JSON, dst)
        copied.append(dst)
        log(f"  词表 -> {dst}")
    if not copied:
        log("  [warn] 没找到 Venture 的用户目录，词表没部署（真机请 adb push 到 "
            "/sdcard/Android/data/com.rustltd.h3vr2/files/）")
    return copied


def _newest_source_mtime():
    newest = 0.0
    for base, _dirs, files in os.walk(RT_DIR):
        if os.path.basename(base) in ("build", "build-cmake", "third_party", ".git"):
            continue
        for fn in files:
            if fn.endswith((".c", ".cc", ".cpp", ".h", ".hpp", ".txt", ".sh")):
                try:
                    newest = max(newest, os.path.getmtime(os.path.join(base, fn)))
                except OSError:
                    pass
    return newest


def needs_rebuild():
    """只有开发机改过 C++ 源码才需要重编（词表已经外置，不再触发重编）。"""
    proxy, so = artifacts()
    if not (os.path.exists(proxy) and os.path.exists(so)):
        return True          # 缺产物：开发机上重建一次；玩家机上重建会失败并走提示分支
    return _newest_source_mtime() > os.path.getmtime(so)


def rebuild(log=print, strip=True, timeout=1800):
    """跑 build_ndk.sh（需要 NDK）；产物直接落在 build/，不再另存副本。"""
    if not os.path.exists(BUILD_SCRIPT):
        raise FileNotFoundError(f"缺少 {BUILD_SCRIPT}")
    log("  重建运行时层（NDK，约 1～2 分钟）…")
    proc = subprocess.run(["bash", BUILD_SCRIPT], cwd=RT_DIR, capture_output=True,
                          text=True, timeout=timeout, encoding="utf-8", errors="replace")
    tail = "\n".join((proc.stdout or "").strip().splitlines()[-4:])
    if proc.returncode != 0:
        err = "\n".join((proc.stderr or "").strip().splitlines()[-8:])
        raise RuntimeError(f"build_ndk.sh 失败（exit {proc.returncode}）\n{tail}\n{err}")
    if tail:
        log("  " + tail.replace("\n", "\n  "))
    proxy, so = artifacts()
    if strip and os.path.exists(so):
        ndk = os.path.join(os.path.expanduser("~"), "AppData", "Local", "Android", "ndk")
        if os.path.isdir(ndk):
            for name in sorted(os.listdir(ndk), reverse=True):
                cand = os.path.join(ndk, name, "toolchains", "llvm", "prebuilt",
                                    "windows-x86_64", "bin", "llvm-strip.exe")
                if os.path.exists(cand):
                    subprocess.run([cand, "--strip-unneeded", so], check=False)
                    break
    if not os.path.exists(so):
        raise RuntimeError("build_ndk.sh 跑完却没有 libh3vr2zh.so")
    log(f"  ✓ 运行时层就绪：代理 {os.path.getsize(proxy):,} B / mod {os.path.getsize(so):,} B")
    log(f"  产物在 {os.path.relpath(BUILD_DIR, ROOT)}（随仓库与发布包一起分发，玩家不需要 NDK）")
    return True