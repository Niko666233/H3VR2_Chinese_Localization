"""端到端校验：签名、对齐、字体、I2 词条、TMP 全局回退、.hdog 结构与抽样文本。"""
import os
import re
import json
import struct
import zipfile

from . import game as gamemod
from . import sign
from .unity import (parse_unityfs, parse_serialized_file, parse_i2, read_typetree_value,
                    read_object_strict)
from .build import find_i2_object, find_tmp_font_assets, find_named_mb
from .scan import unityfs_node_data, script_map, mb_script_pathid

HERE = os.path.dirname(os.path.abspath(__file__))
PKG_ROOT = os.path.dirname(HERE)
CJK = re.compile(r"[\u4e00-\u9fff]")


def load_typetrees():
    with open(os.path.join(HERE, "typetrees.json"), "r", encoding="utf-8") as f:
        return json.load(f)


def verify_apk(apk_path, log=print):
    ok = True
    sign.verify_apk(apk_path)
    sign.verify_v1(apk_path)
    log("  ✓ APK v1 + v2 + v3 签名验签通过，4 字节对齐正常")

    typetrees = load_typetrees()
    with zipfile.ZipFile(apk_path) as zf:
        du = parse_unityfs(zf.read("assets/bin/Data/data.unity3d"))
    res = [n["data"] for n in du["nodes"] if n["path"] == "resources.assets"][0]
    sf = parse_serialized_file(res)

    o, doc = find_i2_object(res, sf)
    names = [m["name"] for m in doc["mlangs"]]
    col = names.index("English") if "English" in names else None
    total = zh = latin = 0
    leftover = []
    for t in doc["terms"]:
        if col is None or col >= len(t["langs"]) or not t["langs"][col].strip():
            continue
        total += 1
        if CJK.search(t["langs"][col]):
            zh += 1
        else:
            latin += 1
            leftover.append((t["term"], t["langs"][col]))
    log(f"  I2Languages: {zh}/{total} 条英文槽位已变为中文（{latin} 条保留原文，多为型号名）")
    for term, val in leftover[:8]:
        log(f"     · {term} = {val!r}")

    fonts = find_tmp_font_assets(res, sf, typetrees)
    if not fonts:
        log("  ✗ 找不到 TMP 字体资产")
        return False
    o_tmp, v_tmp = next(((o, v) for o, v in fonts if "fallback" in (v.get("m_Name") or "").lower()),
                        fonts[0])
    log(f"  回退字体 {v_tmp.get('m_Name')!r}: 模式={v_tmp.get('m_AtlasPopulationMode')} "
        f"多图集={v_tmp.get('m_IsMultiAtlasTexturesEnabled')} "
        f"{v_tmp.get('m_AtlasWidth')}x{v_tmp.get('m_AtlasHeight')} "
        f"预烘焙字形={len(v_tmp.get('m_GlyphTable', []))}")
    if v_tmp.get("m_AtlasPopulationMode") != 1:
        ok = False
    font_pid = (v_tmp.get("m_SourceFontFile") or {}).get("m_PathID", 0)
    fo = next((x for x in sf["objects"] if x["path_id"] == font_pid), None)
    if fo and fo["class_id"] == 128:
        vf, _ = read_typetree_value(res, sf["data_offset"] + fo["byte_start"],
                                    typetrees["Font_128"], 0)
        data = vf.get("m_FontData", b"")
        log(f"  内嵌 TrueType: {len(data):,} 字节，家族名 {vf.get('m_FontNames')}")
        if len(data) < 100000:
            ok = False
    else:
        log("  ✗ 回退字体没有指向有效的 Font 对象")
        ok = False

    # IL2CPP 字面量
    with zipfile.ZipFile(apk_path) as zf:
        md = zf.read("assets/bin/Data/Managed/Metadata/global-metadata.dat")
    cjk_lit = len(re.findall(rb"[\xe4-\xe9][\x80-\xbf]{2}", md))
    log(f"  IL2CPP 字面量：metadata 内 {cjk_lit:,} 处 UTF-8 中文序列")
    if md[:4] != bytes.fromhex("af1bb1fa"):
        log("  ✗ metadata sanity 被破坏")
        ok = False

    cands = find_named_mb(res, sf, lambda n: n == "TMP Settings")
    if cands:
        o_ts = cands[0][0]
        p = sf["data_offset"] + o_ts["byte_start"]
        raw = res[p:p + o_ts["byte_size"]]
        anchor = raw.find(b"Sprite Assets/")
        fb_pid = None
        if anchor > 0:
            for lp in range(max(0, anchor - 48), anchor - 12, 4):
                count, file_id, pid = struct.unpack_from("<iiq", raw, lp)
                if count == 1 and file_id == 0 and pid > 0:
                    fb_pid = pid
                    break
        log(f"  TMP Settings 全局回退 -> PathID {fb_pid}")
        if fb_pid != o_tmp["path_id"]:
            log("  ✗ TMP Settings 未注册全局回退")
            ok = False
    else:
        log("  ✗ 找不到 TMP Settings")
        ok = False
    return ok


