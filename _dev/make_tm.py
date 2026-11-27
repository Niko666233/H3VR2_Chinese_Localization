import os, re, json, sys, collections
ROOT = r"C:\Users\niko6\Desktop\Work\H3VR2_Chinese_Localization"
sys.path.insert(0, os.path.join(ROOT, "h3vr2zh"))
from h3vr2zh.tm import TM

LEGACY = os.path.join(ROOT, "Workflow", "localization", "zh-CN")
tm = TM.from_legacy(LEGACY)
print("旧词库导入：strings", len(tm.strings), "i2", len(tm.i2), "overrides", len(tm.overrides))

RULES = [
    (re.compile(r"烤肠枪"), "香肠枪"),
    (re.compile(r"烤肠榴弹"), "香肠榴弹"),
    (re.compile(r"烤肠兵"), "香肠人"),
    (re.compile(r"烤肠"), "香肠"),
    (re.compile(r"德林杰"), "德林格"),
    (re.compile(r"折管式"), "中折式"),
]
before = dict(tm.strings)
hits = tm.apply_rules(RULES)
print(f"规则命中 {sum(hits.values())} 处")

# 逐条展示改动，便于人工复核
changed = 0
for en, zh in tm.strings.items():
    if before.get(en, zh) != zh:
        changed += 1
print("受影响的英文字符串：", changed)
print("--- 其中英文以 Sosig 开头的条目（人工复核用）：")
for en, zh in sorted(tm.strings.items()):
    if re.match(r"^Sosig", en, re.I):
        print(f"   {en!r} -> {zh}")

tm.save(os.path.join(ROOT, "h3vr2zh", "data", "tm.json"))
print("已写出 data/tm.json")

ext = json.load(open(os.path.join(ROOT, "work", "extracted.json"), encoding="utf-8"))
cov = tm.coverage(ext)
for layer, (total, done, missing) in cov.items():
    print(f"{layer:5s}: {done}/{total} = {done*100.0/max(total,1):5.1f}%  缺 {len(missing)} 条唯一文本")
n = tm.export_csv(ext, os.path.join(ROOT, "work", "待翻译.csv"), only_missing=True)
print("待翻译 CSV 行数:", n)
