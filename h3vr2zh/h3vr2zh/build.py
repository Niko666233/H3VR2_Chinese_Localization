"""把译文写回游戏：APK 内的 I2 词库 + 中文字体注入 + .hdog 里的资产/UI 文本。"""
import os
import re
import json
import time
import shutil
import struct
import zipfile

from . import game as gamemod
from . import sign
from . import literals as litmod
from .tm import TM
from .unity import (parse_unityfs, rebuild_unityfs, parse_serialized_file, rebuild_serialized_file,
                    read_typetree_value, write_typetree_value, parse_i2, serialize_i2, write_7bit_int,
                    read_object_strict)
from .scan import walk_strings, field_hint_ok, looks_like_text, mb_script_pathid

HERE = os.path.dirname(os.path.abspath(__file__))

# Footlong.LedSign 的 textRendererPrefab 根 GameObject（PID 在各 bundle 里都一样）。
# 它的 TMP 组件 m_fontSize=8，中文走我们的回退字体，需要按 pointSize 比例放大。
LED_RENDERER_GO = -8339163955676205152
# LED 灯牌用的是一套独立的位图字体（FaceInfo.pointSize=8，128×128 图集，只有 ASCII 字形），
# 中文字形来自回退字体，等效 pointSize≈10.75 → 只有拉丁的 0.744 高（3/4）。
# 把字体和渲染组件的字号一起乘 1.34375，两边比例都变成 1：拉丁不变、中文满高。
LED_FONT_PID = -7180468099407791464
LED_FONT_SIZE = 10.75
# 探针：临时把灯牌正文缩一点（默认跟字体同比例，即 10.75）。
# H3VR2_LED_TEXT_SIZE=8.5 python -m h3vr2zh.cli build ... 就能出一版更小的灯牌文字。
LED_TEXT_SIZE = float(os.environ.get("H3VR2_LED_TEXT_SIZE") or 0) or LED_FONT_SIZE



def patch_led_font(raw, sf, repls):
    """改 Pet Me 字体资产的 FaceInfo.pointSize 与引用它的 TMP 组件的 m_fontSize。"""
    n = 0
    for o in sf["objects"]:
        tt = sf["types"][o["type_id"]]["nodes"]
        if not tt:
            continue
        names = {c.get("name") for c in tt if isinstance(c, dict)}
        p = sf["data_offset"] + o["byte_start"]
        # 这个对象可能已经被文本补丁改过：优先在替换结果上继续改，别把译文覆盖回英文
        try:
            if o["path_id"] in repls:
                v, _ = read_typetree_value(repls[o["path_id"]], 0, tt, 0)
            else:
                v, _ = read_typetree_value(raw, p, tt, 0)
        except Exception:
            continue          # 带 ManagedReferencesRegistry 的资产读不完，跳过
        if "m_FaceInfo" in names and o["path_id"] == LED_FONT_PID:
            if not isinstance(v, dict):
                continue
            if not isinstance(v, dict):
                continue
            fi = v.get("m_FaceInfo") or {}
            if abs(float(fi.get("m_PointSize") or 0) - 8.0) > 1e-6:
                continue
            fi["m_PointSize"] = LED_FONT_SIZE
            v["m_FaceInfo"] = fi
            buf = bytearray()
            write_typetree_value(v, buf, tt, 0)
            repls[o["path_id"]] = bytes(buf)
            n += 1
        elif "m_fontSize" in names and "m_fontAsset" in names:
            if not isinstance(v, dict):
                continue
            fa = v.get("m_fontAsset") or {}
            if fa.get("m_PathID") != LED_FONT_PID:
                continue
            if abs(float(v.get("m_fontSize") or 0) - 8.0) > 1e-6:
                continue
            v["m_fontSize"] = LED_TEXT_SIZE
            buf = bytearray()
            write_typetree_value(v, buf, tt, 0)
            repls[o["path_id"]] = bytes(buf)
            n += 1
    return n
DATA_DIR = os.path.dirname(HERE)     # <包目录>/data

APK_OUT_NAME = "Hot Dogs, Horseshoes Hand Grenades 2_zh-CN.apk"
MD_PATH = "assets/bin/Data/Managed/Metadata/global-metadata.dat"

FONT_META_DEFAULT = {
    "family": "Noto Sans SC", "style": "Medium", "pointSize": 64, "padding": 6,
    "unitsPerEM": 1000, "scale": 1.0, "ascent": 74.24, "descent": -18.43,
    "lineHeight": 92.67, "capLine": 46.08, "meanLine": 33.28, "tabWidth": 32.0,
    "underlineOffset": -9.2, "underlineThickness": 3.2, "strikethroughOffset": 19.2,
    "strikethroughThickness": 3.2,
}


def load_font_meta(font_path=None):
    cands = []
    if font_path:
        cands.append(os.path.join(os.path.dirname(os.path.abspath(font_path)), "font_meta.json"))
    cands.append(os.path.join(DATA_DIR, "data", "font_meta.json"))
    meta = dict(FONT_META_DEFAULT)
    for p in cands:
        if os.path.exists(p):
            meta.update(json.load(open(p, encoding="utf-8")))
            break
    return meta


