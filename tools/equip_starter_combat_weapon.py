"""Equip Testaavb with a level-one Midgard hammer, offline and with a backup."""
import datetime,json,socket,sqlite3,uuid
from pathlib import Path
root=Path(__file__).resolve().parents[1];out=root/'tests/build/starter-combat'
out.mkdir(parents=True,exist_ok=True)
with socket.socket() as probe:
    probe.settimeout(.3);assert probe.connect_ex(('127.0.0.1',10300))!=0,'Stop DOL first'
c=sqlite3.connect('C:/Users/proje/source/repos/DOLSharp/Debug/dol.sqlite3.db');c.row_factory=sqlite3.Row
backup=out/('before-starter-weapon-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S')+'.sqlite3')
with sqlite3.connect(backup) as target:c.backup(target)
character=c.execute('SELECT DOLCharacters_ID,Class FROM DOLCharacters WHERE Name=?',('Testaavb',)).fetchone()
assert character and character['Class']==35,'Expected Seer character'
key='camelot_starter_midgard_hammer';now=datetime.datetime.now().isoformat(sep=' ')
with c:
    if not c.execute('SELECT 1 FROM ItemTemplate WHERE Id_nb=?',(key,)).fetchone():
        item=dict(c.execute('SELECT * FROM ItemTemplate WHERE Id_nb=?',('recruits_club',)).fetchone())
        for column in item:
            if column.startswith('Bonus') or column in ('ExtraBonus','ExtraBonusType'):item[column]=0
        item.update(Id_nb=key,ItemTemplate_ID=str(uuid.uuid4()),Name='Starter Hammer',Level=1,Item_Type=10,
            Object_Type=12,Model=14,DPS_AF=12,SPD_ABS=30,Realm=2,AllowedClasses='0',
            PackageID='Camelot_StarterCombat',LastTimeRowUpdated=now)
        columns=list(item);c.execute('INSERT INTO ItemTemplate ('+','.join('"'+k+'"' for k in columns)+') VALUES ('+
            ','.join('?' for k in columns)+')',[item[k] for k in columns])
    owner=character['DOLCharacters_ID']
    old=c.execute('SELECT Inventory_ID,ITemplate_Id FROM Inventory WHERE OwnerID=? AND SlotPosition=10',(owner,)).fetchall()
    retained=False
    for entry in old:
        if entry['ITemplate_Id']==key:retained=True;continue
        used={r[0] for r in c.execute('SELECT SlotPosition FROM Inventory WHERE OwnerID=?',(owner,))}
        free=next((s for s in range(40,80) if s not in used),None);assert free,'Backpack full'
        c.execute('UPDATE Inventory SET SlotPosition=? WHERE Inventory_ID=?',(free,entry['Inventory_ID']))
    if not retained:c.execute('INSERT INTO Inventory (Inventory_ID,OwnerID,ITemplate_Id,SlotPosition,Count,Condition,Durability,LastTimeRowUpdated) VALUES (?,?,?,?,?,?,?,?)',
        (str(uuid.uuid4()),owner,key,10,1,50000,50000,now))
c.close();(out/'starter-weapon.json').write_text(json.dumps({'character':'Testaavb','template':key,'backup':str(backup)},indent=2))
print('Equipped Testaavb with a level-one starter hammer; existing weapon preserved.')
