"""把某个类的资产实例的所有字符串字段（不做任何过滤）打印出来。"""
import sys, os, json
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "h3vr2zh"))

from h3vr2zh import game
from h3vr2zh.scan import unityfs_node_data, script_map, mb_script_pathid, walk_strings
from h3vr2zh.unity import parse_serialized_file, read_object_strict
from h3vr2zh.build import load_typetrees

TARGET = sys.argv[1] if len(sys.argv) > 1 else "SettingsSO"
GAME = os.path.expanduser("~") + r"\AppData\Local\Venture\games\com.rustltd.h3vr2\200542"
tt = load_typetrees()
print("typetree 里的类:", TARGET in tt)

for hdog in ("footlong.base.hdog",):
    with open(os.path.join(GAME, hdog), "rb") as f:
        for ent in game.hdog_read_directory(f):
            if ent["kind"] != "UABP":
                continue
            nodes = unityfs_node_data(f, ent["offset"], ent["length"])
            for npath, cab in nodes.items():
                sf = parse_serialized_file(cab)
                sm = script_map(cab, sf)
                for o in sf["objects"]:
                    if o["class_id"] != 114:
                        continue
                    cls = sm.get(mb_script_pathid(cab, sf, o)[1], "")
                    if cls != TARGET:
                        continue
                    p = sf["data_offset"] + o["byte_start"]
                    t = sf["types"][o["type_id"]]["nodes"] or tt.get(cls)
                    v = read_object_strict(cab, p, t, o["byte_size"]) if t else None
                    print(f"\n=== {ent['name']} / {npath} / path_id={o['path_id']} 字段 {len(v or {})}")
                    if v is None:
                        print("  (读不出)")
                        continue
                    for path, s in walk_strings(v):
                        print(f"  {path} = {s[:70]!r}")