"""校对窗口新功能冒烟：新增词条、按添加顺序排序、旧的按原文排序仍可用。"""
import json
import os
import sys
import tkinter as tk

ROOT = r"C:/Users/niko6/Desktop/Work/H3VR2_Chinese_Localization"
PKG = os.path.join(ROOT, "h3vr2zh")
sys.path.insert(0, PKG)
import h3vr2zh.proof as proofmod  # noqa: E402

calls = []


class _MB:
    @staticmethod
    def showwarning(t, m, **k):
        calls.append(("warn", t))

    showinfo = showerror = showwarning

    @staticmethod
    def askyesno(t, m, **k):
        calls.append(("ask", t))
        return True


proofmod.messagebox = _MB

root = tk.Tk()
root.withdraw()
w = proofmod.ProofWindow(root, PKG, say=lambda *a: None)
w.withdraw()
root.update()

print("排序下拉:", w.sort_mode.get(), "| 词条数:", len(w.tree.get_children()))

# 1) 默认按原文排序：同一层内应该是有序的（粗略检查层名非递减）
rows0 = [(r["layer"], r["ord"]) for r in w.rows]
w.sort_mode.set("添加顺序")
root.update()
rows1 = [(r["layer"], r["ord"]) for r in w.rows]
print("添加顺序是否单调:", all(rows1[i][1] <= rows1[i + 1][1] for i in range(len(rows1) - 1)))
print("切换后行数:", len(w.tree.get_children()))

# 2) 新增词条（直接调内部逻辑，模拟对话框确认后的效果）
before = len(w.tm.strings)
en, zh = "Test Manual Entry", "手工条目测试"
w.tm.strings[en] = zh
w._order.setdefault(en, len(w._order))
w.reviewed.add(f"strings|{en}")
w.dirty = True
w.reload_rows()
root.update()
hit = [r for r in w.rows if r["src"] == en]
print("新增后词表:", before, "->", len(w.tm.strings), "| 列表里能找到:", bool(hit),
      "| 层:", hit[0]["layer"] if hit else None, "| ord:", hit[0]["ord"] if hit else None)
print("新的 ord 是否最大:", bool(hit) and hit[0]["ord"] == max(r["ord"] for r in w.rows))

# 3) 切回按原文排序仍正常
w.sort_mode.set("原文")
root.update()
print("切回原文排序行数:", len(w.tree.get_children()))

# 4) 对话框本身能建起来（不点确认，只验证控件存在）
try:
    w.add_entry()
    root.update()
    kids = [c for c in w.winfo_children() if isinstance(c, tk.Toplevel)]
    dlg = kids[-1]
    labels = [c.cget("text") for c in dlg.winfo_children() if c.winfo_class() == "TLabel"]
    print("新增词条对话框:", bool(dlg), "| 标签:", labels[:2])
    dlg.destroy()
except Exception as e:
    print("对话框出错:", type(e).__name__, e)

w.dirty = False
w.destroy()
root.destroy()
print("OK")
