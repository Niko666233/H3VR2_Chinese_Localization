import json, os, re
HERE = os.path.dirname(os.path.abspath(__file__))
ser = json.load(open(os.path.join(HERE, "uabp_fields.json"), encoding="utf-8"))

GUID = re.compile(r"^[0-9a-f]{16,32}$")
def natural(s):
    if not s or len(s) < 2 or len(s) > 400:
        return False
    if "://" in s or GUID.match(s) or s.startswith("UnityEngine.") or "Version=" in s:
        return False
    if "/" in s and " " not in s:
        return False
    if "_" in s and " " not in s:
        return False
    if not re.search(r"[A-Za-z]{2,}", s):
        return False
    return True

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
rows = []
for cls, fields in ser.items():
    wl = WHITELIST.get(cls, [])
    for path, d in fields.items():
        if any(path == w or path.startswith(w + ".") or path.startswith(w + "[") for w in wl):
            continue
        good = [s for s in d["samples"] if natural(s)]
        if good and d["n"] >= 2:
            rows.append((d["n"], cls, path, good[0][:80]))
rows.sort(reverse=True)
for n, cls, path, samp in rows:
    print(f"{n:5d}  {cls}.{path}  |  {samp}")
print("total:", len(rows))
print("\n=== WikiPage / WikiDefinition all fields ===")
for cls in ("Footlong.VendOS.WienRpedia.WikiPage", "Footlong.VendOS.WienRpedia.WikiDefinition",
            "Footlong.Content.ItemDef", "Footlong.Content.ItemWorkOrderMetadataDef",
            "Footlong.Content.ItemClassificationDef", "Footlong.Content.ItemFamilyDef"):
    print("--", cls)
    for path, d in ser.get(cls, {}).items():
        print(f"   {d['n']:4d} {path} | {d['samples'][0][:70]!r}")
