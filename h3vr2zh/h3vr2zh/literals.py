"""实验性：IL2CPP 字符串字面量等长替换。

游戏的少量 UI 文本是编译进 `global-metadata.dat` 的 C# 字面量（运行时 `text = "Resume"`），
资源层改了也会被覆盖。这里做**等字节长度**替换：只改字节内容，长度表 / 数据区 / 段偏移全不动，
所以结构上绝对安全；唯一代价是中文必须凑够同样的字节数（UTF-8 汉字 3 字节），不够就用空格补齐。

安全性校验：
  * 必须在可打印 UTF-8 文本区里（标识符区是 NUL 分隔、属性区是二进制，都会被排除）；
  * 长度必须完全相等，否则跳过并在报告里说明；
  * 每次替换都打印前后 24 字节上下文，可逐条人工复核。
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_MAP = {
    "Resume": "继续",
    "Reticle Color": "准星颜色 ",
    "Reticle Intensity": "准星发光度  ",
    "Return To Menu": "返回菜单  ",
    "Restart Challenge": "重新挑战赛  ",
    "Reset Upgrades!": "重置升级！",
    "Reward: ": "奖励  ",
    "Rewards for level {0}:": "等级{0}的奖励： ",
    # 存档卡片（存档选择界面）——都是 il2cpp 字面量，必须等字节长度
    "Playtime: ": "时长： ",                      # 10 → 10
    "Work Orders: {0}\n": "工单：{0}    \n",     # 18 → 18
    "Level: {0}\n": "等级{0} \n",               # 12 → 12
    # 存档卡片上的资格认证计数：源码字面量是 "Certifications: {0}" + 真换行（20 字节），
    # 中文「资格认证：{0}」+ 换行只有 19 字节，末尾补一个空格凑齐（换行之后，看不见）
    "Certifications: {0}\n": "资格认证：{0}\n ",
    # RecyclR / 物品栏的弹匣后缀："PPC .32 ACP (+30 rounds)" 由 string.Format 拼出，
    # 格式串 17 字节，中文「{0}（+{1} 发）」正好也是 17 字节
    "{0} (+{1} rounds)": "{0}（+{1} 发）",
    # 死亡结算的击杀者行：代码把「香肠人类型」+ " armed with {0}" + 枪名拼起来，
    # 15 字节 → 「（使用{0}）」也是 15 字节，顺手把前面的空格吸收掉
    " armed with {0}": "（使用{0}）",
}

# 允许出现在“可替换文本区”里的控制字符
_OK_CTRL = {0x09, 0x0A, 0x0D}


def load_map(path=None):
    path = path or os.path.join(os.path.dirname(HERE), "data", "literals.json")
    data = dict(DEFAULT_MAP)
    if os.path.exists(path):
        try:
            data.update(json.load(open(path, encoding="utf-8")))
        except Exception:
            pass
    return data


def _textual_window(md, start, end, radius=64):
    """判断 [start,end) 是否位于"句子型"可打印文本区。

    排除：NUL 分隔的标识符区、二进制/属性名区（无空格、带下划线或不可打印字节）。
    """
    lo = max(0, start - radius)
    hi = min(len(md), end + radius)
    win = md[lo:hi]
    try:
        text = win.decode("utf-8")
    except UnicodeDecodeError:
        return None
    for ch in text:
        o = ord(ch)
        if o < 0x20 and o not in _OK_CTRL:
            return None
        if o == 0x7F or 0x80 <= o <= 0x9F:
            return None
    if text.count(" ") < 2:          # 属性名/标识符区几乎没有空格
        return None
    return text


def _textual_run(md, start, end, radius=48):
    """NUL 分隔的字符串表里也认：取匹配所在的“连续可打印 run”，要求里面有空格。

    只在词条本身看起来是界面标签（含 ": " / 以空格结尾 / 含 {0}）时启用，
    避免把 "Resume" 这类单词在长标识符中间误替换。
    """
    lo = max(0, start - radius)
    hi = min(len(md), end + radius)
    while lo < start and md[lo] not in (0,):
        if md[lo] < 0x20 and md[lo] not in _OK_CTRL:
            break
        lo += 1
    while hi > end and md[hi - 1] != 0:
        if md[hi - 1] < 0x20 and md[hi - 1] not in _OK_CTRL:
            break
        hi -= 1
    try:
        run = md[lo:hi].decode("utf-8")
    except UnicodeDecodeError:
        return None
    for ch in run:
        o = ord(ch)
        if (o < 0x20 and o not in _OK_CTRL) or o == 0x7F or 0x80 <= o <= 0x9F:
            return None
    return run if " " in run else None


def _is_labelish(en):
    return ": " in en or en.endswith(" ") or "{0}" in en


def patch_metadata(md: bytes, mapping=None, log=print):
    """返回 (新字节, 报告列表)。长度不变，结构零改动。

    替换按"最长优先 + 跨度不重叠"进行，所以 `Reticle Color` 不会被 `Reticle` 拆开。
    """
    mapping = mapping or load_map()
    hits = []          # (offset, en, zh)
    for en, zh in mapping.items():
        en_b = en.encode("utf-8")
        zh_b = zh.encode("utf-8")
        if len(en_b) != len(zh_b):
            hits.append((-1, en, zh))
            continue
        i = md.find(en_b)
        while i != -1:
            if _textual_window(md, i, i + len(en_b)) is not None or (
                    _is_labelish(en) and _textual_run(md, i, i + len(en_b)) is not None):
                hits.append((i, en, zh))
            i = md.find(en_b, i + 1)

    # 最长优先，跨度不重叠
    hits.sort(key=lambda h: (h[0], -len(h[1])))
    taken = []
    used_until = -1
    report = []
    for off, en, zh in hits:
        if off < 0:
            report.append({"en": en, "zh": zh, "status": "skip",
                           "reason": f"字节长度不同（{len(en.encode())} vs {len(zh.encode())}）"})
            continue
        if off < used_until:
            report.append({"en": en, "zh": zh, "status": "skip", "offset": off,
                           "reason": "被更长的词条覆盖，跳过"})
            continue
        used_until = off + len(en)
        taken.append((off, en, zh))
        report.append({"en": en, "zh": zh, "status": "patched", "offset": off})

    buf = bytearray(md)
    for off, en, zh in taken:
        before = md[max(0, off - 24):off].decode("utf-8", "ignore")
        after = md[off + len(en):off + len(en) + 24].decode("utf-8", "ignore")
        buf[off:off + len(en)] = zh.encode("utf-8")
        for r in report:
            if r["status"] == "patched" and r.get("offset") == off:
                r["context"] = f"…{before}[{en}]{after}…"
    assert len(buf) == len(md), "等长替换不应改变文件长度"
    return bytes(buf), report


def summarize(report, log=print):
    patched = [r for r in report if r["status"] == "patched"]
    skipped = [r for r in report if r["status"] == "skip"]
    log(f"  IL2CPP 字面量：替换 {len(patched)} 处，跳过 {len(skipped)} 处")
    for r in patched:
        log(f"    {r['en']!r} -> {r['zh']!r}   {r.get('context', '')[:72]}")
    for r in skipped[:10]:
        log(f"    [skip] {r['en']!r}: {r.get('reason', '')}")
    return len(patched)