def font_pptr(val, key):
    return (val.get(key) or {}).get("m_PathID", 0)


# ------------------------------------------------------------------ 发现

def load_typetrees():
    with open(os.path.join(HERE, "typetrees.json"), "r", encoding="utf-8") as f:
        return json.load(f)


def _iter_mb(raw, sf):
    for o in sf["objects"]:
        if o["class_id"] == 114:
            yield o


def find_i2_object(raw, sf):
    for o in _iter_mb(raw, sf):
        p = sf["data_offset"] + o["byte_start"]
        try:
            doc = parse_i2(raw[p:p + o["byte_size"]])
        except Exception:
            continue
        if len(doc["terms"]) > 5 and sum(1 for t in doc["terms"] if "/" in t["term"]) > len(doc["terms"]) * 0.4:
            return o, doc
    raise RuntimeError("找不到 I2Languages 词库对象")


def find_named_mb(raw, sf, predicate):
    """按 m_Name 查找 MonoBehaviour（布局：PPtr + enabled + PPtr + string）。"""
    from .unity import read_aligned_str
    out = []
    for o in _iter_mb(raw, sf):
        p = sf["data_offset"] + o["byte_start"]
        try:
            name, _ = read_aligned_str(raw, p + 28)
        except Exception:
            continue
        if predicate(name):
            out.append((o, name))
    return out


def find_tmp_font_assets(raw, sf, typetrees):
    """只认真正能完整解析的 TMP_FontAsset（长度必须吻合，否则是别的组件）。"""
    tt = typetrees["TMPro.TMP_FontAsset"]
    out = []
    for o in _iter_mb(raw, sf):
        val = read_object_strict(raw, sf["data_offset"] + o["byte_start"], tt, o["byte_size"])
        if not isinstance(val, dict) or "m_AtlasWidth" not in val:
            continue
        if not (val.get("m_FaceInfo") or {}).get("m_FamilyName"):
            continue
        out.append((o, val))
    return out


def sprite_ids(raw, sf):
    return {o["path_id"] for o in sf["objects"] if o["class_id"] == 213}


# ------------------------------------------------------------------ APK 资源

CJK = re.compile(r"[\u4e00-\u9fff]")


def looks_already_patched(res_raw, sf):
    """输入若是已经打过补丁的版本，重复构建会基于旧补丁叠加，必须提前拦住。"""
    try:
        o, doc = find_i2_object(res_raw, sf)
    except Exception:
        return False
    names = [m["name"] for m in doc["mlangs"]]
    if "English" not in names:
        return False
    col = names.index("English")
    total = zh = 0
    for t in doc["terms"]:
        if col < len(t["langs"]) and t["langs"][col].strip():
            total += 1
            if CJK.search(t["langs"][col]):
                zh += 1
    return total > 20 and zh > total * 0.5


