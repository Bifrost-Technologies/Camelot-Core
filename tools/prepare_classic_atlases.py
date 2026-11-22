"""Prepare color atlases externally before repair_classic_terrain.py in Unreal."""
import argparse,configparser,json
from pathlib import Path
from PIL import Image

def prepare(migration,output):
    output.mkdir(parents=True,exist_ok=True);count=0
    zones=json.loads((migration/'zones.json').read_text())['zones']
    for zone in zones.values():
        if zone['type']!=0:continue
        directory=Path(zone['directory']);ini=configparser.ConfigParser()
        ini.read(directory/'sector.dat')
        columns=ini.getint('sectorsize','sizex',fallback=0);rows=ini.getint('sectorsize','sizey',fallback=0)
        if columns==rows==0:columns=rows=8
        if not(1<=columns<=16 and 1<=rows<=16):continue
        atlas=None
        for y in range(rows):
            for x in range(columns):
                tile=next((directory/f'tex{x:02d}-{y:02d}.{ext}' for ext in ('png','bmp','tga')
                    if (directory/f'tex{x:02d}-{y:02d}.{ext}').exists()),None)
                if tile is None:raise RuntimeError(f'Missing tile {x},{y} in zone {zone["id"]}')
                with Image.open(tile) as source:
                    image=source.convert('RGB')
                    if atlas is None:
                        size=image.size;atlas=Image.new('RGB',(size[0]*columns,size[1]*rows))
                    assert image.size==size,'Inconsistent terrain tile dimensions'
                    atlas.paste(image,(x*size[0],y*size[1]))
        atlas.save(output/f'zone{zone["id"]:03d}.png');count+=1
    print(f'Prepared {count} classic terrain atlases')

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--migration',type=Path,required=True)
    parser.add_argument('--output',type=Path,default=Path(__file__).resolve().parents[1]/'tests/build/terrain-repair')
    args=parser.parse_args();prepare(args.migration,args.output)
