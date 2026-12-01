"""找出 hdog 里 m_text 含 "Work Orders" 的对象，并说明静态补丁为什么会跳过它。"""
import os
import struct
import sys

sys.path.insert(0, "h3vr2zh")
from h3vr2zh import game as g, unity  # noqa: E402

GAME = os.path.expandvars(r"%LOCALAPPDATA%\Venture\games\com.rustltd.h3vr2\200551")
P = os.path.join(GAME, "footlong.base.hdog")

with open(P, "rb") as f:
    entries = g.hdog_read_directory(f)
    print("条目:", len(entries))
    hits = 0
    for e in entries:
        if not e["name"].endswith((".uabr", ".uabp")):
            continue
        f.seek(e["offset"])
        raw = f.read(e["length"])
        if b"Work Orders" not in raw:
            continue
        hits += 1
        print(f"\n== 命中包 {e['name']} ({e['length']:,} B) ==")
        try:
            sf = unity.parse_serialized_file(raw)
        except Exception as ex:
            print("  解析失败:", ex)
            continue
        print("  对象数:", len(sf["objects"]), "类型数:", len(sf.get("types", [])))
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
                val = None
            if val is None:
                continue
            txt = val.get("m_text") or val.get("m_Text") or ""
            if "Work Order" in str(txt):
                print(f"  path_id={o['path_id']} byte_size={o['byte_size']} m_text={txt!r}")
    print("\n命中包数:", hits)
