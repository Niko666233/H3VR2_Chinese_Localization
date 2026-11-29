"""找物品信息面板里的文本：Origin / Firing Modes / Blowback / 国家名 来自哪个类哪个字段。"""
import json
import os
import sys
import collections

sys.path.insert(0, "h3vr2zh")
from h3vr2zh import game
from h3vr2zh.scan import unityfs_node_data, script_map, mb_script_pathid
from h3vr2zh.unity import parse_serialized_file, read_object_strict

HDOG = sys.argv[1] if len(sys.argv) > 1 else "h3vr2zh/out/backup/20261127-231704/footlong.base.hdog"
NEEDLES = sys.argv[2:] or ["Czechoslovakia", "Firing Modes", "Blowback", "Origin"]
NEEDLES_B = [(n, n.encode()) for n in NEEDLES]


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
shown = collections.Counter()
out = []
with open(HDOG, "rb") as f:
    for e in game.hdog_read_directory(f):
        if e["kind"] not in ("UABR", "UABP"):
            continue
        if not any(nb in (e.get("name", "") or "").encode() for _n, nb in NEEDLES_B) and True:
            pass
        try:
            nodes = unityfs_node_data(f, e["offset"], e["length"])
        except Exception:
            continue
        for n, cab in nodes.items():
            if cab[:7] == b"UnityFS":
                continue
            hits = [nm for nm, nb in NEEDLES_B if nb in cab]
            if not hits:
                continue
            try:
                sf = parse_serialized_file(cab)
            except Exception:
                continue
            sm = script_map(cab, sf)
            for o in sf["objects"]:
                tt = sf["types"][o["type_id"]]["nodes"]
                if not tt:
                    continue
                try:
                    val = read_object_strict(cab, sf["data_offset"] + o["byte_start"], tt, o["byte_size"])
                except Exception:
                    continue
                if val is None:
                    continue
                pairs = list(walk(val))
                hitpairs = [(p, s) for p, s in pairs if any(nm in s for nm in hits)]
                if not hitpairs:
                    continue
                try:
                    cls = sm.get(mb_script_pathid(cab, sf, o)[1], f"class{o['class_id']}")
                except Exception:
                    cls = f"class{o['class_id']}"
                for p, s in hitpairs:
                    found[(cls, p)] += 1
                if shown[(cls,)] < 2:
                    shown[(cls,)] += 1
                    out.append({
                        "bundle": e.get("name"), "node": n[-40:], "path_id": o["path_id"],
                        "class": cls,
                        "fields": {p: s for p, s in pairs if isinstance(s, str) and 1 < len(s) < 120},
                    })

print("按 (类, 字段) 统计命中次数：")
for (cls, p), c in found.most_common(40):
    print(f"  {c:5d}  {cls:45s} {p[:60]}")

print("\n样例对象：")
for rec in out[:12]:
    print(f"== {rec['class']}  path_id={rec['path_id']}  {rec['bundle']}")
    for p, v in list(rec["fields"].items())[:40]:
        print(f"    {p[:60]:62s} {v!r}"[:200])

json.dump(out, open("work/iteminfo_probe.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("\n写出 work/iteminfo_probe.json", len(out), "个样例")
