import socket, struct, time, ctypes, sys

user32 = ctypes.windll.user32
gdi32 = ctypes.windll.gdi32

MAGIC = 0xA5C3
TEACHER_HOST = "127.0.0.1"
TEACHER_CONTROL_PORT = 8090
TEACHER_MEDIA_PORT = 9090
LOCAL_MEDIA_PORT = 9100

def make_header(msg_type, seq=0, payload=b""):
    header = struct.pack(">H B H H", MAGIC, msg_type, seq, len(payload))
    checksum = sum(header) & 0xFFFF
    return header + struct.pack(">H", checksum) + payload

def send_tcp(sock, msg_type, seq, payload=b""):
    sock.sendall(make_header(msg_type, seq, payload))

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
    # 1. TCP 控制面连接 + 登录 + 注册媒体端口
    s = socket.socket()
    s.settimeout(5)
    s.connect((TEACHER_HOST, TEACHER_CONTROL_PORT))
    print("[full-test] TCP 控制面已连接 {}:{}".format(TEACHER_HOST, TEACHER_CONTROL_PORT))
    send_tcp(s, 0x01, 0, b"full-test-student")
    send_tcp(s, 0x02, 1, b"default")
    send_tcp(s, 0x03, 2, b"")
    time.sleep(0.3)
    send_tcp(s, 0x30, 3, str(LOCAL_MEDIA_PORT).encode("utf-8"))
    print("[full-test] 已注册媒体端口: {}".format(LOCAL_MEDIA_PORT))
    time.sleep(0.3)

    # 2. 捕获屏幕并通过 UDP 媒体面发送（分片：前 1400 字节）
    w, h, data = capture_screen()
    print("[full-test] 屏幕 {}x{}, 总 {} 字节".format(w, h, len(data)))
    chunk = data[:1400]
    usock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    usock.sendto(make_header(0x20, 0, chunk), (TEACHER_HOST, TEACHER_MEDIA_PORT))
    print("[full-test] 已通过 UDP 发送学生画面帧片 ({} 字节) 到 {}:{}".format(len(chunk), TEACHER_HOST, TEACHER_MEDIA_PORT))
    usock.close()

    # 3. 心跳并断开
    send_tcp(s, 0x03, 4, b"")
    time.sleep(0.3)
    send_tcp(s, 0xFF, 5, b"bye")
    s.close()
    print("[full-test] 全流程测试完成")

if __name__ == "__main__":
    main()
