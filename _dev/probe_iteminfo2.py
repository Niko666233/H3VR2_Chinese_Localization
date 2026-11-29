"""只统计：Czechoslovakia / Firing Modes / Blowback 出现在哪个类的哪个字段。"""
import collections
import os
import sys

sys.path.insert(0, "h3vr2zh")
from h3vr2zh import game
from h3vr2zh.scan import unityfs_node_data, script_map, mb_script_pathid
from h3vr2zh.unity import parse_serialized_file, read_object_strict

GAME = os.path.expandvars(r"%LOCALAPPDATA%\Venture\games\com.rustltd.h3vr2\200542")
HDOGS = [os.path.join(GAME, "footlong.base.hdog"), os.path.join(GAME, "footlong.preorder_meta.hdog")]
NEEDLES = ["Czechoslovakia", "Firing Modes", "Blowback", "Fire Modes", "Action"]


def walk(o, path=""):
    if isinstance(o, dict):
        for k, v in o.items():
            yield from walk(v, f"{path}.{k}" if path else k)
    elif isinstance(o, list):
        for i, v in enumerate(o):
            yield from walk(v, f"{path}[{i}]")
    elif isinstance(o, str):
        yield path, o


stats = collections.Counter()
samples = {}
for hdog in HDOGS:
    print("== 扫", os.path.basename(hdog), flush=True)
    with open(hdog, "rb") as f:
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
                if not any(x.encode() in cab for x in NEEDLES):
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
                    if not isinstance(val, (dict, list)):
                        continue
                    for p, s in walk(val):
                        for nm in NEEDLES:
                            if nm in s:
                                try:
                                    cls = sm.get(mb_script_pathid(cab, sf, o)[1], f"class{o['class_id']}")
                                except Exception:
                                    cls = f"class{o['class_id']}"
                                key = (nm, cls, p.split(".")[-1])
                                stats[key] += 1
                                samples.setdefault(key, s[:80])

print("\n命中统计（needle / 类 / 字段名）：")
for (nm, cls, fld), c in stats.most_common(40):
    print(f"  {nm:16s} {cls:46s} {fld:26s} x{c:4d}  例: {samples[(nm, cls, fld)]!r}")
