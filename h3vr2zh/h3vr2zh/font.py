"""中文字体子集构建 + 系统字体枚举（选系统字体时需要 fontTools，会自动安装）。"""
import io
import os
import json
import struct
import subprocess
import sys

FALLBACK_FONTS = [
    r"C:\Windows\Fonts\NotoSansSC-VF.ttf",
    r"C:\Windows\Fonts\msyh.ttc",
    r"C:\Windows\Fonts\simhei.ttf",
    r"C:\Windows\Fonts\Deng.ttf",
]


# ------------------------------------------------------------------ 系统字体枚举（纯标准库）

def _tables(data, base):
    if data[base:base + 4] == b"ttcf":
        return None
    if len(data) < base + 12:
        return None
    try:
        n = struct.unpack_from(">H", data, base + 4)[0]
    except struct.error:
        return None
    # 有的「字体」其实是别的程序留下的占位文件（实测有 4096 字节的假 .ttf），
    # 表目录数量会是个离谱的值 —— 先做范围检查，别让 struct.error 冒到界面上。
    if not (0 < n <= 512) or len(data) < base + 12 + n * 16:
        return None
    out = {}
    for i in range(n):
        p = base + 12 + i * 16
        tag = data[p:p + 4]
        try:
            off, ln = struct.unpack_from(">II", data, p + 8)
        except struct.error:
            return None
        if off < 0 or ln < 0 or off + ln > len(data):
            continue            # 单个表越界就跳过这张表，不整份放弃
        out[tag] = (off, ln)
    return out


def _family_name(data, tables):
    if b"name" not in tables:
        return None
    off, _ln = tables[b"name"]
    if off + 6 > len(data):
        return None
    try:
        fmt, count, str_off = struct.unpack_from(">HHH", data, off)
    except struct.error:
        return None
    best = None
    for i in range(min(count, 4096)):
        p = off + 6 + i * 12
        if p + 12 > len(data):
            break
        plat, enc, lang, nid, ln, so = struct.unpack_from(">HHHHHH", data, p)
        if nid not in (1, 16):
            continue
        raw = data[off + str_off + so: off + str_off + so + ln]
        try:
            if plat == 3:
                s = raw.decode("utf-16-be", "ignore")
            elif plat == 1:
                s = raw.decode("mac_roman", "ignore")
            else:
                continue
        except Exception:
            continue
        if not s.strip():
            continue
        if nid == 1:
            return s.strip()
        best = best or s.strip()
    return best


