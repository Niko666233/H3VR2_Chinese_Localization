import os, sys, zipfile, json, struct
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tools.unity_assets import parse_unityfs, parse_serialized_file, parse_i2, read_aligned_str

ROOT = r"C:\Users\niko6\Desktop\Work\H3VR2_Chinese_Localization"
HERE = os.path.dirname(os.path.abspath(__file__))
APK = os.path.join(ROOT, "ApkBackup", "com.rustltd.h3vr2.apk")
z = zipfile.ZipFile(APK)
b = parse_unityfs(z.read("assets/bin/Data/data.unity3d"))
res = [n["data"] for n in b["nodes"] if n["path"] == "resources.assets"][0]
sf = parse_serialized_file(res)
o = [x for x in sf["objects"] if x["class_id"] == 114 and x["path_id"] == 1667][0]
p = sf["data_offset"] + o["byte_start"]
doc = parse_i2(res[p:p + o["byte_size"]])
langs = [l["name"] for l in doc["mlangs"]]
print("terms", len(doc["terms"]), "langs", len(langs))
print("lang idx:", {i: n for i, n in enumerate(langs)})
recs = []
for i, t in enumerate(doc["terms"]):
    recs.append({"index": i, "term": t["term"], "langs": t["langs"]})
json.dump({"langs": langs, "terms": recs}, open(os.path.join(HERE, "i2_now.json"), "w", encoding="utf-8"), ensure_ascii=False)

# compare against template extracted
old = json.load(open(os.path.join(ROOT, "Workflow", "localization", "extracted", "i2_languages_core.json"), encoding="utf-8"))
old_terms = {r["term"]: r for r in old}
cur_terms = {r["term"]: r for r in recs}
new = [t for t in cur_terms if t not in old_terms]
gone = [t for t in old_terms if t not in cur_terms]
print("\nnew term keys:", len(new), " removed:", len(gone))
for t in new[:50]:
    r = cur_terms[t]
    en = r["langs"][2] if len(r["langs"]) > 2 else ""
    ti = r["langs"][8] if len(r["langs"]) > 8 else ""
    print(f"  NEW {t} | en={en[:50]!r} title={ti[:40]!r}")
print()
for t in gone[:20]:
    print("  GONE", t)
# changed english
changed = []
for t, r in cur_terms.items():
    if t in old_terms:
        o_en = old_terms[t]["en"]; n_en = r["langs"][2] if len(r["langs"]) > 2 else ""
        if o_en != n_en:
            changed.append((t, o_en, n_en))
print("\nenglish changed:", len(changed))
for t, a, b_ in changed[:15]:
    print(f"  {t}\n    old={a[:80]!r}\n    new={b_[:80]!r}")
