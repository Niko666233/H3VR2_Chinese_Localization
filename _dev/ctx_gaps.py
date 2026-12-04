"""打印指定英文串在扫描结果里的完整上下文（层/包/对象/字段/次数）。"""
import collections
import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXT = os.path.join(HERE, "h3vr2zh", "work", "extracted.json")
TARGETS = sys.argv[1:]

ext = json.load(open(EXT, encoding="utf-8"))
for t in TARGETS:
    print(f"\n===== {t!r} =====")
    n = 0
    for layer in ("uabp", "uabr", "i2"):
        for rec in ext[layer]:
            hay = " ".join(str(v) for v in rec.values() if isinstance(v, str))
            if t not in hay:
                continue
            n += 1
            if n > 6:
                continue
            keys = {k: v for k, v in rec.items() if k in ("name", "key", "path_id", "field", "obj", "bundle", "term", "type")}
            print(f"  [{layer}] {keys}")
    print("  共", n, "条")
