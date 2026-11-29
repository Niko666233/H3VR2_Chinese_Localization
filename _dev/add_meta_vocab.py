"""把物品信息面板里的枚举值（国家 / 枪机动作 / 枪械类型 / 供弹方式 / 安保等级 / 弹药属性 …）
补进词表。这些值在游戏里是枚举名，面板直接 ToString（再插空格）显示，只能靠运行时词表翻译。

用法：python _dev/add_meta_vocab.py [--dry]
"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "h3vr2zh"))
from h3vr2zh.tm import TM  # noqa: E402
from h3vr2zh import runtime  # noqa: E402

COUNTRY = {
    "UnitedStatesOfAmerica": "美国", "Canada": "加拿大", "Mexico": "墨西哥",
    "UnitedKingdom": "英国", "England": "英格兰", "Scotland": "苏格兰",
    "NorthernIreland": "北爱尔兰", "RepublicOfIreland": "爱尔兰", "Wales": "威尔士",
    "BritishEmpire": "大英帝国", "Australia": "澳大利亚", "NewZealand": "新西兰",
    "Germany": "德国", "EastGermany": "东德", "WestGermany": "西德",
    "GermanEmpire": "德意志帝国", "WeimarRepublic": "魏玛共和国",
    "Czechia": "捷克", "Czechoslovakia": "捷克斯洛伐克", "Austria": "奥地利",
    "Switzerland": "瑞士", "Belgium": "比利时", "Luxembourg": "卢森堡",
    "Netherlands": "荷兰", "France": "法国", "Spain": "西班牙", "Portugal": "葡萄牙",
    "Italy": "意大利", "Norway": "挪威", "Sweden": "瑞典", "Denmark": "丹麦",
    "Greenland": "格陵兰", "Iceland": "冰岛", "Finland": "芬兰", "Estonia": "爱沙尼亚",
    "Latvia": "拉脱维亚", "Lithuania": "立陶宛", "Belarus": "白俄罗斯", "Ukraine": "乌克兰",
    "Poland": "波兰", "Slovakia": "斯洛伐克", "Hungary": "匈牙利", "Romania": "罗马尼亚",
    "Moldova": "摩尔多瓦", "Slovenia": "斯洛文尼亚", "Crotia": "克罗地亚",
    "BosniaAndHerzegovina": "波黑", "Serbia": "塞尔维亚", "Bulgaria": "保加利亚",
    "Montenegro": "黑山", "Kosovo": "科索沃", "NorthMacedonia": "北马其顿",
    "Albania": "阿尔巴尼亚", "Greece": "希腊", "Türkiye": "土耳其", "Cyprus": "塞浦路斯",
    "Syria": "叙利亚", "Lebanon": "黎巴嫩", "Jordan": "约旦", "Palestine": "巴勒斯坦",
    "StateOfIsrael": "以色列", "Iraq": "伊拉克", "Kuwait": "科威特", "Iran": "伊朗",
    "SaudiArabia": "沙特阿拉伯", "Qatar": "卡塔尔", "Bahrain": "巴林",
    "UnitedArabEmirates": "阿联酋", "Oman": "阿曼", "Yemen": "也门",
    "Pakistan": "巴基斯坦", "Afghanistan": "阿富汗", "Turkmenistan": "土库曼斯坦",
    "Uzbekistan": "乌兹别克斯坦", "Tajikistan": "塔吉克斯坦", "Kyrgyzstan": "吉尔吉斯斯坦",
    "Kazakhstan": "哈萨克斯坦", "Georgia": "格鲁吉亚", "Azerbaijan": "阿塞拜疆",
    "RussianFederation": "俄罗斯联邦", "SovietRussia": "苏联", "RussianEmpire": "俄罗斯帝国",
    "Mongolia": "蒙古", "NorthKorea": "朝鲜", "SouthKorea": "韩国", "Taiwan": "台湾",
    "Nepal": "尼泊尔", "India": "印度", "SriLanka": "斯里兰卡", "Bangladesh": "孟加拉国",
    "Bhutan": "不丹", "Myanmar": "缅甸", "Laos": "老挝", "Thailand": "泰国",
    "Vietnam": "越南", "Cambodia": "柬埔寨", "Malaysia": "马来西亚", "Singapore": "新加坡",
    "Indonesia": "印度尼西亚", "Brunei": "文莱", "Philippines": "菲律宾",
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
    "SouthAfrica": "南非", "Madagascar": "马达加斯加",
}

ACTION = {
    "PumpAction": "泵动式", "LeverAction": "杠杆式", "OpenBreach": "开膛式",
    "SingleActionRevolver": "单动转轮", "DoubleActionRevolver": "双动转轮",
    "Preloaded": "预装填", "FlintLock": "燧发", "WheelLock": "簧轮",
    "CompressedAir": "压缩空气", "Blowback": "自由枪机", "DelayedBlowback": "延迟闭锁",
    "RecoilOperated": "后坐式", "GasOperated": "导气式", "BoltAction": "栓动",
    "StraightPull": "直拉式", "RollerDelayed": "滚柱延迟", "LeverDelayed": "杠杆延迟",
    "GasDelayed": "导气延迟", "Recoil": "后坐式", "Gas": "导气式",
}

TYPE = {
    "Handgun": "手枪", "LongGun": "长枪", "Pistol": "手枪", "Shotgun": "霰弹枪",
    "AssaultRifle": "突击步枪", "BattleRifle": "战斗步枪", "SubmachineGun": "冲锋枪",
    "PistolCaliberCarbine": "手枪口径卡宾枪", "PersonalDefenseWeapon": "个人防卫武器",
    "SniperRifle": "狙击步枪", "DesignatedMarksmanRifle": "精确射手步枪",
    "MachineGun": "机枪", "MachinePistol": "冲锋手枪", "LightMachineGun": "轻机枪",
    "MediumMachineGun": "中型机枪", "HeavyMachineGun": "重机枪", "GatlingGun": "加特林机枪",
    "BreakActionRifle": "中折式步枪", "BoltActionRifle": "栓动式步枪",
    "SemiAutomaticRifle": "半自动步枪", "AutomaticShotgun": "自动霰弹枪",
    "BreakActionShotgun": "中折式霰弹枪", "DoubleBarrelShotgun": "双管霰弹枪",
    "OverUnderShotgun": "上下双管霰弹枪",
}

FEED = {"MuzzleLoad": "前装式", "BreachLoad": "后膛装填",
        "RemoveableMagazine": "可拆卸弹匣", "EnblocClip": "漏夹"}

SECURITY = {"LoSec": "低安保", "HiSec": "高安保"}

ROUND = {
    "ArmorPenetrating": "穿甲", "Expanding": "扩张", "Tracer": "曳光",
    "HighExplosive": "高爆", "LessLethal": "低致命", "Frangible": "易碎",
    "ShotShell": "霰弹", "Blank": "空包弹", "BlackPowder": "黑火药",
}

LABEL = {
    "FiringModes": "射击模式", "FiringMode": "射击模式", "FeedOptions": "供弹方式",
    "CompatibleContainers": "兼容容器", "DefaultRounds": "默认弹药",
    "OriginCountry": "来源国", "IntroductionYear": "推出年份",
    "BarrelLengthInches": "枪管长度", "InaccuracyMOA": "精度（MOA）",
    "CapacityType": "容量类型", "TagFirearmAction": "枪机动作",
    "TagFirearmType": "枪械类型", "TagFirearmFeedOption": "供弹方式",
    "TagFirearmFiringMode": "射击模式", "TagFirearmSecurityType": "安保等级",
    "TagRoundProperty": "弹药属性", "TagItemCountry": "来源国",
}


def nicify(s):
    """在 小写→大写 的边界插空格：FiringModes → Firing Modes。"""
    return re.sub(r"(?<=[a-z])(?=[A-Z])", " ", s)


def main():
    dry = "--dry" in sys.argv
    tm = TM.load(os.path.join(ROOT, "h3vr2zh", "data"))
    added, kept = [], []
    groups = [("国家", COUNTRY), ("枪机动作", ACTION), ("枪械类型", TYPE), ("供弹", FEED),
              ("安保", SECURITY), ("弹药属性", ROUND), ("字段标签", LABEL)]
    for _title, table in groups:
        for key, zh in table.items():
            for form in {key, nicify(key)}:
                if not form:
                    continue
                cur = tm.strings.get(form)
                if cur == zh:
                    continue
                if cur:
                    kept.append((form, cur, zh))
                    continue
                tm.strings[form] = zh
                added.append((form, zh))
            # 面板上一律用插空格后的写法，字段名本身也补一条
            spaced = nicify(key)
            if spaced != key and spaced not in tm.strings:
                tm.strings[spaced] = zh
                added.append((spaced, zh))
    print(f"新增 {len(added)} 条；已有译文未覆盖 {len(kept)} 条")
    for k, cur, zh in kept[:10]:
        print(f"   [keep] {k!r} 已有 {cur!r}，未改成 {zh!r}")
    for k, v in added[:12]:
        print(f"   + {k!r} → {v!r}")
    if dry:
        return
    tm.save(os.path.join(ROOT, "h3vr2zh", "data"))
    out = runtime.write_runtime_dict(tm, log=print)
    print("运行时词表:", os.path.relpath(out, ROOT))
    copied = runtime.deploy_dict(log=print)
    print("部署到:", len(copied), "个位置")


if __name__ == "__main__":
    main()