def patch_resources_assets(res_raw, tm, ttf_bytes, typetrees, log=print, font_path=None):
    sf = parse_serialized_file(res_raw)
    replacements = {}
    stats = {"i2_terms": 0, "i2_fields": 0}

    # ---- 1. I2 词库：按 term 定位，写入 英文/标题/描述 三列
    o_i2, doc = find_i2_object(res_raw, sf)
    names = [m["name"] for m in doc["mlangs"]]
    idx = {n: i for i, n in enumerate(names)}
    col_en, col_title, col_desc = idx.get("English"), idx.get("Title_English"), idx.get("Desc_English")
    for t in doc["terms"]:
        zh = tm.i2.get(t["term"])
        if not zh:
            continue
        changed = False
        for col, key in ((col_en, "en"), (col_title, "title"), (col_desc, "desc")):
            val = (zh.get(key) or "").strip()
            if col is None or not val:
                continue
            while col >= len(t["langs"]):
                t["langs"].append("")
            if t["langs"][col] != val:
                t["langs"][col] = val
                changed = True
                stats["i2_fields"] += 1
        if changed:
            stats["i2_terms"] += 1
    replacements[o_i2["path_id"]] = serialize_i2(doc)
    log(f"  I2 词库: {stats['i2_terms']} 个 term / {stats['i2_fields']} 个字段写入中文")

    # ---- 2. 中文 TMP 字体资产：选一个 "Fallback" 资产改成动态多图集 SDF
    fonts = find_tmp_font_assets(res_raw, sf, typetrees)
    if not fonts:
        raise RuntimeError("APK 里找不到 TMP_FontAsset")
    target = None
    for o, val in fonts:
        if "fallback" in (val.get("m_Name") or "").lower():
            target = (o, val)
            break
    if target is None:
        target = fonts[0]
    o_tmp, v_tmp = target
    log(f"  中文回退字体资产: {v_tmp.get('m_Name')!r} (PathID {o_tmp['path_id']})")

    font_pid = (v_tmp.get("m_SourceFontFile") or {}).get("m_PathID", 0)
    mat_pid = (v_tmp.get("m_Material") or {}).get("m_PathID", 0)

    # ---- 3. 源 Font 对象装入子集化 TTF
    meta = load_font_meta(font_path)
    font_o = next((o for o in sf["objects"] if o["path_id"] == font_pid), None)
    if font_o is None or font_o["class_id"] != 128:
        for o in sf["objects"]:
            if o["class_id"] == 128:
                font_o = o
                break
    if font_o is None:
        raise RuntimeError("找不到可替换的 Font 对象")
    ft = typetrees["Font_128"]
    vf, _ = read_typetree_value(res_raw, sf["data_offset"] + font_o["byte_start"], ft, 0)
    vf["m_FontData"] = ttf_bytes
    vf["m_FontNames"] = [meta["family"]]
    vf["m_FontSize"] = float(meta["pointSize"])
    vf["m_Ascent"] = float(meta["ascent"])
    vf["m_Descent"] = float(meta["descent"])
    vf["m_LineSpacing"] = float(meta["lineHeight"])
    vf["m_ConvertCase"] = -2
    vf["m_CharacterRects"] = []
    vf["m_KerningValues"] = []
    buf = bytearray()
    write_typetree_value(vf, buf, ft, 0)
    replacements[font_o["path_id"]] = bytes(buf)
    log(f"  注入 TrueType 字体 -> Font PathID {font_o['path_id']}（{len(ttf_bytes):,} 字节，"
        f"pointSize={meta['pointSize']}）")

    # ---- 4. 字体资产：只调度量，图集尺寸保持游戏原样（避免"声明的图集尺寸"和贴图实际尺寸不一致）
    v_tmp["m_SourceFontFile"] = {"m_FileID": 0, "m_PathID": font_o["path_id"]}
    v_tmp["m_AtlasPopulationMode"] = 1              # Dynamic
    v_tmp["m_IsMultiAtlasTexturesEnabled"] = 1
    v_tmp["m_ClearDynamicDataOnBuild"] = 1
    v_tmp["m_AtlasPadding"] = int(meta["padding"])
    v_tmp["m_GlyphTable"] = []
    v_tmp["m_CharacterTable"] = []
    v_tmp["m_UsedGlyphRects"] = []
    aw = int(v_tmp.get("m_AtlasWidth") or 512)
    ah = int(v_tmp.get("m_AtlasHeight") or 512)
    v_tmp["m_FreeGlyphRects"] = [{"m_X": 0, "m_Y": 0, "m_Width": aw - 1, "m_Height": ah - 1}]
    cs = v_tmp.setdefault("m_CreationSettings", {})
    # 这里也要用游戏原本的 pointSize（下面 FaceInfo 会保留原值），否则 CreationSettings 与
    # FaceInfo 记录不一致，编辑器里“Update Atlas Texture”会按错误字号重建
    orig_point = (v_tmp.get("m_FaceInfo") or {}).get("m_PointSize") or meta["pointSize"]
    cs.update({"pointSize": int(round(float(orig_point))), "padding": int(meta["padding"]),
               "atlasWidth": aw, "atlasHeight": ah, "renderMode": int(v_tmp.get("m_AtlasRenderMode") or 4169),
               "characterSetSelectionMode": 7, "characterSequence": "",
               "referencedFontAssetGUID": "", "referencedTextAssetGUID": ""})
    fi = v_tmp.setdefault("m_FaceInfo", {})
    # 只换字形来源，不换排版度量：m_PointSize 参与 TMP 的 glyphScale(=fontSize/pointSize) 计算，
    # 若改成新字体的 upem 比例（例如 86 -> 64），整屏文字会放大约 1.34 倍，
    # 固定高度的文本框就会把最上面一行裁掉（WienRpedia 右侧注释即如此）。
    # 因此这里原样保留游戏自己的 FaceInfo 数值，仅改字体家族名。
    keep = {k: fi.get(k) for k in ("m_PointSize", "m_Scale", "m_AscentLine", "m_DescentLine",
                                   "m_LineHeight", "m_CapLine", "m_MeanLine", "m_Baseline",
                                   "m_SuperscriptOffset", "m_SubscriptOffset", "m_UnderlineOffset",
                                   "m_UnderlineThickness", "m_StrikethroughOffset",
                                   "m_StrikethroughThickness", "m_TabWidth", "m_UnitsPerEM")}
    fi.update({k: v for k, v in keep.items() if v is not None})
    fi["m_FaceIndex"] = 0
    fi["m_FamilyName"] = meta["family"]
    fi["m_StyleName"] = meta["style"]
    if fi.get("m_PointSize"):
        meta["pointSize"] = fi["m_PointSize"]
    buf = bytearray()
    write_typetree_value(v_tmp, buf, typetrees["TMPro.TMP_FontAsset"], 0)
    replacements[o_tmp["path_id"]] = bytes(buf)
    log(f"  字体资产改为动态 SDF（{aw}x{ah}，padding={meta['padding']}，多图集）")

    # ---- 5. 图集材质保持原尺寸；只有在与声明的图集尺寸不一致时才校正
    mat_o = next((o for o in sf["objects"] if o["path_id"] == mat_pid), None)
    if mat_o is not None and mat_o["class_id"] == 21:
        mt = typetrees["Material_21"]
        vm, _ = read_typetree_value(res_raw, sf["data_offset"] + mat_o["byte_start"], mt, 0)
        fixed = 0
        for pair in vm.get("m_SavedProperties", {}).get("m_Floats", []):
            if pair[0] in ("_TextureWidth", "_TextureHeight"):
                want = float(aw if pair[0] == "_TextureWidth" else ah)
                if pair[1] != want:
                    pair[1] = want
                    fixed += 1
        if fixed:
            buf = bytearray()
            write_typetree_value(vm, buf, mt, 0)
            replacements[mat_o["path_id"]] = bytes(buf)
            log(f"  图集材质 PathID {mat_o['path_id']} 校正为 {aw}x{ah}")

    # ---- 6. TMP Settings 全局回退
    settings = [o for (o, n) in find_named_mb(res_raw, sf, lambda n: n == "TMP Settings")]
    if settings:
        o_ts = settings[0]
        p_ts = sf["data_offset"] + o_ts["byte_start"]
        raw_ts = res_raw[p_ts:p_ts + o_ts["byte_size"]]
        patched = inject_global_fallback(raw_ts, sprite_ids(res_raw, sf), o_tmp["path_id"])
        replacements[o_ts["path_id"]] = patched
        log(f"  TMP Settings PathID {o_ts['path_id']} 注册全局回退 -> {o_tmp['path_id']}")
    else:
        log("  [warn] 没找到 TMP Settings，跳过全局回退注册")

    # ---- 7. 其它 TMP 字体资产追加回退（点阵/艺术字体）
    extra = 0
    for o, val in fonts:
        if o["path_id"] == o_tmp["path_id"]:
            continue
        fb = val.setdefault("m_FallbackFontAssetTable", [])
        ref = {"m_FileID": 0, "m_PathID": o_tmp["path_id"]}
        if ref not in fb:
            fb.append(ref)
            buf = bytearray()
            write_typetree_value(val, buf, typetrees["TMPro.TMP_FontAsset"], 0)
            replacements[o["path_id"]] = bytes(buf)
            extra += 1
    log(f"  其它字体资产追加中文回退: {extra} 个")

    return rebuild_serialized_file(res_raw, replacements), stats


