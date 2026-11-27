"""统计 333 条自定义字段记录在构建产物里是否真的变成了中文。"""
import sys, os, json, collections
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "h3vr2zh"))

from h3vr2zh import game
from h3vr2zh.scan import unityfs_node_data, script_map, mb_script_pathid, walk_strings
from h3vr2zh.unity import parse_serialized_file, read_object_strict
from h3vr2zh.build import load_typetrees

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # 工程根
EXT = json.load(open(os.path.join(ROOT, "work", "extracted.json"), encoding="utf-8"))
HDOG = sys.argv[1]
tt = load_typetrees()

want = collections.defaultdict(dict)      # node -> {pid: rec}
for r in EXT["uabr"]:
    if r.get("field"):
        want[r["node"]][r["path_id"]] = r

ok = miss = unread = 0
fails = collections.Counter()
with open(HDOG, "rb") as f:
    for ent in game.hdog_read_directory(f):
        if ent["kind"] != "UABR":
            continue
        nodes = unityfs_node_data(f, ent["offset"], ent["length"])
        for npath, cab in nodes.items():
            recs = want.get(npath)
            if not recs or cab[:7] == b"UnityFS":
                continue
            sf = parse_serialized_file(cab)
            sm = script_map(cab, sf)
            for o in sf["objects"]:
                r = recs.get(o["path_id"])
                if not r or o["class_id"] != 114:
                    continue
                p = sf["data_offset"] + o["byte_start"]
                cls = sm.get(mb_script_pathid(cab, sf, o)[1], "")
                t = sf["types"][o["type_id"]]["nodes"] or tt.get(cls) or tt.get(r["class"])
                v = read_object_strict(cab, p, t, o["byte_size"]) if t else None
                if v is None:
                    unread += 1
                    fails[(r["class"], "unread")] += 1
                    continue
                val = ""
                for path, sv in walk_strings(v):
                    if path == r["field"]:
                        val = sv
                        break
                if any("\u4e00" <= ch <= "\u9fff" for ch in val):
                    ok += 1
                else:
                    miss += 1
                    fails[(r["class"], r["field"])] += 1
print(f"字段记录 {sum(len(v) for v in want.values())} 条 -> 中文 {ok} / 仍英文 {miss} / 读不出 {unread}")
for k, n in fails.most_common(15):
    print("  ", n, k)