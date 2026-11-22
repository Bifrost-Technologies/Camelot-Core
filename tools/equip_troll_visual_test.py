"""Equip Testaavb offline with the available Possessed Inconnu plate models.

Creates a SQLite backup first. Existing equipped items move into free backpack
slots; no character or inventory rows are deleted. Requires the DOL server stopped.
"""
import argparse,datetime,json,socket,sqlite3,uuid
from pathlib import Path

def equip(database,output):
    database=database.resolve();output=output.resolve()
    with socket.socket() as probe:
        probe.settimeout(.3)
        assert probe.connect_ex(('127.0.0.1',10300)) != 0,'Stop DOL before editing its database.'
    output.mkdir(parents=True,exist_ok=True)
    connection=sqlite3.connect(str(database),timeout=10)
    connection.row_factory=sqlite3.Row
    character=connection.execute("SELECT DOLCharacters_ID,Name,Race,CreationModel FROM DOLCharacters WHERE Name='Testaavb'").fetchone()
    assert character and character['Race']==6 and character['CreationModel']==137,'Expected Testaavb troll not found.'
    stamp=datetime.datetime.now().strftime('%Y%m%d-%H%M%S')
    backup=output/('before-inconnu-plate-'+stamp+'.sqlite3')
    with sqlite3.connect(str(backup)) as destination:connection.backup(destination)
    now=datetime.datetime.now().isoformat(sep=' ')
    report={'character':'Testaavb','backup':str(backup),'items':[],
            'unavailable':[{'model':2790,'reason':'Client table has no helmet mesh or skin reference.'}]}
    with connection:
        occupied={r[0] for r in connection.execute('SELECT SlotPosition FROM Inventory WHERE OwnerID=?',(character['DOLCharacters_ID'],))}
        for slot,model,label in ((25,2787,'Chest'),(27,2788,'Leggings'),(28,2789,'Sleeves'),(23,2791,'Boots'),(22,2792,'Gauntlets')):
            key='ue_visual_inconnu_plate_'+label.lower()
            template=connection.execute('SELECT * FROM ItemTemplate WHERE Id_nb=?',(key,)).fetchone()
            if not template:
                values=dict(connection.execute("SELECT * FROM ItemTemplate WHERE Id_nb='HeroEpicVest'").fetchone())
                for column in values:
                    if column.startswith('Bonus') or column in ('ExtraBonus','ExtraBonusType'):values[column]=0
                values.update(Id_nb=key,Name='Visual Test: Inconnu Plate '+label,Level=1,DPS_AF=2,SPD_ABS=34,Object_Type=36,
                              Item_Type=slot,Model=model,Extension=3,Realm=2,AllowedClasses='0',Weight=1,
                              PackageID='UE_VisualTest_InconnuPlate',Description='Visual test equipment; no stat bonuses.',
                              LastTimeRowUpdated=now,ItemTemplate_ID=str(uuid.uuid4()))
                columns=list(values)
                connection.execute('INSERT INTO ItemTemplate ('+','.join('"'+c+'"' for c in columns)+') VALUES ('+','.join('?' for _ in columns)+')',[values[c] for c in columns])
            existing=connection.execute('SELECT Inventory_ID,ITemplate_Id FROM Inventory WHERE OwnerID=? AND SlotPosition=?',(character['DOLCharacters_ID'],slot)).fetchall()
            retained=False
            for old in existing:
                if old['ITemplate_Id']==key:
                    connection.execute('UPDATE Inventory SET Extension=3 WHERE Inventory_ID=?',(old['Inventory_ID'],));retained=True
                else:
                    free=next((s for s in range(40,80) if s not in occupied),None)
                    assert free is not None,'No free backpack slot; transaction rolled back.'
                    connection.execute('UPDATE Inventory SET SlotPosition=? WHERE Inventory_ID=?',(free,old['Inventory_ID']))
                    occupied.add(free)
            if not retained:
                connection.execute('INSERT INTO Inventory (Inventory_ID,OwnerID,ITemplate_Id,SlotPosition,Count,Extension,Condition,Durability,LastTimeRowUpdated) VALUES (?,?,?,?,?,?,?,?,?)',
                                   (str(uuid.uuid4()),character['DOLCharacters_ID'],key,slot,1,3,50000,50000,now))
            occupied.add(slot)
            report['items'].append({'slot':slot,'model':model,'extension':3,'template':key})
    connection.close()
    (output/'armor-test-set.json').write_text(json.dumps(report,indent=2))
    print(json.dumps(report,indent=2))

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--database',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();equip(args.database,args.output)
