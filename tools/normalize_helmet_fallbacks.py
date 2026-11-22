import json,sys,re
from pathlib import Path
sys.path.insert(0,'D:/CamelotCore/tools')
from prepare_character import rows
p=Path('D:/DAoCMigration');it={int(r[0]):r for r in rows(p/'client/items.csv')};o={int(r[0]):r for r in rows(p/'client/objects.csv')};c=json.loads((p/'equipment/catalog.json').read_text());mm=json.loads((p/'characters.json').read_text())['models'];fig={v['figureId']:v['figure'] for v in mm.values() if v.get('figureId') and v.get('figure')};files={x.name.lower() for x in (p/'client').rglob('*.nif')};generic={e['model']:e for e in c['items'] if e['figure']==0};changes=[]
def num(r,i):
 try:return int(r[i] or 0)
 except:return 0
for e in c['items']:
 if not e['figure'] or not e.get('mesh'):continue
 r=o[e['model']]
 if not num(r,13):continue
 family=next((it[num(r,col)][2] for col in range(79,91) if num(r,col) in it and re.search(r'_[a-z]{3}_[mf]$',it[num(r,col)][2],re.I)),None)
 if family and re.sub(r'_[a-z]{3}_[mf]$','_'+fig[e['figure']],family.lower())+'.nif' not in files and e['mesh']!=generic[e['model']]['mesh']:
  base=it[num(r,2)][2].lower()+'_'+fig[e['figure']]+'.nif'
  if base in files:continue
  e['mesh']=generic[e['model']]['mesh'];changes.append({'model':e['model'],'figure':e['figure'],'mesh':e['mesh']})
(p/'equipment/catalog.json').write_text(json.dumps(c,indent=2))
Path('D:/CamelotCore/tests/build/equipment-review/fallbacks.json').write_text(json.dumps(changes))
print('Removed wrong-realm race overrides:',len(changes))
