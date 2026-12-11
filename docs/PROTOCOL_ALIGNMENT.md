# 协议对齐文档 — Python 教师端 ↔ 原版学生客户端
#
# 基于 IDA 静态分析结果（StudentMain.exe），将 Python 教师端协议
# 与原版客户端对齐。所有字段/帧格式为“暂定”，需在动态验证阶段
# 与原版实际流量对齐后调整。

# ============================================================
# 1. 底层帧格式（控制面 TCP，9 字节头 + 载荷）
# ============================================================
#
#   字节 0-1:  magic      0xA5C3 (大端)
#   字节 2:   msg_type    1 字节 (见下表)
#   字节 3-4: seq         2 字节 (大端)
#   字节 5-6: payload_len 2 字节 (大端)
#   字节 7-8: checksum    (sum(前7字节) & 0xFFFF) 大端
#   字节 9+:  payload     变长
#
# Python 实现：teacher_server.py make_header/parse_header，
# student_client.py 保持一致。

# ============================================================
# 2. 消息类型 (msg_type)
# ============================================================
#
# 客户端 -> 教师端:
#   0x01 LOGIN            payload: UTF-8 学生姓名 (ConnectName/LoginUser)
#   0x02 JOIN_ROOM        payload: UTF-8 房间ID
#   0x03 HEARTBEAT        payload: 空
#   0x30 STUDENT_SCREEN   payload: 媒体端口号字符串 (LOCAL_MEDIA_PORT)
#   0xFF DISCONNECT       payload: "bye"
#
# 教师端 -> 客户端:
#   0x81 LOGIN_ACK        payload: "OK" 或错误信息
#   0x82 JOIN_ACK         payload: UTF-8 房间ID
#   0x83 HEARTBEAT_ACK    payload: 空
#   0x10 BROADCAST_START  payload: "START" (老师开始推流)
#   0x11 BROADCAST_STOP   payload: "STOP"  (老师停止推流)
#   0x20 SCREEN_STREAM    (UDP 媒体面)  payload: JPEG/RTP 帧数据
#   0xFF DISCONNECT       payload: "kicked"

# ============================================================
# 3. 媒体面 (UDP)
# ============================================================
#
#   教师端监听 UDP 9090，学生端监听 UDP 9100 (LOCAL_MEDIA_PORT)
#   老师 -> 学生：SCREEN_STREAM (0x20)，UDP 发送到学生媒体端口
#   学生 -> 老师：STUDENT_SCREEN (0x30)，UDP 发送到教师媒体端口 9090
#
#   帧格式同控制面：9 字节头 + JPEG 原始数据载荷
#   占位：学生端按固定 1280x720 RGB 渲染；实际应从协议字段取宽高

# ============================================================
# 4. 注册表配置来源 (原版客户端读取)
# ============================================================
#
#   HKCU\Software\TopDomain\e-Learning Class V6.0
#     ComlayerAddress   = 127.0.0.1      (重定向到 Python 教师端)
#     ComlayerPort      = 8090           (控制面端口)
#     SetWebPort        = 8090
#     ProxyServer       = 127.0.0.1:8090
#     AutoLogin         = 0              (手动登录，由 Python 教师端返回 OK)
#     LoginMode         = S_LOGIN_MODE_SELECT
#
#   组播发现 IP (原版用于局域网发现，Python 教师端不主动发组播，
#    学生端直接连 127.0.0.1 即可，无需组播):
#     224.20.20.20, 224.50.50.42, 224.60.60.43

# ============================================================
# 5. 认证与加密
# ============================================================
#
#   原版使用 RSA 加密 (rsa_bignum_n_bin) 进行登录认证。
#   Python 教师端骨架阶段：直接返回 LOGIN_ACK "OK"，不验证 RSA。
#   动态验证阶段：如需与原版完全对齐，需捕获原版登录流量，
#    还原 RSA 公钥/加密填充方式。

# ============================================================
# 6. 状态机对齐
# ============================================================
#
#   原版状态机 (推断):
#     初始化 -> 读注册表 -> 连接(ComlayerAddress:ComlayerPort)
#     -> 登录(LOGIN/LOGIN_ACK) -> 加入房间(JOIN_ROOM/JOIN_ACK)
#     -> 心跳(HEARTBEAT/HEARTBEAT_ACK) -> 媒体协商 -> 课堂交互
#     -> 断开/重连
#
#   Python 教师端状态机:
#     监听 TCP 8090 -> 接受学生连接 -> 处理 LOGIN/JOIN_ROOM/HEARTBEAT
#     -> 广播 BROADCAST_START/STOP -> UDP 媒体面 SCREEN_STREAM
#     -> 处理 DISCONNECT -> 清理会话

# ============================================================
# 7. 动态验证待办 (与原版 StudentMain.exe 对齐)
# ============================================================
#
#   [ ] 捕获原版登录流量，确认 LOGIN 载荷格式 (是否 RSA 加密？)
#   [ ] 捕获原版心跳间隔，确认 HEARTBEAT 超时阈值
#   [ ] 捕获原版媒体通道协商，确认 RTP 端口交换方式
#   [ ] 确认原版 JPEG 编码参数 (质量、分辨率、帧率)
#   [ ] 确认原版组播发现流程，是否可跳过 (直接连 127.0.0.1)
#   [ ] 确认原版画面渲染窗口句柄，学生端 tkinter 窗口是否匹配
