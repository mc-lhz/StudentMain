"""IDA：定位 TeacherMain 中 5000/5512/4806 等端口常量及监听函数。"""
import ida_auto,ida_funcs,ida_hexrays,ida_ida,ida_kernwin,idc,idautils
OUT=r"F:\Reverse\reverse\reverse_analysis\phase2\teacher_analysis\teacher_ports.txt"
VALUES=[5000,5512,4806,0x1388,0x1588,0x12C6]
def main():
 ida_auto.auto_wait(); out=[]; seen=set()
 ea=ida_ida.inf_get_min_ea(); end=ida_ida.inf_get_max_ea()
 while ea<end:
  for v in VALUES:
   # 搜索指令立即数
   for x in idautils.XrefsTo(ea):
    pass
  ea=idc.next_head(ea,end)
 # 用文本反汇编搜索更可靠：遍历函数指令
 ea=ida_ida.inf_get_min_ea()
 while ea<end:
  line=idc.generate_disasm_line(ea,0) or ''
  if any(('0x%X'%v) in line.upper() or ('%d'%v) in line for v in VALUES):
   f=ida_funcs.get_func(ea)
   out.append('0x%08X %s'%(ea,line))
   if f and f.start_ea not in seen:
    seen.add(f.start_ea)
    try: out.append('\n--- FUNC 0x%08X %s ---\n%s'%(f.start_ea,ida_funcs.get_func_name(f.start_ea),ida_hexrays.decompile(f.start_ea)))
    except Exception as e: out.append(repr(e))
  ea=idc.next_head(ea,end)
 open(OUT,'w',encoding='utf-8').write('\n'.join(out)); ida_kernwin.msg('written %d funcs\n'%len(seen)); idc.qexit(0)
main()
