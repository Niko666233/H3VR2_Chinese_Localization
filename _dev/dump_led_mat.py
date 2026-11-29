"""看 LED 灯牌的 displayMatTemplate 材质：shader 名、贴图、浮点属性。"""
import os
import sys

sys.path.insert(0, "h3vr2zh")
from h3vr2zh import game
from h3vr2zh.scan import unityfs_node_data
from h3vr2zh.unity import parse_serialized_file, read_typetree_value

GAME = os.path.expandvars(r"%LOCALAPPDATA%\Venture\games\com.rustltd.h3vr2\200542")
HDOG = os.path.join(GAME, "footlong.base.hdog")
MAT = -2386625364945760412
shaders = {}
mats = []
with open(HDOG, "rb") as f:
    for e in game.hdog_read_directory(f):
        if e["kind"] not in ("UABP", "UABR"):
            continue
        try:
            nodes = unityfs_node_data(f, e["offset"], e["length"])
        except Exception:
            continue
        for n, cab in nodes.items():
            if cab[:7] == b"UnityFS":
                continue
            if MAT.to_bytes(8, "little", signed=True) not in cab and b"m_SavedProperties" not in cab[:0]:
                if b"m_SavedProperties" not in cab:
                    continue
            try:
                sf = parse_serialized_file(cab)
            except Exception:
                continue
            for o in sf["objects"]:
                tt = sf["types"][o["type_id"]]["nodes"]
                if not tt:
                    continue
                names = {c.get("name") for c in tt if isinstance(c, dict)}
                p = sf["data_offset"] + o["byte_start"]
                if o["class_id"] == 48:      # Shader
                    try:
                        v, _ = read_typetree_value(cab, p, tt, 0)
                    except Exception:
                        continue
                    if isinstance(v, dict) and v.get("m_ParsedForm"):
                        shaders[o["path_id"]] = v["m_ParsedForm"].get("m_Name")
                elif "m_SavedProperties" in names:
                    try:
                        v, _ = read_typetree_value(cab, p, tt, 0)
                    except Exception:
                        continue
                    if isinstance(v, dict) and o["path_id"] == MAT:
                        mats.append(v)

print("材质对象:", len(mats))
for v in mats:
    sh = (v.get("m_Shader") or {}).get("m_PathID")
    print("  shader PathID:", sh, "->", shaders.get(sh))
    sp = v.get("m_SavedProperties") or {}
    texs = sp.get("m_TexEnvs") or sp.get("m_TexEnvs".replace("Tex", "Tex")) or []
    print("  贴图:")
    for item in texs[:12]:
        try:
            k, val = item[0], item[1]
            print(f"    {k:22s} {val.get('m_Texture', {}).get('m_PathID')}  scale={val.get('m_Scale')} off={val.get('m_Offset')}")
        except Exception:
            print("    ?", item)
    print("  浮点:")
    for k, val in (sp.get("m_Floats") or [])[:20]:
        print(f"    {k:26s} {val}")
    print("  颜色:", [(k, tuple(round(x, 2) for x in val)) for k, val in (sp.get("m_Colors") or [])[:6]])
