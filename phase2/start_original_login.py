# 一键复现：启动原版学生端并弹出登录框（"设置名称"）
#
# 原理（静态分析 + 动态验证结论）：
#   1) StudentMain.exe 启动时从 HKLM\Software\Topdomain\e-Learning Class V6.0 读 LanguageID。
#      缺失时返回 -1，语言资源（<exe>\\Language\\%04d\\Resource.xml）加载失败，
#      导致 ElcGetString("S_WEBPAGE_BLOCK_PROMPT") 返回 NULL，
#      在 sub_412C90（UTF16->UTF8）内对 NULL 解引用 -> 0xC0000005 @ RVA 0x12CA0。
#   2) 补 LanguageID=2052 后进程可完整初始化：控制栏、各功能对话框全部创建。
#   3) 登录框是 CConnectNameDlg（对话框资源 160），由 sub_43B250 在收到
#      WM_COMMAND(0x818E) 后 DoModal 弹出。消息映射条目位于 .rdata 0x529A7C 附近。
#
# 用法：
#   python phase2\start_original_login.py            # 启动 + 触发登录框
#   python phase2\start_original_login.py --no-cmd   # 只启动，不发命令
#   python phase2\start_original_login.py --exe PATH # 指定 exe

import ctypes, ctypes.wintypes as wt, subprocess, time, sys, os, json, argparse

u = ctypes.windll.user32
P = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
WM_COMMAND = 0x0111
CMD_LOGIN = 0x818E          # -> sub_43B250 -> CConnectNameDlg::DoModal
LOGIN_TITLE = "设置名称"      # 登录框标题
LANG_KEY = r"HKLM\Software\WOW6432Node\Topdomain\e-Learning Class V6.0"
DEFAULT_EXE = r"F:\Reverse\reverse\work\studentmain\StudentMain.exe"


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


def ensure_language_id(value=2052):
    try:
        r = subprocess.run(["reg", "add", LANG_KEY, "/v", "LanguageID",
                            "/t", "REG_DWORD", "/d", str(value), "/f"],
                           capture_output=True, timeout=15)
        ok = r.returncode == 0
        print("[reg] LanguageID=%d -> %s" % (value, "ok" if ok else "FAILED"))
        return ok
    except Exception as e:
        print("[reg] error", e)
        return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--exe", default=DEFAULT_EXE)
    ap.add_argument("--no-cmd", action="store_true")
    ap.add_argument("--timeout", type=int, default=25)
    args = ap.parse_args()

    if not os.path.exists(args.exe):
        print("[x] exe not found:", args.exe)
        return 2

    ensure_language_id()

    # 清理旧实例
    subprocess.run(["taskkill", "/F", "/IM", "StudentMain.exe"], capture_output=True)
    time.sleep(1)

    print("[*] launching", args.exe)
    p = subprocess.Popen([args.exe], cwd=os.path.dirname(args.exe))

    deadline = time.time() + args.timeout
    tops = []
    while time.time() < deadline:
        if p.poll() is not None:
            print("[x] process exited, code=%d (0x%08X)" % (p.returncode, p.returncode & 0xFFFFFFFF))
            return 3
        tops = windows(p.pid)
        if len(tops) >= 5:
            break
        time.sleep(0.5)

    print("[*] windows created:", len(tops), "pid:", p.pid)

    if not args.no_cmd:
        for w in tops:
            u.PostMessageW(w["hwnd"], WM_COMMAND, CMD_LOGIN, 0)
        print("[*] posted WM_COMMAND 0x%X to %d windows" % (CMD_LOGIN, len(tops)))
        time.sleep(2.0)

    tops = windows(p.pid)
    login = [w for w in tops if w["vis"] and LOGIN_TITLE in w["title"]]
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "start_original_login.json")
    json.dump(tops, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    if login:
        for w in login:
            print("[OK] 登录框已弹出: title=%r hwnd=0x%X rect=%s" % (w["title"], w["hwnd"], w["rect"]))
        print("RESULT=LOGIN_DIALOG_SHOWN")
        return 0

    print("[!] 未检测到登录框，可见窗口如下：")
    for w in tops:
        if w["vis"]:
            try:
                print("   VIS 0x%X %s %s %s" % (w["hwnd"], w["cls"], w["title"], w["rect"]))
            except Exception:
                pass
    print("RESULT=NO_LOGIN_DIALOG")
    return 1


if __name__ == "__main__":
    sys.exit(main())