def _has_cjk(data, tables, cp=0x4E2D):
    if b"cmap" not in tables:
        return False
    off, _ln = tables[b"cmap"]
    if off + 4 > len(data):
        return False
    try:
        n = struct.unpack_from(">H", data, off + 2)[0]
    except Exception:
        return False
    for i in range(min(n, 1024)):
        p = off + 4 + i * 8
        if p + 8 > len(data):
            break
        try:
            plat, enc, sub = struct.unpack_from(">HHI", data, p)
            if plat != 3 or enc not in (1, 10) or off + sub + 2 > len(data):
                continue
            fmt = struct.unpack_from(">H", data, off + sub)[0]
            if fmt == 4:
                segx2 = struct.unpack_from(">H", data, off + sub + 6)[0]
                ends = off + sub + 14
                starts = ends + segx2 + 2
                if starts + segx2 > len(data):
                    continue
                for k in range(segx2 // 2):
                    end = struct.unpack_from(">H", data, ends + k * 2)[0]
                    start = struct.unpack_from(">H", data, starts + k * 2)[0]
                    if start <= cp <= end:
                        return True
            elif fmt == 12:
                ngroups = struct.unpack_from(">I", data, off + sub + 12)[0]
                gp = off + sub + 16
                for k in range(min(ngroups, 20000)):
                    if gp + k * 12 + 12 > len(data):
                        break
                    s0, e0, _g = struct.unpack_from(">III", data, gp + k * 12)
                    if s0 <= cp <= e0:
                        return True
        except Exception:
            continue
    return False


def list_system_fonts(only_cjk=True, dirs=None):
    """返回 [(显示名, 路径, 集合索引)]，按家族名去重。

    dirs 可注入（测试用）；默认扫 %WINDIR%\\Fonts 与当前用户字体目录。
    """
    if dirs is None:
        dirs = [os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts"),
                os.path.join(os.environ.get("LOCALAPPDATA", ""), "Microsoft", "Windows", "Fonts")]
    seen = {}
    for d in dirs:
        if not d or not os.path.isdir(d):
            continue
        try:
            names = sorted(os.listdir(d))
        except OSError:
            continue
        for fn in names:
            if not fn.lower().endswith((".ttf", ".ttc", ".otf")):
                continue
            path = os.path.join(d, fn)
            try:
                _scan_one(path, only_cjk, seen)
            except Exception:
                # 任何一份字体解析失败都不该拖垮整张列表（玩家机器上有各种假 .ttf）
                continue
    return sorted(seen.values(), key=lambda r: r[0].lower())


def _scan_one(path, only_cjk, seen):
    data = open(path, "rb").read()
    bases = [0]
    if data[:4] == b"ttcf":
        if len(data) < 12:
            return
        cnt = struct.unpack_from(">I", data, 8)[0]
        if not (0 < cnt <= 64) or 12 + cnt * 4 > len(data):
            return
        bases = list(struct.unpack_from(f">{cnt}I", data, 12))
    for idx, base in enumerate(bases[:16]):
        if base >= len(data):
            continue
        tables = _tables(data, base)
        if not tables or b"name" not in tables:
            continue
        if only_cjk and not _has_cjk(data, tables):
            continue
        fam = _family_name(data, tables)
        if not fam:
            continue
        label = fam if len(bases) == 1 else f"{fam}（{os.path.basename(path)} #{idx}）"
        key = label.lower()
        if key in seen:          # 同一家族多种字重只留一个
            continue
        seen[key] = (label, path, idx)
        break


# ------------------------------------------------------------------ 子集构建

def pick_source_font(preferred=None):
    for p in ([preferred] if preferred else []) + FALLBACK_FONTS:
        if p and os.path.exists(p):
            return p
    raise FileNotFoundError("没有找到可用的中文字体源文件（Noto Sans SC / 微软雅黑 / 黑体）")


def ensure_fonttools(log=print):
    try:
        import fontTools  # noqa: F401
        return True
    except ImportError:
        pass
    log("  需要 fontTools 才能从系统字体生成子集，正在安装（只需一次）...")
    for args in ([sys.executable, "-m", "pip", "install", "--quiet", "fonttools"],
                 [sys.executable, "-m", "pip", "install", "--quiet",
                  "-i", "https://pypi.tuna.tsinghua.edu.cn/simple", "fonttools"]):
        try:
            r = subprocess.run(args, capture_output=True, text=True, timeout=600)
            if r.returncode == 0:
                log("  ✓ fontTools 安装完成")
                return True
        except Exception:
            continue
    log("  ✗ fontTools 安装失败：可以手动执行 pip install fonttools，或继续使用内置字体")
    return False


def build_ttf(extra_chars, out_path, weight=500, source_font=None, cache_dir=None,
              point_size=64, padding=6, font_index=0, log=print):
    if not ensure_fonttools(log=log):
        raise RuntimeError("缺少 fontTools")
    from fontTools.ttLib import TTFont
    from fontTools.varLib.instancer import instantiateVariableFont
    from fontTools.subset import Subsetter, Options

    src = pick_source_font(source_font)
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    cache_dir = cache_dir or os.path.dirname(os.path.abspath(out_path))
    os.makedirs(cache_dir, exist_ok=True)
    tag = f"{os.path.splitext(os.path.basename(src))[0]}-{font_index}-inst-{weight}"
    inst_cache = os.path.join(cache_dir, tag + ".ttf")

    if os.path.exists(inst_cache):
        static = TTFont(inst_cache)
    else:
        tt = TTFont(src, fontNumber=font_index)
        try:
            static = instantiateVariableFont(tt, {"wght": weight}, inplace=False)
        except Exception:
            static = tt
        static.save(inst_cache)

    unicodes = set()
    for lo, hi in [(0x0020, 0x007E), (0x00A0, 0x024F), (0x0370, 0x03FF), (0x2000, 0x206F),
                   (0x20A0, 0x20CF), (0x2100, 0x21FF), (0x2200, 0x23FF), (0x2460, 0x24FF),
                   (0x2500, 0x25FF), (0x2600, 0x27BF), (0x3000, 0x303F), (0x3200, 0x33FF),
                   (0xFE30, 0xFE4F), (0xFF00, 0xFFEF)]:
        unicodes.update(range(lo, hi + 1))
    for cp in range(0x4E00, 0x9FFF + 1):   # GB2312 全集（常用 6763 字）
        try:
            chr(cp).encode("gb2312")
            unicodes.add(cp)
        except UnicodeEncodeError:
            pass
    for ch in extra_chars:
        cp = ord(ch)
        if cp >= 0x20 and not (0xE000 <= cp <= 0xF8FF):
            unicodes.add(cp)

    opts = Options()
    opts.name_IDs = ["*"]
    opts.name_legacy = True
    opts.name_languages = ["*"]
    opts.notdef_outline = True
    opts.drop_tables += ["vhea", "vmtx", "BASE", "STAT"]
    sub = Subsetter(options=opts)
    sub.populate(unicodes=unicodes)
    sub.subset(static)

    buf = io.BytesIO()
    static.save(buf)
    data = buf.getvalue()
    with open(out_path, "wb") as f:
        f.write(data)

    cmap = TTFont(io.BytesIO(data)).getBestCmap()
    missing = [c for c in set(extra_chars)
               if ord(c) > 0x2000 and not (0xE000 <= ord(c) <= 0xF8FF) and ord(c) not in cmap]

    tt2 = TTFont(io.BytesIO(data))
    upem = tt2["head"].unitsPerEm
    hhea = tt2["hhea"]
    os2 = tt2["OS/2"] if "OS/2" in tt2 else None
    scale = point_size / upem
    cap = getattr(os2, "sCapHeight", 0) or int(upem * 0.72)
    xh = getattr(os2, "sxHeight", 0) or int(upem * 0.52)
    family = "Noto Sans SC"
    try:
        rec = tt2["name"].getDebugName(1)
        if rec:
            family = rec
    except Exception:
        pass
    meta = {
        "family": family, "style": "Regular",
        "pointSize": point_size, "padding": padding, "unitsPerEM": upem, "scale": 1.0,
        "ascent": round(hhea.ascent * scale, 4), "descent": round(hhea.descent * scale, 4),
        "lineHeight": round((hhea.ascent - hhea.descent) * scale, 4),
        "capLine": round(cap * scale, 4), "meanLine": round(xh * scale, 4),
        "tabWidth": round(point_size * 0.5, 4),
        "underlineOffset": round(hhea.descent * scale * 0.5, 4),
        "underlineThickness": round(point_size * 0.05, 4),
        "strikethroughOffset": round(point_size * 0.3, 4),
        "strikethroughThickness": round(point_size * 0.05, 4),
        "source": os.path.basename(src),
    }
    with open(os.path.join(os.path.dirname(os.path.abspath(out_path)), "font_meta.json"), "w",
              encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=1)

    return {"path": out_path, "bytes": len(data), "glyphs": len(cmap),
            "source": src, "missing": sorted(missing), "meta": meta}
