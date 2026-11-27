"""列出所有 TMP 文本对象，标出：已提取/未提取、已翻译/未翻译。"""
import sys, os, json, re, collections
sys.path.insert(0, r"C:\Users\niko6\Desktop\Work\H3VR2_Chinese_Localization\h3vr2zh")
from h3vr2zh import game
from h3vr2zh.scan import unityfs_node_data, script_map, mb_script_pathid, looks_like_text, TEXT_CLASSES
from h3vr2zh.unity import parse_serialized_file, read_object_strict, read_aligned_str

ROOT = r"C:\Users\niko6\Desktop\Work\H3VR2_Chinese_Localization"
GAME = os.path.expanduser(r"~\AppData\Local\Venture\games\com.rustltd.h3vr2\200542")
tt = json.load(open(os.path.join(ROOT, "h3vr2zh", "h3vr2zh", "typetrees.json"), encoding="utf-8"))
tm = json.load(open(os.path.join(ROOT, "h3vr2zh", "data", "tm.json"), encoding="utf-8"))["strings"]
ext = json.load(open(os.path.join(ROOT, "work", "extracted.json"), encoding="utf-8"))
ext_set = {(r["bundle"], r["path_id"]) for r in ext["uabr"]}

CJK = re.compile(r"[\u4e00-\u9fff]")
rows = []
with open(os.path.join(GAME, "footlong.base.hdog"), "rb") as f:
    entries = game.hdog_read_directory(f)
    # 先从 UABP 建外部脚本表
    for e in entries:
        if e["kind"] != "UABP":
            continue
        for npath, cab in unityfs_node_data(f, e["offset"], e["length"]).items():
            if cab[:7] == b"UnityFS":
                continue
            try:
                _sf = parse_serialized_file(cab)
            except Exception:
                continue
            tt.update({})  # no-op
            globals().setdefault("EXT", {}).update(script_map(cab, _sf))
    for e in entries:
        if e["kind"] != "UABR" or any(h in e["name"] for h in ("DevScene", "TestScene")):
            continue
        try:
            nodes = unityfs_node_data(f, e["offset"], e["length"])
        except Exception:
            continue
        for npath, cab in nodes.items():
            if cab[:7] == b"UnityFS":
                continue
            try:
                sf = parse_serialized_file(cab)
                scripts = script_map(cab, sf)
            except Exception:
                continue
            for o in sf["objects"]:
                if o["class_id"] != 114:
                    continue
                q = sf["data_offset"] + o["byte_start"]
                sc = mb_script_pathid(cab, sf, o)[1]
                cls = scripts.get(sc, "") or EXT.get(sc, "")
                field = TEXT_CLASSES.get(cls)
                if not field:
                    continue
                t = sf["types"][o["type_id"]]["nodes"] or tt.get(cls)
                if not t:
                    continue
                v = read_object_strict(cab, q, t, o["byte_size"])
                if v is None:
                    continue
                txt = v.get(field, "")
                if not txt.strip() or not re.search(r"[A-Za-z]{2,}", txt):
                    continue
                rows.append((e["name"], o["path_id"], txt, (e["name"], o["path_id"]) in ext_set))

print("TMP 对象总数:", len(rows))
not_ext = [r for r in rows if not r[3]]
print("未被提取的:", len(not_ext))
cnt = collections.Counter((r[0], r[2]) for r in not_ext)
for (b, t), n in cnt.most_common(40):
    print(f"   {b[:40]:40s} {t!r}")
print("\n--- 已提取但 TM 无译文的唯一文本:")
miss = sorted({r[2].strip() for r in rows if r[3] and not tm.get(r[2].strip())})
for m in miss[:40]:
    print("   ", repr(m)[:80])
print("总计", len(miss))
