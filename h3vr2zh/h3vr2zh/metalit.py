"""从 global-metadata.dat 里挖「枚举名表」—— 物品信息面板这类被 ToString() 出来的值就在这里。

il2cpp 把 C# 字面量与枚举名按顺序塞进 metadata 的字符串表（NUL 分隔）。
连续一串「首字母大写的单词」通常就是某个枚举的全部取值，例如：
    OriginCountry · UnitedStatesOfAmerica · Canada · ... · Czechoslovakia · ...
前面的字段名（OriginCountry / IntroductionYear / Era）告诉我们它是什么。

用法：
    python -m h3vr2zh.metalit            # 打印全部块，并存 work/meta_enum_blocks.json
    python -m h3vr2zh.metalit --list     # 只列出块的表头与数量
"""
import json
import os
import re
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
PKG_ROOT = os.path.dirname(HERE)
ROOT = os.path.dirname(PKG_ROOT)

WORD_RE = re.compile(r"^[A-Z][A-Za-z0-9]*(?:[A-Z][a-z]+)*$")
SKIP_SUFFIX = ("Exception", "Attribute", "Method", "Property", "Field", "Type", "Handler")


def read_metadata(apk=None):
    if apk is None:
        from . import game
        apk = game.locate(None)["apk"]
    with zipfile.ZipFile(apk) as z:
        return z.read("assets/bin/Data/Managed/Metadata/global-metadata.dat")


def literals(md):
    """按 NUL 切出可打印字符串（保持原始顺序）。"""
    out = []
    for part in md.split(b"\x00"):
        if not (3 <= len(part) <= 90):
            continue
        try:
            s = part.decode("utf-8")
        except UnicodeDecodeError:
            continue
        if any(ch < " " or ch == "\x7f" for ch in s):
            continue
        out.append(s)
    return out


def enum_blocks(strings, min_run=8, max_run=400):
    """找连续的「单词型」串，长度 ≥ min_run 的当成一个枚举块。"""
    blocks = []
    run = []
    start = 0
    for i, s in enumerate(strings):
        is_word = bool(WORD_RE.match(s)) and not s.endswith(SKIP_SUFFIX) and 2 <= len(s) <= 40
        if is_word:
            if not run:
                start = i
            run.append(s)
            continue
        if len(run) >= min_run:
            blocks.append({"start": start, "hint": strings[max(0, start - 3):start], "names": run[:max_run]})
        run = []
    if len(run) >= min_run:
        blocks.append({"start": start, "hint": strings[max(0, start - 3):start], "names": run[:max_run]})
    return blocks


def main():
    md = read_metadata()
    strings = literals(md)
    blocks = enum_blocks(strings)
    out = os.path.join(PKG_ROOT, "work", "meta_enum_blocks.json")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    json.dump(blocks, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"字面量 {len(strings):,} 条 → 枚举块 {len(blocks)} 个 → {os.path.relpath(out, ROOT)}")
    for b in blocks:
        head = " / ".join(b["hint"][-2:])
        print(f"  [{len(b['names']):3d}] 前导 {head!r}: {', '.join(b['names'][:8])}…")
    return 0


if __name__ == "__main__":
    sys.exit(main())