def _records_by_bundle(extracted_path):
    if not extracted_path or not os.path.exists(extracted_path):
        return {}
    data = json.load(open(extracted_path, encoding="utf-8"))
    out = {}
    for r in data.get("uabr", []):
        out.setdefault(r["bundle"], []).append(r)
    return out


def _FIELD_MATCH(want, npath, pid):
    """同一对象可能有多个字段记录，这里取第一条即可（抽样只看是否已是中文）。"""
    for (n, p, _f), r in want.items():
        if n == npath and p == pid:
            return r
    return None


def _read_field(val, path):
    cur = val
    for part in path.split("."):
        m = re.match(r"^([^\[]+)((?:\[\d+\])*)$", part)
        if not m:
            return ""
        key, idx = m.group(1), m.group(2)
        if not isinstance(cur, dict) or key not in cur:
            return ""
        cur = cur[key]
        for n in re.findall(r"\[(\d+)\]", idx):
            i = int(n)
            if not isinstance(cur, list) or i >= len(cur):
                return ""
            cur = cur[i]
    return cur if isinstance(cur, str) else ""


def verify_hdog(hdog_path, original_hdog=None, extracted_path=None, tm=None, log=print):
    typetrees = load_typetrees()
    ok = True
    recs = _records_by_bundle(extracted_path)
    with open(hdog_path, "rb") as f:
        if f.read(5) != b"HDOG\x00":
            log("  ✗ 容器头不是 HDOG")
            return False
        entries = gamemod.hdog_read_directory(f)
        kinds = {}
        for e in entries:
            kinds[e["kind"]] = kinds.get(e["kind"], 0) + 1
        log(f"  容器条目 {len(entries)} 个：" + ", ".join(f"{k}={v}" for k, v in kinds.items()))
        if original_hdog and os.path.exists(original_hdog):
            with open(original_hdog, "rb") as f0:
                n0 = len(gamemod.hdog_read_directory(f0))
            if n0 != len(entries):
                log(f"  ✗ 条目数与原版不一致（原版 {n0}）")
                ok = False

        by_name = {e["name"]: e for e in entries}
        targets = [n for n in list(recs)[:8] if n in by_name]
        checked = hit = 0
        for name in targets:
            e = by_name[name]
            try:
                nodes = unityfs_node_data(f, e["offset"], e["length"])
            except Exception:
                continue
            want = {(r["node"], r["path_id"], r.get("field", "")): r for r in recs[name]}
            if tm is not None:
                want = {k: v for k, v in want.items()
                        if tm.strings.get(v["en"].strip()) and not v.get("localized")
                        and not str(v.get("field", "")).startswith("@")}
            for npath, cab in nodes.items():
                if cab[:7] == b"UnityFS":
                    continue
                try:
                    sf = parse_serialized_file(cab)
                except Exception:
                    continue
                for o in sf["objects"]:
                    if o["class_id"] != 114:
                        continue
                    r = (_FIELD_MATCH(want, npath, o["path_id"]))
                    if not r:
                        continue
                    tt = sf["types"][o["type_id"]]["nodes"] or typetrees.get(r["class"])
                    if not tt:
                        continue
                    try:
                        val, _ = read_typetree_value(cab, sf["data_offset"] + o["byte_start"], tt, 0)
                    except Exception:
                        continue
                    txt = _read_field(val, r.get("field") or "m_text")
                    checked += 1
                    if CJK.search(txt):
                        hit += 1
                    elif checked <= 3:
                        log(f"     · 未翻译: {r['en'][:40]!r}")
        if checked:
            log(f"  UI 文本抽样: {hit}/{checked} 处已是中文")
            if hit < checked:
                ok = False
        else:
            log("  （没有扫描记录可比对，跳过 UI 文本抽样）")

        for e in entries:
            if e["kind"] != "UABP":
                continue
            try:
                nodes = unityfs_node_data(f, e["offset"], e["length"])
            except Exception:
                continue
            for npath, cab in nodes.items():
                n = len(re.findall(rb"[\xe4-\xe9][\x80-\xbf]{2}", cab))
                log(f"  数据资产包 {e['name']}: 原始字节里出现 {n} 处 UTF-8 中文序列")
                # 只要求“确实写了中文”；个别小包（preorder_meta）的文本主要是物品名，
                # 那些改由运行时层翻译，静态包里中文很少是正常的。
                if n == 0:
                    log(f"  ✗ {e['name']} 里没有任何中文（静态补丁没写进去？）")
                    ok = False
    return ok


