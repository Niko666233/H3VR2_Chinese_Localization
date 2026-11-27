import os
import re
import csv
import json
import struct
import zipfile
from tools.unity_assets import (
    parse_unityfs, parse_serialized_file, read_aligned_str, read_cstr,
    read_typetree_value, parse_i2, read_hdog_directory, lz4_decompress,
)

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ORIG_APK = os.path.join(ROOT_DIR, "Hot Dogs, Horseshoes Hand Grenades 2 v200502+20261029_com.rustltd.h3vr2.apk")
ORIG_HDOG_DIR = os.path.join(ROOT_DIR, "com.rustltd.h3vr2")
OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "extracted")

UABP_TRANSLATABLE_FIELDS = {
    "Footlong.Content.ItemSpawnerDef": ["_itemName", "_description"],
    "Footlong.Content.ItemRoundDef": ["_displayName", "_shortName"],
    "Footlong.Content.ItemSpawnerFolder": ["_name"],
    "Footlong.Content.RoundTypeDef": ["_displayName"],
    "Footlong.Content.ScannableDef": ["displayName"],
    "Footlong.Content.KioskGlitchTextSet": ["_texts"],
    "Footlong.WorkOrderDefinition": ["workOrderData"],
    "Footlong.Content.ReflexSightReticle": ["_displayName"],
    "Footlong.WorkOrderProcObjective": ["objectiveName"],
    "Footlong.Content.MountTypeDef": ["_displayName"],
    "Footlong.Content.SosigProfile": ["displayName"],
    "Footlong.WorkOrderProcTemplate": ["templateName"],
    "Footlong.Content.AreaDef": ["_displayName"],
    "Footlong.Content.RoundContainerTypeDef": ["_displayName"],
    "Footlong.Ballistics.Content.ProjectileMaterialDefinition": ["_displayName"],
    "Footlong.Content.SceneDef": ["_name", "_description"],
    "Footlong.Content.ScopeReticle": ["_displayName"],
    "Footlong.NPCIdentity": ["_name"],
    "Footlong.Content.ItemFamilyTypeDef": ["_displayName"],
    "Footlong.Content.StatusEffectDef": ["_displayName"],
    "Footlong.Content.PlayerArmorDef": ["_displayName"],
    "Footlong.FacilityLoadout": ["displayName", "description"],
    "Footlong.Content.GameModeDef": ["_displayName"],
    "Footlong.FacilityCampaign": ["displayName", "description"],
    "Footlong.FacilityBiome": ["displayName"],
}

def extract_non_ress_nodes(f, boff: int, blen: int) -> dict:
    f.seek(boff)
    hdr = f.read(min(4096, blen))
    pos = 0
    sig, pos = read_cstr(hdr, pos)
    if sig != "UnityFS":
        return {}
    ver = struct.unpack_from(">I", hdr, pos)[0]; pos += 4
    _, pos = read_cstr(hdr, pos)
    _, pos = read_cstr(hdr, pos)
    size, ci_sz, ui_sz, flags = struct.unpack_from(">qIII", hdr, pos); pos += 20
    comp_type = flags & 0x3F
    if ver >= 7:
        pos = (pos + 15) & ~15
    if pos + ci_sz > len(hdr):
        f.seek(boff)
        hdr = f.read(pos + ci_sz + 32)
    info = hdr[pos:pos + ci_sz] if comp_type == 0 else lz4_decompress(hdr[pos:pos + ci_sz], ui_sz)
    pos += ci_sz
    if flags & 0x200:
        pos = (pos + 15) & ~15

    ipos = 16
    bcnt = struct.unpack_from(">i", info, ipos)[0]; ipos += 4
    blocks = [struct.unpack_from(">IIH", info, ipos + i * 10) for i in range(bcnt)]
    ipos += bcnt * 10
    ncnt = struct.unpack_from(">i", info, ipos)[0]; ipos += 4
    nodes = []
    max_needed = 0
    for _ in range(ncnt):
        noff, nsz, nfl = struct.unpack_from(">qqI", info, ipos); ipos += 20
        npath, ipos = read_cstr(info, ipos)
        if nfl == 4 and not npath.endswith((".resS", ".resource")):
            nodes.append((noff, nsz, npath))
            max_needed = max(max_needed, noff + nsz)
    if not nodes:
        return {}

    f.seek(boff + pos)
    parts = []
    u_cur = 0
    for u, c, bf in blocks:
        if u_cur >= max_needed:
            break
        raw_c = f.read(c)
        parts.append(raw_c if (bf & 0x3F) == 0 else lz4_decompress(raw_c, u))
        u_cur += u
    stream = b"".join(parts)
    return {npath: stream[noff:noff + nsz] for noff, nsz, npath in nodes}

