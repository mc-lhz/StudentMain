import ida_auto,ida_funcs,ida_hexrays,idc,ida_kernwin
OUT=r"F:\Reverse\reverse\reverse_analysis\phase2\teacher_analysis\waca_container_helpers.txt"
def main():
 ida_auto.auto_wait(); out=[]
 for ea in [0x1001B410,0x1001B560,0x1001B2B0,0x1001E7C0]:
  f=ida_funcs.get_func(ea); out.append('\n=== 0x%08X %s ==='%(ea,ida_funcs.get_func_name(ea) if f else '<none>'))
  if f:
   try: out.append(str(ida_hexrays.decompile(f.start_ea)))
   except Exception as e: out.append(repr(e))
 open(OUT,'w',encoding='utf-8').write('\n'.join(out)); ida_kernwin.msg('written\n'); idc.qexit(0)
main()
