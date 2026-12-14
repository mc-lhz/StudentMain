import ida_auto,ida_funcs,ida_hexrays,idc,ida_kernwin
OUT=r"F:\Reverse\reverse\reverse_analysis\phase2\teacher_analysis\libelcbaseui_crash_57bb2.txt"
def main():
 ida_auto.auto_wait(); ea=0x10000000+0x57bb2; f=ida_funcs.get_func(ea); out=['EA=0x%08X func=%s'%(ea,ida_funcs.get_func_name(f.start_ea) if f else '<none>')]
 if f:
  out.append(str(ida_hexrays.decompile(f.start_ea)))
 open(OUT,'w',encoding='utf-8').write('\n'.join(out)); ida_kernwin.msg('written\n'); idc.qexit(0)
main()