def inject_global_fallback(raw, sprite_pid_set, font_pid):
    """在 TMP_Settings 的 m_fallbackFontAssets（空 List）处插入一个字体资产引用。

    锚点：m_defaultSpriteAssetPath 字符串 "Sprite Assets/" 前面的 PPtr 就是
    m_defaultSpriteAsset；它前面依次是 m_matchMaterialPreset(bool) 与
    m_fallbackFontAssets 的数组长度(0)。插入 12 字节后严格校验结构没被写坏。
    """
    anchor = raw.find(b"Sprite Assets/")
    if anchor < 0:
        raise RuntimeError("TMP Settings 里找不到 m_defaultSpriteAssetPath 锚点")
    sp = anchor - 4 - 12          # 跳过字符串长度(4) 与 PPtr(12)
    if sp < 0 or struct.unpack_from("<i", raw, sp)[0] != 0:
        raise RuntimeError("TMP Settings 锚点前不是合法 PPtr")
    pids = []
    for delta in (8, 12, 16):
        lp = sp - delta
        if lp < 0:
            continue
        if raw[lp:lp + 4] != b"\x00\x00\x00\x00":
            continue
        if raw[lp + 4] not in (0, 1):
            continue
        if any(raw[lp + 5:sp]):
            continue
        pids.append(lp)
    if len(pids) != 1:
        raise RuntimeError(f"TMP Settings 回退数组定位不唯一：{pids}（TMP 版本可能变化）")
    lp = pids[0]
    sprite_pid = struct.unpack_from("<q", raw, sp + 4)[0]
    new = raw[:lp] + struct.pack("<iiq", 1, 0, font_pid) + raw[lp + 4:]
    assert len(new) == len(raw) + 12
    assert struct.unpack_from("<iq", new, sp + 12) == (0, sprite_pid), "TMP Settings 修补后结构错位"
    return new


# ------------------------------------------------------------------ .hdog

_MAG_RULES = [
    (re.compile(r"^(.*?) ([0-9]+)rd Coupled$"), r"\1 \2 发并联弹匣"),
    (re.compile(r"^(.*?) ([0-9]+)rd$"), r"\1 \2 发弹匣"),
    (re.compile(r"^(.*?) ([0-9]+)rd (.+?) Magazine$"), r"\1 \2 发 \3 弹匣"),
    (re.compile(r"^(.*?) ([0-9]+)rd Magazine$"), r"\1 \2 发弹匣"),
    (re.compile(r"^(.*?) Magazine$"), r"\1 弹匣"),
]


