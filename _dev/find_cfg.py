import sys, os, json, re, struct
sys.path.insert(0, r"C:\Users\niko6\Desktop\Work\H3VR2_Chinese_Localization\h3vr2zh")
from h3vr2zh import game
from h3vr2zh.scan import unityfs_node_data, script_map, mb_script_pathid, TEXT_CLASSES
from h3vr2zh.unity import parse_serialized_file, read_object_strict, read_aligned_str

GAME = os.path.expanduser(r"~\AppData\Local\Venture\games\com.rustltd.h3vr2\200542")
tt = json.load(open(r"C:\Users\niko6\Desktop\Work\H3VR2_Chinese_Localization\h3vr2zh\h3vr2zh\typetrees.json", encoding="utf-8"))
NEEDLES = [b"Return to ", b"Return To ", b"Configur", b"Dialogue", b"dialogue", b"Title"]

def report(label, cab, sf, scripts, ext_scripts):
    sm = dict(ext_scripts); sm.update(scripts)
    for o in sf["objects"]:
        if o["class_id"] != 114:
            continue
        q = sf["data_offset"] + o["byte_start"]
        body = cab[q:q + o["byte_size"]]
        if not any(n in body for n in NEEDLES):
            continue
        cls = sm.get(mb_script_pathid(cab, sf, o)[1], "?")
        t = sf["types"][o["type_id"]]["nodes"] or tt.get(cls)
        v = read_object_strict(cab, q, t, o["byte_size"]) if t else None
        fields = {}
        if v:
            for k, val in v.items():
                if isinstance(val, str) and any(n.decode("utf-8", "ignore") in val for n in NEEDLES):
                    fields[k] = val
        if not fields:
            # 无 typetree 也打印原始字符串
            strs = [s.decode("utf-8", "replace") for s in re.findall(rb"[\x20-\x7e\xc2-\xf4][\x20-\x7e\x80-\xbf]{6,}", body)
                    if any(n.decode("utf-8", "ignore") in s.decode("utf-8", "replace") for n in NEEDLES)]
            if strs:
                print(f"    [{label}] {cls} obj={o['path_id']} raw={strs[:3]}")
            continue
        print(f"    [{label}] {cls} obj={o['path_id']} -> {fields}")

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
        if e["kind"] not in ("UABP", "UABR"):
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
            except Exception:
                continue
            report(e["name"], cab, sf, script_map(cab, sf), EXT)
