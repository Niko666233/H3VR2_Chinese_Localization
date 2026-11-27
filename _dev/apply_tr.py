import os, json, re, sys
ROOT = r"C:\Users\niko6\Desktop\Work\H3VR2_Chinese_Localization"
sys.path.insert(0, os.path.join(ROOT, "h3vr2zh"))
from h3vr2zh.tm import TM

tm = TM.load(os.path.join(ROOT, "h3vr2zh", "data"))

# 1) Sosig 系列统一（香肠枪 = Sosiggun，香肠人 = Sosig 本体/其装备）
OVERRIDE = {
    "Sosig AA12": "香肠枪 AA12",
    "Sosig AA12 Suppressed": "香肠枪 AA12（消音）",
    "Sosig Deagle": "香肠枪 沙鹰",
    "Sosig Deagle Suppressed": "香肠枪 沙鹰（消音）",
    "Sosig M1014": "香肠枪 M1014",
    "Sosig M1014 Suppressed": "香肠枪 M1014（消音）",
    "Sosig M870": "香肠枪 M870",
    "Sosig M870 Suppressed": "香肠枪 M870（消音）",
    "Sosig M9": "香肠枪 M9",
    "Sosig M9 Suppressed": "香肠枪 M9（消音）",
    "Sosig MP7": "香肠枪 MP7",
    "Sosig MP7 Suppressed": "香肠枪 MP7（消音）",
    "Sosig Mk17": "香肠枪 Mk17",
    "Sosig Mk17 Suppressed": "香肠枪 Mk17（消音）",
    "Sosig Mk18": "香肠枪 Mk18",
    "Sosig Mk18 Suppressed": "香肠枪 Mk18（消音）",
    "Sosig R40DS": "香肠枪 R40DS",
    "Sosig R40DS Suppressed (Somehow)": "香肠枪 R40DS（不知怎么消了音）",
    "Sosig R700": "香肠枪 R700",
    "Sosig R700 Suppressed": "香肠枪 R700（消音）",
    "Sosig SMG45": "香肠枪 SMG45",
    "Sosig SMG45 Suppressed": "香肠枪 SMG45（消音）",
    "Sosig SMG9k": "香肠枪 SMG9k",
    "Sosig SMG9k Suppressed": "香肠枪 SMG9k（消音）",
    "Sosig Grenade": "香肠榴弹",
    "Sosig Machete": "香肠人砍刀",
    "Sosig Nightstick": "香肠人警棍",
    "Sosig Rapier": "香肠人刺剑",
    "Sosig Nanite Knife": "香肠人纳米短刀",
    "Sosig Nanite Club 1": "香肠人纳米短棍 1型",
    "Sosig Nanite Club 2": "香肠人纳米短棍 2型",
    "Sosig Nanite Club 3": "香肠人纳米短棍 3型",
    "Sosig Nanite Launcher": "香肠人纳米发射器",
    "Sosig Nanite Sledge": "香肠人纳米大锤",
}

