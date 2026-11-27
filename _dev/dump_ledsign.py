"""看 Footlong.LedSign 的全部字段（含数值），确认滚动是靠什么驱动的。"""
import sys, os
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "h3vr2zh"))
from h3vr2zh import game
from h3vr2zh.scan import unityfs_node_data, script_map, mb_script_pathid
from h3vr2zh.unity import parse_serialized_file, read_object_strict

GAME = os.path.expanduser("~") + r"\AppData\Local\Venture\games\com.rustltd.h3vr2\200542"
HDOG = os.path.join(GAME, "footlong.base.hdog")
ext = {}
with open(HDOG, "rb") as f:
    ents = game.hdog_read_directory(f)
    for e in ents:
        if e["kind"] != "UABP":
            continue
        for n, cab in unityfs_node_data(f, e["offset"], e["length"]).items():
            ext.update(script_map(cab, parse_serialized_file(cab)))

seen = 0
with open(HDOG, "rb") as f:
    for e in game.hdog_read_directory(f):
        if e["kind"] != "UABR":
            continue
        for n, cab in unityfs_node_data(f, e["offset"], e["length"]).items():
            if cab[:7] == b"UnityFS":
                continue
            sf = parse_serialized_file(cab)
            sm = dict(ext)
            sm.update(script_map(cab, sf))
            for o in sf["objects"]:
                if o["class_id"] != 114:
                    continue
                cls = sm.get(mb_script_pathid(cab, sf, o)[1], "")
                if cls != "Footlong.LedSign":
                    continue
                t = sf["types"][o["type_id"]]["nodes"]
                p = sf["data_offset"] + o["byte_start"]
                v = read_object_strict(cab, p, t, o["byte_size"])
                print(f"\n=== {e['name']} pid={o['path_id']} size={o['byte_size']}")
                if v is None:
                    print("  解析失败；字段表：", [(n2["type"], n2["name"]) for n2 in t][:14])
                else:
                    for k, val in v.items():
                        print(f"   {k} = {val!r}"[:150])
                seen += 1
                if seen >= 6:
                    raise SystemExit