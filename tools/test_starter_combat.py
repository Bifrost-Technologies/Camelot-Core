"""Exercise a real DOL wolf kill, with an owned server and private credentials.

Uses Testaavb's existing position beside the seeded Myrkwood wolf. Changes to
XP/health are normal server gameplay and persist; no character stats are edited.
"""
import configparser,json,os,socket,subprocess,time
from pathlib import Path

root=Path(__file__).resolve().parents[1]
out=root/'tests/build/starter-combat';out.mkdir(parents=True,exist_ok=True)
config=configparser.ConfigParser(interpolation=None,strict=False)
config.read('D:/Unreal Projects/Camelot/Config/DefaultGame.ini')
env=os.environ.copy()
env['CAMELOT_USERNAME']=config['Camelot.Login']['Username'].strip('"')
env['CAMELOT_PASSWORD']=config['Camelot.Network']['Password'].strip('"')
env['CAMELOT_CHARACTER']='Testaavb'
startup=subprocess.STARTUPINFO();startup.dwFlags|=subprocess.STARTF_USESHOWWINDOW;startup.wShowWindow=0
def available():
    try:
        with socket.create_connection(('127.0.0.1',10300),timeout=.2):return True
    except OSError:return False
assert not available(),'Stop the existing DOL server before this test.'
server=subprocess.Popen(['dotnet','DOLServer.dll'],cwd='C:/Users/proje/source/repos/DOLSharp/Debug',
    startupinfo=startup,stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
try:
    deadline=time.monotonic()+90
    while not available():
        assert server.poll() is None,'Server exited'
        assert time.monotonic()<deadline,'Server startup timeout'
        time.sleep(.5)
    with (out/'combat.log').open('w') as log:
        result=subprocess.run([str(root/'tests/build/Release/daoc_frontend_live.exe'),'--world','--combat'],
            env=env,startupinfo=startup,stdout=log,stderr=subprocess.STDOUT,text=True,timeout=200)
    transcript=(out/'combat.log').read_text()
    print(transcript,flush=True)
    assert result.returncode==0,transcript
    (out/'combat-report.json').write_text(json.dumps({'passed':True,'character':'Testaavb','zone':105,
        'checks':['server melee damage','NPC death','XP update','attack stops after target death','server wolf respawn']},indent=2))
finally:
    if server.poll() is None:
        try:server.stdin.write(b'exit\n');server.stdin.flush();server.wait(timeout=25)
        except (BrokenPipeError,subprocess.TimeoutExpired):server.terminate();server.wait(timeout=30)
