"""在 footlong.base_Facility 里找 m_text 含 Work Order 的 TMP 对象（走 UnityFS 解包）。"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "h3vr2zh"))
from h3vr2zh import game as g, unity  # noqa: E402

GAME = os.path.expandvars(r"%LOCALAPPDATA%\Venture\games\com.rustltd.h3vr2\200551")
HD = os.path.join(GAME, "footlong.base.hdog")
NAME = "footlong.base_Facility"

with open(HD, "rb") as f:
    entries = g.hdog_read_directory(f)
    target = [e for e in entries if e["name"] == NAME][0]
    f.seek(target["offset"])
    raw = f.read(target["length"])

uf = unity.parse_unityfs(raw)
print("UnityFS 节点:", [n["path"] for n in uf["nodes"]])

for n in uf["nodes"]:
    try:
        sf = unity.parse_serialized_file(n["data"])
    except Exception as e:
        print(f"  {n['path']}: 解析失败 {e}")
        continue
    print(f"  {n['path']}: {len(sf['objects'])} 对象")
    for o in sf["objects"]:
        if o["class_id"] != 114:
            continue
        p = sf["data_offset"] + o["byte_start"]
        tt = sf["types"][o["type_id"]]["nodes"] if sf["types"] else None
        if not tt:
            continue
        try:
            val = unity.read_object_strict(n["data"], p, tt, o["byte_size"])
        except Exception:
            continue
        if val is None:
            continue
        txt = str(val.get("m_text") or val.get("m_Text") or "")
        if "Work Order" in txt:
            print(f"     path_id={o['path_id']} cls={sf['types'][o['type_id']].get('class')} "
                  f"size={o['byte_size']} text={txt[:90]!r}")
