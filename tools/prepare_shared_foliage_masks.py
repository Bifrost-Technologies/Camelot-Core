"""Prepare conservative outdoor vegetation masks. Preserve special terrain biomes."""
import csv
import json
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'tests/build/shared-foliage/masks'

def category(name):
    name=name.lower()
    if any(v in name for v in ('grass', 'clover', 'greenunder', 'greenbrush', 'leafy', 'evergreen', 'moss')):return 0
    if 'sand' in name:return 3
    if any(v in name for v in ('rock', 'stone', 'cliff', 'pebble', 'cobble', 'slate')):return 2
    if any(v in name for v in ('dirt', 'drt', 'mud', 'soil', 'scrub', 'treeroot')):return 1
    return None

def prepare():
    report=[]
    for key,z in json.loads(Path(r'D:\DAoCMigration\zones.json').read_text())['zones'].items():
        if z.get('type')!=0 or 'directory' not in z:continue
        zone=Path(z['directory']); patches={}; unknown=set()
        if not (zone/'textures.csv').exists():continue
        for row in csv.reader((zone/'textures.csv').open(encoding='cp1252')):
            if len(row)>=11 and row[0].strip().isdigit():patches.setdefault((int(row[0]),int(row[1])),[]).append(row)
        if set(patches)!={(x,y) for x in range(8) for y in range(8)}:continue
        atlas=np.zeros((1024,1024,4),np.float32)
        try:
            for (x,y),rows in patches.items():
                weights=None
                for i,row in enumerate(rows):
                    if not int(row[8]) or not int(row[10]):continue
                    channel=category(row[2])
                    if channel is None:unknown.add(row[2]);channel=1
                    layer=np.zeros((128,128,4),np.float32);layer[:,:,channel]=1
                    if weights is None:weights=layer
                    else:
                        with Image.open(zone/f'patch{x:02d}{y:02d}-{i//3:02d}.dds') as im:
                            amount=np.asarray(im.convert('RGB'),np.float32)[:,:,i%3:i%3+1]/255
                        weights=weights*(1-amount)+layer*amount
                if weights is None:raise ValueError('No tiled layers')
                atlas[y*128:(y+1)*128,x*128:(x+1)*128]=weights
            folder=OUT/key;folder.mkdir(parents=True,exist_ok=True)
            weights=Image.fromarray(np.rint(atlas*255).astype('uint8'),'RGBA')
            weights.save(folder/'weights.png')
            grass=weights.getchannel('R').resize((256,256),Image.Resampling.BOX).filter(ImageFilter.MinFilter(3))
            grass.save(folder/'grass.png')
            (folder/'grass.bin').write_bytes(grass.tobytes())
            report.append(dict(id=int(key),name=z['name'],coverage=float((np.asarray(grass)>=184).mean()),
                               enhancedTerrain=not unknown,unmapped=sorted(unknown)))
        except (ValueError,FileNotFoundError) as error:
            report.append(dict(id=int(key),error=str(error)))
    (OUT.parent/'masks.json').write_text(json.dumps(report,indent=2))
    print(f'Prepared {sum("error" not in r for r in report)} outdoor masks; {sum(r.get("enhancedTerrain",False) for r in report)} safe terrain upgrades.')

if __name__=='__main__':prepare()
