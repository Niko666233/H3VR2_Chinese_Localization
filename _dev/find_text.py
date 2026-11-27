import sys, os, re, zipfile, struct
sys.path.insert(0, r"C:\Users\niko6\Desktop\Work\H3VR2_Chinese_Localization\h3vr2zh")
from h3vr2zh import game
from h3vr2zh.scan import unityfs_node_data, script_map, mb_script_pathid
from h3vr2zh.unity import parse_unityfs, parse_serialized_file, read_aligned_str, read_object_strict

NEEDLES = [b"Return to Title", b"Resume", b"Unstuck"]
GAME = os.path.expanduser(r"~\AppData\Local\Venture\games\com.rustltd.h3vr2\200542")
APK = os.path.join(GAME, "com.rustltd.h3vr2.apk")

print("=== APK data.unity3d nodes ===")
with zipfile.ZipFile(APK) as z:
    du = parse_unityfs(z.read("assets/bin/Data/data.unity3d"))
for n in du["nodes"]:
    for nd in NEEDLES:
        idx = n["data"].find(nd)
        while idx != -1:
            print(f"  {n['path']}: {nd!r} @ {idx}")
            idx = n["data"].find(nd, idx + 1)

print("=== hdog bundles ===")
for hdog in ["footlong.base.hdog", "footlong.preorder_meta.hdog"]:
    p = os.path.join(GAME, hdog)
    if not os.path.exists(p):
        continue
    with open(p, "rb") as f:
        entries = game.hdog_read_directory(f)
        for e in entries:
            if e["kind"] not in ("UABP", "UABR"):
                continue
            try:
                nodes = unityfs_node_data(f, e["offset"], e["length"])
            except Exception:
                continue
            for npath, cab in nodes.items():
                if cab[:7] == b"UnityFS":
                    continue
                hits = [nd for nd in NEEDLES if nd in cab]
                if not hits:
                    continue
                print(f"\n  [{hdog}] {e['kind']} {e['name']} node={npath} hits={hits}")
                try:
                    sf = parse_serialized_file(cab)
                    scripts = script_map(cab, sf)
                except Exception as ex:
                    print("    parse fail", ex)
                    continue
                for o in sf["objects"]:
                    if o["class_id"] != 114:
                        continue
                    q = sf["data_offset"] + o["byte_start"]
                    body = cab[q:q + o["byte_size"]]
                    if not any(nd in body for nd in NEEDLES):
                        continue
                    sc = mb_script_pathid(cab, sf, o)[1]
                    cls = scripts.get(sc, "?")
                    try:
                        name, _ = read_aligned_str(cab, q + 28)
                    except Exception:
                        name = "?"
                    print(f"    obj {o['path_id']} class={cls} name={name!r} size={o['byte_size']}")
                    tt = sf["types"][o["type_id"]]["nodes"]
                    val = read_object_strict(cab, q, tt, o["byte_size"]) if tt else None
                    if val:
                        for k, v in val.items():
                            if isinstance(v, str) and any(nd.decode() in v for nd in NEEDLES):
                                print(f"        {k} = {v!r}")
                    # 所属 GameObject 上是否有 Localize
                    _, go_p = struct.unpack_from("<iq", cab, q)
                    for o2 in sf["objects"]:
                        if o2["class_id"] != 114:
                            continue
                        q2 = sf["data_offset"] + o2["byte_start"]
                        _, go2 = struct.unpack_from("<iq", cab, q2)
                        if go2 != go_p:
                            continue
                        sc2 = mb_script_pathid(cab, sf, o2)[1]
                        c2 = scripts.get(sc2, "?")
                        if "Localize" in c2:
                            print(f"        ↳ 同 GameObject 上有 {c2}")
