"""在 footlong.base_Facility 里找 m_text 含 Work Order 的 TMP 对象，看静态补丁为何没换。"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "h3vr2zh"))
from h3vr2zh import game as g, unity  # noqa: E402

GAME = os.path.expandvars(r"%LOCALAPPDATA%\Venture\games\com.rustltd.h3vr2\200551")
HD = os.path.join(GAME, "footlong.base.hdog")

with open(HD, "rb") as f:
    entries = g.hdog_read_directory(f)
    target = [e for e in entries if e["name"] == "footlong.base_Facility"][0]
    f.seek(target["offset"])
    raw = f.read(target["length"])
print("包大小:", len(raw))

sf = unity.parse_serialized_file(raw)
print("对象:", len(sf["objects"]), "类型:", len(sf["types"]))

found = 0
for o in sf["objects"]:
    if o["class_id"] != 114:
        continue
    p = sf["data_offset"] + o["byte_start"]
    tt = sf["types"][o["type_id"]]["nodes"] if sf["types"] else None
    if not tt:
        continue
    try:
        val = unity.read_object_strict(raw, p, tt, o["byte_size"])
    except Exception:
        continue
    if val is None:
        continue
    txt = str(val.get("m_text") or val.get("m_Text") or "")
    if "Work Order" in txt:
        found += 1
        print(f"  path_id={o['path_id']} cls={sf['types'][o['type_id']].get('class')} "
              f"byte_size={o['byte_size']} text={txt[:80]!r}")
print("命中对象:", found)
