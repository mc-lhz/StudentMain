# Phase 5 — 原版教师端发现并列出原版学生端（端到端成功）

**结论：原版 `TeacherMain.exe` 已进入主界面，原版 `StudentMain.exe` 启动后自动被发现，教师端成员列表显示 `Student:01`，事件区显示 `Student-01: 会话中!`。**

证据截图：`docs/screenshot_teacher_student_online.png`

---

## 1. 最终结果

| 检查项 | 结果 |
|--------|------|
| 教师端启动 | 通过，进入“极域课堂管理系统软件V6.0 2016 豪华版”主界面 |
| 学生端启动 | 通过，进程稳定，监听 TCP `53176`、UDP `4705`、UDP `5512` |
| 教师端发现广播 | 通过，UDP 组播 `224.50.50.42:4705` |
| 学生端回复 | 通过，`ASK` → 教师端 `WACA` → 学生端频道到达事件 |
| 学生端媒体登录 | 通过，UDP `5512` 发送 `LOGI`（446 字节） |
| 教师端成员列表 | 通过，显示 `Student:01` |
| 教师端事件区 | 通过，显示 `Student-01: 会话中!` |
| 稳定性 | 通过，双方持续运行，无新增崩溃事件 |

> 机房实测结论保持不变：**无连接不会导致学生端退出**。本轮学生端始终稳定运行；教师端早期崩溃均为自身媒体成员表并发问题，不是学生端断连引起。

---

## 2. 工作副本与运行环境

只修改 `work` 下的工作副本，原始目录保持不变：

- 学生端：`F:\Reverse\reverse\work\studentmain`
- 教师端：`F:\Reverse\reverse\work\teacher_installed`

注册表：

```text
HKLM\Software\WOW6432Node\TopDomain\e-Learning Class V6.0
  RootDirectory   = F:\Reverse\reverse\work\teacher_installed
  LanguageID      = 2052
  ComlayerAddress = 127.0.0.1
  ComlayerPort    = 8090
  AutoLogin       = 1

HKCU\Software\TopDomain\e-Learning Class V6.0
  RootDirectory   = F:\Reverse\reverse\work\teacher_installed
  LanguageID      = 2052
  ComlayerAddress = 127.0.0.1
  ComlayerPort    = 8090
  AutoLogin       = 1

HKCU\Software\TopDomain\e-Learning Class\Student
  AutoLogin       = 1
```

演示版占位文件：

```text
C:\Users\Public\Wks\LimitDate.dat  (0 字节)
```

教师端账户：`admin / 123456 / 123456`，注册选择“5 用户演示版 / 30 天后过期”。

---

## 3. 真实发现与媒体协议

### 3.1 发现层（UDP 4705）

| 方向 | 魔术 | 含义 |
|------|------|------|
| 教师 → 组播 | `CANC` | 教师广播自身存在 |
| 教师 → 组播 | `OONC` | 教师广播频道信息 |
| 学生 → 教师 | `ASK` | 学生请求可见教师 |
| 教师 → 学生 | `WACA` | 教师响应，携带频道/连接信息 |

组播地址：`224.50.50.42:4705`

同机运行时，教师和学生都使用 `192.168.49.1`，原始 `LibComLayer.dll` 会把“源 IP 等于本机接口 IP”的报文当作自身回环直接丢弃。因此发现层需要同时修补双方 `LibComLayer.dll`。

### 3.2 媒体/在线层（UDP 5512）

| 方向 | 魔术 | 长度 | 含义 |
|------|------|------|------|
| 教师 → `225.2.2.1:5512` | `ANNO` | 72 | 教师媒体通道宣告 |
| 学生 → `225.2.2.1:5512` | `LOGI` | 446 | 学生登录，携带名称与计算机名 |

学生媒体端口计算：

```text
port = 5000 + ChannelId * 512 = 5512
```

学生收到教师 `ANNO` 后，经过事件队列在主窗口线程发送 `LOGI`。教师端 `sub_4CB540` 处理 `LOGI`，插入成员表并更新 UI。

### 3.3 与早期假设的区别

- TCP `4806`（教师）和 TCP `53176`（学生）确实存在，但**不是本次成员上线的主要握手通道**。
- 真正的“教师在成员列表看到学生”由 UDP `5512` 的 `ANNO`/`LOGI` 完成。
- `ComlayerAddress=127.0.0.1`、`ComlayerPort=8090` 仍保留用于原版组件初始化，但不是本阶段上线链路的决定因素。

---

## 4. 磁盘补丁（幂等）

统一入口：`phase2/patch_original_clients.py`

