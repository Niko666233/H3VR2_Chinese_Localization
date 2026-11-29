"""翻译记忆库（Translation Memory）。

设计要点：
  * 以「英文原文」为主键，游戏更新后即使 path_id / index 全变，译文依然能命中；
  * I2 词条额外以 term 键（如 WienRpedia/Pages/kittab）记录，跨版本稳定；
  * 支持逐条覆盖（override），用于同名不同义的文本；
  * 支持导出/导入 CSV（UTF-8 BOM，Excel/WPS 直接改），方便人工校对。
"""
import os
import csv
import json
import re
import collections

TM_FILE = "tm.json"


class TM:
    def __init__(self, strings=None, i2=None, overrides=None, glossary=None):
        self.strings = strings or {}
        self.i2 = i2 or {}
        self.overrides = overrides or {}
        self.glossary = glossary or {}

    # ------------------------------------------------------------ 读写
    @classmethod
    def load(cls, path):
        if os.path.isdir(path):
            path = os.path.join(path, TM_FILE)
        if not os.path.exists(path):
            return cls()
        with open(path, "r", encoding="utf-8") as f:
            d = json.load(f)
        return cls(d.get("strings", {}), d.get("i2", {}), d.get("overrides", {}),
                   d.get("glossary", {}))

    def save(self, path):
        if os.path.isdir(path):
            path = os.path.join(path, TM_FILE)
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            # 不排序：保留"先输入的在前"的顺序，校对窗口可以按添加顺序查看
            json.dump({"version": 2, "strings": self.strings, "i2": self.i2,
                       "overrides": self.overrides, "glossary": self.glossary},
                      f, ensure_ascii=False, indent=0)

    # ------------------------------------------------------------ 查询
    def lookup(self, layer, rec):
        if layer == "i2":
            hit = self.i2.get(rec["term"])
            return hit or {}
        key = f"{layer}|{rec.get('archive') or rec.get('bundle')}|{rec.get('path_id')}"
        if key in self.overrides:
            return self.overrides[key]
        en = (rec.get("en") or "").strip()
        return self.strings.get(en, "")

    def coverage(self, extracted):
        """返回 {layer: (total, done, missing_unique_list)}。"""
        out = {}
        for layer in ("i2", "uabp", "uabr"):
            total = done = 0
            missing = []
            for rec in extracted[layer]:
                if layer == "i2":
                    got = self.lookup("i2", rec)
                    fields = [("en", "en"), ("title_en", "title"), ("desc_en", "desc")]
                    for src, dst in fields:
                        if not (rec.get(src) or "").strip():
                            continue
                        total += 1
                        if got.get(dst):
                            done += 1
                        else:
                            missing.append(rec[src])
                else:
                    if not (rec.get("en") or "").strip():
                        continue
                    total += 1
                    if self.lookup(layer, rec):
                        done += 1
                    else:
                        missing.append(rec["en"])
            out[layer] = (total, done, sorted(set(missing)))
        return out

    # ------------------------------------------------------------ 导入旧词库
    @classmethod
    def from_legacy(cls, zh_dir):
        tm = cls()
        i2p = os.path.join(zh_dir, "i2_languages_core.json")
        if os.path.exists(i2p):
            for r in json.load(open(i2p, encoding="utf-8")):
                if r.get("zh_en") or r.get("zh_title") or r.get("zh_desc"):
                    tm.i2[r["term"]] = {"en": r.get("zh_en", ""), "title": r.get("zh_title", ""),
                                        "desc": r.get("zh_desc", "")}
        votes = collections.defaultdict(collections.Counter)
        per_obj = {}
        for name, layer in (("uabp_content_strings.json", "uabp"), ("uabr_ui_strings.json", "uabr")):
            p = os.path.join(zh_dir, name)
            if not os.path.exists(p):
                continue
            for r in json.load(open(p, encoding="utf-8")):
                if not r.get("zh"):
                    continue
                en = (r.get("en") or "").strip()
                if not en:
                    continue
                votes[en][r["zh"]] += 1
                grp = r.get("archive") or r.get("bundle")
                per_obj[f"{layer}|{grp}|{r['path_id']}"] = (en, r["zh"])
        for en, cnt in votes.items():
            best, n = cnt.most_common(1)[0]
            tm.strings[en] = best   # 同句多译：取多数派，少数派落到逐条覆盖里
        for key, (en, zh) in per_obj.items():
            if tm.strings.get(en) != zh:
                tm.overrides[key] = zh
        return tm

    # ------------------------------------------------------------ 术语替换
    def apply_rules(self, rules, log=print):
        """rules: [(正则, 替换)] 作用于所有中文译文（含按译名规范化的专有名词）。"""
        hits = collections.Counter()

        def fix(s):
            if not s:
                return s
            orig = s
            for pat, rep in rules:
                s = pat.sub(rep, s)
            if s != orig:
                hits[(orig[:24], s[:24])] += 1
            return s

        for en, zh in list(self.strings.items()):
            self.strings[en] = fix(zh)
        for t, d in self.i2.items():
            for k in ("en", "title", "desc"):
                if k in d:
                    d[k] = fix(d[k])
        for key, zh in list(self.overrides.items()):
            self.overrides[key] = fix(zh)
        if log:
            log(f"  术语规则命中 {sum(hits.values())} 处")
        return hits

    # ------------------------------------------------------------ CSV 交换
    def export_csv(self, extracted, path, only_missing=False):
        """导出待译/校对表：layer, 定位, 英文, 现有译文。"""
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        rows = []
        for rec in extracted["i2"]:
            got = self.lookup("i2", rec) or {}
            for src, dst in (("en", "en"), ("title_en", "title"), ("desc_en", "desc")):
                if not (rec.get(src) or "").strip():
                    continue
                zh = got.get(dst, "")
                if only_missing and zh:
                    continue
                rows.append({"layer": "i2", "locator": rec["term"] + ("#" + dst if dst != "en" else ""),
                             "context": rec.get("category", ""), "en": rec[src], "zh": zh})
        for layer in ("uabp", "uabr"):
            for rec in extracted[layer]:
                zh = self.lookup(layer, rec)
                if only_missing and zh:
                    continue
                loc = f"{rec.get('archive') or rec.get('bundle')}|{rec['path_id']}|{rec.get('field', '')}"
                rows.append({"layer": layer, "locator": loc, "context": rec["class"], "en": rec["en"], "zh": zh})
        with open(path, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=["layer", "locator", "context", "en", "zh"])
            w.writeheader()
            w.writerows(rows)
        return len(rows)

    def import_csv(self, path, log=print):
        changed = 0
        with open(path, "r", encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                zh = (r.get("zh") or "").strip()
                en = (r.get("en") or "").strip()
                if not zh or not en:
                    continue
                layer = r.get("layer", "")
                if layer == "i2":
                    loc = r.get("locator", "")
                    term, _, field = loc.partition("#")
                    field = field or "en"
                    cur = self.i2.setdefault(term, {})
                    if cur.get(field) != zh:
                        cur[field] = zh
                        changed += 1
                elif zh != self.strings.get(en):
                    self.strings[en] = zh
                    changed += 1
        log(f"  从 CSV 合并 {changed} 条译文")
        return changed
