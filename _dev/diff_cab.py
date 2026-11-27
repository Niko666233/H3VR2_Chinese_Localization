"""对比原版与补丁版里某个 CAB 的结构，找出被改坏的对象。"""
import sys, os, json
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "h3vr2zh"))
from h3vr2zh import game
from h3vr2zh.scan import unityfs_node_data, script_map, mb_script_pathid, walk_strings
from h3vr2zh.unity import parse_serialized_file, read_object_strict
from h3vr2zh.build import load_typetrees

CAB = sys.argv[1]
NODE_MATCH = os.environ.get("NODE_MATCH", "")
BUNDLE = sys.argv[2] if len(sys.argv) > 2 else None
PAIRS = [
    (os.path.join(HERE, "h3vr2zh", "out", "backup", "20261127-152138", "footlong.base.hdog"), "原版"),
    (os.path.join(HERE, "h3vr2zh", "out", "obb", "footlong.base.hdog"), "补丁版"),
]
tt = load_typetrees()
blobs = {}
for path, tag in PAIRS:
    with open(path, "rb") as f:
        for e in game.hdog_read_directory(f):
            if e["kind"] != "UABR":
                continue
            if BUNDLE and BUNDLE not in e["name"]:
                continue
            nodes = unityfs_node_data(f, e["offset"], e["length"])
            cand = [k for k in nodes if CAB in k and (not NODE_MATCH or NODE_MATCH in k)]
            if cand:
                blobs[tag] = (e["name"], nodes[cand[0]])
                print(tag, "node", cand[0])
                print(f"{tag}: {e['name']} cab={len(nodes[CAB])} 字节")
                break
if len(blobs) != 2:
    print("没找齐两边")
    raise SystemExit

old_name, old = blobs["原版"]
new_name, new = blobs["补丁版"]
so, sn = parse_serialized_file(old), parse_serialized_file(new)
print("对象数 原/新:", len(so["objects"]), len(sn["objects"]))
print("data_offset 原/新:", so["data_offset"], sn["data_offset"])

oldmap = {o["path_id"]: o for o in so["objects"]}
sm_o = script_map(old, so)
sm_n = script_map(new, sn)
changed = []
for o in sn["objects"]:
    po = oldmap.get(o["path_id"])
    if po is None:
        print("新对象?!", o["path_id"])
        continue
    a = old[so["data_offset"] + po["byte_start"]: so["data_offset"] + po["byte_start"] + po["byte_size"]]
    b = new[sn["data_offset"] + o["byte_start"]: sn["data_offset"] + o["byte_start"] + o["byte_size"]]
    if a != b:
        cls = sm_n.get(mb_script_pathid(new, sn, o)[1], "") or sm_o.get(mb_script_pathid(old, so, po)[1], "") or "?"
        changed.append((o["path_id"], cls, o["class_id"], len(a), len(b), a, b))
print(f"有变化的对象 {len(changed)} 个")
for pid, cls, cid, la, lb, a, b in changed:
    print(f"  pid={pid} class_id={cid} {cls} size {la}->{lb}")
    t = None
    for o in sn["objects"]:
        if o["path_id"] == pid:
            t = sn["types"][o["type_id"]]["nodes"] or tt.get(cls)
            p = sn["data_offset"] + o["byte_start"]
            v = read_object_strict(new, p, t, o["byte_size"]) if t else None
            print("      新对象 strict 解析:", "OK" if v is not None else "失败")
            if isinstance(v, dict):
                for path, s in walk_strings(v):
                    if any("\u4e00" <= ch <= "\u9fff" for ch in s):
                        print(f"      {path} = {s[:40]!r}")
            break