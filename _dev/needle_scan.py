"""按关键词在整个 hdog 里找字符串（所有类、所有字段），用于定位“日志里也没有”的文本。"""
import sys
sys.path.insert(0, "h3vr2zh")
from h3vr2zh import game
from h3vr2zh.scan import unityfs_node_data, script_map, mb_script_pathid
from h3vr2zh.unity import parse_serialized_file, read_object_strict

NEEDLES = ["Upper Reach", "armed with", "UNPLANNED", "rounds)"]
HDOG = "h3vr2zh/out/backup/20261127-231704/footlong.base.hdog"


def walk(o, path=""):
    if isinstance(o, dict):
        for k, v in o.items():
            yield from walk(v, f"{path}.{k}" if path else k)
    elif isinstance(o, list):
        for i, v in enumerate(o):
            yield from walk(v, f"{path}[{i}]")
    elif isinstance(o, str):
        yield path, o


hits = 0
with open(HDOG, "rb") as f:
    for e in game.hdog_read_directory(f):
        if e["kind"] not in ("UABR", "UABP"):
            continue
        try:
            nodes = unityfs_node_data(f, e["offset"], e["length"])
        except Exception:
            continue
        for _n, cab in nodes.items():
            if cab[:7] == b"UnityFS":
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
                if not isinstance(val, dict):
                    continue
                try:
                    cls = sm.get(mb_script_pathid(cab, sf, o)[1], f"class{o['class_id']}")
                except Exception:
                    cls = f"class{o['class_id']}"
                for path, s in walk(val):
                    if not any(n in s for n in NEEDLES):
                        continue
                    print(f"{e['name'][:44]:46} {cls[:36]:38} {path[:46]:48} {s[:90]!r}")
                    hits += 1
                    if hits > 40:
                        print("... 截断")
                        raise SystemExit
print("命中", hits)