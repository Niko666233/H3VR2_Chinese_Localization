"""验证：游戏目录挪到别处（D:\\VentureGames 那种）也能被找到。"""
import json
import os
import shutil
import sys
import tempfile
import tkinter as tk

ROOT = r"C:/Users/niko6/Desktop/Work/H3VR2_Chinese_Localization"
PKG = os.path.join(ROOT, "h3vr2zh")
sys.path.insert(0, PKG)

from h3vr2zh import game as g  # noqa: E402

tmp = tempfile.mkdtemp(prefix="vgames-")
alt = os.path.join(tmp, "VentureGames")
ver = os.path.join(alt, "com.rustltd.h3vr2", "200777")
os.makedirs(ver)
open(os.path.join(ver, "com.rustltd.h3vr2.apk"), "wb").write(b"PK\x03\x04fake")
open(os.path.join(ver, "footlong.base.hdog"), "wb").write(b"HDOGfake")

print("== 1) 环境变量 VENTURE_GAMES_DIR ==")
os.environ["VENTURE_GAMES_DIR"] = alt
print("  根候选:", [r for r in g.venture_game_roots() if "vgames" in r])
print("  找到:", g.venture_dirs())
print("  能认出 APK:", bool(g.locate(alt)["apk"]))
print("  来源:", g.venture_source_note())

print("== 2) settings.json 里的 gamesDirectory ==")
sp = os.path.join(tmp, "settings.json")
json.dump({"gamesDirectory": alt, "interfaceLanguage": "zh"}, open(sp, "w", encoding="utf-8"))
print("  games_dir_from_settings:", g.games_dir_from_settings(sp))
print("  路径带引号也认:", g.games_dir_from_settings(
    os.path.join(tmp, "s2.json")) if False else "n/a")
json.dump({"gamesDirectory": f'"{alt}"'}, open(os.path.join(tmp, "s2.json"), "w", encoding="utf-8"))
print("  带引号:", g.games_dir_from_settings(os.path.join(tmp, "s2.json")))
json.dump({"nope": 1}, open(os.path.join(tmp, "s3.json"), "w", encoding="utf-8"))
print("  没有该键:", g.games_dir_from_settings(os.path.join(tmp, "s3.json")))
open(os.path.join(tmp, "s4.json"), "w", encoding="utf-8").write("{坏 json")
print("  坏文件:", g.games_dir_from_settings(os.path.join(tmp, "s4.json")))

print("== 3) 根目录直接就是版本目录 ==")
print("  ", g._versions_under(ver))

print("== 4) GUI 记住上次目录 ==")
g.save_config(game_dir=alt)
root = tk.Tk(); root.withdraw()
from h3vr2zh.gui import App  # noqa: E402
app = App(root); root.update()
print("  启动后 game_dir:", app.game_dir)
print("  标签:", app.lbl.cget("text")[:80])
print("  config:", g.load_config())
del os.environ["VENTURE_GAMES_DIR"]
root.destroy()

print("== 5) 记住的目录失效时回落到 Venture ==")
g.save_config(game_dir=os.path.join(tmp, "没这个目录"))
root = tk.Tk(); root.withdraw()
app = App(root); root.update()
print("  game_dir:", app.game_dir)
root.destroy()

shutil.rmtree(tmp, ignore_errors=True)
print("OK")
