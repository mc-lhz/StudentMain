# 第 2 阶段：静态深度分析报告（TopDomain e-Learning Class V6.0 学生客户端）

## 1. 目标标识

- 文件：`C:\Users\admin\AppData\Local\Temp\reverse\studentmain\StudentMain.exe`（3,195,680 字节）
- PDB 字符串：`y:\BuildAgentMythwareELC\work\44e49597a111a1be\CMPC\RunImage\win32\release\StudentMain_Mythware.pdb`
- 产品：TopDomain e-Learning Class V6.0，开发商 Mythware（鸿合）
- 框架：C++ / MFC（mfc110 / mfc80），跨 VS2005+VS2012 运行时
- IDA 产出：`StudentMain.asm` (22.7 MB)，`StudentMain.exe.i64` (24.0 MB)，位于 `reverse_analysis/phase2/`

## 2. 基础架构与启动/保活

### 2.1 进程与模块
- 主入口：`StudentMain.exe` (`WinMain`)
- 保活/辅助进程：`GATESRV.exe`（网关，41 KB）、`MasterHelper.exe`（内存保护/共享内存，86 KB）、`DispcapHelper.exe`、`Error.exe`、`Shutdown.exe`、`SpecialSet.exe`、`TDChalk.exe`、`TDOvrSet.exe`、`VRCwPlayer.exe`
- 钩子/过滤：`LibTDProcHook32/64.dll`、`LibWebFilterSpi32/64.dll`、`TDFileFilter.inf`、`TDNetFilter.inf`
- 登录凭证提供程序：`LoginUserCredentialProvider.dll`

### 2.2 配置来源
- 注册表根：`Software\TopDomain\e-Learning Class V6.0`（HKLM/HKCU）
- 关键值名：
  - `ComlayerAddress` — 控制面服务器/网关 IP
  - `ComlayerPort` — 控制面端口
  - `SetWebPort` — Web 端口
  - `ProxyServer` — 代理服务器
  - `AutoLogin` / `LoginMode` — 自动登录/登录模式（`S_LOGIN_MODE_AUTO` / `S_LOGIN_MODE_SELECT`）
  - `ConnectName` — 连接名称
  - `Enable_RemoteCommand` / `Enable_RemoteSetting` — 远程命令/设置开关
  - `RegKeyVMTDIP` / `RegValueVMTDIP` — VM 网卡 IP
- 配置读取 API：`RegOpenKeyExW`、`RegQueryValueExW`、`GetPrivateProfileStringW`、`CElcModuleConfig::GetProfileStringW/WriteProfileStringW`
- INI/XML：`predefine`、`RemoteCmd.ini`、`CustomButton.xml`
- 数据目录：`C:\Users\Public\Documents\Student-%`<number>、`Recorded Files`

### 2.3 启动与保活机制
- `WTSRegisterSessionNotification`/`WTSUnRegisterSessionNotification` — 会话通知
- 共享内存：`Global\TopDomain MasterHelp Memory Map`、`Global\WebPolicy Share Memory In MasterHelper.exe`、`Global\TopDomain MasterHelp Memory Mapping Printer`
- 互斥/策略：`Inhibit Policy Mapping`、`Global\ProcProtect Share Memory In MasterHelper.exe`
- 锁屏：`EnableLockScreen`、`KnockScreen`、`unlockscreen`、`WindowsScreenSaverClass`

---

## 3. 网络链路层：连接与会话状态机

### 3.1 Socket API（StudentMain.exe 直接调用）
```
WSAStartup → gethostbyname → socket → htons → bind/listen/accept → closesocket
```
- `bind/listen/accept`：学生端本地充当服务器，供教师端或控制模块连入（CFakeWebServer，见 `sub_413170`）
- `gethostbyname`：域名解析服务器地址
- `connect`：**未直接调用**，被封装在 `LibNET30.dll` / `LibBaseTrans.dll` 中

