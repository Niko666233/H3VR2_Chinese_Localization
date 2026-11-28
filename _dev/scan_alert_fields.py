"""在大 bundle 里找“疑似警报/公告文本”的字段名，并试着读数（容错）。"""
import re
import sys

sys.path.insert(0, "h3vr2zh")
from h3vr2zh import game, managed
from h3vr2zh.scan import unityfs_node_data, script_map, mb_script_pathid
from h3vr2zh.unity import parse_serialized_file

HDOG = "h3vr2zh/out/backup/20261127-231704/footlong.base.hdog"
PAT = re.compile(r"(alert|announce|ticker|broadcast|message|notice|warning)", re.I)

with open(HDOG, "rb") as f:
    for e in game.hdog_read_directory(f):
        if e["name"] != "footlong.base" or e["kind"] not in ("UABR", "UABP"):
            continue
        nodes = unityfs_node_data(f, e["offset"], e["length"])
        for n, cab in nodes.items():
            if cab[:7] == b"UnityFS":
                continue
            sf = parse_serialized_file(cab)
            sm = script_map(cab, sf)
            for o in sf["objects"]:
                tt = sf["types"][o["type_id"]]["nodes"]
                if not tt:
                    continue
                names = [nd["name"] for nd in tt if nd["level"] == 1]
                hits = [nm for nm in names if PAT.search(nm)]
                if not hits:
                    continue
                try:
                    cls = sm.get(mb_script_pathid(cab, sf, o)[1], f"class{o['class_id']}")
                except Exception:
                    cls = f"class{o['class_id']}"
                p = sf["data_offset"] + o["byte_start"]
                fields = managed.read_fields_tolerant(cab, p, tt)
                got = {nm: v for nm, _off, v in fields if nm in hits}
                print(f"{cls[:46]:48} {o['path_id']:>22} {got}")
        break
