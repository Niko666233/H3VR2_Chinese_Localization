"""三层全量文本提取：I2Languages / UABP 数据资产 / UABR 场景与 UI 预制体。

设计目标：
  * 不依赖任何硬编码 PathID —— 对象按"类名 + 字段名"发现，游戏更新后依然可用；
  * 每条记录带稳定定位信息（I2 用 term 键；资产用 path_id + obj_name；UI 用 bundle/node/path_id）；
  * 同时输出 JSON（给程序）与 UTF-8-BOM CSV（给 Excel/WPS 校对）。
"""
import os
import re
import csv
import json
import struct
import zipfile
import collections
from . import game as gamemod
from .unity import (parse_unityfs, parse_serialized_file, read_aligned_str,
                    read_typetree_value, read_object_strict, parse_i2, lz4_decompress, read_cstr)

# ---------------------------------------------------------------- 文本启发式

GUID_RE = re.compile(r"^[0-9a-fA-F]{16,32}$")
INTERNAL_PREFIX = ("extref://", "asset://", "Assets/", "Packages/", "UnityEngine", "Unity.",
                   "System.", "TMPro.", "mscorlib", "Library/")
TEXT_FIELD_HINT = re.compile(
    r"((name|title|desc|description|text|label|tooltip|subtitle|prompt|message|hint|caption|note)s?)$", re.I)
CLASS_BLOCK_FIELDS = {          # 整个类都不抽（物理/编辑器作者数据）
    "Technie.PhysicsCreator.PaintingData",
}
FIELD_BLOCK = {
    "m_name",            # 资产内部名，玩家不可见（_name 才是可见的）
    "bankname", "prefabname", "subassetname", "subassettype", "assetguid", "compatibilityid",
    "refid", "keys", "prefix", "suffix", "mterm", "mtermsecondary", "termprefix", "termsuffix",
    "id", "guid", "hash", "path", "entityname", "classname", "scenename", "go_name",
    # 类型/程序集限定名（UnityEvent 序列化用），不是玩家文本
    "assemblytypename", "typename", "methodname", "fieldname", "propertyname", "eventname",
    "familyname", "fontname", "stylename", "texturename", "spritename", "iconname", "assetname",
    # 物品/弹药的“名字”字段同时可能被当成查表用的 ID（按名字找预制体/材质）。
    # 资源层不改它们，交给运行时层在显示时翻译，避免打断游戏内部的按名查找。
    "itemname", "shortname",
    "statename",
}
# "Namespace.Type, Assembly" 这类值
ASM_QUALIFIED = re.compile(r"^[A-Za-z_][\w.`<>+]*,\s*[A-Za-z_][\w.\-]*$")
# 全大写下划线的 term key
TERM_KEY = re.compile(r"^[A-Z][A-Z0-9]*(_[A-Z0-9]+)+$")   # 形如 BOLTCATCH_ENGAGE_REACH
CLASS_BLOCK_DESC = {  # 纯开发注释，游戏内不显示
    "Footlong.PCG.RoomProfile", "Footlong.PCG.EnemyEncounter", "Footlong.RoomPool",
    "Footlong.PCG.HallwayTileset", "Footlong.PCG.LevelLayout",
}
PLACEHOLDER_TEXT = {
    "new text", "sample text", "debug text", "text", "label", "button", "toggle",
    "lorem ipsum", "abcdefghijklmnopqrstuvwxyz", "footlong", "placeholder",
}
TAG_RE = re.compile(r"<[^>]+>")
PUA_RE = re.compile(r"^[\s\ue000-\uf8ff]*$")


def strip_tags(s):
    return TAG_RE.sub("", s).replace("\\n", " ").strip()


