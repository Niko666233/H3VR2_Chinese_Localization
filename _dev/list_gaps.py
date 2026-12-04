"""列出新版本扫描后仍未翻译的文本（含层、键、出现次数），按出现次数排序。"""
import collections
import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "h3vr2zh"))
from h3vr2zh.tm import TM  # noqa: E402

DATA = os.path.join(HERE, "h3vr2zh", "data")
EXT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "h3vr2zh", "work", "extracted.json")

ext = json.load(open(EXT, encoding="utf-8"))
tm = TM.load(DATA)
cov = tm.coverage(ext)

for layer in ("i2", "uabp", "uabr"):
    total, done, missing = cov[layer]
    if not missing:
        continue
    # 统计每个未译串出现的次数与所在键
    where = collections.defaultdict(list)
    for rec in ext[layer]:
        if layer == "i2":
            for src, dst in (("en", "en"), ("title_en", "title"), ("desc_en", "desc")):
                t = (rec.get(src) or "").strip()
                if t and not tm.lookup(layer, rec).get(dst):
                    where[t].append(rec.get("term", "?"))
        else:
            t = (rec.get("en") or "").strip()
            if t and not tm.lookup(layer, rec):
                where[t].append(rec.get("key") or rec.get("path_id") or rec.get("name") or "?")
    print(f"\n===== {layer}: {len(missing)} 条未译 =====")
    for text, keys in sorted(where.items(), key=lambda kv: (-len(kv[1]), kv[0])):
        k = keys[0] if len(keys) <= 3 else "%s 等 %d 处" % (keys[0], len(keys))
        print(f"{len(keys):3d}× {text!r}    <- {k}")
