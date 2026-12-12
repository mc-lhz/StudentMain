# 模拟教师端服务器 (Python 3.7 / Win7 兼容)
# 角色：作为学生客户端的控制面网关 + 媒体面推流端
# 特性：无服务、无驱动、不污染环境、纯 Python 标准库
# 状态：基于 IDA 静态分析对齐，协议字段暂定
#
# 静态分析关键发现 (StudentMain.exe):
#   - 注册表读取: sub_42D020 (ComlayerAddress, ComlayerPort, AutoLogin, LoginMode)
#                 sub_456900 (SetWebPort)
#   - Socket:     sub_413040 (WSAStartup), sub_413170 (htons/bind/listen/accept)
#                 sub_456BF0 (gethostbyname), connect 被封装在 LibNET30.dll/LibBaseTrans.dll
#   - 加密:       RSA-RIPEMD160 (rsa_bignum_n_bin, RIPEMD160, EVP, Montgomery)
#   - 媒体:       IScreenBroadcastPassive/Active, DecodeFromJPEGBuffer,
#                 EncodeToJPEGBuffer, IStudentFrame, LibRTP20, LibAVCodec52, LibProjector
#   - 组播 IP:    224.20.20.20 (sub_435F70), 224.50.50.42 (sub_5160F0), 224.60.60.43 (sub_445F00)

import socket
import threading
import select
import struct
import time
import os
import sys
import traceback

# ---------- 配置（可通过环境变量或命令行覆盖，无需修改代码） ----------
CONTROL_HOST = os.environ.get("TEACHER_CONTROL_HOST", "0.0.0.0")
CONTROL_PORT = int(os.environ.get("TEACHER_CONTROL_PORT", "8090"))
MEDIA_HOST = os.environ.get("TEACHER_MEDIA_HOST", "0.0.0.0")
MEDIA_PORT = int(os.environ.get("TEACHER_MEDIA_PORT", "9090"))
BUFFER_SIZE = 65535
HEARTBEAT_INTERVAL = 5.0
HEARTBEAT_TIMEOUT = 15.0
PROTOCOL_VERSION = 0x01

# ---------- 协议常量（暂定，需与二进制协议对齐） ----------
MSG_LOGIN      = 0x01
MSG_LOGIN_ACK  = 0x81
MSG_JOIN_ROOM  = 0x02
MSG_JOIN_ACK   = 0x82
MSG_HEARTBEAT  = 0x03
MSG_HEARTBEAT_ACK = 0x83
MSG_BROADCAST_START = 0x10
MSG_BROADCAST_STOP  = 0x11
MSG_SCREEN_STREAM   = 0x20
MSG_STUDENT_SCREEN  = 0x30
MSG_DISCONNECT    = 0xFF
MSG_PROTOCOL_INFO   = 0x80   # 教师端 -> 客户端：协议信息 (版本、媒体端口等)

# ---------- RSA-RIPEMD160 模拟密钥（骨架阶段，不实际验证） ----------
# 原版使用 RSA-RIPEMD160 进行登录认证，此处预置密钥对供后续对齐使用
RSA_MODULUS_HEX = "AABBCCDDEEFF00112233445566778899"  # 占位，需从原版二进制提取真实公钥
RSA_EXPONENT_HEX = "010001"  # 65537

# ---------- 全局状态 ----------
students = {}
rooms = {}
lock = threading.Lock()
running = True
broadcasting = False   # 教师端是否正在推流

def log(msg):
    ts = time.strftime("%H:%M:%S")
    print("[{}] {}".format(ts, msg), flush=True)

# ---------- 协议帧 ----------
def make_header(msg_type, seq=0, payload_len=0):
    magic = 0xA5C3
    header = struct.pack(">H B H H", magic, msg_type, seq, payload_len)
    checksum = sum(header) & 0xFFFF
    return header + struct.pack(">H", checksum)

def parse_header(buf):
    if len(buf) < 9:
        return None
    magic, msg_type, seq, plen = struct.unpack(">H B H H", buf[:7])
    checksum = struct.unpack(">H", buf[7:9])[0]
    if magic != 0xA5C3:
        return None
    if (sum(buf[:7]) & 0xFFFF) != checksum:
        return None
    return {"type": msg_type, "seq": seq, "len": plen}

def send_frame(sock, msg_type, payload=b"", seq=0):
    try:
        header = make_header(msg_type, seq, len(payload))
        sock.sendall(header + payload)
        return True
    except Exception:
        return False

