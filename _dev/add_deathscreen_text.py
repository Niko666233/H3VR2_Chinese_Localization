"""补结算界面残留：<b>标签包裹的得分项、Destination 带数字、Bunker N - 房间名。"""
import io
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TM_P = os.path.join(ROOT, "h3vr2zh", "data", "tm.json")
PT_P = os.path.join(ROOT, "h3vr2zh", "data", "patterns.json")

ADD_STRINGS = {
    "Explorer": "探索者",
    "Explorer Bonus": "探索奖励",
    "WeatherBonus": "天气奖励",
    "Campaign Score": "战役得分",
    "Traveling": "转运中",
    "Destination: ": "目的地：",
    "Offices": "办公区",
}

# 规则：替换 + 新增
REPLACE = {
    # 19: Destination 只认纯字母，遇到 "Bunker 2" 就不中
    "^Destination: ([A-Za-z ]+)$": ("^Destination: (.+)$", "目的地：{T:$1}"),
    # 40: 破折号只认 ASCII 且前缀不翻
    r"^(.*\S)\s+-\s+([A-Za-z][A-Za-z0-9 '&/.()]*)$":
        (r"^(.+?)\s+[-\u2013\u2014]\s+([A-Za-z][A-Za-z0-9 '&/.()]*)$", "{T:$1} - {T:$2}"),
}

NEW_RULES = [
    {"re": r"^<b>(.+?)</b>$", "zh": "<b>{T:$1}</b>"},
    {"re": r"^<b>(.+?)</b>\s*:\s*(.+)$", "zh": "<b>{T:$1}</b>：{T:$2}"},
    {"re": r"^Bunker ([0-9]+)$", "zh": "地堡 $1"},
    {"re": r"^Habs ([0-9]+)$", "zh": "居住区 $1"},
    {"re": r"^(Bunker|Habs) ([0-9]+) - (.+)$", "zh": "{T:$1} $2 - {T:$3}"},
]


def main():
    tm = json.load(open(TM_P, encoding="utf-8"))
    strings = tm["strings"]
    added = []
    for k, v in ADD_STRINGS.items():
        if strings.get(k) != v:
            if k not in strings:
                added.append((k, v))
            strings[k] = v
    json.dump(tm, open(TM_P, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    pats = json.load(open(PT_P, encoding="utf-8"))
    lst = pats["patterns"]
    for old_re, (new_re, new_zh) in REPLACE.items():
        for p in lst:
            if p["re"] == old_re:
                p["re"], p["zh"] = new_re, new_zh
                print("替换规则:", old_re, "->", new_re)
                break
        else:
            print("!! 没找到规则:", old_re)
    have = {p["re"] for p in lst}
    for p in NEW_RULES:
        if p["re"] not in have:
            lst.append(p)
            print("新增规则:", p["re"], "->", p["zh"])
    json.dump(pats, open(PT_P, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("词表新增:", added)
    print("词条", len(strings), "规则", len(lst))


if __name__ == "__main__":
    main()
