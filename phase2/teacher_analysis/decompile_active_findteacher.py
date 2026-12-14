import ida_auto,ida_funcs,ida_hexrays,idc,ida_kernwin
OUT=r"F:\Reverse\reverse\reverse_analysis\phase2\teacher_analysis\libbasetrans_active_findteacher.txt"
NAMES=[
'?OnReceiveComplete@CFindTeacherTransaction@@UAEXPAXK@Z',
'?SendAnswerAccessible@CFindTeacherTransaction@@IAEXK@Z',
'?AddUnconnectedMember@CFindTeacherTransaction@@QAEXPAUtagCLIENTID@@@Z',
'?SendAnnounceAutoConnect@CFindTeacherTransaction@@IAEXXZ',
'?SendAnnounceChannel@CFindTeacherTransaction@@IAEXXZ',
'?Startup@CFindTeacherTransaction@@QAEHPA_WKPAUtagCLIENTID@@HPAKHK@Z']
def main():
 ida_auto.auto_wait(); out=[]
 for n in NAMES:
  ea=idc.get_name_ea(idc.BADADDR,n); out.append('\n=== %s 0x%08X ==='%(n,ea))
  f=ida_funcs.get_func(ea)
  if not f: out.append('no func'); continue
  try:
   cf=ida_hexrays.decompile(f.start_ea); out.append(str(cf) if cf else 'failed')
  except Exception as e: out.append(repr(e))
 open(OUT,'w',encoding='utf-8').write('\n'.join(out)); ida_kernwin.msg('written '+OUT+'\n'); idc.qexit(0)
main()
