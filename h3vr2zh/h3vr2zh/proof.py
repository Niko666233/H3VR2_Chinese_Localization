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
TRIM_WS = " \t\r\n"


# ------------------------------------------------------------------ 规则模拟
# 与 scotland2-zh/src/main.cpp 的 TranslateCore 对齐，用于校对窗口里「试翻」一句原文：
# 查表（精确 → Trim → 全小写）→ 规则（fullmatch，第一条能展开成功的生效）→
# 多行 / 「A|B」拼串 → 富文本分段。
#   $1..$9  捕获组
#   {t:X}   查词表，查不到整条规则作废
#   {T:X}   查词表，查不到就保留原文
def rt_trim_semi(s):
    return s.rstrip(" ;:")


def rt_ctx(strings, patterns):
    rules = []
    for r in patterns or []:
        try:
            rules.append((re.compile(r["re"]), r["zh"]))
        except (re.error, KeyError):
            continue
    lower = {}
    for k, v in (strings or {}).items():
        k2 = (k or "").strip().lower()
        if k2 and v:
            lower[k2] = v
    return {"strings": strings or {}, "rules": rules, "lower": lower}


def rt_lookup(s, ctx):
    if not s:
        return None
    table = ctx["strings"]
    if s in table:
        return table[s]
    t = s.strip()
    if t in table:
        return table[t]
    return ctx["lower"].get(t.lower())


def rt_expand(tpl, m, ctx, depth=0):
    out = []
    i, n = 0, len(tpl)
    while i < n:
        ch = tpl[i]
        if ch == "$" and i + 1 < n and tpl[i + 1].isdigit():
            k = int(tpl[i + 1])
            out.append((m.group(k) or "") if k <= m.re.groups else "")
            i += 2
            continue
        head = tpl[i:i + 3]
        if head in ("{t:", "{T:"):
            close = tpl.find("}", i)
            if close < 0:
                return None
            spec = tpl[i + 3:close]
            if len(spec) == 2 and spec[0] == "$" and spec[1].isdigit():
                k = int(spec[1])
                if k > m.re.groups:
                    return None
                word = m.group(k) or ""
            else:
                word = spec
            word = rt_trim_semi(word)
            hit = rt_lookup(word, ctx)
            if hit is None and depth < 3:
                hit = rt_rules(word, ctx, depth + 1)
            if hit is None:
                if head == "{T:":
                    hit = word
                else:
                    return None
            out.append(hit)
            i = close + 1
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def rt_rules(text, ctx, depth=0):
    for rx, tpl in ctx["rules"]:
        m = rx.fullmatch(text)
        if not m:
            continue
        got = rt_expand(tpl, m, ctx, depth)
        if got is None:
            continue
        return got
    return None


def rt_plain(s, ctx):
    hit = rt_lookup(s, ctx)
    return hit if hit is not None else rt_rules(s, ctx)


def rt_segments(text, ctx):
    if "<" not in text:
        return None
    res, any_hit, i, n = [], False, 0, len(text)
    while i < n:
        if text[i] == "<":
            close = text.find(">", i)
            if close < 0:
                res.append(text[i:])
                break
            res.append(text[i:close + 1])
            i = close + 1
            continue
        nxt = text.find("<", i)
        seg = text[i:] if nxt < 0 else text[i:nxt]
        core = seg.strip(TRIM_WS)
        if not core:
            res.append(seg)
        else:
            lead = seg[:len(seg) - len(seg.lstrip(TRIM_WS))]
            trail = seg[len(lead) + len(core):]
            got = rt_plain(core, ctx)
            if got is None:
                got = rt_plain(rt_trim_semi(core), ctx)
            if got is None:
                res.append(seg)
            else:
                res.append(lead + got + trail)
                any_hit = True
        if nxt < 0:
            break
        i = nxt
    return "".join(res) if any_hit else None


