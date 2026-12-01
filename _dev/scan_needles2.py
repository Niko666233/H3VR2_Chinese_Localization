"""对比原版与补丁版 hdog 里几个关键词的存在情况。"""
import mmap
import os
import re

NEEDLES = [b"Work Orders", b"Work Order", b"Playtime", b"Bridge", b"(+"]

CLEAN = re.compile(rb"[^\x20-\x7e\xe4-\xe9\x80-\xbf]+")


def scan(path, needles):
    print(f"\n== {path} ({os.path.getsize(path):,}) ==")
    with open(path, "rb") as f:
        mm = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
        for n in needles:
            hits = []
            i = mm.find(n)
            while i >= 0 and len(hits) < 3:
                hits.append(CLEAN.sub(b"|", mm[max(0, i - 25):i + 45])[:80])
                i = mm.find(n, i + 1)
            if not hits:
                print(f"   {n!r}: 0 处")
            for h in hits:
                print(f"   {n!r}: {h!r}")
        mm.close()


scan("h3vr2zh/out/backup/20261127-231704/footlong.base.hdog", NEEDLES)
scan("h3vr2zh/out/obb/footlong.base.hdog", NEEDLES)
