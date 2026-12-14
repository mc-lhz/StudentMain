import ida_auto,idc,ida_kernwin
OUT=r"F:\Reverse\reverse\reverse_analysis\phase2\teacher_analysis\waca_branch_disasm.txt"
def main():
 ida_auto.auto_wait(); out=[]
 ea=0x1006560
 while ea<0x1006660:
  out.append('0x%08X %s'%(ea,idc.generate_disasm_line(ea,0)))
  ea=idc.next_head(ea,0x1006660)
 open(OUT,'w',encoding='utf-8').write('\n'.join(out)); ida_kernwin.msg('written\n'); idc.qexit(0)
main()