### 3.2 组播/发现
```
224.20.20.20   (cp, sub_435F70)
224.50.50.42   (a224505042, sub_5160F0)
224.60.60.43   (a224606043, sub_445F00)
```
用于局域网教师端发现与媒体广播。

### 3.3 控制面状态机（推断）

| 状态 | 触发/事件 | 下一状态 | 关键字符串/配置 |
|---|---|---|---|
| 初始化 | 读取注册表 `ComlayerAddress`/`ComlayerPort`、`AutoLogin` | 连接 | `ComlayerAddress`, `ComlayerPort` |
| 连接 | TCP connect（LibNET30 封装） | 认证 | `CFakeWebServer: send fail` |
| 认证 | 发送登录，RSA 加密（`rsa_bignum_n_bin`），`LoginUser` | 认证成功/失败 | `Name Connect Failed/Success`, `S_LOGIN_MODE_AUTO` |
| 加入房间 | 发送加入教室请求 | 在房间 | `ConnectName`, `$[studentlist]`, `StudentBar` |
| 心跳 | 定时保持 | 保持 | （由 LibNET30 封装） |
| 媒体协商 | RTP 端口协商 | 媒体通道 | `SetWebPort`, `ComlayerPort` |
| 课堂交互 | 接收/发送画面、举手、聊天 | 运行中 | `IScreenBroadcastPassive/Active` |
| 断开/重连 | 网络中断或 `Terminal disconnect` | 重连/退出 | `Terminal disconnect, restart student` |

### 3.4 消息类型字段
`TYPE=`、`Type=`、`type: `、`type_id`、`content_type` — 控制面消息的类型字段。

### 3.5 加密
- RSA：`rsa_bignum_n_bin[%d] = 0x%X`（登录/认证加密）
- OpenSSL：RIPEMD160、Montgomery 乘法、EVP 编解码（`EncodeToJPEGBuffer`、`DecodeFromJPEGBuffer` 旁）
- 证书：`X509_CERT_PAIR`、`VIDEOTEXSTRING`、`Microsoft Smartcardlogin`

---

## 4. 老师画面接收链路

### 4.1 模块边界
```
LibDeskMonitor.dll + libTDDesk2.dll  →  桌面采集（教师端）
LibRTP20.dll                         →  RTP 封装/分片，UDP 传输
LibAVCodec52.dll                     →  FFmpeg libavcodec 52，视频编解码
LibProjector.dll                     →  投影/画面接收与渲染
zlib1.dll、libpng16.dll              →  压缩与图像辅助
```

### 4.2 接收端（学生侧）关键接口
- `IScreenBroadcastPassive::CreateInstance(tagBROADCASTPARAMS, CWnd, tagRECT, IStudentFrame, ...)` — **被动接口：接收老师画面**
- `IScreenBroadcastActive::CreateInstance(tagBROADCASTPARAMS, ...)` — **主动接口：发送学生画面**
- `IStudentFrame` — 学生画面回传接口
- `DeskMonitor_ProcessDllIdle` / `DeskMonitor_FilterDllMsg` — 桌面监控消息循环
- `EncodeToJPEGBuffer` / `DecodeFromJPEGBuffer` — JPEG 压缩/解压（画面编码）
- `Universal Networks Screen Capture` — 屏幕采集组件名
- `BlackScreen Window` — 黑屏窗口（教师锁屏时学生端显示）

### 4.3 渲染
- MFC `CFrameWnd::Create/LoadFrame/OnCreateClient` — 画面窗口
- `DirectFrame.DirectAccess.1` — DirectShow/直接渲染组件
- 画面窗口支持缩放（任务要求的“可缩放窗口”对应此处）

### 4.4 音频
- `VoIP::IAudioMixerModule`、`IDSoundRendererModule`、`IDSoundCaptureEnumModule` — 音频混合/渲染/采集
- `Enable_VoiceTeaching` / `Enable_VoiceChat` — 语音教学/聊天

---

## 5. 学生画面回传链路

