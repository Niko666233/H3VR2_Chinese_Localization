import os
import ctypes
import struct

_TOOLS_DIR = os.path.dirname(os.path.abspath(__file__))
_DLL_PATH = os.path.join(_TOOLS_DIR, "fast_lz4.dll")
_lz4_dll = ctypes.CDLL(_DLL_PATH)
_lz4_dll.fast_lz4_decompress.argtypes = [ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_int]
_lz4_dll.fast_lz4_decompress.restype = ctypes.c_int
_lz4_dll.fast_lz4_compress.argtypes = [ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_int]
_lz4_dll.fast_lz4_compress.restype = ctypes.c_int

COMMON_STRING_BUFFER = (
    b"AABB\x00AnimationClip\x00AnimationCurve\x00AnimationState\x00Array\x00Base\x00BitField\x00"
    b"bitset\x00bool\x00char\x00ColorRGBA\x00Component\x00data\x00deque\x00double\x00dynamic_array\x00"
    b"FastPropertyName\x00first\x00float\x00Font\x00GameObject\x00Generic Mono\x00GradientNEW\x00"
    b"GUID\x00GUIStyle\x00int\x00list\x00long long\x00map\x00Matrix4x4f\x00MdFour\x00MonoBehaviour\x00"
    b"MonoScript\x00m_ByteSize\x00m_Curve\x00m_EditorClassIdentifier\x00m_EditorHideFlags\x00"
    b"m_Enabled\x00m_ExtensionPtr\x00m_GameObject\x00m_Index\x00m_IsArray\x00m_IsStatic\x00"
    b"m_MetaFlag\x00m_Name\x00m_ObjectHideFlags\x00m_PrefabInternal\x00m_PrefabParentObject\x00"
    b"m_Script\x00m_StaticEditorFlags\x00m_Type\x00m_Version\x00Object\x00pair\x00PPtr<Component>\x00"
    b"PPtr<GameObject>\x00PPtr<Material>\x00PPtr<MonoBehaviour>\x00PPtr<MonoScript>\x00"
    b"PPtr<Object>\x00PPtr<Prefab>\x00PPtr<Sprite>\x00PPtr<TextAsset>\x00PPtr<Texture>\x00"
    b"PPtr<Texture2D>\x00PPtr<Transform>\x00Prefab\x00Quaternionf\x00Rectf\x00RectInt\x00RectOffset\x00"
    b"second\x00set\x00short\x00size\x00SInt16\x00SInt32\x00SInt64\x00SInt8\x00staticvector\x00string\x00"
    b"TextAsset\x00TextMesh\x00Texture\x00Texture2D\x00Transform\x00TypelessData\x00UInt16\x00UInt32\x00"
    b"UInt64\x00UInt8\x00unsigned int\x00unsigned long long\x00unsigned short\x00vector\x00Vector2f\x00"
    b"Vector3f\x00Vector4f\x00m_ScriptingClassIdentifier\x00Gradient\x00Type*\x00int2_storage\x00"
    b"int3_storage\x00BoundsInt\x00m_CorrespondingSourceObject\x00m_PrefabInstance\x00"
    b"m_PrefabAsset\x00FileSize\x00Hash128\x00"
)

def lz4_decompress(src: bytes, u_sz: int) -> bytes:
    if u_sz == 0:
        return b""
    buf = ctypes.create_string_buffer(u_sz)
    ret = _lz4_dll.fast_lz4_decompress(src, len(src), buf, u_sz)
    if ret != u_sz:
        raise ValueError(f"LZ4 decompress error: expected {u_sz}, got {ret}")
    return buf.raw

