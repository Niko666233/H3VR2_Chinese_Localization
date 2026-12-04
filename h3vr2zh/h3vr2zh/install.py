"""把生成好的补丁装进"游戏本体所在位置"：头显（adb）或 Venture 模拟器（本机目录）。

两种目标都会先备份原始文件，随时可以用 `restore` 还原。
"""
import os
import io
import json
import time
import shutil
import struct
import subprocess

from . import game as gamemod

PKG = gamemod.PKG
BACKUP_DIRNAME = "backup"


def _timestamp():
    return time.strftime("%Y%m%d-%H%M%S")


def _copy(src, dst, log):
    size = os.path.getsize(src)
    log(f"  复制 {os.path.basename(src)}（{size / 1e9:.2f} GB）-> {dst}")
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    tmp = dst + ".part"
    with open(src, "rb") as fi, open(tmp, "wb") as fo:
        while True:
            chunk = fi.read(16 * 1024 * 1024)
            if not chunk:
                break
            fo.write(chunk)
    os.replace(tmp, dst)


def patch_plan_sizes(game_dir, names_sizes):
    """Venture 用 plan.json 里记录的字节数判断安装是否完整，替换文件后要同步大小。"""
    p = os.path.join(game_dir, "plan.json")
    if not os.path.exists(p):
        return False
    try:
        doc = json.load(open(p, encoding="utf-8"))
    except Exception:
        return False
    changed = False
    for f in doc.get("files", []):
        n = f.get("name")
        if n in names_sizes and f.get("size") != names_sizes[n]:
            f["size"] = names_sizes[n]
            changed = True
    if changed:
        json.dump(doc, open(p, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    return changed


def _backup(paths, backup_root, log):
    os.makedirs(backup_root, exist_ok=True)
    manifest = {"time": _timestamp(), "files": []}
    for src in paths:
        if not os.path.exists(src):
            continue
        dst = os.path.join(backup_root, os.path.basename(src))
        _copy(src, dst, log)
        manifest["files"].append({"original": src, "backup": dst})
    json.dump(manifest, open(os.path.join(backup_root, "manifest.json"), "w", encoding="utf-8"),
              indent=2, ensure_ascii=False)
    return backup_root


def _newest_backup():
    root = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "out", "backup")
    if not os.path.isdir(root):
        return None
    subs = sorted(d for d in os.listdir(root) if os.path.isdir(os.path.join(root, d)))
    return os.path.join(root, subs[-1]) if subs else None


def install_venture(out_dir, log=print, backup_root=None, backup=True):
    games = gamemod.venture_dirs()
    if not games:
        log("✗ 没找到 Venture 的 H3VR2 安装目录")
        return False
    target = games[0]
    apk = gamemod.scan_dir(out_dir)[0]
    hdogs = gamemod.scan_dir(os.path.join(out_dir, "obb"))[1]
    if not apk:
        log(f"✗ {out_dir} 里没有汉化版 APK")
        return False
    target_apk = os.path.join(target, gamemod.APK_NAME)
    import hashlib
    same = (os.path.exists(target_apk) and os.path.getsize(target_apk) == os.path.getsize(apk)
            and hashlib.md5(open(target_apk, "rb").read()).digest()
            == hashlib.md5(open(apk, "rb").read()).digest())
    backup_root = backup_root or os.path.join(out_dir, BACKUP_DIRNAME, _timestamp())
    log(f"目标（Venture）: {target}")
    broot = os.path.join(out_dir, BACKUP_DIRNAME)
    made_backup = False
    if same:
        log("目标已经是当前这版补丁，不重复备份（避免把汉化版当成原版备份）。")
    elif not backup:
        log("已跳过备份（沿用 out/backup 里的原版快照）。")
    else:
        # 按 md5 比对本地已有备份：已装的就是备份里的那份原版，就不用再拷一份（省几 GB 空间）
        targets = [target_apk] + [os.path.join(target, os.path.basename(h)) for h in hdogs]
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
                # 只认「与 out/obb 里我们的产物逐字节相同」才算汉化版。
                # 不能用「跟旧备份大小不同」判断：游戏版本更新后原版 hdog 尺寸也会变，
                # 那样会把新版原版当成汉化版跳过备份，restore 时就会把上一版的数据包塞进来。
                prod = os.path.join(out_dir, "obb", name)
                ours = (os.path.exists(prod) and os.path.getsize(prod) == os.path.getsize(t)
                        and gamemod.md5_file(prod) == digest)
            if ours:
                log(f"  {name} 已是汉化版，跳过备份（原版仍在 out/backup 里）")
                continue
            to_backup.append(t)
        if to_backup:
            log(f"备份 {len(to_backup)} 个文件（与本地备份校验不同）...")
            _backup(to_backup, backup_root, log)
            made_backup = True
        else:
            log("已安装文件与本地备份校验一致，不再重复备份。")

    sizes = {}
    dst_apk = target_apk
    _copy(apk, dst_apk, log)
    sizes[gamemod.APK_NAME] = os.path.getsize(dst_apk)
    for h in hdogs:
        dst = os.path.join(target, os.path.basename(h))
        _copy(h, dst, log)
        sizes[os.path.basename(h)] = os.path.getsize(dst)
    if not hdogs:
        # 轻量包（--no-hdog）：静态资源包不动，那就要把游戏里可能残留的汉化 hdog 换回原版
        orig_dir = _newest_backup()
        if orig_dir:
            for name in gamemod.scan_dir(orig_dir)[1]:
                dst = os.path.join(target, os.path.basename(name))
                if os.path.exists(dst) and os.path.exists(name):
                    same_h = (os.path.getsize(dst) == os.path.getsize(name) and
                              open(dst, "rb").read(1 << 20) == open(name, "rb").read(1 << 20))
                    if not same_h:
                        _copy(name, dst, log)
                        sizes[os.path.basename(name)] = os.path.getsize(dst)
                    else:
                        sizes[os.path.basename(dst)] = os.path.getsize(dst)
    if patch_plan_sizes(target, sizes):
        log("  已同步 plan.json 中的文件大小")
    # 运行时层从 JSON 读词表：装完就把它放到游戏能读的目录（改文案不用重装）
    try:
        from . import runtime as rtmod
        from .tm import TM
        rtmod.write_runtime_dict(TM.load(os.path.join(rtmod.PKG_ROOT, "data")), log=log)
        rtmod.deploy_dict(log=log)
    except Exception as e:
        log(f"  [warn] 词表部署失败：{e}")
    log("✓ 安装完成。")
    if made_backup:
        log(f"  原始文件备份在 {backup_root}")
    log("  还原：python -m h3vr2zh.cli restore")
    return True


def install_adb(out_dir, log=print, backup_root=None):
    adb = gamemod.adb_path()
    if not adb:
        log("✗ 没找到 adb")
        return False
    devs = gamemod.adb_devices(adb)
    if not devs:
        log("✗ 没有检测到头显（请连接 USB 并在头显里允许调试）")
        return False
    apk = gamemod.scan_dir(out_dir)[0]
    hdogs = gamemod.scan_dir(os.path.join(out_dir, "obb"))[1]
    if not apk:
        log(f"✗ {out_dir} 里没有汉化版 APK")
        return False

    backup_root = backup_root or os.path.join(out_dir, BACKUP_DIRNAME, _timestamp())
    os.makedirs(backup_root, exist_ok=True)
    log("备份头显内的存档目录（若存在）...")
    subprocess.run([adb, "pull", f"/sdcard/Android/data/{PKG}", os.path.join(backup_root, "data")],
                   capture_output=True)

    log("安装 APK（签名与官方不同，首次需要卸载原版）...")
    r = subprocess.run([adb, "install", "-r", apk], capture_output=True, text=True)
    log("  " + (r.stdout or r.stderr).strip().splitlines()[-1])
    if r.returncode != 0:
        log("  -r 失败，执行卸载后全新安装（存档已备份，稍后推回）...")
        subprocess.run([adb, "uninstall", PKG], capture_output=True)
        r = subprocess.run([adb, "install", apk], capture_output=True, text=True)
        log("  " + (r.stdout or r.stderr).strip().splitlines()[-1])
        if r.returncode != 0:
            log("✗ APK 安装失败")
            return False
        data_dir = os.path.join(backup_root, "data")
        if os.path.isdir(data_dir) and os.listdir(data_dir):
            log("  推回存档数据...")
            subprocess.run([adb, "shell", "mkdir", "-p", f"/sdcard/Android/data/{PKG}"])
            subprocess.run([adb, "push", os.path.join(data_dir, "."), f"/sdcard/Android/data/{PKG}"],
                           capture_output=True)

    obb = f"/sdcard/Android/obb/{PKG}"
    subprocess.run([adb, "shell", "mkdir", "-p", obb])
    for h in hdogs:
        log(f"推送 {os.path.basename(h)}（大文件，请耐心等待）...")
        r = subprocess.run([adb, "push", h, f"{obb}/{os.path.basename(h)}"], capture_output=True, text=True)
        if r.returncode != 0:
            log("✗ 推送失败：" + (r.stderr or "").strip())
            return False
    log("✓ 安装完成")
    return True


def install(out_dir, target="auto", log=print, backup=True):
    if target == "auto":
        target = "venture" if gamemod.venture_dirs() else "adb"
    if target == "venture":
        return install_venture(out_dir, log=log, backup=backup)
    return install_adb(out_dir, log=log)


def restore(out_dir=None, target="auto", log=print):
    """从最近一次备份还原原始 APK / .hdog / plan.json。"""
    roots = []
    if out_dir:
        roots.append(os.path.join(out_dir, BACKUP_DIRNAME))
    pkg_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    roots.append(os.path.join(pkg_root, "out", BACKUP_DIRNAME))
    for root in roots:
        if not os.path.isdir(root):
            continue
        snaps = sorted(os.listdir(root), reverse=True)
        for snap in snaps:
            mpath = os.path.join(root, snap, "manifest.json")
            if not os.path.exists(mpath):
                continue
            man = json.load(open(mpath, encoding="utf-8"))
            log(f"从备份还原：{snap}")
            sizes = {}
            for item in man["files"]:
                if os.path.exists(item["backup"]):
                    _copy(item["backup"], item["original"], log)
                    sizes[os.path.basename(item["original"])] = os.path.getsize(item["original"])
            target_dir = os.path.dirname(man["files"][0]["original"]) if man["files"] else None
            if target_dir and patch_plan_sizes(target_dir, sizes):
                log("  已同步 plan.json 大小")
            log("✓ 还原完成")
            return True
    log("✗ 没找到可用的备份")
    return False
