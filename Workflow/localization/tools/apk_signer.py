import os
import io
import zlib
import struct
import hashlib
import base64
import zipfile
import datetime
from cryptography import x509
from cryptography.x509.oid import NameOID
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa, padding
from cryptography.hazmat.primitives.serialization import pkcs7

APK_SIG_BLOCK_MAGIC = b"APK Sig Block 42"
APK_V2_BLOCK_ID = 0x7109871A
APK_V3_BLOCK_ID = 0xF05368C0
VERITY_PADDING_BLOCK_ID = 0x42726577
SIG_ALGO_RSA_PKCS1_V1_5_SHA256 = 0x0103
ATTR_V2_STRIPPING_PROTECTION = 0xBEEFF00D

def find_eocd(data: bytes) -> int:
    max_back = min(len(data), 65557)
    pos = data.rfind(b"PK\x05\x06", len(data) - max_back)
    if pos == -1:
        raise ValueError("EOCD not found")
    return pos

def compute_apk_v2_digest_sha256(before_sig: bytes, cd_bytes: bytes, eocd_bytes: bytes, sig_block_offset: int) -> bytes:
    eocd_mod = bytearray(eocd_bytes)
    struct.pack_into("<I", eocd_mod, 16, sig_block_offset)
    sections = [before_sig, cd_bytes, bytes(eocd_mod)]

    chunk_digests = []
    chunk_size = 1024 * 1024
    for sec in sections:
        for off in range(0, len(sec), chunk_size):
            chunk = sec[off:off + chunk_size]
            h = hashlib.sha256()
            h.update(b"\xa5")
            h.update(struct.pack("<I", len(chunk)))
            h.update(chunk)
            chunk_digests.append(h.digest())

    top = hashlib.sha256()
    top.update(b"\x5a")
    top.update(struct.pack("<I", len(chunk_digests)))
    for d in chunk_digests:
        top.update(d)
    return top.digest()

def read_len_prefixed(buf: bytes, pos: int):
    ln = struct.unpack_from("<I", buf, pos)[0]
    pos += 4
    return buf[pos:pos + ln], pos + ln

def write_len_prefixed(payload: bytes) -> bytes:
    return struct.pack("<I", len(payload)) + payload

def get_or_create_signing_key(key_dir: str):
    os.makedirs(key_dir, exist_ok=True)
    key_path = os.path.join(key_dir, "h3vr2_zh_signing_key.pem")
    cert_path = os.path.join(key_dir, "h3vr2_zh_signing_cert.pem")
    if os.path.exists(key_path) and os.path.exists(cert_path):
        priv_key = serialization.load_pem_private_key(open(key_path, "rb").read(), password=None)
        cert = x509.load_pem_x509_certificate(open(cert_path, "rb").read())
        return priv_key, cert

    priv_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    subject = issuer = x509.Name([
        x509.NameAttribute(NameOID.COUNTRY_NAME, "CN"),
        x509.NameAttribute(NameOID.ORGANIZATION_NAME, "H3VR2 Chinese Localization"),
        x509.NameAttribute(NameOID.COMMON_NAME, "H3VR2 zh-CN Release"),
    ])
    now = datetime.datetime.now(datetime.timezone.utc)
    cert = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(issuer)
        .public_key(priv_key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - datetime.timedelta(days=1))
        .not_valid_after(now + datetime.timedelta(days=365 * 25))
        .sign(priv_key, hashes.SHA256())
    )
    open(key_path, "wb").write(priv_key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    ))
    open(cert_path, "wb").write(cert.public_bytes(serialization.Encoding.PEM))
    return priv_key, cert

def wrap_70_lines(header_block: str) -> str:
    out_lines = []
    for line in header_block.split("\r\n"):
        bline = line.encode("utf-8")
        if len(bline) <= 70:
            out_lines.append(line)
        else:
            out_lines.append(bline[:70].decode("utf-8"))
            rest = bline[70:]
            while rest:
                out_lines.append(" " + rest[:69].decode("utf-8"))
                rest = rest[69:]
    return "\r\n".join(out_lines)

