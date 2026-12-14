import ida_auto,ida_funcs,ida_hexrays,idc,ida_kernwin
OUT=r"F:\Reverse\reverse\reverse_analysis\phase2\teacher_analysis\studentmain_connect_flow.txt"
TARGETS=[0x4431D0,0x447860,0x451F30,0x452160,0x451DD0,0x448EC0]
def main():
 ida_auto.auto_wait(); out=[]
 for ea in TARGETS:
  f=ida_funcs.get_func(ea); out.append('\n=== 0x%08X %s ==='%(ea,ida_funcs.get_func_name(ea) if f else '<none>'))
  if f:
   try: out.append(str(ida_hexrays.decompile(f.start_ea)))
   except Exception as e: out.append(repr(e))
 open(OUT,'w',encoding='utf-8').write('\n'.join(out)); ida_kernwin.msg('written\n'); idc.qexit(0)
main()
