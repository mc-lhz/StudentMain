import socket, struct, time, ctypes, sys

user32 = ctypes.windll.user32
gdi32 = ctypes.windll.gdi32

MAGIC = 0xA5C3
TEACHER_HOST = "127.0.0.1"
TEACHER_MEDIA_PORT = 9090

def make_header(msg_type, seq=0, payload=b""):
    header = struct.pack(">H B H H", MAGIC, msg_type, seq, len(payload))
    checksum = sum(header) & 0xFFFF
    return header + struct.pack(">H", checksum) + payload

def capture_screen():
    hdc = user32.GetDC(0)
    w = user32.GetSystemMetrics(0)
    h = user32.GetSystemMetrics(1)
    memdc = gdi32.CreateCompatibleDC(hdc)
    hbmp = gdi32.CreateCompatibleBitmap(hdc, w, h)
    gdi32.SelectObject(memdc, hbmp)
    gdi32.BitBlt(memdc, 0, 0, w, h, hdc, 0, 0, 0x00CC0020)
    bmi = ctypes.create_string_buffer(40)
    ctypes.memmove(bmi, struct.pack("<LLLHHLLLLLL", 40, w, h, 1, 24, 0, 0, 0, 0, 0, 0), 40)
    bufsize = ((w * 24 + 31) // 32) * 4 * h
    buf = ctypes.create_string_buffer(bufsize)
    gdi32.GetDIBits(hdc, hbmp, 0, h, buf, bmi, 0)
    gdi32.DeleteObject(hbmp)
    gdi32.DeleteDC(memdc)
    user32.ReleaseDC(0, hdc)
    return w, h, buf.raw

def main():
    # 先捕获一帧屏幕
    w, h, data = capture_screen()
    print("[screenshot-test] 屏幕尺寸: {}x{}, 数据: {} 字节".format(w, h, len(data)))

    # 通过 UDP 媒体面发送学生屏幕画面到教师端（SCREEN_STREAM 0x20，分片测试：发前1400字节）
    chunk = data[:1400]
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    header = make_header(0x20, 0, chunk)
    sock.sendto(header, (TEACHER_HOST, TEACHER_MEDIA_PORT))
    print("[screenshot-test] 已向 {}:{} 发送学生画面帧片 (0x20, {} 字节，屏幕总{} 字节)".format(TEACHER_HOST, TEACHER_MEDIA_PORT, len(header), len(data)))
    sock.close()
    print("[screenshot-test] 屏幕回传发送测试完成")

if __name__ == "__main__":
    main()
