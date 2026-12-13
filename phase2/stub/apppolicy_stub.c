/* LibAppPolicy.dll 桩实现
 * TeacherMain.exe 从该 DLL 导入 9 个策略接口；缺失导致进程无法启动。
 * 桩仅保证导入解析成功，返回值一律 0/NULL（策略功能不可用但不影响主流程）。
 * 构建：gcc -m32 -shared -o LibAppPolicy.dll apppolicy_stub.c -Wl,--export-all-symbols
 */

int AppPolicy_Import(void) { return 0; }
int AppPolicy_Export(void) { return 0; }
int AppPolicy_AddBlackList(void) { return 0; }
int AppPolicy_AddWhiteList(void) { return 0; }
int AppPolicy_ShowAdvancedPolicy(void) { return 0; }
int AppPolicy_InitPolicyNotify(void) { return 0; }
void *AppPolicy_GetBlackListPolicyPtr(void) { return 0; }
void *AppPolicy_GetWhiteListPolicyPtr(void) { return 0; }
void *AppPolicy_GetFreeUsePolicyPtr(void) { return 0; }