def extract_uabp_items(raw: bytes, archive_label: str):
    sf = parse_serialized_file(raw)
    scripts = {}
    for o in sf["objects"]:
        if o["class_id"] == 115:
            p = sf["data_offset"] + o["byte_start"]
            _, p = read_aligned_str(raw, p); p += 20
            cn, p = read_aligned_str(raw, p)
            ns, p = read_aligned_str(raw, p)
            scripts[o["path_id"]] = f"{ns}.{cn}" if ns else cn

    items = []
    for o in sf["objects"]:
        if o["class_id"] != 114:
            continue
        p = sf["data_offset"] + o["byte_start"]
        sc_p = struct.unpack_from("<q", raw, p + 20)[0]
        cls = scripts.get(sc_p, "")
        if cls not in UABP_TRANSLATABLE_FIELDS:
            continue
        val, _ = read_typetree_value(raw, p, sf["types"][o["type_id"]]["nodes"], 0)
        obj_name = val.get("m_Name", "")
        if cls == "Footlong.WorkOrderDefinition":
            wod = val.get("workOrderData", {})
            if wod.get("workOrderName", "").strip():
                items.append({"archive": archive_label, "path_id": o["path_id"], "class": cls, "obj_name": obj_name, "field": "workOrderData.workOrderName", "en": wod["workOrderName"], "zh": ""})
            if wod.get("description", "").strip() and not wod["description"].startswith("WorkOrders/"):
                items.append({"archive": archive_label, "path_id": o["path_id"], "class": cls, "obj_name": obj_name, "field": "workOrderData.description", "en": wod["description"], "zh": ""})
            for oi, obj_item in enumerate(wod.get("objectives", [])):
                oname = obj_item.get("objectiveName", "")
                if oname.strip() and not oname.startswith("Objectives/"):
                    items.append({"archive": archive_label, "path_id": o["path_id"], "class": cls, "obj_name": obj_name, "field": f"workOrderData.objectives[{oi}].objectiveName", "en": oname, "zh": ""})
                odesc = obj_item.get("description", "")
                if odesc.strip() and not odesc.startswith("Objectives/"):
                    items.append({"archive": archive_label, "path_id": o["path_id"], "class": cls, "obj_name": obj_name, "field": f"workOrderData.objectives[{oi}].description", "en": odesc, "zh": ""})
        elif cls == "Footlong.Content.KioskGlitchTextSet":
            for ti, txt in enumerate(val.get("_texts", [])):
                if txt.strip():
                    items.append({"archive": archive_label, "path_id": o["path_id"], "class": cls, "obj_name": obj_name, "field": f"_texts[{ti}]", "en": txt, "zh": ""})
        else:
            for fld in UABP_TRANSLATABLE_FIELDS[cls]:
                sval = val.get(fld, "")
                if isinstance(sval, str) and sval.strip():
                    items.append({"archive": archive_label, "path_id": o["path_id"], "class": cls, "obj_name": obj_name, "field": fld, "en": sval, "zh": ""})
    return items, scripts

