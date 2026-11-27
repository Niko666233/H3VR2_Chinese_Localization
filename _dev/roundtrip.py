"""对某个 CAB 里所有对象做 读→写 往返测试：write(read(x)) 必须等于原字节。

不相等说明该类的 TypeTree 里有我们处理不对的类型，重写会破坏这个对象。
"""
import sys, os
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "h3vr2zh"))
from h3vr2zh import game
from h3vr2zh.scan import unityfs_node_data, script_map, mb_script_pathid
from h3vr2zh.unity import parse_serialized_file, read_typetree_value, write_typetree_value

CAB = sys.argv[1]
NODE_MATCH = os.environ.get("NODE_MATCH", "")   # 只处理路径包含该子串的节点
HDOG = sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, "h3vr2zh", "out", "backup", "20261127-152138", "footlong.base.hdog")
bad = []
ok = 0
with open(HDOG, "rb") as f:
    for e in game.hdog_read_directory(f):
        if e["kind"] != "UABR":
            continue
        nodes = unityfs_node_data(f, e["offset"], e["length"])
        cand = [k for k in nodes if CAB in k and (not NODE_MATCH or NODE_MATCH in k)]
        if not cand:
            continue
        cab = nodes[cand[0]]
        sf = parse_serialized_file(cab)
        sm = script_map(cab, sf)
        print(e["name"], cand[0], "对象", len(sf["objects"]))
        for o in sf["objects"]:
            if o["class_id"] != 114:
                continue
            t = sf["types"][o["type_id"]]["nodes"]
            if not t:
                continue
            p = sf["data_offset"] + o["byte_start"]
            orig = cab[p:p + o["byte_size"]]
            try:
                val, end = read_typetree_value(cab, p, t, 0)
                buf = bytearray()
                write_typetree_value(val, buf, t, 0)
            except Exception as ex:
                bad.append((o["path_id"], sm.get(mb_script_pathid(cab, sf, o)[1], "?"), f"异常 {ex}", len(orig), -1))
                continue
            got = bytes(buf)
            if got != orig:
                cls = sm.get(mb_script_pathid(cab, sf, o)[1], "?")
                bad.append((o["path_id"], cls, "字节不同", len(orig), len(got)))
            else:
                ok += 1
        break
print(f"往返一致 {ok} 个，不一致/异常 {len(bad)} 个")
import collections
c = collections.Counter((b[1], b[2].split()[0]) for b in bad)
for k, v in c.most_common(20):
    print(f"  {v:4d}  {k}")
for b in bad[:8]:
    print("  sample", b)