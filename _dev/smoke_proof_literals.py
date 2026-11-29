"""字面量页冒烟：桩掉 messagebox（模态框在无头会话里会永久阻塞）。"""
import json
import os
import sys
import tempfile
import tkinter as tk

ROOT = r"C:/Users/niko6/Desktop/Work/H3VR2_Chinese_Localization"
PKG = os.path.join(ROOT, "h3vr2zh")
sys.path.insert(0, PKG)
import h3vr2zh.proof as proofmod  # noqa: E402

calls = []


class _MB:
    @staticmethod
    def showwarning(title, msg, **k):
        calls.append(("warn", title))

    showinfo = showerror = showwarning

    @staticmethod
    def askyesno(title, msg, **k):
        calls.append(("ask", title))
        return True


proofmod.messagebox = _MB

root = tk.Tk()
root.withdraw()
w = proofmod.ProofWindow(root, PKG, say=lambda *a: None)
w.withdraw()
root.update()

print("页签:", [w.nb.tab(i, "text") for i in range(len(w.nb.tabs()))])
print("字面量条数:", len(w.literals), "|", w.lit_lbl.cget("text"))

# 1) 改一条（字节数变化）→ 立刻反映
w.ltree.selection_set("0")
root.update()
before = dict(w.literals[0])
w.lit_zh.insert("end", "X")
root.update()
print("1 改后:", repr(w.literals[0]["zh"]), "| 树:", w.ltree.item("0", "values"))

# 2) 切走再切回，改动保留
w.ltree.selection_set("1")
root.update()
w.ltree.selection_set("0")
root.update()
print("2 切回编辑框:", repr(w.lit_zh.get("1.0", "end").rstrip("\n")))

# 3) 中文比英文长 → 补齐字节被拒（弹警告），值不变
zh_before = w.literals[0]["zh"]
w.lit_pad()
root.update()
print("3 拒绝补齐:", calls[-1:], "| 值未变:", w.literals[0]["zh"] == zh_before)

# 4) 换一条中文更短的 → 补齐成功
idx = next(i for i, r in enumerate(w.literals) if r["en"].startswith("Work Orders"))
w._lit_sel = idx
w._lit_load(idx)
root.update()
w.lit_zh.delete("1.0", "end")
w.lit_zh.insert("1.0", "工单{0}")
root.update()
en_b, zh_b = w._lit_pair(w.literals[idx])
w.lit_pad()
root.update()
en_b2, zh_b2 = w._lit_pair(w.literals[idx])
print("4 补齐:", f"{en_b}/{zh_b} → {en_b2}/{zh_b2}", "| 树:", w.ltree.item(str(idx), "values"))

# 5) 写盘往返
tmp = os.path.join(tempfile.gettempdir(), "literals_roundtrip.json")
w._literals_path = lambda: tmp
w._save_literals()
back = json.load(open(tmp, encoding="utf-8"))
print("5 往返键数:", len(back), "|", list(back.items())[0])
os.remove(tmp)

w.literals[0].update(before)
w.dirty = False
w.destroy()
root.destroy()
print("OK")
