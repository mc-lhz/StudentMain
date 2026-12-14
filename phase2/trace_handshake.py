# 同时跟踪原版学生端/教师端的发现与 UDP 5512 握手
import frida, time, sys, json, subprocess, os

student_pid = int(sys.argv[1])
teacher_pid = int(sys.argv[2])
seconds = int(sys.argv[3]) if len(sys.argv) > 3 else 30

JS = r"""
'use strict';
function hex(b,n){if(b.isNull())return '';n=n||160;try{return Array.from(new Uint8Array(b.readByteArray(n))).map(x=>('0'+x.toString(16)).slice(-2)).join('');}catch(e){return '?';}}
function sa(p){try{if(p.isNull())return 'NULL';const f=p.readU16();if(f!==2)return 'f'+f;const port=(p.add(2).readU8()<<8)|p.add(3).readU8();return [p.add(4).readU8(),p.add(5).readU8(),p.add(6).readU8(),p.add(7).readU8()].join('.')+':'+port;}catch(e){return '?';}}
function mod(a){const m=Process.findModuleByAddress(a);return m?m.name+'+0x'+a.sub(m.base).toString(16):'0x'+a.toString();}
function log(s){send(s);}
const w=Process.getModuleByName('WS2_32.dll');
for(const n of ['sendto','recvfrom','connect','WSAConnect']){
  const a=w.getExportByName(n);
  Interceptor.attach(a,{
    onEnter(args){this.n=n;this.a=args;
      if(n==='sendto'){
        const len=args[2].toInt32(); const to=sa(args[4]); const data=hex(args[1],Math.min(len,160));
        if(to.endsWith(':5512')||to.endsWith(':4705')||data.startsWith('414e4e4f')||data.startsWith('4b414341')||data.startsWith('57414341')) log('WS '+n+' len='+len+' to='+to+' '+data);
      }else if(n==='recvfrom'){this.buf=args[1];this.from=args[4];}
      else if(n==='connect'||n==='WSAConnect') log('WS '+n+' '+sa(args[1]));
    },
    onLeave(r){if(this.n==='recvfrom'&&r.toInt32()>0){const from=sa(this.from);const data=hex(this.buf,Math.min(r.toInt32(),160));if(from.endsWith(':5512')||from.endsWith(':4705')||data.startsWith('414e4e4f')||data.startsWith('4b414341')||data.startsWith('57414341'))log('WS recvfrom RET '+r+' from='+from+' '+data);}}
  });
}
const sm=Process.findModuleByName('StudentMain.exe');
if(sm){
function hooksm(ea,name){try{const a=sm.base.add(ea);Interceptor.attach(a,{onEnter(args){log('SM '+name+' this='+this.context.ecx+' args='+Array.from(args).slice(0,5).map(x=>x.toString()).join(','));},onLeave(r){log('SM RET '+name+' '+r);}});log('HOOK '+name+' '+a);}catch(e){log('HOOKERR '+name+' '+e);}}
hooksm(0x431D0,'ConnectToTeacher');
hooksm(0x16260,'StartUdpChannel');
let vtHooked=false;
try{Interceptor.attach(sm.base.add(0x156D0),{onEnter(args){
  const obj=args[0]; log('SM UdpThread obj='+obj+' data='+hex(obj,96));
  try{const vt=obj.readPointer();const fn=vt.add(8).readPointer();log('SM UdpThread vt='+vt+' fn='+fn+' '+mod(fn));
    if(!vtHooked){vtHooked=true;Interceptor.attach(fn,{onEnter(a){log('SM UDPVIRTUAL enter this='+a[0]);},onLeave(r){log('SM UDPVIRTUAL leave '+r);}});}
  }catch(e){log('SM UdpThread readerr '+e);}
}});}catch(e){log('HOOKERR UdpThread '+e);}
}
const bt=Process.findModuleByName('LibBaseTrans.dll');
if(bt){
for(const name of ['?OnReceiveComplete@CFindTeacherTransaction@@UAEXPAXK@Z','?OnReceiveComplete@CPassiveFindTeacherTransaction@@UAEXPAXK@Z','?SendAnswerAccessible@CFindTeacherTransaction@@IAEXK@Z']){
  try{const a=bt.getExportByName(name);Interceptor.attach(a,{onEnter(args){const t=this.context.ecx;if(name.indexOf('OnReceive')>=0){const len=args[1].toInt32();log('BT '+name+' this='+t+' len='+len+' '+hex(args[0],Math.min(len,160)));}else log('BT '+name+' this='+t+' arg='+args[0]);}});log('HOOK '+name);}catch(e){}
}
}
log('READY');
"""

def attach(pid, label):
    d = frida.get_local_device()
    s = d.attach(pid)
    sc = s.create_script(JS)
    sc.on('message', lambda m, data: print(label, json.dumps(m, ensure_ascii=False), flush=True))
    sc.load()
    return s, sc

sessions = []
try:
    if student_pid == 0:
        sessions.append(attach(teacher_pid, 'TEACHER'))
        exe = r'F:\Reverse\reverse\work\studentmain\StudentMain.exe'
        proc = subprocess.Popen([exe], cwd=os.path.dirname(exe))
        student_pid = proc.pid
        print('LAUNCHED StudentMain PID=%d' % student_pid, flush=True)
        time.sleep(0.35)
        sessions.append(attach(student_pid, 'STUDENT'))
    else:
        sessions.append(attach(student_pid, 'STUDENT'))
        sessions.append(attach(teacher_pid, 'TEACHER'))
    time.sleep(seconds)
finally:
    for s, sc in sessions:
        try: s.detach()
        except Exception: pass
