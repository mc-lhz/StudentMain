import ida_auto,ida_funcs,ida_hexrays,idc,ida_kernwin
OUT=r"F:\Reverse\reverse\reverse_analysis\phase2\teacher_analysis\teacher_media_protocol.txt"
TARGETS=[0x4CB567,0x4CB5EB,0x4CB7C0,0x4CA2D8,0x4CAEBF,0x4CAEFB,0x4C9520,0x4C964A,0x4C9800]
def main():
 ida_auto.auto_wait(); out=[]; seen=set()
 for ea in TARGETS:
  f=ida_funcs.get_func(ea)
  out.append('\n=== target 0x%08X func=%s ==='%(ea, hex(f.start_ea) if f else '<none>'))
  if f and f.start_ea not in seen:
   seen.add(f.start_ea)
   try: out.append(str(ida_hexrays.decompile(f.start_ea)))
   except Exception as e: out.append(repr(e))
 open(OUT,'w',encoding='utf-8').write('\n'.join(out)); ida_kernwin.msg('written %d funcs\n'%len(seen)); idc.qexit(0)
main()
