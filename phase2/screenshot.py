# 全屏截图保存为 PNG（纯标准库：ctypes + zlib）
import ctypes, struct, zlib, sys, os

user32 = ctypes.windll.user32
gdi32 = ctypes.windll.gdi32

def grab():
    hdc = user32.GetDC(0)
    w = user32.GetSystemMetrics(0)
    h = user32.GetSystemMetrics(1)
    memdc = gdi32.CreateCompatibleDC(hdc)
    hbmp = gdi32.CreateCompatibleBitmap(hdc, w, h)
    gdi32.SelectObject(memdc, hbmp)
    gdi32.BitBlt(memdc, 0, 0, w, h, hdc, 0, 0, 0x00CC0020)
    bmi = ctypes.create_string_buffer(40)
    # BITMAPINFOHEADER, 32bpp top-down
    ctypes.memmove(bmi, struct.pack("<IiiHHIIiiII",
        40, w, -h, 1, 32, 0, 0, 0, 0, 0, 0), 40)
    bufsize = w * h * 4
    buf = ctypes.create_string_buffer(bufsize)
    gdi32.GetDIBits(hdc, hbmp, 0, h, buf, bmi, 0)
    gdi32.DeleteObject(hbmp)
    gdi32.DeleteDC(memdc)
    user32.ReleaseDC(0, hdc)
    return w, h, buf.raw

def write_png(path, w, h, bgra):
    raw = bytearray()
    stride = w * 4
    for y in range(h):
        raw.append(0)
        row = bgra[y*stride:(y+1)*stride]
        # BGRA -> RGB
        out = bytearray(w * 3)
        out[0::3] = row[2::4]
        out[1::3] = row[1::4]
        out[2::3] = row[0::4]
        raw += out
    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 6))
    png += chunk(b"IEND", b"")
    open(path, "wb").write(png)

if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else r"F:\Reverse\reverse\reverse_analysis\phase2\shot.png"
    w, h, data = grab()
    write_png(out, w, h, data)
    print("saved", out, w, "x", h, os.path.getsize(out), "bytes")
