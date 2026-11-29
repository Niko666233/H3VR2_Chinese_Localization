"""从 data.unity3d 里的 TMP_FontAsset 读出图集尺寸 / 字号 / 多图集开关。"""
import sys
import zipfile

sys.path.insert(0, "h3vr2zh")
from h3vr2zh.unity import (parse_unityfs, parse_serialized_file, read_typetree_value)

APK = (sys.argv[1] if len(sys.argv) > 1 else
       r"C:\Users\niko6\AppData\Local\Venture\games\com.rustltd.h3vr2\200542\com.rustltd.h3vr2.apk")
with zipfile.ZipFile(APK) as z:
    raw = z.read("assets/bin/Data/data.unity3d")
print("data.unity3d", f"{len(raw):,} 字节")
uf = parse_unityfs(raw)
print("节点:", [n["path"][-40:] for n in uf["nodes"]][:8])
for n in uf["nodes"]:
    data = n["data"]
    if b"m_AtlasWidth" not in data:
        continue
    sf = parse_serialized_file(data)
    for o in sf["objects"]:
        tt = sf["types"][o["type_id"]]["nodes"]
        if not tt:
            continue
        if "m_AtlasWidth" not in [c.get("name") for c in tt if isinstance(c, dict)]:
            continue
        v, _ = read_typetree_value(data, sf["data_offset"] + o["byte_start"], tt, 0)
        if not isinstance(v, dict):
            continue
        fi = v.get("m_FaceInfo") or {}
        print(f"== path_id={o['path_id']}  family={fi.get('m_FamilyName')!r}")
        print("   pointSize:", fi.get("m_PointSize"), "| unitsPerEM:", fi.get("m_UnitsPerEM"),
              "| scale:", fi.get("m_Scale"))
        print("   atlas:", v.get("m_AtlasWidth"), "x", v.get("m_AtlasHeight"),
              "padding", v.get("m_AtlasPadding"), "multi", v.get("m_IsMultiAtlasTexturesEnabled"),
              "popMode", v.get("m_AtlasPopulationMode"), "renderMode", v.get("m_AtlasRenderMode"))
        print("   atlasTextures:", len(v.get("m_AtlasTextures") or []),
              "glyphs:", len(v.get("m_GlyphTable") or []),
              "chars:", len(v.get("m_CharacterTable") or []),
              "freeRects:", len(v.get("m_FreeGlyphRects") or []))
