# Phase 4 — 原版学生端启动与登录框弹出（动态验证成功）

**结论：原版 `StudentMain.exe` 已能在本机完整启动，并弹出原版登录框「设置名称」。**

证据截图：`docs/screenshot_login_dialog.png`（顶部为原版学生端控制栏，中央为登录框）

---

## 1. 现象与目标

| 阶段 | 现象 |
|------|------|
| 初始 | 双击 `StudentMain.exe` 后约 1.5s 退出，退出码 `0xC0000005`，无任何窗口 |
| 现在 | 进程稳定运行，控制栏显示，登录框「设置名称」弹出（可输入登录名） |

---

## 2. 根因链条（静态分析 + 事件日志交叉验证）

### 2.1 崩溃点精确定位

Windows 事件日志（Application Error 1000）：

```
Faulting application: StudentMain.exe  version 2.7.0.13488
Faulting module:      StudentMain.exe
Exception code:       0xc0000005
Fault offset:         0x00012ca0
```

`ImageBase = 0x400000` → 崩溃 VA = `0x412CA0`，对应 IDA 中的 `loc_412CA0`，位于 `sub_412C90`：

```asm
sub_412C90  proc near          ; int __cdecl sub_412C90(LPCWCH lpWideCharStr, LPSTR lpMultiByteStr)
    mov     edx, [esp+4]       ; lpWideCharStr
    mov     eax, edx
loc_412CA0:
    mov     cx, [eax]          ; ← 崩溃点：eax == NULL 时读 0x00000000
    add     eax, 2
    test    cx, cx
    jnz     short loc_412CA0
    ...                        ; WideCharToMultiByte(CP_UTF8=0xFDE9, ...)
```

该函数是 **UTF-16 → UTF-8 转换**。崩溃说明传入的宽字符串指针为 **NULL**。

### 2.2 调用链

```
sub_447860+120C
  → ElcGetString(L"S_WEBPAGE_BLOCK_PROMPT")   ; 返回 NULL
  → sub_456DC0(NULL, ...)
  → sub_413040(this, lpWideCharStr=NULL)      ; WSAStartup + 启动 FakeWebServer
  → sub_412C90(dst, NULL)                     ; ← 解引用 NULL，0xC0000005
```

`sub_447860` 附近代码：

```asm
lea     edi, [esi+4D44h]
mov     ecx, edi
call    sub_456900                  ; 读 SetWebPort，初始化 CFakeWebServer
push    offset off_528F28           ; → "S_WEBPAGE_BLOCK_PROMPT"
call    ds:__imp_ElcGetString
push    eax                         ; ← NULL
mov     ecx, edi
call    sub_456DC0                  ; → 崩溃
```

### 2.3 为什么 `ElcGetString` 返回 NULL

`ElcGetString` 导出在 `LibElcBaseUI.dll`（内部实现 `CElcResourceDoc::GetString`）。
该 DLL 内可见资源加载模板字符串：

```
'%sLanguage\%04d\'      ; 目录模板
'Resource.xml'          ; 资源文件名
'LanguageID'            ; 语言 ID
```

语言 ID 由 `sub_418150` 从注册表读取（`RegOpenKeyW hKey=0x80000002`，即 **HKLM**，
32 位进程被 WOW64 重定向）：

```
HKLM\Software\WOW6432Node\Topdomain\e-Learning Class V6.0\LanguageID   (REG_DWORD)
```

本机该值**缺失** → `sub_418150` 返回 `-1` → 语言目录拼成非法值 → 找不到
`Language\<id>\Resource.xml` → 资源表为空 → 所有 `ElcGetString` 返回 NULL → 崩溃。

> 这就是"机房能跑、本机必崩"的直接原因：机房安装程序写过 `LanguageID`，本机没有。

### 2.4 登录框为什么不弹

登录框是 `CConnectNameDlg`（`CDialog` 资源 ID `0xA0`/160），构造函数 `sub_40CDA0`。
弹框逻辑在 `sub_43B250`：

