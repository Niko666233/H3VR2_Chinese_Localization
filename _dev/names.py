import os, sys, zipfile, struct
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tools.unity_assets import parse_unityfs, parse_serialized_file, read_aligned_str

ROOT = r"C:\Users\niko6\Desktop\Work\H3VR2_Chinese_Localization"
APK = os.path.join(ROOT, "ApkBackup", "com.rustltd.h3vr2.apk")
z = zipfile.ZipFile(APK)
b = parse_unityfs(z.read("assets/bin/Data/data.unity3d"))
res = [n["data"] for n in b["nodes"] if n["path"] == "resources.assets"][0]
sf = parse_serialized_file(res)

def mname(raw, o, sf):
    p = sf["data_offset"] + o["byte_start"]
    try:
        s, _ = read_aligned_str(raw, p + 28)
        if all(32 <= ord(c) < 0x3000 for c in s) and "\x00" not in s:
            return s
    except Exception:
        pass
    return None

byname = {}
for o in sf["objects"]:
    if o["class_id"] == 114:
        n = mname(res, o, sf)
        if n is not None:
            byname.setdefault(n, []).append(o["path_id"])

print("named MB objects:", len(byname))
interesting = ("I2", "Font", "TMP", "SDF", "Liberation", "Commodore", "Settings", "Localiz")
for n, pids in sorted(byname.items()):
    if any(k.lower() in n.lower() for k in interesting):
        print(f"  {pids}  {n!r}")
print("\n--- object 1664/1667 ---")
for o in sf["objects"]:
    if o["path_id"] in (1664, 1667, 238, 50, 1672, 1643, 1676):
        print("  pid", o["path_id"], "class", o["class_id"], "size", o["byte_size"], "name", mname(res, o, sf))