def build_jar_v1_signatures(entry_uncompressed_sha256: list, priv_key, cert):
    mf_main = "Manifest-Version: 1.0\r\nBuilt-By: Signflinger\r\nCreated-By: Android Gradle 8.0.0\r\n\r\n"
    mf_sections = []
    sf_sections = []
    for fname, sha_d in entry_uncompressed_sha256:
        b64 = base64.b64encode(sha_d).decode("ascii")
        sec = wrap_70_lines(f"Name: {fname}\r\nSHA-256-Digest: {b64}") + "\r\n\r\n"
        mf_sections.append(sec)
        sec_b64 = base64.b64encode(hashlib.sha256(sec.encode("utf-8")).digest()).decode("ascii")
        sf_sections.append(wrap_70_lines(f"Name: {fname}\r\nSHA-256-Digest: {sec_b64}") + "\r\n\r\n")

    manifest_bytes = (mf_main + "".join(mf_sections)).encode("utf-8")
    mf_full_b64 = base64.b64encode(hashlib.sha256(manifest_bytes).digest()).decode("ascii")
    mf_main_b64 = base64.b64encode(hashlib.sha256(mf_main.encode("utf-8")).digest()).decode("ascii")
    sf_header = (
        "Signature-Version: 1.0\r\n"
        "Created-By: 1.0 (Android)\r\n"
        f"SHA-256-Digest-Manifest: {mf_full_b64}\r\n"
        f"SHA-256-Digest-Manifest-Main-Attributes: {mf_main_b64}\r\n"
        "X-Android-APK-Signed: 2, 3\r\n\r\n"
    )
    sf_bytes = (sf_header + "".join(sf_sections)).encode("utf-8")
    rsa_bytes = (
        pkcs7.PKCS7SignatureBuilder()
        .set_data(sf_bytes)
        .add_signer(cert, priv_key, hashes.SHA256())
        .sign(serialization.Encoding.DER, [pkcs7.PKCS7Options.DetachedSignature, pkcs7.PKCS7Options.NoAttributes])
    )
    return manifest_bytes, sf_bytes, rsa_bytes

def is_jar_sig_file(name: str) -> bool:
    if not name.startswith("META-INF/"):
        return False
    sub = name[len("META-INF/"):]
    if "/" in sub:
        return False
    u = sub.upper()
    return u == "MANIFEST.MF" or u.endswith((".SF", ".RSA", ".DSA", ".EC"))