```asm
loc_43B2E3:
    cmp     dword ptr [esi+418Ch], 0      ; 防重入标志
    jnz     loc_43B38D
    push    0
    lea     ecx, [esp+94h+var_88]
    mov     dword ptr [esi+418Ch], 1
    call    sub_40CDA0                    ; 构造 CConnectNameDlg(this, NULL)
    call    ?DoModal@CDialog@@UAEHXZ      ; ← 模态弹出
```

`sub_43B250` 挂在消息映射表（`.rdata` VA `0x529A7C`，RVA `0x129A7C`）中，条目为：

```
WM_COMMAND(0x111) | code 0 | id 0x818E | lastId 0x818E | sig 0x38 | pfn 0x43B250
```

即：**`WM_COMMAND` 命令 ID `0x818E` → 弹出登录框**。

---

## 3. 使其可运行的改动（全部可回滚、不改原文件）

| 项 | 内容 |
|----|------|
| 工作副本 | `F:\Reverse\reverse\work\studentmain`（从 `F:\Reverse\reverse\studentmain` 复制，原始目录保持不变） |
| 注册表 | `HKLM\Software\WOW6432Node\Topdomain\e-Learning Class V6.0\LanguageID = 2052 (0x804)` |
| 资源兜底（可选） | `Language\1033\` 与 `RootDirectory\Language\2052|1033\Resource.xml` 已复制一份，用于排除 UI 语言 en-US 的干扰 |
| 触发登录框 | 向学生端顶层窗口 `PostMessage(WM_COMMAND, 0x818E)` |

未安装任何服务/驱动，未注入代码，未修改 `F:\Reverse` 下的原始文件。

---

## 4. 一键复现

```powershell
python phase2\start_original_login.py
```

输出应为：

```
[reg] LanguageID=2052 -> ok
[*] launching F:\Reverse\reverse\work\studentmain\StudentMain.exe
[*] windows created: 16 pid: 21164
[*] posted WM_COMMAND 0x818E to 16 windows
[OK] 登录框已弹出: title='设置名称' hwnd=0x100880 rect=[683, 451, 1024, 615]
RESULT=LOGIN_DIALOG_SHOWN
```

辅助脚本：

| 脚本 | 用途 |
|------|------|
| `phase2/start_original_login.py` | 一键启动 + 触发登录框 + 结果判定 |
| `phase2/enum_windows.py` | 枚举指定进程全部窗口（UTF-8 JSON，含隐藏窗口） |
| `phase2/enum_children.py` | 枚举某窗口子控件 |
| `phase2/screenshot.py` | 纯标准库全屏截图 PNG |
| `phase2/send_cmd.py` | 向全部顶层窗口发送 `WM_COMMAND 0x818E` |
| `phase2/pe_deps.py` / `pe_exports.py` / `pe_bytes.py` | PE 导入/导出/RVA 字节分析 |
| `phase2/sniff_udp.py` | 原始套接字 UDP 抓包（发现行为分析） |
| `phase2/patch_resource_xml.py` | 语言资源补条目（实验性） |

---

## 5. 启动后可见窗口（原版界面已完整初始化）

| 窗口标题 | 说明 |
|---------|------|
| （Afx 自绘，无标题） | 顶部学生端控制栏：屏幕、手势、消息、文件、考试、帮助、设置、提交文件 |
| **设置名称** | **登录框（本次目标）**，提示"请输入将在教师端标识您身份的名称"，含"登录名:"输入框 |
| 正在连接到教师端 | 连接状态框（进入被控流程时显示） |
| 极域课堂管理系统软件V6.0 2016 豪华版 | 主框架 |
| 课时列表 / 请求帮助 / 远程消息 | 功能对话框 |

---

## 6. 后续结果（已完成）

原版学生端启动与登录框弹出后，已继续完成原版教师端发现并列出学生的端到端验证：

1. 教师端 `TeacherMain.exe` 已进入主界面；
2. 学生端启动后自动回复发现请求；
3. 教师端通过 UDP `5512` 收到学生 `LOGI`；
4. 教师端成员列表显示 `Student:01`，事件区显示 `Student-01: 会话中!`。

完整结论、补丁偏移与一键回归见 `docs/PHASE5_original_teacher_student_e2e.md`。
