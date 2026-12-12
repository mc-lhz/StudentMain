# 学生客户端 (Python 3.7 / Win7 兼容)
# 角色：连接模拟教师端，接收并弹出可缩放窗口显示老师画面，
#       将本地屏幕作为学生画面回传。
# 特性：纯标准库 (tkinter/socket/ctypes)，无服务、无驱动、不污染环境
# 状态：基于 IDA 静态分析对齐，协议字段暂定
#
# 静态分析关键发现 (StudentMain.exe):
#   - 媒体接收: IScreenBroadcastPassive::CreateInstance, DecodeFromJPEGBuffer,
#               LibAVCodec52 (FFmpeg libavcodec 52), LibProjector (渲染)
#   - 媒体发送: IScreenBroadcastActive::CreateInstance, EncodeToJPEGBuffer,
#               BROADCASTPARAMS, IStudentFrame, LibRTP20 (RTP/UDP)
#   - 音频:       VoIP::IAudioMixerModule, IDSoundRendererModule, IDSoundRendererEnumModule

import socket
import threading
import select
import struct
import time
import os
import sys
import traceback
import tkinter as tk
from tkinter import ttk

import ctypes
from ctypes import wintypes

# ---------- 配置（与教师端对齐，可通过环境变量覆盖） ----------
TEACHER_HOST = os.environ.get("TEACHER_HOST", "127.0.0.1")
CONTROL_PORT = int(os.environ.get("CONTROL_PORT", "8090"))
MEDIA_PORT = int(os.environ.get("MEDIA_PORT", "9090"))
LOCAL_MEDIA_PORT = int(os.environ.get("LOCAL_MEDIA_PORT", "9100"))
STUDENT_NAME = os.environ.get("STUDENT_NAME", "student-py")
ROOM_ID = os.environ.get("ROOM_ID", "default")
RECONNECT_INTERVAL = 3.0
CAPTURE_INTERVAL = 0.1   # 屏幕采集间隔 (秒)

# ---------- 协议常量（与教师端 teacher_server.py 对齐，暂定） ----------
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

BUFFER_SIZE = 65535
MAGIC = 0xA5C3
RTP_MAX_PAYLOAD = 1400   # UDP 单包最大载荷 (以太网 MTU 1500 - IP 头 20 - UDP 头 8 - 帧头 9 ≈ 1463，保守取 1400)

# ---------- Win32 屏幕采集 (ctypes，零第三方依赖) ----------
user32 = ctypes.windll.user32
gdi32 = ctypes.windll.gdi32