def looks_like_text(s, allow_single_word=True):
    if not isinstance(s, str):
        return False
    s = s.strip()
    if not (2 <= len(s) <= 600):
        return False
    if s.startswith(INTERNAL_PREFIX) or "://" in s or "Version=" in s:
        return False
    if GUID_RE.match(s) or "::" in s:
        return False
    plain = strip_tags(s)
    if not plain or PUA_RE.match(plain):
        return False
    if plain.lower() in PLACEHOLDER_TEXT:
        return False
    if not re.search(r"[A-Za-z\u4e00-\u9fff]{2,}", plain):
        return False
    if ASM_QUALIFIED.match(plain) or TERM_KEY.match(plain):
        return False
    if plain.startswith("_") and " " not in plain:   # 着色器属性名 _BaseColor
        return False
    if not allow_single_word and " " not in plain and len(plain) < 8:
        return False
    if "/" in plain and " " not in plain:      # 资源路径
        return False
    if re.match(r"^[\d\s\.,:\-+/x%°()\[\]=<>!?*$#]*$", plain):   # 纯数字/单位
        return False
    if re.match(r"^\d+\.\d+\.\d+", plain):     # 版本号
        return False
    if plain.endswith((".prefab", ".asset", ".png", ".mat", ".fbx", ".wav")):
        return False
    return True


def walk_strings(val, prefix=""):
    if isinstance(val, str):
        yield prefix, val
    elif isinstance(val, list):
        for i, v in enumerate(val):
            yield from walk_strings(v, f"{prefix}[{i}]")
    elif isinstance(val, dict):
        for k, v in val.items():
            yield from walk_strings(v, f"{prefix}.{k}" if prefix else k)


def field_hint_ok(path, cls=""):
    if cls in CLASS_BLOCK_FIELDS:
        return False
    last = re.sub(r"\[\d+\]$", "", path.split(".")[-1])
    key = last[2:] if last.startswith("m_") else last[1:] if last.startswith("_") else last
    key = key.lower()
    if key == "name":
        # 只认配置结构里的显示名（SettingsSO.settingsCategories[].settings[].name）
        return bool(re.search(r"settings(Categories)?\[[^]]*\]", path))
    if key in FIELD_BLOCK or last.lower() in FIELD_BLOCK:
        # 刷物品用的定义（ItemSpawnerDef）里的 _itemName 只是显示名（RecyclR、手腕菜单），
        # 和 ItemDef 上会被当查表键的 _itemName 不同，这里单独放开。
        if last == "_itemName" and cls == "Footlong.Content.ItemSpawnerDef":
            return True
        return False
    return bool(TEXT_FIELD_HINT.search(key))


# ---------------------------------------------------------------- 容器读取

def unityfs_node_data(f, offset, length, want_flags=(4,)):
    """只解压需要的节点（跳过 .resS 大流），返回 {node_path: bytes}。"""
    f.seek(offset)
    hdr = f.read(min(8192, length))
    pos = 0
    sig, pos = read_cstr(hdr, pos)
    if sig != "UnityFS":
        return {}
    ver = struct.unpack_from(">I", hdr, pos)[0]; pos += 4
    _, pos = read_cstr(hdr, pos)
    _, pos = read_cstr(hdr, pos)
    _, ci_sz, ui_sz, flags = struct.unpack_from(">qIII", hdr, pos); pos += 20
    comp_type = flags & 0x3F
    if ver >= 7:
        pos = (pos + 15) & ~15
    if pos + ci_sz > len(hdr):
        f.seek(offset)
        hdr = f.read(pos + ci_sz + 32)
    info = hdr[pos:pos + ci_sz] if comp_type == 0 else lz4_decompress(hdr[pos:pos + ci_sz], ui_sz)
    pos += ci_sz
    if flags & 0x200:
        pos = (pos + 15) & ~15

    ipos = 16
    bcnt = struct.unpack_from(">i", info, ipos)[0]; ipos += 4
    blocks = [struct.unpack_from(">IIH", info, ipos + i * 10) for i in range(bcnt)]
    ipos += bcnt * 10
    ncnt = struct.unpack_from(">i", info, ipos)[0]; ipos += 4
    nodes, max_needed = [], 0
    for _ in range(ncnt):
        noff, nsz, nfl = struct.unpack_from(">qqI", info, ipos); ipos += 20
        npath, ipos = read_cstr(info, ipos)
        if nfl in want_flags and not npath.endswith((".resS", ".resource")):
            nodes.append((noff, nsz, npath))
            max_needed = max(max_needed, noff + nsz)
    if not nodes:
        return {}

    f.seek(offset + pos)
    parts, u_cur = [], 0
    for u, c, bf in blocks:
        if u_cur >= max_needed:
            break
        raw_c = f.read(c)
        parts.append(raw_c if (bf & 0x3F) == 0 else lz4_decompress(raw_c, u))
        u_cur += u
    stream = b"".join(parts)
    return {p: stream[o:o + n] for o, n, p in nodes}


