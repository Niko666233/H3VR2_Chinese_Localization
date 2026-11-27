import io
import ast

p = "h3vr2zh/install.py"
s = io.open(p, encoding="utf-8").read()

old = '''        targets = [target_apk] + [os.path.join(target, os.path.basename(h)) for h in hdogs]
        to_backup = []
        for t in targets:
            if not os.path.exists(t):
                continue
            digest = gamemod.md5_file(t)
            hit = gamemod.find_in_backups(broot, os.path.basename(t), digest)
            if hit:
                log(f"  {os.path.basename(t)} 与已有备份一致，跳过备份")
                continue
            to_backup.append(t)'''

new = '''        targets = [target_apk] + [os.path.join(target, os.path.basename(h)) for h in hdogs]
        to_backup = []
        for t in targets:
            if not os.path.exists(t):
                continue
            name = os.path.basename(t)
            digest = gamemod.md5_file(t)
            hit = gamemod.find_in_backups(broot, name, digest)
            if hit:
                log(f"  {name} 与已有备份一致，跳过备份")
                continue
            # 已安装的是“我们自己改过的版本”（汉化 APK / 尺寸变过的 hdog）→ 不把它当原版备份
            ours = False
            if name.endswith(".apk"):
                from .build import looks_patched_apk
                ours = looks_patched_apk(t)
            else:
                same_name = [d for d in gamemod.backup_dirs(broot)
                             if os.path.exists(os.path.join(d, name))]
                if same_name:
                    base = os.path.getsize(os.path.join(same_name[-1], name))
                    ours = base != os.path.getsize(t)
            if ours:
                log(f"  {name} 已是汉化版，跳过备份（原版仍在 out/backup 里）")
                continue
            to_backup.append(t)'''
assert old in s, "未找到备份块"
s = s.replace(old, new, 1)
ast.parse(s)
io.open(p, "w", encoding="utf-8").write(s)
print("install: 不把汉化版当原版备份")