def auto_magazine_name(s):
    """弹匣名按固定公式译（品牌/口径保留原文）。

    返回候选列表：先给正常写法，再给去掉空格的紧凑写法（长度受限时用）。
    """
    for rx, tpl in _MAG_RULES:
        m = rx.match(s)
        if m:
            full = m.expand(tpl)
            for en, zh_w in (("Bakelite", "电木"), ("Polymer", "聚合物"), ("Polyamide", "聚酰胺"),
                             ("Stamped", "冲压"), ("Drum", "鼓形"), ("Coupled", "并联")):
                full = full.replace(en, zh_w)
            full = re.sub(r"([一-鿿]) 弹匣$", lambda m: m.group(1) + "弹匣", full)
            compact = full.replace(" 发 ", "发 ").replace(" 弹匣", "弹匣").replace(" 发弹匣", "发弹匣")
            return [full] if compact == full else [full, compact]
    return []


def _patch_display_names(raw, sf, tm, stats, log, cache=None):
    """带 ManagedReferencesRegistry 的对象里，就地替换 UI 文本字段。

    这些对象（Level / Biome / 关卡定义、各类 ScriptableObject）末尾带 ManagedReferencesRegistry，
    整对象严格解析读不通，但前半个对象的字段能容错读出来。做法是**等长就地替换**：
    只改字符串内容，对象尺寸与对齐一点不动，所以不会触到上次那种 "Position out of bounds"。
    """
    from . import managed
    # 只动“显示用”字段；m_Name / _refId / _assetGuid 这类是查找键，绝不碰
    UI_FIELDS = {"displayName", "_displayName", "title", "label", "text",
                 "description", "subtitle", "body", "message", "warning", "hint", "prompt"}
    # 弹匣名（_itemName/_shortName）只按固定公式译，其它物品名保留原文，避免破坏按名查表
    MAG_FIELDS = {"_itemName", "_shortName"}
    patched = raw
    done = 0
    cache = {} if cache is None else cache
    for o in sf["objects"]:
        tid = o["type_id"]
        has = cache.get(tid)
        if has is None:
            tt = sf["types"][tid]["nodes"]
            has = bool(tt) and any(nd["name"] in UI_FIELDS or nd["name"] in MAG_FIELDS
                                   for nd in tt if nd["level"] == 1)
            cache[tid] = has
        if not has:
            continue
        tt = sf["types"][tid]["nodes"]
        p = sf["data_offset"] + o["byte_start"]
        fields = managed.read_fields_tolerant(patched, p, tt)
        for name, off, val in fields:
            if not isinstance(val, str):
                continue
            if name in MAG_FIELDS:
                curated = tm.strings.get(val.strip())
                cands = [curated] if curated else auto_magazine_name(val)
            elif name in UI_FIELDS:
                one = tm.strings.get(val.strip())
                cands = [one] if one else []
            else:
                continue
            cands = [c for c in cands if c and c != val]
            if not cands:
                continue
            placed = False
            for zh in cands:
                # 先试“对齐槽位版”；被安全闸门否掉再退到“等长版”（长度前缀不改，绝不挪位）
                for same_len in (False, True):
                    candidate = managed.patch_string_inplace(patched, off, val, zh, same_len=same_len)
                    if os.environ.get("H3VR2ZH_DEBUG_MAG") and name in MAG_FIELDS:
                        log(f"  [dbg] {name} zh={zh!r} same_len={same_len} -> {'None' if candidate is None else 'bytes'}")
                    if candidate is None:
                        continue
                    after = managed.read_fields_tolerant(candidate, p, tt)
                    cur = managed.read_fields_tolerant(patched, p, tt)   # 与“当前已改过”的状态比
                    ok = len(after) == len(cur)
                    if ok:
                        for (n2, off2, v2), (n1, off1, v1) in zip(after, cur):
                            same_as_new = (v2 == zh) or (off2 == off and isinstance(v2, str) and v2.strip() == zh.strip())
                            if n2 != n1 or off2 != off1 or (v2 != v1 and not same_as_new):
                                ok = False
                                break
                    if not ok:
                        continue
                    patched = candidate
                    done += 1
                    placed = True
                    break
                if placed:
                    break
            if not placed:
                log(f"  [skip] {name} 放不进去：{val!r}")
    if done:
        stats["display_name"] = stats.get("display_name", 0) + done
    return patched, done


