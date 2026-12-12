# 真实鼠标点击/右键指定坐标，然后枚举窗口变化
import ctypes, ctypes.wintypes as wt, sys, json, time

u = ctypes.windll.user32
P = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP = 0x0002, 0x0004
MOUSEEVENTF_RIGHTDOWN, MOUSEEVENTF_RIGHTUP = 0x0008, 0x0010

def enum():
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
        rows.append({"hwnd": h, "vis": bool(u.IsWindowVisible(h)), "cls": c.value,
                     "title": t, "pid": pid.value, "rect": [r.left, r.top, r.right, r.bottom]})
        return True
    u.EnumWindows(P(cb), 0)
    return rows

def click(x, y, right=False):
    u.SetCursorPos(int(x), int(y))
    time.sleep(0.2)
    if right:
        u.mouse_event(MOUSEEVENTF_RIGHTDOWN, 0, 0, 0, 0)
        time.sleep(0.05)
        u.mouse_event(MOUSEEVENTF_RIGHTUP, 0, 0, 0, 0)
    else:
        u.mouse_event(MOUSEEVENTF_LEFTDOWN, 0, 0, 0, 0)
        time.sleep(0.05)
        u.mouse_event(MOUSEEVENTF_LEFTUP, 0, 0, 0, 0)

def main():
    x = int(sys.argv[1]); y = int(sys.argv[2])
    right = len(sys.argv) > 3 and sys.argv[3] == "right"
    before = {r["hwnd"] for r in enum()}
    click(x, y, right)
    time.sleep(1.5)
    after = enum()
    new = [r for r in after if r["hwnd"] not in before]
    json.dump(after, open(r"F:\Reverse\reverse\reverse_analysis\phase2\after_click.json", "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("click at", x, y, "right" if right else "left")
    print("new windows:", len(new))
    for r in new:
        print("  hwnd=0x%X vis=%d pid=%d cls=%s title=%s rect=%s" % (
            r["hwnd"], r["vis"], r["pid"], r["cls"], r["title"], r["rect"]))
    print("--- all visible ---")
    for r in after:
        if r["vis"]:
            print("  VIS 0x%X pid=%d %s %r %s" % (r["hwnd"], r["pid"], r["cls"], r["title"], r["rect"]))

if __name__ == "__main__":
    main()
