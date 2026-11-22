"""Prepare native-resolution classic terrain layers and exact sequential blend weights.

No color atlas downsampling: GPU materials repeat the original source textures.
Original client/export files are read only. Unknown biomes remain original in enhancement.
"""
import csv,json,math,argparse
from pathlib import Path
import numpy as np
from PIL import Image
from prepare_shared_foliage_masks import category

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'artifacts/terrain-quality'

def prepare(migration,output):
    output.mkdir(parents=True,exist_ok=True)
    textures={p.stem.lower():p for folder in [migration/'client/frontiers/zones/TerrainTex',migration/'client/zones/TerrainTex'] for p in folder.rglob('*')
              if p.suffix.lower() in ('.dds','.png','.bmp','.tga')}
    zones=json.loads((migration/'zones.json').read_text())['zones'];report=[];exported={}
    for key,z in zones.items():
        directory=Path(z.get('directory',''));csv_path=directory/'textures.csv'
        if z.get('type')!=0 or not csv_path.exists():continue
        patches={};configs=[];indices={}
        try:
            for row in csv.reader(csv_path.open(encoding='cp1252')):
                if len(row)<11 or not row[0].strip().isdigit():continue
                x,y=int(row[0]),int(row[1]);patches.setdefault((x,y),[]).append(row)
                if not int(row[8]):continue
                config=(row[2].lower(),*(float(v) for v in row[3:8]),float(row[9]),bool(int(row[10])))
                if config not in indices:indices[config]=len(configs);configs.append(config)
            if set(patches)!={(x,y) for x in range(8) for y in range(8)}:raise ValueError('Incomplete 8x8 patch grid')
            weights=np.zeros((1024,1024,len(configs)),np.float32)
            for (x,y),rows in patches.items():
                patch=np.zeros((128,128,len(configs)),np.float32);first=True
                for i,row in enumerate(rows):
                    if not int(row[8]):continue
                    config=(row[2].lower(),*(float(v) for v in row[3:8]),float(row[9]),bool(int(row[10])))
                    index=indices[config]
                    if first:patch[:,:,index]=1.;first=False
                    else:
                        with Image.open(directory/f'patch{x:02d}{y:02d}-{i//3:02d}.dds') as im:
                            amount=np.asarray(im.convert('RGB').resize((128,128),Image.Resampling.BILINEAR),np.float32)[:,:,i%3]/255
                        patch*=1-amount[:,:,None];patch[:,:,index]+=amount
                if first:raise ValueError('No visible layers')
                weights[y*128:(y+1)*128,x*128:(x+1)*128]=patch
            folder=output/f'zone{int(key):03d}';folder.mkdir(parents=True,exist_ok=True)
            layers=[];semantic=np.zeros((1024,1024,4),np.float32)
            for i,config in enumerate(configs):
                name,rotate,ut,vt,us,vs,tiles,tiled=config
                source=textures.get(name)
                if not source:source=next((p for p in directory.iterdir() if p.stem.lower()==name and p.suffix.lower() in ('.dds','.png','.bmp','.tga')),None)
                if source is None:raise FileNotFoundError(name)
                filename=output/'sources'/f'{name}.png';filename.parent.mkdir(parents=True,exist_ok=True)
                if name not in exported:
                    with Image.open(source) as im:
                        im.convert('RGB').save(filename);exported[name]=dict(file=str(filename),size=list(im.size),source=str(source))
                layers.append(dict(name=name,rotation=rotate,offset=[ut,vt],scale=[us,vs],repeat=math.sqrt(tiles) if tiled else 1,tiled=tiled,source=exported[name],channel=i%4,mask=i//4))
                c=category(name) if tiled else None
                if c is not None:semantic[:,:,c]+=weights[:,:,i]
            mask_files=[]
            for i in range(0,len(configs),4):
                packed=np.zeros((1024,1024,4),np.float32);packed[:,:,:min(4,len(configs)-i)]=weights[:,:,i:i+4]
                path=folder/f'weights{i//4}.png';Image.fromarray(np.rint(packed*255).astype('uint8')).save(path);mask_files.append(str(path))
            # Overview color/shading is not a land-cover layer. Remove its weight so modern detail is not diluted.
            tiled_total=sum((weights[:,:,i] for i,a in enumerate(layers) if a['tiled']),np.zeros((1024,1024),np.float32))
            semantic/=np.maximum(tiled_total[:,:,None],.001)
            path=folder/'enhanced-weights.png';Image.fromarray(np.rint(np.clip(semantic,0,1)*255).astype('uint8')).save(path)
            report.append(dict(id=int(key),name=z['name'],layers=layers,masks=mask_files,enhancedWeights=str(path),weightError=float(np.max(np.abs(weights.sum(axis=2)-1)))))
            print(f'Prepared zone {key}: {len(layers)} native layers',flush=True)
        except (ValueError,FileNotFoundError,OSError) as e:report.append(dict(id=int(key),error=str(e)))
    (output/'manifest.json').write_text(json.dumps(dict(zones=report,sources=exported),indent=2))
    print('Prepared',sum('error' not in r for r in report),'zones; failures',[(r['id'],r['error']) for r in report if 'error' in r])

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--migration',type=Path,default=Path('D:/DAoCMigration'));parser.add_argument('--output',type=Path,default=OUT)
    args=parser.parse_args();prepare(args.migration,args.output)
