# 抓取指定窗口为PNG（PrintWindow全内容）
import ctypes, ctypes.wintypes as wt, struct, zlib, sys, os

user32 = ctypes.windll.user32
gdi32 = ctypes.windll.gdi32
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
    user32.GetWindowRect(hwnd, ctypes.byref(r))
    w, h = r.right - r.left, r.bottom - r.top
    if w <= 0 or h <= 0:
        return False
    hdc = user32.GetWindowDC(hwnd)
    mem = gdi32.CreateCompatibleDC(hdc)
    bmp = gdi32.CreateCompatibleBitmap(hdc, w, h)
    gdi32.SelectObject(mem, bmp)
    ok = user32.PrintWindow(hwnd, mem, PW_RENDERFULLCONTENT)
    bi = BITMAPINFOHEADER()
    bi.biSize = ctypes.sizeof(BITMAPINFOHEADER)
    bi.biWidth = w
    bi.biHeight = -h
    bi.biPlanes = 1
    bi.biBitCount = 32
    bi.biCompression = 0
    buf = ctypes.create_string_buffer(w * h * 4)
    gdi32.GetDIBits(mem, bmp, 0, h, buf, ctypes.byref(bi), 0)
    gdi32.DeleteObject(bmp)
    gdi32.DeleteDC(mem)
    user32.ReleaseDC(hwnd, hdc)
    write_png(out, w, h, buf.raw)
    print("captured hwnd=0x%X %dx%d ok=%s -> %s" % (hwnd, w, h, bool(ok), out))
    return True

if __name__ == "__main__":
    import subprocess
    arg = sys.argv[1]
    out = sys.argv[2] if len(sys.argv) > 2 else r"F:\Reverse\reverse\reverse_analysis\phase2\win.png"
    hwnd = int(arg, 0) if not arg.lower().endswith(".exe") else None
    if hwnd is None:
        o = subprocess.run(["tasklist", "/FI", "IMAGENAME eq "+arg, "/FO", "CSV", "/NH"],
                           capture_output=True, text=True, encoding="gbk", errors="replace")
        pid = None
        for line in o.stdout.strip().splitlines():
            parts = line.split(",")
            if len(parts) > 1:
                pid = int(parts[1].strip('"'))
                break
        if pid is None:
            print("process not found"); sys.exit(1)
        P = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
        state = {"best": None}
        def cb(h, l):
            p = wt.DWORD(); user32.GetWindowThreadProcessId(h, ctypes.byref(p))
            if p.value != pid: return True
            if not user32.IsWindowVisible(h): return True
            n = user32.GetWindowTextLengthW(h)
            t = ""
            if n:
                b = ctypes.create_unicode_buffer(n+1); user32.GetWindowTextW(h, b, n+1); t = b.value
            r = wt.RECT(); user32.GetWindowRect(h, ctypes.byref(r))
            area = (r.right - r.left) * (r.bottom - r.top)
            if state["best"] is None or area > state["best"][2]:
                state["best"] = (h, t, area)
            return True
        user32.EnumWindows(P(cb), 0)
        if state["best"] is None:
            print("no visible window"); sys.exit(2)
        hwnd = state["best"][0]
        print("auto-pick hwnd=0x%X title=%s" % (hwnd, state["best"][1]))
    capture(hwnd, out)
