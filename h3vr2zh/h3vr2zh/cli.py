"""命令行入口：python -m h3vr2zh scan / build / install / tm-export / tm-import / font / report"""
import os
import sys
import json
import argparse

from . import game as gamemod
from . import scan as scanmod
from . import build as buildmod
from . import sign
from . import font as fontmod
from .tm import TM

HERE = os.path.dirname(os.path.abspath(__file__))
PKG_ROOT = os.path.dirname(HERE)


def _data(*parts):
    return os.path.join(PKG_ROOT, "data", *parts)


def cmd_scan(args):
    g = gamemod.locate(args.game)
    if not g["apk"]:
        print("✗ 没找到游戏文件。用 --game 指定包含 com.rustltd.h3vr2.apk 与 .hdog 的目录。")
        return 2
    print(f"游戏来源: {g['source']}")
    scanmod.scan(os.path.dirname(g["apk"]), args.out or _data("..", "work"))
    return 0


def cmd_tm_export(args):
    ext = json.load(open(args.extracted, encoding="utf-8"))
    tm = TM.load(_data())
    out = args.out or os.path.join(os.path.dirname(args.extracted), "待翻译.csv")
    n = tm.export_csv(ext, out, only_missing=args.missing)
    print(f"导出 {n} 行 -> {out}")
    return 0


def cmd_tm_import(args):
    tm = TM.load(_data())
    tm.import_csv(args.csv)
    tm.save(_data())
    print("已合并进 data/tm.json")
    return 0


def cmd_wide(args):
    from . import wide as widemod
    g = gamemod.locate(args.game)
    if not g["apk"]:
        print("✗ 没找到游戏文件。")
        return 2
    widemod.run(os.path.dirname(g["apk"]), args.out or os.path.join(PKG_ROOT, "work"))
    return 0


def cmd_report(args):
    ext = json.load(open(args.extracted, encoding="utf-8"))
    tm = TM.load(_data())
    cov = tm.coverage(ext)
    for layer, (total, done, missing) in cov.items():
        pct = done * 100.0 / total if total else 100.0
        print(f"{layer:5s}: {done}/{total} = {pct:5.1f}%   缺 {len(missing)} 条唯一文本")
    return 0


def cmd_font(args):
    ext = json.load(open(args.extracted, encoding="utf-8")) if args.extracted else None
    tm = TM.load(_data())
    chars = set()
    for d in tm.i2.values():
        for k in ("en", "title", "desc"):
            chars.update(d.get(k, ""))
    chars.update("".join(tm.strings.values()))
    chars.update("".join(tm.overrides.values()))
    out = args.out or _data("zh-CN.ttf")
    info = fontmod.build_ttf(chars, out, weight=args.weight,
                             source_font=args.font, font_index=args.index,
                             cache_dir=_data(".cache"))
    print(f"字体: {info['path']}  {info['bytes']:,} 字节  字形 {info['glyphs']:,}  源 {os.path.basename(info['source'])}")
    if info["missing"]:
        print(f"  [warn] 缺 {len(info['missing'])} 个字符: {''.join(info['missing'][:30])}")
    return 0


def cmd_list_fonts(args):
    from . import font as fontmod
    for label, path, idx in fontmod.list_system_fonts():
        print(f"{label}\t{path}\t{idx}")
    return 0


def cmd_build(args):
    g = gamemod.locate(args.game)
    if not g["apk"]:
        print("✗ 没找到游戏文件。用 --game 指定包含 com.rustltd.h3vr2.apk 与 .hdog 的目录。")
        return 2
    print(f"游戏来源: {g['source']}")
    buildmod.build(os.path.dirname(g["apk"]), args.out or os.path.join(PKG_ROOT, "out"),
                   font_path=args.font, make_apk=not args.no_apk, make_hdog=not args.no_hdog,
                   patch_literals=not args.no_literals, patch_managed=getattr(args, "managed", False),
                   runtime_layer=getattr(args, "runtime", True))
    return 0


def cmd_verify(args):
    from . import verify as verifymod
    tm = TM.load(_data())
    out = args.out or os.path.join(PKG_ROOT, "out")
    return 0 if verifymod.verify_all(out, extracted_path=args.extracted, tm=tm,
                                     deep=getattr(args, "deep", False)) else 1


def cmd_restore(args):
    from . import install as installmod
    return 0 if installmod.restore(log=print) else 1


def cmd_install(args):
    from . import install as installmod
    return 0 if installmod.install(os.path.join(PKG_ROOT, "out"), log=print,
                                     backup=not args.no_backup) else 1


