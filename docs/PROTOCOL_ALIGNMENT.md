# 协议对齐文档 — 原版真实协议与 Python 纪念版协议

本文分为两部分：

1. **原版真实协议**：已通过原版 `TeacherMain.exe` + `StudentMain.exe` 动态验证；
2. **Python 纪念版协议**：`python_teacher` / `python_student` 使用的离线替代协议。

两者不是同一套协议。原版端到端结论见 `docs/PHASE5_original_teacher_student_e2e.md`。

---

# 第一部分：原版真实协议（动态确认）

## 1. 发现层 — UDP 4705

组播地址：`224.50.50.42:4705`

| 方向 | 魔术 | 含义 |
|------|------|------|
| 教师 → 组播 | `CANC` | 教师存在广播 |
| 教师 → 组播 | `OONC` | 教师频道信息广播 |
| 学生 → 教师 | `ASK` | 学生请求可见教师 |
| 教师 → 学生 | `WACA` | 教师响应，携带频道/连接信息 |

同机教师端和学生端都使用 `192.168.49.1` 时，原始 `LibComLayer.dll` 会把源 IP 等于本机接口 IP 的报文当作自身回环丢弃。工作副本已修补该过滤。

## 2. 媒体/在线层 — UDP 5512

| 方向 | 魔术 | 长度 | 含义 |
|------|------|------|------|
| 教师 → `225.2.2.1:5512` | `ANNO` | 72 | 教师媒体通道宣告 |
| 学生 → `225.2.2.1:5512` | `LOGI` | 446 | 学生登录，携带名称与计算机名 |

学生媒体端口：

```text
port = 5000 + ChannelId * 512 = 5512
```

`LOGI` 载荷示例（UTF-16LE）：

```text
Student:01
DESKTOP-N05OE7F
```

教师端 `sub_4CB540` 处理 `LOGI`，插入成员表并更新 UI。

## 3. TCP 端口

- 教师端 TCP `4806`：存在；
- 学生端 TCP `53176`：存在。

动态验证表明，本次“教师端成员列表看到学生”的主要握手是 UDP `4705` 发现 + UDP `5512` 的 `ANNO`/`LOGI`，不是 TCP `4806`/`53176`。

## 4. 同机互联所需修补

### 4.1 磁盘补丁

| 文件 | 偏移/模式 | 作用 |
|------|-----------|------|
| 双方 `LibComLayer.dll` | `3B4604741F` → `3B46049090` | 允许同机源地址进入发现层 |
| 教师 `LibBaseTrans.dll` | `0x5F2A` | `WACA` 发往 `224.50.50.42` |
| 学生 `LibBaseTrans.dll` | `0x660B` | 每个 `WACA` 都上报频道到达 |
| 学生 `StudentMain.exe` | `0x15822`、`0x17481` | 允许同机 `ANNO` 进入媒体处理器 |

### 4.2 教师端运行时补丁

| RVA | 作用 |
|-----|------|
| `0xCA2D2` | 接收线程允许同源 `LOGI` |
| `0xCB553` | 媒体处理器允许同源 `LOGI` |
| `0xCAD05` | 跳过定时器成员表遍历，避免与 `LOGI` 插入竞争 |

## 5. 动态验证证据

- `docs/screenshot_teacher_student_online.png`
- `phase2/teacher_student_discovery.pcapng`
- `phase2/handshake_udp.pcapng`

---

# 第二部分：Python 纪念版协议

## 1. 底层帧格式（TCP 控制面）

```text
字节 0-1: magic      0xA5C3 (大端)
字节 2:   msg_type
字节 3-4: seq         2 字节 (大端)
字节 5-6: payload_len 2 字节 (大端)
字节 7-8: checksum    sum(前7字节) & 0xFFFF (大端)
字节 9+:  payload
```

实现：`python_teacher/teacher_server.py`、`python_student/student_client.py`。

## 2. 消息类型

学生 → 教师：

```text
0x01 LOGIN            学生姓名
0x02 JOIN_ROOM        房间 ID
0x03 HEARTBEAT
0x30 STUDENT_SCREEN   学生媒体端口
0xFF DISCONNECT
```

教师 → 学生：

```text
0x81 LOGIN_ACK
0x82 JOIN_ACK
0x83 HEARTBEAT_ACK
0x10 BROADCAST_START
0x11 BROADCAST_STOP
0x20 SCREEN_STREAM     (UDP 媒体面)
0xFF DISCONNECT
```

## 3. Python 媒体面

- 教师控制面：TCP `8090`
- 教师媒体面：UDP `9090`
- 学生媒体面：UDP `9100`
- 媒体帧使用与控制面相同的 9 字节头，载荷为 JPEG/RGB 数据。

## 4. Python 注册表重定向

```text
HKCU\Software\TopDomain\e-Learning Class V6.0
  ComlayerAddress = 127.0.0.1
  ComlayerPort    = 8090
  SetWebPort      = 8090
  ProxyServer     = 127.0.0.1:8090
  AutoLogin       = 0
```

该重定向用于早期 Python 替代方案；原版真实端到端流程使用本文第一部分所述发现与媒体协议。
