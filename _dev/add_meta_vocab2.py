"""补第二批：完整国家表（含美洲/加勒比）、时代（Era）、面板标签、连字符写法，以及单位规则。"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "h3vr2zh"))
from h3vr2zh.tm import TM  # noqa: E402
from h3vr2zh import runtime  # noqa: E402

COUNTRY = {
    # 前 54 个已在第一批里，这里补齐后半段
    "Türkiye": "土耳其", "Cyprus": "塞浦路斯", "Syria": "叙利亚", "Lebanon": "黎巴嫩",
    "Jordan": "约旦", "Palestine": "巴勒斯坦", "StateOfIsrael": "以色列", "Iraq": "伊拉克",
    "Kuwait": "科威特", "Iran": "伊朗", "SaudiArabia": "沙特阿拉伯", "Qatar": "卡塔尔",
    "Bahrain": "巴林", "UnitedArabEmirates": "阿联酋", "Oman": "阿曼", "Yemen": "也门",
    "Pakistan": "巴基斯坦", "Afghanistan": "阿富汗", "Turkmenistan": "土库曼斯坦",
    "Uzbekistan": "乌兹别克斯坦", "Tajikistan": "塔吉克斯坦", "Kyrgyzstan": "吉尔吉斯斯坦",
    "Kazakhstan": "哈萨克斯坦", "Georgia": "格鲁吉亚", "Azerbaijan": "阿塞拜疆",
    "RussianFederation": "俄罗斯联邦", "SovietRussia": "苏联", "RussianEmpire": "俄罗斯帝国",
    "Mongolia": "蒙古", "NorthKorea": "朝鲜", "SouthKorea": "韩国", "Japan": "日本",
    "Taiwan": "台湾", "Nepal": "尼泊尔", "India": "印度", "SriLanka": "斯里兰卡",
    "Bangladesh": "孟加拉国", "Bhutan": "不丹", "Myanmar": "缅甸", "Laos": "老挝",
    "Thailand": "泰国", "Vietnam": "越南", "Cambodia": "柬埔寨", "Malaysia": "马来西亚",
    "Singapore": "新加坡", "Indonesia": "印度尼西亚", "Brunei": "文莱", "Philippines": "菲律宾",
    "PapuaNewGuinea": "巴布亚新几内亚", "Egypt": "埃及", "Libya": "利比亚",
    "Tunisia": "突尼斯", "Malta": "马耳他", "Algeria": "阿尔及利亚", "Morocco": "摩洛哥",
    "WesternSahara": "西撒哈拉", "Mauritania": "毛里塔尼亚", "Mali": "马里",
    "Niger": "尼日尔", "Chad": "乍得", "Sudan": "苏丹", "Eritrea": "厄立特里亚",
    "Djibouti": "吉布提", "Ethiopia": "埃塞俄比亚", "Somalia": "索马里",
    "SouthSudan": "南苏丹", "CentralAfricanRepublic": "中非", "Cameroon": "喀麦隆",
    "Nigeria": "尼日利亚", "Benin": "贝宁", "Togo": "多哥", "Ghana": "加纳",
    "BurkinaFaso": "布基纳法索", "IvoryCoast": "科特迪瓦", "Guinea": "几内亚",
    "Senegal": "塞内加尔", "Gambia": "冈比亚", "GuineaBissau": "几内亚比绍",
    "SierraLeone": "塞拉利昂", "Liberia": "利比里亚", "EquatorialGuinea": "赤道几内亚",
    "Gabon": "加蓬", "RepublicOfTheCongo": "刚果（布）",
    "DemocraticRepublicOfTheCongo": "刚果（金）", "Uganda": "乌干达", "Kenya": "肯尼亚",
    "Rwanda": "卢旺达", "Burundi": "布隆迪", "Tanzania": "坦桑尼亚", "Zambia": "赞比亚",
    "Angola": "安哥拉", "Malawi": "马拉维", "Mozambique": "莫桑比克",
    "Zimbabwe": "津巴布韦", "Botswana": "博茨瓦纳", "Namibia": "纳米比亚",
    "Eswatini": "斯威士兰", "Lesotho": "莱索托", "SouthAfrica": "南非",
    "Madagascar": "马达加斯加", "Bermuda": "百慕大", "Bahamas": "巴哈马", "Cuba": "古巴",
    "Jaimaca": "牙买加", "Haiti": "海地", "DominicanRepublic": "多米尼加",
    "PuertoRico": "波多黎各", "CaymanIslands": "开曼群岛",
    "BritishVirginIslands": "英属维尔京群岛", "Anguilla": "安圭拉", "Montserrat": "蒙特塞拉特",
    "Guadeloupe": "瓜德罗普", "Dominica": "多米尼克", "Martinique": "马提尼克",
    "StLucia": "圣卢西亚", "StVincentAndTheGrenadines": "圣文森特和格林纳丁斯",
    "Barbados": "巴巴多斯", "Grenada": "格林纳达", "TrinidadAndTobago": "特立尼达和多巴哥",
    "Aruba": "阿鲁巴", "Curacao": "库拉索", "Guatemala": "危地马拉", "Belize": "伯利兹",
    "Honduras": "洪都拉斯", "ElSalvador": "萨尔瓦多", "Nicaragua": "尼加拉瓜",
    "CostaRica": "哥斯达黎加", "Panama": "巴拿马", "Colombia": "哥伦比亚",
    "Venezuela": "委内瑞拉", "Guyana": "圭亚那", "Suriname": "苏里南",
    "FrenchGuiana": "法属圭亚那", "Ecuador": "厄瓜多尔", "Peru": "秘鲁", "Brazil": "巴西",
    "Bolivia": "玻利维亚", "Paraguay": "巴拉圭", "Chile": "智利", "Argentina": "阿根廷",
    "Uruguay": "乌拉圭", "FalklandIslands": "福克兰群岛", "Antarctica": "南极洲",
    "China": "中国", "HongKong": "香港", "Macau": "澳门",
}

ERA = {
    "Prehistory": "史前", "Ancient": "古代", "MiddleAges": "中世纪",
    "Rennaissance": "文艺复兴", "Renaissance": "文艺复兴", "Colonial": "殖民时期",
    "WildWest": "西部拓荒", "TurnOfTheCentury": "世纪之交", "WW1": "一战", "WW2": "二战",
    "PostWar": "战后", "Modern": "现代", "Futuristic": "未来",
    "GroundedFictional": "写实虚构", "SciFiFictional": "科幻虚构", "Meme": "梗",
}

LABEL = {
    "Mount Type": "导轨类型", "Mount Types": "导轨类型", "Capacity": "容量",
    "Container Type": "容器类型", "Feed Options": "供弹方式", "Firing Modes": "射击模式",
    "Lo-Sec": "低安保", "Hi-Sec": "高安保", "Origin Country": "来源国",
    "Introduction Year": "推出年份", "Default Rounds": "默认弹药",
    "Barrel Length": "枪管长度", "Inaccuracy": "精度",
    "United States Of America (meme)": "美国（梗）",
}

RULES = [
    {"re": "^([0-9]+(?:\\.[0-9]+)?)mm$", "zh": "$1 毫米"},
    {"re": "^([0-9]+(?:\\.[0-9]+)?) ?cm$", "zh": "$1 厘米"},
    {"re": "^([0-9]+(?:\\.[0-9]+)?) ?mm$", "zh": "$1 毫米"},
    {"re": "^([0-9]+(?:\\.[0-9]+)?) ?kg$", "zh": "$1 千克"},
    {"re": "^([0-9]+(?:\\.[0-9]+)?) ?g$", "zh": "$1 克"},
    {"re": "^([0-9]+) ?rounds?$", "zh": "$1 发"},
]


def nicify(s):
    return re.sub(r"(?<=[a-z])(?=[A-Z])", " ", s)


def main():
    tm = TM.load(os.path.join(ROOT, "h3vr2zh", "data"))
    added, kept = [], []
    for table in (COUNTRY, ERA, LABEL):
        for key, zh in table.items():
            forms = {key, nicify(key)}
            for form in forms:
                cur = tm.strings.get(form)
                if cur == zh:
                    continue
                if cur:
                    kept.append((form, cur, zh))
                    continue
                tm.strings[form] = zh
                added.append((form, zh))

    # 规则（单位换算）：读现有的 patterns.json，缺哪条补哪条
    pat_path = os.path.join(ROOT, "h3vr2zh", "data", "patterns.json")
    data = json.load(open(pat_path, encoding="utf-8")) if os.path.exists(pat_path) else {"patterns": []}
    have = {p.get("re") for p in data.get("patterns", [])}
    new_rules = [r for r in RULES if r["re"] not in have]
    data["patterns"] = data.get("patterns", []) + new_rules

    print(f"新增 {len(added)} 条词条、{len(new_rules)} 条规则；已有译文不覆盖 {len(kept)} 条")
    for k, cur, zh in kept[:8]:
        print(f"   [keep] {k!r} 已有 {cur!r}（未改成 {zh!r}）")
    for k, zh in added[:10]:
        print(f"   + {k!r} → {zh!r}")
    for r in new_rules:
        print(f"   + 规则 {r['re']} → {r['zh']}")

    tm.save(os.path.join(ROOT, "h3vr2zh", "data"))
    with open(pat_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    out = runtime.write_runtime_dict(tm, log=print)
    runtime.deploy_dict(log=lambda *a: None)
    print("词表:", len(tm.strings), "条 →", os.path.relpath(out, ROOT))


if __name__ == "__main__":
    main()
