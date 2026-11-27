"""改写前后逐对象比对“对象引用”（PPtr）。

静态补丁只该改字符串；一旦某个 m_PathID / m_FileID 变了，说明读写器在某类字段上
把引用写坏了 —— 这类问题在游戏里表现为“某个东西突然不能放进背包 / 预览为空”。
"""
import sys, os, json, collections
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "h3vr2zh"))

from h3vr2zh import game
from h3vr2zh.scan import unityfs_node_data, script_map, mb_script_pathid
from h3vr2zh.unity import parse_serialized_file, read_object_strict
from h3vr2zh.build import load_typetrees

ORIG = os.path.join(HERE, "h3vr2zh", "out", "backup", "20261127-152138", "footlong.base.hdog")
NEW = os.path.join(HERE, "h3vr2zh", "out", "obb", "footlong.base.hdog")
tt = load_typetrees()


def pptr_list(val, prefix=""):
    out = []
    if isinstance(val, dict):
        if "m_FileID" in val and "m_PathID" in val:
            out.append((prefix, val.get("m_FileID"), val.get("m_PathID")))
            return out
        for k, v in val.items():
            out.extend(pptr_list(v, f"{prefix}.{k}" if prefix else k))
    elif isinstance(val, list):
        for i, v in enumerate(val):
            out.extend(pptr_list(v, f"{prefix}[{i}]"))
    return out


def collect(path):
    """{(entry, node, path_id): (blob, typetree, class)}"""
    out = {}
    with open(path, "rb") as f:
        ents = game.hdog_read_directory(f)
        ext = {}
        for e in ents:
            if e["kind"] not in ("UABP", "UABR"):
                continue
            for n, cab in unityfs_node_data(f, e["offset"], e["length"]).items():
                if cab[:7] == b"UnityFS":
                    continue
                try:
                    sf = parse_serialized_file(cab)
                except Exception:
                    continue
                sm = dict(ext)
                sm.update(script_map(cab, sf))
                for o in sf["objects"]:
                    if o["class_id"] != 114:
                        continue
                    cls = sm.get(mb_script_pathid(cab, sf, o)[1], "")
                    t = sf["types"][o["type_id"]]["nodes"] or tt.get(cls)
                    if not t:
                        continue
                    p = sf["data_offset"] + o["byte_start"]
                    blob = cab[p:p + o["byte_size"]]
                    out[(e["name"], n, o["path_id"])] = (blob, t, cls)
    return out


print("读原版…")
a = collect(ORIG)
print("读补丁版…")
b = collect(NEW)
print("对象 原/新:", len(a), len(b))

bad = []
changed = 0
for key, (blob2, t, cls) in b.items():
    if key not in a:
        continue
    blob1 = a[key][0]
    if blob1 == blob2 or len(blob1) != len(blob2):
        if blob1 != blob2:
            changed += 1
        else:
            continue
    else:
        changed += 1
    v1 = read_object_strict(blob1, 0, t, len(blob1))
    v2 = read_object_strict(blob2, 0, t, len(blob2))
    if v1 is None or v2 is None:
        continue
    p1 = pptr_list(v1)
    p2 = pptr_list(v2)
    if p1 != p2:
        diffs = [(x, y) for x, y in zip(p1, p2) if x != y]
        bad.append((key, cls, len(p1), len(p2), diffs[:3]))

print(f"尺寸/内容有变化的对象 {changed} 个；引用不一致 {len(bad)} 个")
for key, cls, n1, n2, diffs in bad[:15]:
    print(f"  ✗ {cls} pid={key[2]} 引用数 {n1}->{n2}")
    for x, y in diffs:
        print(f"      {x[0]}: {x[1:]} -> {y[1:]}")
if not bad:
    print("  ✓ 所有改写对象的引用都保持原样")