def script_map(raw, sf):
    """MonoScript PathID -> "Namespace.Class"。"""
    out = {}
    for o in sf["objects"]:
        if o["class_id"] != 115:
            continue
        p = sf["data_offset"] + o["byte_start"]
        _, p = read_aligned_str(raw, p)
        p += 20
        cn, p = read_aligned_str(raw, p)
        ns, p = read_aligned_str(raw, p)
        out[o["path_id"]] = f"{ns}.{cn}" if ns else cn
    return out


def mb_script_pathid(raw, sf, o):
    p = sf["data_offset"] + o["byte_start"]
    file_id, pid = struct.unpack_from("<iq", raw, p + 16)
    return file_id, pid


def mb_name(raw, sf, o):
    """MonoBehaviour 的 m_Name（布局：PPtr(12) + m_Enabled(1)+pad + PPtr(12) + string）。"""
    p = sf["data_offset"] + o["byte_start"]
    try:
        s, _ = read_aligned_str(raw, p + 28)
        if len(s) < 200 and all(32 <= ord(c) for c in s):
            return s
    except Exception:
        pass
    return ""


# ---------------------------------------------------------------- 第一层：I2

def extract_i2(res_raw):
    sf = parse_serialized_file(res_raw)
    for o in sf["objects"]:
        if o["class_id"] != 114:
            continue
        p = sf["data_offset"] + o["byte_start"]
        try:
            doc = parse_i2(res_raw[p:p + o["byte_size"]])
        except Exception:
            continue
        terms = doc["terms"]
        if len(terms) < 5:
            continue
        if sum(1 for t in terms if "/" in t["term"]) < len(terms) * 0.4:
            continue
        names = [m["name"] for m in doc["mlangs"]]
        if "English" not in names:
            continue
        yield doc, names


def i2_records(doc, names):
    idx = {n: i for i, n in enumerate(names)}

    def col(t, name):
        i = idx.get(name)
        if i is None or i >= len(t["langs"]):
            return ""
        return t["langs"][i]

    recs = []
    for t in doc["terms"]:
        en = col(t, "English")
        title = col(t, "Title_English")
        desc = col(t, "Desc_English")
        if not (en.strip() or title.strip() or desc.strip()):
            continue
        recs.append({
            "term": t["term"],
            "category": t["term"].split("/")[0] if "/" in t["term"] else "",
            "en": en, "title_en": title, "desc_en": desc,
            "fr_ref": col(t, "French") or col(t, "Desc_French"),
            "votoken": col(t, "VOToken"),
        })
    return recs


# ---------------------------------------------------------------- 第二层：UABP

def extract_uabp_from_cab(cab_raw, archive):
    sf = parse_serialized_file(cab_raw)
    scripts = script_map(cab_raw, sf)
    recs = []
    for o in sf["objects"]:
        if o["class_id"] != 114:
            continue
        file_id, sc = mb_script_pathid(cab_raw, sf, o)
        cls = scripts.get(sc, "") if file_id == 0 else ""
        if not cls:
            continue
        tt = sf["types"][o["type_id"]]["nodes"]
        if not tt:
            continue
        val = read_object_strict(cab_raw, sf["data_offset"] + o["byte_start"], tt, o["byte_size"])
        if val is None:
            continue
        name = val.get("m_Name", "")
        dev_note = cls in CLASS_BLOCK_DESC
        for path, s in walk_strings(val):
            if not field_hint_ok(path):
                continue
            if not looks_like_text(s):
                continue
            if dev_note:
                continue
            recs.append({
                "archive": archive, "path_id": o["path_id"], "class": cls,
                "obj_name": name, "field": path, "en": s,
            })
    return recs, scripts


# ---------------------------------------------------------------- 第三层：UABR UI

TEXT_CLASSES = {"TMPro.TextMeshProUGUI": "m_text", "TMPro.TextMeshPro": "m_text",
                "UnityEngine.UI.Text": "m_Text", "UnityEngine.TextMesh": "m_text"}
SKIP_BUNDLE_HINT = ("DevScene", "TestScene", "SandboxDebug")


