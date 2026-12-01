"""补：带冒号的「地堡 N - 房间:」、Bridge、Work Order(s)/Playtime 词条、(+N rounds) 变体。"""
import io
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TM_P = os.path.join(ROOT, "h3vr2zh", "data", "tm.json")
PT_P = os.path.join(ROOT, "h3vr2zh", "data", "patterns.json")

ADD = {
    "Work Order": "工单",
    "Work Orders": "工单",
    "Work Orders:": "工单：",
    "Playtime": "时长",
    "Play Time": "时长",
    "Playtime:": "时长：",
    "Bridge": "桥",
    "Bridge 1": "桥 1",
    "Bridge 2": "桥 2",
    "Bridge 3": "桥 3",
    "Bridge 4": "桥 4",
    "Bridge 5": "桥 5",
    "Bridge 6": "桥 6",
}


def main():
    tm = json.load(open(TM_P, encoding="utf-8"))
    strings = tm["strings"]
    added = [(k, v) for k, v in ADD.items() if k not in strings]
    for k, v in ADD.items():
        strings.setdefault(k, v)
    json.dump(tm, open(TM_P, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    pats = json.load(open(PT_P, encoding="utf-8"))
    lst = pats["patterns"]

    # 40 号规则：允许结尾冒号（"地堡 2 - Offices:"），前缀本来就是中文也照样处理
    for p in lst:
        if p["re"] == r"^(.+?)\s+[-\u2013\u2014]\s+([A-Za-z][A-Za-z0-9 '&/.()]*)$":
            p["re"] = r"^(.+?)\s+[-\u2013\u2014]\s+([A-Za-z][A-Za-z0-9 '&/.()]*?)(:?)$"
            p["zh"] = "{T:$1} - {T:$2}$3"
            print("改规则 40 →", p["re"])
            break

    extra = [
        {"re": r"^(.+?)\s*\(\+([0-9]+) rounds?\)$", "zh": "{T:$1}（+$2 发）"},
        {"re": r"^(<color=[^>]+>)(.+?)(</color>)\s*\(\+([0-9]+) rounds?\)$", "zh": "$1{T:$2}$3（+$4 发）"},
        {"re": r"^Work Orders: (.+)$", "zh": "工单：{T:$1}"},
        {"re": r"^Playtime: (.+)$", "zh": "时长：$1"},
    ]
    have = {p["re"] for p in lst}
    for p in extra:
        if p["re"] not in have:
            lst.append(p)
            print("新增规则:", p["re"], "->", p["zh"])
    json.dump(pats, open(PT_P, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("词表新增:", added)
    print("词条", len(strings), "规则", len(lst))


if __name__ == "__main__":
    main()
