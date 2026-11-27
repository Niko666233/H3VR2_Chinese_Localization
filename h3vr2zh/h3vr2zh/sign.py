"""APK 重打包与签名：JAR v1 + APK Signature Scheme v2 + v3 + 4096B Verity 对齐。

纯 Python（hashlib + zlib + 自写 RSA/DER），玩家机器上不需要 pip 任何东西。
"""
import io
import os
import zlib
import struct
import base64
import hashlib
import zipfile
import hmac
from . import der

APK_SIG_BLOCK_MAGIC = b"APK Sig Block 42"
APK_V2_BLOCK_ID = 0x7109871A
APK_V3_BLOCK_ID = 0xF05368C0
VERITY_PADDING_BLOCK_ID = 0x42726577
SIG_ALGO_RSA_PKCS1_V1_5_SHA256 = 0x0103
ATTR_V2_STRIPPING_PROTECTION = 0xBEEFF00D

DIGEST_INFO_SHA256 = bytes.fromhex("3031300d060960864801650304020105000420")


# ------------------------------------------------------------------ RSA

class RsaKey:
    def __init__(self, n, e, d, cert_der):
        self.n, self.e, self.d, self.cert_der = n, e, d, cert_der

    @property
    def k(self):
        return (self.n.bit_length() + 7) // 8

    def sign(self, data_bytes):
        digest = hashlib.sha256(data_bytes).digest()
        t = DIGEST_INFO_SHA256 + digest
        em = b"\x00\x01" + b"\xff" * (self.k - len(t) - 3) + b"\x00" + t
        m = int.from_bytes(em, "big")
        return pow(m, self.d, self.n).to_bytes(self.k, "big")


def load_key(key_dir):
    key_p = os.path.join(key_dir, "signing_key.pem")
    cert_p = os.path.join(key_dir, "signing_cert.pem")
    if not (os.path.exists(key_p) and os.path.exists(cert_p)):
        alt_key = os.path.join(key_dir, "h3vr2_zh_signing_key.pem")
        alt_cert = os.path.join(key_dir, "h3vr2_zh_signing_cert.pem")
        if os.path.exists(alt_key) and os.path.exists(alt_cert):
            key_p, cert_p = alt_key, alt_cert
        else:
            raise FileNotFoundError(f"缺少签名密钥：{key_p} / {cert_p}")
    n, e, d = der.load_pkcs8_or_pkcs1(open(key_p, "rb").read())
    blobs = der.pem_to_der(open(cert_p, "rb").read())
    cert_der = blobs["CERTIFICATE"]
    return RsaKey(n, e, d, cert_der)


def rsa_verify(pub_n, pub_e, sig, data_bytes):
    digest = hashlib.sha256(data_bytes).digest()
    t = DIGEST_INFO_SHA256 + digest
    k = (pub_n.bit_length() + 7) // 8
    em = b"\x00\x01" + b"\xff" * (k - len(t) - 3) + b"\x00" + t
    return pow(int.from_bytes(sig, "big"), pub_e, pub_n).to_bytes(k, "big") == em


# ------------------------------------------------------------------ PKCS#7

def build_pkcs7(key, content_bytes):
    serial, issuer, _, _ = der.cert_parts(key.cert_der)
    sig = key.sign(content_bytes)
    signer_info = der.seq(
        der.integer(1),
        der.seq(issuer, der.integer(serial)),
        der.alg_sha256(),
        der.alg_rsa(),
        der.octet(sig),
    )
    signed_data = der.seq(
        der.integer(1),
        der.setof(der.alg_sha256()),
        der.seq(der.oid(der.OID_DATA)),
        der.ctx(0, key.cert_der),
        der.setof(signer_info),
    )
    return der.seq(der.oid(der.OID_SIGNED_DATA), der.ctx(0, signed_data))


# ------------------------------------------------------------------ ZIP

