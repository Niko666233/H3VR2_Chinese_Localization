import os, sys, re, zipfile, struct, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tools.unity_assets import parse_unityfs, parse_serialized_file, parse_i2

ROOT = r"C:\Users\niko6\Desktop\Work\H3VR2_Chinese_Localization"
HERE = os.path.dirname(os.path.abspath(__file__))
APK = os.path.join(ROOT, "ApkBackup", "com.rustltd.h3vr2.apk")
z = zipfile.ZipFile(APK)
b = parse_unityfs(z.read("assets/bin/Data/data.unity3d"))
res = [n["data"] for n in b["nodes"] if n["path"] == "resources.assets"][0]

def try_i2(raw, p, size):
    try:
        doc = parse_i2(raw[p:p + size])
    except Exception:
        return None
    terms = doc["terms"]
    if len(terms) < 3:
        return None
    keyish = sum(1 for t in terms if "/" in t["term"])
    if keyish < len(terms) * 0.5:
        return None
    return doc

for label, raw in [("resources.assets", res)]:
    sf = parse_serialized_file(raw)
    print(label, "objects", len(sf["objects"]))
    found = []
    for o in sf["objects"]:
        if o["class_id"] != 114:
            continue
        p = sf["data_offset"] + o["byte_start"]
        doc = try_i2(raw, p, o["byte_size"])
        if doc:
            found.append((o["path_id"], len(doc["terms"]), len(doc["mlangs"]),
                          [l["name"] for l in doc["mlangs"]], o["byte_size"]))
    for f in found:
        print("  I2 at", f[0], "terms", f[1], "langs", f[2], f[3], "size", f[4])
