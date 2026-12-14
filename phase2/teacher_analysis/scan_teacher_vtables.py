import struct,sys
p=sys.argv[1]
d=open(p,'rb').read()
base=0x400000
for va in [0x4CA190,0x4CB540,0x4CAC70,0x4C94C0,0x4C95F0,0x4C9780]:
 pat=struct.pack('<I',va); hits=[]; off=0
 while True:
  i=d.find(pat,off)
  if i<0: break
  hits.append(i); off=i+1
 print(hex(va),[hex(x) for x in hits])
 for h in hits:
  lo=max(0,h-32); hi=min(len(d),h+48)
  print(' ',hex(lo),d[lo:hi].hex())
