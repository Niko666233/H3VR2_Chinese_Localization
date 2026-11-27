"""校对窗口。

「词条」页按 (层, 键) 去重列出要翻译的串：
  · i2.title / i2.desc —— 原文取 work/extracted.json 的 title_en / desc_en，位置是该 term
  · uabp —— 资产自定义字段，原文是字段里的英文，位置是「对象名.字段」
  · uabr —— 预制体上的 TMP 文本，位置是 bundle|pathID，同一句合并成一行并标次数
  · override —— 只对单个对象生效的覆盖（LED 牌等）
  · strings —— 词表里有、但资源里找不到引用的（手工补的）
「游戏里漏掉的」页：读 zh-cn.log 的 [miss]，按次数列出，双击直接补词条。

保存写 data/tm.json + data/reviewed.json，并重写运行时词表 scotland2-zh/translations/zh-CN.json。
"""
import json
import os
import re
import tkinter as tk
from tkinter import ttk, messagebox, filedialog

from .tm import TM

CJK = re.compile(r"[\u4e00-\u9fff]")
MISS_RE = re.compile(r"\[miss\]\s?(.*)$")


def _runtime_json(pkg_root, tm):
    """运行时词表 = strings + patterns，统一交给 runtime 模块写。"""
    try:
        from . import runtime as rtmod
        return rtmod.write_runtime_dict(tm, log=lambda *a: None)
    except Exception:
        return None


def find_logs(pkg_root):
    """找 Venture 里最新的 zh-cn.log。"""
    cands = []
    base = os.path.join(os.environ.get("LOCALAPPDATA", ""), "Venture", "data", "users")
    if os.path.isdir(base):
        for uid in os.listdir(base):
            p = os.path.join(base, uid, "com.rustltd.h3vr2", "external-data", "files", "zh-cn.log")
            if os.path.exists(p):
                cands.append(p)
    cands.sort(key=lambda p: os.path.getmtime(p), reverse=True)
    return cands


def read_misses(log_path):
    counts = {}
    try:
        with open(log_path, "r", encoding="utf-8", errors="replace") as f:
            for line in f:
                m = MISS_RE.search(line)
                if not m:
                    continue
                s = m.group(1).rstrip("\r\n")
                if s.strip():
                    counts[s] = counts.get(s, 0) + 1
    except OSError:
        return {}
    return counts


