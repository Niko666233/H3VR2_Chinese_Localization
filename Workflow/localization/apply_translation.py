import io
import os
import re
import csv
import json
import time
import shutil
import struct
import zipfile
from fontTools.ttLib import TTFont

from tools.unity_assets import (
    parse_unityfs, rebuild_unityfs,
    parse_serialized_file, rebuild_serialized_file,
    read_typetree_value, write_typetree_value,
    parse_i2, serialize_i2,
    read_hdog_directory, write_7bit_int,
)
from tools.apk_signer import build_and_sign_apk, verify_apk_v2_and_v3
from tools.font_builder import build_chinese_ttf

LOC_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(LOC_DIR)
TOOLS_DIR = os.path.join(LOC_DIR, "tools")
ZH_DIR = os.path.join(LOC_DIR, "zh-CN")

ORIG_APK = os.path.join(ROOT_DIR, "Hot Dogs, Horseshoes Hand Grenades 2 v200502+20261029_com.rustltd.h3vr2.apk")
OUT_APK = os.path.join(ROOT_DIR, "Hot Dogs, Horseshoes Hand Grenades 2_zh-CN.apk")

ORIG_HDOG_DIR = os.path.join(ROOT_DIR, "com.rustltd.h3vr2")
OUT_HDOG_DIR = os.path.join(ROOT_DIR, "com.rustltd.h3vr2_zh-CN")

def load_records(base_name: str, int_fields=()):
    json_p = os.path.join(ZH_DIR, f"{base_name}.json")
    csv_p = os.path.join(ZH_DIR, f"{base_name}.csv")
    if os.path.exists(csv_p) and (not os.path.exists(json_p) or os.path.getmtime(csv_p) > os.path.getmtime(json_p) + 1.0):
        print(f"  [ CSV override detected ] Loading {os.path.basename(csv_p)}")
        with open(csv_p, "r", encoding="utf-8-sig", newline="") as f:
            rows = list(csv.DictReader(f))
        for r in rows:
            for k in int_fields:
                r[k] = int(r[k])
        return rows
    return json.load(open(json_p, "r", encoding="utf-8"))

def set_nested_field(obj_dict: dict, field_path: str, expected_en: str, new_val: str):
    parts = field_path.split(".")
    cur = obj_dict
    for p in parts[:-1]:
        m = re.match(r"^([^\[]+)\[(\d+)\]$", p)
        if m:
            cur = cur[m.group(1)][int(m.group(2))]
        else:
            cur = cur[p]
    last = parts[-1]
    m = re.match(r"^([^\[]+)\[(\d+)\]$", last)
    if m:
        arr = cur[m.group(1)]
        idx = int(m.group(2))
        assert arr[idx] == expected_en, f"Expected {expected_en!r}, found {arr[idx]!r}"
        arr[idx] = new_val
    else:
        assert cur[last] == expected_en, f"Expected {expected_en!r}, found {cur[last]!r}"
        cur[last] = new_val

