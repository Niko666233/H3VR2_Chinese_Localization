import sys, os, re
sys.path.insert(0, r"C:\Users\niko6\Desktop\Work\H3VR2_Chinese_Localization\h3vr2zh")
from h3vr2zh import game
from h3vr2zh.scan import unityfs_node_data, script_map, mb_script_pathid
from h3vr2zh.unity import parse_serialized_file, read_aligned_str, read_object_strict

GAME = os.path.expanduser(r"~\AppData\Local\Venture\games\com.rustltd.h3vr2\200542")
NEEDLE = re.compile(rb"Return[ \w]*to[ \w]*Title|Return to|TITLE|Title", re.I)

for hdog in ("footlong.base.hdog", "footlong.preorder_meta.hdog"):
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
                if b"Return" not in cab and b"TITLE" not in cab:
                    continue
                try:
                    sf = parse_serialized_file(cab)
                    scripts = script_map(cab, sf)
                except Exception:
                    continue
                for o in sf["objects"]:
                    if o["class_id"] != 114:
                        continue
                    q = sf["data_offset"] + o["byte_start"]
                    body = cab[q:q + o["byte_size"]]
                    if b"Return" not in body and b"TITLE" not in body and b"Title" not in body:
                        continue
                    cls = scripts.get(mb_script_pathid(cab, sf, o)[1], "?")
                    try:
                        name, _ = read_aligned_str(cab, q + 28)
                    except Exception:
                        name = "?"
                    tt = sf["types"][o["type_id"]]["nodes"]
                    val = read_object_strict(cab, q, tt, o["byte_size"]) if tt else None
                    printed = False
                    if val:
                        for k, v in val.items():
                            if isinstance(v, str) and re.search(r"return|title", v, re.I):
                                if not printed:
                                    print(f"[{hdog}] {e['name']} obj={o['path_id']} {cls} name={name!r}")
                                    printed = True
                                print(f"     {k} = {v!r}")
                    if not printed and (b"Return" in body or b"TITLE" in body):
                        print(f"[{hdog}] {e['name']} obj={o['path_id']} {cls} name={name!r} (raw hit, no typetree field)")