class ProofWindow(tk.Toplevel):
    def __init__(self, master, pkg_root, say=print):
        super().__init__(master)
        self.pkg_root = pkg_root
        self.say = say
        self.title("汉化校对")
        self.geometry("1260x760")
        self.minsize(1000, 620)

        self.tm = TM.load(os.path.join(pkg_root, "data"))
        self.reviewed_path = os.path.join(pkg_root, "data", "reviewed.json")
        self.reviewed = set()
        if os.path.exists(self.reviewed_path):
            try:
                self.reviewed = set(json.load(open(self.reviewed_path, encoding="utf-8")))
            except Exception:
                pass

        self.ext = {}
        ep = os.path.join(pkg_root, "work", "extracted.json")
        if os.path.exists(ep):
            try:
                self.ext = json.load(open(ep, encoding="utf-8"))
            except Exception:
                self.ext = {}

        self.rows = []        # [{layer, key, loc, n, src, dst}]
        self.misses = {}
        self.current = None
        self.dirty = False

        self._build_ui()
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.reload_rows()
        self._load_misses()

    # ------------------------------------------------------------ UI
    def _build_ui(self):
        nb = ttk.Notebook(self)
        nb.pack(fill="both", expand=True, padx=8, pady=8)
        self.nb = nb

        self.tab_words = ttk.Frame(nb)
        nb.add(self.tab_words, text="词条")

        bar = ttk.Frame(self.tab_words, padding=(0, 6))
        bar.pack(fill="x")
        ttk.Label(bar, text="搜索：").pack(side="left")
        self.q = tk.StringVar()
        e = ttk.Entry(bar, textvariable=self.q, width=24)
        e.pack(side="left")
        # 边打字边筛（200ms 防抖，免得每敲一个字都重建 5000 行）
        self._search_job = None
        self.q.trace_add("write", lambda *_: self._queue_search())
        ttk.Button(bar, text="重置", command=self._reset_filter, width=6).pack(side="left", padx=4)

        ttk.Label(bar, text="范围：").pack(side="left", padx=(8, 0))
        self.scope = tk.StringVar(value="全部")
        ttk.Combobox(bar, textvariable=self.scope, width=10, state="readonly",
                     values=["全部", "未翻译", "未校对", "含标记标签", "短文本"]).pack(side="left", padx=4)
        ttk.Label(bar, text="层：").pack(side="left", padx=(8, 0))
        self.layer = tk.StringVar(value="全部")
        ttk.Combobox(bar, textvariable=self.layer, width=10, state="readonly",
                     values=["全部", "i2", "uabp", "uabr", "override", "strings"]).pack(side="left", padx=4)

        ttk.Button(bar, text="批量替换…", command=self.batch_replace).pack(side="right", padx=(4, 0))
        ttk.Button(bar, text="导出 CSV", command=self.export_csv).pack(side="right", padx=4)
        ttk.Button(bar, text="导入 CSV", command=self.import_csv).pack(side="right", padx=4)
        ttk.Button(bar, text="保存并重建词表", command=self.save).pack(side="right", padx=4)

        cols = ("layer", "loc", "src", "dst", "n", "state")
        self.tree = ttk.Treeview(self.tab_words, columns=cols, show="headings", height=17)
        for c, w, t in (("layer", 78, "层"), ("loc", 200, "位置"),
                        ("src", 450, "原文"), ("dst", 430, "译文"),
                        ("n", 46, "次数"), ("state", 52, "状态")):
            self.tree.heading(c, text=t)
            self.tree.column(c, width=w, anchor="w")
        self.tree.pack(fill="both", expand=True, pady=(4, 0))
        sb = ttk.Scrollbar(self.tree, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        sb.place(relx=1.0, rely=0, relheight=1.0, anchor="ne")
        self.tree.bind("<<TreeviewSelect>>", self.on_select)
        self.tree.bind("<Double-1>", self.on_select)

        edit = ttk.LabelFrame(self.tab_words, text="编辑", padding=8)
        edit.pack(fill="x", pady=(6, 0))
        ttk.Label(edit, text="原文").grid(row=0, column=0, sticky="nw")
        self.src_txt = tk.Text(edit, height=2, wrap="word", font=("Consolas", 9))
        self.src_txt.grid(row=0, column=1, sticky="ew", padx=(6, 0))
        self.src_txt.configure(state="disabled")
        ttk.Label(edit, text="译文").grid(row=1, column=0, sticky="nw", pady=(6, 0))
        self.dst_txt = tk.Text(edit, height=4, wrap="word", font=("Microsoft YaHei UI", 10))
        self.dst_txt.grid(row=1, column=1, sticky="ew", padx=(6, 0), pady=(6, 0))
        edit.columnconfigure(1, weight=1)
        btns = ttk.Frame(edit)
        btns.grid(row=2, column=1, sticky="e", pady=(6, 0))
        self.only_this = tk.BooleanVar(value=False)
        ttk.Checkbutton(btns, text="只改这一处（按对象覆盖）",
                        variable=self.only_this).pack(side="left", padx=(0, 8))
        ttk.Button(btns, text="标记为已校对", command=self.mark_ok).pack(side="left")
        self.hint = ttk.Label(edit, text="", foreground="#666")
        self.hint.grid(row=2, column=0, sticky="w", pady=(6, 0))
        # 编辑框改动就自动存这一行（600ms 防抖），Ctrl+S 留给“保存并重建词表”
        self._edit_job = None
        self.dst_txt.bind("<KeyRelease>", lambda _e: self._queue_autosave())
        self.dst_txt.bind("<FocusOut>", lambda _e: self.save_current(silent=True))
        self.bind_all("<Control-s>", lambda _e: self.save())

        # -------------------------------------------------- 漏译
        self.tab_miss = ttk.Frame(nb)
        nb.add(self.tab_miss, text="游戏里漏掉的")
        mbar = ttk.Frame(self.tab_miss, padding=(0, 6))
        mbar.pack(fill="x")
        ttk.Button(mbar, text="重新读取日志", command=self._load_misses).pack(side="left")
        self.miss_lbl = ttk.Label(mbar, text="", foreground="#666")
        self.miss_lbl.pack(side="left", padx=10)
        ttk.Button(mbar, text="把选中项加入词表…", command=self.add_miss_word).pack(side="right")

        self.mtree = ttk.Treeview(self.tab_miss, columns=("n", "src"), show="headings", height=20)
        self.mtree.heading("n", text="次数")
        self.mtree.heading("src", text="游戏里没翻到的原文")
        self.mtree.column("n", width=60, anchor="center")
        self.mtree.column("src", width=1040, anchor="w")
        self.mtree.pack(fill="both", expand=True)
        self.mtree.bind("<Double-1>", lambda _e: self.add_miss_word())

        status = ttk.Frame(self)
        status.pack(fill="x", padx=10, pady=(0, 8))
        self.status = ttk.Label(status, text="", foreground="#444")
        self.status.pack(side="left")

    def _queue_search(self):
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

    # ------------------------------------------------------------ 行构建
    def _build_rows(self):
        rows = []
        for rec in self.ext.get("i2", []):
            term = rec["term"]
            d = self.tm.i2.get(term) or {}
            for fld, src_key in (("title", "title_en"), ("desc", "desc_en")):
                src = (rec.get(src_key) or "").strip()
                if not src:
                    continue
                rows.append({"layer": f"i2.{fld}", "key": term, "loc": term, "n": 1,
                             "src": src, "dst": d.get(fld) or self.tm.strings.get(src, "")})

        merged = {}
        for r in self.ext.get("uabp", []):
            src = (r.get("en") or "").strip()
            if not src:
                continue
            if src in merged:
                merged[src]["n"] += 1
                continue
            merged[src] = {"layer": "uabp", "key": src,
                           "loc": f"{r.get('obj_name') or r.get('class', '')}.{r.get('field', '')}",
                           "n": 1, "src": src, "dst": self.tm.strings.get(src, "")}

        for r in self.ext.get("uabr", []):
            src = (r.get("en") or "").strip()
            if not src:
                continue
            ovk = f"uabr|{r.get('bundle', '')}|{r.get('path_id')}"
            if ovk in self.tm.overrides:
                rows.append({"layer": "override", "key": ovk,
                             "loc": f"{r.get('bundle', '')}|{r.get('path_id')}", "n": 1,
                             "src": src, "dst": self.tm.overrides[ovk]})
                continue
            if src in merged:
                merged[src]["n"] += 1
                continue
            merged[src] = {"layer": "uabr", "key": src,
                           "loc": f"{r.get('bundle', '')}|{r.get('path_id')}",
                           "n": 1, "src": src, "dst": self.tm.strings.get(src, "")}
        rows.extend(merged.values())

        used = {r["src"] for r in rows}
        for k, v in self.tm.strings.items():
            if k not in used:
                rows.append({"layer": "strings", "key": k, "loc": "（资源里没引用，手工新增）",
                             "n": 1, "src": k, "dst": v})
        return rows

    def reload_rows(self):
        q = self.q.get().strip().lower()
        scope = self.scope.get()
        layer = self.layer.get()
        rows = self._build_rows()

        def keep(r):
            if layer != "全部" and not r["layer"].startswith(layer):
                return False
            if q and q not in r["src"].lower() and q not in (r["dst"] or "").lower() \
                    and q not in r["loc"].lower():
                return False
            if scope == "未翻译":
                return not r["dst"] or not CJK.search(r["dst"])
            if scope == "未校对":
                return f"{r['layer']}|{r['key']}" not in self.reviewed
            if scope == "含标记标签":
                return "<" in r["src"] or "{" in r["src"] or "$" in r["src"]
            if scope == "短文本":
                return 0 < len(r["src"]) <= 12
            return True

        rows = [r for r in rows if keep(r)]
        rows.sort(key=lambda r: (r["layer"], not bool(r["dst"]), -r["n"]))
        self.rows = rows
        self.tree.delete(*self.tree.get_children())
        for i, r in enumerate(rows[:5000]):
            mark = "✓" if f"{r['layer']}|{r['key']}" in self.reviewed else ""
            self.tree.insert("", "end", iid=str(i), values=(
                r["layer"], r["loc"][:70], r["src"].replace("\n", "⏎"),
                (r["dst"] or "").replace("\n", "⏎"), r["n"], mark))
        self.status.configure(
            text=f"共 {len(rows)} 条（最多显示 5000，用搜索缩小）　已校对 {len(self.reviewed)}"
                 f"　漏译 {len(self.misses)}")

    def _load_misses(self):
        paths = find_logs(self.pkg_root)
        self.misses = read_misses(paths[0]) if paths else {}
        self.mtree.delete(*self.mtree.get_children())
        known = set(self.tm.strings)
        for src, n in sorted(self.misses.items(), key=lambda kv: -kv[1])[:3000]:
            if src in known or not re.search(r"[A-Za-z]", src):
                continue
            self.mtree.insert("", "end", values=(n, src))
        self.miss_lbl.configure(text=(f"日志：{paths[0]}" if paths else "没找到 zh-cn.log（进游戏跑一次才有）"))
        self.reload_rows()

    # ------------------------------------------------------------ 编辑
    def on_select(self, _evt=None):
        sel = self.tree.selection()
        if not sel:
            return
        # 切到别的行之前，先把正在编辑的内容存进内存
        if self.current is not None:
            self.save_current(silent=True)
        r = self.rows[int(sel[0])]
        self.current = r
        self.only_this.set(r["layer"] == "override")
        self.src_txt.configure(state="normal")
        self.src_txt.delete("1.0", "end")
        self.src_txt.insert("1.0", r["src"])
        self.src_txt.configure(state="disabled")
        self.dst_txt.delete("1.0", "end")
        self.dst_txt.insert("1.0", r["dst"] or "")
        self.hint.configure(text=f"{r['layer']} · {r['key'][:70]}")

    def _apply(self, row, value, override_only=False):
        layer, key, src = row["layer"], row["key"], row["src"]
        if layer.startswith("i2."):
            fld = layer.split(".", 1)[1]
            d = self.tm.i2.setdefault(key, {})
            d[fld] = value
            if not d.get("en"):
                d["en"] = src
        elif layer == "override":
            if value:
                self.tm.overrides[key] = value
            else:
                self.tm.overrides.pop(key, None)
        elif override_only:
            ok = f"uabr|{key}"
            if value:
                self.tm.overrides[ok] = value
            else:
                self.tm.overrides.pop(ok, None)
        else:
            if value:
                self.tm.strings[src] = value
            else:
                self.tm.strings.pop(src, None)
        self.reviewed.add(f"{layer}|{key}")

    def save_current(self, silent=False):
        if not self.current:
            return
        value = self.dst_txt.get("1.0", "end").rstrip("\n")
        if value == (self.current["dst"] or ""):
            return
        self._apply(self.current, value, override_only=self.only_this.get())
        self.current["dst"] = value
        self.dirty = True
        sel = self.tree.selection()
        if sel:
            vals = list(self.tree.item(sel[0], "values"))
            vals[3] = value.replace("\n", "⏎")
            vals[5] = "✓"
            self.tree.item(sel[0], values=vals)
        if silent:
            self.status.configure(text=f"已自动保存：{self.current['src'][:40]}（Ctrl+S 写盘）")
        else:
            self.status.configure(text=f"已改：{self.current['src'][:40]}（Ctrl+S 写盘）")

    def mark_ok(self):
        if not self.current:
            return
        self.reviewed.add(f"{self.current['layer']}|{self.current['key']}")
        self.dirty = True
        sel = self.tree.selection()
        if sel:
            vals = list(self.tree.item(sel[0], "values"))
            vals[5] = "✓"
            self.tree.item(sel[0], values=vals)

    # ------------------------------------------------------------ 批量替换
    def batch_replace(self):
        win = tk.Toplevel(self)
        win.title("批量替换译文")
        win.transient(self)
        win.update_idletasks()
        w, h = 620, 300
        x = self.winfo_rootx() + (self.winfo_width() - w) // 2
        y = self.winfo_rooty() + (self.winfo_height() - h) // 2
        win.geometry(f"{w}x{h}+{max(x, 0)}+{max(y, 0)}")
        frm = ttk.Frame(win, padding=12)
        frm.pack(fill="both", expand=True)

        ttk.Label(frm, text="查找").grid(row=0, column=0, sticky="w")
        find_v = tk.StringVar()
        ttk.Entry(frm, textvariable=find_v, width=54).grid(row=0, column=1, sticky="ew", padx=6)

        ttk.Label(frm, text="替换为").grid(row=1, column=0, sticky="w", pady=(6, 0))
        repl_v = tk.StringVar()
        ttk.Entry(frm, textvariable=repl_v, width=54).grid(row=1, column=1, sticky="ew", padx=6, pady=(6, 0))

        ttk.Label(frm, text="范围").grid(row=2, column=0, sticky="w", pady=(6, 0))
        scope = tk.StringVar(value="当前筛选结果")
        ttk.Combobox(frm, textvariable=scope, width=24, state="readonly",
                     values=["当前筛选结果", "全部词条"]).grid(row=2, column=1, sticky="w", padx=6, pady=(6, 0))

        case = tk.BooleanVar(value=True)
        ttk.Checkbutton(frm, text="区分大小写", variable=case).grid(row=3, column=1, sticky="w",
                                                              padx=6, pady=(6, 0))

        info = ttk.Label(frm, text="", foreground="#444", wraplength=560, justify="left")
        info.grid(row=4, column=0, columnspan=2, sticky="w", pady=(8, 0))

        def collect():
            base = self.rows if scope.get() == "当前筛选结果" else self._all_rows()
            needle = find_v.get()
            if not needle:
                return []
            return [r for r in base
                    if needle in ((r["dst"] or "") if case.get() else (r["dst"] or "").lower())]

        def preview():
            hits = collect()
            shots = "；".join(((h["dst"] or "")[:40]) for h in hits[:3])
            info.configure(text=f"命中 {len(hits)} 条" + (f"　例：{shots}" if hits else ""))

        def do_it():
            hits = collect()
            if not hits:
                messagebox.showinfo("没有命中", "当前范围里没有包含该文本的译文", parent=win)
                return
            needle, repl = find_v.get(), repl_v.get()
            for r in hits:
                old = r["dst"] or ""
                new = old.replace(needle, repl) if case.get() else re.sub(
                    re.escape(needle), repl, old, flags=re.I)
                self._apply(r, new, override_only=(r["layer"] == "override"))
                r["dst"] = new
            self.dirty = True
            win.destroy()
            self.reload_rows()
            self.status.configure(text=f"批量替换完成：{len(hits)} 条（记得保存）")

        btns = ttk.Frame(frm)
        btns.grid(row=5, column=0, columnspan=2, sticky="e", pady=(10, 0))
        ttk.Button(btns, text="预览命中", command=preview).pack(side="left", padx=(0, 8))
        ttk.Button(btns, text="执行替换", command=do_it).pack(side="left")
        ttk.Button(btns, text="取消", command=win.destroy).pack(side="left", padx=8)
        frm.columnconfigure(1, weight=1)

    def _all_rows(self):
        keep = (self.q.get(), self.scope.get(), self.layer.get())
        self.q.set("")
        self.scope.set("全部")
        self.layer.set("全部")
        try:
            self.reload_rows()
            return list(self.rows)
        finally:
            self.q.set(keep[0])
            self.scope.set(keep[1])
            self.layer.set(keep[2])
            self.reload_rows()

    # ------------------------------------------------------------ 漏译补词
    def add_miss_word(self):
        sel = self.mtree.selection()
        if not sel:
            return
        src = self.mtree.item(sel[0], "values")[1]
        self.nb.select(self.tab_words)
        dlg = tk.Toplevel(self)
        dlg.title("补一条译文")
        dlg.transient(self)
        ttk.Label(dlg, text="原文", padding=6).pack(anchor="w")
        s = tk.Text(dlg, height=3, width=70, wrap="word", font=("Consolas", 9))
        s.pack(padx=8)
        s.insert("1.0", src)
        s.configure(state="disabled")
        ttk.Label(dlg, text="译文", padding=6).pack(anchor="w")
        d = tk.Text(dlg, height=3, width=70, wrap="word", font=("Microsoft YaHei UI", 10))
        d.pack(padx=8)
        d.insert("1.0", self.tm.strings.get(src, ""))
        d.focus_set()

        def ok():
            val = d.get("1.0", "end").rstrip("\n")
            if not val.strip():
                messagebox.showwarning("空的", "译文不能为空", parent=dlg)
                return
            self.tm.strings[src] = val
            self.reviewed.add(f"strings|{src}")
            self.dirty = True
            dlg.destroy()
            self.reload_rows()
            self.status.configure(text=f"已加入词表：{src[:40]}（记得保存）")

        ttk.Button(dlg, text="加入词表", command=ok).pack(pady=8)
        dlg.bind("<Control-Return>", lambda _e: ok())

    # ------------------------------------------------------------ 保存 / CSV
    def save(self):
        self.tm.save(os.path.join(self.pkg_root, "data"))
        json.dump(sorted(self.reviewed), open(self.reviewed_path, "w", encoding="utf-8"),
                  ensure_ascii=False, indent=0)
        rt = _runtime_json(self.pkg_root, self.tm)
        self.dirty = False
        self.reload_rows()
        msg = "已保存 tm.json"
        if rt:
            msg += f"，并重写了 {os.path.relpath(rt, self.pkg_root)}"
        msg += "。要进游戏：『② 生成补丁』→『③ 安装』。"
        self.status.configure(text=msg)
        self.say(msg)

    def export_csv(self):
        import csv
        path = filedialog.asksaveasfilename(defaultextension=".csv",
                                            filetypes=[("CSV", "*.csv")],
                                            initialfile="h3vr2-校对.csv")
        if not path:
            return
        with open(path, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f)
            w.writerow(["layer", "key", "位置", "原文", "译文", "已校对"])
            for r in self.rows:
                w.writerow([r["layer"], r["key"], r["loc"], r["src"], r["dst"],
                            "1" if f"{r['layer']}|{r['key']}" in self.reviewed else ""])
        self.status.configure(text=f"已导出 {len(self.rows)} 条 → {path}")

    def import_csv(self):
        import csv
        path = filedialog.askopenfilename(filetypes=[("CSV", "*.csv")])
        if not path:
            return
        n = 0
        with open(path, "r", encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                layer = (row.get("layer") or "").strip()
                key = (row.get("key") or "").strip()
                src = row.get("原文") or ""
                dst = row.get("译文") or ""
                if not layer or not key or dst.strip() == src.strip():
                    continue
                self._apply({"layer": layer, "key": key, "src": src}, dst)
                n += 1
        self.dirty = True
        self.reload_rows()
        self.status.configure(text=f"导入 {n} 条（点『保存并重建词表』落盘）")

    def close(self):
        if self._edit_job:
            try:
                self.after_cancel(self._edit_job)
            except Exception:
                pass
            self.save_current(silent=True)
        if self.dirty:
            ans = messagebox.askyesnocancel(
                "还没写盘",
                "有改动还没保存到词表文件。\n\n选“是”立即保存并重建运行时词表；"
                "选“否”丢弃改动；选“取消”回到窗口。")
            if ans is None:
                return
            if ans:
                self.save()
        self.destroy()