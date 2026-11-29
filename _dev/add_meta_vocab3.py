"""第三批：靶场读数、近战/手榴弹/枪口配件的枚举与标签，以及灯牌/来源变体规则。"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "h3vr2zh"))
from h3vr2zh.tm import TM  # noqa: E402
from h3vr2zh import runtime  # noqa: E402

TERMS = {
    # 靶场读数标签
    "deviation": "偏差", "spread": "散布", "pts": "分",
    # 近战
    "Handiness": "便携性", "Damage Types": "伤害类型", "Damage Type": "伤害类型",
    "Weapon Type": "武器类型", "Bladed": "刃击", "Piercing": "穿刺", "Blunt": "钝击",
    "One Handed": "单手", "Two Handed": "双手", "Tool": "工具",
    # 枪口配件
    "Bore Diameter": "内径",
    # 手榴弹
    "Fuse Type": "引信类型", "Pinned": "拔销", "Impact": "撞击", "Functions": "功能",
    "Damage": "伤害", "Overpressure": "超压", "Fragmenting": "破片", "Sensory": "感官",
    "Blinding": "致盲", "Deafening": "致聋", "Jamming": "干扰", "Temperature": "温度",
    "Cryo": "冷冻",
    # 枪机动作
    "Rolling Block": "滚块闭锁", "Internal Piston": "内置活塞",
    # 射击模式
    "Full Auto": "全自动", "Semi Auto": "半自动", "Burst": "点射", "Safe": "保险",
    # 其他
    "Facility Run in Progress": "设施行动进行中",
}

RULES = [
    # 来源变体：Sweden (meme) / United States Of America (sci-fi)
    {"re": "^(.+?) \\(meme\\)$", "zh": "{T:$1}（梗）"},
    {"re": "^(.+?) \\(sci-fi\\)$", "zh": "{T:$1}（科幻）"},
    # 靶场：0/100pts、0.0mm deviation、0.0mm spread、0m
    {"re": "^([0-9]+)\\s*/\\s*([0-9]+)\\s*pts$", "zh": "$1/$2 分"},
    {"re": "^([0-9]+(?:\\.[0-9]+)?)\\s*mm\\s+(deviation|spread)$", "zh": "{T:$2} $1 毫米"},
    {"re": "^([0-9]+(?:\\.[0-9]+)?)\\s*m$", "zh": "$1 米"},
]


def nicify(s):
    import re
    return re.sub(r"(?<=[a-z])(?=[A-Z])", " ", s)


def main():
    tm = TM.load(os.path.join(ROOT, "h3vr2zh", "data"))
    added, kept = [], []
    for key, zh in TERMS.items():
        for form in {key, nicify(key)}:
            cur = tm.strings.get(form)
            if cur == zh:
                continue
            if cur:
                kept.append((form, cur, zh))
                continue
            tm.strings[form] = zh
            added.append((form, zh))

    pat_path = os.path.join(ROOT, "h3vr2zh", "data", "patterns.json")
    data = json.load(open(pat_path, encoding="utf-8"))
    have = {p["re"] for p in data["patterns"]}
    new_rules = [r for r in RULES if r["re"] not in have]
    data["patterns"] += new_rules

    print(f"新增 {len(added)} 条词条、{len(new_rules)} 条规则；保留已有译文 {len(kept)} 条")
    for k, cur, zh in kept[:10]:
        print(f"   [keep] {k!r} 已有 {cur!r}（想要 {zh!r}）")
    for k, zh in added[:12]:
        print(f"   + {k!r} → {zh!r}")
    for r in new_rules:
        print(f"   + 规则 {r['re']} → {r['zh']}")

    tm.save(os.path.join(ROOT, "h3vr2zh", "data"))
    json.dump(data, open(pat_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    out = runtime.write_runtime_dict(tm, log=print)
    runtime.deploy_dict(log=lambda *a: None)
    print("词表:", len(tm.strings), "→", os.path.relpath(out, ROOT))


if __name__ == "__main__":
    main()
