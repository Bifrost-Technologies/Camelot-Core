"""Run the real game against a local protocol fixture; never touches DOL accounts."""
import json,os,socket,struct,subprocess,time
from pathlib import Path
from unreal_engine import resolve_editor_executable
engine_editor = str(resolve_editor_executable('UnrealEditor.exe'))
root=Path(__file__).resolve().parents[1]
out=root/'tests/build/world-travel'
out.mkdir(parents=True,exist_ok=True)
zones={z['id']:z for z in json.loads((root/'data/WorldZones.json').read_text())}
listener=socket.socket();listener.bind(('127.0.0.1',0));listener.listen(1);listener.settimeout(90)
env=os.environ.copy();env['CAMELOT_PASSWORD']='fixture-secret'
log=out/'game.log'
command=[engine_editor,'D:/Unreal Projects/Camelot/Camelot.uproject',
         '/Game/DAoC/Maps/DAoCLogin','-game','-NullRHI','-unattended','-nosound','-nop4',
         '-CamelotAutoConnect','-CamelotSkipFrontend','-CamelotUsername=Worldtest','-CamelotCharacter=Worldtest',
         '-CamelotRealm=2','-CamelotServer=127.0.0.1','-CamelotPort='+str(listener.getsockname()[1]),'-abslog='+str(log)]
startup=subprocess.STARTUPINFO();startup.dwFlags|=subprocess.STARTF_USESHOWWINDOW;startup.wShowWindow=0
process=subprocess.Popen(command,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,startupinfo=startup)
visited=[]
try:
    peer,_=listener.accept();peer.settimeout(1)
    def send(op,b=b''):peer.sendall(struct.pack('>H',len(b))+bytes([op])+b)
    def position(id):
        z=zones[id];b=bytearray(24);struct.pack_into('>HHIIH',b,0,42,5000,z['originX']+30000,z['originY']+30000,0)
        struct.pack_into('>H',b,20,z['region']);return b
    def jump(id):
        z=zones[id];return struct.pack('>IIHHHH',z['originX']+30000,z['originY']+30000,42,5000,0,0)
    buffer=b'';current=100;phase=0;deadline=time.monotonic()+180
    while time.monotonic()<deadline:
        try:chunk=peer.recv(65536)
        except socket.timeout:continue
        if not chunk:raise RuntimeError('Client disconnected before all transitions')
        buffer+=chunk
        while len(buffer)>=12 and len(buffer)>=int.from_bytes(buffer[:2],'big')+12:
            size=int.from_bytes(buffer[:2],'big')+12;frame,buffer=buffer[:size],buffer[size:];op=frame[9]
            if op==0xf4:send(0x22,bytes(5))
            elif op==0xa7:send(0x2a)
            elif op==0xfc:
                b=bytearray(24+1840);b[24:33]=b'Worldtest';b[24+122]=2;b[24+124]=137;b[24+126]=100
                send(0xfd,b)
            elif op==0x10:send(0x28,b'\x01\x00')
            elif op==0xbf:send(0x2d,b'\x00')
            elif op==0xd4:send(0x20,position(current))
            elif op==0xe8:send(0x2b,b'\x00')
            elif op==0xa9:
                zone=int.from_bytes(frame[20:22],'big')
                if zone!=current:continue
                visited.append(zone);print('Player active in zone',zone,flush=True)
                if phase==0:current=101;send(0x04,jump(current))
                elif phase==1:current=200;send(0xb7,struct.pack('>HH',200,200))
                elif phase==2:current=0;send(0xb7,struct.pack('>HH',1,0))
                else:break
                phase+=1
        if visited==[100,101,200,0]:break
    assert visited==[100,101,200,0],visited
    text=log.read_text(errors='replace')
    assert 'DaocLoginGameMode' in text and 'DaocGameMode' in text,'Both map game modes must run'
    assert all(f'zone {id} origin' in text for id in visited),'Each zone must finish rendering'
    (out/'report.json').write_text(json.dumps(dict(visited=visited,passed=True),indent=2))
    print('Login map -> Midgard -> same-region teleport -> Hibernia -> Albion passed',flush=True)
finally:
    listener.close()
    if process.poll() is None:process.terminate()
    process.wait(timeout=30)
