import sys, os, struct
sys.path.insert(0, r"C:\Users\niko6\Desktop\Work\H3VR2_Chinese_Localization\h3vr2zh")
from h3vr2zh import game
from h3vr2zh.scan import unityfs_node_data, script_map, mb_script_pathid
from h3vr2zh.unity import parse_serialized_file, read_aligned_str, read_object_strict

GAME = os.path.expanduser(r"~\AppData\Local\Venture\games\com.rustltd.h3vr2\200542")
HDOG = os.path.join(GAME, "footlong.base.hdog")

with open(HDOG, "rb") as f:
    ents = {e["name"]: e for e in game.hdog_read_directory(f)}
    for bname in ("footlong.base_StartScreen", "footlong.base_Hub", "footlong.base_Facility"):
        e = ents[bname]
        nodes = unityfs_node_data(f, e["offset"], e["length"])
        for npath, cab in nodes.items():
            if cab[:7] == b"UnityFS":
                continue
            sf = parse_serialized_file(cab)
            scripts = script_map(cab, sf)
            # 先定位 m_text == 'Resume' 的对象
            targets = []
            for o in sf["objects"]:
                if o["class_id"] != 114:
                    continue
                q = sf["data_offset"] + o["byte_start"]
                body = cab[q:q + o["byte_size"]]
                idx = body.find(b"Resume")
                if idx < 4 or struct.unpack_from("<i", body, idx - 4)[0] != 6:
                    continue
                targets.append(o)
            for o in targets:
                q = sf["data_offset"] + o["byte_start"]
                go_fid, go_pid = struct.unpack_from("<iq", cab, q)
                name, _ = read_aligned_str(cab, q + 28)
                print(f"\n[{bname}] Resume 对象 path_id={o['path_id']} go=({go_fid},{go_pid}) name={name!r}")
                # 列出该 GameObject 上的所有组件
                for o2 in sf["objects"]:
                    if o2["class_id"] != 114:
                        continue
                    q2 = sf["data_offset"] + o2["byte_start"]
                    fid2, gid2 = struct.unpack_from("<iq", cab, q2)
                    if gid2 != go_pid or fid2 != go_fid:
                        continue
                    cls = scripts.get(mb_script_pathid(cab, sf, o2)[1], "?")
                    nm2, _ = read_aligned_str(cab, q2 + 28)
                    extra = ""
                    tt = sf["types"][o2["type_id"]]["nodes"]
                    if "Localize" in cls and tt:
                        v = read_object_strict(cab, q2, tt, o2["byte_size"])
                        if v:
                            extra = f"  mTerm={v.get('mTerm')!r} prefix={v.get('TermPrefix')!r}"
                    print(f"    comp {o2['path_id']:>6} {cls} name={nm2!r}{extra}")
                # GameObject 名称
                for o3 in sf["objects"]:
                    if o3["class_id"] == 1:
                        q3 = sf["data_offset"] + o3["byte_start"]
                        cc = struct.unpack_from("<i", cab, q3)[0]
                        if o3["path_id"] == go_pid:
                            gname, _ = read_aligned_str(cab, q3 + 4 + cc * 12 + 4)
                            print(f"    GameObject {o3['path_id']} name={gname!r}")
                break
        break
