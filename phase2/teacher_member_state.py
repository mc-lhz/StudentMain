# 纯标准库读取教师端媒体对象与成员表状态
import ctypes,ctypes.wintypes as wt,sys,json
k=ctypes.WinDLL('kernel32',use_last_error=True)
PROCESS_VM_READ=0x0010; PROCESS_QUERY_INFORMATION=0x0400
MEM_COMMIT=0x1000; MEM_PRIVATE=0x20000
PAGE_READABLE={0x02,0x04,0x08,0x20,0x40,0x80}
class MBI(ctypes.Structure):
 _fields_=[('BaseAddress',ctypes.c_void_p),('AllocationBase',ctypes.c_void_p),('AllocationProtect',wt.DWORD),('PartitionId',wt.WORD),('RegionSize',ctypes.c_size_t),('State',wt.DWORD),('Protect',wt.DWORD),('Type',wt.DWORD)]
def read_mem(h,addr,size):
 buf=ctypes.create_string_buffer(size); n=ctypes.c_size_t()
 if not k.ReadProcessMemory(h,ctypes.c_void_p(addr),buf,size,ctypes.byref(n)): return None
 return buf.raw[:n.value]
def u32(b,o=0): return int.from_bytes(b[o:o+4],'little')
def find_media_object(pid):
 h=k.OpenProcess(PROCESS_VM_READ|PROCESS_QUERY_INFORMATION,False,pid)
 if not h: raise ctypes.WinError(ctypes.get_last_error())
 try:
  addr=0x10000; end=0x7fff0000; pat=bytes.fromhex('44596700'); hits=[]
  mbi=MBI()
  while addr<end:
   if not k.VirtualQueryEx(h,ctypes.c_void_p(addr),ctypes.byref(mbi),ctypes.sizeof(mbi)): break
   base=mbi.BaseAddress or 0; size=mbi.RegionSize or 0
   if not size: break
   if mbi.State==MEM_COMMIT and mbi.Type==MEM_PRIVATE and mbi.Protect in PAGE_READABLE and size<=0x2000000:
    pos=base; remaining=size
    while remaining:
     chunk=min(remaining,0x100000); b=read_mem(h,pos,chunk)
     if b:
      start=0
      while True:
       i=b.find(pat,start)
       if i<0: break
       hits.append(pos+i); start=i+1
     pos+=chunk; remaining-=chunk
   addr=base+size
  return h,hits
 finally:
  pass
def member_count(pid):
 h,hits=find_media_object(pid)
 try:
  if len(hits)!=1: return {'object_count':len(hits),'objects':[hex(x) for x in hits],'member_count':None}
  obj=hits[0]; b=read_mem(h,obj+0xB0,4)
  if not b: return {'object_count':1,'object':hex(obj),'member_count':None,'error':'read head failed'}
  head=u32(b); hb=read_mem(h,head,4)
  if not hb: return {'object_count':1,'object':hex(obj),'head':hex(head),'member_count':None,'error':'read root failed'}
  root=u32(hb); count=0 if root==head else 1
  return {'object_count':1,'object':hex(obj),'head':hex(head),'root':hex(root),'member_count':count}
 finally:
  k.CloseHandle(h)
if __name__=='__main__':
 print(json.dumps(member_count(int(sys.argv[1])),ensure_ascii=False))
