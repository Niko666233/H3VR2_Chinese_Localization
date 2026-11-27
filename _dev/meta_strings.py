import os, re, zipfile, collections, json
ROOT = r"C:\Users\niko6\Desktop\Work\H3VR2_Chinese_Localization"
APK = os.path.join(ROOT, "ApkBackup", "com.rustltd.h3vr2.apk")
z = zipfile.ZipFile(APK)
raw = z.read("assets/bin/Data/Managed/Metadata/global-metadata.dat")
print("size", len(raw), "magic", raw[:4].hex())

RUN = re.compile(rb"[\x20-\x7e]{6,120}")
cands = collections.Counter()
for m in RUN.finditer(raw):
    s = m.group(0).decode("ascii")
    if not re.search(r"[a-z]{3,}", s):
        continue
    if " " not in s:
        continue
    if s.count(" ") < 1:
        continue
    # reject identifier-ish
    if any(t in s for t in ("::", "=>", "()", "<>", "{", "}", ".dll", "UnityEngine", "System.", "Version=")):
        continue
    if re.match(r"^[A-Za-z_][A-Za-z0-9_.<>]*$", s.replace(" ", "_")):
        continue
    cands[s] += 1
print("unique candidates:", len(cands))
# heuristics: looks like UI sentence
ui = [s for s in cands if any(w in s.lower() for w in ("press", "click", "select", "spawn", "grab", "drop", "hold", "reload", "shoot", "you ", "your ", "the ", "and ", "not ", "error", "warning", "cannot", "unable", "please", "confirm", "cancel", "loading", "ready", "score", "wave", "level", "ammo", "health", "settings", "option"))]
print("ui-ish:", len(ui))
for s in sorted(ui)[:120]:
    print("  ", s)
json.dump(sorted(cands), open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "meta_cands.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=0)
