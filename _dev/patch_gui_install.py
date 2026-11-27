import io
import ast

# ---------- gui.py：字体下拉显示真实内置字体 ----------
p = "h3vr2zh/gui.py"
s = io.open(p, encoding="utf-8").read()
old = '''        items = [("内置 Noto Sans SC（推荐，已预编译）", None, 0)]'''
new = '''        # 内置字体名从 data/font_meta.json 读，别再把 Noto 写死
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
        items = [(builtin_label, None, 0)]'''
assert old in s
s = s.replace(old, new, 1)
ast.parse(s)
io.open(p, "w", encoding="utf-8").write(s)

# ---------- install.py：装完把词表部署到游戏可读目录 ----------
p2 = "h3vr2zh/install.py"
t = io.open(p2, encoding="utf-8").read()
old2 = '''    if patch_plan_sizes(target, sizes):
        log("  已同步 plan.json 中的文件大小")
    log("✓ 安装完成。")'''
new2 = '''    if patch_plan_sizes(target, sizes):
        log("  已同步 plan.json 中的文件大小")
    # 运行时层从 JSON 读词表：装完就把它放到游戏能读的目录（改文案不用重装）
    try:
        from . import runtime as rtmod
        rtmod.write_runtime_dict(TM.load(os.path.join(os.path.dirname(PKG_ROOT), "data")),
                                 log=log)
        rtmod.deploy_dict(log=log)
    except Exception as e:
        log(f"  [warn] 词表部署失败：{e}")
    log("✓ 安装完成。")'''
assert old2 in t
t = t.replace(old2, new2, 1)
ast.parse(t)
io.open(p2, "w", encoding="utf-8").write(t)
print("gui 字体标签 + install 部署词表 完成")