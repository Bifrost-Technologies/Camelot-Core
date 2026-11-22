"""Add neutral, retaliating starter wolves to the local DOL database offline."""
import argparse,configparser,datetime,json,math,socket,sqlite3,uuid
from pathlib import Path
from PIL import Image

def ground(zone,x,y):
    directory=Path(zone['directory']);ini=configparser.ConfigParser();ini.read(directory/'sector.dat')
    with Image.open(directory/'terrain.pcx') as t,Image.open(directory/'offset.pcx') as o:
        t=t.convert('RGB');o=o.convert('RGB');w,h=t.size
        gx=(x-zone['originX'])*(w-1)/65536;gy=(y-zone['originY'])*(h-1)/65536
        cx=min(int(gx),w-2);cy=min(int(gy),h-2);fx=gx-cx;fy=gy-cy
        assert 0<=gx<=w-1 and 0<=gy<=h-1
        def height(dx,dy):return t.getpixel((cx+dx,cy+dy))[0]*ini.getint('terrain','scalefactor')+o.getpixel((cx+dx,cy+dy))[0]*ini.getint('terrain','offsetfactor')
        a,b,c,d=height(0,0),height(1,0),height(0,1),height(1,1)
        raw=a+(b-a)*fx+(d-b)*fy if fy<=fx else a+(d-c)*fx+(c-a)*fy
        return round(raw*65536/((w-1)*255))

def seed(database,migration,output):
    with socket.socket() as s:
        s.settimeout(.3);assert s.connect_ex(('127.0.0.1',10300))!=0,'Stop DOL before writing its database.'
    output=output.resolve();output.mkdir(parents=True,exist_ok=True)
    c=sqlite3.connect(database);c.row_factory=sqlite3.Row
    backup=output/('before-wolves-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S')+'.sqlite3')
    with sqlite3.connect(backup) as target:c.backup(target)
    zones=json.loads((migration/'zones.json').read_text())['zones'];report=[]
    centers=[('Cotswold',1,562418,512268),('Mularn',100,802869,726016),('Myrkwood',100,797599,893738),('Hibernia starter',200,347279,489681)]
    with c:
        for area,region,x,y in centers:
            zone=next(z for z in zones.values() if z['region']==region and z['type']==0 and z['originX']<=x<z['originX']+65536 and z['originY']<=y<z['originY']+65536)
            for index,(dx,dy) in enumerate([(100,0),(500,180),(-450,350),(650,-500)]):
                key=str(uuid.uuid5(uuid.NAMESPACE_URL,f'camelot/starter-wolves/{region}/{area}/{index}'))
                if c.execute('SELECT 1 FROM Mob WHERE Mob_ID=?',(key,)).fetchone():continue
                values=dict(ClassType='DOL.GS.GameNPC',Name='young grey wolf',X=x+dx,Y=y+dy,Z=ground(zone,x+dx,y+dy),
                    Region=region,Model=47,Size=60,Level=1 if index<2 else 2,Realm=0,Speed=180,Heading=3072,
                    Strength=10,Constitution=10,Dexterity=20,Quickness=20,Intelligence=10,Piety=10,Empathy=10,Charisma=10,
                    AggroLevel=0,AggroRange=0,MeleeDamageType=2,RespawnInterval=60,RoamingRange=0,MaxDistance=1200,
                    BodyType=1,NPCTemplateID=0,PackageID='Camelot_StarterWolves',Mob_ID=key,
                    LastTimeRowUpdated=datetime.datetime.now().isoformat(sep=' '))
                columns=list(values);c.execute('INSERT INTO Mob ('+','.join(columns)+') VALUES ('+','.join('?' for _ in columns)+')',[values[k] for k in columns])
                report.append(dict(area=area,zone=zone['id'],**values))
    c.close();(output/'wolves.json').write_text(json.dumps(dict(backup=str(backup),added=report),indent=2));print('Added',len(report),'starter wolves; database backed up.')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--database',required=True);p.add_argument('--migration',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();seed(a.database,a.migration,a.output)