def capture_screen():
    """截取主显示器全屏，返回 RGB bytes (width, height, data)。"""
    hdc = user32.GetDC(0)
    width = user32.GetSystemMetrics(0)
    height = user32.GetSystemMetrics(1)
    memdc = gdi32.CreateCompatibleDC(hdc)
    hbmp = gdi32.CreateCompatibleBitmap(hdc, width, height)
    gdi32.SelectObject(memdc, hbmp)
    gdi32.BitBlt(memdc, 0, 0, width, height, hdc, 0, 0, 0x00CC0020)
    bmi = ctypes.create_string_buffer(40)
    ctypes.memmove(bmi, struct.pack("<LLLHHLLLLLL",
        40, width, height, 1, 24, 0, 0, 0, 0, 0, 0), 40)
    bufsize = ((width * 24 + 31) // 32) * 4 * height
    buf = ctypes.create_string_buffer(bufsize)
    gdi32.GetDIBits(hdc, hbmp, 0, height, buf, bmi, 0)
    gdi32.DeleteObject(hbmp)
    gdi32.DeleteDC(memdc)
    user32.ReleaseDC(0, hdc)
    return width, height, buf.raw

def encode_frame_placeholder(width, height, data):
    """占位：返回原始 RGB，后续接入真实编码库（如 EncodeToJPEGBuffer）。"""
    return data

# ---------- 协议帧 ----------
def make_header(msg_type, seq=0, payload_len=0):
    header = struct.pack(">H B H H", MAGIC, msg_type, seq, payload_len)
    checksum = sum(header) & 0xFFFF
    return header + struct.pack(">H", checksum)

def parse_header(buf):
    if len(buf) < 9:
        return None
    magic, msg_type, seq, plen = struct.unpack(">H B H H", buf[:7])
    checksum = struct.unpack(">H", buf[7:9])[0]
    if magic != MAGIC:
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

# ---------- RTP 分片/重组 ----------
def rtp_fragment(msg_type, payload, seq_base, max_payload=RTP_MAX_PAYLOAD):
    """将大载荷拆分为多个 RTP 分片，每个分片带 9 字节帧头 + 分片头。
    
    分片头格式：
      字节 0-1: total_fragments (大端)
      字节 2-3: fragment_index (大端)
    """
    fragments = []
    total = (len(payload) + max_payload - 1) // max_payload
    if total == 0:
        total = 1
    for i in range(total):
        chunk = payload[i * max_payload:(i + 1) * max_payload]
        frag_header = struct.pack(">H H", total, i)
        full_payload = frag_header + chunk
        fragments.append(make_header(msg_type, seq_base + i, len(full_payload)) + full_payload)
    return fragments

def rtp_reassemble(fragments_dict, total_fragments):
    """尝试重组 RTP 分片。返回完整载荷或 None。"""
    if total_fragments <= 0:
        return None
    parts = []
    for i in range(total_fragments):
        if i not in fragments_dict:
            return None
        parts.append(fragments_dict[i])
    return b"".join(parts)

# ---------- 学生客户端 ----------
class StudentClient:
    def __init__(self):
        self.control_sock = None
        self.media_sock = None
        self.running = False
        self.connected = False
        self.seq = 0
        self.recv_buf = b""
        self.broadcasting = False
        self.media_thread = None
        self.hb_thread = None
        self.capture_thread = None
        self.root = None
        self.video_label = None
        self.status_var = None
        self.scale = 1.0
        self.base_image = None      # 原始 PhotoImage (未缩放)
        self.display_image = None   # 当前显示的（可能已缩放）
        self.video_frame = None     # 承载视频的容器 Frame
        # RTP 重组缓存：{frame_seq: {frag_index: payload}}
        self.rtp_cache = {}
        self.rtp_total = {}
        self.teacher_media_port = MEDIA_PORT  # 从 HEARTBEAT_ACK 中获取的教师端媒体端口
        self.protocol_version = None

    def connect_control(self):
        while self.running and not self.connected:
            try:
                sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                sock.settimeout(5.0)
                sock.connect((TEACHER_HOST, CONTROL_PORT))
                sock.settimeout(None)
                self.control_sock = sock
                self.connected = True
                self._append_status("已连接教师端 {}:{}".format(TEACHER_HOST, CONTROL_PORT))
                send_frame(sock, MSG_LOGIN, STUDENT_NAME.encode("utf-8"))
                send_frame(sock, MSG_JOIN_ROOM, ROOM_ID.encode("utf-8"))
                return True
            except Exception as e:
                self._append_status("连接失败 {}，{} 秒后重试".format(e, RECONNECT_INTERVAL))
                time.sleep(RECONNECT_INTERVAL)
        return False

    def control_loop(self):
        while self.running:
            if not self.connected:
                if not self.connect_control():
                    continue
            try:
                rlist, _, _ = select.select([self.control_sock], [], [], 1.0)
                if rlist:
                    data = self.control_sock.recv(4096)
                    if not data:
                        raise ConnectionResetError("control closed")
                    self.recv_buf += data
                    self._drain_control_frames()
            except Exception as e:
                self._append_status("控制面异常: {}".format(e))
                self.connected = False
                self._set_connected(False)
                try:
                    self.control_sock.close()
                except Exception:
                    pass
                self.control_sock = None
                time.sleep(RECONNECT_INTERVAL)

    def _drain_control_frames(self):
        while len(self.recv_buf) >= 9:
            hdr = parse_header(self.recv_buf[:9])
            if hdr is None:
                self.recv_buf = self.recv_buf[1:]
                continue
            need = 9 + hdr["len"]
            if len(self.recv_buf) < need:
                break
            payload = self.recv_buf[9:need]
            self.recv_buf = self.recv_buf[need:]
            self.seq += 1
            self._dispatch_control(hdr["type"], payload)

    def _dispatch_control(self, msg_type, payload):
        if msg_type == MSG_LOGIN_ACK:
            self._append_status("登录成功: {}".format(payload.decode("utf-8", errors="replace")))
            self._set_connected(True)
        elif msg_type == MSG_PROTOCOL_INFO:
            # 教师端返回协议版本、媒体端口等信息
            if len(payload) >= 4:
                self.protocol_version = payload[0]
                self.teacher_media_port = struct.unpack("<H", payload[1:3])[0]
            self._append_status("协议信息: 版本={} 教师媒体端口={}".format(
                self.protocol_version, self.teacher_media_port))
        elif msg_type == MSG_JOIN_ACK:
            room = payload.decode("utf-8", errors="replace")
            self._append_status("加入房间: {}".format(room))
            self._update_detail(room=room)
        elif msg_type == MSG_HEARTBEAT_ACK:
            # HEARTBEAT_ACK 载荷可能携带教师端媒体端口 (2 字节小端)
            if len(payload) >= 2:
                self.teacher_media_port = struct.unpack("<H", payload[:2])[0]
                self._update_detail(media_port=self.teacher_media_port)
        elif msg_type == MSG_BROADCAST_START:
            self.broadcasting = True
            self._append_status("老师开始推流")
            self._update_detail(broadcast="ON")
            self._start_media_receiver()
        elif msg_type == MSG_BROADCAST_STOP:
            self.broadcasting = False
            self._append_status("老师停止推流")
            self._update_detail(broadcast="OFF")
        elif msg_type == MSG_DISCONNECT:
            self._append_status("被服务器断开")
            self.connected = False
            self._set_connected(False)
        else:
            self._append_status("未知控制消息 0x{:02X}".format(msg_type))

    def heartbeat_loop(self):
        while self.running:
            if self.connected and self.control_sock:
                try:
                    send_frame(self.control_sock, MSG_HEARTBEAT, b"")
                except Exception:
                    pass
            time.sleep(5.0)

    def _start_media_receiver(self):
        if self.media_thread and self.media_thread.is_alive():
            return
        self.media_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.media_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            self.media_sock.bind(("0.0.0.0", LOCAL_MEDIA_PORT))
        except Exception as e:
            self._append_status("媒体端口绑定失败: {}".format(e))
            return
        self.media_sock.settimeout(1.0)
        try:
            send_frame(self.control_sock, MSG_STUDENT_SCREEN,
                       str(LOCAL_MEDIA_PORT).encode("utf-8"))
        except Exception:
            pass
        self.media_thread = threading.Thread(target=self._media_recv_loop, daemon=True)
        self.media_thread.start()

    def _media_recv_loop(self):
        while self.running and self.broadcasting:
            try:
                data, addr = self.media_sock.recvfrom(BUFFER_SIZE)
            except socket.timeout:
                continue
            except Exception:
                break
            if len(data) < 9:
                continue
            hdr = parse_header(data[:9])
            if hdr is None or hdr["type"] != MSG_SCREEN_STREAM:
                continue
            full_payload = data[9:9 + hdr["len"]]
            # 解析 RTP 分片头 (total_fragments, fragment_index)
            if len(full_payload) < 4:
                continue
            total_frags, frag_index = struct.unpack(">H H", full_payload[:4])
            chunk_payload = full_payload[4:]
            if total_frags == 1:
                # 单片，直接渲染
                self._push_frame(chunk_payload)
            else:
                # 多片，缓存重组
                frame_seq = hdr["seq"]
                if frame_seq not in self.rtp_cache:
                    self.rtp_cache[frame_seq] = {}
                    self.rtp_total[frame_seq] = total_frags
                self.rtp_cache[frame_seq][frag_index] = chunk_payload
                reassembled = rtp_reassemble(self.rtp_cache[frame_seq], total_frags)
                if reassembled is not None:
                    self._push_frame(reassembled)
                    del self.rtp_cache[frame_seq]
                    del self.rtp_total[frame_seq]

    def _push_frame(self, raw):
        if self.root is None:
            return
        self.root.after(0, lambda: self._render_frame(raw))

    def _render_frame(self, raw):
        if self.video_label is None:
            return
        try:
            width, height = 1280, 720
            expected = width * height * 3
            if len(raw) < expected:
                raw = raw + b"\x00" * (expected - len(raw))

            # 创建原始 PhotoImage
            img = tk.PhotoImage(data=raw, width=width, height=height,
                                format="RGB")
            self.base_image = img

            # 应用缩放（PhotoImage 支持 subsample / zoom，无需 PIL）
            if self.scale != 1.0:
                if self.scale < 1.0:
                    factor = int(round(1.0 / self.scale))
                    disp = img.subsample(factor, factor)
                else:
                    factor = int(round(self.scale))
                    disp = img.zoom(factor, factor)
                self.display_image = disp
            else:
                self.display_image = img

            self.video_label.config(image=self.display_image)
            self.video_label.image = self.display_image  # 保持引用
            self.video_label.config(text="")  # 清空占位文字
            self.zoom_label.config(text="{}%".format(int(self.scale * 100)))
        except Exception:
            pass

    def zoom_in(self):
        self.scale = min(3.0, self.scale + 0.25)
        self._refresh_zoom()

    def zoom_out(self):
        self.scale = max(0.25, self.scale - 0.25)
        self._refresh_zoom()

    def _refresh_zoom(self):
        """用当前缩放比例重新渲染最近一帧。"""
        if self.base_image is not None:
            try:
                if self.scale < 1.0:
                    factor = int(round(1.0 / self.scale))
                    disp = self.base_image.subsample(factor, factor)
                elif self.scale > 1.0:
                    factor = int(round(self.scale))
                    disp = self.base_image.zoom(factor, factor)
                else:
                    disp = self.base_image
                self.display_image = disp
                self.video_label.config(image=self.display_image)
                self.video_label.image = self.display_image
                self.zoom_label.config(text="{}%".format(int(self.scale * 100)))
            except Exception:
                pass

    def _capture_send_loop(self):
        while self.running:
            # 仅在老师推流且学生已连接时回传画面
            if not self.connected or not self.broadcasting:
                time.sleep(0.5)
                continue
            try:
                w, h, data = capture_screen()
                encoded = encode_frame_placeholder(w, h, data)
                # RTP 分片发送（UDP 单包限制）
                fragments = rtp_fragment(MSG_SCREEN_STREAM, encoded, self.seq)
                self.seq += len(fragments)
                if self.media_sock:
                    target_port = self.teacher_media_port or MEDIA_PORT
                    for frag in fragments:
                        try:
                            self.media_sock.sendto(frag, (TEACHER_HOST, target_port))
                        except Exception:
                            pass
            except Exception as e:
                self._append_status("屏幕回传异常: {}".format(e))
            time.sleep(CAPTURE_INTERVAL)

    def _append_status(self, msg):
        ts = time.strftime("%H:%M:%S")
        line = "[{}] {}".format(ts, msg)
        if self.status_var is not None:
            self.root.after(0, lambda: self.status_var.set(line))
        print(line, flush=True)

    def _set_connected(self, connected):
        """更新连接状态指示灯和窗口标题。"""
        self.connected = connected
        if self.root is None:
            return
        if connected:
            def _apply():
                self.status_dot.config(fg="green")
                self.root.title("学生客户端 — 教师画面 (已连接 {})".format(TEACHER_HOST))
            self.root.after(0, _apply)
        else:
            def _apply():
                self.status_dot.config(fg="red")
                self.root.title("学生客户端 — 教师画面 (未连接)")
            self.root.after(0, _apply)

    def _update_detail(self, room=None, broadcast=None, media_port=None):
        """更新底部状态栏详细信息。"""
        if self.detail_var is None:
            return
        parts = []
        if room is not None:
            parts.append("房间: {}".format(room))
        parts.append("媒体: {}".format(LOCAL_MEDIA_PORT))
        if media_port is not None:
            parts.append("教师媒体: {}".format(media_port))
        if broadcast is not None:
            parts.append("广播: {}".format(broadcast))
        self.root.after(0, lambda: self.detail_var.set(" | ".join(parts)))

    def build_gui(self):
        root = tk.Tk()
        root.title("学生客户端 — 教师画面 (未连接)")
        root.geometry("960x700")
        root.minsize(400, 300)

        # ---------- 顶部工具栏 ----------
        top = ttk.Frame(root)
        top.pack(side=tk.TOP, fill=tk.X)

        self.status_var = tk.StringVar(value="等待连接教师端...")
        ttk.Label(top, textvariable=self.status_var, anchor="w").pack(side=tk.LEFT, padx=8, pady=4)

        # 连接状态指示灯
        self.status_dot = tk.Label(top, text="●", fg="gray", font=("Arial", 12))
        self.status_dot.pack(side=tk.LEFT, padx=(0, 8))

        # 缩放控制
        ttk.Label(top, text="缩放:").pack(side=tk.RIGHT, padx=(4, 0))
        ttk.Button(top, text="-", width=2, command=self.zoom_out).pack(side=tk.RIGHT, padx=1)
        self.zoom_label = ttk.Label(top, text="100%", width=5, anchor="center")
        self.zoom_label.pack(side=tk.RIGHT, padx=1)
        ttk.Button(top, text="+", width=2, command=self.zoom_in).pack(side=tk.RIGHT, padx=1)
        ttk.Button(top, text="重连", command=lambda: None).pack(side=tk.RIGHT, padx=6)

        # ---------- 视频显示区（可缩放，带滚动条） ----------
        canvas_frame = ttk.Frame(root)
        canvas_frame.pack(side=tk.TOP, fill=tk.BOTH, expand=True)

        self.video_canvas = tk.Canvas(canvas_frame, bg="black", highlightthickness=0)
        self.video_canvas.pack(side=tk.TOP, fill=tk.BOTH, expand=True)

        # 视频画面标签，居中放置
        self.video_label = tk.Label(self.video_canvas, bg="black",
                                    text="老师画面将在此显示", fg="gray")
        self.video_label.place(relx=0.5, rely=0.5, anchor=tk.CENTER)

        def on_resize(event):
            # 窗口大小变化时保持画面居中
            self.video_label.place(relx=0.5, rely=0.5, anchor=tk.CENTER)
        self.video_canvas.bind("<Configure>", on_resize)

        # ---------- 底部状态栏 ----------
        bottom = ttk.Frame(root)
        bottom.pack(side=tk.BOTTOM, fill=tk.X)
        self.detail_var = tk.StringVar(value="房间: - | 媒体: - | 帧率: -")
        ttk.Label(bottom, textvariable=self.detail_var, anchor="w",
                  font=("Consolas", 9)).pack(side=tk.LEFT, padx=8, pady=2)

        self.root = root
        root.protocol("WM_DELETE_WINDOW", self._on_close)
        return root

    def _on_close(self):
        self.stop()
        try:
            self.root.quit()
        except Exception:
            pass

    def start(self):
        self.running = True
        root = self.build_gui()
        threading.Thread(target=self.control_loop, daemon=True).start()
        threading.Thread(target=self.heartbeat_loop, daemon=True).start()
        threading.Thread(target=self._capture_send_loop, daemon=True).start()
        root.mainloop()
        self.stop()

    def stop(self):
        self.running = False
        self.broadcasting = False
        if self.control_sock:
            try:
                send_frame(self.control_sock, MSG_DISCONNECT, b"bye")
                self.control_sock.close()
            except Exception:
                pass
        if self.media_sock:
            try:
                self.media_sock.close()
            except Exception:
                pass

def main():
    client = StudentClient()
    try:
        client.start()
    except KeyboardInterrupt:
        client.stop()

if __name__ == "__main__":
    main()
