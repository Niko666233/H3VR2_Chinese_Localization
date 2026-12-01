"""定位 / 取回游戏本体文件（APK + .hdog 扩展包）。

支持三种来源：
  1. Venture 模拟器（默认 %LOCALAPPDATA%\\Venture\\games\\com.rustltd.h3vr2\\<version>）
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


def _localappdata():
    return os.environ.get("LOCALAPPDATA") or os.path.expanduser("~/AppData/Local")


# ---------------------------------------------------------------- Venture 游戏目录

def venture_install_dir():
    """注册表里记的 Venture 安装目录（HKCU\\Software\\Venture 的 InstallLocation）。"""
    try:
        import winreg
    except ImportError:
        return None
    for hive, key in ((winreg.HKEY_CURRENT_USER, r"Software\Venture"),
                      (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Venture"),
                      (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Venture")):
        try:
            with winreg.OpenKey(hive, key) as k:
                names = []
                i = 0
                while True:
                    try:
                        names.append(winreg.EnumValue(k, i)[0])
                        i += 1
                    except OSError:
                        break
                for name in names:
                    try:
                        val, _ = winreg.QueryValueEx(k, name)
                    except OSError:
                        continue
                    if isinstance(val, str) and val and os.path.isdir(val):
                        return val
        except OSError:
            continue
    return None


def venture_settings_files():
    """Venture 的 settings.json 候选：默认数据目录、漫游目录、安装目录（便携版）。"""
    out = [os.path.join(_localappdata(), "Venture", "settings.json")]
    roaming = os.environ.get("APPDATA")
    if roaming:
        out.append(os.path.join(roaming, "Venture", "settings.json"))
    inst = venture_install_dir()
    if inst:
        out.append(os.path.join(inst, "settings.json"))
        out.append(os.path.join(os.path.dirname(inst), "Venture", "settings.json"))
    return [p for p in out if os.path.exists(p)]


def games_dir_from_settings(path):
    """从一个 settings.json 里读 gamesDirectory（读不出就 None）。"""
    try:
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
    except Exception:
        return None
    v = d.get("gamesDirectory") if isinstance(d, dict) else None
    if isinstance(v, str) and v.strip():
        return os.path.expandvars(os.path.expanduser(v.strip().strip('"')))
    return None


def venture_game_roots():
    """游戏根目录候选（去重）：settings.json → 注册表里的路径值 → 环境变量 → 默认位置。"""
    roots = []
    for sp in venture_settings_files():
        gd = games_dir_from_settings(sp)
        if gd:
            roots.append(gd)
    roots.append(os.environ.get("VENTURE_GAMES_DIR"))
    # 注册表里除了 InstallLocation 也可能存了自定义的游戏目录
    inst = venture_install_dir()
    if inst:
        roots.append(os.path.join(inst, "games"))
        roots.append(os.path.join(os.path.dirname(os.path.dirname(inst)), "Venture", "games"))
    roots.append(os.path.join(_localappdata(), "Venture", "games"))
    seen, out = set(), []
    for r in roots:
        if not r:
            continue
        r = os.path.normpath(r)
        if r.lower() in seen:
            continue
        seen.add(r.lower())
        out.append(r)
    return out


def _versions_under(root):
    """在某个根目录下找 <root>/<PKG>/<版本>/com.rustltd.h3vr2.apk 与 <root>/<版本>/...。"""
    found = []
    if not os.path.isdir(root):
        return found
    for base in (root, os.path.join(root, PKG)):
        if not os.path.isdir(base):
            continue
        if os.path.exists(os.path.join(base, APK_NAME)):        # 根目录自己就是版本目录
            found.append((os.path.getmtime(os.path.join(base, APK_NAME)), base))
            continue
        for d in os.listdir(base):
            p = os.path.join(base, d)
            apk = os.path.join(p, APK_NAME)
            if os.path.isdir(p) and os.path.exists(apk):
                found.append((os.path.getmtime(apk), p))
    return found


def venture_dirs():
    """Venture 里装好的游戏目录，新的在前（游戏挪到 D 盘也能找到）。"""
    hits = []
    for root in venture_game_roots():
        hits.extend(_versions_under(root))
    seen, out = set(), []
    for _mtime, p in sorted(hits, key=lambda x: x[0], reverse=True):
        key = os.path.normcase(p)
        if key in seen:
            continue
        seen.add(key)
        out.append(p)
    return out


def venture_source_note():
    """自检用：告诉玩家游戏目录是从哪读出来的。"""
    for sp in venture_settings_files():
        gd = games_dir_from_settings(sp)
        if gd:
            return f"{gd}（来自 {sp}）"
    if os.environ.get("VENTURE_GAMES_DIR"):
        return f"{os.environ['VENTURE_GAMES_DIR']}（来自环境变量 VENTURE_GAMES_DIR）"
    inst = venture_install_dir()
    if inst:
        return f"注册表安装目录 {inst}（没读到 gamesDirectory，用默认位置猜）"
    return "默认位置（没找到 Venture 的 settings.json）"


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


# ---------------------------------------------------------------- 配置（玩家自选的 adb / 来源）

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
              r"C:\platform-tools\adb.exe",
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
    return [ln.split("\t")[0] for ln in r.stdout.splitlines()[1:] if "\tdevice" in ln]


def default_pull_dir(serial):
    safe = re.sub(r"[^0-9A-Za-z._-]", "_", serial or "device")
    return os.path.join(PKG_ROOT, "work", "adb", safe)


def pull_from_adb(dest_dir=None, adb=None, serial=None, log=print):
    """从已连接头显复制 APK 与 obb 里的 .hdog 到 dest_dir（默认 work/adb/<序列号>/）。"""
    adb = adb or adb_path()
    if not adb:
        raise RuntimeError("未找到 adb：点『adb 设置…』手动指定 adb.exe 的路径")
    devs = adb_devices(adb)
    if not devs:
        raise RuntimeError("没有检测到设备：请连接头显、在头显里允许 USB 调试，再试一次")
    if serial and serial in devs:
        devs = [serial]
    serial = devs[0]
    dest_dir = dest_dir or default_pull_dir(serial)
    base = [adb, "-s", serial]
    log(f"  设备: {serial}")
    os.makedirs(dest_dir, exist_ok=True)

    # APK 路径
    r = subprocess.run(base + ["shell", "pm", "path", PKG], capture_output=True, text=True, timeout=60)
    apk_remote = None
    for ln in r.stdout.splitlines():
        if ln.startswith("package:"):
            apk_remote = ln.split(":", 1)[1].strip()
            break
    if not apk_remote:
        raise RuntimeError(f"头显里没有安装 {PKG}")
    log(f"  拉取 APK: {apk_remote}")
    subprocess.run(base + ["pull", apk_remote, os.path.join(dest_dir, APK_NAME)], check=True)

    # obb 目录（数据包）
    obb = f"/sdcard/Android/obb/{PKG}"
    r = subprocess.run(base + ["shell", "ls", obb], capture_output=True, text=True, timeout=60)
    for ln in r.stdout.splitlines():
        name = ln.strip()
        if name.endswith(".hdog"):
            log(f"  拉取数据包: {obb}/{name}（较大，请耐心等待）")
            subprocess.run(base + ["pull", f"{obb}/{name}", os.path.join(dest_dir, name)], check=True)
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
