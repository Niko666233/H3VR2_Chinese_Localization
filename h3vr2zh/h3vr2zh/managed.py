"""管理引用（ManagedReferencesRegistry / TypelessData）里的字符串。

有一批对象（NPC 对话 `SosigNPCConversation.DialogNode`、部分设置与任务数据）把实际内容
放在 `references` 的 TypelessData 里——没有 TypeTree，字段级解析不了。但其中的字符串仍是
Unity 的 `int32 长度 + UTF-8` 形式，可以按长度前缀定位并就地替换（整体对象变长由
`rebuild_serialized_file` 负责重排）。

安全性：
  * 只接受 2..800 字节、可打印 UTF-8 的片段；
  * 必须能整段解码且通过 `looks_like_text`；
  * 替换时保留原有的 4 字节对齐填充（原串后面若是补零对齐，新串也补）；
  * 只处理解析失败（含 references）且体积 < 256 KB 的 MonoBehaviour。
"""
import struct

from .scan import looks_like_text
from .unity import read_typetree_value

MAX_OBJ = 256 * 1024


def read_fields_tolerant(buf, pos, nodes):
    """只读一级字段，遇到读不动的（ManagedReferencesRegistry 之类）就停下。

    返回 [(字段名, 字段起点, 值)]；起点指向字段数据本身（字符串就是 int32 长度前缀处）。
    """
    out = []
    root = nodes[0]
    children = []
    cur = 1
    while cur < len(nodes) and nodes[cur]["level"] > root["level"]:
        if nodes[cur]["level"] == root["level"] + 1:
            children.append(cur)
        cur += 1
    p = pos
    for c in children:
        start = p
        try:
            val, p = read_typetree_value(buf, p, nodes, c)
        except Exception:
            break
        out.append((nodes[c]["name"], start, val))
    return out


def patch_string_inplace(buf, field_off, old, new_text, same_len=False):
    """把 [field_off] 处的 Unity 字符串就地换成 new_text，**总长度不变**。

    只允许 ceil(新/4) == ceil(旧/4)，其余用空格补足到原来的对齐槽位。
    返回新的 bytes；不满足条件返回 None（调用方跳过，绝不改动对象尺寸）。
    """
    old_len = struct.unpack_from("<i", buf, field_off)[0]
    if old_len != len(old.encode("utf-8")):
        return None
    new = new_text.encode("utf-8")
    slot_old = (old_len + 3) & ~3
    # same_len：长度前缀保持不变，中文后面用空格补齐到原长度。
    # 这种写法绝不会挪动后续字段，任何字符串都安全（只是要求译文不超原长度）。
    if same_len:
        if len(new) > old_len or len(new) == 0:
            return None
        out = bytearray(buf)
        out[field_off:field_off + 4 + old_len] = (
            struct.pack("<i", old_len) + new + b" " * (old_len - len(new)))
        return bytes(out)
    if len(new) > slot_old:          # 只允许“变短或等长”，绝不越过原来的对齐槽位
        return None
    # 原串后面的对齐填充必须是 NUL：确认那几字节真的是填充而不是下一个字段
    pad = slot_old - old_len
    if pad and buf[field_off + 4 + old_len:field_off + 4 + slot_old] != b"\x00" * pad:
        return None
    out = bytearray(buf)
    payload = new + b" " * (slot_old - len(new))
    out[field_off:field_off + 4 + slot_old] = struct.pack("<i", len(new)) + payload
    return bytes(out)


def iter_strings(buf, start, end):
    """在 [start,end) 里按长度前缀扫描字符串，产出 (绝对偏移, 字符串)。"""
    p = start
    while p + 4 <= end:
        ln = struct.unpack_from("<i", buf, p)[0]
        if 2 <= ln <= 800 and p + 4 + ln <= end:
            chunk = buf[p + 4:p + 4 + ln]
            if all(32 <= b <= 126 or b >= 0x80 or b in (9, 10, 13) for b in chunk):
                try:
                    s = chunk.decode("utf-8")
                except UnicodeDecodeError:
                    s = None
                if s is not None and looks_like_text(s):
                    yield p, s
                p += 4 + ln
                continue
        p += 1


def _aligned(blob, off, ln):
    """原串后面是否有 4 字节对齐补零。"""
    end = off + 4 + ln
    pad = (-ln) % 4
    if pad and end + pad <= len(blob) and blob[end:end + pad] == b"\x00" * pad:
        return True
    return False


def apply(blob: bytes, mapping) -> tuple:
    """把 blob 里命中 mapping 的字符串替换成中文，返回 (新 blob, 替换次数)。"""
    if len(blob) > MAX_OBJ:
        return blob, 0
    hits = [(off, s) for off, s in iter_strings(blob, 0, len(blob)) if s.strip() in mapping]
    if not hits:
        return blob, 0
    buf = bytearray(blob)
    for off, s in reversed(hits):
        old_len = struct.unpack_from("<i", buf, off)[0]
        new = mapping[s.strip()].encode("utf-8")
        keep_pad = _aligned(buf, off, old_len)
        tail = b"\x00" * ((-len(new)) % 4) if keep_pad else b""
        buf[off:off + 4 + old_len] = struct.pack("<i", len(new)) + new + tail
    return bytes(buf), len(hits)