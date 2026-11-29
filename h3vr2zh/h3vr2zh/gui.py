"""图形界面：双击启动，四步走完（提取 → 生成 → 安装 → 校验）。只用标准库 tkinter。"""
import os
import sys
import threading
import traceback

from . import game as gamemod
from . import scan as scanmod
from . import build as buildmod
from . import install as installmod
from . import verify as verifymod
from .tm import TM

HERE = os.path.dirname(os.path.abspath(__file__))
PKG_ROOT = os.path.dirname(HERE)


class App:
    def __init__(self, root):
        import tkinter as tk
        from tkinter import ttk, filedialog, scrolledtext
        self.tk = tk
        self.root = root
        self.game_dir = None
        self.busy = False
        root.title("H3VR2 简体中文补丁工具")
        root.geometry("880x600")
        root.minsize(760, 520)

        top = ttk.Frame(root, padding=(12, 10))
        top.pack(fill="x")
        ttk.Label(top, text="游戏位置：").pack(side="left")
        self.lbl = ttk.Label(top, text="检测中…", foreground="#666")
        self.lbl.pack(side="left", fill="x", expand=True)
        ttk.Button(top, text="浏览…", command=self.browse, width=8).pack(side="right")

        fontrow = ttk.Frame(root, padding=(12, 0))
        fontrow.pack(fill="x", pady=(2, 2))
        ttk.Label(fontrow, text="中文字体：").pack(side="left")
        self.font_combo = ttk.Combobox(fontrow, state="readonly", width=52)
        self.font_combo.pack(side="left", padx=(0, 8))
        ttk.Button(fontrow, text="刷新", command=self.load_fonts, width=6).pack(side="left")
        self.lit_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(fontrow, text="汉化代码内文本（实验：等长替换 Resume 等）",
                        variable=self.lit_var).pack(side="left", padx=(12, 0))
        self.rt_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(fontrow, text="包含运行时层（推荐：补齐预制体文本）",
                        variable=self.rt_var).pack(side="left", padx=(12, 0))
        self.font_map = {}

        btns = ttk.Frame(root, padding=(12, 0))
        btns.pack(fill="x", pady=(4, 6))
        self.buttons = []
        for text, fn in (("① 提取文本", self.do_scan),
                         ("② 生成补丁", self.do_build),
                         ("③ 安装", self.do_install),
                         ("④ 校验", self.do_verify),
                         ("校对文本…", self.do_proof),
                         ("还原原版", self.do_restore),
                         ("自检", self.do_doctor)):
            b = ttk.Button(btns, text=text, command=fn, width=12)
            b.pack(side="left", padx=(0, 8))
            self.buttons.append(b)

        self.info = ttk.Label(root, text="", padding=(12, 0), foreground="#444")
        self.info.pack(fill="x")

        self.log = scrolledtext.ScrolledText(root, height=24, wrap="word", font=("Consolas", 9))
        self.log.pack(fill="both", expand=True, padx=12, pady=(6, 12))
        self.write = self.log.insert

        # 字体枚举放在日志控件建好之后：它要打日志，而且历史上正是它在窗口出现前
        # 抛异常（玩家机器上有 4096 字节的假 .ttf）导致「双击没反应」。
        try:
            self.load_fonts()
        except Exception as e:
            self.say(f"[warn] 读系统字体失败（改用内置字体）：{e}")

        self.refresh_game()

    # ------------------------------------------------------------ 工具
    def say(self, *parts):
        msg = " ".join(str(p) for p in parts)
        log = getattr(self, "log", None)
        if log is None:          # 构造过程中还没建日志控件：先打到控制台，别炸
            print(msg)
            return
        log.insert("end", msg + "\n")
        log.see("end")
        try:
            self.root.update_idletasks()
        except Exception:
            pass

    def set_busy(self, flag):
        self.busy = flag
        state = "disabled" if flag else "normal"
        for b in self.buttons:
            b.configure(state=state)
        self.root.update_idletasks()

    def run_bg(self, fn):
        if self.busy:
            return
        def wrapper():
            self.set_busy(True)
            try:
                fn()
            except Exception as e:
                self.say(f"✗ 出错了：{e}")
                self.say(traceback.format_exc(limit=3))
            finally:
                self.set_busy(False)
                self.refresh_stats()
        threading.Thread(target=wrapper, daemon=True).start()

    def refresh_game(self):
        g = gamemod.locate(self.game_dir)
        if g["apk"]:
            self.game_dir = os.path.dirname(g["apk"])
            n_hdog = len(g["hdogs"])
            self.lbl.configure(text=f"{self.game_dir}   （{n_hdog} 个 .hdog 数据包）", foreground="#000")
        else:
            self.lbl.configure(text="没找到游戏，请点『浏览…』选择包含 com.rustltd.h3vr2.apk 的文件夹",
                               foreground="#c00")
        self.refresh_stats()

    def refresh_stats(self):
        text = ""
        ext = os.path.join(PKG_ROOT, "work", "extracted.json")
        if os.path.exists(ext):
            try:
                import json
                d = json.load(open(ext, encoding="utf-8"))
                c = d["meta"]["counts"]
                tm = TM.load(os.path.join(PKG_ROOT, "data"))
                cov = tm.coverage(d)
                parts = []
                for layer in ("i2", "uabp", "uabr"):
                    total, done, _ = cov[layer]
                    parts.append(f"{layer.upper()} {done}/{total}")
                text = "已提取：" + "   ".join(parts)
            except Exception:
                pass
        out = os.path.join(PKG_ROOT, "out")
        if os.path.exists(os.path.join(out, "obb")):
            text += "    ✓ 补丁已生成，可直接安装"
        self.info.configure(text=text)

    # ------------------------------------------------------------ 字体
    def load_fonts(self):
        from . import font as fontmod
        # 内置字体名从 data/font_meta.json 读，别再把 Noto 写死
        builtin_label = "内置中文字体（已预编译）"
        try:
            import json as _json
            _meta = _json.load(open(os.path.join(PKG_ROOT, "data", "font_meta.json"),
                                    encoding="utf-8"))
            _fam = (_meta.get("family") or _meta.get("source") or "").strip()
            if _fam:
                builtin_label = f"内置 {_fam}（已预编译）"
        except Exception:
            pass
        items = [(builtin_label, None, 0)]
        try:
            for label, path, idx in fontmod.list_system_fonts():
                items.append((f"系统：{label}", path, idx))
        except Exception as e:
            self.say(f"  [warn] 枚举系统字体失败：{e}")
        self.font_map = {label: (path, idx) for label, path, idx in items}
        self.font_combo["values"] = [label for label, _, _ in items]
        self.font_combo.current(0)

    def chosen_font(self):
        label = self.font_combo.get()
        path, idx = self.font_map.get(label, (None, 0))
        return path, idx

    def build_font_if_needed(self):
        """选了系统字体就按当前词库重新子集化（需要 fontTools，会自动安装）。"""
        from . import font as fontmod
        path, idx = self.chosen_font()
        if not path:
            return None
        self.say(f"按所选系统字体生成子集：{os.path.basename(path)} #{idx} ...")
        tm = TM.load(os.path.join(PKG_ROOT, "data"))
        chars = set()
        for d in tm.i2.values():
            for k in ("en", "title", "desc"):
                chars.update(d.get(k, ""))
        chars.update("".join(tm.strings.values()))
        chars.update("".join(tm.overrides.values()))
        out_dir = os.path.join(PKG_ROOT, "data", "custom")
        os.makedirs(out_dir, exist_ok=True)
        info = fontmod.build_ttf(chars, os.path.join(out_dir, "zh-CN.ttf"), source_font=path,
                                 font_index=idx, cache_dir=os.path.join(PKG_ROOT, "data", ".cache"),
                                 log=self.say)
        self.say(f"  ✓ 字体子集 {info['bytes']:,} 字节 / {info['glyphs']:,} 字形")
        if info["missing"]:
            self.say(f"  [warn] 该字体缺少 {len(info['missing'])} 个字：{''.join(info['missing'][:20])}")
        return info["path"]

    # ------------------------------------------------------------ 动作
    def browse(self):
        from tkinter import filedialog
        d = filedialog.askdirectory(title="选择包含 com.rustltd.h3vr2.apk 的文件夹")
        if d:
            self.game_dir = d
            self.refresh_game()

    def require_game(self):
        if not self.game_dir:
            self.say("✗ 先指定游戏位置")
            return False
        return True

    def do_scan(self):
        if not self.require_game():
            return
        def job():
            self.say("开始提取文本…")
            scanmod.scan(self.game_dir, os.path.join(PKG_ROOT, "work"), log=self.say)
            self.say("提取完成。")
        self.run_bg(job)

    def do_build(self):
        if not self.require_game():
            return
        def job():
            font_path = self.build_font_if_needed()
            use_rt = bool(self.rt_var.get())
            if use_rt:
                from . import runtime as rtmod
                tm = TM.load(os.path.join(PKG_ROOT, "data"))
                rtmod.write_runtime_dict(tm, log=self.say)
                if rtmod.needs_rebuild():
                    try:
                        rtmod.rebuild(log=self.say)
                    except Exception as e:
                        self.say(f"✗ 运行时层重建失败：{e}")
                        from tkinter import messagebox
                        if not messagebox.askyesno(
                                "运行时层没就绪",
                                "运行时层重建失败，继续生成会得到一个只有静态层的包"
                                "（部分文本会是英文）。还要继续吗？"):
                            return
                        use_rt = False
                else:
                    self.say("  运行时层已是最新的，沿用现有产物")
            self.say("开始生成补丁（会重写 2.6 GB 数据包，请留出磁盘空间）…")
            buildmod.build(self.game_dir, os.path.join(PKG_ROOT, "out"), font_path=font_path,
                           patch_literals=bool(self.lit_var.get()),
                           runtime_layer=use_rt, log=self.say)
            self.say("生成完成，可以点『③ 安装』。")
        self.run_bg(job)

    def do_install(self):
        def job():
            self.say("开始安装…")
            installmod.install(os.path.join(PKG_ROOT, "out"), log=self.say)
        self.run_bg(job)

    def do_verify(self):
        def job():
            tm = TM.load(os.path.join(PKG_ROOT, "data"))
            verifymod.verify_all(os.path.join(PKG_ROOT, "out"),
                                 extracted_path=os.path.join(PKG_ROOT, "work", "extracted.json"),
                                 tm=tm, log=self.say)
        self.run_bg(job)

    def do_restore(self):
        def job():
            installmod.restore(log=self.say)
        self.run_bg(job)

    def do_proof(self):
        from .proof import ProofWindow
        if getattr(self, "_proof_win", None) and self._proof_win.winfo_exists():
            self._proof_win.lift()
            return
        self._proof_win = ProofWindow(self.root, PKG_ROOT, say=self.say)

    def do_doctor(self):
        adb = gamemod.adb_path()
        self.say("环境自检：")
        self.say(f"  Python {sys.version.split()[0]}")
        self.say(f"  adb: {adb or '未找到（仅用头显安装时需要）'}")
        self.say(f"  Venture 游戏目录: {', '.join(gamemod.venture_dirs()) or '未找到'}")
        self.say(f"  当前游戏位置: {self.game_dir or '未找到'}")
        self.say(f"  签名密钥: {'✓' if os.path.exists(os.path.join(PKG_ROOT, 'data', 'h3vr2_zh_signing_key.pem')) else '✗'}")
        self.say(f"  中文字体: {'✓' if os.path.exists(os.path.join(PKG_ROOT, 'data', 'zh-CN.ttf')) else '✗'}")
        self.refresh_game()


def main():
    import tkinter as tk
    root = tk.Tk()
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
