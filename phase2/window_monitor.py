# 窗口监控器：持续枚举顶层可见窗口，输出新增/变化窗口标题
# 用于无人值守检测"登录框"是否弹出
import ctypes, ctypes.wintypes as wt, time, sys, os

user32 = ctypes.windll.user32
EnumWindows = user32.EnumWindows
GetWindowTextW = user32.GetWindowTextW
GetWindowTextLengthW = user32.GetWindowTextLengthW
IsWindowVisible = user32.IsWindowVisible
GetWindowThreadProcessId = user32.GetWindowThreadProcessId
GetClassNameW = user32.GetClassNameW

WNDENUMPROC = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)

def snapshot():
    out = {}
    def cb(hwnd, lparam):
        if not IsWindowVisible(hwnd):
            return True
        n = GetWindowTextLengthW(hwnd)
        if n == 0:
            return True
        buf = ctypes.create_unicode_buffer(n + 1)
        GetWindowTextW(hwnd, buf, n + 1)
        title = buf.value.strip()
        if not title:
            return True
        cls = ctypes.create_unicode_buffer(256)
        GetClassNameW(hwnd, cls, 256)
        pid = wt.DWORD()
        GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        out[hwnd] = (title, cls.value, pid.value)
        return True
    EnumWindows(WNDENUMPROC(cb), 0)
    return out

def proc_name(pid):
    try:
        import subprocess
        r = subprocess.run(["tasklist", "/FI", "PID eq {}".format(pid), "/FO", "CSV", "/NH"],
                           capture_output=True, text=True, timeout=5)
        line = r.stdout.strip().splitlines()
        if line:
            return line[0].split(",")[0].strip('"')
    except Exception:
        pass
    return "?"

KEYWORDS_ZH = ["登录", "登陆", "学生", "连接", "电子教室", "课堂", "输入"]
KEYWORDS_EN = ["login", "logon", "student", "connect", "class", "topdomain", "mythware"]

def is_login_like(title):
    t = title.lower()
    return any(k in title for k in KEYWORDS_ZH) or any(k in t for k in KEYWORDS_EN)

def main():
    logf = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "window_monitor.log"), "a", encoding="utf-8")
    def log(s):
        line = "[{}] {}".format(time.strftime("%H:%M:%S"), s)
        try:
            print(line, flush=True)
        except UnicodeEncodeError:
            print(line.encode("gbk", "replace").decode("gbk"), flush=True)
        logf.write(line + "\n")
        logf.flush()
    log("=== 窗口监控启动 ===")
    seen = {}
    hits = []
    deadline = time.time() + float(os.environ.get("MONITOR_SECONDS", "180"))
    while time.time() < deadline:
        cur = snapshot()
        for hwnd, (title, cls, pid) in cur.items():
            key = (title, cls, pid)
            if key not in seen:
                seen[key] = time.time()
                log("新窗口: '{}' class={} pid={} proc={} hwnd=0x{:X}".format(
                    title, cls, pid, proc_name(pid), hwnd))
                if is_login_like(title):
                    hits.append((hwnd, title, cls, pid))
                    log(">>> 疑似登录框命中: '{}' (pid={} proc={})".format(title, pid, proc_name(pid)))
        time.sleep(0.7)
    log("=== 监控结束，命中 {} 个疑似登录框 ===".format(len(hits)))
    if hits:
        log("HIT_RESULT=1")
        return 0
    log("HIT_RESULT=0")
    return 2

if __name__ == "__main__":
    sys.exit(main())
