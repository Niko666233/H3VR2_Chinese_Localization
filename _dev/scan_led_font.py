"""LED 字体资产体检：FaceInfo.pointSize、图集、被谁引用；顺带看我们注入的字体资产。"""
import collections
import json
import os
import sys

sys.path.insert(0, "h3vr2zh")
from h3vr2zh import game
from h3vr2zh.scan import unityfs_node_data, script_map, mb_script_pathid
from h3vr2zh.unity import parse_serialized_file, read_object_strict, read_typetree_value

GAME = os.path.expandvars(r"%LOCALAPPDATA%\Venture\games\com.rustltd.h3vr2\200542")
HDOG = os.path.join(GAME, "footlong.base.hdog")
LED_FONT = -7180468099407791464

fonts = {}
refs = collections.Counter()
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
            # 统计对 LED 字体的引用
            raw = cab
            needle = LED_FONT.to_bytes(8, "little", signed=True)
            c = raw.count(needle)
            if c:
                refs[e.get("name", "?")] += c
            for o in sf["objects"]:
                tt = sf["types"][o["type_id"]]["nodes"]
                if not tt:
                    continue
                names = [c2.get("name") for c2 in tt if isinstance(c2, dict)]
                if "m_FaceInfo" not in names:
                    continue
                try:
                    v, _ = read_typetree_value(cab, sf["data_offset"] + o["byte_start"], tt, 0)
                except Exception:
                    continue
                if not isinstance(v, dict):
                    continue
                fi = v.get("m_FaceInfo") or {}
                fam = fi.get("m_FamilyName") or ""
                key = o["path_id"]
                fonts[key] = {
                    "family": fam, "point": fi.get("m_PointSize"), "unitsPerEM": fi.get("m_UnitsPerEM"),
                    "atlas": [v.get("m_AtlasWidth"), v.get("m_AtlasHeight")],
                    "padding": v.get("m_AtlasPadding"), "pop": v.get("m_AtlasPopulationMode"),
                    "multi": v.get("m_IsMultiAtlasTexturesEnabled"),
                    "glyphs": len(v.get("m_GlyphTable") or []),
                }

print("字体资产:")
for pid, info in fonts.items():
    mark = " ← LED 用" if pid == LED_FONT else ""
    print(f"  {pid:>22}  {info['family']!r:28} point={info['point']} upem={info['unitsPerEM']} "
          f"atlas={info['atlas']} pad={info['padding']} pop={info['pop']} multi={info['multi']} glyphs={info['glyphs']}{mark}")
print("\n引用 LED 字体的 bundle:", refs.most_common(10))
json.dump({str(k): v for k, v in fonts.items()}, open("work/font_assets.json", "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
