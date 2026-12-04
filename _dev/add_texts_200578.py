"""2026-12 游戏更新（200578）后的新增文本：弹药曳光/亚音速/开尖写法、Augmeatations、灰狗变体、
VendO 资源整取、坐姿校准、射速靶读数。"""
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TM_P = os.path.join(ROOT, "h3vr2zh", "data", "tm.json")
PT_P = os.path.join(ROOT, "h3vr2zh", "data", "patterns.json")
MARK = "9x19mm 115gr Tracer FMJ"

ADD = {
    # —— 弹药：新版把 Tracer / Subsonic / OTM 写在弹种前面 ——
    ".22 Hornet M196 Tracer FMJ": ".22 Hornet M196 全金属被甲曳光弹",
    ".22LR 40gr Tracer LRN": ".22LR 40格令圆头铅曳光弹",
    ".45 ACP M1 Tracer FMJ": ".45 ACP M1 全金属被甲曳光弹",
    ".45-70 Govt. 405gr Tracer LRNFP": ".45-70 Govt. 405格令平头铅曳光弹",
    "5.45x39mm 7T3 Tracer FMJ": "5.45x39mm 7T3 全金属被甲曳光弹",
    "5.56x45mm Mk262 Mod 1 OTM": "5.56x45mm Mk262 Mod 1 开尖竞赛弹",
    "5.56x45mm Subsonic 77gr OTM": "5.56x45mm 亚音速 77格令开尖竞赛弹",
    "7.62x39mm T45 Tracer FMJ": "7.62x39mm T45 全金属被甲曳光弹",
    "7.62x39mm US Subsonic FMJ": "7.62x39mm US 全金属被甲亚音速弹",
    "7.62x51mm M118LR Match OTM": "7.62x51mm M118LR 竞赛级开尖弹",
    "7.62x51mm M62 Tracer FMJ": "7.62x51mm M62 全金属被甲曳光弹",
    "7.62x54mmR T46 Tracer FMJ": "7.62x54mmR T46 全金属被甲曳光弹",
    "9x19mm 115gr Tracer FMJ": "9x19mm 115格令全金属被甲曳光弹",
    # —— 新系统 / 新敌人 / 新挑战 ——
    "Augmeatations": "肉体强化",
    "Augmeatations: Offense": "肉体强化：进攻",
    "Festive Meat": "节日肉",
    "Greydog Exploding": "爆炸灰狗香肠人",
    "Greydog Mini": "迷你灰狗香肠人",
    "SoSec Sweeper": "香肠安保清扫者",
    "Noisemaker": "噪音制造器",
    "M1917 Bayonet": "M1917 刺刀",
    "Trapdoor 1884 Bayonet": "活门式 1884 刺刀",
    "Kill Alert Response Sosigs": "击杀警报响应香肠人",
    "Kill Sosig Guards": "击杀香肠人警卫",
    "Melee Sosigs Without Raising Alert": "不触发警报近战击杀香肠人",
    "Recycle Sosig Ammo Cells in Facility": "在设施内回收香肠弹药单元",
    "Recycle Sosiguns in Facility": "在设施内回收香肠枪",
    "Use Offensive Powerups in Facility": "在设施内使用进攻强化道具",
    "Use Tech Powerups in Facility": "在设施内使用科技强化道具",
    # —— VendO 资源整取 / 坐姿校准 ——
    "All Meat": "全部肉料",
    "All Metal": "全部金属",
    "All Mustard": "全部芥末",
    "Withdraw Everything": "全部取出",
    "Minimum withdrawable amount is 200 Units!": "最少只能取出 200 单位！",
    "Could not withdraw all requested resources; please clear shelf and try again!":
        "无法取出全部所需资源，请清空货架后重试！",
    "(Hold)": "（按住）",
    "CalibrateSeatedHeight": "校准坐姿高度",
    "Calibrate Seated Height": "校准坐姿高度",
}

RULES = [
    {"re": r"^\[Shot ([0-9]+)\]\s*\n\s*([0-9.]+) m/s\s*\n\s*([0-9.]+) g\s*\n\s*([0-9.]+) J\s*\n\s*([0-9.]+) RPM$",
     "zh": "[第 $1 发]\n  $2 米/秒\n  $3 克\n  $4 焦耳\n  $5 转/分"},
]


def main():
    tm = json.load(open(TM_P, encoding="utf-8"))
    strings = tm["strings"]
    if MARK in strings:
        print("已加过，跳过词条")
    else:
        for k, v in ADD.items():
            strings.setdefault(k, v)
        json.dump(tm, open(TM_P, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print(f"词条 +{len(ADD)} → {len(strings)}")

    pats = json.load(open(PT_P, encoding="utf-8"))
    have = {p["re"] for p in pats["patterns"]}
    added = 0
    for r in RULES:
        if r["re"] not in have:
            pats["patterns"].append(r)
            added += 1
    if added:
        json.dump(pats, open(PT_P, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"规则 +{added} → {len(pats['patterns'])}")


if __name__ == "__main__":
    main()
