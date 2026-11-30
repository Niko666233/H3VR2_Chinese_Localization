"""从发布包解压出的副本里跑 doctor / runtime 检查（模拟玩家机器）。"""
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile

ROOT = r"C:/Users/niko6/Desktop/Work/H3VR2_Chinese_Localization"
ZIP = os.path.join(ROOT, "dist", "H3VR2-简体中文补丁工具-0.1.3.zip")

tmp = tempfile.mkdtemp(prefix="zhplay-")
with zipfile.ZipFile(ZIP) as z:
    z.extractall(tmp)
app_dir = os.path.join(tmp, "h3vr2zh")
print("解压后目录:", os.listdir(app_dir))

env = dict(os.environ, PYTHONIOENCODING="utf-8")
r = subprocess.run([sys.executable, "-m", "h3vr2zh.cli", "doctor"], cwd=app_dir,
                   capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
print("--- doctor (exit %d) ---" % r.returncode)
print((r.stdout or "").strip())
if (r.stderr or "").strip():
    print("stderr:", (r.stderr or "").strip()[-600:])

code = (
    "import sys;sys.path.insert(0,'.');"
    "from h3vr2zh import runtime as r;"
    "print('have:', r.have_artifacts());"
    "print('need_rebuild:', r.needs_rebuild());"
    "print('paths:', [__import__('os').path.relpath(p) for p in r.artifacts()])"
)
r2 = subprocess.run([sys.executable, "-c", code], cwd=app_dir, capture_output=True, text=True,
                    encoding="utf-8", errors="replace", env=env)
print("--- runtime from package ---")
print((r2.stdout or "").strip() or (r2.stderr or "").strip()[-400:])

# 缺文件时的报错是否说人话
os.remove(os.path.join(tmp, "scotland2-zh", "build", "libh3vr2zh.so"))
r3 = subprocess.run([sys.executable, "-c", code], cwd=app_dir, capture_output=True, text=True,
                    encoding="utf-8", errors="replace", env=env)
print("--- 删掉 .so 后 ---")
print(((r3.stdout or "") + (r3.stderr or "")).strip()[-500:])

shutil.rmtree(tmp, ignore_errors=True)