def patch_hdog(src_path, dst_path, tm, typetrees, log=print, managed_enabled=False):
    stats = {"uabp": 0, "uabr_bundles": 0, "uabr": 0, "raw": 0}
    with open(src_path, "rb") as fin, open(dst_path, "wb") as fout:
        entries = gamemod.hdog_read_directory(fin)
        # UABR 里的 MonoScript 是外部引用：先从 UABP 建类名表，再处理场景包
        ext_scripts = {}
        for ent in entries:
            if ent["kind"] not in ("UABP", "UABR"):   # UABR 的 MonoScript 也常是包外引用
                continue
            fin.seek(ent["offset"])
            try:
                _uf = parse_unityfs(fin.read(ent["length"]))
            except Exception:
                continue
            for _n in _uf["nodes"]:
                if _n["flags"] != 4:
                    continue
                try:
                    _sf = parse_serialized_file(_n["data"])
                except Exception:
                    continue
                ext_scripts.update(_script_map(_n["data"], _sf))
        fout.write(b"HDOG\x00")
        new_dir = []
        for ent in entries:
            name, kind, off, length = ent["name"], ent["kind"], ent["offset"], ent["length"]
            new_off = fout.tell()
            if kind not in ("UABP", "UABR"):
                _copy_range(fin, fout, off, length)
                new_dir.append((new_off, length, name, kind))
                continue
            fin.seek(off)
            uf = parse_unityfs(fin.read(length))
            touched = False
            for n in uf["nodes"]:
                if n["flags"] != 4 or n["data"][:7] == b"UnityFS":
                    continue
                raw = n["data"]
                try:
                    sf = parse_serialized_file(raw)
                except Exception:
                    continue
                omap = {o["path_id"]: o for o in sf["objects"]}
                repls = {}
                scripts = dict(ext_scripts)
                scripts.update(_script_map(raw, sf))
                if kind == "UABP":
                    for o in sf["objects"]:
                        if o["class_id"] != 114:
                            continue
                        p = sf["data_offset"] + o["byte_start"]
                        sc = struct.unpack_from("<q", raw, p + 20)[0]
                        cls = scripts.get(sc, "")
                        tt = sf["types"][o["type_id"]]["nodes"]
                        if not cls or not tt:
                            continue
                        val = read_object_strict(raw, p, tt, o["byte_size"])
                        if val is None:
                            continue
                        changed = False
                        for path, s in list(walk_strings(val)):
                            if not field_hint_ok(path, cls) or not looks_like_text(s):
                                continue
                            zh = tm.strings.get(s.strip())
                            if zh and _set_field(val, path, zh):
                                changed = True
                                stats["uabp"] += 1
                        if changed:
                            buf = bytearray()
                            write_typetree_value(val, buf, tt, 0)
                            repls[o["path_id"]] = bytes(buf)
                else:
                    tt_by_class = typetrees
                    for o in sf["objects"]:
                        if o["class_id"] != 114:
                            continue
                        p = sf["data_offset"] + o["byte_start"]
                        sc = struct.unpack_from("<q", raw, p + 20)[0]
                        cls = scripts.get(sc, "")
                        field = {"TMPro.TextMeshProUGUI": "m_text", "TMPro.TextMeshPro": "m_text",
                                 "UnityEngine.UI.Text": "m_Text",
                                 "UnityEngine.TextMesh": "m_text"}.get(cls)
                        if not field:
                            continue
                        tt = sf["types"][o["type_id"]]["nodes"] or tt_by_class.get(cls)
                        if not tt:
                            continue
                        val = read_object_strict(raw, p, tt, o["byte_size"])
                        if val is None:
                            continue
                        en = (val.get(field) or "").strip()
                        # 单字符（游戏内键盘的 "T" 键帽等）绝不替换：词表里 reticle 的
                        # "T" -> "T形准星" 会把键帽吃掉。这里和运行时钩子用同一条规则。
                        if len(en) < 2:
                            continue
                        key = f"uabr|{name}|{o['path_id']}"
                        zh = tm.overrides.get(key) or tm.strings.get(en)
                        changed = False
                        if zh and zh != val.get(field):
                            val[field] = zh
                            changed = True
                            stats["uabr"] += 1
                        if changed:
                            buf = bytearray()
                            write_typetree_value(val, buf, tt, 0)
                            repls[o["path_id"]] = bytes(buf)
                    # 自定义组件上的文本字段（PauseMenuSceneOptions.returnToButtonText 等）
                    for o in sf["objects"]:
                        if o["class_id"] != 114:
                            continue
                        p = sf["data_offset"] + o["byte_start"]
                        cls = scripts.get(mb_script_pathid(raw, sf, o)[1], "")
                        if not cls or cls in ("TMPro.TextMeshProUGUI", "TMPro.TextMeshPro",
                                              "UnityEngine.UI.Text", "UnityEngine.TextMesh"):
                            continue
                        tt = sf["types"][o["type_id"]]["nodes"] or tt_by_class.get(cls)
                        if not tt:
                            continue
                        val = read_object_strict(raw, p, tt, o["byte_size"])
                        if val is None:
                            continue
                        changed2 = False
                        for path, sv in list(walk_strings(val)):
                            if not field_hint_ok(path, cls) or not looks_like_text(sv):
                                continue
                            zh = (tm.overrides.get(f"uabr|{name}|{o['path_id']}")
                                  or tm.strings.get(sv.strip()))
                            if not zh and cls == "Footlong.Content.ItemSpawnerDef":
                                mag = auto_magazine_name(sv.strip())
                                zh = mag[0] if mag else None
                            # LED 走马灯的字高问题改由 patch_led_font() 处理（把 Pet Me 字体与
                            # 渲染组件的字号一起放大到 10.75，中文和拉丁自然同高），
                            # 这里不再给译文包 <size>，否则混排文案里只有中文被放大。
                            if zh and _set_field(val, path, zh):
                                changed2 = True
                                stats["uabr_fields"] = stats.get("uabr_fields", 0) + 1
                        if changed2:
                            buf = bytearray()
                            write_typetree_value(val, buf, tt, 0)
                            repls[o["path_id"]] = bytes(buf)
                # 管理引用（无 TypeTree）里的字符串：NPC 对话等。**默认关闭**：
                # TypelessData 内侧还有一层 int32 长度前缀，改了内层长度却不同步外层，
                # Unity 会报 "Position out of bounds" + .sharedAssets corrupted（16:34 崩溃的根因）。
                from . import managed
                for _o in (sf["objects"] if managed_enabled else []):
                    if _o["class_id"] != 114 or _o["byte_size"] > managed.MAX_OBJ:
                        continue
                    _p = sf["data_offset"] + _o["byte_start"]
                    _cls = scripts.get(mb_script_pathid(raw, sf, _o)[1], "")
                    _tt = sf["types"][_o["type_id"]]["nodes"] or typetrees.get(_cls)
                    if _tt and read_object_strict(raw, _p, _tt, _o["byte_size"]) is not None:
                        continue
                    _blob, _n = managed.apply(raw[_p:_p + _o["byte_size"]], tm.strings)
                    if _n:
                        repls[_o["path_id"]] = _blob
                        stats["managed"] = stats.get("managed", 0) + _n
                raw, _dn = _patch_display_names(n["data"], sf, tm, stats, log)
                # LED 灯牌字号放在最后：这时该对象若有译文补丁，会在补丁结果上继续改
                _led = patch_led_font(raw, sf, repls)
                if _led:
                    stats["led_font"] = stats.get("led_font", 0) + _led
                if repls:
                    n["data"] = rebuild_serialized_file(raw, repls)
                    touched = True
                elif _dn:
                    n["data"] = raw
                    touched = True
            if touched:
                payload = rebuild_unityfs(uf)
                fout.write(payload)
                new_dir.append((new_off, len(payload), name, kind))
                if kind == "UABR":
                    stats["uabr_bundles"] += 1
            else:
                _copy_range(fin, fout, off, length)
                new_dir.append((new_off, length, name, kind))
            stats["raw"] += 1
        dir_offset = fout.tell()
        assert dir_offset <= 0xFFFFFFFF, ".hdog 超过 4GiB，uint32 目录偏移会溢出"
        for noff, nlen, ename, ekind in new_dir:
            nb = ename.encode("utf-8")
            fout.write(struct.pack("<II", noff, nlen))
            fout.write(write_7bit_int(len(nb)))
            fout.write(nb)
            fout.write(ekind.encode("ascii"))
        fout.write(struct.pack("<II", len(new_dir), dir_offset))
    return stats


