"""极简 DER 编解码：只做 APK 签名需要的部分（不依赖 cryptography / pyasn1）。"""

OID_RSA = bytes.fromhex("2a864886f70d010101")          # 1.2.840.113549.1.1.1
OID_SHA256 = bytes.fromhex("608648016503040201")        # 2.16.840.1.101.3.4.2.1
OID_DATA = bytes.fromhex("2a864886f70d010701")          # 1.2.840.113549.1.7.1
OID_SIGNED_DATA = bytes.fromhex("2a864886f70d010702")   # 1.2.840.113549.1.7.2


def enc_len(n):
    if n < 0x80:
        return bytes([n])
    b = n.to_bytes((n.bit_length() + 7) // 8, "big")
    return bytes([0x80 | len(b)]) + b


def tlv(tag, content):
    return bytes([tag]) + enc_len(len(content)) + content


def seq(*parts):
    return tlv(0x30, b"".join(parts))


def setof(*parts):
    return tlv(0x31, b"".join(parts))


def integer(v):
    if v == 0:
        return tlv(0x02, b"\x00")
    b = v.to_bytes((v.bit_length() + 8) // 8, "big")
    return tlv(0x02, b)


def octet(b):
    return tlv(0x04, b)


def null():
    return tlv(0x05, b"")


def oid(raw):
    return tlv(0x06, raw)


def ctx(n, content, constructed=True):
    return tlv((0xA0 if constructed else 0x80) | n, content)


def alg_sha256():
    return seq(oid(OID_SHA256), null())


def alg_rsa():
    return seq(oid(OID_RSA), null())


# ------------------------------------------------------------------ 解码

class Node:
    __slots__ = ("tag", "raw", "value", "header_len")

    def __init__(self, tag, raw, value, header_len):
        self.tag, self.raw, self.value, self.header_len = tag, raw, value, header_len

    def __iter__(self):
        """拆序列内容为子节点。"""
        out, pos = [], 0
        while pos < len(self.value):
            n = Node.read(self.value, pos)
            out.append(n)
            pos += len(n.raw)
        return iter(out)

    @staticmethod
    def read(buf, pos=0):
        start = pos
        tag = buf[pos]; pos += 1
        ln = buf[pos]; pos += 1
        if ln & 0x80:
            nb = ln & 0x7F
            ln = int.from_bytes(buf[pos:pos + nb], "big")
            pos += nb
        header_len = pos - start
        value = buf[pos:pos + ln]
        raw = buf[start:pos + ln]
        return Node(tag, raw, value, header_len)


def parse(buf):
    return Node.read(buf, 0)


def _strip_int(b):
    return int.from_bytes(b, "big", signed=False)


def pem_to_der(pem_bytes):
    import base64
    text = pem_bytes.decode("ascii", "replace")
    label, body, out = None, [], {}
    for line in text.splitlines():
        if line.startswith("-----BEGIN "):
            label, body = line[11:].split("-----")[0].strip(), []
        elif line.startswith("-----END "):
            if label:
                out[label] = base64.b64decode("".join(body))
        elif label:
            body.append(line.strip())
    return out


def load_pkcs8_or_pkcs1(pem_bytes):
    """返回 (n, e, d, cert_der_bytes or None)。支持 PKCS#8 / PKCS#1 PEM。"""
    text = pem_bytes.decode("ascii", "replace")
    import base64
    blocks = {}
    label = None
    body = []
    for line in text.splitlines():
        if line.startswith("-----BEGIN "):
            label = line[11:].split("-----")[0].strip()
            body = []
        elif line.startswith("-----END "):
            blocks[label] = base64.b64decode("".join(body))
        elif label:
            body.append(line.strip())
    if "PRIVATE KEY" in blocks:                          # PKCS#8
        top = parse(blocks["PRIVATE KEY"])
        items = list(top)
        inner = items[2] if len(items) >= 3 else items[-1]
        der = inner.value if inner.tag == 0x04 else blocks["PRIVATE KEY"]
    elif "RSA PRIVATE KEY" in blocks:                    # PKCS#1
        der = blocks["RSA PRIVATE KEY"]
    else:
        raise ValueError("不认识的私钥格式")

    top = parse(der)
    ints = [int.from_bytes(it.value, "big") for it in list(top) if it.tag == 0x02]
    if len(ints) < 4:
        raise ValueError("RSA 私钥字段不足")
    n, e, d = ints[1], ints[2], ints[3]
    return n, e, d


def cert_parts(cert_der):
    """从证书 DER 取出 (serial_int, issuer_raw, spki_n, spki_e)。"""
    cert = parse(cert_der)
    tbs = list(cert)[0]
    fields = list(tbs)
    i = 0
    if fields[0].tag == 0xA0:      # [0] version
        i = 1
    serial = _strip_int(fields[i].value)
    issuer = fields[i + 2].raw    # 顺序：serial, sigAlg, issuer, validity, subject, spki
    spki = fields[i + 5]
    spki_items = list(spki)
    n = e = None
    for it in spki_items:
        if it.tag == 0x03:        # BIT STRING
            body = it.value[1:]   # 跳过 unused bits
            rs = list(parse(body))
            n = int.from_bytes(rs[0].value, "big")
            e = int.from_bytes(rs[1].value, "big")
    return serial, issuer, n, e
