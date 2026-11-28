"""宽扫描：把游戏里**所有**看起来是界面文本的字符串都列出来，和现有词库对比，
产出 work/wide_missing.txt（按 类名.字段 分组）。

和 `scan` 的区别：`scan` 用 field_hint_ok 做白名单（只认 name/title/desc/text/label…），
这里是**全字段**扫，只排除明显的标识符/路径/GUID，用来找“从来没被提取过”的漏译。

用法：python -m h3vr2zh.cli wide --game "out/backup/<快照>" --out ../work
"""
import os
import re

from . import game as gamemod
from .scan import unityfs_node_data, script_map, mb_script_pathid
from .unity import parse_serialized_file, read_object_strict
from .tm import TM

CJK = re.compile(r"[\u4e00-\u9fff]")
GUID_RE = re.compile(r"^[0-9a-fA-F]{32}$")
PATH_RE = re.compile(r"^[A-Za-z0-9_./\\-]+\.(asset|prefab|mat|png|cs|dll|json|txt|shader|unity)$", re.I)


def _texty(s):
    """是不是“可能显示给人看”的字符串。"""
    if not isinstance(s, str):
        return False
    s = s.strip()
    if not (2 <= len(s) <= 400):
        return False
    if s.startswith("_") or s.startswith("Assets/") or s.startswith("Packages/"):
        return False
    if GUID_RE.match(s) or PATH_RE.match(s) or "://" in s or "::" in s:
        return False
    if not re.search(r"[A-Za-z\u4e00-\u9fff]", s):
        return False
    # 标识符：没有空格且全大写带下划线（WORLD_LOGIC_INTEGRITY 之类仍保留，交给词库判断）
    return True


def run(game_dir, out_dir, tm_path=None, log=print):
    apk, hdogs = gamemod.scan_dir(game_dir)
    if not apk:
        raise RuntimeError(f"{game_dir} 里没有 APK")
    tm = TM.load(tm_path or os.path.join(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__))), "data"))
    known = set(tm.strings)
    os.makedirs(out_dir, exist_ok=True)

    buckets = {}   # (archive, cls, field) -> {text: count}
    total_objs = 0

    for hdog in hdogs:
        with open(hdog, "rb") as f:
            entries = gamemod.hdog_read_directory(f)
            for e in entries:
                if e["kind"] not in ("UABR", "UABP"):
                    continue
                try:
                    nodes = unityfs_node_data(f, e["offset"], e["length"])
                except Exception:
                    continue
                for _n, cab in nodes.items():
                    if cab[:7] == b"UnityFS":
                        continue
                    try:
                        sf = parse_serialized_file(cab)
                    except Exception:
                        continue
                    sm = script_map(cab, sf)
                    for o in sf["objects"]:
                        if o["class_id"] not in (114, 21, 28, 43, 224):
                            continue
                        tt = sf["types"][o["type_id"]]["nodes"]
                        if not tt:
                            continue
                        try:
                            val = read_object_strict(cab, sf["data_offset"] + o["byte_start"],
                                                     tt, o["byte_size"])
                        except Exception:
                            continue
                        if not isinstance(val, dict):
                            continue
                        total_objs += 1
                        cls = sm.get(mb_script_pathid(cab, sf, o)[1], f"class{o['class_id']}")
                        for path, s in _walk(val, ""):
                            if not _texty(s):
                                continue
                            if s.strip() in known or CJK.search(s):
                                continue
                            key = (e["name"], cls, path)
                            buckets.setdefault(key, {})
                            buckets[key][s.strip()] = buckets[key].get(s.strip(), 0) + 1
                log(f"  {os.path.basename(hdog)} {e['name'][:48]:48} 未译 {sum(len(v) for v in buckets.values())}")

    out_path = os.path.join(out_dir, "wide_missing.txt")
    total = 0
    with open(out_path, "w", encoding="utf-8") as f:
        for (archive, cls, field), texts in sorted(buckets.items()):
            f.write(f"\n### {archive} | {cls} | {field}\n")
            for s, n in sorted(texts.items(), key=lambda kv: -kv[1]):
                f.write(f"  {n:>4}  {s}\n")
                total += 1
    log(f"宽扫描：{total_objs:,} 个对象，未译字符串 {total:,} 条 → {out_path}")
    return {"objects": total_objs, "missing": total, "path": out_path}


def _walk(o, path=""):
    if isinstance(o, dict):
        for k, v in o.items():
            yield from _walk(v, f"{path}.{k}" if path else k)
    elif isinstance(o, list):
        for i, v in enumerate(o):
            yield from _walk(v, f"{path}[{i}]")
    elif isinstance(o, str):
        yield path, o