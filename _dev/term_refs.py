"""检查所有被引用到的 I2 term 是否都在 I2Languages 表里（漏词检查）。"""
import os, sys, json, struct, zipfile, collections
sys.path.insert(0, r"C:\Users\niko6\Desktop\Work\H3VR2_Chinese_Localization\h3vr2zh")
from h3vr2zh import game as gamemod, scan as S
from h3vr2zh.unity import parse_unityfs, parse_serialized_file, read_typetree_value, read_aligned_str

ROOT = r"C:\Users\niko6\Desktop\Work\H3VR2_Chinese_Localization"
HDOG = os.path.join(ROOT, "ApkBackup", "footlong.base.hdog")

known = set(t["term"] for t in json.load(open(os.path.join(ROOT, "work", "extracted.json"), encoding="utf-8"))["i2"])
print("I2 terms:", len(known))
print("WienRpedia/Pages in I2:", sum(1 for t in known if t.startswith("WienRpedia/Pages/")))

typetrees = json.load(open(os.path.join(ROOT, "h3vr2zh", "h3vr2zh", "typetrees.json"), encoding="utf-8"))
refs = collections.Counter()
ref_where = collections.defaultdict(set)

with open(HDOG, "rb") as f:
    entries = gamemod.hdog_read_directory(f)
    # UABP
    for e in entries:
        if e["kind"] == "UABP":
            for npath, cab in S.unityfs_node_data(f, e["offset"], e["length"]).items():
                sf = parse_serialized_file(cab)
                scripts = S.script_map(cab, sf)
                for o in sf["objects"]:
                    if o["class_id"] != 114:
                        continue
                    sc = S.mb_script_pathid(cab, sf, o)[1]
                    cls = scripts.get(sc, "")
                    tt = sf["types"][o["type_id"]]["nodes"]
                    if not tt:
                        continue
                    try:
                        val, _ = read_typetree_value(cab, sf["data_offset"] + o["byte_start"], tt, 0)
                    except Exception:
                        continue
                    for path, s in S.walk_strings(val):
                        if s and isinstance(s, str) and len(s) < 200 and "/" in s and " " not in s and "://" not in s:
                            refs[s] += 1
                            ref_where[s].add(cls)
    # UABR
    ext = {}
    for e in entries:
        if e["kind"] != "UABR":
            continue
        try:
            nodes = S.unityfs_node_data(f, e["offset"], e["length"])
        except Exception:
            continue
        for npath, cab in nodes.items():
            if cab[:7] == b"UnityFS":
                continue
            try:
                sf = parse_serialized_file(cab)
                scripts = S.script_map(cab, sf)
            except Exception:
                continue
            for o in sf["objects"]:
                if o["class_id"] != 114:
                    continue
                sc = S.mb_script_pathid(cab, sf, o)[1]
                cls = scripts.get(sc, "")
                if "Localize" not in cls and "LocalizedTitle" not in cls:
                    continue
                tt = sf["types"][o["type_id"]]["nodes"] or typetrees.get(cls)
                if not tt:
                    continue
                try:
                    val, _ = read_typetree_value(cab, sf["data_offset"] + o["byte_start"], tt, 0)
                except Exception:
                    continue
                for key in ("mTerm", "mTermSecondary"):
                    t = val.get(key, "")
                    if t:
                        refs[t] += 1
                        ref_where[t].add(cls)

missing = {t: n for t, n in refs.items() if t not in known}
print("\nreferenced terms:", len(refs), " referenced-but-missing:", len(missing))
for t, n in sorted(missing.items(), key=lambda x: -x[1])[:40]:
    print(f"  {n:4d}  {t}   <- {sorted(ref_where[t])[:2]}")
json.dump({"missing": {t: n for t, n in missing.items()}}, open(os.path.join(ROOT, "_dev", "missing_refs.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
