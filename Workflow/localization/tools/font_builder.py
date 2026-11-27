import io
import os
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
from fontTools.subset import Subsetter, Options

def build_chinese_ttf(extra_chars: set, cache_dir: str, vf_path: str = r"C:\Windows\Fonts\NotoSansSC-VF.ttf") -> bytes:
    """
    Instantiates NotoSansSC-VF.ttf at wght=500 (Medium) and subsets GB2312 + ASCII/Latin/Symbols
    + all characters in extra_chars into a static TrueType (.ttf) byte buffer.
    """
    os.makedirs(cache_dir, exist_ok=True)
    inst_cache = os.path.join(cache_dir, "NotoSansSC-Medium-Instantiated.ttf")
    if os.path.exists(inst_cache):
        static_tt = TTFont(inst_cache)
    else:
        tt = TTFont(vf_path)
        static_tt = instantiateVariableFont(tt, {"wght": 500}, inplace=False)
        static_tt.save(inst_cache)

    unicodes = set()
    for lo, hi in [
        (0x0020, 0x007E), (0x00A0, 0x024F), (0x0370, 0x03FF),
        (0x2000, 0x206F), (0x20A0, 0x20CF), (0x2100, 0x21FF),
        (0x2200, 0x22FF), (0x2300, 0x23FF), (0x2460, 0x24FF),
        (0x2500, 0x25FF), (0x2600, 0x26FF), (0x2700, 0x27BF),
        (0x3000, 0x303F), (0x3200, 0x33FF), (0xFE30, 0xFE4F),
        (0xFF00, 0xFFEF),
    ]:
        unicodes.update(range(lo, hi + 1))

    for cp in range(0x4E00, 0x9FFF + 1):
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
    subsetter = Subsetter(options=opts)
    subsetter.populate(unicodes=unicodes)
    subsetter.subset(static_tt)

    buf = io.BytesIO()
    static_tt.save(buf)
    return buf.getvalue()