def rt_translate(text, ctx):
    got = rt_plain(text, ctx)
    if got is not None:
        return got
    if "\n" in text or "|" in text:
        sep = "\n" if "\n" in text else "|"
        parts = text.split(sep)
        outs = [rt_plain(p, ctx) for p in parts]
        if any(o is not None for o in outs):
            return sep.join(o if o is not None else p for p, o in zip(parts, outs))
    return rt_segments(text, ctx)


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
        self.current_iid = None
        self.dirty = False
        self._loading = False          # 正在往编辑框里灌文本（这段时间不触发自动保存）
        self._suppress_select = False  # 重建列表后恢复选中时用
        # 「添加顺序」：词表在文件里的先后（旧条目是按字母存的，新加的排最后）
        self._order = {k: i for i, k in enumerate(self.tm.strings)}
        self.patterns = self._load_patterns()
        self._pat_sel = None
        self._pat_loading = False
        self._pat_suppress = False
        self.literals = self._load_literals()
        self._lit_sel = None
        self._lit_loading = False
        self._lit_suppress = False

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

        ttk.Label(bar, text="排序：").pack(side="left", padx=(8, 0))
        self.sort_mode = tk.StringVar(value="原文")
        ttk.Combobox(bar, textvariable=self.sort_mode, width=9, state="readonly",
                     values=["原文", "添加顺序"]).pack(side="left", padx=4)
        self.sort_mode.trace_add("write", lambda *_: self.reload_rows())

        ttk.Button(bar, text="新增词条…", command=self.add_entry).pack(side="right", padx=(4, 0))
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
        # 编辑框每一笔改动立刻写进内存词表（不再有防抖计时器，切行/批量替换/关窗都不会丢）；
        # Ctrl+S 仍然是「保存并重建词表」（写盘）
        self.dst_txt.bind("<<Modified>>", self._on_edit_modified)
        self.dst_txt.bind("<KeyRelease>", lambda _e: self.commit_edit())
        self.dst_txt.bind("<FocusOut>", lambda _e: self.commit_edit(final=True))
        self.bind_all("<Control-s>", lambda _e: self.save())

        self._build_pattern_tab(nb)
        self._build_literal_tab(nb)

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

    def _on_edit_modified(self, _evt=None):
        """<<Modified>> 在 IME 上屏、粘贴、删除时都会触发，比 KeyRelease 可靠。"""
        try:
            changed = self.dst_txt.edit_modified()
        except Exception:
            return
        if not changed:
            return
        self.dst_txt.edit_modified(False)
        self.commit_edit()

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
                             "src": src, "dst": d.get(fld) or self.tm.strings.get(src, ""),
                             "ord": self._order.get(src, len(self._order))})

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
                           "n": 1, "src": src, "dst": self.tm.strings.get(src, ""),
                           "ord": self._order.get(src, len(self._order))}

        for r in self.ext.get("uabr", []):
            src = (r.get("en") or "").strip()
            if not src:
                continue
            ovk = f"uabr|{r.get('bundle', '')}|{r.get('path_id')}"
            if ovk in self.tm.overrides:
                rows.append({"layer": "override", "key": ovk,
                             "loc": f"{r.get('bundle', '')}|{r.get('path_id')}", "n": 1,
                             "src": src, "dst": self.tm.overrides[ovk],
                             "ord": self._order.get(src, len(self._order))})
                continue
            if src in merged:
                merged[src]["n"] += 1
                continue
            merged[src] = {"layer": "uabr", "key": src,
                           "loc": f"{r.get('bundle', '')}|{r.get('path_id')}",
                           "n": 1, "src": src, "dst": self.tm.strings.get(src, ""),
                           "ord": self._order.get(src, len(self._order))}
        rows.extend(merged.values())

        used = {r["src"] for r in rows}
        for k, v in self.tm.strings.items():
            if k not in used:
                rows.append({"layer": "strings", "key": k, "loc": "（资源里没引用，手工新增）",
                             "n": 1, "src": k, "dst": v, "ord": self._order.get(k, len(self._order))})
        return rows

    def reload_rows(self):
        self.commit_edit()          # 重建列表前先把未落地的编辑写进内存
        keep_key = (self.current["layer"], self.current["key"]) if self.current else None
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
        if self.sort_mode.get() == "添加顺序":
            rows.sort(key=lambda r: (r.get("ord", 0), r["layer"]))
        else:
            rows.sort(key=lambda r: (r["layer"], not bool(r["dst"]), -r["n"]))
        self.rows = rows
        self.tree.delete(*self.tree.get_children())
        self.current_iid = None
        self.current = None
        for i, r in enumerate(rows[:5000]):
            mark = "✓" if f"{r['layer']}|{r['key']}" in self.reviewed else ""
            self.tree.insert("", "end", iid=str(i), values=(
                r["layer"], r["loc"][:70], r["src"].replace("\n", "⏎"),
                (r["dst"] or "").replace("\n", "⏎"), r["n"], mark))
        # 重建后把光标放回原来那条（批量替换 / 搜索过滤后不至于跳到顶部）
        restored = False
        if keep_key:
            for i, r in enumerate(rows[:5000]):
                if (r["layer"], r["key"]) == keep_key:
                    self._suppress_select = True
                    try:
                        self.current = r
                        self.current_iid = str(i)
                        self.tree.selection_set(str(i))
                        self.tree.see(str(i))
                        self._load_editor(r)
                        self.hint.configure(text=f"{r['layer']} · {r['key'][:70]}")
                        restored = True
                    finally:
                        self._suppress_select = False
                    break
        if not restored:
            self._loading = True
            try:
                self.src_txt.configure(state="normal")
                self.src_txt.delete("1.0", "end")
                self.src_txt.configure(state="disabled")
                self.dst_txt.delete("1.0", "end")
                self.dst_txt.edit_modified(False)
            finally:
                self._loading = False
            self.hint.configure(text="（没有选中行）")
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
        if self._suppress_select:
            return
        sel = self.tree.selection()
        if not sel:
            return
        iid = sel[0]
        if iid == self.current_iid:
            return
        self.commit_edit(final=True)   # 切行前先把当前这行落进内存
        self.current = self.rows[int(iid)]
        self.current_iid = iid
        self.only_this.set(self.current["layer"] == "override")
        self._load_editor(self.current)
        self.hint.configure(text=f"{self.current['layer']} · {self.current['key'][:70]}")

    def _load_editor(self, row):
        self._loading = True
        try:
            self.src_txt.configure(state="normal")
            self.src_txt.delete("1.0", "end")
            self.src_txt.insert("1.0", row["src"])
            self.src_txt.configure(state="disabled")
            self.dst_txt.delete("1.0", "end")
            self.dst_txt.insert("1.0", row["dst"] or "")
            self.dst_txt.edit_modified(False)
        finally:
            self._loading = False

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

    def _refresh_row_widget(self):
        iid = self.current_iid
        if iid is None or not self.tree.exists(iid):
            return
        vals = list(self.tree.item(iid, "values"))
        vals[3] = (self.current["dst"] or "").replace("\n", "⏎")
        vals[5] = "✓"
        self.tree.item(iid, values=vals)

    def commit_edit(self, final=False):
        """把译文框的内容立刻写进内存词表（没有延迟，切行/批量/关窗都不会丢）。

        final=False：边打字边提交。这时如果框是空的（例如刚全选还没输入），先不动词表，
        免得一次「全选 → 输入」的中间态把已有译文删掉。
        """
        if self._loading or self.current is None:
            return
        value = self.dst_txt.get("1.0", "end").rstrip("\n")
        if value == (self.current["dst"] or ""):
            return
        if not final and not value.strip():
            return
        self._apply(self.current, value, override_only=self.only_this.get())
        self.current["dst"] = value
        self.dirty = True
        self._refresh_row_widget()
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
        self.commit_edit(final=True)   # 先落盘当前这行的输入，免得后面被覆盖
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
            self.commit_edit(final=True)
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

    # ------------------------------------------------------------ 规则（patterns）
    def _patterns_path(self):
        return os.path.join(self.pkg_root, "data", "patterns.json")

    def _load_patterns(self):
        p = self._patterns_path()
        if not os.path.exists(p):
            return []
        try:
            d = json.load(open(p, encoding="utf-8"))
        except Exception as e:
            self.say(f"✗ 读取 patterns.json 失败：{e}")
            return []
        out = []
        for r in (d.get("patterns") or d.get("rules") or []):
            if isinstance(r, dict):
                out.append({"re": str(r.get("re", "")), "zh": str(r.get("zh", ""))})
        return out

    def _save_patterns(self):
        p = self._patterns_path()
        if not self.patterns and not os.path.exists(p):
            return None      # 既没有规则文件也没有规则：别凭空写一张空规则表
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            json.dump({"patterns": [{"re": r["re"], "zh": r["zh"]} for r in self.patterns]},
                      f, ensure_ascii=False, indent=1)
        return p

    def _build_pattern_tab(self, nb):
        tab = ttk.Frame(nb)
        nb.add(tab, text="规则（patterns）")
        self.tab_pat = tab

        head = ttk.Frame(tab, padding=(0, 6))
        head.pack(fill="x")
        ttk.Label(head, foreground="#666", justify="left", wraplength=1100,
                  text="运行时按列表顺序逐条整串匹配（fullmatch），第一条能成功展开的生效。"
                       "$1..$9 = 捕获组；{t:…} 查词表（查不到整条规则作废）；{T:…} 查不到就保留原文。"
                       "改完按 Ctrl+S 或「保存并重建词表」落盘。").pack(side="left")

        cols = ("idx", "re", "zh")
        self.ptree = ttk.Treeview(tab, columns=cols, show="headings", height=12)
        for c, w, t in (("idx", 52, "序号"), ("re", 560, "匹配正则"), ("zh", 600, "译文模板")):
            self.ptree.heading(c, text=t)
            self.ptree.column(c, width=w, anchor="w")
        self.ptree.pack(fill="both", expand=True)
        psb = ttk.Scrollbar(self.ptree, orient="vertical", command=self.ptree.yview)
        self.ptree.configure(yscrollcommand=psb.set)
        psb.place(relx=1.0, rely=0, relheight=1.0, anchor="ne")
        self.ptree.bind("<<TreeviewSelect>>", self.on_pat_select)

        edit = ttk.LabelFrame(tab, text="编辑规则", padding=8)
        edit.pack(fill="x", pady=(6, 0))
        ttk.Label(edit, text="正则").grid(row=0, column=0, sticky="nw")
        self.pat_re = tk.Text(edit, height=2, wrap="none", font=("Consolas", 9))
        self.pat_re.grid(row=0, column=1, sticky="ew", padx=(6, 0))
        ttk.Label(edit, text="模板").grid(row=1, column=0, sticky="nw", pady=(6, 0))
        self.pat_zh = tk.Text(edit, height=2, wrap="word", font=("Microsoft YaHei UI", 10))
        self.pat_zh.grid(row=1, column=1, sticky="ew", padx=(6, 0), pady=(6, 0))
        edit.columnconfigure(1, weight=1)

        ttk.Label(edit, text="测试").grid(row=2, column=0, sticky="w", pady=(6, 0))
        test = ttk.Frame(edit)
        test.grid(row=2, column=1, sticky="ew", pady=(6, 0))
        self.ptest = tk.StringVar()
        ttk.Entry(test, textvariable=self.ptest).pack(side="left", fill="x", expand=True)
        self.ptest.trace_add("write", lambda *_: self._pat_preview())
        self.pat_res = ttk.Label(edit, text="", foreground="#444", justify="left", wraplength=1080)
        self.pat_res.grid(row=3, column=1, sticky="w", pady=(4, 0))
        self.pat_check_lbl = ttk.Label(edit, text="", foreground="#666")
        self.pat_check_lbl.grid(row=3, column=0, sticky="nw", pady=(4, 0))

        btns = ttk.Frame(edit)
        btns.grid(row=4, column=1, sticky="e", pady=(6, 0))
        ttk.Button(btns, text="新增规则", command=self.pat_add).pack(side="left", padx=(0, 6))
        ttk.Button(btns, text="删除这条", command=self.pat_del).pack(side="left", padx=6)
        ttk.Button(btns, text="上移", command=lambda: self.pat_move(-1)).pack(side="left", padx=6)
        ttk.Button(btns, text="下移", command=lambda: self.pat_move(1)).pack(side="left", padx=6)

        for w in (self.pat_re, self.pat_zh):
            w.bind("<<Modified>>", self._on_pat_modified)
        self._rebuild_pat_tree()
        self._pat_preview()

    def on_pat_select(self, _evt=None):
        if self._pat_suppress:
            return
        sel = self.ptree.selection()
        if not sel:
            return
        idx = int(sel[0])
        if idx == self._pat_sel or not (0 <= idx < len(self.patterns)):
            return
        self._pat_commit()          # 切条前先把当前这条写回
        self._pat_sel = idx
        self._pat_load(idx)

    def _pat_load(self, idx):
        self._pat_loading = True
        try:
            r = self.patterns[idx]
            self.pat_re.delete("1.0", "end")
            self.pat_re.insert("1.0", r["re"])
            self.pat_zh.delete("1.0", "end")
            self.pat_zh.insert("1.0", r["zh"])
            self.pat_re.edit_modified(False)
            self.pat_zh.edit_modified(False)
        finally:
            self._pat_loading = False
        self._pat_check()
        self._pat_preview()

    def _on_pat_modified(self, evt=None):
        w = evt.widget if evt is not None else None
        if w is None:
            return
        if not w.edit_modified():
            return
        w.edit_modified(False)
        self._pat_commit()

    def _pat_commit(self):
        if self._pat_loading:
            return
        idx = self._pat_sel
        if idx is None or not (0 <= idx < len(self.patterns)):
            return
        r = self.patterns[idx]
        nre = self.pat_re.get("1.0", "end").rstrip("\n")
        nzh = self.pat_zh.get("1.0", "end").rstrip("\n")
        if nre == r["re"] and nzh == r["zh"]:
            return
        r["re"], r["zh"] = nre, nzh
        self.dirty = True
        if self.ptree.exists(str(idx)):
            self.ptree.item(str(idx), values=(idx + 1, nre, nzh))
        self._pat_check()
        self._pat_preview()

    def _pat_check(self):
        """返回语法错误说明列表；顺手刷新标签。"""
        bad = []
        for i, r in enumerate(self.patterns):
            if not r["re"] or not r["zh"]:
                bad.append((i, "正则或模板是空的"))
                continue
            try:
                re.compile(r["re"])
            except re.error as e:
                bad.append((i, str(e)))
        if hasattr(self, "pat_check_lbl"):
            if bad:
                self.pat_check_lbl.configure(
                    text=f"⚠ {len(bad)} 条编译不过\n首条 #{bad[0][0] + 1}：{bad[0][1]}", foreground="#c00")
            else:
                self.pat_check_lbl.configure(
                    text=f"✓ {len(self.patterns)} 条语法正常", foreground="#080")
        return [f"#{i + 1} {self.patterns[i]['re'][:70]}　（{why}）" for i, why in bad]

    def _rebuild_pat_tree(self):
        self.ptree.delete(*self.ptree.get_children())
        for i, r in enumerate(self.patterns):
            self.ptree.insert("", "end", iid=str(i), values=(i + 1, r["re"], r["zh"]))
        if self._pat_sel is not None and self.ptree.exists(str(self._pat_sel)):
            self._pat_suppress = True
            try:
                self.ptree.selection_set(str(self._pat_sel))
                self.ptree.see(str(self._pat_sel))
            finally:
                self._pat_suppress = False
        self._pat_check()

    def _pat_preview(self):
        if not hasattr(self, "pat_res"):
            return
        text = self.ptest.get()
        if not text.strip():
            self.pat_res.configure(text="（在「测试」里输入一句游戏原文，看它会被翻成什么）", foreground="#999")
            return
        ctx = rt_ctx(self.tm.strings, self.patterns)
        parts = []
        idx = self._pat_sel
        if idx is not None and 0 <= idx < len(self.patterns):
            try:
                m = re.compile(self.patterns[idx]["re"]).fullmatch(text)
            except re.error:
                m = None
            if m is None:
                parts.append("本条：不命中")
            else:
                got = rt_expand(self.patterns[idx]["zh"], m, ctx, 0)
                parts.append("本条：" + (got if got is not None
                                        else "命中但模板里的 {t:…} 查不到词表 → 整条不生效"))
        final = rt_translate(text, ctx)
        parts.append("整条链路：" + (final if final is not None else "词表和规则都没命中 → 保持英文"))
        self.pat_res.configure(text="　｜　".join(parts), foreground="#000" if final else "#666")

    def pat_add(self):
        self._pat_commit()
        self.patterns.append({"re": "^原文$", "zh": "译文"})
        self._pat_sel = len(self.patterns) - 1
        self.dirty = True
        self._rebuild_pat_tree()
        self._pat_load(self._pat_sel)
        self.pat_re.focus_set()

    def pat_del(self):
        idx = self._pat_sel
        if idx is None or not (0 <= idx < len(self.patterns)):
            return
        if not messagebox.askyesno("删除规则",
                                  f"删除第 {idx + 1} 条？\n\n{self.patterns[idx]['re'][:100]}",
                                  parent=self):
            return
        del self.patterns[idx]
        self._pat_sel = min(idx, len(self.patterns) - 1) if self.patterns else None
        self.dirty = True
        self._pat_loading = True
        try:
            self.pat_re.delete("1.0", "end")
            self.pat_zh.delete("1.0", "end")
        finally:
            self._pat_loading = False
        self._rebuild_pat_tree()
        if self._pat_sel is not None:
            self._pat_load(self._pat_sel)
        else:
            self._pat_preview()

    def pat_move(self, delta):
        self._pat_commit()
        idx = self._pat_sel
        if idx is None or not (0 <= idx < len(self.patterns)):
            return
        j = idx + delta
        if not (0 <= j < len(self.patterns)):
            return
        self.patterns[idx], self.patterns[j] = self.patterns[j], self.patterns[idx]
        self._pat_sel = j
        self.dirty = True
        self._rebuild_pat_tree()
        self._pat_load(j)

    # ------------------------------------------------------------ 字面量（literals）
    def _literals_path(self):
        return os.path.join(self.pkg_root, "data", "literals.json")

    def _load_literals(self):
        try:
            from . import literals as litmod
            merged = litmod.load_map(self._literals_path())
        except Exception as e:
            self.say(f"✗ 读取 literals.json 失败：{e}")
            return []
        return [{"en": k, "zh": v} for k, v in merged.items()]

    def _save_literals(self):
        p = self._literals_path()
        if not self.literals:
            return None
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            json.dump({r["en"]: r["zh"] for r in self.literals}, f,
                      ensure_ascii=False, indent=1, sort_keys=True)
        return p

    @staticmethod
    def _lit_pair(r):
        return len(r["en"].encode("utf-8")), len(r["zh"].encode("utf-8"))

    def _build_literal_tab(self, nb):
        tab = ttk.Frame(nb)
        nb.add(tab, text="固定字面量（literals）")
        self.tab_lit = tab

        head = ttk.Frame(tab, padding=(0, 6))
        head.pack(fill="x")
        ttk.Label(head, foreground="#666", justify="left", wraplength=1100,
                  text="编译进 global-metadata 的 C# 字面量，只能「等字节」替换：中文字节数必须和英文完全相同"
                       "（一个汉字 3 字节），差一个字节运行时就直接跳过。带 ✗ 的条目会被跳过，"
                       "可以点「补齐字节」在末尾补空格（换行之后补，看不见）。").pack(side="left")

        cols = ("en", "zh", "bytes", "ok")
        self.ltree = ttk.Treeview(tab, columns=cols, show="headings", height=12)
        for c, w, t in (("en", 420, "原文（C# 字面量）"), ("zh", 400, "译文"),
                        ("bytes", 130, "字节"), ("ok", 56, "等长")):
            self.ltree.heading(c, text=t)
            self.ltree.column(c, width=w, anchor="w")
        self.ltree.pack(fill="both", expand=True)
        lsb = ttk.Scrollbar(self.ltree, orient="vertical", command=self.ltree.yview)
        self.ltree.configure(yscrollcommand=lsb.set)
        lsb.place(relx=1.0, rely=0, relheight=1.0, anchor="ne")
        self.ltree.bind("<<TreeviewSelect>>", self.on_lit_select)

        edit = ttk.LabelFrame(tab, text="编辑字面量", padding=8)
        edit.pack(fill="x", pady=(6, 0))
        ttk.Label(edit, text="原文").grid(row=0, column=0, sticky="nw")
        self.lit_en = tk.Text(edit, height=2, wrap="none", font=("Consolas", 9))
        self.lit_en.grid(row=0, column=1, sticky="ew", padx=(6, 0))
        ttk.Label(edit, text="译文").grid(row=1, column=0, sticky="nw", pady=(6, 0))
        self.lit_zh = tk.Text(edit, height=2, wrap="word", font=("Microsoft YaHei UI", 10))
        self.lit_zh.grid(row=1, column=1, sticky="ew", padx=(6, 0), pady=(6, 0))
        edit.columnconfigure(1, weight=1)

        self.lit_lbl = ttk.Label(edit, text="", foreground="#444")
        self.lit_lbl.grid(row=2, column=1, sticky="w", pady=(4, 0))
        btns = ttk.Frame(edit)
        btns.grid(row=3, column=1, sticky="e", pady=(6, 0))
        ttk.Button(btns, text="新增", command=self.lit_add).pack(side="left", padx=(0, 6))
        ttk.Button(btns, text="删除这条", command=self.lit_del).pack(side="left", padx=6)
        ttk.Button(btns, text="补齐字节", command=self.lit_pad).pack(side="left", padx=6)

        for w in (self.lit_en, self.lit_zh):
            w.bind("<<Modified>>", self._on_lit_modified)
        self._rebuild_lit_tree()

    def on_lit_select(self, _evt=None):
        if self._lit_suppress:
            return
        sel = self.ltree.selection()
        if not sel:
            return
        idx = int(sel[0])
        if idx == self._lit_sel or not (0 <= idx < len(self.literals)):
            return
        self._lit_commit()
        self._lit_sel = idx
        self._lit_load(idx)

    def _lit_load(self, idx):
        self._lit_loading = True
        try:
            r = self.literals[idx]
            self.lit_en.delete("1.0", "end")
            self.lit_en.insert("1.0", r["en"])
            self.lit_zh.delete("1.0", "end")
            self.lit_zh.insert("1.0", r["zh"])
            self.lit_en.edit_modified(False)
            self.lit_zh.edit_modified(False)
        finally:
            self._lit_loading = False
        self._lit_status()

    def _on_lit_modified(self, evt=None):
        w = evt.widget if evt is not None else None
        if w is None:
            return
        if not w.edit_modified():
            return
        w.edit_modified(False)
        self._lit_commit()

    def _lit_commit(self):
        if self._lit_loading:
            return
        idx = self._lit_sel
        if idx is None or not (0 <= idx < len(self.literals)):
            return
        r = self.literals[idx]
        nen = self.lit_en.get("1.0", "end").rstrip("\n")
        nzh = self.lit_zh.get("1.0", "end").rstrip("\n")
        if nen == r["en"] and nzh == r["zh"]:
            return
        r["en"], r["zh"] = nen, nzh
        self.dirty = True
        if self.ltree.exists(str(idx)):
            en_b, zh_b = self._lit_pair(r)
            self.ltree.item(str(idx), values=(
                nen.replace("\n", "⏎"), nzh.replace("\n", "⏎"),
                f"{en_b} / {zh_b}", "✓" if en_b == zh_b else "✗"))
        self._lit_status()

    def _lit_status(self):
        if not hasattr(self, "lit_lbl"):
            return
        idx = self._lit_sel
        if idx is None or not (0 <= idx < len(self.literals)):
            bad = [r for r in self.literals if self._lit_pair(r)[0] != self._lit_pair(r)[1]]
            self.lit_lbl.configure(
                text=f"{len(self.literals)} 条，其中 {len(bad)} 条字节数不等（会被跳过）",
                foreground="#c00" if bad else "#080")
            return
        r = self.literals[idx]
        en_b, zh_b = self._lit_pair(r)
        if en_b == zh_b:
            self.lit_lbl.configure(text=f"✓ 字节数相同（{en_b}），这条会生效", foreground="#080")
        else:
            self.lit_lbl.configure(
                text=f"✗ 英文 {en_b} 字节 / 中文 {zh_b} 字节，差 {zh_b - en_b:+d}，"
                     f"build 会跳过（可点「补齐字节」）", foreground="#c00")

    def _rebuild_lit_tree(self):
        self.ltree.delete(*self.ltree.get_children())
        bad = 0
        for i, r in enumerate(self.literals):
            en_b, zh_b = self._lit_pair(r)
            if en_b != zh_b:
                bad += 1
            self.ltree.insert("", "end", iid=str(i), values=(
                r["en"].replace("\n", "⏎"), r["zh"].replace("\n", "⏎"),
                f"{en_b} / {zh_b}", "✓" if en_b == zh_b else "✗"))
        if self._lit_sel is not None and self.ltree.exists(str(self._lit_sel)):
            self._lit_suppress = True
            try:
                self.ltree.selection_set(str(self._lit_sel))
                self.ltree.see(str(self._lit_sel))
            finally:
                self._lit_suppress = False
        self._lit_status()
        if bad and hasattr(self, "lit_lbl") and self._lit_sel is None:
            self.lit_lbl.configure(
                text=f"{len(self.literals)} 条，其中 {bad} 条字节数不等（build 会跳过）", foreground="#c00")

    def lit_add(self):
        self._lit_commit()
        self.literals.append({"en": "", "zh": ""})
        self._lit_sel = len(self.literals) - 1
        self.dirty = True
        self._rebuild_lit_tree()
        self._lit_load(self._lit_sel)
        self.lit_en.focus_set()

    def lit_del(self):
        idx = self._lit_sel
        if idx is None or not (0 <= idx < len(self.literals)):
            return
        if not messagebox.askyesno("删除字面量",
                                  f"删除这条？\n\n{self.literals[idx]['en'][:80]}", parent=self):
            return
        del self.literals[idx]
        self._lit_sel = min(idx, len(self.literals) - 1) if self.literals else None
        self.dirty = True
        self._lit_loading = True
        try:
            self.lit_en.delete("1.0", "end")
            self.lit_zh.delete("1.0", "end")
        finally:
            self._lit_loading = False
        self._rebuild_lit_tree()
        if self._lit_sel is not None:
            self._lit_load(self._lit_sel)

    def lit_pad(self):
        idx = self._lit_sel
        if idx is None or not (0 <= idx < len(self.literals)):
            return
        r = self.literals[idx]
        en_b, zh_b = self._lit_pair(r)
        if zh_b > en_b:
            messagebox.showwarning("补不了",
                                   f"中文比英文长（差 {zh_b - en_b} 字节），只能先缩短译文。", parent=self)
            return
        if zh_b == en_b:
            return
        r["zh"] = r["zh"] + " " * (en_b - zh_b)
        self._lit_loading = True
        try:
            self.lit_zh.delete("1.0", "end")
            self.lit_zh.insert("1.0", r["zh"])
            self.lit_zh.edit_modified(False)
        finally:
            self._lit_loading = False
        self.dirty = True
        self._rebuild_lit_tree()
        self._lit_load(idx)

    # ------------------------------------------------------------ 手工新增词条
    def add_entry(self):
        """有些文本不进日志（预制体字段/贴图旁的文字），只能自己加一条。"""
        dlg = tk.Toplevel(self)
        dlg.title("新增词条")
        dlg.transient(self)
        dlg.update_idletasks()
        w, h = 640, 300
        x = self.winfo_rootx() + (self.winfo_width() - w) // 2
        y = self.winfo_rooty() + (self.winfo_height() - h) // 2
        dlg.geometry(f"{w}x{h}+{max(x, 0)}+{max(y, 0)}")

        ttk.Label(dlg, text="原文（游戏里显示的英文，完全一致才算命中）", padding=(10, 8)).pack(anchor="w")
        src = tk.Text(dlg, height=3, wrap="word", font=("Consolas", 9))
        src.pack(fill="x", padx=10)
        ttk.Label(dlg, text="译文", padding=(10, 8)).pack(anchor="w")
        dst = tk.Text(dlg, height=3, wrap="word", font=("Microsoft YaHei UI", 10))
        dst.pack(fill="x", padx=10)
        src.focus_set()

        def ok():
            en = src.get("1.0", "end").rstrip(chr(10))
            zh = dst.get("1.0", "end").rstrip(chr(10))
            if not en.strip() or not zh.strip():
                messagebox.showwarning("还没填完", "原文和译文都要填", parent=dlg)
                return
            cur = self.tm.strings.get(en)
            if cur and cur != zh and not messagebox.askyesno(
                    "已有译文", f"「{en}」已有译文：{cur}；要覆盖成「{zh}」吗？", parent=dlg):
                return
            self.tm.strings[en] = zh
            self._order.setdefault(en, len(self._order))
            self.reviewed.add(f"strings|{en}")
            self.dirty = True
            dlg.destroy()
            self.reload_rows()
            self.status.configure(text=f"已新增词条：{en[:36]} → {zh[:24]}（Ctrl+S 写盘）")

        btns = ttk.Frame(dlg)
        btns.pack(pady=10)
        ttk.Button(btns, text="新增", command=ok).pack(side="left", padx=6)
        ttk.Button(btns, text="取消", command=dlg.destroy).pack(side="left", padx=6)
        dlg.bind("<Control-Return>", lambda _e: ok())
        dlg.grab_set()

    # ------------------------------------------------------------ 保存 / CSV
    def save(self):
        self.commit_edit(final=True)
        bad = self._pat_check()
        if bad:
            if not messagebox.askyesno(
                    "规则有语法错误",
                    f"{len(bad)} 条规则的正则编译不过（运行时会被跳过）：\n\n"
                    + "\n".join(bad[:8]) + "\n\n仍然保存？", parent=self):
                return
        ppath = self._save_patterns()
        lpath = self._save_literals()
        self.tm.save(os.path.join(self.pkg_root, "data"))
        json.dump(sorted(self.reviewed), open(self.reviewed_path, "w", encoding="utf-8"),
                  ensure_ascii=False, indent=0)
        rt = _runtime_json(self.pkg_root, self.tm)
        self.dirty = False
        self.reload_rows()
        msg = f"已保存 tm.json（{len(self.tm.strings)} 条译文）"
        if ppath:
            msg += f"、patterns.json（{len(self.patterns)} 条规则）"
        if lpath:
            msg += f"、literals.json（{len(self.literals)} 条字面量）"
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
        self.commit_edit(final=True)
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