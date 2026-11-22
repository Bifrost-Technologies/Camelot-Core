"""Repair named classic starts and explicitly named level-one characters offline.

Keeps race/class fallback rows and equipment untouched. Back up SQLite before changes.
"""
import argparse,datetime,json,socket,sqlite3
from pathlib import Path

def repair(database,output,characters):
    with socket.socket() as s:
        s.settimeout(.5)
        if s.connect_ex(('127.0.0.1',10300))==0:raise RuntimeError('Stop DOL before repairing startup rows or character locations.')
    output.mkdir(parents=True,exist_ok=True)
    stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%d-%H%M%S')
    c=sqlite3.connect(database);c.row_factory=sqlite3.Row
    backup=output/('before-starting-towns-'+stamp+'.sqlite3')
    with sqlite3.connect(backup) as target:c.backup(target)
    report=dict(backup=str(backup),starts=[],characters=[],checks=[])
    mappings={1:(1,0,'Cotswold'),2:(100,100,'Mularn'),3:(200,200,'Mag Mell')}
    zones=json.loads((Path(__file__).resolve().parents[1]/'data/WorldZones.json').read_text())
    with c:
        for realm,(region,zone_id,name) in mappings.items():
            source=c.execute('SELECT * FROM StartupLocation WHERE RealmID=? AND ClientRegionID=0 AND RaceID=0 AND ClassID=0 ORDER BY MinVersion DESC LIMIT 1',(realm,)).fetchone()
            if source is None:raise RuntimeError('Missing realm starting-town template '+str(realm))
            zone=next(z for z in zones if z['id']==zone_id)
            if zone['region']!=source['Region'] or not(zone['originX']<=source['XPos']<zone['originX']+65536 and zone['originY']<=source['YPos']<zone['originY']+65536):raise RuntimeError('Starting town is outside the expected zone')
            current=c.execute('SELECT * FROM StartupLocation WHERE RealmID=? AND ClientRegionID=? AND RaceID=0 AND ClassID=0',(realm,region)).fetchone()
            if current is None:
                row=dict(source);row['StartupLoc_ID']=c.execute('SELECT COALESCE(MAX(StartupLoc_ID),0)+1 FROM StartupLocation').fetchone()[0]
                row['ClientRegionID']=region;row['LastTimeRowUpdated']=datetime.datetime.now(datetime.timezone.utc).isoformat()
                columns=list(row);c.execute('INSERT INTO StartupLocation ('+','.join(columns)+') VALUES ('+','.join('?' for _ in columns)+')',[row[k] for k in columns])
            report['starts'].append(dict(realm=realm,region=region,zone=zone_id,town=name,x=source['XPos'],y=source['YPos']))
        for name in characters:
            ch=c.execute('SELECT Name,Level,Realm,Region,Xpos,Ypos,Zpos FROM DOLCharacters WHERE Name=?',(name,)).fetchone()
            if ch is None or ch['Level']!=1 or ch['Realm'] not in (2,3):raise RuntimeError('Expected named level-one Midgard/Hibernia character '+name)
            region,zone_id,town=mappings[ch['Realm']]
            start=c.execute('SELECT * FROM StartupLocation WHERE RealmID=? AND ClientRegionID=? AND ClassID=0 AND RaceID=0',(ch['Realm'],region)).fetchone()
            c.execute('UPDATE DOLCharacters SET Region=?,Xpos=?,Ypos=?,Zpos=?,Direction=?,BindRegion=?,BindXpos=?,BindYpos=?,BindZpos=?,BindHeading=?,LastTimeRowUpdated=? WHERE Name=?',
                      (region,start['XPos'],start['YPos'],start['ZPos'],start['Heading'],region,start['XPos'],start['YPos'],start['ZPos'],start['Heading'],datetime.datetime.now(datetime.timezone.utc).isoformat(),name))
            report['characters'].append(dict(name=name,before=dict(ch),town=town,zone=zone_id,x=start['XPos'],y=start['YPos']))
        # Audit the same precedence as StartupLocations.GetAllStartupLocationForCharacter.
        candidates=c.execute('SELECT DISTINCT RaceID,ClassID,Region FROM StartupLocation WHERE RaceID>0 AND ClassID>0 AND MinVersion<=173').fetchall()
        checks=0
        for realm,(region,zone_id,town) in mappings.items():
            for candidate in [r for r in candidates if r['Region']==region]:
                selected=c.execute('SELECT * FROM StartupLocation WHERE MinVersion<=173 AND (RaceID=0 OR RaceID=?) AND (ClassID=0 OR ClassID=?) AND (RealmID=0 OR RealmID=?) AND (ClientRegionID=0 OR ClientRegionID=?) ORDER BY (ClientRegionID<>0) DESC,MinVersion DESC,RealmID DESC,ClassID DESC,RaceID DESC LIMIT 1',(candidate['RaceID'],candidate['ClassID'],realm,region)).fetchone()
                if selected['RealmID']!=realm or selected['ClientRegionID']!=region or selected['ClassID']!=0 or selected['RaceID']!=0:raise RuntimeError('Classic town selection failed')
                checks+=1
        report['checks'].append(dict(classicRaceClassChoices=checks))
        si_checks=0
        for realm,region in [(1,51),(2,151),(3,181)]:
            for candidate in [r for r in candidates if r['Region']==region]:
                selected=c.execute('SELECT * FROM StartupLocation WHERE MinVersion<=173 AND (RaceID=0 OR RaceID=?) AND (ClassID=0 OR ClassID=?) AND (RealmID=0 OR RealmID=?) AND (ClientRegionID=0 OR ClientRegionID=?) ORDER BY (ClientRegionID<>0) DESC,MinVersion DESC,RealmID DESC,ClassID DESC,RaceID DESC LIMIT 1',(candidate['RaceID'],candidate['ClassID'],realm,region)).fetchone()
                if selected['Region']!=region or selected['ClientRegionID']!=region:raise RuntimeError('SI choice selected a mainland fallback')
                si_checks+=1
        report['checks'].append(dict(islesRaceClassChoices=si_checks))
    (output/'repair.json').write_text(json.dumps(report,indent=2));c.close()
    print(json.dumps(dict(starts=report['starts'],characters=[dict(name=r['name'],town=r['town'],zone=r['zone']) for r in report['characters']],checks=report['checks']),indent=2))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--database',type=Path,default=Path('C:/Users/proje/source/repos/DOLSharp/Debug/dol.sqlite3.db'));p.add_argument('--output',type=Path,default=Path(__file__).resolve().parents[1]/'artifacts/starting-towns');p.add_argument('--characters',nargs='*',default=[])
    a=p.parse_args();repair(a.database,a.output,a.characters)
