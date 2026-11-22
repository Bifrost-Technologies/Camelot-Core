"""Local DOL/Unreal integration; credentials stay in memory, owned processes stop."""
import configparser,json,os,socket,subprocess,time
from pathlib import Path
from unreal_engine import resolve_editor_executable
engine_editor = str(resolve_editor_executable('UnrealEditor.exe'))
root=Path(__file__).resolve().parents[1]
out=root/'tests/build/dol-troll-login';out.mkdir(parents=True,exist_ok=True)
config=configparser.ConfigParser(interpolation=None,strict=False)
config.read('D:/Unreal Projects/Camelot/Config/DefaultGame.ini')
settings=config['Camelot.Login']
env=os.environ.copy()
env['CAMELOT_USERNAME']=settings['Username'].strip('"')
env['CAMELOT_PASSWORD']=config['Camelot.Network']['Password'].strip('"')
env['CAMELOT_CHARACTER']='Testaavb'
startup=subprocess.STARTUPINFO();startup.dwFlags|=subprocess.STARTF_USESHOWWINDOW;startup.wShowWindow=0
def start(command,**kw):return subprocess.Popen(command,env=env,startupinfo=startup,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,**kw)
def available():
    try:
        with socket.create_connection(('127.0.0.1',10300),timeout=.2):return True
    except OSError:return False
assert not available(),'Do not replace a running server; stop it before this integration test.'
server=start(['dotnet','DOLServer.dll'],cwd='C:/Users/proje/source/repos/DOLSharp/Debug',stdin=subprocess.PIPE)
game=None;report={'checks':[]}
try:
    deadline=time.monotonic()+80
    while not available():
        assert server.poll() is None,'DOL exited during startup'
        assert time.monotonic()<deadline,'DOL startup timeout'
        time.sleep(.5)
    runner=root/'tests/build/Release/daoc_frontend_live.exe'
    for args in (['--create'],['--create','--retail-wire'],['--create','--retail-wire','--version173'],['--world'],['--world','--retail-wire'],['--world','--retail-wire','--version173']):
        result=subprocess.run([str(runner),*args],env=env,startupinfo=startup,capture_output=True,text=True,timeout=100)
        print(' '.join(args)+': '+result.stdout.strip(),flush=True)
        assert result.returncode==0,result.stderr
        report['checks'].append(args)
        time.sleep(1)
    log=out/'game.log'
    command=[engine_editor,'D:/Unreal Projects/Camelot/Camelot.uproject',
             '/Game/DAoC/Maps/DAoCLogin','-game','-NullRHI','-unattended','-nosound','-nop4',
             '-CamelotAutoConnect','-CamelotSkipFrontend','-CamelotUsername='+env['CAMELOT_USERNAME'],
             '-CamelotCharacter='+env['CAMELOT_CHARACTER'],'-CamelotRealm=2','-CamelotServer=127.0.0.1','-abslog='+str(log)]
    game=start(command);deadline=time.monotonic()+180;playing=None
    while time.monotonic()<deadline:
        assert game.poll() is None,'Unreal exited before world entry'
        text=log.read_text(errors='replace') if log.exists() else ''
        assert 'Camelot session: Failed' not in text and 'Camelot session: LoadingFailed' not in text,'Unreal login failed; inspect game.log'
        if 'Camelot session: Playing' in text:
            if playing is None:playing=time.monotonic()
            if time.monotonic()-playing>=10:break
        time.sleep(.5)
    else:raise RuntimeError('Unreal world entry timeout')
    assert 'region 100 zone 100 origin' in text,'Troll must enter Vale of Mularn'
    assert 'Blueprint Runtime Error' not in text,'Shared runtime map Blueprint must be clean'
    report['unrealZone']=100;report['playingHoldSeconds']=10;report['passed']=True
    (out/'report.json').write_text(json.dumps(report,indent=2))
    print('Unreal troll entered Vale of Mularn and remained Playing for 10 seconds',flush=True)
finally:
    if game and game.poll() is None:game.terminate();game.wait(timeout=30)
    time.sleep(1)
    if server.poll() is None:
        try:
            server.stdin.write(b'exit\n');server.stdin.flush();server.wait(timeout=25)
        except (BrokenPipeError,subprocess.TimeoutExpired):server.terminate();server.wait(timeout=30)
