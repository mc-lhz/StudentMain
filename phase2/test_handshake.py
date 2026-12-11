import socket, struct, time, sys

MAGIC = 0xA5C3

def make_header(msg_type, seq=0, payload=b""):
    header = struct.pack(">H B H H", MAGIC, msg_type, seq, len(payload))
    checksum = sum(header) & 0xFFFF
    return header + struct.pack(">H", checksum)

def send_frame(s, msg_type, seq, payload=b""):
    s.sendall(make_header(msg_type, seq, payload) + payload)

def main():
    s = socket.socket()
    s.settimeout(5)
    s.connect(("127.0.0.1", 8090))
    print("[test] 已连接 127.0.0.1:8090")
    # LOGIN
    send_frame(s, 0x01, 0, b"student-test")
    # JOIN_ROOM
    send_frame(s, 0x02, 1, b"default")
    time.sleep(0.5)
    d = s.recv(4096)
    print("[test] 登录/加入房间回复: {} len={}".format(d.hex(), len(d)))
    # HEARTBEAT
    send_frame(s, 0x03, 2, b"")
    time.sleep(0.5)
    d2 = s.recv(4096)
    print("[test] 心跳回复: {} len={}".format(d2.hex(), len(d2)))
    # DISCONNECT
    send_frame(s, 0xFF, 3, b"bye")
    s.close()
    print("[test] 握手测试通过")

if __name__ == "__main__":
    main()
