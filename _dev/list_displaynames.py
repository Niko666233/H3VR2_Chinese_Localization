"""列出资产里所有 _displayName / displayName 值，按需过滤，方便决定哪些要进词表。"""
import sys

sys.path.insert(0, "h3vr2zh")
from h3vr2zh import game, managed
from h3vr2zh.scan import unityfs_node_data
from h3vr2zh.unity import parse_serialized_file

HDOG = "h3vr2zh/out/backup/20261127-231704/footlong.base.hdog"
KEY = sys.argv[1] if len(sys.argv) > 1 else "Magazine"
FIELDS = ("displayName", "_displayName")

seen = {}
cache = {}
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
            for o in sf["objects"]:
                tid = o["type_id"]
                has = cache.get(tid)
                if has is None:
                    tt = sf["types"][tid]["nodes"]
                    has = bool(tt) and any(nd["name"] in FIELDS for nd in tt if nd["level"] == 1)
                    cache[tid] = has
                if not has:
                    continue
                tt = sf["types"][tid]["nodes"]
                p = sf["data_offset"] + o["byte_start"]
                for name, _off, val in managed.read_fields_tolerant(cab, p, tt):
                    if name in FIELDS and isinstance(val, str) and KEY.lower() in val.lower():
                        seen[val] = seen.get(val, 0) + 1

for v, c in sorted(seen.items()):
    print(f"{c:3}  {v}")
print("共", len(seen), "个不同值")
