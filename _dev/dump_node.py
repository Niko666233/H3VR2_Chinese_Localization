"""按 bundle / node 直接导出某个 MonoBehaviour 的全部字符串字段（不做过滤）。"""
import sys, os, json, struct
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "h3vr2zh"))

from h3vr2zh import game
from h3vr2zh.scan import unityfs_node_data, script_map, mb_script_pathid, walk_strings
from h3vr2zh.unity import parse_serialized_file, read_object_strict
from h3vr2zh.build import load_typetrees

BUNDLE, NODE = sys.argv[1], sys.argv[2]
PID = int(sys.argv[3]) if len(sys.argv) > 3 else None
GAME = os.path.expanduser("~") + r"\AppData\Local\Venture\games\com.rustltd.h3vr2\200542"
tt = load_typetrees()

# 全局 MonoScript 表（先扫一遍所有 UABP）
ext = {}
with open(os.path.join(GAME, "footlong.base.hdog"), "rb") as f:
    for ent in game.hdog_read_directory(f):
        if ent["kind"] != "UABP":
            continue
        for npath, cab in unityfs_node_data(f, ent["offset"], ent["length"]).items():
            try:
                sf = parse_serialized_file(cab)
            except Exception:
                continue
            ext.update(script_map(cab, sf))
print("MonoScript:", len(ext))

with open(os.path.join(GAME, "footlong.base.hdog"), "rb") as f:
    for ent in game.hdog_read_directory(f):
        if ent["name"] != BUNDLE:
            continue
        nodes = unityfs_node_data(f, ent["offset"], ent["length"])
        cab = nodes[NODE]
        sf = parse_serialized_file(cab)
        sm = dict(ext)
        sm.update(script_map(cab, sf))
        for o in sf["objects"]:
            if o["class_id"] != 114:
                continue
            if PID is not None and o["path_id"] != PID:
                continue
            p = sf["data_offset"] + o["byte_start"]
            cls = sm.get(mb_script_pathid(cab, sf, o)[1], "?")
            t = sf["types"][o["type_id"]]["nodes"] or tt.get(cls)
            v = read_object_strict(cab, p, t, o["byte_size"]) if t else None
            print(f"\n=== {cls} path_id={o['path_id']} tt={bool(t)} val={v is not None} size={o['byte_size']}")
            if v:
                for path, s in walk_strings(v):
                    print(f"  {path} = {s[:80]!r}")