def cmd_doctor(args):
    print("Python:", sys.version.split()[0])
    adb = gamemod.adb_path()
    print("adb:", adb or "未找到")
    vd = gamemod.venture_dirs()
    print("Venture 游戏目录:", vd[0] if vd else "未找到")
    g = gamemod.locate(None)
    print("自动定位游戏:", (os.path.dirname(g["apk"]) if g["apk"] else "失败"))
    key_ok = os.path.exists(_data("h3vr2_zh_signing_key.pem")) or os.path.exists(_data("signing_key.pem"))
    print("签名密钥:", "✓" if key_ok else "✗ 缺失")
    print("中文字体:", "✓" if os.path.exists(_data("zh-CN.ttf")) else "✗ 缺失")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(prog="h3vr2zh", description="H3VR2 简体中文补丁工具")
    sub = ap.add_subparsers(dest="cmd")

    p = sub.add_parser("scan", help="从游戏本体提取全部文本")
    p.add_argument("--game")
    p.add_argument("--out")
    p.set_defaults(func=cmd_scan)

    p = sub.add_parser("wide", help="宽扫描：把游戏里所有像界面的字符串都列出来（找漏译）")
    p.add_argument("--game", required=True)
    p.add_argument("--out", default=None)
    p.set_defaults(func=cmd_wide)

    p = sub.add_parser("report", help="统计翻译覆盖率")
    p.add_argument("--extracted", default=_data("..", "work", "extracted.json"))
    p.set_defaults(func=cmd_report)

    p = sub.add_parser("tm-export", help="导出待译/校对 CSV")
    p.add_argument("--extracted", default=_data("..", "work", "extracted.json"))
    p.add_argument("--out")
    p.add_argument("--missing", action="store_true", help="只导出未翻译的行")
    p.set_defaults(func=cmd_tm_export)

    p = sub.add_parser("tm-import", help="导入校对后的 CSV")
    p.add_argument("csv")
    p.set_defaults(func=cmd_tm_import)

    p = sub.add_parser("font", help="重建中文字体子集")
    p.add_argument("--extracted")
    p.add_argument("--weight", type=int, default=500)
    p.add_argument("--font", help="系统字体路径（.ttf/.ttc）")
    p.add_argument("--index", type=int, default=0, help="字体集合（.ttc）索引")
    p.add_argument("--out", help="输出 .ttf 路径")
    p.set_defaults(func=cmd_font)

    p = sub.add_parser("list-fonts", help="列出可用的系统中文字体")
    p.set_defaults(func=cmd_list_fonts)

    p = sub.add_parser("build", help="生成汉化补丁（APK + .hdog）")
    p.add_argument("--game")
    p.add_argument("--out")
    p.add_argument("--font", help="指定中文字体 .ttf（同目录需有 font_meta.json）")
    p.add_argument("--no-literals", action="store_true",
                   help="不改 IL2CPP 字符串字面量（Resume / Return To Menu 等代码内文本）")
    p.add_argument("--managed", action="store_true",
                   help="[实验] 也汉化“管理引用”数据块里的字符串（NPC 对话）。当前会破坏 .sharedAssets，先别开")
    p.add_argument("--runtime", action="store_true", default=True,
                   help="把运行时汉化层（libmain 代理 + libh3vr2zh.so）一并打包进 APK（默认包含）")
    p.add_argument("--no-runtime", dest="runtime", action="store_false",
                   help="不注入运行时层（只留静态补丁，文本会大面积回退成英文）")
    p.add_argument("--no-apk", action="store_true")
    p.add_argument("--no-hdog", action="store_true")
    p.set_defaults(func=cmd_build)

    p = sub.add_parser("verify", help="校验生成结果")
    p.add_argument("--out")
    p.add_argument("--extracted", default=_data("..", "work", "extracted.json"))
    p.add_argument("--deep", action="store_true",
                   help="额外逐对象对照原版快照做结构检查（能提前发现会导致 .sharedAssets corrupted 的改动）")
    p.set_defaults(func=cmd_verify)

    p = sub.add_parser("restore", help="从备份还原原版文件")
    p.set_defaults(func=cmd_restore)

    p = sub.add_parser("install", help="安装到头显或模拟器")
    p.add_argument("--no-backup", action="store_true", help="不再备份原版（已有 out/backup 快照时用）")
    p.set_defaults(func=cmd_install)

    p = sub.add_parser("doctor", help="自检环境")
    p.set_defaults(func=cmd_doctor)

    args = ap.parse_args(argv)
    if not getattr(args, "func", None):
        ap.print_help()
        return 1
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
