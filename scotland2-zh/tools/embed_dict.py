"""把词表编进 .so（离线可用，不再依赖 /sdcard 上有没有 JSON）。

用法：python tools/embed_dict.py translations/zh-CN.json src/embedded_dict.cpp
"""
import json
import os
import sys


def main() -> int:
    src = sys.argv[1] if len(sys.argv) > 1 else "translations/zh-CN.json"
    dst = sys.argv[2] if len(sys.argv) > 2 else "src/embedded_dict.cpp"
    with open(src, encoding="utf-8") as f:
        data = json.load(f)
    # 只保留非空条目，按 key 排序保证可复现
    items = {k.strip(): v for k, v in data.items() if k.strip() and v}
    body = json.dumps(items, ensure_ascii=False, indent=0, sort_keys=True)
    if ")JSON" in body:
        raise SystemExit("词表里出现了 )JSON 分隔符，换一个分隔符")
    with open(dst, "w", encoding="utf-8") as f:
        f.write("// 自动生成，勿手改（tools/embed_dict.py）\n")
        f.write("#include \"embedded_dict.h\"\n\n")
        f.write("namespace embedded {\n")
        f.write("const char *const kDictJson = R\"JSON(")
        f.write(body)
        f.write(")JSON\";\n")
        f.write("}  // namespace embedded\n")
    print(f"写入 {dst}：{len(items)} 条 / {os.path.getsize(dst)} 字节")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())