import io
import ast

p = "h3vr2zh/build.py"
s = io.open(p, encoding="utf-8").read()

anchor = "def build(game_dir, out_dir, tm_path=None, font_path=None, log=print, make_apk=True,"
helpers = '''def looks_patched_apk(apk_path):
    """输入的 APK 是不是已经被汉化过（I2 英文槽位大多变成中文）。"""
    try:
        with zipfile.ZipFile(apk_path) as zf:
            du = parse_unityfs(zf.read("assets/bin/Data/data.unity3d"))
        res = [n["data"] for n in du["nodes"] if n["path"] == "resources.assets"][0]
        return looks_already_patched(res, parse_serialized_file(res))
    except Exception:
        return False


def find_pristine_backup(out_dir):
    """在 out/backup/<时间戳>/ 里找最近一份“未汉化”的完整快照。"""
    for d in gamemod.backup_dirs(os.path.join(out_dir, "backup")):
        apk, hdogs = gamemod.scan_dir(d)
        if not apk or not hdogs:
            continue
        if not looks_patched_apk(apk):
            return d
    return None


'''
if "def looks_patched_apk" not in s:
    assert anchor in s
    s = s.replace(anchor, helpers + anchor, 1)

old = '''    t0 = time.time()
    apk, hdogs = gamemod.scan_dir(game_dir)
    if not apk:
        raise RuntimeError(f"{game_dir} 里没有 APK")'''
new = '''    t0 = time.time()
    apk, hdogs = gamemod.scan_dir(game_dir)
    if not apk:
        raise RuntimeError(f"{game_dir} 里没有 APK")
    if looks_patched_apk(apk):
        alt = find_pristine_backup(out_dir)
        if alt:
            log("输入的已经是汉化版，改用本地原版备份：" + os.path.basename(alt.rstrip(os.sep)))
            game_dir = alt
            apk, hdogs = gamemod.scan_dir(alt)
        else:
            raise RuntimeError(
                "输入的游戏已经是汉化版，而且 out/backup 里没有可用的原版快照。"
                "请先用 restore 还原游戏，或把原版 APK/.hdog 放进 out/backup/<时间戳>/。")'''
assert old in s
s = s.replace(old, new, 1)
ast.parse(s)
io.open(p, "w", encoding="utf-8").write(s)
print("build: 已汉化输入自动回退到原版备份")