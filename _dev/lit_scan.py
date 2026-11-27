import struct, zipfile, os, re

APK = os.path.expanduser(r"~\AppData\Local\Venture\games\com.rustltd.h3vr2\200542\com.rustltd.h3vr2.apk")
md = zipfile.ZipFile(APK).read("assets/bin/Data/Managed/Metadata/global-metadata.dat")

TARGETS = [b"Resume", b"Return To Menu", b"Return to Title", b"Unstuck", b"Start Challenge",
           b"Quit", b"Options", b"Back", b"Main Menu", b"Return To Title"]


def run_bounds(buf, i, ln):
    s = i
    while s > 0 and buf[s - 1] != 0:
        s -= 1
    e = i + ln
    while e < len(buf) and buf[e] != 0:
        e += 1
    return s, e


ID = re.compile(rb"^[A-Za-z_][A-Za-z0-9_.<>`|\[\],+*& ]*$")

for t in TARGETS:
    print(f"=== {t!r}  len={len(t)}")
    i = md.find(t)
    while i != -1:
        s, e = run_bounds(md, i, len(t))
        run = md[s:e]
        kind = "IDENT" if (ID.match(run) and b" " not in run) else "LITERAL"
        ctx = md[max(0, i - 30):i + len(t) + 30].decode("utf-8", "replace")
        print(f"  @{i:>9} {kind:7s} run={run[:60]!r}")
        print(f"              ctx={ctx!r}")
        i = md.find(t, i + 1)
