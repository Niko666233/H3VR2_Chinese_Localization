"""找到含指定英文串的对象，打印它的类、字段路径与全部同级字段值。"""
import sys
sys.path.insert(0, "h3vr2zh")
from h3vr2zh import game
from h3vr2zh.scan import unityfs_node_data, script_map, mb_script_pathid
from h3vr2zh.unity import parse_serialized_file, read_object_strict

HDOG = "h3vr2zh/out/backup/20261127-231704/footlong.base.hdog"
NEEDLE = sys.argv[1] if len(sys.argv) > 1 else "Upper Reach"


def walk(o, path=""):
    if isinstance(o, dict):
        for k, v in o.items():
            yield from walk(v, f"{path}.{k}" if path else k)
    elif isinstance(o, list):
        for i, v in enumerate(o):
            yield from walk(v, f"{path}[{i}]")
    elif isinstance(o, str):
        yield path, o


def show(o, path=""):
    if isinstance(o, dict):
        for k, v in o.items():
            yield from show(v, f"{path}.{k}" if path else k)
    elif isinstance(o, list):
        for i, v in enumerate(o):
            yield from show(v, f"{path}[{i}]")
    elif isinstance(o, (str, int, float, bool)):
        yield path, o


found = 0
with open(HDOG, "rb") as f:
    for e in game.hdog_read_directory(f):
        if e["kind"] not in ("UABR", "UABP"):
            continue
        try:
            nodes = unityfs_node_data(f, e["offset"], e["length"])
        except Exception:
            continue
        for n, cab in nodes.items():
            if cab[:7] == b"UnityFS" or NEEDLE.encode() not in cab:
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
                strs = [s for _p, s in walk(val)]
                if not any(NEEDLE in s for s in strs):
                    continue
                try:
                    cls = sm.get(mb_script_pathid(cab, sf, o)[1], f"class{o['class_id']}")
                except Exception:
                    cls = f"class{o['class_id']}"
                print(f"== {e['name'][:40]} {n[-20:]} path_id={o['path_id']} class={cls}")
                for p, v in show(val, cls):
                    if isinstance(v, str) and len(v) < 2:
                        continue
                    print(f"   {p[:70]:72} {v!r}"[:220])
                found += 1
                if found >= 3:
                    raise SystemExit
print("objects:", found)
