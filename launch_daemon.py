import os
import subprocess

BASE = "/d/proyectos/chambatex"
PY = r"D:\proyectos\chambatex\.venv\Scripts\python.exe"
LOG = r"D:\proyectos\chambatex\datos\chambatex-8100.log"
os.makedirs(os.path.dirname(LOG), exist_ok=True)
logf = open(LOG, "wb")

cmd = [PY, BASE + "/manage.py", "runserver", "127.0.0.1:8100", "--noreload"]
si = subprocess.STARTUPINFO()
si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
si.wShowWindow = subprocess.SW_HIDE
p = subprocess.Popen(
    cmd,
    cwd=BASE,
    stdout=logf,
    stderr=logf,
    stdin=subprocess.DEVNULL,
    startupinfo=si,
)
print("SPAWNED pid=%d" % p.pid)
