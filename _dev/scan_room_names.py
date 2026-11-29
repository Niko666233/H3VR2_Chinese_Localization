"""列出 PCG 房间 / 区域里的短名字（撤离点灯牌「地堡 02 - Offices」里的房间名就是这类）。"""
import json
import os
import re
import sys
import collections

sys.path.insert(0, "h3vr2zh")
from h3vr2zh import game
from h3vr2zh.scan import unityfs_node_data, script_map, mb_script_pathid
from h3vr2zh.unity import parse_serialized_file, read_object_strict

GAME = os.path.expandvars(r"%LOCALAPPDATA%\Venture\games\com.rustltd.h3vr2\200542")
HDOG = os.path.join(GAME, "footlong.base.hdog")
WANT = re.compile(r"^(Footlong\.PCG\.|Footlong\.Content\.(AreaDef|Level|SceneDef)|Footlong\.RoomPool)")


def walk(o, path=""):
    if isinstance(o, dict):
        for k, v in o.items():
            yield from walk(v, f"{path}.{k}" if path else k)
    elif isinstance(o, list):
        for i, v in enumerate(o):
            yield from walk(v, f"{path}[{i}]")
    elif isinstance(o, str):
        yield path, o


found = collections.Counter()
cls_of = {}
with open(HDOG, "rb") as f:
    for e in game.hdog_read_directory(f):
        if e["kind"] not in ("UABR", "UABP"):
            continue
        try:
            nodes = unityfs_node_data(f, e["offset"], e["length"])
        except Exception:
            continue
        for n, cab in nodes.items():
            if cab[:7] == b"UnityFS":
                continue
            try:
                sf = parse_serialized_file(cab)
            except Exception:
                continue
            sm = script_map(cab, sf)
            for o in sf["objects"]:
                if o["class_id"] != 114:
                    continue
                try:
                    cls = sm.get(mb_script_pathid(cab, sf, o)[1], "")
                except Exception:
                    continue
                if not cls or not WANT.match(cls):
                    continue
                tt = sf["types"][o["type_id"]]["nodes"]
                if not tt:
                    continue
                try:
                    val = read_object_strict(cab, sf["data_offset"] + o["byte_start"], tt, o["byte_size"])
                except Exception:
                    continue
                if not isinstance(val, dict):
                    continue
                for path, s in walk(val):
                    key = re.sub(r"\[\d+\]", "[]", path).split(".")[-1]
                    if key not in ("m_Name", "_name", "name", "_displayName", "displayName",
                                   "roomName", "_roomName", "areaName", "_areaName", "label"):
                        continue
                    s = s.strip()
                    if not (2 <= len(s) <= 40) or not re.search(r"[A-Za-z]", s):
                        continue
                    found[s] += 1
                    cls_of.setdefault(s, f"{cls}.{key}")

print("候选房间/区域名:", len(found))
out = []
for s, n in sorted(found.items()):
    out.append({"en": s, "n": n, "where": cls_of[s]})
json.dump(out, open("work/room_names.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
for rec in out[:120]:
    print(f"  {rec['n']:3d}  {rec['en']:32s} {rec['where']}")
print("\n→ work/room_names.json")
