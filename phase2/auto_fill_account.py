# 自动填写"创建账户"对话框并确定
import ctypes, ctypes.wintypes as wt, sys, time, subprocess, json

u = ctypes.windll.user32
P = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
WM_SETTEXT = 0x000C
WM_COMMAND = 0x0111
BM_CLICK = 0x00F5
IDOK = 1

def windows_of(pid):
    rows = []
    def cb(h, l):
        p = wt.DWORD(); u.GetWindowThreadProcessId(h, ctypes.byref(p))
        if p.value != pid: return True
        n = u.GetWindowTextLengthW(h); t = ""
        if n:
            b = ctypes.create_unicode_buffer(n+1); u.GetWindowTextW(h, b, n+1); t = b.value
        c = ctypes.create_unicode_buffer(256); u.GetClassNameW(h, c, 256)
        rows.append({"hwnd": h, "vis": bool(u.IsWindowVisible(h)), "cls": c.value, "title": t})
        return True
    u.EnumWindows(P(cb), 0)
    return rows

def children(hwnd):
    rows = []
    def cb(h, l):
        c = ctypes.create_unicode_buffer(256); u.GetClassNameW(h, c, 256)
        n = u.GetWindowTextLengthW(h); t = ""
        if n:
            b = ctypes.create_unicode_buffer(n+1); u.GetWindowTextW(h, b, n+1); t = b.value
        rows.append({"hwnd": h, "cls": c.value, "text": t, "id": u.GetDlgCtrlID(h),
                     "vis": bool(u.IsWindowVisible(h)), "en": bool(u.IsWindowEnabled(h))})
        return True
    u.EnumChildWindows(hwnd, P(cb), 0)
    return rows

def find_pid(name):
    o = subprocess.run(["tasklist", "/FI", "IMAGENAME eq "+name, "/FO", "CSV", "/NH"],
                       capture_output=True, text=True, encoding="gbk", errors="replace")
    for line in o.stdout.strip().splitlines():
        parts = line.split(",")
        if len(parts) > 1:
            return int(parts[1].strip('"'))
    return None

def main():
    pid = find_pid("TeacherMain.exe")
    if not pid:
        print("TeacherMain not running"); return 2
    target = None
    for w in windows_of(pid):
        if w["vis"] and w["title"]:
            kids = children(w["hwnd"])
            edits = [k for k in kids if k["cls"].lower() == "edit"]
            if len(edits) >= 2:
                target = (w, kids, edits)
                break
    if not target:
        print("未找到含输入框的可见对话框")
        for w in windows_of(pid):
            if w["vis"]:
                print("  vis 0x%X %s %s" % (w["hwnd"], w["cls"], w["title"]))
        return 3

    w, kids, edits = target
    print("dialog 0x%X title=%s edits=%d" % (w["hwnd"], w["title"], len(edits)))
    for k in kids:
        print("   child 0x%X cls=%s id=%d text=%r" % (k["hwnd"], k["cls"], k["id"], k["text"]))

    values = ["admin", "123456", "123456"]
    for i, e in enumerate(edits[:len(values)]):
        u.SendMessageW(e["hwnd"], WM_SETTEXT, 0, values[i])
        time.sleep(0.15)
    print("已填写:", values[:len(edits)])

    # 点击"确定"按钮
    btn = None
    for k in kids:
        if k["cls"].lower() == "button" and ("确定" in k["text"] or k["id"] == IDOK):
            btn = k; break
    if btn:
        u.SendMessageW(btn["hwnd"], BM_CLICK, 0, 0)
        print("clicked button 0x%X %r" % (btn["hwnd"], btn["text"]))
    else:
        u.PostMessageW(w["hwnd"], WM_COMMAND, IDOK, 0)
        print("posted IDOK")

    time.sleep(2.5)
    print("--- after ---")
    for x in windows_of(pid):
        if x["vis"]:
            try:
                print("  vis 0x%X %s %s" % (x["hwnd"], x["cls"], x["title"]))
            except Exception:
                pass
    return 0

if __name__ == "__main__":
    sys.exit(main())
