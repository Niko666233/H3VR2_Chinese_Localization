"""GUI 三个来源分支的无设备模拟测试（monkeypatch 对话框，不弹窗）。"""
import os
import sys
import tempfile
import tkinter as tk
from tkinter import filedialog, messagebox

ROOT = r"C:/Users/niko6/Desktop/Work/H3VR2_Chinese_Localization"
PKG = os.path.join(ROOT, "h3vr2zh")
sys.path.insert(0, PKG)

calls = []
filedialog.askopenfilename = lambda **k: calls.append(("open", k.get("title", "")[:20])) or FAKE_PATH
messagebox.showinfo = lambda t, m, **k: calls.append(("info", t))
messagebox.showwarning = lambda t, m, **k: calls.append(("warn", t))
messagebox.showerror = lambda t, m, **k: calls.append(("error", t))
_answers = {"v": True}
messagebox.askyesno = lambda t, m, **k: calls.append(("ask", t)) or _answers["v"]

from h3vr2zh.gui import App  # noqa: E402

FAKE_PATH = ""


def make_app():
    root = tk.Tk()
    root.withdraw()
    app = App(root)
    root.update()
    return root, app


def log_text(app):
    return app.log.get("1.0", "end")


print("== 1) 本地 APK：目录里只有 APK、没有 .hdog ==")
tmp = tempfile.mkdtemp(prefix="fakeapk-")
apk = os.path.join(tmp, "com.rustltd.h3vr2.apk")
open(apk, "wb").write(b"PK\x03\x04dummy")
FAKE_PATH = apk
_answers["v"] = True
root, app = make_app()
app.src_combo.set("本地 APK / 文件夹")
app.pick_by_source()
root.update()
print("  对话框:", calls, "| game_dir:", app.game_dir == tmp)
root.destroy()

print("== 1b) 玩家在『没有数据包』时选“否” -> 不应改 game_dir ==")
calls.clear()
_answers["v"] = False
root, app = make_app()
before = app.game_dir
app.src_combo.set("本地 APK / 文件夹")
app.pick_by_source()
root.update()
print("  对话框:", calls, "| 未改变:", app.game_dir == before)
root.destroy()

print("== 2) 一体机：没有设备时应给出提示而不是崩 ==")
calls.clear()
root, app = make_app()
app.src_combo.set("已连接的一体机（adb）")
try:
    app.pick_by_source()
    root.update()
    print("  对话框:", calls, "| 没崩 ✓")
except Exception as e:
    print("  ✗ 崩了:", type(e).__name__, e)
root.destroy()

print("== 3) adb 设置：选了非 adb 文件应报错 ==")
calls.clear()
FAKE_PATH = os.path.join(PKG, "data", "tm.json")
root, app = make_app()
app.pick_adb()
root.update()
print("  对话框:", calls)
print("  日志尾:", log_text(app).strip().splitlines()[-2:])
root.destroy()

print("== 4) 来源下拉四个选项都能被选中（不崩）==")
root, app = make_app()
for v in app.src_combo["values"]:
    app.src_combo.set(v)
    root.update()
    print("   ", v, "->", app.src_combo.get() == v)
root.destroy()
print("OK")
