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
#     ComlayerAddress   = 控制面服务器 IP    (重定向到 127.0.0.1)
#     ComlayerPort      = 控制面端口          (重定向到 8090)
#     SetWebPort        = Web 端口            (重定向到 8090)
#     ProxyServer       = 代理服务器          (重定向到 127.0.0.1:8090)
#     AutoLogin         = 自动登录开关        (重定向到 0)
#     LoginMode         = 登录模式            (S_LOGIN_MODE_AUTO / S_LOGIN_MODE_SELECT)
#     ConnectName       = 连接名称/学生姓名
#
#   静态分析定位：
#     sub_42D020 -> 读取 ComlayerAddress, ComlayerPort, AutoLogin, LoginMode
#     sub_456900 -> 读取 SetWebPort
#     ProxyServer -> 由其他函数读取
#
#   组播发现 IP (原版用于局域网发现，Python 教师端不主动发组播，
#    学生端直接连 127.0.0.1 即可，无需组播):
#     224.20.20.20  -> sub_435F70
#     224.50.50.42  -> sub_5160F0
#     224.60.60.43  -> sub_445F00

# ============================================================
# 5. 认证与加密
# ============================================================
#
#   原版使用 RSA-RIPEMD160 进行登录认证：
#     rsa_bignum_n_bin  - RSA 大数模幂运算
#     RIPEMD160         - 摘要算法
#     EVP_*             - OpenSSL EVP 接口 (对称加密/IV/key)
#     Montgomery        - OpenSSL CRYPTOGAMS x86 Montgomery 乘法
#
#   Python 教师端骨架阶段：直接返回 LOGIN_ACK "OK"，不验证 RSA。
#   动态验证阶段：如需与原版完全对齐，需捕获原版登录流量，
#    还原 RSA 公钥/加密填充方式。

# ============================================================
# 6. Socket API 分布 (IDA 静态分析)
# ============================================================
#
#   WSAStartup  -> sub_413040
#   htons/bind/listen/accept -> sub_413170 (服务端 socket)
#   gethostbyname -> sub_456BF0
#   connect     -> 被封装在 LibNET30.dll / LibBaseTrans.dll 中，
#                  不在 StudentMain.exe 中直接调用
#
#   控制面：TCP 连接 ComlayerAddress:ComlayerPort
#   媒体面：UDP RTP 封装，由 LibRTP20.dll 处理

# ============================================================
# 7. 媒体链路 (学生侧)
# ============================================================
#
#   学生接收老师画面 (被动):
#     IScreenBroadcastPassive::CreateInstance(tagBROADCASTPARAMS *,
#         ulong, ushort, CWnd *, tagRECT, IStudentFrame *,
#         IScreenBroadcastPassive *&, int)
#     DecodeFromJPEGBuffer -> LibAVCodec52.dll (FFmpeg libavcodec 52)
#     LibProjector.dll -> 投影/渲染 (DirectFrame.DirectAccess.1)
#     MFC CFrameWnd 窗口
#
#   学生画面回传 (主动):
#     IScreenBroadcastActive::CreateInstance(tagBROADCASTPARAMS *,
#         ulong, IELCTCPServer *, int, IScreenBroadcastActive *&)
#     EncodeToJPEGBuffer -> JPEG 编码
#     BROADCASTPARAMS -> 广播参数结构体
#     IStudentFrame -> 学生画面接口
#
#   DLL 依赖:
#     LibDeskMonitor.dll   - 屏幕监控/采集
#     libTDDesk2.dll       - 屏幕采集
#     LibRTP20.dll         - RTP 封装/UDP 传输
#     LibAVCodec52.dll     - FFmpeg libavcodec 52 解码
#     LibProjector.dll     - 投影/渲染
#     LibNET30.dll         - TCP 连接封装 (connect)
#     LibBaseTrans.dll     - 基础传输层

# ============================================================
# 8. 音频 (VoIP)
# ============================================================
#
#   VoIP::IAudioMixerModule       - 音频混音
#   VoIP::IDSoundRendererModule   - 声音渲染
#   VoIP::IDSoundRendererEnumModule - 声音设备枚举

# ============================================================
# 9. 状态机对齐
# ============================================================
#
#   原版状态机 (推断):
#     初始化 -> 读注册表(sub_42D020) -> TCP 连接(ComlayerAddress:ComlayerPort)
#     -> 登录(LOGIN/LOGIN_ACK, RSA-RIPEMD160 加密)
#     -> 加入房间(JOIN_ROOM/JOIN_ACK)
#     -> 心跳(HEARTBEAT/HEARTBEAT_ACK)
#     -> 媒体协商(注册媒体端口 STUDENT_SCREEN)
#     -> 课堂交互 (BROADCAST_START/STOP, SCREEN_STREAM)
#     -> 断开/重连
#
#   Python 教师端状态机:
#     监听 TCP 8090 -> 接受学生连接 -> 处理 LOGIN/JOIN_ROOM/HEARTBEAT
#     -> 广播 BROADCAST_START/STOP -> UDP 媒体面 SCREEN_STREAM
#     -> 处理 DISCONNECT -> 清理会话

# ============================================================
# 10. 动态验证待办 (与原版 StudentMain.exe 对齐)
# ============================================================
#
#   [ ] 捕获原版登录流量，确认 LOGIN 载荷格式 (是否 RSA-RIPEMD160 加密？)
#   [ ] 捕获原版心跳间隔，确认 HEARTBEAT 超时阈值
#   [ ] 捕获原版媒体通道协商，确认 RTP 端口交换方式
#   [ ] 确认原版 JPEG 编码参数 (质量、分辨率、帧率)
#   [ ] 确认原版组播发现流程，是否可跳过 (直接连 127.0.0.1)
#   [ ] 确认原版画面渲染窗口句柄，学生端 tkinter 窗口是否匹配
#   [ ] 确认原版客户端是 HKCU 还是 HKLM 读取注册表

# ============================================================
# 11. 已知限制
# ============================================================
#
#   - 原版 StudentMain.exe 在当前环境下启动 UI 后约 1.5s 退出，
#     未能与 Python 教师端建立 TCP 连接 (退出码 0xC0000005)
#   - 原版客户端依赖 LibDeskMonitor.dll / LibProjector.dll / LibRTP20.dll /
#     LibAVCodec52.dll 等 DLL，缺少驱动/权限时无法初始化媒体模块
#   - Python 教师端使用纯标准库实现，不依赖上述 DLL
