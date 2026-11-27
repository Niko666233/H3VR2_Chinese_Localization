import os, sys, re, zipfile, json, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tools.unity_assets import parse_unityfs

ROOT = r"C:\Users\niko6\Desktop\Work\H3VR2_Chinese_Localization"
APK = os.path.join(ROOT, "ApkBackup", "com.rustltd.h3vr2.apk")
z = zipfile.ZipFile(APK)
b = parse_unityfs(z.read("assets/bin/Data/data.unity3d"))
nodes = {n["path"]: n["data"] for n in b["nodes"]}

RUN = re.compile(rb"[\x20-\x7e\xc2-\xf4][\x20-\x7e\x80-\xbf]{4,200}")
looks = re.compile(r"^[A-Z][a-z]+( [A-Za-z0-9'&.,:!?/-]+)+[.!?]?$|^[A-Za-z][A-Za-z0-9 ,'&.:!?()/+-]{6,}$")

def harvest(raw, min_words=2):
    out = []
    for m in RUN.finditer(raw):
        try:
            s = m.group(0).decode("utf-8")
        except UnicodeDecodeError:
            continue
        if not (6 <= len(s) <= 200):
            continue
        if not re.search(r"[A-Za-z]{3,}", s):
            continue
        words = s.split()
        if len(words) < min_words:
            continue
        # require lowercase words to avoid class names
        if not any(w.islower() for w in words):
            continue
        out.append(s)
    return out

for name in ["resources.assets", "level0", "sharedassets0.assets", "globalgamemanagers.assets"]:
    raw = nodes[name]
    hs = harvest(raw)
    c = collections.Counter(hs)
    print(f"\n=== {name}: {len(hs)} raw hits, {len(c)} unique")
    for s, n in c.most_common(25):
        print(f"   {n:3d} {s[:110]}")
