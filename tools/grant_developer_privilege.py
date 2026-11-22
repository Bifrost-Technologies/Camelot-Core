"""Grant an existing character's account privilege after stopping DOL. Never creates an account."""
import argparse,datetime,socket,sqlite3
from pathlib import Path
p=argparse.ArgumentParser()
p.add_argument('--database',type=Path,default=Path(r'C:\Users\proje\source\repos\DOLSharp\Debug\dol.sqlite3.db'))
p.add_argument('--character',default='Testaavb')
p.add_argument('--port',type=int,default=10300)
a=p.parse_args()
with socket.socket() as check:
    check.settimeout(.5)
    if check.connect_ex(('127.0.0.1',a.port))==0:raise SystemExit('Stop DOL before changing cached account permissions.')
if not a.database.is_file():raise SystemExit('Server database does not exist.')
with sqlite3.connect(a.database) as db:
    row=db.execute('SELECT AccountName FROM DOLCharacters WHERE Name=?',(a.character,)).fetchone()
    if not row:raise SystemExit('Character not found; no changes made.')
    account=row[0]
    previous=db.execute('SELECT PrivLevel FROM Account WHERE Name=?',(account,)).fetchall()
    if len(previous)!=1:raise SystemExit('Unique owning account not found; no changes made.')
    if previous[0][0]==3:
        print('The selected character already belongs to a privilege level 3 account.')
    else:
        backup=a.database.with_name('dol.before_developer_privilege.'+datetime.datetime.now().strftime('%Y%m%d_%H%M%S')+'.sqlite3.db')
        with sqlite3.connect(backup) as destination:db.backup(destination)
        db.execute('BEGIN IMMEDIATE')
        db.execute('UPDATE Account SET PrivLevel=3 WHERE Name=?',(account,))
        db.commit()
        print('Granted privilege level 3 to the selected character\'s owning account. All characters on that account share it.')
        print('Database backup saved beside the server database. Restart DOL and reconnect.')
