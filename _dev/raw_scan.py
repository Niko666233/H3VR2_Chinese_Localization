"""在整个 hdog 里按“原始解压字节”找字符串（不依赖 TypeTree，发布版对象大多没树）。"""
import sys
sys.path.insert(0, "h3vr2zh")
from h3vr2zh import game
from h3vr2zh.scan import unityfs_node_data

NEEDLES = [b"Upper Reach", b"UNPLANNED", b"ALERT", b"armed with", b"rounds)"]
HDOG = sys.argv[1] if len(sys.argv) > 1 else "h3vr2zh/out/backup/20261127-231704/footlong.base.hdog"

hits = 0
seen = set()
with open(HDOG, "rb") as f:
    for e in game.hdog_read_directory(f):
        if e["kind"] not in ("UABR", "UABP"):
            continue
        try:
            nodes = unityfs_node_data(f, e["offset"], e["length"])
        except Exception:
            continue
        for _n, cab in nodes.items():
            if cab[:7] == b"UnityFS":
                continue
            for nd in NEEDLES:
                if nd not in cab:
                    continue
                i = cab.find(nd)
                ctx = cab[max(0, i - 90):i + 110].decode("utf-8", "replace").replace("\x00", ".")
                key = (e["name"][:40], nd, ctx[:60])
                if key in seen:
                    continue
                seen.add(key)
                print(f"{e['name'][:46]:48} {nd.decode():14} {ctx!r}")
                hits += 1
                if hits > 60:
                    print("... 截断")
                    raise SystemExit
print("命中", hits)
