"""回归：坏字体文件不能拖垮字体列表 / GUI 启动。"""
import os
import shutil
import struct
import sys
import tempfile

ROOT = r"C:/Users/niko6/Desktop/Work/H3VR2_Chinese_Localization"
sys.path.insert(0, os.path.join(ROOT, "h3vr2zh"))
from h3vr2zh import font as fontmod  # noqa: E402

tmp = tempfile.mkdtemp(prefix="badfont_")
ok = True

# 1) 复刻玩家机器上的假 .ttf：4096 字节、表数量是个离谱的值
bad = os.path.join(tmp, "fake.ttf")
blob = bytearray(4096)
blob[0:4] = b"\x00\x01\x00\x00"
struct.pack_into(">H", blob, 4, 0x0F0F)      # 3861 个表 → 目录远超文件长度
with open(bad, "wb") as f:
    f.write(blob)

# 2) 再放几个更离谱的：空文件、全是 0xFF、只有 2 字节
open(os.path.join(tmp, "empty.ttf"), "wb").close()
with open(os.path.join(tmp, "ff.otf"), "wb") as f:
    f.write(b"\xff" * 5000)
with open(os.path.join(tmp, "tiny.ttc"), "wb") as f:
    f.write(b"ttcf")

# 3) 一份真的字体（随便借系统里的一个）
real = None
for name in ("simhei.ttf", "Deng.ttf", "msyh.ttc"):
    p = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts", name)
    if os.path.exists(p):
        real = p
        break
if real:
    shutil.copy2(real, os.path.join(tmp, os.path.basename(real)))

try:
    got = fontmod.list_system_fonts(only_cjk=False, dirs=[tmp])
    names = [g[0] for g in got]
    print("✓ 没有抛异常，扫到:", names)
    if real and not names:
        ok = False
        print("✗ 真字体没被认出来")
except Exception as e:
    ok = False
    print("✗ 仍然抛异常:", type(e).__name__, e)

# 4) 单独喂假字体给 _tables，必须返回 None 而不是抛错
data = open(bad, "rb").read()
print("_tables(假字体) =", fontmod._tables(data, 0))

# 5) GUI：字体枚举整体失败也要能开窗
import tkinter as tk
from h3vr2zh import gui as guimod

real_list = fontmod.list_system_fonts


def boom(*a, **k):
    raise struct.error("unpack_from requires a buffer of at least 4108 bytes")


fontmod.list_system_fonts = boom
root = tk.Tk()
root.withdraw()
try:
    app = guimod.App(root)
    root.update()
    print("✓ 字体枚举抛错时 GUI 仍能启动，字体下拉项数:", len(app.font_map))
    app.log.delete("1.0", "end")
    app.root.destroy()
except Exception as e:
    ok = False
    print("✗ GUI 仍然起不来:", type(e).__name__, e)
finally:
    fontmod.list_system_fonts = real_list

shutil.rmtree(tmp, ignore_errors=True)
print("结果:", "OK" if ok else "FAIL")
