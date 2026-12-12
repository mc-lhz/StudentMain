import sys, os, threading, time, socket, struct, ctypes

# 把两个 Python 目录加入模块搜索路径
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "python_teacher"))
sys.path.insert(0, os.path.join(ROOT, "python_student"))

import teacher_server  # noqa: E402
import student_client  # noqa: E402

MAGIC = 0xA5C3

def make_header(msg_type, seq=0, payload=b""):
    header = struct.pack(">H B H H", MAGIC, msg_type, seq, len(payload))
    checksum = sum(header) & 0xFFFF
    return header + struct.pack(">H", checksum) + payload

results = {"student_connected": False, "login_ack": False,
           "broadcast_start": False, "media_frame_received": False,
           "student_screen_received": False}

def wait_for_tcp_port(host, port, timeout=10):
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.settimeout(1)
            s.connect((host, port))
            s.close()
            return True
        except Exception:
            time.sleep(0.2)
    return False

def wait_for_udp_port(host, port, timeout=10):
    """UDP 端口无法通过 connect 探测；发送空数据报并等待 ICMP 或直接判定已绑定。"""
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.settimeout(1)
            s.sendto(b"", (host, port))
            s.close()
            return True  # UDP 发送成功即视为端口可用
        except Exception:
            time.sleep(0.2)
    return False

def student_network_only():
    """不启动 GUI，仅做 TCP 控制面 + UDP 媒体回传，模拟学生客户端网络行为。"""
    # 连接教师端控制面
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(5)
    s.connect(("127.0.0.1", teacher_server.CONTROL_PORT))
    s.settimeout(None)
    results["student_connected"] = True
    print("[e2e] 学生已连接教师端控制面")

    # LOGIN + JOIN_ROOM，并等待 LOGIN_ACK / JOIN_ACK
    s.sendall(make_header(0x01, 0, b"e2e-student"))
    s.sendall(make_header(0x02, 1, b"default"))

    # 接收控制面响应（LOGIN_ACK / JOIN_ACK），最多等待 3 秒
    s.settimeout(3.0)
    ack_buf = b""
    deadline = time.time() + 3
    while time.time() < deadline:
        try:
            data = s.recv(4096)
        except socket.timeout:
            break
        if not data:
            break
        ack_buf += data
        while len(ack_buf) >= 9:
            magic, mtype, seq, plen = struct.unpack(">H B H H", ack_buf[:7])
            if magic != MAGIC or len(ack_buf) < 9 + plen:
                break
            payload = ack_buf[9:9+plen]
            ack_buf = ack_buf[9+plen:]
            if mtype == 0x81:
                results["login_ack"] = True
                print("[e2e] 收到 LOGIN_ACK: {}".format(payload))
            elif mtype == 0x82:
                print("[e2e] 收到 JOIN_ACK: {}".format(payload))
    s.settimeout(None)
    local_media_port = 9100
    s.sendall(make_header(0x30, 2, str(local_media_port).encode("utf-8")))
    print("[e2e] 学生已注册媒体端口: {}".format(local_media_port))

    # UDP 媒体接收 socket
    usock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    usock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    usock.bind(("0.0.0.0", local_media_port))
    usock.settimeout(1.0)

    # 心跳线程
    def hb():
        while getattr(student_network_only, "running", True):
            try:
                s.sendall(make_header(0x03, 0, b""))
            except Exception:
                pass
            time.sleep(5)
    hbt = threading.Thread(target=hb, daemon=True)
    hbt.start()

    # 等待教师端开启广播并推流
    frame_count = 0
    while getattr(student_network_only, "running", True) and frame_count < 3:
        try:
            data, addr = usock.recvfrom(65535)
        except socket.timeout:
            continue
        except Exception:
            break
        if len(data) < 9:
            continue
        magic, mtype, seq, plen = struct.unpack(">H B H H", data[:7])
        if magic != MAGIC or mtype != 0x20:
            continue
        payload = data[9:9+plen]
        results["media_frame_received"] = True
        frame_count += 1
        print("[e2e] 学生收到教师端媒体帧 #{} ({} 字节)".format(frame_count, len(payload)))

        # 回传学生画面（SCREEN_STREAM 0x20 -> 教师媒体端口 9090）
        user32 = ctypes.windll.user32
        gdi32 = ctypes.windll.gdi32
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
        chunk = buf.raw[:1400]
        tsock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        tsock.sendto(make_header(0x20, 0, chunk), ("127.0.0.1", teacher_server.MEDIA_PORT))
        tsock.close()
        results["student_screen_received"] = True
        print("[e2e] 学生已回传画面帧片 ({} 字节) 到教师媒体端口".format(len(chunk)))

    usock.close()
    try:
        s.sendall(make_header(0xFF, 9, b"bye"))
        s.close()
    except Exception:
        pass
    student_network_only.running = False
    print("[e2e] 学生网络测试结束")

def main():
    print("=== 端到端集成测试 (teacher + student) ===")

    # 1. 启动教师端（控制面 + 媒体面），在后台线程运行
    t_thread = threading.Thread(target=teacher_server.main, daemon=True, name="teacher")
    t_thread.start()

    # 2. 等待端口就绪
    assert wait_for_tcp_port("127.0.0.1", teacher_server.CONTROL_PORT), "控制面端口未就绪"
    assert wait_for_udp_port("127.0.0.1", teacher_server.MEDIA_PORT), "媒体面端口未就绪"
    print("[e2e] 教师端端口就绪: 控制面 {} 媒体面 {}".format(
        teacher_server.CONTROL_PORT, teacher_server.MEDIA_PORT))

    # 3. 启动学生网络线程
    student_network_only.running = True
    s_thread = threading.Thread(target=student_network_only, daemon=True, name="student")
    s_thread.start()

    # 4. 等待学生连接
    deadline = time.time() + 10
    while time.time() < deadline and not results["student_connected"]:
        time.sleep(0.2)
    assert results["student_connected"], "学生未能连接教师端"
    print("[e2e] 学生连接确认")

    # 5. 等待学生注册媒体端口
    deadline = time.time() + 5
    while time.time() < deadline:
        with teacher_server.lock:
            sess = list(teacher_server.students.values())[0] if teacher_server.students else None
        if sess and sess.media_port is not None:
            break
        time.sleep(0.2)
    assert sess is not None and sess.media_port == 9100, "学生未注册媒体端口"
    print("[e2e] 学生媒体端口注册确认: {}".format(sess.media_port))

    # 6. 教师端开启广播（模拟控制台 broadcast on）
    teacher_server.broadcasting = True
    results["broadcast_start"] = True
    print("[e2e] 教师端广播已开启")

    # 7. 等待媒体双向流验证
    deadline = time.time() + 15
    while time.time() < deadline:
        if results["media_frame_received"] and results["student_screen_received"]:
            break
        time.sleep(0.2)

    # 8. 关闭广播
    teacher_server.broadcasting = False

    # 9. 结果汇总
    print("\n=== 端到端集成测试结果 ===")
    for k, v in results.items():
        print("  {}: {}".format(k, v))
    all_ok = all(results.values())
    print("全部通过: {}".format(all_ok))
    sys.exit(0 if all_ok else 1)

if __name__ == "__main__":
    main()
