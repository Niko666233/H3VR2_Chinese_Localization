import os, sys, json, struct, collections, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tools.unity_assets import parse_serialized_file, read_aligned_str, read_typetree_value

HERE = os.path.dirname(os.path.abspath(__file__))
raw = open(os.path.join(HERE, "uabp_cab.bin"), "rb").read()
sf = parse_serialized_file(raw)
scripts = {}
for o in sf["objects"]:
    if o["class_id"] == 115:
        p = sf["data_offset"] + o["byte_start"]
        _, p = read_aligned_str(raw, p); p += 20
        cn, p = read_aligned_str(raw, p)
        ns, p = read_aligned_str(raw, p)
        scripts[o["path_id"]] = f"{ns}.{cn}" if ns else cn

def walk(val, prefix=""):
    if isinstance(val, str):
        yield prefix, val
    elif isinstance(val, list):
        for i, v in enumerate(val):
            yield from walk(v, f"{prefix}[{i}]")
    elif isinstance(val, dict):
        for k, v in val.items():
            yield from walk(v, f"{prefix}.{k}" if prefix else k)

WORDY = re.compile(r"[A-Za-z]{2,}")
out = collections.defaultdict(lambda: collections.defaultdict(lambda: {"n": 0, "samples": []}))
errors = 0
for o in sf["objects"]:
    if o["class_id"] != 114:
        continue
    p = sf["data_offset"] + o["byte_start"]
    sc_p = struct.unpack_from("<q", raw, p + 20)[0]
    cls = scripts.get(sc_p, "")
    tt = sf["types"][o["type_id"]]["nodes"]
    try:
        val, _ = read_typetree_value(raw, p, tt, 0)
    except Exception:
        errors += 1
        continue
    for path, s in walk(val):
        if not isinstance(s, str) or len(s) < 2:
            continue
        if not WORDY.search(s):
            continue
        # skip object identity fields
        if path in ("m_Name", "m_EditorClassIdentifier", "m_ScriptingClassIdentifier"):
            continue
        d = out[cls][path]
        d["n"] += 1
        if len(d["samples"]) < 3 and s not in d["samples"]:
            d["samples"].append(s)

print("errors:", errors)
ser = {c: {p: v for p, v in fields.items()} for c, fields in out.items()}
json.dump(ser, open(os.path.join(HERE, "uabp_fields.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)

WHITELIST = {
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

print("\n=== UNCOVERED classes with wordy string fields (n>=3) ===")
rows = []
for cls, fields in ser.items():
    wl = WHITELIST.get(cls, [])
    for path, d in fields.items():
        if any(path == w or path.startswith(w + ".") or path.startswith(w + "[") for w in wl):
            continue
        if d["n"] >= 3:
            rows.append((d["n"], cls, path, d["samples"][0][:70]))
rows.sort(reverse=True)
for n, cls, path, samp in rows[:80]:
    print(f"{n:5d}  {cls}.{path}  |  {samp}")
print("total uncovered field-slots >=3:", len(rows))
