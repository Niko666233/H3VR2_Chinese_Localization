import struct, zipfile, re, json, os

APK = os.path.expanduser(r"~\AppData\Local\Venture\games\com.rustltd.h3vr2\200542\com.rustltd.h3vr2.apk")
z = zipfile.ZipFile(APK)
md = z.read("assets/bin/Data/Managed/Metadata/global-metadata.dat")

sanity, version = struct.unpack_from("<Ii", md, 0)
print(f"sanity={sanity:08x} version={version} size={len(md)}")

# 头里是成对的 (offset, size/count)
pairs = []
for i in range(2, 80):
    off, sz = struct.unpack_from("<ii", md, i * 8)
    if off == 0 and sz == 0:
        continue
    pairs.append((i, off, sz))
    if i > 12:
        break

# 找 stringLiteral / stringLiteralData
lit_off = lit_cnt = lit_data_off = lit_data_sz = None
names = ["sanity", "version", "stringLiteral", "stringLiteralData", "string", "events",
         "properties", "methods", "parameterDefaultValues", "fieldDefaultValues",
         "fieldAndParameterDefaultValueData", "fieldMarshaledSizes", "parameters",
         "fields", "genericParameters", "genericParameterConstraints", "genericContainers",
         "nestedTypes", "interfaces", "vtableMethods", "interfaceOffsets", "typeDefinitions",
         "images", "assemblies", "fieldRefs", "referencedAssemblies", "attributeData",
         "attributeDataRange", "unresolvedVirtualCall", "unresolvedVirtualCallParameterTypes",
         "unresolvedVirtualCallParameterRanges", "windowsRuntimeTypeNames", "windowsRuntimeStrings",
         "exportedTypeDefinitions"]
for idx, (i, off, sz) in enumerate(pairs):
    label = names[idx + 1] if idx + 1 < len(names) else f"pair{i}"
    print(f"  {label:42s} off={off:9d} size={sz:9d}")

# 按已知布局取：pairs[1] = stringLiteral, pairs[2] = stringLiteralData
lit_off, lit_cnt = pairs[1][1], pairs[1][2]
lit_data_off, lit_data_sz = pairs[2][1], pairs[2][2]
print(f"\nstringLiteral: off={lit_off} count={lit_cnt}  data off={lit_data_off} size={lit_data_sz}")

lits = []
for i in range(lit_cnt):
    ln, di = struct.unpack_from("<Ii", md, lit_off + i * 8)
    if 0 <= di and di + ln <= lit_data_sz:
        raw = md[lit_data_off + di: lit_data_off + di + ln]
        try:
            s = raw.decode("utf-8")
        except UnicodeDecodeError:
            continue
        lits.append((i, ln, di, s))
print("decoded literals:", len(lits))

BAD = re.compile(r"[<>{}\\]|::|\.dll|Version=|Unity|Newtonsoft|System\.|TMPro\.|Oculus|"
                 r"m_[A-Z]|k__Backing|<\w+>|[A-Za-z]\.[A-Za-z]|_[A-Z]{2,}|0x[0-9a-f]")
cands = [l for l in lits if 3 <= l[1] <= 120 and re.search(r"[A-Za-z]{2,}", l[3])
         and not BAD.search(l[3]) and not l[3].startswith("Library/")]
print("candidates:", len(cands))
json.dump([{"index": i, "len": ln, "data": di, "text": s} for i, ln, di, s in cands],
          open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "md_literals.json"), "w",
               encoding="utf-8"), ensure_ascii=False, indent=0)
for i, ln, di, s in cands[:60]:
    print(f"  [{i:4d}] {ln:3d} {s!r}")
