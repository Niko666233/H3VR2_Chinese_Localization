import io
import os
import gzip
import json
import struct
import zipfile
import subprocess
from fontTools.ttLib import TTFont

from tools.unity_assets import (
    parse_unityfs, parse_serialized_file, read_typetree_value,
    parse_i2, read_hdog_directory,
)
from tools.apk_signer import verify_apk_v2_and_v3

LOC_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(LOC_DIR)
TOOLS_DIR = os.path.join(LOC_DIR, "tools")

OUT_APK = os.path.join(ROOT_DIR, "Hot Dogs, Horseshoes Hand Grenades 2_zh-CN.apk")
OUT_HDOG_DIR = os.path.join(ROOT_DIR, "com.rustltd.h3vr2_zh-CN")
AAPT_EXE = os.path.join(ROOT_DIR, "adb", "aapt.exe")

def main():
    print("=== Running End-to-End Verification on Localized Build ===")
    typetrees = json.load(open(os.path.join(TOOLS_DIR, "typetrees.json"), "r", encoding="utf-8"))

    # 1. Verify APK signature v2 + v3 + zipalign + aapt badging
    assert os.path.exists(OUT_APK), f"Missing {OUT_APK}"
    verify_apk_v2_and_v3(OUT_APK)
    print("  [PASS] APK Signature Scheme v2 + v3 + 4-byte zipalign verified")

    if os.path.exists(AAPT_EXE):
        res = subprocess.run([AAPT_EXE, "dump", "badging", OUT_APK], capture_output=True, text=True, encoding="utf-8", errors="replace")
        assert res.returncode == 0 and "com.rustltd.h3vr2" in res.stdout, f"aapt failed: {res.stderr}"
        first_line = res.stdout.splitlines()[0]
        print(f"  [PASS] aapt dump badging: {first_line}")

    # 2. Verify data.unity3d -> resources.assets objects
    with zipfile.ZipFile(OUT_APK, "r") as zf:
        du = parse_unityfs(zf.read("assets/bin/Data/data.unity3d"))
    res_raw = [n["data"] for n in du["nodes"] if n["path"] == "resources.assets"][0]
    sf = parse_serialized_file(res_raw)
    omap = {o["path_id"]: o for o in sf["objects"]}

    v238, _ = read_typetree_value(res_raw, sf["data_offset"] + omap[238]["byte_start"], typetrees["Font_128"], 0)
    font_raw_bytes = bytes(v238["m_FontData"]) if isinstance(v238["m_FontData"], list) else v238["m_FontData"]
    tt_font = TTFont(io.BytesIO(font_raw_bytes))
    cmap = tt_font.getBestCmap()
    assert len(cmap) > 7000, f"Font cmap unexpectedly small: {len(cmap)}"

    v1672, _ = read_typetree_value(res_raw, sf["data_offset"] + omap[1672]["byte_start"], typetrees["TMPro.TMP_FontAsset"], 0)
    assert v1672["m_SourceFontFile"] == {"m_FileID": 0, "m_PathID": 238}
    assert v1672["m_AtlasPopulationMode"] == 1 and v1672["m_AtlasWidth"] == 1024

    p1676 = sf["data_offset"] + omap[1676]["byte_start"]
    b1676 = res_raw[p1676 : p1676 + omap[1676]["byte_size"]]
    assert len(b1676) == 312
    assert struct.unpack_from("<iiq", b1676, 0xAC) == (1, 0, 1672)
    assert struct.unpack_from("<iq", b1676, 0xC4) == (0, 1674)  # shifted by +12 bytes, m_defaultSpriteAsset intact!

    p1664 = sf["data_offset"] + omap[1664]["byte_start"]
    i2_doc = parse_i2(res_raw[p1664 : p1664 + omap[1664]["byte_size"]])
    assert len(i2_doc["terms"]) == 831
    zh_sample = [t["langs"][2] for t in i2_doc["terms"] if any("\u4e00" <= c <= "\u9fff" for c in t["langs"][2])]
    print(f"  [PASS] resources.assets verified: Font238 glyphs={len(cmap)}, TMP_Settings fallback=(0,1672), I2 zh_en terms={len(zh_sample)} (sample: {zh_sample[:4]})")

    # 3. Verify .hdog archives
    for fn, expected_cnt in [("footlong.base.hdog", 2561), ("footlong.preorder_meta.hdog", 7)]:
        hp = os.path.join(OUT_HDOG_DIR, fn)
        assert os.path.exists(hp), f"Missing {hp}"
        fsize = os.path.getsize(hp)
        with open(hp, "rb") as f:
            assert f.read(5) == b"HDOG\x00"
            entries = read_hdog_directory(f)
            assert len(entries) == expected_cnt, f"{fn} count {len(entries)} != {expected_cnt}"
            for e in entries:
                assert 5 <= e["offset"] <= fsize and e["offset"] + e["length"] <= fsize
            # Verify INFO manifest gzip JSON
            info_e = [e for e in entries if e["kind"] == "INFO"][0]
            f.seek(info_e["offset"])
            manifest = json.loads(gzip.decompress(f.read(info_e["length"])).decode("utf-8-sig"))
            assert isinstance(manifest, dict)
            # Verify UABP parses cleanly
            uabp_e = [e for e in entries if e["kind"] == "UABP"][0]
            f.seek(uabp_e["offset"])
            uf_p = parse_unityfs(f.read(uabp_e["length"]))
            sf_p = parse_serialized_file([n["data"] for n in uf_p["nodes"] if n["flags"] == 4][0])
            assert len(sf_p["objects"]) > 0

            # Spot-check StartScreen & Hub in footlong.base.hdog
            if fn == "footlong.base.hdog":
                for bname in ("footlong.base_StartScreen", "footlong.base_Hub"):
                    be = [e for e in entries if e["name"] == bname][0]
                    f.seek(be["offset"])
                    uf_b = parse_unityfs(f.read(be["length"]))
                    for n in uf_b["nodes"]:
                        if n["flags"] == 4:
                            parse_serialized_file(n["data"])
        print(f"  [PASS] {fn} verified ({fsize:,} bytes, {len(entries)} entries)")

    print("=== ALL VERIFICATION CHECKS PASSED SUCCESSFULLY! ===")

if __name__ == "__main__":
    main()
