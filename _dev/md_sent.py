"""列出 global-metadata.dat 里所有“句子型”英文串（NUL 分隔），用于找代码内文本（如 NPC 对话）。"""
import os, re, sys, zipfile, json

APK = os.path.expanduser(r"~\AppData\Local\Venture\games\com.rustltd.h3vr2\200542\com.rustltd.h3vr2.apk")
md = zipfile.ZipFile(APK).read("assets/bin/Data/Managed/Metadata/global-metadata.dat")

WORD = re.compile(rb"^[\x20-\x7e\xc2-\xf4\x80-\xbf]*$")
SENT = re.compile(r"[A-Za-z]{2,}")
out = []
for m in re.finditer(rb"[^\x00]{4,600}", md):
    run = m.group()
    try:
        s = run.decode("utf-8")
    except UnicodeDecodeError:
        continue
    if not WORD.match(run):
        continue
    if s.count(" ") < 2:
        continue
    if "_" in s or "::" in s or "://" in s:
        continue
    if len(SENT.findall(s)) < 3:
        continue
    if not re.match(r"^[A-Z0-9\"'(]", s):
        continue
    out.append((m.start(), s))

seen = {}
for off, s in out:
    seen.setdefault(s.strip(), off)
print(f"候选 {len(out)} 条 / 唯一 {len(seen)} 条")
json.dump({k: v for k, v in seen.items()}, open(os.path.join(os.path.dirname(__file__), "..", "work", "md_sentences.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=0)
for s, off in sorted(seen.items(), key=lambda kv: kv[1]):
    print(f"{off:>9}  {s[:110]}")