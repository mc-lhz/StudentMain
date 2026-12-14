import struct,sys
p=sys.argv[1]; d=open(p,'rb').read(); pe=struct.unpack_from('<I',d,0x3c)[0]; n=struct.unpack_from('<H',d,pe+6)[0]; opt=struct.unpack_from('<H',d,pe+20)[0]; base=struct.unpack_from('<I',d,pe+24+28)[0]
print('base',hex(base),'sections',n)
for i in range(n):
 o=pe+24+opt+i*40; name=d[o:o+8].rstrip(b'\0').decode(errors='replace'); vs,va,rs,rp=struct.unpack_from('<IIII',d,o+8); print(name,'VA',hex(va),'VS',hex(vs),'RAW',hex(rp),'RS',hex(rs))
for off in [0x275940,0x275944,0x275948,0x27594c,0x275950,0x275954]:
 print(hex(off),hex(struct.unpack_from('<I',d,off)[0]))