def patch_resources_assets(res_raw: bytes, i2_rows: list, ttf_bytes: bytes, typetrees: dict) -> bytes:
    sf = parse_serialized_file(res_raw)
    omap = {o["path_id"]: o for o in sf["objects"]}
    replacements = {}

    # 1. Font 238 -> Static NotoSansSC-Medium TrueType subset
    o238 = omap[238]
    font_tt = typetrees["Font_128"]
    v238, _ = read_typetree_value(res_raw, sf["data_offset"] + o238["byte_start"], font_tt, 0)
    v238["m_FontData"] = ttf_bytes
    v238["m_FontNames"] = ["Noto Sans SC"]
    v238["m_FontSize"] = 16.0
    v238["m_Ascent"] = 14.08
    v238["m_Descent"] = -3.2
    v238["m_LineSpacing"] = 19.2
    v238["m_ConvertCase"] = -2
    v238["m_CharacterRects"] = []
    v238["m_KerningValues"] = []
    b238 = bytearray()
    write_typetree_value(v238, b238, font_tt, 0)
    replacements[238] = bytes(b238)

    # 2. Material 50 -> Update _TextureWidth / _TextureHeight to 1024.0
    o50 = omap[50]
    mat_tt = typetrees["Material_21"]
    v50, _ = read_typetree_value(res_raw, sf["data_offset"] + o50["byte_start"], mat_tt, 0)
    for pair in v50["m_SavedProperties"]["m_Floats"]:
        if pair[0] in ("_TextureWidth", "_TextureHeight"):
            pair[1] = 1024.0
    b50 = bytearray()
    write_typetree_value(v50, b50, mat_tt, 0)
    replacements[50] = bytes(b50)

    # 3. TMP_FontAsset 1672 (LiberationSans SDF - Fallback) -> Dynamic Multi-Atlas 1024x1024 SDFAA pointing to Font 238
    o1672 = omap[1672]
    tmp_tt = typetrees["TMPro.TMP_FontAsset"]
    v1672, _ = read_typetree_value(res_raw, sf["data_offset"] + o1672["byte_start"], tmp_tt, 0)
    v1672["m_SourceFontFile"] = {"m_FileID": 0, "m_PathID": 238}
    v1672["m_AtlasPopulationMode"] = 1
    v1672["m_IsMultiAtlasTexturesEnabled"] = 1
    v1672["m_ClearDynamicDataOnBuild"] = 1
    v1672["m_AtlasWidth"] = 1024
    v1672["m_AtlasHeight"] = 1024
    v1672["m_AtlasPadding"] = 9
    v1672["m_AtlasRenderMode"] = 4169
    v1672["m_GlyphTable"] = []
    v1672["m_CharacterTable"] = []
    v1672["m_UsedGlyphRects"] = []
    v1672["m_FreeGlyphRects"] = [{"m_X": 0, "m_Y": 0, "m_Width": 1023, "m_Height": 1023}]
    v1672["m_CreationSettings"]["pointSize"] = 64
    v1672["m_CreationSettings"]["padding"] = 9
    v1672["m_CreationSettings"]["atlasWidth"] = 1024
    v1672["m_CreationSettings"]["atlasHeight"] = 1024
    v1672["m_CreationSettings"]["renderMode"] = 4169
    fi = v1672["m_FaceInfo"]
    fi["m_FaceIndex"] = 0
    fi["m_FamilyName"] = "Noto Sans SC"
    fi["m_StyleName"] = "Medium"
    fi["m_PointSize"] = 64.0
    fi["m_Scale"] = 0.95
    fi["m_UnitsPerEM"] = 1000
    fi["m_AscentLine"] = 56.32
    fi["m_DescentLine"] = -12.8
    fi["m_LineHeight"] = 76.8
    fi["m_CapLine"] = 46.912
    fi["m_MeanLine"] = 34.752
    fi["m_Baseline"] = 0.0
    fi["m_SuperscriptOffset"] = 56.32
    fi["m_SubscriptOffset"] = -12.8
    fi["m_UnderlineOffset"] = -6.4
    fi["m_UnderlineThickness"] = 3.2
    fi["m_StrikethroughOffset"] = 19.2
    fi["m_StrikethroughThickness"] = 3.2
    fi["m_TabWidth"] = 32.0
    b1672 = bytearray()
    write_typetree_value(v1672, b1672, tmp_tt, 0)
    replacements[1672] = bytes(b1672)

    # 4. TMP_FontAsset 1643 (Commodore 8px Bitmap) -> Append 1672 to fallback table
    o1643 = omap[1643]
    v1643, _ = read_typetree_value(res_raw, sf["data_offset"] + o1643["byte_start"], tmp_tt, 0)
    if {"m_FileID": 0, "m_PathID": 1672} not in v1643["m_FallbackFontAssetTable"]:
        v1643["m_FallbackFontAssetTable"].append({"m_FileID": 0, "m_PathID": 1672})
    b1643 = bytearray()
    write_typetree_value(v1643, b1643, tmp_tt, 0)
    replacements[1643] = bytes(b1643)

    # 5. TMP Settings 1676 -> Register {m_FileID: 0, m_PathID: 1672} in global m_fallbackFontAssets at offset 0xac
    o1676 = omap[1676]
    p1676 = sf["data_offset"] + o1676["byte_start"]
    raw_1676 = res_raw[p1676 : p1676 + o1676["byte_size"]]
    assert len(raw_1676) == 300 and raw_1676[0xAC:0xB0] == b"\x00\x00\x00\x00", "Unexpected TMP Settings layout"
    replacements[1676] = raw_1676[:0xAC] + struct.pack("<iiq", 1, 0, 1672) + raw_1676[0xB0:]

    # 6. I2Languages 1664 -> Apply Chinese translations to English/Title_English/Desc_English columns
    o1664 = omap[1664]
    p1664 = sf["data_offset"] + o1664["byte_start"]
    i2_doc = parse_i2(res_raw[p1664 : p1664 + o1664["byte_size"]])
    patched_terms = 0
    for r in i2_rows:
        t = i2_doc["terms"][r["index"]]
        assert t["term"] == r["term"], f"Term mismatch at {r['index']}: {t['term']} != {r['term']}"
        changed = False
        if r.get("zh_en"):
            t["langs"][2] = r["zh_en"]; changed = True
        if r.get("zh_title"):
            t["langs"][8] = r["zh_title"]; changed = True
        if r.get("zh_desc"):
            t["langs"][14] = r["zh_desc"]; changed = True
        if changed:
            patched_terms += 1
    replacements[1664] = serialize_i2(i2_doc)
    print(f"  -> Patched I2Languages: {patched_terms} terms, TMP_Settings global fallback=1672, Font 238={len(ttf_bytes):,}B")

    return rebuild_serialized_file(res_raw, replacements)

