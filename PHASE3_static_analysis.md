# Phase 3 — 静态分析深化报告 (TopDomain e-Learning Class V6.0)

基于 IDA 反汇编产物 `phase2/StudentMain.exe.asm` (22.7 MB) 和 `phase2/StudentMain.exe.i64` (24.0 MB)，
从二进制中提取协议细节，用于对齐 Python 教师端与学生客户端。

---

## 1. 核心发现

### 1.1 产品与开发商
- 产品：TopDomain e-Learning Class V6.0
- 开发商：Mythware（鸿合）
- 框架：C++/MFC，跨 VS2005+VS2012 运行时
- PDB 字符串：`...\StudentMain_Mythware.pdb`

### 1.2 注册表配置来源
原版客户端从注册表读取服务器地址：

| 注册表值 | 用途 | 定位函数 |
|---------|------|---------|
| `ComlayerAddress` | 控制面服务器 IP | `sub_42D020` |
| `ComlayerPort` | 控制面端口 | `sub_42D020` |
| `SetWebPort` | Web 端口 | `sub_456900` |
| `ProxyServer` | 代理服务器 | 未确定函数 |
| `AutoLogin` | 自动登录开关 | `sub_42D020` |
| `LoginMode` | 登录模式 | `sub_42D020` |
| `ConnectName` | 连接名称/学生姓名 | 多处引用 |

注册表路径：`HKCU\Software\TopDomain\e-Learning Class V6.0`（推断，未从二进制直接确认 HKCU/HKLM）

### 1.3 Socket API 分布
| API | 定位函数 | 用途 |
|-----|---------|------|
| `WSAStartup` | `sub_413040` | Winsock 初始化 |
| `htons` | `sub_413170` | 端口字节序转换 |
| `bind` | `sub_413170` | 服务端绑定 |
| `listen` | `sub_413170` | 服务端监听 |
| `accept` | `sub_413170` | 服务端接受连接 |
| `gethostbyname` | `sub_456BF0` | 域名解析 |
| `connect` | 被封装在 `LibNET30.dll` / `LibBaseTrans.dll` | 客户端连接（不在 exe 中直接调用） |

### 1.4 加密与认证
原版使用 **RSA-RIPEMD160** 进行登录认证：

| 组件 | 说明 |
|------|------|
| `rsa_bignum_n_bin` | RSA 大数模幂运算 |
| `RIPEMD160` | 摘要算法 |
| `EVP_*` | OpenSSL EVP 接口（对称加密/IV/key） |
| `Montgomery` | OpenSSL CRYPTOGAMS x86 Montgomery 乘法 |

Python 教师端骨架阶段：直接返回 LOGIN_ACK "OK"，不验证 RSA。

### 1.5 媒体链路（学生侧）
| 功能 | 组件 | DLL |
|------|------|-----|
| 学生接收老师画面（被动） | `IScreenBroadcastPassive::CreateInstance` | `LibProjector.dll` |
| JPEG 解码 | `DecodeFromJPEGBuffer` | `LibAVCodec52.dll` (FFmpeg libavcodec 52) |
| 投影/渲染 | `LibProjector.dll` | `DirectFrame.DirectAccess.1` |
| MFC 窗口 | `CFrameWnd` | — |
| 学生画面回传（主动） | `IScreenBroadcastActive::CreateInstance` | `LibRTP20.dll` |
| JPEG 编码 | `EncodeToJPEGBuffer` | — |
| 广播参数 | `BROADCASTPARAMS` | — |
| 学生画面接口 | `IStudentFrame` | — |
| 屏幕监控/采集 | — | `LibDeskMonitor.dll`, `libTDDesk2.dll` |
| RTP 封装/UDP 传输 | — | `LibRTP20.dll` |
| TCP 连接封装 | — | `LibNET30.dll` |

### 1.6 音频（VoIP）
| 组件 | 说明 |
|------|------|
| `VoIP::IAudioMixerModule` | 音频混音 |
| `VoIP::IDSoundRendererModule` | 声音渲染 |
| `VoIP::IDSoundRendererEnumModule` | 声音设备枚举 |

### 1.7 组播发现 IP
| IP | 定位函数 |
|----|---------|
| `224.20.20.20` | `sub_435F70` |
| `224.50.50.42` | `sub_5160F0` |
| `224.60.60.43` | `sub_445F00` |

Python 教师端不主动发组播，学生端直接连 127.0.0.1 即可，无需组播。

---

## 2. 协议帧格式（暂定）

### 2.1 控制面 TCP（9 字节头 + 载荷）
```
字节 0-1:  magic      0xA5C3 (大端)
字节 2:    msg_type   1 字节
字节 3-4:  seq        2 字节 (大端)
字节 5-6:  payload_len 2 字节 (大端)
字节 7-8:  checksum   (sum(前7字节) & 0xFFFF) 大端
字节 9+:   payload    变长
```

