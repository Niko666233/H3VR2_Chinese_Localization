"""LED 文字渲染预制体（GO -8339163955676205152）里都有什么组件、哪些参数决定文字贴图尺寸。"""
import os
import sys

sys.path.insert(0, "h3vr2zh")
from h3vr2zh import game
from h3vr2zh.scan import unityfs_node_data, script_map, mb_script_pathid
from h3vr2zh.unity import parse_serialized_file, read_typetree_value

GAME = os.path.expandvars(r"%LOCALAPPDATA%\Venture\games\com.rustltd.h3vr2\200542")
HDOG = os.path.join(GAME, "footlong.base.hdog")
GO = -8339163955676205152

INT = ("m_Width", "m_Height", "width", "height", "renderWidth", "renderHeight", "textureWidth",
       "textureHeight", "pixelsPerUnit", "m_SizeDelta", "m_OrthographicSize", "m_TargetTexture",
       "textSize", "charWidth", "charHeight", "resolution", "m_fontSize", "m_fontAsset",
       "m_OverflowMode", "m_EnableWordWrapping", "m_Alignment", "m_Margin", "m_AutoSize")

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
            if GO.to_bytes(8, "little", signed=True) not in cab:
                continue
            try:
                sf = parse_serialized_file(cab)
            except Exception:
                continue
            sm = script_map(cab, sf)
            gos = {o["path_id"]: o for o in sf["objects"]}
            for o in sf["objects"]:
                if o["class_id"] != 1:      # GameObject
                    continue
                tt = sf["types"][o["type_id"]]["nodes"]
                p = sf["data_offset"] + o["byte_start"]
                try:
                    v, _ = read_typetree_value(cab, p, tt, 0)
                except Exception:
                    continue
                gid = o["path_id"]
                if gid != GO and gid not in (0,):
                    continue
                print(f"== GameObject {gid} name={v.get('m_Name')!r} 组件 {len(v.get('m_Component') or [])} 个")
                for comp in (v.get("m_Component") or []):
                    cid = (comp.get("component") or comp).get("m_PathID")
                    co = gos.get(cid)
                    if not co:
                        continue
                    ctt = sf["types"][co["type_id"]]["nodes"] or []
                    cls = {c.get("name") for c in ctt if isinstance(c, dict)}
                    try:
                        cv, _ = read_typetree_value(cab, sf["data_offset"] + co["byte_start"], ctt, 0)
                    except Exception:
                        continue
                    if not isinstance(cv, dict):
                        continue
                    script_cls = ""
                    if co["class_id"] == 114:
                        try:
                            script_cls = sm.get(mb_script_pathid(cab, sf, co)[1], "")
                        except Exception:
                            script_cls = ""
                    print(f"   - {co['class_id']:3d} {script_cls or '':40s} {sorted(cls)[:6]}")
                    for k in INT:
                        if k in cv and cv[k] not in (None, "", [], {}):
                            print(f"        {k} = {cv[k]}")
PY