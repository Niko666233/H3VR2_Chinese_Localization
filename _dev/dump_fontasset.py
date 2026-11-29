"""从游戏 APK 里读 TMP 字体资产的图集设置（判断中文要不要多页图集）。"""
import sys
import zipfile

sys.path.insert(0, "h3vr2zh")
from h3vr2zh import game
from h3vr2zh.scan import unityfs_node_data  # noqa: F401  (仅用于大包)
from h3vr2zh.unity import parse_serialized_file, read_typetree_value

APK = sys.argv[1] if len(sys.argv) > 1 else None
if not APK:
    g = game.locate(None)
    APK = g["apk"]
print("APK:", APK)

with zipfile.ZipFile(APK) as z:
    names = [n for n in z.namelist() if n.endswith((".assets", ".assets.split")) or n == "resources.assets"]
    print("节点:", names[:6])
    for n in names:
        data = z.read(n)
        if b"TMP_FontAsset" not in data[:200000] and b"m_AtlasWidth" not in data:
            continue
        try:
            sf = parse_serialized_file(data)
        except Exception as e:
            print("  解析失败", n, e)
            continue
        for o in sf["objects"]:
            tt = sf["types"][o["type_id"]]["nodes"]
            if not tt:
                continue
            # 只看带 m_AtlasWidth 的对象
            names_ = [c.get("name") for c in tt if isinstance(c, dict)]
            if "m_AtlasWidth" not in names_:
                continue
            v, _ = read_typetree_value(data, sf["data_offset"] + o["byte_start"], tt, 0)
            if not isinstance(v, dict):
                continue
            fi = v.get("m_FaceInfo") or {}
            print(f"== {n} path_id={o['path_id']}")
            print("   family:", fi.get("m_FamilyName"), "| pointSize:", fi.get("m_PointSize"),
                  "| unitsPerEM:", fi.get("m_UnitsPerEM"))
            print("   atlas:", v.get("m_AtlasWidth"), "x", v.get("m_AtlasHeight"),
                  "| padding:", v.get("m_AtlasPadding"),
                  "| multiAtlas:", v.get("m_IsMultiAtlasTexturesEnabled"),
                  "| popMode:", v.get("m_AtlasPopulationMode"))
            print("   atlasTextures:", len(v.get("m_AtlasTextures") or []),
                  "| glyphs:", len(v.get("m_GlyphTable") or []),
                  "| chars:", len(v.get("m_CharacterTable") or []))
