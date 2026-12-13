/* LibWebPolicy.dll 桩实现
 * TeacherMain.exe 从该 DLL 导入 9 个 Web 策略接口；缺失导致进程无法启动。
 * 构建：gcc -m32 -shared -o LibWebPolicy.dll webpolicy_stub.c -Wl,--export-all-symbols
 */

int WebPolicy_Import(void) { return 0; }
int WebPolicy_Export(void) { return 0; }
int WebPolicy_AddBlackList(void) { return 0; }
int WebPolicy_AddWhiteList(void) { return 0; }
int WebPolicy_ShowAdvancedPolicy(void) { return 0; }
int WebPolicy_InitPolicyNotify(void) { return 0; }
void *WebPolicy_GetBlackListPolicyPtr(void) { return 0; }
void *WebPolicy_GetWhiteListPolicyPtr(void) { return 0; }
void *WebPolicy_GetFreeUsePolicyPtr(void) { return 0; }
