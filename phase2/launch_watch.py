# 无人值守启动器：运行目标 exe，实时监控窗口与进程退出码
import ctypes, ctypes.wintypes as wt, subprocess, time, sys, os, glob

user32 = ctypes.windll.user32
WNDENUMPROC = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)

def windows():
    out = []
    def cb(hwnd, lparam):
        if not user32.IsWindowVisible(hwnd):
            return True
        n = user32.GetWindowTextLengthW(hwnd)
        if n == 0:
            return True
        buf = ctypes.create_unicode_buffer(n + 1)
        user32.GetWindowTextW(hwnd, buf, n + 1)
        t = buf.value.strip()
        if not t:
            return True
        cls = ctypes.create_unicode_buffer(256)
        user32.GetClassNameW(hwnd, cls, 256)
        pid = wt.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        out.append((hwnd, t, cls.value, pid.value))
        return True
    user32.EnumWindows(WNDENUMPROC(cb), 0)
    return out

def pname(pid):
    try:
        r = subprocess.run(["tasklist", "/FI", "PID eq %d" % pid, "/FO", "CSV", "/NH"],
                           capture_output=True, text=True, timeout=5, encoding="gbk", errors="replace")
        ln = r.stdout.strip().splitlines()
        if ln:
            return ln[0].split(",")[0].strip('"')
    except Exception:
        pass
    return "?"

KEYS = ["登录", "登陆", "学生", "连接", "电子教室", "课堂", "输入", "密码", "服务器",
        "login", "student", "connect", "class", "topdomain", "mythware", "password", "server"]

def hit(title):
    t = title.lower()
    return any(k in title for k in KEYS[:9]) or any(k in t for k in KEYS[9:])

def run(target, wait=40):
    logf = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "launch_watch.log"), "a", encoding="utf-8")
    def log(s):
        line = "[%s] %s" % (time.strftime("%H:%M:%S"), s)
        try:
            print(line, flush=True)
        except Exception:
            print(line.encode("gbk", "replace").decode("gbk"), flush=True)
        logf.write(line + "\n"); logf.flush()

    log("=== 启动 %s ===" % target)
    try:
        p = subprocess.Popen([target], cwd=os.path.dirname(target))
    except Exception as e:
        log("启动失败: %r" % (e,))
        return 3
    log("PID=%d" % p.pid)

    seen = set()
    hits = []
    t0 = time.time()
    while time.time() - t0 < wait:
        for hwnd, title, cls, pid in windows():
            key = (title, cls, pid)
            if key in seen:
                continue
            seen.add(key)
            log("窗口: '%s' class=%s pid=%d proc=%s" % (title, cls, pid, pname(pid)))
            if hit(title):
                hits.append((hwnd, title, cls, pid))
                log(">>> 疑似登录/连接窗口: '%s' (pid=%d proc=%s)" % (title, pid, pname(pid)))
        rc = p.poll()
        if rc is not None:
            log("进程退出, 退出码=%d (0x%08X)" % (rc, rc & 0xFFFFFFFF))
            break
        time.sleep(0.4)
    else:
        rc = p.poll()
        log("等待 %ds 结束, 进程%s (退出码=%s)" % (wait, "仍在运行" if rc is None else "已退出", rc))
    log("=== 命中 %d 个疑似窗口 ===" % len(hits))
    return 0 if hits else 2

if __name__ == "__main__":
    target = sys.argv[1] if len(sys.argv) > 1 else r"F:\Reverse\reverse\reverse_analysis\extracted_student\student.exe"
    wait = int(sys.argv[2]) if len(sys.argv) > 2 else 40
    sys.exit(run(target, wait))
