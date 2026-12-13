# 把指定窗口前置并截图；同时打印学生端/教师端可见窗口
import ctypes, ctypes.wintypes as wt, sys, json, time, subprocess, os

u = ctypes.windll.user32
P = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
SWP_NOSIZE, SWP_NOMOVE, SWP_SHOWWINDOW = 0x0001, 0x0002, 0x0040
HWND_TOPMOST = -1

def windows_of(pid):
    rows = []
    def cb(h, l):
        p = wt.DWORD(); u.GetWindowThreadProcessId(h, ctypes.byref(p))
        if p.value != pid: return True
        n = u.GetWindowTextLengthW(h); t = ""
        if n:
            b = ctypes.create_unicode_buffer(n+1); u.GetWindowTextW(h, b, n+1); t = b.value
        c = ctypes.create_unicode_buffer(256); u.GetClassNameW(h, c, 256)
        r = wt.RECT(); u.GetWindowRect(h, ctypes.byref(r))
        rows.append({"hwnd": h, "vis": bool(u.IsWindowVisible(h)), "cls": c.value, "title": t,
                     "rect": [r.left, r.top, r.right, r.bottom]})
        return True
    u.EnumWindows(P(cb), 0)
    return rows

def pids(name):
    try:
        out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq "+name, "/FO", "CSV", "/NH"],
                             capture_output=True, text=True, timeout=10, encoding="gbk", errors="replace")
        res = []
        for line in out.stdout.strip().splitlines():
            parts = line.split(",")
            if len(parts) > 1 and parts[0].strip('"').lower() == name.lower():
                res.append(int(parts[1].strip('"')))
        return res
    except Exception:
        return []

def main():
    arg = sys.argv[1] if len(sys.argv) > 1 else "0"
    hwnd = 0
    if arg.lower().startswith("teacher") or arg.lower().startswith("student"):
        target = "TeacherMain.exe" if arg.lower().startswith("teacher") else "StudentMain.exe"
        for pid in pids(target):
            cands = [r for r in windows_of(pid) if r["vis"] and r["title"]]
            if cands:
                hwnd = cands[0]["hwnd"]
                print("auto-picked %s hwnd=0x%X title=%s" % (target, hwnd, cands[0]["title"]))
                break
    else:
        hwnd = int(arg, 0)
    if hwnd:
        u.ShowWindow(hwnd, 9)  # SW_RESTORE
        u.SetWindowPos(hwnd, HWND_TOPMOST, 60, 60, 0, 0, SWP_NOSIZE | SWP_SHOWWINDOW)
        u.SetForegroundWindow(hwnd)
        u.BringWindowToTop(hwnd)
        time.sleep(1.0)
        print("foreground done for 0x%X" % hwnd)
    for name in ("TeacherMain.exe", "StudentMain.exe"):
        for pid in pids(name):
            print("== %s pid=%d ==" % (name, pid))
            for r in windows_of(pid):
                if r["vis"] or r["title"]:
                    try:
                        print("   vis=%d 0x%X %s %s %s" % (r["vis"], r["hwnd"], r["cls"], r["title"], r["rect"]))
                    except Exception:
                        pass

if __name__ == "__main__":
    main()