def _wrap70(text):
    out = []
    for line in text.split("\r\n"):
        raw = line.encode("utf-8")
        if len(raw) <= 70:
            out.append(line)
            continue
        out.append(raw[:70].decode("utf-8", "ignore"))
        rest = raw[70:]
        while rest:
            out.append(" " + rest[:69].decode("utf-8", "ignore"))
            rest = rest[69:]
    return "\r\n".join(out)


def is_jar_sig_file(name):
    if not name.startswith("META-INF/"):
        return False
    sub = name[len("META-INF/"):]
    if "/" in sub:
        return False
    u = sub.upper()
    return u == "MANIFEST.MF" or u.endswith((".SF", ".RSA", ".DSA", ".EC"))


def _v2_digest(before_sig, cd_bytes, eocd_bytes):
    eocd_mod = bytearray(eocd_bytes)
    struct.pack_into("<I", eocd_mod, 16, len(before_sig))
    digests = []
    for sec in (before_sig, cd_bytes, bytes(eocd_mod)):
        for off in range(0, len(sec), 1024 * 1024):
            chunk = sec[off:off + 1024 * 1024]
            h = hashlib.sha256()
            h.update(b"\xa5")
            h.update(struct.pack("<I", len(chunk)))
            h.update(chunk)
            digests.append(h.digest())
    top = hashlib.sha256()
    top.update(b"\x5a")
    top.update(struct.pack("<I", len(digests)))
    for c in digests:
        top.update(c)
    return top.digest()


def _lp(b):
    return struct.pack("<I", len(b)) + b


