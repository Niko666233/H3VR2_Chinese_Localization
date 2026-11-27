"""QA：对比原版与汉化版 APK 的 resources.assets，确认只有预期对象变了。"""
import sys, zipfile, struct
sys.path.insert(0, r"C:\Users\niko6\Desktop\Work\H3VR2_Chinese_Localization\h3vr2zh")
from h3vr2zh.unity import parse_unityfs, parse_serialized_file

APK_OLD = r"C:\Users\niko6\Desktop\Work\H3VR2_Chinese_Localization\ApkBackup\com.rustltd.h3vr2.apk"
APK_NEW = r"C:\Users\niko6\Desktop\Work\H3VR2_Chinese_Localization\h3vr2zh\out\Hot Dogs, Horseshoes Hand Grenades 2_zh-CN.apk"

def res_of(path):
    with zipfile.ZipFile(path) as z:
        du = parse_unityfs(z.read("assets/bin/Data/data.unity3d"))
    return {n["path"]: n["data"] for n in du["nodes"]}

a = res_of(APK_OLD)
b = res_of(APK_NEW)
print("节点:", sorted(a) == sorted(b), len(a), len(b))
for k in a:
    if k.endswith(".resS"):
        same = a[k] == b[k]
        print(f"  {k}: {'相同' if same else '不同!'}")
        continue
    sf_a = parse_serialized_file(a[k])
    sf_b = parse_serialized_file(b[k])
    oa = {o["path_id"]: o for o in sf_a["objects"]}
    ob = {o["path_id"]: o for o in sf_b["objects"]}
    if set(oa) != set(ob):
        print(f"  {k}: 对象集合不同! +{list(set(ob)-set(oa))[:5]} -{list(set(oa)-set(ob))[:5]}")
        continue
    diff = []
    for pid in oa:
        pa, sa = sf_a["data_offset"] + oa[pid]["byte_start"], oa[pid]["byte_size"]
        pb, sb = sf_b["data_offset"] + ob[pid]["byte_start"], ob[pid]["byte_size"]
        if sa != sb or a[k][pa:pa + sa] != b[k][pb:pb + sb]:
            diff.append((pid, oa[pid]["class_id"], sa, sb))
    # 数据区无重叠检查
    starts = sorted((o["byte_start"], o["byte_start"] + o["byte_size"]) for o in sf_b["objects"])
    overlap = [starts[i] for i in range(1, len(starts)) if starts[i][0] < starts[i - 1][1]]
    print(f"  {k}: 对象 {len(oa)}，变化 {len(diff)}，重叠 {len(overlap)}")
    if diff:
        cls = {}
        for pid, cid, sa, sb in diff:
            cls[cid] = cls.get(cid, 0) + 1
        print("     变化对象的类:", cls, " 示例:", diff[:4])