| 文件 | 偏移/模式 | 原字节 | 新字节 | 作用 |
|------|-----------|--------|--------|------|
| 学生 `LibComLayer.dll` | 模式 `3B4604741F` | `3B 46 04 74 1F` | `3B 46 04 90 90` | 允许同机源地址进入发现层 |
| 教师 `LibComLayer.dll` | 模式 `3B4604741F` | `3B 46 04 74 1F` | `3B 46 04 90 90` | 允许同机源地址进入发现层 |
| 教师 `LibBaseTrans.dll` | `0x5F2A` | `8B 44 24 28 50` | `68 E0 32 32 2A` | `WACA` 目标改为 `224.50.50.42` |
| 学生 `LibBaseTrans.dll` | `0x660B` | `75 18` | `90 90` | 每个 `WACA` 都上报频道到达事件 |
| 学生 `StudentMain.exe` | `0x15822` | `74 4C` | `90 90` | 接收线程允许同机教师 `ANNO` |
| 学生 `StudentMain.exe` | `0x17481` | `0F 84 C4 02 00 00` | `90 90 90 90 90 90` | 报文处理器允许同机教师 `ANNO` |

每个文件首次修补前自动创建 `.before_*_patch` 备份；重复执行不会再次修改。

---

## 5. 教师端运行时补丁（启动前写入）

教师端 `TeacherMain.exe` 磁盘文件保持原版。启动器以 `CREATE_SUSPENDED` 创建进程，使用 `WriteProcessMemory` 写入以下补丁，再 `ResumeThread`：

| RVA | 原字节 | 新字节 | 作用 |
|-----|--------|--------|------|
| `0xCA2D2` | `74 60` | `90 90` | `sub_4CA190` 接收线程允许同源 `LOGI` |
| `0xCB553` | `0F 84 1F 03 00 00` | `90 90 90 90 90 90` | `sub_4CB540` 处理器允许同源 `LOGI` |
| `0xCAD05` | `8B 87 B0 00 00 00` | `E9 77 01 00 00 90` | 跳到 `0x4CAE81`，跳过定时器成员表遍历，保留 `ANNO` 发送 |

### 5.1 为什么需要跳过定时器遍历

仅开放同源 `LOGI` 后，教师端会在 `sub_4CAC70` 定时器遍历 `std::map` 成员表时与 `LOGI` 插入发生竞争，稳定复现：

```text
TeacherMain.exe
Exception code: 0xC0000005
Fault offset:   0x000CAD6D
```

崩溃指令：

```asm
0x4CAD6D: mov esi, [ebx+0x10]   ; ebx 成为无效节点指针
```

跳转补丁跳过成员表遍历和清理逻辑，但保留后面的 `ANNO` 发送。`LOGI` 插入和 UI 事件仍由原版处理器完成。

### 5.2 为什么采用启动前运行时补丁

- 直接修补教师端 EXE 后曾出现启动期异常退出。
- 启动完成后再打补丁，定时器可能已经进入旧遍历路径。
- `CREATE_SUSPENDED + WriteProcessMemory + ResumeThread` 可确保第一次执行媒体代码时补丁已经生效，且不依赖 Frida。

---

## 6. 一键复现

```powershell
cd F:\Reverse\reverse\reverse_analysis
python phase2\run_original_e2e.py
```

脚本自动完成：

1. 清理旧 `TeacherMain.exe` / `StudentMain.exe` 进程；
2. 幂等应用磁盘补丁；
3. 写入注册表与 `LimitDate.dat`；
4. 挂起启动教师端并写入运行时补丁；
5. 自动创建账户、选择演示版；
6. 等待教师端 UDP `5512` 就绪；
7. 启动学生端；
8. 用纯 Win32 `ReadProcessMemory` 验证教师端成员表非空；
9. 截图并输出 `RESULT=E2E_OK`；
10. 默认清理双方进程。

保留界面运行：

```powershell
python phase2\run_original_e2e.py --keep-running
```

只检查补丁状态：

```powershell
python phase2\patch_original_clients.py
```

---

## 7. 关键脚本

| 脚本 | 用途 |
|------|------|
| `phase2/patch_original_clients.py` | 幂等应用全部磁盘补丁 |
| `phase2/launch_teacher_patched.py` | 挂起启动教师端并写入运行时补丁 |
| `phase2/teacher_member_state.py` | 纯标准库定位媒体对象并检测成员表 |
| `phase2/run_original_e2e.py` | 一键端到端回归 |
| `phase2/win_capture.py` | 抓取教师端窗口 PNG |
| `phase2/trace_handshake.py` | Frida 跟踪发现与媒体握手（诊断用） |
| `phase2/trace_teacher_media_only.py` | Frida 跟踪教师端媒体报文（诊断用） |
| `phase2/trace_student_event_chain.py` | Frida 跟踪学生端 ANNO → LOGI 事件链（诊断用） |

---

## 8. 证据文件

- `docs/screenshot_teacher_student_online.png`：教师端显示 `Student:01` 在线。
- `phase2/teacher_student_discovery.pcapng`：`CANC` / `OONC` 发现流量。
- `phase2/handshake_udp.pcapng`：`ANNO` 媒体宣告流量。
- `phase2/teacher_analysis/teacher_media_protocol.txt`：教师端媒体处理器反编译。
- `phase2/teacher_analysis/student_udp_handler.txt`：学生端媒体报文处理器反编译。
- `phase2/teacher_analysis/student_udp_virtual.txt`：学生端接收线程反编译。
