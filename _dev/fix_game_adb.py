"""改 game.py：随包 adb、玩家自选 adb、按设备序列分目录拉取。可重复跑（幂等）。"""
import io
import os
import sys

P = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                 "h3vr2zh", "h3vr2zh", "game.py")

HEAD_OLD = '''支持三种来源：
  1. Venture 模拟器（默认 %LOCALAPPDATA%\\\\Venture\\\\games\\\\com.rustltd.h3vr2\\\\<version>）
  2. 已连接的头显（adb pull）
  3. 任意文件夹（用户自己把 com.rustltd.h3vr2.apk 与 *.hdog 放进去）
"""
import os
import re
import glob
import shutil
import struct
import subprocess

PKG = "com.rustltd.h3vr2"
APK_NAME = f"{PKG}.apk"
'''

HEAD_NEW = '''支持三种来源：
  1. Venture 模拟器（默认 %LOCALAPPDATA%\\\\Venture\\\\games\\\\com.rustltd.h3vr2\\\\<version>）
  2. 已连接的头显（adb pull）
  3. 任意文件夹 / 单独的 APK（用户自己挑）
"""
import json
import os
import re
import glob
import shutil
import struct
import subprocess

PKG = "com.rustltd.h3vr2"
APK_NAME = f"{PKG}.apk"

HERE = os.path.dirname(os.path.abspath(__file__))
PKG_ROOT = os.path.dirname(HERE)
CONFIG_JSON = os.path.join(PKG_ROOT, "data", "config.json")

# 随发布包附带的 adb（h3vr2zh/tools/adb/adb.exe），玩家不用自己装 platform-tools
BUNDLED_ADB = os.path.join(PKG_ROOT, "tools", "adb", "adb.exe")
'''

ADB_BLOCK_ANCHOR = 'def adb_path():'

ADB_NEW = '''# ---------------------------------------------------------------- 配置（玩家自选的 adb / 来源）

def load_config():
    try:
        with open(CONFIG_JSON, encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def save_config(**patch):
    cfg = load_config()
    cfg.update({k: v for k, v in patch.items() if v is not None})
    os.makedirs(os.path.dirname(CONFIG_JSON), exist_ok=True)
    with open(CONFIG_JSON, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=1)
    return cfg


def adb_candidates():
    """优先级：玩家指定的 > ADB 环境变量 > 随包附带 > 常见 SDK 位置 > PATH。"""
    seen = set()
    for p in (load_config().get("adb_path"),
              os.environ.get("ADB"),
              BUNDLED_ADB,
              os.path.join(_localappdata(), "Android", "Sdk", "platform-tools", "adb.exe"),
              os.path.join(_localappdata(), "Android", "platform-tools", "adb.exe"),
              r"C:\\platform-tools\\adb.exe",
              os.path.join(os.environ.get("ProgramFiles", ""), "platform-tools", "adb.exe"),
              os.path.join(os.environ.get("ProgramFiles(x86)", ""), "platform-tools", "adb.exe"),
              "adb"):
        if p and p not in seen:
            seen.add(p)
            yield p


def adb_version(path):
    """能跑就返回版本首行（如 `Android Debug Bridge version 1.0.41`），否则 None。"""
    if not path:
        return None
    try:
        r = subprocess.run([path, "version"], capture_output=True, text=True, timeout=15)
    except Exception:
        return None
    if r.returncode != 0:
        return None
    lines = (r.stdout or "").strip().splitlines()
    return lines[0].strip() if lines else "adb"


def adb_path():
    for p in adb_candidates():
        if adb_version(p):
            return p
    return None


def set_adb_path(path, log=print):
    """玩家手选 adb.exe：先验证能跑，再记进 data/config.json。"""
    path = os.path.abspath(os.path.expanduser(path.strip().strip('"')))
    ver = adb_version(path)
    if not ver:
        raise RuntimeError(f"这个文件跑不起来，可能不是 adb：{path}")
    save_config(adb_path=path)
    log(f"  ✓ 记下 adb：{path}（{ver}）")
    return path


def bundled_adb():
    return BUNDLED_ADB if os.path.exists(BUNDLED_ADB) else None


def adb_devices(adb):
    r = subprocess.run([adb, "devices"], capture_output=True, text=True, timeout=30)
    return [ln.split("\\t")[0] for ln in r.stdout.splitlines()[1:] if "\\tdevice" in ln]


def default_pull_dir(serial):
    safe = re.sub(r"[^0-9A-Za-z._-]", "_", serial or "device")
    return os.path.join(PKG_ROOT, "work", "adb", safe)


def pull_from_adb(dest_dir, adb=None, serial=None, log=print):
    """从已连接头显复制 APK 与 obb 里的 .hdog 到 dest_dir。"""
    adb = adb or adb_path()
    if not adb:
        raise RuntimeError("未找到 adb：点『adb 设置…』手动指定 adb.exe 的路径")
    devs = adb_devices(adb)
    if not devs:
        raise RuntimeError("没有检测到设备：请连接头显、在头显里允许 USB 调试，再试一次")
    if serial and serial in devs:
        devs = [serial]
    serial = devs[0]
    base = [adb, "-s", serial]
    log(f"  设备: {serial}")
    os.makedirs(dest_dir, exist_ok=True)
'''

PULL_TAIL_OLD = '''    r = subprocess.run([adb, "shell", "pm", "path", PKG], capture_output=True, text=True)'''
PULL_TAIL_NEW = '''    r = subprocess.run(base + ["shell", "pm", "path", PKG], capture_output=True, text=True, timeout=60)'''


def main():
    s = io.open(P, encoding="utf-8").read()
    changed = False

    if "BUNDLED_ADB" not in s:
        if HEAD_OLD not in s:
            sys.exit("头部锚点没匹配上，文件可能已经改过")
        s = s.replace(HEAD_OLD, HEAD_NEW, 1)
        changed = True

    if "def set_adb_path(" not in s:
        i = s.index(ADB_BLOCK_ANCHOR)
        # 从 def adb_path(): 起，删到 pull_from_adb 的开头（含原 adb_path / adb_devices / pull 头）
        j = s.index('    r = subprocess.run([adb, "shell", "pm", "path", PKG]', i)
        j = s.rindex("\n", 0, s.rindex("\n", 0, j)) + 1   # 保留 pull 里的注释行
        s = s[:i] + ADB_NEW + "\n\n" + s[j:]
        changed = True

    s = s.replace(PULL_TAIL_OLD, PULL_TAIL_NEW)
    s = s.replace('    subprocess.run([adb, "pull", apk_remote,',
                  '    subprocess.run(base + ["pull", apk_remote,')
    s = s.replace('    r = subprocess.run([adb, "shell", "ls", obb], capture_output=True, text=True)',
                  '    r = subprocess.run(base + ["shell", "ls", obb], capture_output=True, text=True, timeout=60)')
    s = s.replace('            subprocess.run([adb, "pull", f"{obb}/{name}",',
                  '            subprocess.run(base + ["pull", f"{obb}/{name}",')
    io.open(P, "w", encoding="utf-8", newline="").write(s)
    print("written:", P, "| changed:", changed)


if __name__ == "__main__":
    main()