def _copy_range(fin, fout, off, length):
    fin.seek(off)
    rem = length
    while rem > 0:
        chunk = fin.read(min(16 * 1024 * 1024, rem))
        if not chunk:
            raise EOFError("读取原 .hdog 时意外结束")
        fout.write(chunk)
        rem -= len(chunk)


def _script_map(raw, sf):
    from .unity import read_aligned_str
    out = {}
    for o in sf["objects"]:
        if o["class_id"] != 115:
            continue
        p = sf["data_offset"] + o["byte_start"]
        _, p = read_aligned_str(raw, p)
        p += 20
        cn, p = read_aligned_str(raw, p)
        ns, p = read_aligned_str(raw, p)
        out[o["path_id"]] = f"{ns}.{cn}" if ns else cn
    return out


def _set_field(val, path, new):
    cur = val
    parts = path.split(".")
    for part in parts[:-1]:
        m = re.match(r"^([^\[]+)\[(\d+)\]$", part)
        try:
            cur = cur[m.group(1)][int(m.group(2))] if m else cur[part]
        except Exception:
            return False
    last = parts[-1]
    m = re.match(r"^([^\[]+)\[(\d+)\]$", last)
    try:
        if m:
            arr = cur[m.group(1)]
            arr[int(m.group(2))] = new
        else:
            cur[last] = new
        return True
    except Exception:
        return False


# ------------------------------------------------------------------ 主流程

def _has_cjk(text):
    return any("一" <= ch <= "鿿" for ch in text)


def looks_patched_apk(apk_path):
    """输入的 APK 是不是已经被汉化过（I2 英文槽位大多变成中文）。"""
    try:
        with zipfile.ZipFile(apk_path) as zf:
            du = parse_unityfs(zf.read("assets/bin/Data/data.unity3d"))
        res = [n["data"] for n in du["nodes"] if n["path"] == "resources.assets"][0]
        return looks_already_patched(res, parse_serialized_file(res))
    except Exception:
        return False


def find_pristine_backup(out_dir):
    """在 out/backup/<时间戳>/ 里找最近一份“未汉化”的完整快照。"""
    for d in gamemod.backup_dirs(os.path.join(out_dir, "backup")):
        apk, hdogs = gamemod.scan_dir(d)
        if not apk or not hdogs:
            continue
        if not looks_patched_apk(apk):
            return d
    return None