def extract_uabr_bundle(cab_raw, typetrees, ext_scripts=None):
    sf = parse_serialized_file(cab_raw)
    scripts = dict(ext_scripts or {})
    scripts.update(script_map(cab_raw, sf))
    localized_gos = set()
    recs, skipped = [], 0
    seen_fields = set()
    for o in sf["objects"]:
        if o["class_id"] != 114:
            continue
        p = sf["data_offset"] + o["byte_start"]
        _, go_p = struct.unpack_from("<iq", cab_raw, p)
        sc = mb_script_pathid(cab_raw, sf, o)[1]
        cls = scripts.get(sc, "")
        if not cls:
            continue
        if "Localize" in cls or "LocalizedTitle" in cls:
            localized_gos.add(go_p)
    for o in sf["objects"]:
        if o["class_id"] != 114:
            continue
        p = sf["data_offset"] + o["byte_start"]
        _, go_p = struct.unpack_from("<iq", cab_raw, p)
        sc = mb_script_pathid(cab_raw, sf, o)[1]
        cls = scripts.get(sc, "")
        if cls not in TEXT_CLASSES:
            continue
        tt = sf["types"][o["type_id"]]["nodes"] or typetrees.get(cls)
        if not tt:
            continue
        val = read_object_strict(cab_raw, p, tt, o["byte_size"])
        if val is None:
            continue
        txt = val.get(TEXT_CLASSES[cls], "")
        if not looks_like_text(txt):
            continue
        recs.append({"node": "", "path_id": o["path_id"], "go_name": mb_name(cab_raw, sf, o),
                     "class": cls, "en": txt, "localized": go_p in localized_gos})
        seen_fields.add((o["path_id"], TEXT_CLASSES[cls]))

    # 自定义组件上的文本字段（如 PauseMenuSceneOptions.returnToButtonText、对话选项）
    for o in sf["objects"]:
        if o["class_id"] != 114:
            continue
        p = sf["data_offset"] + o["byte_start"]
        sc = mb_script_pathid(cab_raw, sf, o)[1]
        cls = scripts.get(sc, "")
        if not cls or cls in TEXT_CLASSES:
            continue
        tt = sf["types"][o["type_id"]]["nodes"] or typetrees.get(cls)
        if not tt:
            continue
        val = read_object_strict(cab_raw, p, tt, o["byte_size"])
        if val is None:
            continue
        for path, sv in walk_strings(val):
            if not field_hint_ok(path, cls) or not looks_like_text(sv):
                continue
            if (o["path_id"], path) in seen_fields:
                continue
            seen_fields.add((o["path_id"], path))
            recs.append({"node": "", "path_id": o["path_id"], "go_name": mb_name(cab_raw, sf, o),
                         "class": cls, "field": path, "en": sv,
                         "localized": False})

    # 管理引用（无 TypeTree）里的字符串：NPC 对话、部分任务/设置数据
    from . import managed
    for o in sf["objects"]:
        if o["class_id"] != 114 or o["byte_size"] > managed.MAX_OBJ:
            continue
        p = sf["data_offset"] + o["byte_start"]
        sc = mb_script_pathid(cab_raw, sf, o)[1]
        cls = scripts.get(sc, "")
        tt = sf["types"][o["type_id"]]["nodes"] or typetrees.get(cls)
        if tt and read_object_strict(cab_raw, p, tt, o["byte_size"]) is not None:
            continue                      # 能按字段解析的，前面已经处理
        for off, sv in managed.iter_strings(cab_raw, p, p + o["byte_size"]):
            if not looks_like_text(sv):
                continue
            recs.append({"node": "", "path_id": o["path_id"], "go_name": "",
                         "class": cls or "?", "field": "@managed", "en": sv,
                         "localized": False})
    return recs, skipped


# ---------------------------------------------------------------- 主流程