def build_and_sign_apk(orig_apk_path: str, out_apk_path: str, replaced_files: dict, key_dir: str):
    priv_key, cert = get_or_create_signing_key(key_dir)
    orig_bytes = open(orig_apk_path, "rb").read()
    zf = zipfile.ZipFile(io.BytesIO(orig_bytes), "r")

    body = bytearray()
    cd_records = []
    v1_digests = []

    def append_zip_entry(fname: str, comp_type: int, raw_comp_data: bytes, uncomp_size: int, crc32_val: int, sha256_uncomp: bytes, date_time=(1981, 1, 1, 1, 1, 2), external_attr=0):
        fn_bytes = fname.encode("utf-8")
        lfh_off = len(body)
        extra = b""
        if comp_type == 0:
            data_off_no_extra = lfh_off + 30 + len(fn_bytes)
            rem = data_off_no_extra % 4
            if rem != 0:
                extra = b"\x00" * (4 - rem)

        dos_date = ((date_time[0] - 1980) << 9) | (date_time[1] << 5) | date_time[2]
        dos_time = (date_time[3] << 11) | (date_time[4] << 5) | (date_time[5] // 2)
        flags = 0x0800
        ver_needed = 20 if comp_type == 8 else 10

        lfh = struct.pack(
            "<4sHHHHHIIIHH",
            b"PK\x03\x04", ver_needed, flags, comp_type, dos_time, dos_date,
            crc32_val & 0xFFFFFFFF, len(raw_comp_data), uncomp_size, len(fn_bytes), len(extra),
        )
        body.extend(lfh)
        body.extend(fn_bytes)
        body.extend(extra)
        if comp_type == 0:
            assert len(body) % 4 == 0
        body.extend(raw_comp_data)

        cdfh = struct.pack(
            "<4sHHHHHHIIIHHHHHII",
            b"PK\x01\x02", 20, ver_needed, flags, comp_type, dos_time, dos_date,
            crc32_val & 0xFFFFFFFF, len(raw_comp_data), uncomp_size, len(fn_bytes),
            0, 0, 0, 0, external_attr, lfh_off,
        ) + fn_bytes
        cd_records.append(cdfh)
        if sha256_uncomp is not None:
            v1_digests.append((fname, sha256_uncomp))

    seen = set()
    for zi in zf.infolist():
        fname = zi.filename
        if is_jar_sig_file(fname):
            continue
        seen.add(fname)
        if fname in replaced_files:
            new_uncomp, ctype = replaced_files[fname]
            crc_v = zlib.crc32(new_uncomp) & 0xFFFFFFFF
            sha_v = hashlib.sha256(new_uncomp).digest()
            if ctype == 0:
                comp_data = new_uncomp
            else:
                co = zlib.compressobj(6, zlib.DEFLATED, -15)
                comp_data = co.compress(new_uncomp) + co.flush()
            append_zip_entry(fname, ctype, comp_data, len(new_uncomp), crc_v, sha_v, zi.date_time, zi.external_attr)
        else:
            fn_len, ex_len = struct.unpack_from("<HH", orig_bytes, zi.header_offset + 26)
            data_off = zi.header_offset + 30 + fn_len + ex_len
            raw_comp = orig_bytes[data_off : data_off + zi.compress_size]
            uncomp_bytes = zf.read(fname) if zi.compress_type != 0 else raw_comp
            sha_v = hashlib.sha256(uncomp_bytes).digest()
            append_zip_entry(fname, zi.compress_type, raw_comp, zi.file_size, zi.CRC, sha_v, zi.date_time, zi.external_attr)

    mf_bytes, sf_bytes, rsa_bytes = build_jar_v1_signatures(v1_digests, priv_key, cert)
    for sig_fname, sig_uncomp in [("META-INF/CERT.SF", sf_bytes), ("META-INF/CERT.RSA", rsa_bytes), ("META-INF/MANIFEST.MF", mf_bytes)]:
        co = zlib.compressobj(6, zlib.DEFLATED, -15)
        comp_d = co.compress(sig_uncomp) + co.flush()
        crc_v = zlib.crc32(sig_uncomp) & 0xFFFFFFFF
        append_zip_entry(sig_fname, 8, comp_d, len(sig_uncomp), crc_v, None)

    before_sig = bytes(body)
    sig_block_off = len(before_sig)
    cd_bytes = b"".join(cd_records)
    eocd_placeholder = struct.pack(
        "<4sHHHHIIH",
        b"PK\x05\x06", 0, 0, len(cd_records), len(cd_records), len(cd_bytes), sig_block_off, 0,
    )

    apk_digest = compute_apk_v2_digest_sha256(before_sig, cd_bytes, eocd_placeholder, sig_block_off)
    cert_der = cert.public_bytes(serialization.Encoding.DER)
    pubkey_der = priv_key.public_key().public_bytes(
        serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo
    )
    digests_seq = write_len_prefixed(
        struct.pack("<I", SIG_ALGO_RSA_PKCS1_V1_5_SHA256) + write_len_prefixed(apk_digest)
    )
    certs_seq = write_len_prefixed(cert_der)

    v2_attr = write_len_prefixed(struct.pack("<II", ATTR_V2_STRIPPING_PROTECTION, 3))
    v2_signed_data = (
        write_len_prefixed(digests_seq)
        + write_len_prefixed(certs_seq)
        + write_len_prefixed(v2_attr)
        + b"\x00\x00\x00\x00"
    )
    v2_sig_bytes = priv_key.sign(v2_signed_data, padding.PKCS1v15(), hashes.SHA256())
    v2_sigs_seq = write_len_prefixed(
        struct.pack("<I", SIG_ALGO_RSA_PKCS1_V1_5_SHA256) + write_len_prefixed(v2_sig_bytes)
    )
    v2_signer = write_len_prefixed(v2_signed_data) + write_len_prefixed(v2_sigs_seq) + write_len_prefixed(pubkey_der)
    v2_block_val = write_len_prefixed(write_len_prefixed(v2_signer))

    min_sdk, max_sdk = 24, 0x7FFFFFFF
    v3_signed_data = (
        write_len_prefixed(digests_seq)
        + write_len_prefixed(certs_seq)
        + struct.pack("<II", min_sdk, max_sdk)
        + write_len_prefixed(b"")
    )
    v3_sig_bytes = priv_key.sign(v3_signed_data, padding.PKCS1v15(), hashes.SHA256())
    v3_sigs_seq = write_len_prefixed(
        struct.pack("<I", SIG_ALGO_RSA_PKCS1_V1_5_SHA256) + write_len_prefixed(v3_sig_bytes)
    )
    v3_signer = (
        write_len_prefixed(v3_signed_data)
        + struct.pack("<II", min_sdk, max_sdk)
        + write_len_prefixed(v3_sigs_seq)
        + write_len_prefixed(pubkey_der)
    )
    v3_block_val = write_len_prefixed(write_len_prefixed(v3_signer))

    def pack_pair(bid: int, bval: bytes) -> bytes:
        return struct.pack("<QI", 4 + len(bval), bid) + bval

    pairs = bytearray()
    pairs.extend(pack_pair(APK_V2_BLOCK_ID, v2_block_val))
    pairs.extend(pack_pair(APK_V3_BLOCK_ID, v3_block_val))

    base_total = 8 + len(pairs) + 8 + 16
    rem = (sig_block_off + base_total) % 4096
    if rem != 0:
        need = 4096 - rem
        if need < 12:
            need += 4096
        pairs.extend(pack_pair(VERITY_PADDING_BLOCK_ID, b"\x00" * (need - 12)))

    size_of_block = len(pairs) + 8 + 16
    sig_block = struct.pack("<Q", size_of_block) + bytes(pairs) + struct.pack("<Q", size_of_block) + APK_SIG_BLOCK_MAGIC
    new_cd_off = sig_block_off + len(sig_block)
    assert new_cd_off % 4096 == 0

    eocd_final = struct.pack(
        "<4sHHHHIIH",
        b"PK\x05\x06", 0, 0, len(cd_records), len(cd_records), len(cd_bytes), new_cd_off, 0,
    )
    with open(out_apk_path, "wb") as f:
        f.write(before_sig)
        f.write(sig_block)
        f.write(cd_bytes)
        f.write(eocd_final)

def verify_apk_v2_and_v3(apk_path: str):
    data = open(apk_path, "rb").read()
    eocd_off = find_eocd(data)
    cd_size, cd_off = struct.unpack_from("<II", data, eocd_off + 12)
    assert data[cd_off - 16 : cd_off] == APK_SIG_BLOCK_MAGIC
    size_of_block_2 = struct.unpack_from("<Q", data, cd_off - 24)[0]
    sig_block_off = cd_off - size_of_block_2 - 8
    size_of_block_1 = struct.unpack_from("<Q", data, sig_block_off)[0]
    assert size_of_block_1 == size_of_block_2

    pairs_end = cd_off - 24
    pos = sig_block_off + 8
    blocks = {}
    while pos < pairs_end:
        pair_len = struct.unpack_from("<Q", data, pos)[0]; pos += 8
        bid = struct.unpack_from("<I", data, pos)[0]
        blocks[bid] = data[pos + 4 : pos + pair_len]
        pos += pair_len

    actual_digest = compute_apk_v2_digest_sha256(data[:sig_block_off], data[cd_off : cd_off + cd_size], data[eocd_off:], sig_block_off)

    for bid, is_v3 in [(APK_V2_BLOCK_ID, False), (APK_V3_BLOCK_ID, True)]:
        assert bid in blocks, f"Missing sig block {hex(bid)}"
        signers_seq, _ = read_len_prefixed(blocks[bid], 0)
        signer_1, _ = read_len_prefixed(signers_seq, 0)
        spos = 0
        signed_data, spos = read_len_prefixed(signer_1, spos)
        if is_v3:
            spos += 8
        signatures_seq, spos = read_len_prefixed(signer_1, spos)
        pubkey_der, spos = read_len_prefixed(signer_1, spos)
        digests_seq, _ = read_len_prefixed(signed_data, 0)
        dig1, _ = read_len_prefixed(digests_seq, 0)
        expected_digest, _ = read_len_prefixed(dig1, 4)
        assert expected_digest == actual_digest
        sig1, _ = read_len_prefixed(signatures_seq, 0)
        sig_bytes, _ = read_len_prefixed(sig1, 4)
        serialization.load_der_public_key(pubkey_der).verify(sig_bytes, signed_data, padding.PKCS1v15(), hashes.SHA256())

    zf = zipfile.ZipFile(apk_path, "r")
    for zi in zf.infolist():
        if zi.compress_type == 0:
            fn_l, ex_l = struct.unpack_from("<HH", data, zi.header_offset + 26)
            doff = zi.header_offset + 30 + fn_l + ex_l
            assert doff % 4 == 0, f"Unaligned stored entry {zi.filename}"
    return True
