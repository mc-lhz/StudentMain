# 原版客户端动态验证报告

## 最终结论

**原版 `TeacherMain.exe` 与原版 `StudentMain.exe` 已在本机完成发现、上线和成员列表展示。**

- 教师端主界面正常显示；
- 学生端自动回复教师发现请求；
- 学生端通过 UDP `5512` 发送 `LOGI`；
- 教师端成员列表显示 `Student:01`；
- 教师端事件区显示 `Student-01: 会话中!`；
- 一键回归输出 `RESULT=E2E_OK`。

证据：`docs/screenshot_teacher_student_online.png`

详细报告：`docs/PHASE5_original_teacher_student_e2e.md`

## 测试环境

- 工作目录：`F:\Reverse\reverse\reverse_analysis`
- 学生端工作副本：`F:\Reverse\reverse\work\studentmain\StudentMain.exe`
- 教师端工作副本：`F:\Reverse\reverse\work\teacher_installed\TeacherMain.exe`
- Python：3.9.0（回归脚本仅使用标准库）
- 网络：VMware VMnet1 `192.168.49.1`
- 未安装服务或驱动，未修改 `F:\Reverse\reverse\studentmain` 原始目录

## 关键注册表

```text
HKLM\Software\WOW6432Node\TopDomain\e-Learning Class V6.0
  RootDirectory   = F:\Reverse\reverse\work\teacher_installed
  LanguageID      = 2052
  ComlayerAddress = 127.0.0.1
  ComlayerPort    = 8090
  AutoLogin       = 1
```

同时写入对应 HKCU 键，并创建零字节 `C:\Users\Public\Wks\LimitDate.dat`。

## 真实链路

```text
TeacherMain.exe
  └─ UDP 224.50.50.42:4705  CANC / OONC
       └─ StudentMain.exe ASK
            └─ TeacherMain.exe WACA
                 └─ StudentMain.exe 频道到达事件
                      └─ UDP 225.2.2.1:5512 ANNO (教师)
                           └─ StudentMain.exe LOGI (446 字节)
                                └─ TeacherMain.exe 成员表 + UI
```

TCP `4806` / `53176` 存在，但不是本次成员上线的主要握手通道。

## 早期失败与修复

| 阶段 | 现象 | 根因 | 修复 |
|------|------|------|------|
| 学生端首次启动 | `0xC0000005 @ RVA 0x12CA0` | 缺少 `LanguageID=2052`，资源字符串为 NULL | 写注册表 |
| 教师端首次启动 | 初始化失败、立即退出 | MSI 表/资源/策略 DLL/语言路径不完整 | 重建工作副本、补齐资源与 `LimitDate.dat` |
| 同机发现 | 学生收不到教师广播 | `LibComLayer.dll` 丢弃本机源地址 | 修补双方 `LibComLayer.dll` |
| 学生不上线 | 收到 `WACA` 但无频道事件 | `LibBaseTrans.dll` 分支跳过上报 | 修补学生端 `0x660B` |
| 学生不发 `LOGI` | 同机 `ANNO` 被媒体层丢弃 | 学生端两处自源过滤 | 修补学生端 `0x15822`、`0x17481` |
| 教师端崩溃 | `0xC0000005 @ RVA 0xCAD6D` | 定时器遍历成员表与 `LOGI` 插入竞争 | 启动前跳过后台成员表遍历，保留 `ANNO` 发送 |

## 一键回归

```powershell
cd F:\Reverse\reverse\reverse_analysis
python phase2\run_original_e2e.py
```

成功输出末尾：

```text
RESULT=E2E_OK
```

回归脚本会自动清理双方进程；如需保留界面：

```powershell
python phase2\run_original_e2e.py --keep-running
```

## 说明

- 无连接不会导致学生端退出；学生端在未发现教师时也保持运行。
- 本轮教师端崩溃均为教师端自身媒体成员表并发问题，不是学生端断连引起。
- 所有二进制补丁都在 `work` 工作副本或进程运行时生效，原始样本保持不变。
