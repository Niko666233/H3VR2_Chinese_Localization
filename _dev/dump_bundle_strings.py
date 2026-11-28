"""dump 某个 bundle 里所有对象的字符串字段（需要 TypeTree；prefab bundle 通常有）。"""
import sys
sys.path.insert(0, "h3vr2zh")
from h3vr2zh import game
from h3vr2zh.scan import unityfs_node_data, script_map, mb_script_pathid
from h3vr2zh.unity import parse_serialized_file, read_object_strict

HDOG = "h3vr2zh/out/backup/20261127-231704/footlong.base.hdog"
want = sys.argv[1]


def walk(o, path=""):
    if isinstance(o, dict):
        for k, v in o.items():
            yield from walk(v, f"{path}.{k}" if path else k)
    elif isinstance(o, list):
        for i, v in enumerate(o):
            yield from walk(v, f"{path}[{i}]")
    elif isinstance(o, str):
        yield path, o


with open(HDOG, "rb") as f:
    for e in game.hdog_read_directory(f):
        if want not in e["name"]:
            continue
        print("BUNDLE:", e["name"])
        try:
            nodes = unityfs_node_data(f, e["offset"], e["length"])
        except Exception as ex:
            print("  err", ex)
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
                for path, s in walk(val, cls):
                    if len(s) < 2 or s.startswith("m_"):
                        continue
                    print(f"  {o['path_id']:>22} {cls[:40]:42} {path[:60]:62} {s[:100]!r}")