def _newest_backup():
    root = os.path.join(PKG_ROOT, "out", "backup")
    if not os.path.isdir(root):
        return None
    cands = [os.path.join(root, d) for d in os.listdir(root) if os.path.isdir(os.path.join(root, d))]
    return max(cands, key=os.path.getmtime) if cands else None


def _snapshot(hdog_path, typetrees):
    """{ (entry, node, path_id): (byte_size, parse_ok, class) } —— 只收 class 114。"""
    snap = {}
    with open(hdog_path, "rb") as f:
        for e in gamemod.hdog_read_directory(f):
            if e["kind"] not in ("UABP", "UABR"):
                continue
            try:
                nodes = unityfs_node_data(f, e["offset"], e["length"])
            except Exception:
                continue
            for npath, cab in nodes.items():
                if cab[:7] == b"UnityFS":
                    continue
                try:
                    sf = parse_serialized_file(cab)
                except Exception:
                    continue
                sm = script_map(cab, sf)
                for o in sf["objects"]:
                    if o["class_id"] != 114:
                        continue
                    cls = sm.get(mb_script_pathid(cab, sf, o)[1], "")
                    tt = sf["types"][o["type_id"]]["nodes"] or typetrees.get(cls)
                    ok = None
                    if tt:
                        ok = read_object_strict(cab, sf["data_offset"] + o["byte_start"],
                                                tt, o["byte_size"]) is not None
                    snap[(e["name"], npath, o["path_id"])] = (o["byte_size"], ok, cls)
    return snap


def structural_check(orig_hdog, new_hdog, log=print):
    """对照原版逐对象检查结构：是否出现“原来能解析、现在解析不了”或对齐被破坏。

    这一类错误 Unity 只会报 `…sharedAssets is corrupted! [Position out of bounds!]` 并崩溃，
    所以在装机前先自己查一遍。
    """
    typetrees = load_typetrees()
    a = _snapshot(orig_hdog, typetrees)
    b = _snapshot(new_hdog, typetrees)
    regressions, misaligned, sizes = [], [], 0
    for key, (sz, ok, cls) in b.items():
        old = a.get(key)
        if old is None:
            continue
        osz, ook, _ = old
        if ook and ok is False:
            regressions.append((key, cls, osz, sz))
        if osz % 4 == 0 and sz % 4 != 0:
            misaligned.append((key, cls, osz, sz))
        if osz != sz:
            sizes += 1
    log(f"  结构对照：对象 {len(b)} 个，尺寸变化 {sizes} 个")
    if regressions:
        log(f"  ✗ 新出现解析失败 {len(regressions)} 个")
        for key, cls, osz, sz in regressions[:5]:
            log(f"     · {cls or '?'} pid={key[2]} {osz}->{sz}")
    if misaligned:
        log(f"  ✗ 对齐被破坏 {len(misaligned)} 个")
        for key, cls, osz, sz in misaligned[:5]:
            log(f"     · {cls or '?'} pid={key[2]} {osz}->{sz}")
    return not regressions and not misaligned


def verify_all(out_dir, extracted_path=None, tm=None, log=print, deep=False):
    apk = gamemod.scan_dir(out_dir)[0]
    hdogs = gamemod.scan_dir(os.path.join(out_dir, "obb"))[1]
    extracted_path = extracted_path or os.path.join(PKG_ROOT, "work", "extracted.json")
    ok = True
    if apk:
        log(f"[APK] {os.path.basename(apk)}")
        ok &= verify_apk(apk, log)
    for h in hdogs:
        log(f"[HDOG] {os.path.basename(h)}")
        ok &= verify_hdog(h, extracted_path=extracted_path, tm=tm, log=log)
        if deep:
            sn = _newest_backup()
            src = os.path.join(sn, os.path.basename(h)) if sn else None
            if src and os.path.exists(src):
                log(f"  [deep] 对照原版快照 {os.path.basename(sn)}")
                ok &= structural_check(src, h, log=log)
            else:
                log("  [deep] 没找到原版快照，跳过结构对照")
    log("全部校验通过 ✓" if ok else "存在问题 ✗")
    return ok
