import io
import ast

p = "h3vr2zh/proof.py"
s = io.open(p, encoding="utf-8").read()

# ---- 1) 实时搜索（防抖 200ms） ----
old = '''        self.q = tk.StringVar()
        e = ttk.Entry(bar, textvariable=self.q, width=24)
        e.pack(side="left")
        e.bind("<Return>", lambda _e: self.reload_rows())
        ttk.Button(bar, text="筛选", command=self.reload_rows, width=6).pack(side="left", padx=4)'''
new = '''        self.q = tk.StringVar()
        e = ttk.Entry(bar, textvariable=self.q, width=24)
        e.pack(side="left")
        # 边打字边筛（200ms 防抖，免得每敲一个字都重建 5000 行）
        self._search_job = None
        self.q.trace_add("write", lambda *_: self._queue_search())
        ttk.Button(bar, text="重置", command=self._reset_filter, width=6).pack(side="left", padx=4)'''
assert old in s, "搜索框段落没找到"
s = s.replace(old, new, 1)

# ---- 2) 打开时绑定关闭事件 ----
old2 = '''        self._build_ui()
        self.reload_rows()
        self._load_misses()'''
new2 = '''        self._build_ui()
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.reload_rows()
        self._load_misses()'''
assert old2 in s
s = s.replace(old2, new2, 1)

# ---- 3) 编辑区：逐行自动保存 + Ctrl+S 保存全部 ----
old3 = '''        ttk.Button(btns, text="保存本条（Ctrl+S）", command=self.save_current).pack(side="left", padx=(0, 6))
        ttk.Button(btns, text="标记为已校对", command=self.mark_ok).pack(side="left")
        self.hint = ttk.Label(edit, text="", foreground="#666")
        self.hint.grid(row=2, column=0, sticky="w", pady=(6, 0))
        self.bind_all("<Control-s>", lambda _e: self.save_current())'''
new3 = '''        ttk.Button(btns, text="标记为已校对", command=self.mark_ok).pack(side="left")
        self.hint = ttk.Label(edit, text="", foreground="#666")
        self.hint.grid(row=2, column=0, sticky="w", pady=(6, 0))
        # 编辑框改动就自动存这一行（600ms 防抖），Ctrl+S 留给“保存并重建词表”
        self._edit_job = None
        self.dst_txt.bind("<KeyRelease>", lambda _e: self._queue_autosave())
        self.dst_txt.bind("<FocusOut>", lambda _e: self.save_current(silent=True))
        self.bind_all("<Control-s>", lambda _e: self.save())'''
assert old3 in s
s = s.replace(old3, new3, 1)

# ---- 4) 新增：防抖/自动保存/重置 三个小工具 ----
anchor = '''    # ------------------------------------------------------------ 行构建'''
helpers = '''    def _queue_search(self):
        if self._search_job:
            try:
                self.after_cancel(self._search_job)
            except Exception:
                pass
        self._search_job = self.after(200, self._do_search)

    def _do_search(self):
        self._search_job = None
        self.reload_rows()

    def _reset_filter(self):
        self.q.set("")
        self.scope.set("全部")
        self.layer.set("全部")
        self.reload_rows()

    def _queue_autosave(self):
        if self._edit_job:
            try:
                self.after_cancel(self._edit_job)
            except Exception:
                pass
        self._edit_job = self.after(600, lambda: self.save_current(silent=True))

    # ------------------------------------------------------------ 行构建'''
assert anchor in s
s = s.replace(anchor, helpers, 1)

# ---- 5) save_current 支持静默自动保存 ----
old5 = '''    def save_current(self):
        if not self.current:
            return
        value = self.dst_txt.get("1.0", "end").rstrip("\\n")
        self._apply(self.current, value, override_only=self.only_this.get())
        self.current["dst"] = value
        self.dirty = True
        sel = self.tree.selection()
        if sel:
            vals = list(self.tree.item(sel[0], "values"))
            vals[3] = value.replace("\\n", "⏎")
            vals[5] = "✓"
            self.tree.item(sel[0], values=vals)
        self.status.configure(text=f"已改：{self.current['src'][:40]}（记得『保存并重建词表』）")'''
new5 = '''    def save_current(self, silent=False):
        if not self.current:
            return
        value = self.dst_txt.get("1.0", "end").rstrip("\\n")
        if value == (self.current["dst"] or ""):
            return
        self._apply(self.current, value, override_only=self.only_this.get())
        self.current["dst"] = value
        self.dirty = True
        sel = self.tree.selection()
        if sel:
            vals = list(self.tree.item(sel[0], "values"))
            vals[3] = value.replace("\\n", "⏎")
            vals[5] = "✓"
            self.tree.item(sel[0], values=vals)
        if silent:
            self.status.configure(text=f"已自动保存：{self.current['src'][:40]}（Ctrl+S 写盘）")
        else:
            self.status.configure(text=f"已改：{self.current['src'][:40]}（Ctrl+S 写盘）")'''
assert old5 in s
s = s.replace(old5, new5, 1)

# ---- 6) 切行前先把上一行的改动落进内存 ----
old6 = '''    def on_select(self, _evt=None):
        sel = self.tree.selection()
        if not sel:
            return
        r = self.rows[int(sel[0])]'''
new6 = '''    def on_select(self, _evt=None):
        sel = self.tree.selection()
        if not sel:
            return
        # 切到别的行之前，先把正在编辑的内容存进内存
        if self.current is not None:
            self.save_current(silent=True)
        r = self.rows[int(sel[0])]'''
assert old6 in s
s = s.replace(old6, new6, 1)

# ---- 7) 批量替换窗口居中于校对窗口 ----
old7 = '''        win = tk.Toplevel(self)
        win.title("批量替换译文")
        win.transient(self)'''
new7 = '''        win = tk.Toplevel(self)
        win.title("批量替换译文")
        win.transient(self)
        win.update_idletasks()
        w, h = 620, 300
        x = self.winfo_rootx() + (self.winfo_width() - w) // 2
        y = self.winfo_rooty() + (self.winfo_height() - h) // 2
        win.geometry(f"{w}x{h}+{max(x, 0)}+{max(y, 0)}")'''
assert old7 in s
s = s.replace(old7, new7, 1)

# ---- 8) 关闭时提示未写盘 ----
old8 = '''    def close(self):
        if self.dirty and messagebox.askyesno("还没保存", "有改动没保存，要保存吗？"):
            self.save()
        self.destroy()'''
new8 = '''    def close(self):
        if self._edit_job:
            try:
                self.after_cancel(self._edit_job)
            except Exception:
                pass
            self.save_current(silent=True)
        if self.dirty:
            ans = messagebox.askyesnocancel(
                "还没写盘",
                "有改动还没保存到词表文件。\\n\\n选“是”立即保存并重建运行时词表；"
                "选“否”丢弃改动；选“取消”回到窗口。")
            if ans is None:
                return
            if ans:
                self.save()
        self.destroy()'''
assert old8 in s
s = s.replace(old8, new8, 1)

ast.parse(s)
io.open(p, "w", encoding="utf-8").write(s)
print("proof.py 交互改完")