def repack_hdog_archive(arch_label: str, orig_hdog_path: str, out_hdog_path: str, uabp_rows: list, uabr_rows: list, typetrees: dict):
    uabp_by_pid = {}
    for r in uabp_rows:
        if r["archive"] == arch_label and r.get("zh"):
            uabp_by_pid.setdefault(r["path_id"], []).append(r)

    uabr_by_bundle = {}
    for r in uabr_rows:
        if r.get("zh"):
            uabr_by_bundle.setdefault(r["bundle"], {}).setdefault(r["node"], []).append(r)

    os.makedirs(os.path.dirname(out_hdog_path), exist_ok=True)
    patched_uabp_objs = 0
    patched_uabr_bundles = 0
    patched_uabr_objs = 0

    with open(orig_hdog_path, "rb") as fin, open(out_hdog_path, "wb") as fout:
        entries = read_hdog_directory(fin)
        fout.write(b"HDOG\x00")
        new_dir = []

        for ent in entries:
            ename, ekind, eoff, elen = ent["name"], ent["kind"], ent["offset"], ent["length"]
            new_off = fout.tell()

            if ekind == "UABP" and uabp_by_pid:
                fin.seek(eoff)
                uf = parse_unityfs(fin.read(elen))
                for n in uf["nodes"]:
                    if n["flags"] == 4:
                        raw_sf = n["data"]
                        sf = parse_serialized_file(raw_sf)
                        omap = {o["path_id"]: o for o in sf["objects"]}
                        repls = {}
                        for pid, recs in uabp_by_pid.items():
                            o = omap[pid]
                            tt_nodes = sf["types"][o["type_id"]]["nodes"]
                            val, _ = read_typetree_value(raw_sf, sf["data_offset"] + o["byte_start"], tt_nodes, 0)
                            for r in recs:
                                set_nested_field(val, r["field"], r["en"], r["zh"])
                            buf = bytearray()
                            write_typetree_value(val, buf, tt_nodes, 0)
                            repls[pid] = bytes(buf)
                            patched_uabp_objs += 1
                        n["data"] = rebuild_serialized_file(raw_sf, repls)
                payload = rebuild_unityfs(uf)
                fout.write(payload)
                new_len = len(payload)

            elif ekind == "UABR" and ename in uabr_by_bundle:
                fin.seek(eoff)
                uf = parse_unityfs(fin.read(elen))
                nodes_map = uabr_by_bundle[ename]
                for n in uf["nodes"]:
                    if n["path"] in nodes_map:
                        raw_sf = n["data"]
                        sf = parse_serialized_file(raw_sf)
                        omap = {o["path_id"]: o for o in sf["objects"]}
                        repls = {}
                        for r in nodes_map[n["path"]]:
                            pid = r["path_id"]
                            o = omap[pid]
                            tt_nodes = typetrees[r["class"]]
                            val, _ = read_typetree_value(raw_sf, sf["data_offset"] + o["byte_start"], tt_nodes, 0)
                            assert val["m_text"] == r["en"]
                            val["m_text"] = r["zh"]
                            buf = bytearray()
                            write_typetree_value(val, buf, tt_nodes, 0)
                            repls[pid] = bytes(buf)
                            patched_uabr_objs += 1
                        n["data"] = rebuild_serialized_file(raw_sf, repls)
                payload = rebuild_unityfs(uf)
                fout.write(payload)
                new_len = len(payload)
                patched_uabr_bundles += 1

            else:
                fin.seek(eoff)
                rem = elen
                while rem > 0:
                    chunk = fin.read(min(16 * 1024 * 1024, rem))
                    if not chunk:
                        raise EOFError("Unexpected EOF reading original .hdog")
                    fout.write(chunk)
                    rem -= len(chunk)
                new_len = elen

            new_dir.append((new_off, new_len, ename, ekind))

        dir_offset = fout.tell()
        assert dir_offset <= 0xFFFFFFFF, f".hdog exceeds 4GiB uint32 offset limit: {dir_offset}"
        for noff, nlen, ename, ekind in new_dir:
            nb = ename.encode("utf-8")
            fout.write(struct.pack("<II", noff, nlen))
            fout.write(write_7bit_int(len(nb)))
            fout.write(nb)
            fout.write(ekind.encode("ascii"))
        fout.write(struct.pack("<II", len(new_dir), dir_offset))

    print(f"  -> Built {os.path.basename(out_hdog_path)}: UABP_objs={patched_uabp_objs}, UABR_bundles={patched_uabr_bundles}, UABR_objs={patched_uabr_objs}")

