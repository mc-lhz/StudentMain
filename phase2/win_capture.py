# PrintWindow 抓取指定窗口内容为 PNG（不受遮挡影响）
import ctypes, ctypes.wintypes as wt, struct, zlib, sys, os, subprocess

u = ctypes.windll.user32
g = ctypes.windll.gdi32
PW_RENDERFULLCONTENT = 0x00000002

class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [("biSize", wt.DWORD), ("biWidth", wt.LONG), ("biHeight", wt.LONG),
                ("biPlanes", wt.WORD), ("biBitCount", wt.WORD), ("biCompression", wt.DWORD),
                ("biSizeImage", wt.DWORD), ("biXPelsPerMeter", wt.LONG), ("biYPelsPerMeter", wt.LONG),
                ("biClrUsed", wt.DWORD), ("biClrImportant", wt.DWORD)]

def write_png(path, w, h, bgra):
    raw = bytearray()
    stride = w * 4
    for y in range(h):
        raw.append(0)
        row = bgra[y*stride:(y+1)*stride]
        out = bytearray(w * 3)
        out[0::3] = row[2::4]
        out[1::3] = row[1::4]
        out[2::3] = row[0::4]
        raw += out
    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 6))
    png += chunk(b"IEND", b"")
    open(path, "wb").write(png)

def capture(hwnd, out):
    r = wt.RECT()
    u.GetWindowRect(hwnd, ctypes.byref(r))
    w, h = r.right - r.left, r.bottom - r.top
    if w <= 0 or h <= 0:
        print("bad rect", w, h)
        return False
    hdc = u.GetWindowDC(hwnd)
    mem = g.CreateCompatibleDC(hdc)
    bmp = g.CreateCompatibleBitmap(hdc, w, h)
    g.SelectObject(mem, bmp)
    ok = u.PrintWindow(hwnd, mem, PW_RENDERFULLCONTENT)
    if not ok:
        ok = u.PrintWindow(hwnd, mem, 0)
    bi = BITMAPINFOHEADER()
    bi.biSize = ctypes.sizeof(BITMAPINFOHEADER)
    bi.biWidth = w
    bi.biHeight = -h
    bi.biPlanes = 1
    bi.biBitCount = 32
    bi.biCompression = 0
    buf = ctypes.create_string_buffer(w * h * 4)
    g.GetDIBits(mem, bmp, 0, h, buf, ctypes.byref(bi), 0)
    g.DeleteObject(bmp)
    g.DeleteDC(mem)
    u.ReleaseDC(hwnd, hdc)
    write_png(out, w, h, buf.raw)
    print("captured hwnd=0x%X %dx%d printwindow_ok=%s -> %s" % (hwnd, w, h, bool(ok), out))
    return True

def find_visible(pid):
    res = []
    P = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    def cb(h, l):
        p = wt.DWORD(); u.GetWindowThreadProcessId(h, ctypes.byref(p))
        if p.value != pid: return True
        if not u.IsWindowVisible(h): return True
        n = u.GetWindowTextLengthW(h); t = ""
        if n:
            b = ctypes.create_unicode_buffer(n+1); u.GetWindowTextW(h, b, n+1); t = b.value
        r = wt.RECT(); u.GetWindowRect(h, ctypes.byref(r))
        res.append((h, t, (r.right-r.left)*(r.bottom-r.top)))
        return True
    u.EnumWindows(P(cb), 0)
    res.sort(key=lambda x: -x[2])
    return res

if __name__ == "__main__":
    arg = sys.argv[1]
    out = sys.argv[2] if len(sys.argv) > 2 else r"F:\Reverse\reverse\reverse_analysis\phase2\win.png"
    if arg.lower().endswith(".exe"):
        o = subprocess.run(["tasklist", "/FI", "IMAGENAME eq "+arg, "/FO", "CSV", "/NH"],
                           capture_output=True, text=True, encoding="gbk", errors="replace")
        pid = None
        for line in o.stdout.strip().splitlines():
            parts = line.split(",")
            if len(parts) > 1:
                pid = int(parts[1].strip('"'))
                break
        if pid is None:
            print("process not found")
            sys.exit(1)
        cands = find_visible(pid)
        print("pid=%d visible windows=%d" % (pid, len(cands)))
        for h, t, a in cands:
            print("   0x%X area=%d title=%s" % (h, a, t))
        if not cands:
            sys.exit(2)
        hwnd = cands[0][0]
    else:
        hwnd = int(arg, 0)
    ok = capture(hwnd, out)
    sys.exit(0 if ok else 3)
