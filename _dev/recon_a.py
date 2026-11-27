import os, sys, json, struct, collections, gzip, zipfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tools.unity_assets import (parse_unityfs, parse_serialized_file, read_aligned_str,
                                read_typetree_value, read_hdog_directory, lz4_decompress, read_cstr)

ROOT = r"C:\Users\niko6\Desktop\Work\H3VR2_Chinese_Localization"
HDOG = os.path.join(ROOT, "ApkBackup", "footlong.base.hdog")

with open(HDOG, "rb") as f:
    entries = read_hdog_directory(f)
print("hdog entries:", len(entries))
print(collections.Counter(e["kind"] for e in entries))
for e in sorted(entries, key=lambda x: -x["length"])[:12]:
    print(f'  {e["kind"]} {e["length"]/1e6:8.2f} MB  {e["name"]}')

# INFO entry content
info = [e for e in entries if e["kind"] == "INFO"]
print("\nINFO entries:", [(e["name"], e["length"]) for e in info])
if info:
    with open(HDOG, "rb") as f:
        f.seek(info[0]["offset"]); blob = f.read(info[0]["length"])
    t = gzip.decompress(blob).decode("utf-8", "replace")
    print("INFO sample:", t[:600])
