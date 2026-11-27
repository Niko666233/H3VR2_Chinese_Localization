"""统计 Localize 组件引用的 term 是否都在 I2Languages 词表里（缺 term => 运行时回退英文预制体文本）。"""
import sys, os, json, collections, re, struct
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "h3vr2zh"))

from h3vr2zh import game
from h3vr2zh.scan import unityfs_node_data, script_map, mb_script_pathid, walk_strings
from h3vr2zh.unity import parse_serialized_file, read_object_strict
from h3vr2zh.build import load_typetrees

ROOT = HERE
EXT = json.load(open(os.path.join(ROOT, "work", "extracted.json"), encoding="utf-8"))
terms = {r["term"] for r in EXT["i2"]}
cats = {r["category"] for r in EXT["i2"]}
GAME = os.path.expanduser("~") + r"\AppData\Local\Venture\games\com.rustltd.h3vr2\200542"
tt = load_typetrees()

missing = collections.Counter()
total = 0
HD = ("footlong.base.hdog", "footlong.preorder_meta.hdog")

# 第一遍：全局收集 MonoScript（UABR 的 MonoScript 常在包外）
ext = {}
for hdog in HD:
    with open(os.path.join(GAME, hdog), "rb") as f:
        for ent in game.hdog_read_directory(f):
            if ent["kind"] not in ("UABP", "UABR"):
                continue
            nodes = unityfs_node_data(f, ent["offset"], ent["length"])
            for npath, cab in nodes.items():
                if cab[:7] == b"UnityFS":
                    continue
                try:
                    sf = parse_serialized_file(cab)
                except Exception:
                    continue
                ext.update(script_map(cab, sf))
print("全局 MonoScript:", len(ext))

for hdog in HD:
    with open(os.path.join(GAME, hdog), "rb") as f:
        for ent in game.hdog_read_directory(f):
            if ent["kind"] not in ("UABP", "UABR"):
                continue
            nodes = unityfs_node_data(f, ent["offset"], ent["length"])
            for npath, cab in nodes.items():
                if cab[:7] == b"UnityFS":
                    continue
                try:
                    sf = parse_serialized_file(cab)
                except Exception:
                    continue
                sm = dict(ext)
                sm.update(script_map(cab, sf))
                for o in sf["objects"]:
                    if o["class_id"] != 114:
                        continue
                    cls = sm.get(mb_script_pathid(cab, sf, o)[1], "")
                    if cls != "I2.Loc.Localize":
                        continue
                    p = sf["data_offset"] + o["byte_start"]
                    t = sf["types"][o["type_id"]]["nodes"] or tt.get(cls)
                    v = read_object_strict(cab, p, t, o["byte_size"]) if t else None
                    if not v:
                        continue
                    total += 1
                    term = (v.get("Term") or "").strip()
                    if not term:
                        continue
                    if term not in terms:
                        missing[term] += 1
print(f"Localize 组件 {total} 个；缺 term {len(missing)} 种 / {sum(missing.values())} 处")
for k, n in missing.most_common(40):
    print(f"  {n:3d}  {k}")