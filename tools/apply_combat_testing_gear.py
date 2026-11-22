"""Apply validated testing templates and an offline Sorcerer conversion transactionally."""
import datetime
import json
from pathlib import Path
import socket
import sqlite3
import uuid

database = Path('C:/Users/proje/source/repos/DOLSharp/Debug/dol.sqlite3.db')
with socket.socket() as probe:
    probe.settimeout(1)
    if probe.connect_ex(('127.0.0.1', 10300)) == 0:
        raise RuntimeError('Stop DOLSharp before editing its database.')
connection = sqlite3.connect(database)
connection.row_factory = sqlite3.Row
character_rows = connection.execute('select DOLCharacters_ID, Class, Race, Level from DOLCharacters where Race=13 and Class in (18,8)').fetchall()
if len(character_rows) != 1 or character_rows[0]['Level'] != 50:
    raise RuntimeError('Expected exactly one level-50 Inconnu Mage/Sorcerer. Database was not changed.')
character = character_rows[0]
backup_dir = database.parent / 'backups'
backup_dir.mkdir(exist_ok=True)
backup = backup_dir / ('combat-gear-before-' + datetime.datetime.now().strftime('%Y%m%d-%H%M%S') + '.sqlite3')
with sqlite3.connect(backup) as target:
    connection.backup(target)
templates = json.loads(Path('D:/CamelotCore/tests/build/combat-review/templates.json').read_text())
armor = [t for t in templates if t['Id_nb'].startswith('alpha_epic_sorcerer_v1_')]
if len(armor) != 8 or {t['Item_Type'] for t in armor} != {12,21,22,23,25,26,27,28}:
    raise RuntimeError('Validated Sorcerer equipment is incomplete.')
identifier = character['DOLCharacters_ID']
owned = list(connection.execute('select Inventory_ID,SlotPosition,ITemplate_Id from Inventory where OwnerID=?', (identifier,)))
occupied = {item['SlotPosition'] for item in owned}
free = [slot for slot in range(40,80) if slot not in occupied]
destinations = {t['Item_Type'] for t in armor}
old = [item for item in owned if item['SlotPosition'] in destinations and not str(item['ITemplate_Id']).startswith('alpha_epic_sorcerer_v1_')]
if len(free) < len(old):
    raise RuntimeError('Not enough backpack space to preserve previous equipment.')
with connection:
    inserted = 0
    for template in templates:
        if connection.execute('select 1 from ItemTemplate where Id_nb=?', (template['Id_nb'],)).fetchone():
            continue
        row = dict(template, ItemTemplate_ID=uuid.uuid4().hex)
        columns = list(row)
        connection.execute('insert into ItemTemplate (' + ','.join('"'+name+'"' for name in columns) + ') values (' + ','.join('?' for _ in columns) + ')', [row[name] for name in columns])
        inserted += 1
    for item, slot in zip(old, free):
        connection.execute('update Inventory set SlotPosition=? where Inventory_ID=?', (slot,item['Inventory_ID']))
    for template in armor:
        if any(item['SlotPosition'] == template['Item_Type'] and item['ITemplate_Id'] == template['Id_nb'] for item in owned):
            continue
        connection.execute('insert into Inventory (Inventory_ID,OwnerID,ITemplate_Id,SlotPosition,Count,Condition,Durability,Extension) values (?,?,?,?,1,50000,50000,?)',
                           (uuid.uuid4().hex,identifier,template['Id_nb'],template['Item_Type'],template['Extension']))
    if character['Class'] == 18:
        # A level-50 base Mage has never received its advanced class's level-6+ growth.
        primary = sum(1 for level in range(6, 51))
        secondary = sum((level - 6) % 2 == 0 for level in range(6, 51))
        tertiary = sum((level - 6) % 3 == 0 for level in range(6, 51))
        connection.execute("update DOLCharacters set Class=8, Intelligence=Intelligence+?, Dexterity=Dexterity+?, Quickness=Quickness+?, SerializedSpecs='', SerializedAbilities='', SerializedRealmAbilities='', DisabledSpells='', DisabledAbilities='', ActiveWeaponSlot=1 where DOLCharacters_ID=?", (primary,secondary,tertiary,identifier))
    else:
        connection.execute('update DOLCharacters set ActiveWeaponSlot=1 where DOLCharacters_ID=?', (identifier,))
    actual = list(connection.execute('select i.SlotPosition,t.Id_nb,t.Extension from Inventory i join ItemTemplate t on t.Id_nb=i.ITemplate_Id where i.OwnerID=? and i.SlotPosition in (12,21,22,23,25,26,27,28)', (identifier,)))
    if len(actual) != 8 or any(not row['Id_nb'].startswith('alpha_epic_sorcerer_v1_') for row in actual):
        raise RuntimeError('Post-update inventory validation failed; rolling back.')
    if connection.execute('pragma integrity_check').fetchone()[0] != 'ok':
        raise RuntimeError('Database integrity validation failed; rolling back.')
print(f'Updated one Inconnu to Sorcerer; equipped 8 items; inserted {inserted} templates; preserved {len(old)} previous items. Database backup: {backup.name}. Integrity check passed.')
