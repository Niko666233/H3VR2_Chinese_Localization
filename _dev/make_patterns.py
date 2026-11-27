import json
import os
import sys

sys.path.insert(0, "h3vr2zh")
from h3vr2zh.tm import TM

WORDS = {
    # 分类（WienRpedia 左侧栏）
    "firearms": "枪械", "mechanics": "机制", "ammunition": "弹药", "entities": "实体",
    "equipment": "装备", "vendo": "VendOS", "gamemodes": "游戏模式", "wristmenu": "腕部菜单",
    "ballistics": "弹道", "certifications": "资格认证", "firearmactions": "枪机动作",
    "weaponry": "武器",
    # 货币 / 数值标签
    "MONEY": "资金", "XP": "经验值", "MEAT": "肉料", "METAL": "金属", "MUSTARD": "芥末酱",
    # 存档摘要事件
    "Equip": "装备", "Unequip": "卸下", "Store": "存放", "Attach": "装配", "Detach": "拆下",
    "Visit": "访问", "Fire": "射击", "Buy": "购买", "Sell": "出售", "Craft": "制作",
    "Extract": "撤离", "Die": "死亡", "Kill": "击杀", "SnapTurn": "转身", "Grab": "抓取",
    "LookAt": "注视", "Explode": "爆炸", "Hit": "受击", "Move": "移动", "Reload": "装填",
    # ChipR / 诊断面板
    "WORLD_LOGIC_INTEGRITY": "世界逻辑完整性", "VALIDATION_DRIVE": "校验驱动器",
    "SIMULATION_TOLERANCE": "模拟容差", "NARRATIVE_COHESION": "叙事连贯性",
    "MORAL_COMPASS": "道德罗盘", "MEAT_PRIDE_TRANSMISSION": "肉之自豪传输",
    "EYE_CONTACT_STAMINA": "眼神接触耐力", "GHOST_IN_MACHINE": "机器幽灵",
    "HIGH_FIVE_EAGERNESS": "击掌渴望", "DREAM_CONTENT_FILTER": "梦境内容过滤",
    "ENTITY_SELF_ID": "实体自身标识", "STATUS": "状态",
    "THEMATIC_DRIFT": "主题漂移", "SOCIAL_CALIBRATION": "社交校准", "PSYCHE_EMULATION": "心灵模拟",
    "INTACT": "完好", "FRAYED": "磨损", "NON_EUCLIDEAN": "非欧几里得",
    "OPERATIONAL": "运行中", "FRAGMENTED": "碎片化", "WRITE_ERROR": "写入错误",
    "COMPLIANT": "顺从", "QUESTIONING": "存疑", "REJECTED": "拒绝",
    "ENGROSSED": "沉浸", "DISINTERESTED": "漠然", "CONFUSED": "混乱",
    "TRUE_NORTH": "正北", "CHAOTIC_NEUTRAL": "混沌中立", "HERE_BE_DRAGONS": "此处有龙",
    "FULL_DUPLEX": "全双工", "HALF_DUPLEX": "半双工", "BROADCAST_ONLY": "仅广播",
    "STABLE": "稳定", "STRAINED": "紧绷", "SUFFERING": "煎熬",
    "PERMISSION_DENIED": "权限拒绝", "GUEST_ACCESS": "访客访问", "ROOT_ACCESS": "根权限",
    "OPTIMAL": "极佳", "AGGRESSIVE": "过激", "ELECTRIC_SHEEP": "电子羊",
    "PINK_NOISE": "粉红噪声", "WET_SCREAMS": "湿润尖叫", "ATTACHED": "已连接", "EMPTY": "空",
}

# 顺序很重要：越具体的放前面
PATTERNS = [
    # ChipR：<b>标签</b>: <color=#RRGGBB>值</color>
    {"re": "^<b>([^<]+)</b>: <color=(#[0-9A-Fa-f]+)>([^<]*)</color>$",
     "zh": "<b>{t:$1}</b>: <color=$2>{t:$3}</color>"},
    # 回收站
    {"re": "^Recycle \\[([0-9]+)\\] Items$", "zh": "回收 [$1] 件物品"},
    {"re": "^([0-9]+) Meat cannot be extracted\\.$", "zh": "$1 个肉料无法提取。"},
    {"re": "^([0-9]+) Mustard cannot be extracted\\.$", "zh": "$1 个芥末酱无法提取。"},
    {"re": "^([0-9]+) Metal cannot be extracted\\.$", "zh": "$1 个金属无法提取。"},
    # CHIP 接口
    {"re": "^CHIP Port \\[([0-9]+)\\]$", "zh": "CHIP 接口 [$1]"},
    # 奖励行：数字在前 / 标签在前（都允许尾随分号）
    {"re": "^([0-9][0-9,.:%]*) ([A-Za-z]+);?$", "zh": "$1 {t:$2}"},
    {"re": "^([A-Za-z]+);? ([0-9][0-9,.:%]*)$", "zh": "{t:$1} $2"},
    # "Certifications: 18"
    {"re": "^([A-Za-z][A-Za-z ]*): ([0-9][0-9,.]*%?)$", "zh": "{t:$1}：$2"},
    # 存档槽 / 等级 / 事件
    {"re": "^Slot ([0-9]+)$", "zh": "存档槽 $1"},
    {"re": "^lvl ([0-9]+)$", "zh": "等级 $1"},
    {"re": "^Event: ([A-Za-z]+)$", "zh": "事件：{t:$1}"},
    # WienRpedia：分类计数 / 只有图标标签
    {"re": "^([a-z]+) \\(([0-9]+)/([0-9]+)\\)( ?<font=.*)$", "zh": "{t:$1} ($2/$3)$4"},
    {"re": "^([a-z]+) \\(([0-9]+)/([0-9]+)\\)$", "zh": "{t:$1} ($2/$3)"},
    {"re": "^([a-z]+)( <font=.*)$", "zh": "{t:$1}$2"},
]

tm = TM.load("h3vr2zh/data")
added = 0
for k, v in WORDS.items():
    if not tm.strings.get(k):
        tm.strings[k] = v
        added += 1
tm.save("h3vr2zh/data")

with open("h3vr2zh/data/patterns.json", "w", encoding="utf-8") as f:
    json.dump({"patterns": PATTERNS}, f, ensure_ascii=False, indent=1)

print(f"新增词条 {added}，规则 {len(PATTERNS)} 条，词表总数 {len(tm.strings)}")