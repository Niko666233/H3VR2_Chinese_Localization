"""探测：在无 TypeTree 的对象里按“引用表”结构定位 TypelessData 块，看能否精确吃到对象末尾。"""
import sys, os, struct
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "h3vr2zh"))
from h3vr2zh import game
from h3vr2zh.scan import unityfs_node_data
from h3vr2zh.unity import parse_serialized_file

CAB = "CAB-499f9830df26c3a68ce5944c12f74822"
HDOG = os.path.join(HERE, "h3vr2zh", "out", "backup", "20261127-152138", "footlong.base.hdog")


def read_str(buf, p):
    if p + 4 > len(buf):
        return None, p
    n = struct.unpack_from("<i", buf, p)[0]
    if n < 0 or n > 400 or p + 4 + n > len(buf):
        return None, p
    s = buf[p + 4:p + 4 + n]
    try:
        txt = s.decode("ascii")
    except UnicodeDecodeError:
        return None, p
    return txt, (p + 4 + n + 3) & ~3          # 字符串按 4 字节对齐


with open(HDOG, "rb") as f:
    for e in game.hdog_read_directory(f):
        if e["name"] != "footlong.base_Hub":
            continue
        nodes = unityfs_node_data(f, e["offset"], e["length"])
        cab = nodes[CAB + ".sharedAssets"]
        sf = parse_serialized_file(cab)
        for o in sf["objects"]:
            if o["class_id"] != 114 or o["byte_size"] > 4096:
                continue
            p = sf["data_offset"] + o["byte_start"]
            obj = cab[p:p + o["byte_size"]]
            # 找 "XxxManagedType" 三元组 + data 长度
            hits = []
            for i in range(0, len(obj) - 12):
                cls, q = read_str(obj, i)
                if not cls:
                    continue
                ns, q2 = read_str(obj, q)
                if ns is None:
                    continue
                asm, q3 = read_str(obj, q2)
                if not asm:
                    continue
                if q3 + 4 > len(obj):
                    continue
                dl = struct.unpack_from("<i", obj, q3)[0]
                if 0 < dl <= len(obj) - q3 - 4:
                    hits.append((i, cls, ns, asm, dl, q3))
            if hits:
                for i, cls, ns, asm, dl, q3 in hits:
                    tail = len(obj) - (q3 + 4 + dl)
                    mark = "恰好到末尾 ✓" if tail == 0 else f"尾部剩 {tail} 字节"
                    print(f"pid={o['path_id']} size={len(obj)} 结构@{i} class={cls!r} ns={ns!r} asm={asm!r} data={dl} {mark}")
                    blob = obj[q3 + 4:q3 + 4 + dl]
                    txt = [x for x in blob.split(b"\x00") if len(x) > 10][:5]
                    print("      片段:", [t[:46] for t in txt])
        break