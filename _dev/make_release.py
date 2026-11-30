"""打发布包：dist/H3VR2-简体中文补丁工具-<版本>.zip

只打包玩家/维护者真正需要的东西：
  h3vr2zh/            工具本体（代码 + data/ + 启动.bat + README）
  scotland2-zh/       预编译 .so、外置词表、源码（透明起见，但不含第三方库）
  README.md / CHANGELOG.md / LICENSE*.txt

不带：out/、work/、ApkBackup/、字体缓存、build-cmake、third_party。

用法：python _dev/make_release.py [版本号]
"""
import os
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VERSION = sys.argv[1] if len(sys.argv) > 1 else "0.1.0"
OUT = os.path.join(ROOT, "dist", f"H3VR2-简体中文补丁工具-{VERSION}.zip")

INCLUDE_DIRS = ["h3vr2zh", "scotland2-zh"]
# 任何一层目录名命中这些就整棵跳过（out/ 里是 2.6GB 的游戏数据包）
SKIP_DIRS = {"__pycache__", "out", "build", "build-cmake", "third_party", "dist",
             ".cache", "custom", ".git", "work"}
# build/ 整棵跳过，但运行时层的两个 .so 必须带上（工具只认这一份，不再有 prebuilt/）
INCLUDE_PATHS = ["scotland2-zh/build/libh3vr2zh.so",
                 "scotland2-zh/build/proxy/libmain.so"]
INCLUDE_FILES = ["README.md", "CHANGELOG.md", ".gitignore", "启动.bat", "start.bat"]

# 体积大 / 与运行无关的文件，逐个排除
SKIP_EXT = {".pyc", ".pyo", ".zip", ".lib", ".a", ".o"}
SKIP_NAMES = {".cache", "custom", "__pycache__"}


def keep(rel, name):
    if name in SKIP_NAMES:
        return False
    if name == "config.json":      # 玩家本机配置（adb 路径），绝不能跟着包走
        return False
    if os.path.splitext(name)[1].lower() in SKIP_EXT:
        return False
    if rel.endswith(".dict_stamp"):
        return False
    return True


def main():
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    n = 0
    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for d in INCLUDE_DIRS:
            base = os.path.join(ROOT, d)
            for cur, dirs, files in os.walk(base):
                dirs[:] = [x for x in dirs if x not in SKIP_DIRS]
                rel_dir = os.path.relpath(cur, ROOT)
                for f in sorted(files):
                    rel = os.path.join(rel_dir, f).replace("\\", "/")
                    if not keep(rel, f):
                        continue
                    zf.write(os.path.join(cur, f), rel)
                    n += 1
        for f in INCLUDE_PATHS:
            src = os.path.join(ROOT, f)
            if not os.path.exists(src):
                raise SystemExit(f"缺少发布必需文件：{f}")
            zf.write(src, f.replace("\\", "/"))
            n += 1
        for f in INCLUDE_FILES:
            src = os.path.join(ROOT, f)
            if os.path.exists(src):
                zf.write(src, f)
                n += 1
    size = os.path.getsize(OUT)
    print(f"✓ {OUT}")
    print(f"  {n} 个文件，{size:,} 字节（{size / 1048576:.1f} MB）")


if __name__ == "__main__":
    main()