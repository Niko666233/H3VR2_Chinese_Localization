"""全 hdog 扫描：找 PathID -8339163955676205152（LedSign.textRendererPrefab）在哪个包里，
并打印它的 TMP 字段（字体资产、字号）。"""
import sys, os
sys.path.insert(0, "h3vr2zh")
from h3vr2zh import game
from h3vr2zh.scan import unityfs_node_data, script_map, mb_script_pathid
from h3vr2zh.unity import parse_serialized_file, read_object_strict

TARGET = -8339163955676205152
GAME = os.path.expanduser("~") + r"\AppData\Local\Venture\games\com.rustltd.h3vr2\200542"
HDOG = os.path.join(GAME, "footlong.base.hdog")

with open(HDOG, "rb") as f:
    for e in game.hdog_read_directory(f):
        if e["kind"] not in ("UABR", "UABP"):
            continue
        try:
            nodes = unityfs_node_data(f, e["offset"], e["length"])
        except Exception:
            continue
        for n, cab in nodes.items():
            if cab[:7] == b"UnityFS":
                continue
            try:
                sf = parse_serialized_file(cab)
            except Exception:
                continue
            for o in sf["objects"]:
                if o["path_id"] != TARGET:
                    continue
                try:
                    sm = script_map(cab, sf)
                    cls = sm.get(mb_script_pathid(cab, sf, o)[1], "?")
                except Exception:
                    cls = "?"
                print("命中:", e["name"], "/", n, "class_id", o["class_id"], "class", cls, flush=True)
                if o["class_id"] == 114:
                    tt = sf["types"][o["type_id"]]["nodes"]
                    p = sf["data_offset"] + o["byte_start"]
                    v = read_object_strict(cab, p, tt, o["byte_size"])
                    for k in ("m_text", "m_fontSize", "m_fontAsset", "m_font", "m_enableAutoSizing",
                              "m_fontSizeMin", "m_fontSizeMax", "m_sharedMaterial"):
                        if k in v:
                            print("   ", k, "=", v.get(k), flush=True)
print("扫描完成", flush=True)