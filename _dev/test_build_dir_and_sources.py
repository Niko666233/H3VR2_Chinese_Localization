"""验证：runtime 只认 build/；GUI 的来源下拉与 adb 探测；从发布包解压后也能跑。"""
import os
import shutil
import sys
import tempfile
import tkinter as tk
import zipfile

ROOT = r"C:/Users/niko6/Desktop/Work/H3VR2_Chinese_Localization"
PKG = os.path.join(ROOT, "h3vr2zh")
sys.path.insert(0, PKG)

from h3vr2zh import game as gamemod          # noqa: E402
from h3vr2zh import runtime as rtmod         # noqa: E402

print("== runtime 产物路径 ==")
proxy, so = rtmod.artifacts()
print("  代理:", os.path.relpath(proxy, ROOT), os.path.exists(proxy), f"{os.path.getsize(proxy):,}" if os.path.exists(proxy) else "")
print("  mod :", os.path.relpath(so, ROOT), os.path.exists(so), f"{os.path.getsize(so):,}" if os.path.exists(so) else "")
print("  have_artifacts:", rtmod.have_artifacts(), "| needs_rebuild:", rtmod.needs_rebuild())
print("  ensure_artifacts:", [os.path.basename(p) for p in rtmod.ensure_artifacts(log=lambda *a: None)])
print("  还有 PREBUILT_DIR 残留:", hasattr(rtmod, "PREBUILT_DIR"))

print("== adb ==")
adb = gamemod.adb_path()
print("  探测到:", adb)
print("  是随包那个:", bool(adb) and os.path.abspath(adb) == os.path.abspath(gamemod.BUNDLED_ADB))
print("  版本:", gamemod.adb_version(adb))
print("  候选顺序前四个:", list(gamemod.adb_candidates())[:4])
print("  设备:", gamemod.adb_devices(adb) if adb else "无 adb")

print("== 玩家自选 adb 的持久化 ==")
cfg_before = gamemod.load_config()
gamemod.set_adb_path(gamemod.BUNDLED_ADB, log=lambda *a: print("   ", *a))
print("  config.json:", gamemod.load_config())
print("  再探测仍是它:", gamemod.adb_path())
try:
    gamemod.set_adb_path(os.path.join(PKG, "data", "tm.json"), log=print)
    print("  ✗ 居然接受了非 adb 文件")
except Exception as e:
    print("  ✓ 拒绝非 adb 文件:", e)

print("== GUI ==")
root = tk.Tk()
root.withdraw()
from h3vr2zh.gui import App  # noqa: E402
app = App(root)
root.update()
print("  来源下拉:", app.src_combo.get(), "| 选项:", app.src_combo["values"])
print("  adb 标签:", app.adb_lbl.cget("text"))
print("  game_dir:", app.game_dir)
app.src_combo.set("Venture 模拟器")
try:
    app.pick_by_source()          # 有 1 个 Venture 目录时不弹窗
except Exception as e:
    print("  pick_venture 出错:", type(e).__name__, e)
print("  选完 game_dir:", app.game_dir)
app.src_combo.set("自动检测（推荐）")
app.pick_by_source()
print("  自动检测后 game_dir:", app.game_dir)
app.do_doctor()
root.destroy()

print("== 发布包自检 ==")
zpath = os.path.join(ROOT, "dist", "H3VR2-简体中文补丁工具-0.1.2.zip")
with zipfile.ZipFile(zpath) as z:
    names = set(z.namelist())
    for want in ("scotland2-zh/build/libh3vr2zh.so", "scotland2-zh/build/proxy/libmain.so",
                 "h3vr2zh/tools/adb/adb.exe", "h3vr2zh/tools/adb/NOTICE.txt",
                 "h3vr2zh/h3vr2zh/game.py", "h3vr2zh/h3vr2zh/runtime.py"):
        print(f"  {'✓' if want in names else '✗'} {want}")
    print("  还带着 prebuilt:", [n for n in names if "prebuilt" in n and not n.endswith(".so")][:3])

tmp = tempfile.mkdtemp(prefix="zhrel-")
with zipfile.ZipFile(zpath) as z:
    z.extractall(tmp)
print("  解压到", tmp)
os.system(f'cd /d "{tmp}" && "{sys.executable}" -m h3vr2zh.cli doctor 2>&1 | tail -6')
rt2 = os.path.join(tmp, "scotland2-zh")
print("  解压后 build/ 里有:",
      [f for f in os.listdir(os.path.join(rt2, "build")) if f.endswith(".so")],
      os.listdir(os.path.join(rt2, "build", "proxy")))
shutil.rmtree(tmp, ignore_errors=True)
