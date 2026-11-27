"""在 footlong.base_dedup_91d2814a 里找 LED 文本渲染用的 TMP 组件，打印字体与字号。"""
import sys, os
sys.path.insert(0, "h3vr2zh")
from h3vr2zh import game
from h3vr2zh.scan import unityfs_node_data, script_map, mb_script_pathid
from h3vr2zh.unity import parse_serialized_file, read_object_strict

GO = -8339163955676205152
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
            sm = None
            for o in sf["objects"]:
                if o["class_id"] != 114:
                    continue
                p = sf["data_offset"] + o["byte_start"]
                tt = sf["types"][o["type_id"]]["nodes"]
                if not tt:
                    continue
                try:
                    v = read_object_strict(cab, p, tt, o["byte_size"])
                except Exception:
                    continue
                if not isinstance(v, dict):
                    continue
                g = (v.get("m_GameObject") or {}).get("m_PathID")
                if g != GO:
                    continue
                if sm is None:
                    sm = script_map(cab, sf)
                cls = sm.get(mb_script_pathid(cab, sf, o)[1], "?")
                print(f"{e['name']} / {n} pid={o['path_id']} class={cls}")
                for k in ("m_text", "m_fontSize", "m_fontAsset", "m_font", "m_enableAutoSizing",
                          "m_fontSizeMin", "m_fontSizeMax", "m_isOrthographic", "m_overflowMode"):
                    if k in v:
                        print("   ", k, "=", v[k])
print("done")