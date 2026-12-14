import frida,sys,time,json
pid=int(sys.argv[1]); seconds=int(sys.argv[2]) if len(sys.argv)>2 else 20
JS=r"""
'use strict';
function hex(b,n){if(b.isNull())return '';n=n||160;try{return Array.from(new Uint8Array(b.readByteArray(n))).map(x=>('0'+x.toString(16)).slice(-2)).join('');}catch(e){return '?';}}
function sa(p){try{if(p.isNull())return 'NULL';const f=p.readU16();if(f!==2)return 'f'+f;const port=(p.add(2).readU8()<<8)|p.add(3).readU8();return [p.add(4).readU8(),p.add(5).readU8(),p.add(6).readU8(),p.add(7).readU8()].join('.')+':'+port;}catch(e){return '?';}}
function log(s){send(s);}
const tm=Process.findModuleByName('TeacherMain.exe');
const w=Process.findModuleByName('WS2_32.dll');
for(const n of ['recvfrom','sendto']){const a=w.getExportByName(n);Interceptor.attach(a,{onEnter(args){this.n=n;this.a=args;if(n==='recvfrom'){this.buf=args[1];this.from=args[4];}else{const len=args[2].toInt32();const data=hex(args[1],Math.min(len,160));if(data.startsWith('4c4f474f')||data.startsWith('414e4e4f')||data.startsWith('41455152'))log('WS sendto len='+len+' to='+sa(args[4])+' '+data);}},onLeave(r){if(this.n==='recvfrom'&&r.toInt32()>0){const data=hex(this.buf,Math.min(r.toInt32(),160));if(data.startsWith('4c4f474f')||data.startsWith('414e4e4f')||data.startsWith('41455152'))log('WS recvfrom RET '+r+' from='+sa(this.from)+' '+data);}}});}
Interceptor.attach(tm.base.add(0x4CB540),{onEnter(args){const t=this.context.ecx;const src=args[0].toUInt32();const p=args[1];const len=args[2].toInt32();const magic=p.isNull()?0:p.readU32();log('MEDIA_HANDLER this='+t+' src=0x'+src.toString(16)+' len='+len+' magic=0x'+magic.toString(16)+' '+hex(p,Math.min(len,160)));},onLeave(r){log('MEDIA_HANDLER RET '+r);}});
log('READY');
"""
d=frida.get_local_device();s=d.attach(pid);sc=s.create_script(JS);sc.on('message',lambda m,data:print(json.dumps(m,ensure_ascii=False),flush=True));sc.load();time.sleep(seconds);s.detach()