### 4.1 状态机（推断）
```
请求推流 → 教师端授权 → 启动 libTDDesk2 桌面采集 → JPEG/RTP 编码 →
UDP 发送 → 流控（丢包反馈/固定码率） → 停止推流 → 释放资源
```

### 4.2 关键配置
- `Enable_ScreenBroadcast` — 屏幕广播总开关
- `BROADCASTPARAMS` — 广播参数（分辨率、码率、帧率、目标 IP/端口）

---

## 6. 协议与时序总结

### 控制面（TCP，通过 ComlayerAddress:ComlayerPort）
1. `SYN/CONNECT` → 服务器
2. `LOGIN`（RSA 加密，`LoginUser`、`AutoLogin`）→ `LOGIN_ACK`（`Name Connect Success/Failed`）
3. `JOIN_ROOM`（`ConnectName`）→ `JOIN_ACK`（`$[studentlist]`）
4. `HEARTBEAT`（定时）→ `HEARTBEAT_ACK`
5. 媒体通道协商（`SetWebPort`/`ComlayerPort` 端口交换）
6. `DISCONNECT` → 重连或退出

### 媒体面（UDP/RTP，组播 224.x.x.x）
- 教师 → 学生：`IScreenBroadcastPassive` 接收 RTP/JPEG 画面，`LibProjector` 渲染
- 学生 → 教师：`IScreenBroadcastActive` 采集本地屏幕 → `EncodeToJPEGBuffer` → RTP 发送

### 控制面与媒体面关系
控制面负责鉴权、分房、信令、媒体端口协商；媒体面独立 UDP 通道传输画面，控制面命令启停媒体。

---

## 7. Python 还原可行性结论

| 维度 | 判定 | 依据 |
|---|---|---|
| 控制面重建 | **可行** | TCP 自定义协议，字段 `TYPE`/`type_id`/`content_type`，Python socket 可伪造 |
| 媒体面重建 | **可行** | UDP/RTP + JPEG，Python `socket` + `ctypes` 截屏 + `tkinter` 渲染，无需第三方编解码库 |
| 服务器地址重定向 | **可行** | 注册表 `ComlayerAddress`/`ComlayerPort`，可通过 hosts/IP 别名/注册表修改指向 Python 教师端 |
| 认证绕过 | **可行** | Python 教师端可直接返回 `LOGIN_ACK`，无需验证 RSA |
| 进度持久化 | **可行** | 配置写注册表/`CElcModuleConfig`，本地文件 `Recorded Files`，Python 可模拟 |
| 运行时注入 | **不需要** | 任务要求 build-time patch / 配置重定向，无需 DLL 注入 |

**Python 版本**：3.7（Win7 兼容，纯标准库 `socket`/`tkinter`/`ctypes`，无服务、无驱动，不污染环境）

---

## 8. 进入第 3 阶段的前置条件

已满足：
- [x] 二进制落盘：`StudentMain.exe` 等全部文件在 `reverse\studentmain`
- [x] IDA 静态分析完成，协议/拓扑/配置项已还原
- [x] Python 教师端骨架已写入 `reverse_analysis/python_teacher/teacher_server.py`（未验证）
- [x] Python 学生客户端骨架已写入 `reverse_analysis/python_student/student_client.py`（未验证）

接下来：
1. 动态运行原版（沙箱/VM，管理员，断网冷启动，观察登录屏）
2. 对齐 Python 教师端/学生客户端协议字段（端口、消息类型、帧格式）
3. 通过注册表/hosts/IP 别名使客户端连接 Python 教师端
4. 全流程验证：连接、老师画面显示、学生画面回传、杀进程重启持久化

---

**报告产出文件**：
- `reverse_analysis/PHASE1_feasibility.md`（第 1 阶段）
- `reverse_analysis/phase2/StudentMain.asm`、`StudentMain.exe.i64`（IDA 产出）
- `reverse_analysis/phase2/ida.log`
- `reverse_analysis/python_teacher/teacher_server.py`
- `reverse_analysis/python_student/student_client.py`
