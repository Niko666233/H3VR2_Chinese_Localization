"""定位 / 取回游戏本体文件（APK + .hdog 扩展包）。

支持三种来源：
  1. Venture 模拟器（默认 %LOCALAPPDATA%\\Venture\\games\\com.rustltd.h3vr2\\<version>）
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


def _localappdata():
    return os.environ.get("LOCALAPPDATA") or os.path.expanduser("~/AppData/Local")


def venture_dirs():
    root = os.path.join(_localappdata(), "Venture", "games", PKG)
    if not os.path.isdir(root):
        return []
    out = []
    for d in os.listdir(root):
        p = os.path.join(root, d)
        if os.path.isdir(p) and os.path.exists(os.path.join(p, APK_NAME)):
            out.append((d, p))
    out.sort(key=lambda x: (len(x[0]), x[0]), reverse=True)
    return [p for _, p in out]


def scan_dir(path):
    """返回 (apk_path, [hdog_path...])；找不到 APK 返回 (None, [])。"""
    apk = None
    for cand in (os.path.join(path, APK_NAME),
                 os.path.join(path, f"{PKG}.apk"),
                 os.path.join(path, "base.apk")):
        if os.path.exists(cand):
            apk = cand
            break
    if apk is None:
        hits = glob.glob(os.path.join(path, "*.apk"))
        if len(hits) == 1:
            apk = hits[0]
    hdogs = sorted(glob.glob(os.path.join(path, "*.hdog")))
    return apk, hdogs


def adb_path():
    for p in (os.environ.get("ADB"), r"C:\platform-tools\adb.exe", "adb"):
        if not p:
            continue
        try:
            subprocess.run([p, "version"], capture_output=True, check=True)
            return p
        except Exception:
            continue
    return None


def adb_devices(adb):
    r = subprocess.run([adb, "devices"], capture_output=True, text=True)
    return [ln.split("\t")[0] for ln in r.stdout.splitlines()[1:] if "\tdevice" in ln]


def pull_from_adb(dest_dir, adb=None, log=print):
    """从已连接头显复制 APK 与 obb 里的 .hdog 到 dest_dir。"""
    adb = adb or adb_path()
    if not adb:
        raise RuntimeError("未找到 adb（把 platform-tools 放到 C:\\platform-tools 或设置 ADB 环境变量）")
    devs = adb_devices(adb)
    if not devs:
        raise RuntimeError("没有检测到设备：请连接头显并在头显里允许 USB 调试")
    os.makedirs(dest_dir, exist_ok=True)

    # APK 路径
    r = subprocess.run([adb, "shell", "pm", "path", PKG], capture_output=True, text=True)
    apk_remote = None
    for ln in r.stdout.splitlines():
        if ln.startswith("package:"):
            apk_remote = ln.split(":", 1)[1].strip()
            break
    if not apk_remote:
        raise RuntimeError(f"头显里没有安装 {PKG}")
    log(f"  拉取 APK: {apk_remote}")
    subprocess.run([adb, "pull", apk_remote, os.path.join(dest_dir, APK_NAME)], check=True)

    # obb 目录（数据包）
    obb = f"/sdcard/Android/obb/{PKG}"
    r = subprocess.run([adb, "shell", "ls", obb], capture_output=True, text=True)
    for ln in r.stdout.splitlines():
        name = ln.strip()
        if name.endswith(".hdog"):
            log(f"  拉取数据包: {obb}/{name}（较大，请耐心等待）")
            subprocess.run([adb, "pull", f"{obb}/{name}", os.path.join(dest_dir, name)], check=True)
    apk, hdogs = scan_dir(dest_dir)
    return {"apk": apk, "hdogs": hdogs}


def locate(explicit=None, log=print):
    """按顺序尝试：显式目录 -> 当前目录 -> Venture -> adb 头显。"""
    candidates = []
    if explicit:
        candidates.append(explicit)
    candidates.append(os.getcwd())
    candidates.extend(venture_dirs())
    for c in candidates:
        apk, hdogs = scan_dir(c)
        if apk:
            return {"source": c, "apk": apk, "hdogs": hdogs}
    return {"source": None, "apk": None, "hdogs": []}


def hdog_read_directory(f):
    """读取 .hdog 目录表：头部 HDOG\\0，末尾 <II entry_count, dir_offset>。"""
    f.seek(0, 2)
    sz = f.tell()
    f.seek(sz - 8)
    cnt, doff = struct.unpack("<II", f.read(8))
    f.seek(doff)
    entries = []

    def read7():
        res, shift = 0, 0
        while True:
            b = f.read(1)[0]
            res |= (b & 0x7F) << shift
            if (b & 0x80) == 0:
                return res
            shift += 7

    for _ in range(cnt):
        off, ln = struct.unpack("<II", f.read(8))
        name = f.read(read7()).decode("utf-8")
        kind = f.read(4).decode("ascii")
        entries.append({"name": name, "kind": kind, "offset": off, "length": ln})
    return entries

def md5_file(path, chunk=8 << 20):
    """大文件也只用 8MB 缓冲慢慢读，别一次性读进内存。"""
    import hashlib
    h = hashlib.md5()
    with open(path, "rb") as f:
        while True:
            b = f.read(chunk)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def backup_dirs(backup_root):
    """out/backup/<时间戳>/，新的在前。"""
    if not os.path.isdir(backup_root):
        return []
    subs = [os.path.join(backup_root, d) for d in os.listdir(backup_root)
            if os.path.isdir(os.path.join(backup_root, d))]
    subs.sort(key=lambda d: os.path.getmtime(d), reverse=True)
    return subs


def find_in_backups(backup_root, name, digest):
    """在所有备份里找同名同 md5 的文件，返回它的路径或 None。"""
    for d in backup_dirs(backup_root):
        cand = os.path.join(d, name)
        if os.path.exists(cand) and os.path.getsize(cand) > 0:
            try:
                if md5_file(cand) == digest:
                    return cand
            except OSError:
                continue
    return None