# 2) 新增/缺失文本
NEW = {
    # --- 配件特性（AttachmentFeatureDef）
    "Sound Suppression": "声音抑制",
    "Flash Suppression": "消焰",
    "Illumination": "照明",
    "Decorative": "装饰",
    "Grip": "握把",
    "Stock": "枪托",
    "Sound Making": "发声",
    "Laser Designator": "激光指示器",
    "Recoil Compensation": "后坐力补偿",
    "Fixed Scope": "定倍瞄准镜",
    "Unit Scope": "通用瞄准镜",
    "Micro Sight": "微型瞄具",
    "LPVO Scope": "LPVO 光学瞄准镜",
    "MPVO Scope": "MPVO 光学瞄准镜",
    "HPVO Scope": "HPVO 光学瞄准镜",
    "Chevron Horseshoe BDC": "山形马蹄 BDC 分划",
    # --- 设施天气（FacilityWeatherDef）
    "Time Storm": "时间风暴",
    "Gravity Storm": "重力风暴",
    "Radiation Leak": "辐射泄漏",
    "Nanite Leak": "纳米机器人泄漏",
    "Confetti Party": "彩纸派对",
    "Misty": "薄雾",
    "Gloomy": "阴霾",
    "Chill": "寒意",
    "Grill": "炙烤",
    # --- 配装
    "Randomized": "随机配装",
    # --- 瞄具/导轨（新版本新增）
    "1x MiniPrism": "MiniPrism ×1",
    "3x MiniPrism": "MiniPrism ×3",
    "ACOS Mini": "ACOS Mini",
    "Adapter": "转接座",
    "AimPro Mikro 30mm Spacer": "AimPro Mikro 30mm 垫片",
    "AimPro Mikro 39mm Spacer": "AimPro Mikro 39mm 垫片",
    "AimPro Mikro Standard Mount": "AimPro Mikro 标准转接座",
    "AimPro Mikro T-2 Reflex Sight": "AimPro Mikro T-2 反射式瞄具",
    "MiniPrism Cantilever Spacer": "MiniPrism 悬臂垫片",
    "MiniPrism Rail Mount": "MiniPrism 导轨底座",
    "MiniPrism Spacer": "MiniPrism 垫片",
    # --- SCAR 家族（新版本新增）
    "SCAR": "SCAR",
    "SCAR-H": "SCAR-H",
    "SCAR-L": "SCAR-L",
    "SCAR-H CQC": "SCAR-H CQC",
    "SCAR-L CQC": "SCAR-L CQC",
    "SCAR Rear Sight": "SCAR 照门",
    "SCAR-H 10rd Magazine": "SCAR-H 10发弹匣",
    "SCAR-H 10rd Magazine Tan": "SCAR-H 10发弹匣（沙色）",
    "SCAR-H 20rd Magazine": "SCAR-H 20发弹匣",
    "SCAR-H 20rd Magazine Tan": "SCAR-H 20发弹匣（沙色）",
    # --- 界面
    "+20% XP": "+20% 经验",
    "-30 pts": "-30 分",
    "1 Challenge": "1 个挑战",
    "11 pts": "11 分",
    "11 pts / 12.32s": "11 分 / 12.32 秒",
    "41 pts": "41 分",
    "72 FPS": "72 帧",
    "(0 MOA ↑, 0 MOA →)": "（0 MOA ↑，0 MOA →）",
    "<size=12><font=\"VendOS/FontAwesome/FA6SDF\">\ue2b4</font></size>\nEmpty": "<size=12><font=\"VendOS/FontAwesome/FA6SDF\">\ue2b4</font></size>\n清空",
    "<size=12><font=\"VendOS/FontAwesome/FA6SDF\">\uf07a</font></size>\nSpawn 8": "<size=12><font=\"VendOS/FontAwesome/FA6SDF\">\uf07a</font></size>\n生成 8",
    "Another Folder Here I guess": "这里大概还能再放个文件夹",
    "Debug Menu": "调试菜单",
    "Forecast:": "预报：",
    "LAST CHANCE": "最后机会",
    "No resources will be given upon removal!": "移除后不会返还任何资源！",
    "Points:": "点数：",
    "Restart": "重新开始",
    "Select Containers to Empty": "选择要清空的容器",
    "Time:": "时间：",
    "Unstuck": "脱困",
    "Weather": "天气",
    "Weather Name": "天气名称",
}

tm.strings.update(OVERRIDE)
tm.strings.update(NEW)
tm.i2.setdefault("Vendos/SpawnR/EmptyablePrefix", {})["en"] = "卸下 ×"

tm.save(os.path.join(ROOT, "h3vr2zh", "data"))

# 残留检查
left = [k for k in tm.strings if re.search(r"烤肠|德林杰|折管式", tm.strings[k])]
print("残留旧译名:", left)

ext = json.load(open(os.path.join(ROOT, "work", "extracted.json"), encoding="utf-8"))
cov = tm.coverage(ext)
for layer, (total, done, missing) in cov.items():
    print(f"{layer:5s}: {done}/{total} = {done*100.0/max(total,1):5.1f}%  缺 {len(missing)} 条唯一文本")
for layer in ("i2", "uabp", "uabr"):
    for s in cov[layer][2]:
        print("   缺", layer, repr(s)[:90])
