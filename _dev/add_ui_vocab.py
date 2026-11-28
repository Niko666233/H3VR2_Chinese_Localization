import io
import json
import sys

sys.path.insert(0, "h3vr2zh")
from h3vr2zh.tm import TM

WORDS = {
    # 结算界面
    "Campaign": "战役",
    "Destination": "目的地",
    "Wieners Whacked": "香肠人击倒",
    "Bystanders Retubed": "路人复位",
    "Damage Dealt": "造成伤害",
    "Damage Taken": "承受伤害",
    "Mustard Imbibed": "饮用芥末酱",
    "Extracted Loot": "撤离战利品",
    "Extracted Loot Value": "撤离战利品价值",
    "Silent Operator": "静默行动",
    "Time": "时间",
    # 轻重 / 数值后缀
    "Heavy": "重", "Light": "轻", "Medium": "中",
    # 枪械参数面板
    "Action": "动作", "Origin": "来源", "Overall Length": "全长", "Precision": "精度",
    "Projectile Mass": "弹丸质量", "Projectile Type": "弹丸类型", "Propellant Mass": "发射药质量",
    "Round Type": "弹种", "Firing Mode": "射击模式", "Mounts": "导轨",
    "Compatible Containers": "兼容容器", "Semi Auto": "半自动", "Short Recoil": "短后坐",
    "X-Ray": "X 光", "Item Full!": "物品已满！", "Velocity": "速度",
    # 设施 / 界面杂项
    "Security": "安保", "Introduction": "简介", "Hi-Sec": "高安保",
    "facility": "设施", "robots": "机器人", "sandbox": "沙盒",
    # 事件（存档摘要 / 腕部菜单）
    "Drop": "丢弃", "Throw": "投掷", "Load": "装填", "Unload": "卸弹", "Recycle": "回收",
    "SearchBackpack": "翻找背包", "SosigEnterCombat": "香肠人进入战斗",
    "TakeDamage": "受伤", "Touch": "触碰",
    "FacilityItemExtracted": "设施物品已撤离",
    "FacilityItemExtractedViaTube": "设施物品经管道撤离",
}

RULES = [
    # 结算/物品行：<b>ITEM [0]</b>: 名字
    {"re": "^<b>ITEM \\[([0-9]+)\\]</b>: (.+)$", "zh": "<b>物品 [$1]</b>: {t:$2}"},
    # 只包颜色的单词：<color=#FFFFFF40>Campaign</color>
    {"re": "^<color=(#[0-9A-Fa-f]+)>([A-Za-z0-9' .]+)</color>$", "zh": "<color=$1>{t:$2}</color>"},
    # 结算行（管道分隔的其中一段）：7 <color=#FFFFFF40>Wieners Whacked</color>
    {"re": "^([0-9]+) <color=(#[0-9A-Fa-f]+)>([^<]+)</color>$",
     "zh": "$1 <color=$2>{t:$3}</color>"},
    # 重量：36.1kg | Heavy
    {"re": "^([0-9]+(?:\\.[0-9]+)? ?kg) \\| ([A-Za-z ]+)$", "zh": "$1 | {t:$2}"},
    # 目的地
    {"re": "^Destination: ([A-Za-z ]+)$", "zh": "目的地：{t:$1}"},
    # 本局小结：1 - Upper Reach: 7,362
    {"re": "^([0-9]+) - ([A-Za-z ]+): ([0-9,]+)$", "zh": "$1 - {t:$2}: $3"},
    # 时间 / 速度
    {"re": "^Time: (.+)$", "zh": "时间：$1"},
    {"re": "^Velocity \\((.+)\\)$", "zh": "速度（$1）"},
    # 弹药/物品名 + 数量：.22 Short 29gr LRN x8
    {"re": "^(.+) x([0-9]+)$", "zh": "{t:$1} x$2"},
]

tm = TM.load("h3vr2zh/data")
added = 0
for k, v in WORDS.items():
    if not tm.strings.get(k):
        tm.strings[k] = v
        added += 1
tm.save("h3vr2zh/data")

pf = "h3vr2zh/data/patterns.json"
doc = json.load(open(pf, encoding="utf-8"))
have = {p["re"] for p in doc["patterns"]}
new_rules = [r for r in RULES if r["re"] not in have]
# 物品名规则要放在“Slot/分类”等前面吗？不用：这些规则都以行首定位，互不冲突；
# 但 "xN" 规则必须靠后，避免把 "Damage Dealt x2" 之类误拆
doc["patterns"].extend(new_rules)
json.dump(doc, open(pf, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(f"新增词条 {added} 条，新增规则 {len(new_rules)} 条，总词条 {len(tm.strings)}，总规则 {len(doc['patterns'])}")