def lz4_compress(src: bytes) -> bytes:
    if not src:
        return b""
    max_dst = len(src) + (len(src) // 255) + 64
    buf = ctypes.create_string_buffer(max_dst)
    ret = _lz4_dll.fast_lz4_compress(src, len(src), buf, max_dst)
    if ret < 0:
        raise ValueError("LZ4 compress buffer overflow")
    return buf.raw[:ret]

def read_cstr(buf: bytes, pos: int):
    end = buf.index(b"\x00", pos)
    return buf[pos:end].decode("utf-8", errors="replace"), end + 1

def read_aligned_str(data: bytes, pos: int):
    ln = struct.unpack_from("<i", data, pos)[0]
    pos += 4
    s = data[pos:pos + ln].decode("utf-8", errors="replace")
    pos += (ln + 3) & ~3
    return s, pos

def write_aligned_str(s: str) -> bytes:
    raw = s.encode("utf-8")
    ln = len(raw)
    pad = ((ln + 3) & ~3) - ln
    return struct.pack("<i", ln) + raw + (b"\x00" * pad)

def read_7bit_int(f) -> int:
    res, shift = 0, 0
    while True:
        b = f.read(1)[0]
        res |= (b & 0x7F) << shift
        if (b & 0x80) == 0:
            return res
        shift += 7

def write_7bit_int(val: int) -> bytes:
    out = bytearray()
    while val >= 0x80:
        out.append((val & 0x7F) | 0x80)
        val >>= 7
    out.append(val & 0x7F)
    return bytes(out)

def read_hdog_directory(f):
    f.seek(0, 2)
    sz = f.tell()
    f.seek(sz - 8)
    cnt, doff = struct.unpack("<II", f.read(8))
    f.seek(doff)
    entries = []
    for _ in range(cnt):
        off, ln = struct.unpack("<II", f.read(8))
        name = f.read(read_7bit_int(f)).decode("utf-8")
        kind = f.read(4).decode("ascii")
        entries.append({"name": name, "kind": kind, "offset": off, "length": ln})
    return entries

def get_tt_str(offset: int, local_str_buf: bytes) -> str:
    if offset & 0x80000000:
        off = offset & 0x7FFFFFFF
        if off >= len(COMMON_STRING_BUFFER):
            return f"CommonStr_{off}"
        end = COMMON_STRING_BUFFER.find(b"\x00", off)
        return (COMMON_STRING_BUFFER[off:] if end == -1 else COMMON_STRING_BUFFER[off:end]).decode("utf-8", errors="replace")
    else:
        if offset >= len(local_str_buf):
            return f"LocalStr_{offset}"
        end = local_str_buf.find(b"\x00", offset)
        return (local_str_buf[offset:] if end == -1 else local_str_buf[offset:end]).decode("utf-8", errors="replace")

def read_type_tree_blob(data: bytes, pos: int, version: int):
    node_count, str_buf_size = struct.unpack_from("<ii", data, pos)
    pos += 8
    node_size = 32 if version >= 19 else 24
    nodes_raw = data[pos:pos + node_count * node_size]
    pos += node_count * node_size
    local_str_buf = data[pos:pos + str_buf_size]
    pos += str_buf_size
    nodes = []
    for i in range(node_count):
        base = i * node_size
        ver, level, type_flags, type_str_off, name_str_off, byte_size, index, meta_flag = struct.unpack_from(
            "<HBBIIiii", nodes_raw, base
        )
        nodes.append({
            "version": ver, "level": level, "type_flags": type_flags,
            "type": get_tt_str(type_str_off, local_str_buf),
            "name": get_tt_str(name_str_off, local_str_buf),
            "byte_size": byte_size, "index": index, "meta_flag": meta_flag,
        })
    return nodes, pos

def parse_serialized_file(data: bytes):
    m_sz_old, f_sz_old, ver, d_off_old, endian = struct.unpack_from(">IIIIB", data, 0)
    pos = 20
    if ver >= 22:
        meta_size, file_size, data_offset, unk = struct.unpack_from(">Iqqq", data, pos)
        pos += 28
    else:
        meta_size, file_size, data_offset = m_sz_old, f_sz_old, d_off_old
    assert endian == 0, "Big endian serialized file not supported"
    u_ver, pos = read_cstr(data, pos)
    target_platform = struct.unpack_from("<i", data, pos)[0]; pos += 4
    enable_type_tree = data[pos]; pos += 1

    def read_serialized_type(pos, is_ref_type=False):
        class_id = struct.unpack_from("<i", data, pos)[0]; pos += 4
        is_stripped = data[pos]; pos += 1
        script_type_index = struct.unpack_from("<h", data, pos)[0]; pos += 2
        script_id = None
        if (ver >= 17 and class_id == 114) or (not is_ref_type and class_id < 0) or (is_ref_type and script_type_index >= 0):
            script_id = data[pos:pos + 16]; pos += 16
        old_type_hash = data[pos:pos + 16]; pos += 16
        nodes = None
        ref_class_info = None
        if enable_type_tree:
            nodes, pos = read_type_tree_blob(data, pos, ver)
            if ver >= 21:
                if is_ref_type:
                    c_name, pos = read_cstr(data, pos)
                    ns_name, pos = read_cstr(data, pos)
                    asm_name, pos = read_cstr(data, pos)
                    ref_class_info = (c_name, ns_name, asm_name)
                else:
                    dep_count = struct.unpack_from("<i", data, pos)[0]; pos += 4 + dep_count * 4
        return {
            "class_id": class_id, "is_stripped": is_stripped,
            "script_type_index": script_type_index, "script_id": script_id,
            "old_type_hash": old_type_hash, "nodes": nodes, "ref_class_info": ref_class_info,
        }, pos

    type_count = struct.unpack_from("<i", data, pos)[0]; pos += 4
    types = []
    for _ in range(type_count):
        t, pos = read_serialized_type(pos, False)
        types.append(t)

    obj_count = struct.unpack_from("<i", data, pos)[0]; pos += 4
    objects = []
    for _ in range(obj_count):
        pos = (pos + 3) & ~3
        path_id, byte_start, byte_size, type_id = struct.unpack_from("<qQIi", data, pos)
        pos += 24
        objects.append({
            "path_id": path_id, "byte_start": byte_start, "byte_size": byte_size,
            "type_id": type_id, "class_id": types[type_id]["class_id"],
        })

    script_count = struct.unpack_from("<i", data, pos)[0]; pos += 4
    scripts = []
    for _ in range(script_count):
        local_file_idx = struct.unpack_from("<i", data, pos)[0]; pos += 4
        pos = (pos + 3) & ~3
        local_id = struct.unpack_from("<q", data, pos)[0]; pos += 8
        scripts.append((local_file_idx, local_id))

    ext_count = struct.unpack_from("<i", data, pos)[0]; pos += 4
    externals = []
    for _ in range(ext_count):
        _, pos = read_cstr(data, pos)
        guid = data[pos:pos + 16]; pos += 16
        ext_type = struct.unpack_from("<i", data, pos)[0]; pos += 4
        ext_path, pos = read_cstr(data, pos)
        externals.append((ext_path, guid, ext_type))

    return {
        "ver": ver, "u_ver": u_ver, "data_offset": data_offset,
        "enable_type_tree": enable_type_tree,
        "types": types, "objects": objects, "scripts": scripts, "externals": externals,
    }

def rebuild_serialized_file(raw: bytes, replacements: dict) -> bytes:
    m_sz_old, f_sz_old, ver, d_off_old, endian = struct.unpack_from(">IIIIB", raw, 0)
    assert ver == 22 and endian == 0
    meta_size, file_size, data_offset, unk = struct.unpack_from(">Iqqq", raw, 20)
    pos = 48
    _, pos = read_cstr(raw, pos)
    pos += 4
    enable_tt = raw[pos]; pos += 1

    tcnt = struct.unpack_from("<i", raw, pos)[0]; pos += 4
    for _ in range(tcnt):
        cid = struct.unpack_from("<i", raw, pos)[0]; pos += 4
        pos += 1
        pos += 2
        if cid == 114 or cid < 0:
            pos += 16
        pos += 16
        if enable_tt:
            _, pos = read_type_tree_blob(raw, pos, ver)
            dep_cnt = struct.unpack_from("<i", raw, pos)[0]; pos += 4 + dep_cnt * 4

    obj_count = struct.unpack_from("<i", raw, pos)[0]; pos += 4
    header_and_meta = bytearray(raw[:data_offset])

    obj_entries = []
    for _ in range(obj_count):
        pos = (pos + 3) & ~3
        pid, b_start, b_size, tid = struct.unpack_from("<qQIi", raw, pos)
        obj_entries.append((pos, pid, b_start, b_size, tid))
        pos += 24

    sorted_objs = sorted(obj_entries, key=lambda x: x[2])
    data_buf = bytearray()
    for idx, (entry_pos, pid, b_start, b_size, tid) in enumerate(sorted_objs):
        if idx > 0:
            align_mod = 16 if (b_start % 16 == 0) else 8
            pad = ((len(data_buf) + align_mod - 1) & ~(align_mod - 1)) - len(data_buf)
            if pad:
                data_buf.extend(b"\x00" * pad)
        new_start = len(data_buf)
        if pid in replacements:
            payload = replacements[pid]
        else:
            payload = raw[data_offset + b_start : data_offset + b_start + b_size]
        new_size = len(payload)
        data_buf.extend(payload)
        struct.pack_into("<qQIi", header_and_meta, entry_pos, pid, new_start, new_size, tid)

    new_file_size = data_offset + len(data_buf)
    struct.pack_into(">Iqqq", header_and_meta, 20, meta_size, new_file_size, data_offset, unk)
    return bytes(header_and_meta) + bytes(data_buf)

def read_typetree_value(buf: bytes, pos: int, nodes: list, idx: int = 0):
    node = nodes[idx]
    ntype = node["type"]
    tflags = node["type_flags"]
    meta = node["meta_flag"]
    align = (meta & 0x4000) != 0

    children = []
    cur = idx + 1
    while cur < len(nodes) and nodes[cur]["level"] > node["level"]:
        if nodes[cur]["level"] == node["level"] + 1:
            children.append(cur)
        cur += 1

    if ntype in ("bool", "UInt8", "SInt8", "char"):
        fmt = "<b" if ntype == "SInt8" else "<B"
        val = struct.unpack_from(fmt, buf, pos)[0]; pos += 1
    elif ntype in ("SInt16", "short"):
        val = struct.unpack_from("<h", buf, pos)[0]; pos += 2
    elif ntype in ("UInt16", "unsigned short"):
        val = struct.unpack_from("<H", buf, pos)[0]; pos += 2
    elif ntype in ("SInt32", "int"):
        val = struct.unpack_from("<i", buf, pos)[0]; pos += 4
    elif ntype in ("UInt32", "unsigned int", "Type*"):
        val = struct.unpack_from("<I", buf, pos)[0]; pos += 4
    elif ntype in ("SInt64", "long long"):
        val = struct.unpack_from("<q", buf, pos)[0]; pos += 8
    elif ntype in ("UInt64", "unsigned long long", "FileSize"):
        val = struct.unpack_from("<Q", buf, pos)[0]; pos += 8
    elif ntype == "float":
        val = struct.unpack_from("<f", buf, pos)[0]; pos += 4
    elif ntype == "double":
        val = struct.unpack_from("<d", buf, pos)[0]; pos += 8
    elif ntype == "string":
        ln = struct.unpack_from("<i", buf, pos)[0]; pos += 4
        val = buf[pos:pos + ln].decode("utf-8", errors="replace")
        pos += ln
        if align or (children and (nodes[children[0]]["meta_flag"] & 0x4000)):
            pos = (pos + 3) & ~3
            align = False
    elif ntype == "TypelessData":
        ln = struct.unpack_from("<i", buf, pos)[0]; pos += 4
        val = buf[pos:pos + ln]
        pos += ln
    elif ntype == "ManagedReferencesRegistry":
        raise StopIteration("ManagedReferencesRegistry")
    elif (tflags & 1) != 0:
        elem_idx = children[1]
        cnt = struct.unpack_from("<i", buf, pos)[0]; pos += 4
        val = []
        for _ in range(cnt):
            elem_val, pos = read_typetree_value(buf, pos, nodes, elem_idx)
            val.append(elem_val)
    elif len(children) == 1 and (nodes[children[0]]["type_flags"] & 1) != 0:
        val, pos = read_typetree_value(buf, pos, nodes, children[0])
    elif ntype == "pair" and len(children) == 2:
        k_val, pos = read_typetree_value(buf, pos, nodes, children[0])
        v_val, pos = read_typetree_value(buf, pos, nodes, children[1])
        val = [k_val, v_val]
    else:
        val = {}
        for ch_idx in children:
            ch_name = nodes[ch_idx]["name"]
            ch_val, pos = read_typetree_value(buf, pos, nodes, ch_idx)
            val[ch_name] = ch_val

    if align:
        pos = (pos + 3) & ~3
    return val, pos

def write_typetree_value(val, out: bytearray, nodes: list, idx: int = 0):
    node = nodes[idx]
    ntype = node["type"]
    tflags = node["type_flags"]
    meta = node["meta_flag"]
    align = (meta & 0x4000) != 0

    children = []
    cur = idx + 1
    while cur < len(nodes) and nodes[cur]["level"] > node["level"]:
        if nodes[cur]["level"] == node["level"] + 1:
            children.append(cur)
        cur += 1

    if ntype in ("bool", "UInt8", "SInt8", "char"):
        fmt = "<b" if ntype == "SInt8" else "<B"
        out.extend(struct.pack(fmt, val))
    elif ntype in ("SInt16", "short"):
        out.extend(struct.pack("<h", val))
    elif ntype in ("UInt16", "unsigned short"):
        out.extend(struct.pack("<H", val))
    elif ntype in ("SInt32", "int"):
        out.extend(struct.pack("<i", val))
    elif ntype in ("UInt32", "unsigned int", "Type*"):
        out.extend(struct.pack("<I", val))
    elif ntype in ("SInt64", "long long"):
        out.extend(struct.pack("<q", val))
    elif ntype in ("UInt64", "unsigned long long", "FileSize"):
        out.extend(struct.pack("<Q", val))
    elif ntype == "float":
        out.extend(struct.pack("<f", val))
    elif ntype == "double":
        out.extend(struct.pack("<d", val))
    elif ntype == "string":
        raw = val.encode("utf-8")
        out.extend(struct.pack("<i", len(raw)))
        out.extend(raw)
        if align or (children and (nodes[children[0]]["meta_flag"] & 0x4000)):
            pad = ((len(out) + 3) & ~3) - len(out)
            if pad: out.extend(b"\x00" * pad)
            align = False
    elif ntype == "TypelessData":
        out.extend(struct.pack("<i", len(val)))
        out.extend(val)
    elif (tflags & 1) != 0:
        elem_idx = children[1]
        out.extend(struct.pack("<i", len(val)))
        for item in val:
            write_typetree_value(item, out, nodes, elem_idx)
    elif len(children) == 1 and (nodes[children[0]]["type_flags"] & 1) != 0:
        write_typetree_value(val, out, nodes, children[0])
    elif ntype == "pair" and len(children) == 2:
        write_typetree_value(val[0], out, nodes, children[0])
        write_typetree_value(val[1], out, nodes, children[1])
    else:
        for ch_idx in children:
            ch_name = nodes[ch_idx]["name"]
            write_typetree_value(val[ch_name], out, nodes, ch_idx)

    if align:
        pad = ((len(out) + 3) & ~3) - len(out)
        if pad: out.extend(b"\x00" * pad)

def parse_i2(buf: bytes) -> dict:
    prefix = buf[:56]
    pos = 56
    tcnt = struct.unpack_from("<i", buf, pos)[0]; pos += 4
    terms = []
    for _ in range(tcnt):
        term, pos = read_aligned_str(buf, pos)
        ttype = struct.unpack_from("<i", buf, pos)[0]; pos += 4
        nl = struct.unpack_from("<i", buf, pos)[0]; pos += 4
        langs = []
        for _ in range(nl):
            s, pos = read_aligned_str(buf, pos)
            langs.append(s)
        nf = struct.unpack_from("<i", buf, pos)[0]; pos += 4
        flags = buf[pos:pos + nf]
        pos += (nf + 3) & ~3
        nt = struct.unpack_from("<i", buf, pos)[0]; pos += 4
        ltouch = []
        for _ in range(nt):
            s, pos = read_aligned_str(buf, pos)
            ltouch.append(s)
        terms.append({"term": term, "term_type": ttype, "langs": langs, "flags": flags, "langs_touch": ltouch})
    mid_ints = struct.unpack_from("<3i", buf, pos); pos += 12
    mcnt = struct.unpack_from("<i", buf, pos)[0]; pos += 4
    mlangs = []
    for _ in range(mcnt):
        ln, pos = read_aligned_str(buf, pos)
        lc, pos = read_aligned_str(buf, pos)
        lf = struct.unpack_from("<I", buf, pos)[0]; pos += 4
        mlangs.append({"name": ln, "code": lc, "flags": lf})
    suffix = buf[pos:]
    return {"prefix": prefix, "terms": terms, "mid_ints": mid_ints, "mlangs": mlangs, "suffix": suffix}

def serialize_i2(doc: dict) -> bytes:
    out = bytearray(doc["prefix"])
    out.extend(struct.pack("<i", len(doc["terms"])))
    for t in doc["terms"]:
        out.extend(write_aligned_str(t["term"]))
        out.extend(struct.pack("<i", t["term_type"]))
        out.extend(struct.pack("<i", len(t["langs"])))
        for s in t["langs"]:
            out.extend(write_aligned_str(s))
        fb = bytes(t["flags"])
        out.extend(struct.pack("<i", len(fb)))
        out.extend(fb)
        pad = ((len(fb) + 3) & ~3) - len(fb)
        if pad: out.extend(b"\x00" * pad)
        out.extend(struct.pack("<i", len(t["langs_touch"])))
        for s in t["langs_touch"]:
            out.extend(write_aligned_str(s))
    out.extend(struct.pack("<3i", *doc["mid_ints"]))
    out.extend(struct.pack("<i", len(doc["mlangs"])))
    for ml in doc["mlangs"]:
        out.extend(write_aligned_str(ml["name"]))
        out.extend(write_aligned_str(ml["code"]))
        out.extend(struct.pack("<I", ml["flags"]))
    out.extend(doc["suffix"])
    return bytes(out)

def parse_unityfs(bdata: bytes) -> dict:
    pos = 0
    sig, pos = read_cstr(bdata, pos)
    assert sig == "UnityFS", f"Unexpected bundle signature: {sig}"
    ver = struct.unpack_from(">I", bdata, pos)[0]; pos += 4
    pver, pos = read_cstr(bdata, pos)
    ever, pos = read_cstr(bdata, pos)
    size, ci_sz, ui_sz, flags = struct.unpack_from(">qIII", bdata, pos); pos += 20
    comp_type = flags & 0x3F
    info_at_end = (flags & 0x80) != 0
    pad_data_start = (flags & 0x200) != 0

    if info_at_end:
        info_raw = bdata[len(bdata) - ci_sz:]
        if ver >= 7:
            pos = (pos + 15) & ~15
    else:
        if ver >= 7:
            pos = (pos + 15) & ~15
        info_raw = bdata[pos:pos + ci_sz]
        pos += ci_sz
        if pad_data_start:
            pos = (pos + 15) & ~15

    info = info_raw if comp_type == 0 else lz4_decompress(info_raw, ui_sz)
    uncomp_hash = info[:16]
    ipos = 16
    bcnt = struct.unpack_from(">i", info, ipos)[0]; ipos += 4
    blocks = []
    for _ in range(bcnt):
        u, c, bf = struct.unpack_from(">IIH", info, ipos); ipos += 10
        blocks.append((u, c, bf))
    ncnt = struct.unpack_from(">i", info, ipos)[0]; ipos += 4
    nodes_meta = []
    for _ in range(ncnt):
        noff, nsz, nfl = struct.unpack_from(">qqI", info, ipos); ipos += 20
        npath, ipos = read_cstr(info, ipos)
        nodes_meta.append((noff, nsz, nfl, npath))

    stream_parts = []
    bpos = pos
    for u, c, bf in blocks:
        bcomp = bf & 0x3F
        chunk = bdata[bpos:bpos + c]
        bpos += c
        stream_parts.append(chunk if bcomp == 0 else lz4_decompress(chunk, u))
    full_stream = b"".join(stream_parts)

    nodes = [{"path": npath, "flags": nfl, "data": full_stream[noff:noff + nsz]} for noff, nsz, nfl, npath in nodes_meta]
    return {"ver": ver, "pver": pver, "ever": ever, "flags": flags, "hash": uncomp_hash, "nodes": nodes}

def rebuild_unityfs(bundle: dict) -> bytes:
    ver = bundle["ver"]
    pver = bundle["pver"]
    ever = bundle["ever"]
    out_flags = (bundle["flags"] & ~0xBF) | 0x242

    full_stream = b"".join(n["data"] for n in bundle["nodes"])
    block_size = 131072
    blocks_info = []
    compressed_blocks = []
    for off in range(0, len(full_stream), block_size):
        u_chunk = full_stream[off:off + block_size]
        u_len = len(u_chunk)
        c_chunk = lz4_compress(u_chunk)
        if len(c_chunk) >= u_len:
            blocks_info.append((u_len, u_len, 0))
            compressed_blocks.append(u_chunk)
        else:
            blocks_info.append((u_len, len(c_chunk), 2))
            compressed_blocks.append(c_chunk)

    info_buf = bytearray(bundle.get("hash", b"\x00" * 16))
    info_buf.extend(struct.pack(">i", len(blocks_info)))
    for u_len, c_len, bf in blocks_info:
        info_buf.extend(struct.pack(">IIH", u_len, c_len, bf))
    info_buf.extend(struct.pack(">i", len(bundle["nodes"])))
    cur_off = 0
    for n in bundle["nodes"]:
        nsz = len(n["data"])
        info_buf.extend(struct.pack(">qqI", cur_off, nsz, n["flags"]))
        info_buf.extend(n["path"].encode("utf-8") + b"\x00")
        cur_off += nsz

    ui_sz = len(info_buf)
    c_info = lz4_compress(bytes(info_buf))
    if len(c_info) >= ui_sz:
        c_info = bytes(info_buf)
        out_flags = (out_flags & ~0x3F) | 0
    ci_sz = len(c_info)

    hdr_prefix = bytearray()
    hdr_prefix.extend(b"UnityFS\x00")
    hdr_prefix.extend(struct.pack(">I", ver))
    hdr_prefix.extend(pver.encode("utf-8") + b"\x00")
    hdr_prefix.extend(ever.encode("utf-8") + b"\x00")
    size_pos = len(hdr_prefix)
    hdr_prefix.extend(struct.pack(">qIII", 0, ci_sz, ui_sz, out_flags))
    if ver >= 7:
        pad = ((len(hdr_prefix) + 15) & ~15) - len(hdr_prefix)
        if pad: hdr_prefix.extend(b"\x00" * pad)
    hdr_prefix.extend(c_info)
    if out_flags & 0x200:
        pad = ((len(hdr_prefix) + 15) & ~15) - len(hdr_prefix)
        if pad: hdr_prefix.extend(b"\x00" * pad)

    total_size = len(hdr_prefix) + sum(len(b) for b in compressed_blocks)
    struct.pack_into(">q", hdr_prefix, size_pos, total_size)
    return bytes(hdr_prefix) + b"".join(compressed_blocks)


def read_object_strict(buf: bytes, pos: int, nodes: list, byte_size: int):
    """严格解析：必须恰好消费完对象体（允许末尾 0~3 字节对齐填充），否则返回 None。

    没有 TypeTree 的文件里，用错类型树会"成功"解出垃圾数据；长度校验能把这类误判挡掉。
    """
    try:
        val, end = read_typetree_value(buf, pos, nodes, 0)
    except Exception:
        return None
    if end > pos + byte_size or (pos + byte_size) - end > 3:
        return None
    return val