### 2.2 消息类型
| 类型 | 名称 | 方向 | 载荷说明 |
|------|------|------|---------|
| 0x01 | LOGIN | C→S | UTF-8 学生姓名 |
| 0x81 | LOGIN_ACK | S→C | "OK" 或错误信息 |
| 0x02 | JOIN_ROOM | C→S | UTF-8 房间ID |
| 0x82 | JOIN_ACK | S→C | UTF-8 房间ID |
| 0x03 | HEARTBEAT | C→S | 空 |
| 0x83 | HEARTBEAT_ACK | S→C | 空 (可能携带教师端媒体端口) |
| 0x10 | BROADCAST_START | S→C | "START" |
| 0x11 | BROADCAST_STOP | S→C | "STOP" |
| 0x20 | SCREEN_STREAM | S→C (UDP) | JPEG/RTP 帧数据 |
| 0x30 | STUDENT_SCREEN | C→S (TCP) | 媒体端口号字符串 |
| 0xFF | DISCONNECT | 双向 | "bye" / "kicked" |
| 0x80 | PROTOCOL_INFO | S→C | 版本 + 媒体端口 (Python 教师端扩展) |

### 2.3 媒体面 UDP
- 教师端监听 UDP 9090，学生端监听 UDP 9100
- 老师→学生：SCREEN_STREAM (0x20)，UDP 发送到学生媒体端口
- 学生→老师：STUDENT_SCREEN (0x30) / SCREEN_STREAM (0x20)，UDP 发送到教师媒体端口 9090
- RTP 分片：每个分片带 9 字节帧头 + 4 字节分片头 (total_fragments, fragment_index)

---

## 3. 状态机对齐

### 3.1 原版状态机 (推断)
```
初始化 → 读注册表(sub_42D020) → TCP 连接(ComlayerAddress:ComlayerPort)
→ 登录(LOGIN/LOGIN_ACK, RSA-RIPEMD160 加密)
→ 加入房间(JOIN_ROOM/JOIN_ACK)
→ 心跳(HEARTBEAT/HEARTBEAT_ACK)
→ 媒体协商(注册媒体端口 STUDENT_SCREEN)
→ 课堂交互 (BROADCAST_START/STOP, SCREEN_STREAM)
→ 断开/重连
```

### 3.2 Python 教师端状态机
```
监听 TCP 8090 → 接受学生连接 → 处理 LOGIN/JOIN_ROOM/HEARTBEAT
→ 广播 BROADCAST_START/STOP → UDP 媒体面 SCREEN_STREAM
→ 处理 DISCONNECT → 清理会话
```

---

## 4. 动态验证待办

| # | 待办项 | 状态 |
|---|--------|------|
| 1 | 捕获原版登录流量，确认 LOGIN 载荷格式 (是否 RSA-RIPEMD160 加密？) | ⬜ |
| 2 | 捕获原版心跳间隔，确认 HEARTBEAT 超时阈值 | ⬜ |
| 3 | 捕获原版媒体通道协商，确认 RTP 端口交换方式 | ⬜ |
| 4 | 确认原版 JPEG 编码参数 (质量、分辨率、帧率) | ⬜ |
| 5 | 确认原版组播发现流程，是否可跳过 (直接连 127.0.0.1) | ⬜ |
| 6 | 确认原版画面渲染窗口句柄，学生端 tkinter 窗口是否匹配 | ⬜ |
| 7 | 确认原版客户端是 HKCU 还是 HKLM 读取注册表 | ⬜ |
| 8 | 从原版二进制提取真实 RSA 公钥 | ⬜ |

---

## 5. 已知限制

- 原版 `StudentMain.exe` 在当前环境下启动 UI 后约 1.5 秒退出，未能与 Python 教师端建立 TCP 连接 (退出码 0xC0000005)
- 原版客户端依赖 `LibDeskMonitor.dll` / `LibProjector.dll` / `LibRTP20.dll` / `LibAVCodec52.dll` 等 DLL，缺少驱动/权限时无法初始化媒体模块
- Python 教师端使用纯标准库实现，不依赖上述 DLL，可作为“纪念版”替代

---

## 6. 参考文件

- `phase2/StudentMain.exe.asm` — IDA 反汇编 (22.7 MB)
- `phase2/StudentMain.exe.i64` — IDA 数据库 (24.0 MB)
- `docs/PROTOCOL_ALIGNMENT.md` — 协议对齐文档
- `python_teacher/teacher_server.py` — Python 教师端实现
- `python_student/student_client.py` — Python 学生客户端实现
- `phase2/test_e2e.py` — 端到端集成测试
- `phase2/test_protocol_frame.py` — 帧协议单元测试
- `phase2/test_rtp_fragment.py` — RTP 分片/重组单元测试
- `phase2/test_screenshot_send.py` — 截屏发送测试
- `DYNAMIC_TEST_REPORT.md` — 原版客户端动态验证报告