# ---------- 测试图像生成（模拟老师画面） ----------
def make_test_frame(width=1280, height=720, seq=0):
    """生成横向彩色条测试图像（RGB 24bit），带帧序列号标记。"""
    buf = bytearray()
    for y in range(height):
        for x in range(0, width, 3):
            r = (x * 256 // width) & 0xFF
            g = (y * 256 // height) & 0xFF
            b = 128
            buf.extend([r, g, b])
    # 帧序列号写入前 4 字节，便于学生端识别帧是否新鲜
    buf[0:4] = struct.pack("<I", seq & 0xFFFFFFFF)
    return bytes(buf[:1400])

# ---------- 学生会话 ----------
class StudentSession:
    def __init__(self, conn, addr):
        self.conn = conn
        self.addr = addr
        self.name = "student-{}".format(addr[1])
        self.room = None
        self.last_hb = time.time()
        self.connected_at = time.time()
        self.media_port = None
        self.protocol_version = None
        self.lock = threading.Lock()
        self.logged_in = False

    def send(self, msg_type, payload=b""):
        with self.lock:
            return send_frame(self.conn, msg_type, payload)

    def close(self):
        try:
            self.conn.close()
        except Exception:
            pass

def handle_student(conn, addr):
    sess = StudentSession(conn, addr)
    log("学生连接: {}:{}".format(addr[0], addr[1]))
    seq = 0
    buf = b""
    try:
        while running:
            rlist, _, _ = select.select([conn], [], [], 1.0)
            if rlist:
                data = conn.recv(4096)
                if not data:
                    break
                buf += data
                while len(buf) >= 9:
                    hdr = parse_header(buf[:9])
                    if hdr is None:
                        buf = buf[1:]
                        continue
                    need = 9 + hdr["len"]
                    if len(buf) < need:
                        break
                    payload = buf[9:need]
                    buf = buf[need:]
                    seq += 1
                    dispatch_student_msg(sess, hdr["type"], payload, seq)
            if time.time() - sess.last_hb > HEARTBEAT_TIMEOUT:
                log("学生心跳超时: {}:{}".format(addr[0], addr[1]))
                break
    except Exception as e:
        log("学生会话异常 {}:{}: {}".format(addr[0], addr[1], e))
    finally:
        remove_student(sess)
        sess.close()
        log("学生断开: {}:{}".format(addr[0], addr[1]))

def dispatch_student_msg(sess, msg_type, payload, seq):
    if msg_type == MSG_LOGIN:
        # 原版登录使用 RSA-RIPEMD160 加密，此处骨架阶段直接返回 OK
        name = payload.decode("utf-8", errors="replace") if payload else sess.name
        sess.name = name
        sess.logged_in = True
        with lock:
            students[sess.addr] = sess
        log("学生登录: {} ({})".format(sess.name, sess.addr[0]))
        # 返回协议信息（版本、教师端媒体端口等）
        proto_info = struct.pack("<B H H", PROTOCOL_VERSION, MEDIA_PORT, 0)
        sess.send(MSG_LOGIN_ACK, b"OK")
        sess.send(MSG_PROTOCOL_INFO, proto_info)
    elif msg_type == MSG_JOIN_ROOM:
        room_id = payload.decode("utf-8", errors="replace") if payload else "default"
        sess.room = room_id
        with lock:
            rooms.setdefault(room_id, set()).add(sess.addr)
        log("学生加入房间: {} -> {}".format(sess.name, room_id))
        sess.send(MSG_JOIN_ACK, room_id.encode("utf-8"))
    elif msg_type == MSG_HEARTBEAT:
        sess.last_hb = time.time()
        sess.send(MSG_HEARTBEAT_ACK)
    elif msg_type == MSG_STUDENT_SCREEN:
        # 学生注册媒体接收端口（用于老师->学生 UDP 推流）
        try:
            sess.media_port = int(payload.decode("utf-8", errors="replace"))
        except Exception:
            sess.media_port = MEDIA_PORT
        log("学生画面回传元信息: {} media_port={}".format(sess.name, sess.media_port))
        # 回复 ACK，并携带教师端媒体端口供学生端回传画面
        ack_payload = struct.pack("<H", MEDIA_PORT)
        sess.send(MSG_HEARTBEAT_ACK, ack_payload)
    elif msg_type == MSG_DISCONNECT:
        raise ConnectionAbortedError("client requested disconnect")
    else:
        log("未知消息类型 0x{:02X} 来自 {}".format(msg_type, sess.name))

def remove_student(sess):
    with lock:
        students.pop(sess.addr, None)
        if sess.room and sess.room in rooms:
            rooms[sess.room].discard(sess.addr)
            if not rooms[sess.room]:
                del rooms[sess.room]

def control_loop():
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind((CONTROL_HOST, CONTROL_PORT))
    srv.listen(64)
    srv.settimeout(1.0)
    log("教师端控制面监听 {}:{}".format(CONTROL_HOST, CONTROL_PORT))
    while running:
        try:
            conn, addr = srv.accept()
            t = threading.Thread(target=handle_student, args=(conn, addr), daemon=True)
            t.start()
        except socket.timeout:
            continue
        except Exception as e:
            if running:
                log("控制面 accept 异常: {}".format(e))
    srv.close()

def media_loop():
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind((MEDIA_HOST, MEDIA_PORT))
    sock.settimeout(1.0)
    log("教师端媒体面监听 {}:{}".format(MEDIA_HOST, MEDIA_PORT))
    frame_seq = 0
    while running:
        rlist, _, _ = select.select([sock], [], [], 1.0)
        if rlist:
            try:
                data, addr = sock.recvfrom(BUFFER_SIZE)
                log("媒体面收到来自 {}: {} 字节".format(addr, len(data)))
                # 尝试解析学生端回传的媒体帧
                if len(data) >= 9:
                    hdr = parse_header(data[:9])
                    if hdr and hdr["type"] == MSG_SCREEN_STREAM:
                        log("学生端回传媒体帧 seq={} len={}".format(hdr["seq"], hdr["len"]))
            except Exception:
                pass
        # 仅在教师端开启广播时向学生推流
        if not broadcasting:
            time.sleep(0.5)
            continue
        with lock:
            targets = [s for s in students.values() if s.media_port is not None]
        if targets:
            payload = make_test_frame(seq=frame_seq)
            header = make_header(MSG_SCREEN_STREAM, frame_seq, len(payload))
            frame_seq += 1
            for t in targets:
                try:
                    sock.sendto(header + payload, (t.addr[0], t.media_port or MEDIA_PORT))
                except Exception:
                    pass
    sock.close()

def console_loop(enable=True):
    global running
    if not enable:
        # 无交互式终端时：持续运行，不退出
        while running:
            time.sleep(3600)
        return
    log("教师端控制台已就绪。命令：list / broadcast <on|off> / kick <ip> / quit")
    while running:
        try:
            cmd = input("> ").strip()
        except EOFError:
            break
        if not cmd:
            continue
        parts = cmd.split()
        if parts[0] == "list":
            with lock:
                for s in students.values():
                    print("  {} {} room={} hb={:.1f}s media_port={}".format(
                        s.addr[0], s.name, s.room, time.time() - s.last_hb,
                        s.media_port or "-"), flush=True)
        elif parts[0] == "broadcast" and len(parts) == 2:
            on = parts[1] == "on"
            payload = b"START" if on else b"STOP"
            msg_type = MSG_BROADCAST_START if on else MSG_BROADCAST_STOP
            with lock:
                targets = list(students.values())
            for t in targets:
                t.send(msg_type, payload)
            log("广播 {} {}".format("开启" if on else "停止", len(targets), "名学生"))
        elif parts[0] == "kick" and len(parts) == 2:
            target_ip = parts[1]
            with lock:
                for s in list(students.values()):
                    if s.addr[0] == target_ip:
                        t.send(MSG_DISCONNECT, b"kicked")
                        t.close()
                        remove_student(s)
                        log("踢出: {}".format(target_ip))
        elif parts[0] == "quit":
            running = False
            break
        else:
            print("未知命令: {}".format(cmd), flush=True)
    log("控制台退出")

def main(no_console=False):
    threads = [
        threading.Thread(target=control_loop, daemon=True, name="control"),
        threading.Thread(target=media_loop, daemon=True, name="media"),
        threading.Thread(target=console_loop, args=(not no_console,), daemon=False, name="console"),
    ]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    log("教师端已停止")

if __name__ == "__main__":
    try:
        no_console = "--no-console" in sys.argv
        main(no_console=no_console)
    except KeyboardInterrupt:
        running = False
        log("教师端被中断")
