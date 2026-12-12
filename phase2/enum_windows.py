# 枚举窗口（含隐藏），UTF-8 输出到文件，用于无人值守判定登录框
import ctypes, ctypes.wintypes as wt, sys, os, json, time, subprocess

u = ctypes.windll.user32
P = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)

def enum_all():
    rows = []
    def cb(h, l):
        n = u.GetWindowTextLengthW(h)
        t = ""
        if n:
            b = ctypes.create_unicode_buffer(n + 1)
            u.GetWindowTextW(h, b, n + 1)
            t = b.value
        c = ctypes.create_unicode_buffer(256)
        u.GetClassNameW(h, c, 256)
        pid = wt.DWORD()
        u.GetWindowThreadProcessId(h, ctypes.byref(pid))
        r = wt.RECT()
        u.GetWindowRect(h, ctypes.byref(r))
        rows.append({
            "hwnd": h, "visible": bool(u.IsWindowVisible(h)),
            "pid": pid.value, "cls": c.value, "title": t,
            "rect": [r.left, r.top, r.right, r.bottom],
            "enabled": bool(u.IsWindowEnabled(h)),
        })
        return True
    u.EnumWindows(P(cb), 0)
    return rows

def main():
    out = sys.argv[1] if len(sys.argv) > 1 else r"F:\Reverse\reverse\reverse_analysis\phase2\windows.json"
    target_pid = int(sys.argv[2]) if len(sys.argv) > 2 else None
    rows = enum_all()
    if target_pid:
        rows = [r for r in rows if r["pid"] == target_pid]
    with open(out, "w", encoding="utf-8") as f:
        json.dump(rows, f, ensure_ascii=False, indent=1)
    # 控制台也输出（避免编码崩溃）
    try:
        for r in rows:
            print("hwnd=0x%X vis=%d pid=%d cls=%s title=%s" % (
                r["hwnd"], r["visible"], r["pid"], r["cls"], r["title"]))
    except Exception:
        pass
    print("written", out, len(rows))

if __name__ == "__main__":
    main()
