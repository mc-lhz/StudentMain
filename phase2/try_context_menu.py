# 对目标窗口发送右键菜单消息，并枚举弹出窗口（菜单 #32768 / 对话框）
import ctypes, ctypes.wintypes as wt, sys, json, time

u = ctypes.windll.user32
P = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
WM_CONTEXTMENU = 0x007B
WM_RBUTTONDOWN = 0x0204
WM_RBUTTONUP = 0x0205

def enum(pids=None):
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
        rows.append({"hwnd": h, "vis": bool(u.IsWindowVisible(h)),
                     "cls": c.value, "title": t, "pid": pid.value})
        return True
    u.EnumWindows(P(cb), 0)
    if pids:
        rows = [r for r in rows if r["pid"] in pids]
    return rows

def main():
    hwnd = int(sys.argv[1], 0)
    pid = int(sys.argv[2]) if len(sys.argv) > 2 else None
    before = {(r["hwnd"]) for r in enum([pid] if pid else None)}
    x, y = 200, 20
    lp = (y << 16) | (x & 0xFFFF)
    u.PostMessageW(hwnd, WM_CONTEXTMENU, hwnd, lp)
    time.sleep(0.6)
    u.PostMessageW(hwnd, WM_RBUTTONDOWN, 2, lp)
    u.PostMessageW(hwnd, WM_RBUTTONUP, 0, lp)
    time.sleep(1.2)
    after = enum([pid] if pid else None)
    new = [r for r in after if r["hwnd"] not in before]
    out = r"F:\Reverse\reverse\reverse_analysis\phase2\after_menu.json"
    json.dump(after, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("new windows:", len(new))
    for r in new:
        print("  hwnd=0x%X vis=%d cls=%s title=%s" % (r["hwnd"], r["vis"], r["cls"], r["title"]))
    print("all:", len(after), "->", out)

if __name__ == "__main__":
    main()
