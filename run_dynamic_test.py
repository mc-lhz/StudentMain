import subprocess, sys, time, os, signal

ROOT = r"F:\Reverse\reverse\reverse_analysis"
STUDENT_DIR = r"F:\Reverse\reverse\studentmain"
PY = r"F:\Python3.9\python.exe"

log_path = os.path.join(ROOT, "teacher_dynamic_test.log")
err_path = os.path.join(ROOT, "teacher_dynamic_test.err")

# 清理旧日志
for p in (log_path, err_path):
    if os.path.exists(p):
        os.remove(p)

# 启动教师端（--no-console）
print("[*] Starting teacher server...")
teacher = subprocess.Popen(
    [PY, "python_teacher\\teacher_server.py", "--no-console"],
    cwd=ROOT,
    stdout=open(log_path, "wb"),
    stderr=open(err_path, "wb"),
)
print("[*] Teacher PID:", teacher.pid)
time.sleep(3)

# 启动原版客户端
print("[*] Starting StudentMain.exe...")
student = subprocess.Popen(
    [os.path.join(STUDENT_DIR, "StudentMain.exe")],
    cwd=STUDENT_DIR,
)
print("[*] StudentMain PID:", student.pid)
time.sleep(10)

# 检查 StudentMain 是否还在运行
student_poll = student.poll()
if student_poll is None:
    print("[RESULT] StudentMain is still running")
else:
    print("[RESULT] StudentMain has exited (code %d)" % student_poll)

# 读取教师端日志
print("=== Teacher log ===")
if os.path.exists(log_path):
    with open(log_path, "rb") as f:
        data = f.read()
    try:
        print(data.decode("utf-8"))
    except:
        print(data.decode("gbk", errors="replace"))
else:
    print("(no log file)")

# 清理教师端
teacher.terminate()
try:
    teacher.wait(timeout=3)
except:
    teacher.kill()
print("=== Test finished ===")
