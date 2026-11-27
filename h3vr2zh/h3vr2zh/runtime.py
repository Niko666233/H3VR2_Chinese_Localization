"""运行时层（libh3vr2zh.so + libmain 代理）的就绪检查与词表部署。

发行版不再需要玩家装 NDK：仓库里带 `scotland2-zh/prebuilt/` 下预编译好的
`libmain.so`（代理）与 `libh3vr2zh.so`。`.so` 里不再编词表 —— 文本与规则都从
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
PREBUILT_DIR = os.path.join(RT_DIR, "prebuilt")
BUILD_SCRIPT = os.path.join(RT_DIR, "build_ndk.sh")
DICT_JSON = os.path.join(RT_DIR, "translations", "zh-CN.json")
PATTERNS_JSON = os.path.join(PKG_ROOT, "data", "patterns.json")
DICT_NAME = "zh-CN.json"


def artifacts():
    return (os.path.join(BUILD_DIR, "proxy", "libmain.so"),
            os.path.join(BUILD_DIR, "libh3vr2zh.so"))


def prebuilt():
    return (os.path.join(PREBUILT_DIR, "libmain.so"),
            os.path.join(PREBUILT_DIR, "libh3vr2zh.so"))


def have_artifacts():
    return all(os.path.exists(p) for p in artifacts())


def ensure_artifacts(log=print):
    """优先用 build/ 里的产物，其次用仓库自带的 prebuilt/，都没有就报清楚。"""
    if have_artifacts():
        return artifacts()
    pb = prebuilt()
    if all(os.path.exists(p) for p in pb):
        os.makedirs(os.path.join(BUILD_DIR, "proxy"), exist_ok=True)
        shutil.copy2(pb[0], os.path.join(BUILD_DIR, "proxy", "libmain.so"))
        shutil.copy2(pb[1], os.path.join(BUILD_DIR, "libh3vr2zh.so"))
        log(f"  使用仓库自带的预编译运行时层（{os.path.getsize(pb[1]):,} 字节）")
        return artifacts()
    raise FileNotFoundError(
        "缺少运行时层产物：既没有 scotland2-zh/build/，也没有 scotland2-zh/prebuilt/。"
        "开发机请先跑 bash scotland2-zh/build_ndk.sh。")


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
        if os.path.basename(base) in ("build", "build-cmake", "third_party", ".git", "prebuilt"):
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
        return not all(os.path.exists(p) for p in prebuilt())
    return _newest_source_mtime() > os.path.getmtime(so)


def rebuild(log=print, strip=True, timeout=1800):
    """跑 build_ndk.sh（需要 NDK），再把产物同步到 prebuilt/。"""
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
    os.makedirs(PREBUILT_DIR, exist_ok=True)
    shutil.copy2(proxy, os.path.join(PREBUILT_DIR, "libmain.so"))
    shutil.copy2(so, os.path.join(PREBUILT_DIR, "libh3vr2zh.so"))
    log(f"  ✓ 运行时层就绪：代理 {os.path.getsize(proxy):,} B / mod {os.path.getsize(so):,} B")
    log(f"  已同步到 {os.path.relpath(PREBUILT_DIR, ROOT)}（随仓库分发，玩家不需要 NDK）")
    return True