def build_and_sign_apk(orig_apk, out_apk, replaced, key_dir):
    """replaced: {zip 内路径: 未压缩字节}（压缩方式沿用原条目）。"""
    key = load_key(key_dir)
    orig = open(orig_apk, "rb").read()
    zf = zipfile.ZipFile(io.BytesIO(orig), "r")

    body = bytearray()
    cd_records = []
    v1_digests = []

    def add_entry(fname, comp_type, comp_data, uncomp_size, crc, sha256_uncomp,
                  date_time, external_attr):
        fn = fname.encode("utf-8")
        lfh_off = len(body)
        extra = b""
        if comp_type == 0:
            data_off = lfh_off + 30 + len(fn)
            rem = data_off % 4
            if rem:
                extra = b"\x00" * (4 - rem)
        dos_date = ((date_time[0] - 1980) << 9) | (date_time[1] << 5) | date_time[2]
        dos_time = (date_time[3] << 11) | (date_time[4] << 5) | (date_time[5] // 2)
        flags = 0x0800
        ver_needed = 20 if comp_type == 8 else 10
        body.extend(struct.pack("<4sHHHHHIIIHH", b"PK\x03\x04", ver_needed, flags, comp_type,
                                dos_time, dos_date, crc & 0xFFFFFFFF, len(comp_data),
                                uncomp_size, len(fn), len(extra)))
        body.extend(fn)
        body.extend(extra)
        if comp_type == 0:
            assert len(body) % 4 == 0
        body.extend(comp_data)
        cd_records.append(struct.pack("<4sHHHHHHIIIHHHHHII", b"PK\x01\x02", 20, ver_needed, flags,
                                      comp_type, dos_time, dos_date, crc & 0xFFFFFFFF,
                                      len(comp_data), uncomp_size, len(fn), 0, 0, 0, 0,
                                      external_attr, lfh_off) + fn)
        if sha256_uncomp is not None:
            v1_digests.append((fname, sha256_uncomp))

    for zi in zf.infolist():
        name = zi.filename
        if is_jar_sig_file(name):
            continue
        if name in replaced:
            data = replaced[name]
            crc = zlib.crc32(data) & 0xFFFFFFFF
            sha = hashlib.sha256(data).digest()
            if zi.compress_type == 0:
                comp = data
                ctype = 0
            else:
                co = zlib.compressobj(6, zlib.DEFLATED, -15)
                comp = co.compress(data) + co.flush()
                ctype = 8
            add_entry(name, ctype, comp, len(data), crc, sha, zi.date_time, zi.external_attr)
        else:
            fn_len, ex_len = struct.unpack_from("<HH", orig, zi.header_offset + 26)
            data_off = zi.header_offset + 30 + fn_len + ex_len
            raw_comp = orig[data_off:data_off + zi.compress_size]
            if zi.compress_type == 0:
                uncomp = raw_comp
            else:
                uncomp = zf.read(name)
            add_entry(name, zi.compress_type, raw_comp, zi.file_size, zi.CRC,
                      hashlib.sha256(uncomp).digest(), zi.date_time, zi.external_attr)

    # 新增条目（原 APK 里没有的，例如运行时层的 libmain_orig.so / libh3vr2zh.so）
    existing = {zi.filename for zi in zf.infolist()}
    for name, data in replaced.items():
        if name in existing:
            continue
        co = zlib.compressobj(6, zlib.DEFLATED, -15)
        comp = co.compress(data) + co.flush()
        add_entry(name, 8, comp, len(data), zlib.crc32(data) & 0xFFFFFFFF,
                  hashlib.sha256(data).digest(), (2024, 1, 1, 0, 0, 0), 0)


    # ---- JAR v1
    mf_main = "Manifest-Version: 1.0\r\nBuilt-By: H3VR2-zh\r\nCreated-By: H3VR2 zh-CN patcher\r\n\r\n"
    mf_sections, sf_sections = [], []
    for fname, sha in v1_digests:
        sec = _wrap70(f"Name: {fname}\r\nSHA-256-Digest: {base64.b64encode(sha).decode()}") + "\r\n\r\n"
        mf_sections.append(sec)
        sec_digest = base64.b64encode(hashlib.sha256(sec.encode("utf-8")).digest()).decode()
        sf_sections.append(_wrap70(f"Name: {fname}\r\nSHA-256-Digest: {sec_digest}") + "\r\n\r\n")
    mf_bytes = (mf_main + "".join(mf_sections)).encode("utf-8")
    sf_header = (
        "Signature-Version: 1.0\r\n"
        "Created-By: H3VR2 zh-CN patcher\r\n"
        f"SHA-256-Digest-Manifest: {base64.b64encode(hashlib.sha256(mf_bytes).digest()).decode()}\r\n"
        f"SHA-256-Digest-Manifest-Main-Attributes: "
        f"{base64.b64encode(hashlib.sha256(mf_main.encode()).digest()).decode()}\r\n"
        "X-Android-APK-Signed: 2, 3\r\n\r\n"
    )
    sf_bytes = (sf_header + "".join(sf_sections)).encode("utf-8")
    rsa_bytes = build_pkcs7(key, sf_bytes)
    for fname, data in (("META-INF/CERT.SF", sf_bytes), ("META-INF/CERT.RSA", rsa_bytes),
                        ("META-INF/MANIFEST.MF", mf_bytes)):
        co = zlib.compressobj(6, zlib.DEFLATED, -15)
        comp = co.compress(data) + co.flush()
        add_entry(fname, 8, comp, len(data), zlib.crc32(data) & 0xFFFFFFFF, None,
                  (1981, 1, 1, 1, 1, 2), 0)

    before_sig = bytes(body)
    sig_block_off = len(before_sig)
    cd_bytes = b"".join(cd_records)
    eocd_placeholder = struct.pack("<4sHHHHIIH", b"PK\x05\x06", 0, 0, len(cd_records),
                                   len(cd_records), len(cd_bytes), sig_block_off, 0)
    apk_digest = _v2_digest(before_sig, cd_bytes, eocd_placeholder)

    cert_der = key.cert_der
    pubkey_der = _spki_from_cert(cert_der)
    digests_seq = _lp(struct.pack("<I", SIG_ALGO_RSA_PKCS1_V1_5_SHA256) + _lp(apk_digest))
    certs_seq = _lp(cert_der)

    v2_attr = _lp(struct.pack("<II", ATTR_V2_STRIPPING_PROTECTION, 3))
    v2_signed = _lp(digests_seq) + _lp(certs_seq) + _lp(v2_attr) + b"\x00\x00\x00\x00"
    v2_sig = key.sign(v2_signed)
    v2_sigs = _lp(struct.pack("<I", SIG_ALGO_RSA_PKCS1_V1_5_SHA256) + _lp(v2_sig))
    v2_signer = _lp(v2_signed) + _lp(v2_sigs) + _lp(pubkey_der)
    v2_val = _lp(_lp(v2_signer))

    min_sdk, max_sdk = 24, 0x7FFFFFFF
    v3_signed = (_lp(digests_seq) + _lp(certs_seq) + struct.pack("<II", min_sdk, max_sdk) + _lp(b""))
    v3_sig = key.sign(v3_signed)
    v3_sigs = _lp(struct.pack("<I", SIG_ALGO_RSA_PKCS1_V1_5_SHA256) + _lp(v3_sig))
    v3_signer = _lp(v3_signed) + struct.pack("<II", min_sdk, max_sdk) + _lp(v3_sigs) + _lp(pubkey_der)
    v3_val = _lp(_lp(v3_signer))

    def pair(bid, val):
        return struct.pack("<QI", 4 + len(val), bid) + val

    pairs = bytearray()
    pairs.extend(pair(APK_V2_BLOCK_ID, v2_val))
    pairs.extend(pair(APK_V3_BLOCK_ID, v3_val))
    base_total = 8 + len(pairs) + 8 + 16
    rem = (sig_block_off + base_total) % 4096
    if rem:
        need = 4096 - rem
        if need < 12:
            need += 4096
        pairs.extend(pair(VERITY_PADDING_BLOCK_ID, b"\x00" * (need - 12)))
    size_of_block = len(pairs) + 8 + 16
    sig_block = struct.pack("<Q", size_of_block) + bytes(pairs) + struct.pack("<Q", size_of_block) + APK_SIG_BLOCK_MAGIC
    new_cd_off = sig_block_off + len(sig_block)
    assert new_cd_off % 4096 == 0
    eocd = struct.pack("<4sHHHHIIH", b"PK\x05\x06", 0, 0, len(cd_records), len(cd_records),
                       len(cd_bytes), new_cd_off, 0)
    with open(out_apk, "wb") as f:
        f.write(before_sig)
        f.write(sig_block)
        f.write(cd_bytes)
        f.write(eocd)
    return out_apk


def _spki_from_cert(cert_der):
    tbs = list(der.parse(cert_der))[0]
    fields = list(tbs)
    i = 1 if fields[0].tag == 0xA0 else 0
    spki = fields[i + 5]
    return spki.raw


# ------------------------------------------------------------------ 校验

def _read_lp(buf, pos):
    ln = struct.unpack_from("<I", buf, pos)[0]
    return buf[pos + 4:pos + 4 + ln], pos + 4 + ln


def verify_apk(apk_path, verbose=False):
    data = open(apk_path, "rb").read()
    max_back = min(len(data), 65557)
    eocd_off = data.rfind(b"PK\x05\x06", len(data) - max_back)
    assert eocd_off != -1, "EOCD 找不到"
    cd_size, cd_off = struct.unpack_from("<II", data, eocd_off + 12)
    assert data[cd_off - 16:cd_off] == APK_SIG_BLOCK_MAGIC, "缺少 APK 签名块"
    block_size = struct.unpack_from("<Q", data, cd_off - 24)[0]
    sig_block_off = cd_off - block_size - 8
    assert struct.unpack_from("<Q", data, sig_block_off)[0] == block_size

    pos = sig_block_off + 8
    end = cd_off - 24
    blocks = {}
    while pos < end:
        plen = struct.unpack_from("<Q", data, pos)[0]
        bid = struct.unpack_from("<I", data, pos + 8)[0]
        blocks[bid] = data[pos + 12:pos + 8 + plen]
        pos += 8 + plen

    actual = _v2_digest(data[:sig_block_off], data[cd_off:cd_off + cd_size], data[eocd_off:])
    for bid, is_v3 in ((APK_V2_BLOCK_ID, False), (APK_V3_BLOCK_ID, True)):
        assert bid in blocks, f"缺少签名块 {bid:#x}"
        signers, _ = _read_lp(blocks[bid], 0)
        signer, _ = _read_lp(signers, 0)
        spos = 0
        signed_data, spos = _read_lp(signer, spos)
        if is_v3:
            spos += 8
        sigs, spos = _read_lp(signer, spos)
        pubkey, spos = _read_lp(signer, spos)
        digests, _ = _read_lp(signed_data, 0)
        d1, _ = _read_lp(digests, 0)
        expected, _ = _read_lp(d1, 4)
        assert expected == actual, f"v2/v3 摘要不一致 ({bid:#x})"
        s1, _ = _read_lp(sigs, 0)
        sig, _ = _read_lp(s1, 4)
        rsa = list(der.parse(pubkey))
        n = e = None
        for it in list(rsa):
            if it.tag == 0x03:
                rs = list(der.parse(it.value[1:]))
                n = int.from_bytes(rs[0].value, "big")
                e = int.from_bytes(rs[1].value, "big")
        assert n and e, "公钥解析失败"
        assert rsa_verify(n, e, sig, signed_data), f"v2/v3 签名验签失败 ({bid:#x})"

    zf = zipfile.ZipFile(apk_path, "r")
    bad = zf.testzip()
    assert bad is None, f"zip 损坏: {bad}"
    for zi in zf.infolist():
        if zi.compress_type == 0:
            fn_l, ex_l = struct.unpack_from("<HH", data, zi.header_offset + 26)
            doff = zi.header_offset + 30 + fn_l + ex_l
            assert doff % 4 == 0, f"未对齐条目 {zi.filename}"
    if verbose:
        print(f"  ✓ v2+v3 签名验签通过，{len(zf.infolist())} 个条目，CRC 全部正确")
    return True


def verify_v1(apk_path):
    """用自写 PKCS#7 的证书公钥复核 CERT.RSA 对 CERT.SF 的签名。"""
    with zipfile.ZipFile(apk_path) as zf:
        sf = zf.read("META-INF/CERT.SF")
        pk = zf.read("META-INF/CERT.RSA")
        mf = zf.read("META-INF/MANIFEST.MF")
    ci = der.parse(pk)
    parts = list(ci)
    sd = list(list(parts[1])[0])
    certs = sd[3]
    cert_der = list(certs)[0].raw
    signer_infos = sd[4]
    si = list(list(signer_infos)[0])
    sig = si[-1].value
    cert = der.parse(cert_der)
    tbs = list(cert)[0]
    f = list(tbs)
    i = 1 if f[0].tag == 0xA0 else 0
    spki = list(f[i + 5])
    n = e = None
    for it in spki:
        if it.tag == 0x03:
            rs = list(der.parse(it.value[1:]))
            n = int.from_bytes(rs[0].value, "big")
            e = int.from_bytes(rs[1].value, "big")
    assert rsa_verify(n, e, sig, sf), "v1 签名验签失败"
    # MANIFEST 摘要一致性
    hdr = sf.split(b"\r\n\r\n", 1)[0].decode()
    mf_digest = None
    for line in hdr.split("\r\n"):
        if line.startswith("SHA-256-Digest-Manifest:"):
            mf_digest = base64.b64decode(line.split(":", 1)[1].strip())
    assert mf_digest == hashlib.sha256(mf).digest(), "MANIFEST 摘要不一致"
    return True
