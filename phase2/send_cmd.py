# 向 StudentMain 的所有顶层窗口发送 WM_COMMAND(0x818E)，触发登录框逻辑
import ctypes, ctypes.wintypes as wt, sys, json, time

u = ctypes.windll.user32
P = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
WM_COMMAND = 0x0111
CMD_ID = 0x818E

def windows(pid):
    rows = []
    def cb(h, l):
        p = wt.DWORD()
        u.GetWindowThreadProcessId(h, ctypes.byref(p))
        if p.value != pid:
            return True
        n = u.GetWindowTextLengthW(h)
        t = ""
        if n:
            b = ctypes.create_unicode_buffer(n + 1)
            u.GetWindowTextW(h, b, n + 1)
            t = b.value
        c = ctypes.create_unicode_buffer(256)
        u.GetClassNameW(h, c, 256)
        r = wt.RECT()
        u.GetWindowRect(h, ctypes.byref(r))
        rows.append({"hwnd": h, "vis": bool(u.IsWindowVisible(h)), "cls": c.value,
                     "title": t, "rect": [r.left, r.top, r.right, r.bottom]})
        return True
    u.EnumWindows(P(cb), 0)
    return rows

def main():
    pid = int(sys.argv[1])
    rows = windows(pid)
    print("windows:", len(rows))
    for r in rows:
        ok = u.PostMessageW(r["hwnd"], WM_COMMAND, CMD_ID, 0)
        print("  post WM_COMMAND 0x%X -> hwnd=0x%X cls=%s ok=%s" % (CMD_ID, r["hwnd"], r["cls"], ok))
    time.sleep(2.0)
    after = windows(pid)
    json.dump(after, open(r"F:\Reverse\reverse\reverse_analysis\phase2\after_cmd.json", "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("--- visible after ---")
    for r in after:
        if r["vis"]:
            print("  VIS 0x%X cls=%s title=%r rect=%s" % (r["hwnd"], r["cls"], r["title"], r["rect"]))

if __name__ == "__main__":
    main()