def scan(game_dir, out_dir, log=print, progress_every=400):
    os.makedirs(out_dir, exist_ok=True)
    apk, hdogs = gamemod.scan_dir(game_dir)
    if not apk:
        raise RuntimeError(f"{game_dir} 里没有找到 APK")
    if not hdogs:
        raise RuntimeError(f"{game_dir} 里没有找到 .hdog 数据包")

    with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                           "h3vr2zh", "typetrees.json"), "r", encoding="utf-8") as f:
        typetrees = json.load(f)

    log(f"[1/3] 读取 APK 内 resources.assets（{os.path.basename(apk)}）...")
    with zipfile.ZipFile(apk) as zf:
        du = parse_unityfs(zf.read("assets/bin/Data/data.unity3d"))
    res = [n["data"] for n in du["nodes"] if n["path"] == "resources.assets"][0]

    i2 = []
    i2_names = []
    for doc, names in extract_i2(res):
        i2_names = names
        i2 = i2_records(doc, names)
        log(f"  I2Languages: {len(doc['terms'])} 条 term / {len(i2)} 条含英文内容 / {len(names)} 个语言列")
    if not i2:
        raise RuntimeError("没有找到 I2Languages 词库")

    uabp = []
    uabr = []
    ext_scripts = {}       # UABR 里的 MonoScript 是外部引用，靠 UABP 的脚本表反解类名
    for hdog in hdogs:
        size_gb = os.path.getsize(hdog) / 1e9
        log(f"[2/3] 扫描 {os.path.basename(hdog)}（{size_gb:.2f} GB）...")
        with open(hdog, "rb") as f:
            entries = gamemod.hdog_read_directory(f)
            kinds = collections.Counter(e["kind"] for e in entries)
            log(f"  容器条目: " + ", ".join(f"{k}={v}" for k, v in kinds.items()))

            # 第一遍：数据资产（顺带建立类名表）
            for e in entries:
                if e["kind"] != "UABP":
                    continue
                nodes = unityfs_node_data(f, e["offset"], e["length"])
                for npath, cab in nodes.items():
                    try:
                        recs, scripts = extract_uabp_from_cab(cab, e["name"])
                    except Exception as ex:
                        log(f"  [warn] UABP {e['name']} 解析失败: {ex}")
                        continue
                    ext_scripts.update(scripts)
                    uabp.extend(recs)
                    log(f"  UABP {e['name']}: {len(recs)} 条资产文本，{len(scripts)} 个脚本类")

            # 第二遍：场景/UI 包
            done = 0
            for e in entries:
                if e["kind"] != "UABR" or any(h in e["name"] for h in SKIP_BUNDLE_HINT):
                    continue
                done += 1
                if done % progress_every == 0:
                    log(f"  …UI 包 {done} 个，已收集 {len(uabr)} 条文本")
                try:
                    nodes = unityfs_node_data(f, e["offset"], e["length"])
                except Exception:
                    continue
                for npath, cab in nodes.items():
                    if cab[:7] == b"UnityFS":
                        continue
                    try:
                        recs, _skipped = extract_uabr_bundle(cab, typetrees, ext_scripts)
                    except Exception:
                        continue
                    for r in recs:
                        r["bundle"] = e["name"]
                        r["node"] = npath
                    uabr.extend(recs)
            log(f"  UI 包扫描完毕：{done} 个包")

    # 去重：同一 bundle+node+path_id 只保留一条
    seen = set()
    uniq = []
    for r in uabr:
        k = (r["bundle"], r["node"], r["path_id"], r.get("field", ""), r.get("en", ""))
        if k in seen:
            continue
        seen.add(k)
        uniq.append(r)
    uabr = uniq

    data = {
        "meta": {
            "apk": apk, "hdogs": hdogs, "i2_lang_columns": i2_names,
            "counts": {"i2": len(i2), "uabp": len(uabp), "uabr": len(uabr)},
        },
        "i2": i2, "uabp": uabp, "uabr": uabr,
    }
    jp = os.path.join(out_dir, "extracted.json")
    with open(jp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)

    write_csvs(out_dir, data)
    log(f"提取完成：I2 {len(i2)} 条、资产 {len(uabp)} 条、UI {len(uabr)} 条 -> {jp}")
    return data


def write_csvs(out_dir, data):
    csv_dir = os.path.join(out_dir, "csv")
    os.makedirs(csv_dir, exist_ok=True)

    def dump(name, rows, fields):
        with open(os.path.join(csv_dir, name), "w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
            w.writeheader()
            w.writerows(rows)

    dump("i2.csv", data["i2"], ["term", "category", "en", "title_en", "desc_en", "zh_en", "zh_title", "zh_desc"])
    dump("uabp.csv", data["uabp"], ["archive", "class", "obj_name", "field", "path_id", "en", "zh"])
    dump("uabr.csv", data["uabr"], ["bundle", "node", "go_name", "class", "path_id", "en", "zh"])
