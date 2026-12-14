import struct,sys
p=sys.argv[1]; d=open(p,'rb').read(); base=0x400000
for start,end in [(0x275920,0x275970),(0x275bb0,0x275c00)]:
 print('range',hex(start),hex(end))
 for off in range(start,end,4):
  v=struct.unpack_from('<I',d,off)[0]
  print('%08X file=%08X va=%08X value=%08X'%(off,off,base+off,v))
