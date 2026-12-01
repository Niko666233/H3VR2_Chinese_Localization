"""改 game.py：Venture 游戏目录不再写死 LOCALAPPDATA，改读 settings.json / 注册表 / 环境变量。"""
import io
import os
import sys

P = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                 "h3vr2zh", "h3vr2zh", "game.py")

OLD = '''def venture_dirs():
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
'''

NEW = '''# ---------------------------------------------------------------- Venture 游戏目录

def venture_install_dir():
    """注册表里记的 Venture 安装目录（HKCU\\\\Software\\\\Venture 的 InstallLocation）。"""
    try:
        import winreg
    except ImportError:
        return None
    for hive, key in ((winreg.HKEY_CURRENT_USER, r"Software\\Venture"),
                      (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\\Venture"),
                      (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\\WOW6432Node\\Venture")):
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
'''


def main():
    s = io.open(P, encoding="utf-8").read()
    if "def venture_game_roots(" in s:
        print("已经改过，跳过")
        return
    if OLD not in s:
        sys.exit("锚点没匹配上")
    io.open(P, "w", encoding="utf-8", newline="").write(s.replace(OLD, NEW, 1))
    print("game.py 已更新")


if __name__ == "__main__":
    main()