def build(game_dir, out_dir, tm_path=None, font_path=None, log=print, make_apk=True,
          make_hdog=True, sign_dir=None, patch_literals=True, patch_managed=False,
          runtime_layer=False):
    t0 = time.time()
    apk, hdogs = gamemod.scan_dir(game_dir)
    if not apk:
        raise RuntimeError(f"{game_dir} 里没有 APK")
    if looks_patched_apk(apk):
        alt = find_pristine_backup(out_dir)
        if alt:
            log("输入的已经是汉化版，改用本地原版备份：" + os.path.basename(alt.rstrip(os.sep)))
            game_dir = alt
            apk, hdogs = gamemod.scan_dir(alt)
        else:
            raise RuntimeError(
                "输入的游戏已经是汉化版，而且 out/backup 里没有可用的原版快照。"
                "请先用 restore 还原游戏，或把原版 APK/.hdog 放进 out/backup/<时间戳>/。")
    if make_hdog and not hdogs:
        raise RuntimeError(f"{game_dir} 里没有 .hdog 数据包")
    tm = TM.load(tm_path or os.path.join(DATA_DIR, "data"))
    typetrees = load_typetrees()
    os.makedirs(out_dir, exist_ok=True)
    report = {}

    if make_apk:
        fpath = font_path or os.path.join(DATA_DIR, "data", "zh-CN.ttf")
        if not os.path.exists(fpath):
            raise FileNotFoundError(f"缺少中文字体：{fpath}（维护者用 python -m h3vr2zh.cli font 生成）")
        ttf = open(fpath, "rb").read()
        log(f"[1/3] 写入 APK（字体 {len(ttf):,} 字节）...")
        with zipfile.ZipFile(apk) as zf:
            du = parse_unityfs(zf.read("assets/bin/Data/data.unity3d"))
        for n in du["nodes"]:
            if n["path"] == "resources.assets":
                _sf0 = parse_serialized_file(n["data"])
                if looks_already_patched(n["data"], _sf0):
                    raise RuntimeError(
                        "输入的游戏已经是汉化版（I2 英文槽位大部分是中文）。\n"
                        "请用原版游戏作为输入：删掉 out/ 并从原版重新提取，或用 restore 还原后的游戏目录。")
                n["data"], stats = patch_resources_assets(n["data"], tm, ttf, typetrees, log,
                                                          font_path=fpath)
                report["i2"] = stats
        new_du = rebuild_unityfs(du)
        replaced = {"assets/bin/Data/data.unity3d": new_du}
        if patch_literals:
            log("  [实验] 等长替换 IL2CPP 字符串字面量（global-metadata.dat）...")
            with zipfile.ZipFile(apk) as zf:
                md_raw = zf.read(MD_PATH)
            md_new, lit_report = litmod.patch_metadata(md_raw, log=log)
            log(f"  [实验] 共替换 {litmod.summarize(lit_report, log=log)} 处字面量")
            replaced[MD_PATH] = md_new
        out_apk = os.path.join(out_dir, APK_OUT_NAME)
        if runtime_layer:
            # 运行时汉化层：把 libmain.so 换成转发代理（原版改名 libmain_orig.so），
            # 并把 libh3vr2zh.so 一起打进 lib/arm64-v8a/
            rt_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(
                            os.path.abspath(__file__)))), "scotland2-zh", "build")
            proxy = os.path.join(rt_dir, "proxy", "libmain.so")
            modso = os.path.join(rt_dir, "libh3vr2zh.so")
            if not (os.path.exists(proxy) and os.path.exists(modso)):
                raise FileNotFoundError(
                    f"缺少运行时层产物：{proxy} / {modso}\n"
                    "发布包里应该带着这两个文件（解压不完整？）；开发机上先跑 bash scotland2-zh/build_ndk.sh。")
            with zipfile.ZipFile(apk) as zf:
                orig_libmain = zf.read("lib/arm64-v8a/libmain.so")
            replaced["lib/arm64-v8a/libmain_orig.so"] = orig_libmain
            replaced["lib/arm64-v8a/libmain.so"] = open(proxy, "rb").read()
            replaced["lib/arm64-v8a/libh3vr2zh.so"] = open(modso, "rb").read()
            log(f"  [运行时层] 注入 libmain 代理（{os.path.getsize(proxy):,} B）+ "
                f"libh3vr2zh.so（{os.path.getsize(modso):,} B）")
        sign.build_and_sign_apk(apk, out_apk, replaced,
                                sign_dir or os.path.join(DATA_DIR, "data"))
        sign.verify_apk(out_apk)
        log(f"  ✓ 已签名并验签：{os.path.basename(out_apk)}（{os.path.getsize(out_apk):,} 字节）")

    if make_hdog:
        out_hdog_dir = os.path.join(out_dir, "obb")
        os.makedirs(out_hdog_dir, exist_ok=True)
        for i, hdog in enumerate(hdogs, 1):
            log(f"[2/3] 写回 {os.path.basename(hdog)} ...")
            st = patch_hdog(hdog, os.path.join(out_hdog_dir, os.path.basename(hdog)),
                            tm, typetrees, log, managed_enabled=patch_managed)
            report[os.path.basename(hdog)] = st
            log(f"  ✓ 资产文本 {st['uabp']} 处 / UI 文本 {st['uabr']} 处（{st['uabr_bundles']} 个包）"
                f" / 资产显示字段等长替换 {st.get('display_name', 0)} 处")

    log(f"[3/3] 完成，用时 {time.time() - t0:.1f}s")
    return report
