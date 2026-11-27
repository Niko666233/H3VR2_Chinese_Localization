"""对比原版/补丁版 LedSign 的每个字段，确认没被写坏（尤其 scrollMode / scrollSpeed）。"""
import sys, os, json
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "h3vr2zh"))
from h3vr2zh import game
from h3vr2zh.scan import unityfs_node_data, script_map, mb_script_pathid
from h3vr2zh.unity import parse_serialized_file, read_object_strict

FILES = [("orig", os.path.join(HERE, "h3vr2zh", "out", "backup", "20261127-152138", "footlong.base.hdog")),
         ("patch", os.path.join(HERE, "h3vr2zh", "out", "obb", "footlong.base.hdog"))]


def collect(path):
    out = {}
    ext = {}
    with open(path, "rb") as f:
        ents = game.hdog_read_directory(f)
        for e in ents:
            if e["kind"] != "UABP":
                continue
            for n, cab in unityfs_node_data(f, e["offset"], e["length"]).items():
                ext.update(script_map(cab, parse_serialized_file(cab)))
        for e in ents:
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
                    if sm.get(mb_script_pathid(cab, sf, o)[1], "") != "Footlong.LedSign":
                        continue
                    t = sf["types"][o["type_id"]]["nodes"]
                    v = read_object_strict(cab, sf["data_offset"] + o["byte_start"], t, o["byte_size"])
                    if v is not None:
                        out[(e["name"], o["path_id"])] = v
    return out


a, b = collect(FILES[0][1]), collect(FILES[1][1])
print("原版", len(a), "补丁", len(b))
diff_fields = {}
for k in a:
    if k not in b:
        print("缺失", k)
        continue
    for f in a[k]:
        if a[k][f] != b[k][f]:
            diff_fields.setdefault(f, []).append((k, a[k][f], b[k][f]))
for f, lst in diff_fields.items():
    print(f"\n字段 {f}: {len(lst)} 处不同")
    for k, x, y in lst[:6]:
        print(f"   {k[0]} pid={k[1]}: {x!r} -> {y!r}"[:150])