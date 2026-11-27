import os, sys, json, struct, zipfile, collections, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tools.unity_assets import parse_unityfs, parse_serialized_file, read_aligned_str, read_typetree_value

ROOT = r"C:\Users\niko6\Desktop\Work\H3VR2_Chinese_Localization"
HERE = os.path.dirname(os.path.abspath(__file__))
APK = os.path.join(ROOT, "ApkBackup", "com.rustltd.h3vr2.apk")

z = zipfile.ZipFile(APK)
b = parse_unityfs(z.read("assets/bin/Data/data.unity3d"))
nodes = {n["path"]: n["data"] for n in b["nodes"]}

GUID = re.compile(r"^[0-9a-f]{16,32}$")
def natural(s):
    if not isinstance(s, str) or not (2 <= len(s) <= 400):
        return False
    if "://" in s or GUID.match(s) or s.startswith("UnityEngine.") or "Version=" in s:
        return False
    if "/" in s and " " not in s: return False
    if not re.search(r"[A-Za-z]{2,}", s): return False
    return True

def walk(val, prefix=""):
    if isinstance(val, str):
        yield prefix, val
    elif isinstance(val, list):
        for i, v in enumerate(val):
            yield from walk(v, f"{prefix}[{i}]")
    elif isinstance(val, dict):
        for k, v in val.items():
            yield from walk(v, f"{prefix}.{k}" if prefix else k)

for name, raw in nodes.items():
    if name.endswith(".resS") or not name.endswith((".assets", "")) :
        pass
    try:
        sf = parse_serialized_file(raw)
    except Exception as e:
        print(f"== {name}: parse fail {e}")
        continue
    scripts = {}
    for o in sf["objects"]:
        if o["class_id"] == 115:
            p = sf["data_offset"] + o["byte_start"]
            _, p = read_aligned_str(raw, p); p += 20
            cn, p = read_aligned_str(raw, p)
            ns, p = read_aligned_str(raw, p)
            scripts[o["path_id"]] = f"{ns}.{cn}" if ns else cn
    hist = collections.Counter(o["class_id"] for o in sf["objects"])
    print(f"\n== {name}: {len(sf['objects'])} objs, types={len(sf['types'])}, tt={sf['enable_type_tree']}")
    print("   classes:", hist.most_common(12))
    # text-bearing components
    hits = collections.Counter()
    samples = {}
    for o in sf["objects"]:
        if o["class_id"] != 114:
            continue
        p = sf["data_offset"] + o["byte_start"]
        sc = struct.unpack_from("<q", raw, p + 20)[0]
        cls = scripts.get(sc, f"<{sc}>")
        hits[cls] += 1
    top = [c for c in hits.most_common(8)]
    print("   top mono scripts:", top)
    for key in ("TMPro.TextMeshProUGUI", "TMPro.TextMeshPro", "UnityEngine.UI.Text", "UnityEngine.TextMesh"):
        if key in hits:
            print("   **", key, hits[key])
