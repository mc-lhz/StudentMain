import socket, struct, time, sys

MAGIC = 0xA5C3
LOCAL_MEDIA_PORT = 9100

def make_header(msg_type, seq=0, payload=b""):
    header = struct.pack(">H B H H", MAGIC, msg_type, seq, len(payload))
    checksum = sum(header) & 0xFFFF
    return header + struct.pack(">H", checksum)

def send_frame(s, msg_type, seq, payload=b""):
    s.sendall(make_header(msg_type, seq, payload) + payload)

def main():
    # 1. 控制面连接
    s = socket.socket()
    s.settimeout(5)
    s.connect(("127.0.0.1", 8090))
    print("[media-test] 控制面已连接 127.0.0.1:8090")
    send_frame(s, 0x01, 0, b"media-test-student")
    send_frame(s, 0x02, 1, b"default")
    send_frame(s, 0x03, 2, b"")  # heartbeat
    time.sleep(0.3)
    # 2. 注册媒体接收端口
    send_frame(s, 0x30, 3, str(LOCAL_MEDIA_PORT).encode("utf-8"))
    print("[media-test] 已注册媒体端口: {}".format(LOCAL_MEDIA_PORT))
    time.sleep(0.3)

    # 3. 监听UDP媒体端口，等待教师端推流
    usock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    usock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    usock.bind(("0.0.0.0", LOCAL_MEDIA_PORT))
    usock.settimeout(5)
    print("[media-test] 等待教师端UDP推流到端口 {} ...".format(LOCAL_MEDIA_PORT))
    try:
        data, addr = usock.recvfrom(65535)
        print("[media-test] 收到媒体帧来自 {}: {} 字节".format(addr, len(data)))
        # 解帧
        if len(data) >= 9:
            magic, mtype, seq, plen = struct.unpack(">H B H H", data[:7])
            checksum = struct.unpack(">H", data[7:9])[0]
            print("[media-test] 帧头: magic=0x{:04X} type=0x{:02X} seq={} len={} checksum=0x{:04X}".format(magic, mtype, seq, plen, checksum))
            print("[media-test] 载荷前16字节: {}".format(data[9:9+min(16,plen)].hex()))
        if magic == MAGIC and mtype == 0x20:
            print("[media-test] 媒体面推流验证通过 (SCREEN_STREAM)")
        else:
            print("[media-test] 警告: 收到非预期帧类型 0x{:02X}".format(mtype))
    except socket.timeout:
        print("[media-test] 超时未收到媒体帧 (教师端可能未启动推流广播)")
    finally:
        usock.close()
        s.close()

if __name__ == "__main__":
    main()