def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    print("[1/3] Extracting I2Languages from APK assets/bin/Data/data.unity3d...")
    with zipfile.ZipFile(ORIG_APK, "r") as zf:
        du_bundle = parse_unityfs(zf.read("assets/bin/Data/data.unity3d"))
    res_raw = [n["data"] for n in du_bundle["nodes"] if n["path"] == "resources.assets"][0]
    res_sf = parse_serialized_file(res_raw)
    o1664 = [x for x in res_sf["objects"] if x["path_id"] == 1664][0]
    p1664 = res_sf["data_offset"] + o1664["byte_start"]
    i2_doc = parse_i2(res_raw[p1664:p1664 + o1664["byte_size"]])

    i2_records = []
    for idx, t in enumerate(i2_doc["terms"]):
        en, t_en, d_en = t["langs"][2], t["langs"][8], t["langs"][14]
        if en.strip() or t_en.strip() or d_en.strip():
            i2_records.append({
                "index": idx, "term": t["term"],
                "category": t["term"].split("/")[0] if "/" in t["term"] else "",
                "en": en, "title_en": t_en, "desc_en": d_en,
                "fr_ref": t["langs"][3] or t["langs"][9] or "",
                "zh_en": "", "zh_title": "", "zh_desc": "",
            })

    json.dump(i2_records, open(os.path.join(OUT_DIR, "i2_languages_core.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    with open(os.path.join(OUT_DIR, "i2_languages_core.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["index", "term", "category", "en", "title_en", "desc_en", "zh_en", "zh_title", "zh_desc"])
        w.writeheader()
        for r in i2_records:
            w.writerow({k: r[k] for k in w.fieldnames})
    print(f"  -> {len(i2_records)} terms written to i2_languages_core.json/.csv")

    print("[2/3] Extracting UABP ScriptableObject strings from .hdog archives...")
    uabp_items = []
    uabp_scripts = {}
    for arch_label, hdog_fn in [("footlong.base", "footlong.base.hdog"), ("footlong.preorder_meta", "footlong.preorder_meta.hdog")]:
        with open(os.path.join(ORIG_HDOG_DIR, hdog_fn), "rb") as f:
            entries = read_hdog_directory(f)
            uabp_ent = [e for e in entries if e["kind"] == "UABP"][0]
            nodes = extract_non_ress_nodes(f, uabp_ent["offset"], uabp_ent["length"])
            cab_raw = list(nodes.values())[0]
            items, sc_map = extract_uabp_items(cab_raw, arch_label)
            uabp_items.extend(items)
            if arch_label == "footlong.base":
                uabp_scripts = sc_map

    json.dump(uabp_items, open(os.path.join(OUT_DIR, "uabp_content_strings.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    with open(os.path.join(OUT_DIR, "uabp_content_strings.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["archive", "path_id", "class", "obj_name", "field", "en", "zh"])
        w.writeheader()
        w.writerows(uabp_items)
    print(f"  -> {len(uabp_items)} entries written to uabp_content_strings.json/.csv")

    print("[3/3] Scanning 2,514 UABR bundles for hardcoded UI TMP_Text strings...")
    skip_re = re.compile(r"^[\d\s\.,:\-\+/x%°\(\)\[\]=<>!?\*\$#]+$|^[\ue000-\uf8ff\s]+$|^Lorem ipsum|^ABCDEFGHIJKLMNOPQRSTUVWXYZ|^footlong\.|^\d+\.\d+\.\d+\+", re.IGNORECASE)
    ui_entries = []
    with open(os.path.join(ORIG_HDOG_DIR, "footlong.base.hdog"), "rb") as f:
        for ent in read_hdog_directory(f):
            if ent["kind"] != "UABR" or "DevScene" in ent["name"]:
                continue
            for npath, raw in extract_non_ress_nodes(f, ent["offset"], ent["length"]).items():
                if raw[:7] == b"UnityFS":
                    continue
                sf = parse_serialized_file(raw)
                go_localized = set()
                go_names = {}
                cands = []
                for o in sf["objects"]:
                    p = sf["data_offset"] + o["byte_start"]
                    if o["class_id"] == 1:
                        cc = struct.unpack_from("<i", raw, p)[0]
                        gname, _ = read_aligned_str(raw, p + 4 + cc * 12 + 4)
                        go_names[o["path_id"]] = gname
                    elif o["class_id"] == 114:
                        _, go_p = struct.unpack_from("<iq", raw, p)
                        _, sc_p = struct.unpack_from("<iq", raw, p + 16)
                        cls = uabp_scripts.get(sc_p, "")
                        if "Localize" in cls:
                            go_localized.add(go_p)
                        elif cls in ("TMPro.TextMeshProUGUI", "TMPro.TextMeshPro"):
                            val, _ = read_typetree_value(raw, p, sf["types"][o["type_id"]]["nodes"], 0)
                            txt = val.get("m_text", "")
                            if txt and txt.strip() and any(c.isalpha() for c in txt):
                                plain = re.sub(r"<[^>]+>", "", txt).strip()
                                if plain and any(c.isalpha() for c in plain) and not skip_re.match(plain):
                                    if plain not in ("0.0kg", "New Text", "Sample text", "Debug Text"):
                                        cands.append((o["path_id"], go_p, cls, txt))
                for pid, go_p, cls, txt in cands:
                    if go_p not in go_localized:
                        ui_entries.append({"bundle": ent["name"], "node": npath, "path_id": pid, "go_name": go_names.get(go_p, ""), "class": cls, "en": txt, "zh": ""})

    json.dump(ui_entries, open(os.path.join(OUT_DIR, "uabr_ui_strings.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    with open(os.path.join(OUT_DIR, "uabr_ui_strings.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["bundle", "node", "path_id", "go_name", "class", "en", "zh"])
        w.writeheader()
        w.writerows(ui_entries)
    print(f"  -> {len(ui_entries)} instances written to uabr_ui_strings.json/.csv")

if __name__ == "__main__":
    main()
