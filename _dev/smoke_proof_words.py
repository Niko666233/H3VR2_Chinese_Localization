import os
import sys
import tkinter as tk

ROOT = r"C:/Users/niko6/Desktop/Work/H3VR2_Chinese_Localization"
PKG = os.path.join(ROOT, "h3vr2zh")
sys.path.insert(0, PKG)
from h3vr2zh.proof import ProofWindow, rt_ctx, rt_translate  # noqa: E402

root = tk.Tk()
root.withdraw()
w = ProofWindow(root, PKG, say=lambda *a: None)
w.withdraw()
root.update()


def pick(i):
    w.tree.selection_set(w.tree.get_children()[i])
    root.update()
    return w.current


print("规则:", len(w.patterns), "| 语法:", w._pat_check()[:1] or "全部通过")
w.reload_rows()
print("词条行数:", len(w.tree.get_children()))

# 1) 输入后立刻切行
row = pick(0)
src = row["src"]
w.dst_txt.delete("1.0", "end")
w.dst_txt.insert("1.0", "甲测试")
root.update()
pick(1)
print("1 立刻切行 →", repr(w.tm.strings.get(src)), "| row.dst =", repr(row["dst"]))

# 2) 全选 → 清空 → 还没输入就触发一次重建（不应删掉译文）
row = pick(0)
src = row["src"]
w.dst_txt.delete("1.0", "end")
root.update()
w.reload_rows()
root.update()
back = [r for r in w.rows if r["src"] == src]
print("2 空框重建 → 词表仍在:", repr(w.tm.strings.get(src)),
      "| 列表里:", repr(back[0]["dst"]) if back else "行没了")

# 3) 改文字后立刻重建列表，改动不能丢
row = pick(2)
src2 = row["src"]
w.dst_txt.delete("1.0", "end")
w.dst_txt.insert("1.0", "乙测试")
root.update()
w.reload_rows()
root.update()
print("3 改完立刻重建 →", repr(w.tm.strings.get(src2)))

# 4) 清空后切行 = 明确删除
row = pick(3)
src3 = row["src"]
w.dst_txt.delete("1.0", "end")
root.update()
pick(4)
print("4 清空后切行 →", repr(w.tm.strings.get(src3)))

# 5) 规则页
w.ptree.selection_set("0")
root.update()
before = dict(w.patterns[0])
w.pat_zh.insert("end", "改")
root.update()
w.ptree.selection_set("1")
root.update()
print("5 规则改动保留:", w.patterns[0]["zh"].endswith("改"), "|", w.patterns[0]["zh"][:26])
w.patterns[0]["zh"] = before["zh"]

# 6) 试翻
w.ptree.selection_set("0")
root.update()
w.ptest.set("<color=#FFFFFF40>Free Play</color>")
root.update()
print("6 试翻:", w.pat_res.cget("text"))
w.ptest.set("185 Meat cannot be extracted.")
root.update()
print("6b 试翻:", w.pat_res.cget("text"))

ctx = rt_ctx(w.tm.strings, w.patterns)
print("7 链路:", rt_translate("Object 1| PPC .32 ACP 7rd magazine（+30 发） |", ctx))

w.dirty = False
w.destroy()
root.destroy()
print("OK")
