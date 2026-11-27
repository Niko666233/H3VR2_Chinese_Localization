import sys, os, json, re, struct
sys.path.insert(0, r"C:\Users\niko6\Desktop\Work\H3VR2_Chinese_Localization\h3vr2zh")
from h3vr2zh import game
from h3vr2zh.scan import unityfs_node_data, script_map, mb_script_pathid, TEXT_CLASSES
from h3vr2zh.unity import parse_serialized_file, read_object_strict, read_aligned_str

GAME = os.path.expanduser(r"~\AppData\Local\Venture\games\com.rustltd.h3vr2\200542")
tt = json.load(open(r"C:\Users\niko6\Desktop\Work\H3VR2_Chinese_Localization\h3vr2zh\h3vr2zh\typetrees.json", encoding="utf-8"))
TARGETS = {"Cost:", "Your Money:", "Start Challenge", "Resume"}

with open(os.path.join(GAME, "footlong.base.hdog"), "rb") as f:
    entries = game.hdog_read_directory(f)
    EXT = {}
    for e in entries:
        if e["kind"] != "UABP":
            continue
        for npath, cab in unityfs_node_data(f, e["offset"], e["length"]).items():
            if cab[:7] == b"UnityFS":
                continue
            try:
                EXT.update(script_map(cab, parse_serialized_file(cab)))
            except Exception:
                pass
    for e in entries:
        if e["kind"] != "UABR":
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
                scripts = dict(EXT)
                scripts.update(script_map(cab, sf))
            except Exception:
                continue
            # 先把所有组件按 GameObject 分组
            bygo = {}
            for o in sf["objects"]:
                if o["class_id"] != 114:
                    continue
                q = sf["data_offset"] + o["byte_start"]
                fid, gid = struct.unpack_from("<iq", cab, q)
                cls = scripts.get(mb_script_pathid(cab, sf, o)[1], "?")
                bygo.setdefault((fid, gid), []).append((o, cls, q))
            for key, comps in bygo.items():
                tmps = [(o, cls, q) for o, cls, q in comps if cls in TEXT_CLASSES]
                if not tmps:
                    continue
                for o, cls, q in tmps:
                    t = sf["types"][o["type_id"]]["nodes"] or tt.get(cls)
                    if not t:
                        continue
                    v = read_object_strict(cab, q, t, o["byte_size"])
                    if not v:
                        continue
                    txt = (v.get(TEXT_CLASSES[cls]) or "").strip()
                    if txt not in TARGETS:
                        continue
                    locs = []
                    for o2, cls2, q2 in comps:
                        if "Localize" in cls2 or "LocalizedTitle" in cls2:
                            t2 = sf["types"][o2["type_id"]]["nodes"] or tt.get(cls2)
                            v2 = read_object_strict(cab, q2, t2, o2["byte_size"]) if t2 else None
                            locs.append((cls2, v2.get("mTerm") if v2 else None,
                                         v2.get("TermPrefix") if v2 else None,
                                         v2.get("TermSuffix") if v2 else None))
                    print(f"{e['name'][:38]:38s} {o['path_id']:>7} {cls.split('.')[-1]:20s} {txt!r:22s} localize={locs}")