def main():
    t0 = time.time()
    print("=== H3VR2 (Footlong) Simplified Chinese Localization Builder ===")
    typetrees = json.load(open(os.path.join(TOOLS_DIR, "typetrees.json"), "r", encoding="utf-8"))

    print("[1/5] Loading translated strings from localization/zh-CN/...")
    i2_rows = load_records("i2_languages_core", int_fields=("index",))
    uabp_rows = load_records("uabp_content_strings", int_fields=("path_id",))
    uabr_rows = load_records("uabr_ui_strings", int_fields=("path_id",))

    all_chars = set()
    for r in i2_rows:
        all_chars.update(r.get("zh_en", ""))
        all_chars.update(r.get("zh_title", ""))
        all_chars.update(r.get("zh_desc", ""))
    for r in uabp_rows:
        all_chars.update(r.get("zh", ""))
    for r in uabr_rows:
        all_chars.update(r.get("zh", ""))

    print(f"[2/5] Building static Simplified Chinese TrueType font (covering {len(all_chars):,} active chars + GB2312)...")
    ttf_bytes = build_chinese_ttf(all_chars, os.path.join(TOOLS_DIR, ".font_cache"))
    cmap = TTFont(io.BytesIO(ttf_bytes)).getBestCmap()
    missing_cjk = [ch for ch in sorted(all_chars) if ord(ch) >= 0x3000 and not (0xE000 <= ord(ch) <= 0xF8FF) and ord(ch) not in cmap]
    if missing_cjk:
        print(f"  [WARN] Missing {len(missing_cjk)} uncommon symbols in font: {missing_cjk[:10]}")
    else:
        print(f"  -> 100% CJK & symbol coverage verified! ({len(cmap):,} glyphs in cmap)")

    print("[3/5] Patching APK assets/bin/Data/data.unity3d & signing APK (v1 + v2 + v3 + 4-byte zipalign)...")
    with zipfile.ZipFile(ORIG_APK, "r") as zf:
        du_bundle = parse_unityfs(zf.read("assets/bin/Data/data.unity3d"))
    for n in du_bundle["nodes"]:
        if n["path"] == "resources.assets":
            n["data"] = patch_resources_assets(n["data"], i2_rows, ttf_bytes, typetrees)
    new_data_unity3d = rebuild_unityfs(du_bundle)
    build_and_sign_apk(
        ORIG_APK,
        OUT_APK,
        {"assets/bin/Data/data.unity3d": (new_data_unity3d, 0)},
        os.path.join(TOOLS_DIR, "signing_keys"),
    )
    verify_apk_v2_and_v3(OUT_APK)
    print(f"  -> Verified localized APK: {os.path.basename(OUT_APK)} ({os.path.getsize(OUT_APK):,} bytes)")

    print("[4/5] Repacking localized .hdog archives into com.rustltd.h3vr2_zh-CN/...")
    for arch_label, fn in [("footlong.base", "footlong.base.hdog"), ("footlong.preorder_meta", "footlong.preorder_meta.hdog")]:
        repack_hdog_archive(
            arch_label,
            os.path.join(ORIG_HDOG_DIR, fn),
            os.path.join(OUT_HDOG_DIR, fn),
            uabp_rows,
            uabr_rows if arch_label == "footlong.base" else [],
            typetrees,
        )

    print(f"[5/5] All done in {time.time() - t0:.1f}s!")

if __name__ == "__main__":
    main()
