# 枚举指定窗口的所有子控件（class / 文本 / 控件ID / 位置），UTF-8 输出
import ctypes, ctypes.wintypes as wt, sys, json

u = ctypes.windll.user32
P = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)

def children(hwnd):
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
        r = wt.RECT()
        u.GetWindowRect(h, ctypes.byref(r))
        cid = u.GetDlgCtrlID(h)
        rows.append({
            "hwnd": h, "visible": bool(u.IsWindowVisible(h)),
            "cls": c.value, "text": t, "id": cid,
            "rect": [r.left, r.top, r.right, r.bottom],
        })
        return True
    u.EnumChildWindows(hwnd, P(cb), 0)
    return rows

if __name__ == "__main__":
    hwnd = int(sys.argv[1], 0)
    out = sys.argv[2] if len(sys.argv) > 2 else r"F:\Reverse\reverse\reverse_analysis\phase2\children.json"
    rows = children(hwnd)
    json.dump(rows, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("children:", len(rows), "->", out)
