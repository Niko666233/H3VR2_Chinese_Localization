import os, sys, json, struct, collections, pickle
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tools.unity_assets import (parse_unityfs, parse_serialized_file, read_aligned_str,
                                read_typetree_value, read_hdog_directory, lz4_decompress)

ROOT = r"C:\Users\niko6\Desktop\Work\H3VR2_Chinese_Localization"
HDOG = os.path.join(ROOT, "ApkBackup", "footlong.base.hdog")
CACHE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "uabp_cab.bin")

def extract_uabp_entry():
    if os.path.exists(CACHE):
        return open(CACHE, "rb").read()
    with open(HDOG, "rb") as f:
        entries = read_hdog_directory(f)
        e = [x for x in entries if x["kind"] == "UABP"][0]
        f.seek(e["offset"]); blob = f.read(e["length"])
    uf = parse_unityfs(blob)
    for n in uf["nodes"]:
        if n["flags"] == 4 or n["path"].endswith((".assets", ".bundle")):
            open(CACHE, "wb").write(n["data"])
            print("node:", n["path"], len(n["data"]))
            return n["data"]
    raise SystemExit("no cab node")

raw = extract_uabp_entry()
sf = parse_serialized_file(raw)
print("objects:", len(sf["objects"]), "types:", len(sf["types"]), "ver:", sf["ver"], sf["u_ver"])
print("class_id histogram:", collections.Counter(o["class_id"] for o in sf["objects"]).most_common(10))

scripts = {}
for o in sf["objects"]:
    if o["class_id"] == 115:
        p = sf["data_offset"] + o["byte_start"]
        _, p = read_aligned_str(raw, p); p += 20
        cn, p = read_aligned_str(raw, p)
        ns, p = read_aligned_str(raw, p)
        scripts[o["path_id"]] = f"{ns}.{cn}" if ns else cn

# script path id per type_id (MonoBehaviour type tree often shared)
print("distinct scripts:", len(scripts))
mb = [o for o in sf["objects"] if o["class_id"] == 114]
print("MonoBehaviours:", len(mb))

cls_count = collections.Counter()
sc_to_pid = {}
for o in mb:
    p = sf["data_offset"] + o["byte_start"]
    sc_p = struct.unpack_from("<q", raw, p + 20)[0]
    cls_count[scripts.get(sc_p, f"<{sc_p}>")] += 1
print("\nTop MonoBehaviour classes:")
for c, n in cls_count.most_common(60):
    print(f"  {n:5d}  {c}")
print("\nAll classes:", len(cls_count))
