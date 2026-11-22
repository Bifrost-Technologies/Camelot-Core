"""Prepare reusable Catacombs armor geometry, item textures and rigid weapons from client tables."""
import argparse,csv,hashlib,json,re,subprocess,struct,zlib
from pathlib import Path
from PIL import Image
from prepare_character import rows

def number(row,i,default=0):
    try:return int(row[i].strip()) if row[i].strip() else default
    except (IndexError,ValueError):return default

def prepare(root,client,converter,characters,output):
    output.mkdir(parents=True,exist_ok=True)
    files={}
    for base in (client,root):
        for folder in ('items','figures'):
            for p in (base/folder).rglob('*'):
                if p.is_file() and p.stat().st_size>1:files[p.name.lower()]=p
    for base in (client,root):
        for folder in ('zones/Nifs','zones/Dnifs','effects'):
            for p in (base/folder).rglob('*'):
                if p.is_file() and p.stat().st_size>1:files.setdefault(p.name.lower(),p)
    # Match TinyMPK.cs: original item atlases may remain inside pskin archives.
    extracted=output/'client_assets';extracted.mkdir(exist_ok=True)
    for archive in (client/'items'/'pskins').glob('*.mpk'):
        blob=archive.read_bytes()
        if blob[:4]!=b'MPAK':continue
        header=bytes(v^i for i,v in enumerate(blob[5:21]))
        crc,directory_size,name_size,count=struct.unpack('<4I',header)
        start=21+name_size;compressed=blob[start:start+directory_size]
        if zlib.crc32(compressed)!=crc:raise ValueError('Archive directory CRC mismatch: '+str(archive))
        directory=zlib.decompress(compressed);payload=blob[start+directory_size:]
        for i in range(count):
            row=directory[i*284:(i+1)*284];name=row[:256].split(b'\0',1)[0].decode('cp1252').lower()
            name=Path(name.replace('\\','/')).name
            if name in files or Path(name).suffix not in ('.dds','.tga','.bmp','.png'):continue
            size,offset,compressed_size,file_crc=struct.unpack('<4I',row[268:284])
            data=payload[offset:offset+compressed_size]
            if zlib.crc32(data)!=file_crc:raise ValueError('Archive file CRC mismatch: '+name)
            content=zlib.decompress(data)
            if len(content)!=size:raise ValueError('Archive file size mismatch: '+name)
            dest=extracted/name;dest.write_bytes(content);files[name]=dest
    print('Resolved original item texture archives',flush=True)
    pskins={int(r[0]):r for r in rows(root/'pskins.csv')}
    objects=rows(root/'objects.csv');items={int(r[0]):r for r in rows(root/'items.csv')}
    monsters={int(r[0]):r for r in rows(root/'monsters.csv')}
    nif_table={int(r[0]):r for r in rows(root/'monnifs.csv')}
    mapping={(int(r[0]),int(r[1])):[number(r,i) for i in range(3,len(r))] for r in rows(root/'fig3map.csv')}
    parts={int(r[0]):r[2] for r in rows(root/'fig3parts.csv')}
    texture_cache={};rigid_cache={};geometry=[];figures=[];entries=[];failures=[];static_models=[]
    def texture(source):
        if source not in texture_cache:
            name='T_equip_'+hashlib.sha1(str(source).lower().encode()).hexdigest()[:16]+'.png'
            with Image.open(source) as im:im.convert('RGBA').save(output/name)
            texture_cache[source]=name
        return texture_cache[source]
    def skin(skin_id):
        row=pskins.get(skin_id)
        if not row:return None
        name=Path(row[2].replace('\\','/')).name.lower();source=files.get(name)
        if not source:source=next((files.get(Path(name).stem+ext) for ext in ('.dds','.tga','.bmp','.png') if files.get(Path(name).stem+ext)),None)
        return texture(source) if source else None
    def rigid(row,figure=0,figure_name=''):
        nif_id=number(row,2);nif=items.get(nif_id)
        if not nif or nif_id<=1:return None
        nif_name=nif[2].lower()+'.nif'
        # Catacombs helmets provide figure-specific meshes beside the generic item.
        if figure_name and number(row,13)>0:
            # Override columns are realm-specific race/gender pairs, not a global
            # race list. Match their authored family to the actual figure suffix;
            # additional expansion-race meshes can exist outside those columns.
            family=next((items.get(number(row,col)) for col in range(79,91)
                         if items.get(number(row,col)) and re.search(r'_[a-z]{3}_[mf]$',items[number(row,col)][2],re.I)),None)
            if family:
                candidate=re.sub(r'_[a-z]{3}_[mf]$', '_'+figure_name.lower(),family[2].lower())+'.nif'
                if candidate in files:nif_name=candidate
            stem=Path(nif_name).stem
            candidate=stem+'_'+figure_name.lower()+'.nif'
            if candidate in files:nif_name=candidate
        source=files.get(nif_name)
        if not source:return None
        override=skin(number(row,22)) or (skin(number(row,4)) if number(nif,3) else None)
        key=(nif_name,override)
        if key in rigid_cache:return rigid_cache[key]
        label='equipment_'+hashlib.sha1(repr(key).encode()).hexdigest()[:12]
        dest=output/(label+'.json')
        result=subprocess.run([str(converter),str(source),str(dest)],capture_output=True,text=True)
        if result.returncode:failures.append({'item':int(row[0]),'nif':nif_name,'error':result.stderr.strip()});return None
        data=json.loads(dest.read_text())
        if not data['sections']:return None
        for section in data['sections']:
            name=Path(section['texture'].replace('\\','/')).name.lower()
            src=files.get(name)
            if not src:src=next((files.get(Path(name).stem+ext) for ext in ('.dds','.tga','.bmp','.png') if files.get(Path(name).stem+ext)),None)
            if override:section['texturePng']=override
            elif src:section['texturePng']=texture(src)
            else:failures.append({'item':int(row[0]),'nif':nif_name,'error':'Missing texture '+name});return None
        dest.write_text(json.dumps(data,separators=(',',':')))
        static_models.append({'name':label+'.nif','file':dest.name})
        path='/Game/DAoC/Nifs/SM_daoc_'+label+'.SM_daoc_'+label
        rigid_cache[key]=path
        return path
    for row in objects:
        path=rigid(row)
        if path:entries.append({'model':int(row[0]),'figure':0,'name':row[1],'mesh':path,'shield':number(row,18)>0,'hideHair':number(items.get(number(row,2),[]),23)==3})
    family_geometry={}
    for character_path in characters:
        base=json.loads(character_path.read_text());model=base['model'];mon=monsters[model]
        fid=base.get('figureId',number(nif_table.get(number(mon,67),[]),13))
        if not fid:continue
        if fid in family_geometry:
            figures.append({'model':model,'figure':fid,'sections':[s['part'] for s in base['sections']],'geometry':family_geometry[fid]})
            continue
        figure_name=base['figure'];female=figure_name.lower().endswith('_f')
        default={}
        for section in base['sections']:
            if section['part'] not in default:default[section['part']]=texture(Path(section['skinSource']))
        needed=set();figure_entries=[]
        for row in objects:
            masks=[0]*9;textures=[None]*9
            # objects.csv geometry numbers are part masks, not indices into fig3map.
            for part,skin_col,mask_col in ((1,67 if female else 66,73),(3,70,77),(4,71,75),(5,68,76),(6,69,74),(7,72,78)):
                sid=number(row,skin_col);mask=number(row,mask_col)
                if sid and not mask:mask=1
                if mask or sid:
                    tex=skin(sid) if sid else default.get(part)
                    if mask>0 and not tex:continue
                    masks[part]=mask;textures[part]=tex
                    for bit,part_id in enumerate(mapping.get((fid,part),[])):
                        if part_id and mask&(1<<bit):needed.add((part,bit,part_id))
            if any(masks):figure_entries.append({'model':int(row[0]),'figure':fid,'name':row[1],'masks':masks,'textures':textures})
            elif number(row,2)>1 and number(row,13)>0:
                path=rigid(row,fid,figure_name)
                if path:figure_entries.append({'model':int(row[0]),'figure':fid,'name':row[1],'mesh':path,'shield':False,'hideHair':number(items.get(number(row,2),[]),23)==3})
        # Both cloak geometries are needed to switch hood state without a reimport.
        for bit,part_id in enumerate(mapping.get((fid,7),[])[:2]):
            if part_id:needed.add((7,bit,part_id))
        figure_geometry=[]
        skeleton=files[figure_name.lower()+'_skeleton.nif']
        for part,bit,part_id in sorted(needed):
            src=files.get(parts.get(part_id,'').lower()+'.nif')
            if not src:failures.append({'figure':fid,'part':part,'bit':bit,'error':'Missing geometry'});continue
            name=f'SK_equipment_f{fid}_p{part}_b{bit}';dest=output/(name+'.json')
            converted=subprocess.run([str(converter),'--skeletal',str(skeleton),str(dest),str(src)],capture_output=True,text=True)
            if converted.returncode:
                failures.append({'figure':fid,'part':part,'bit':bit,'error':converted.stderr.strip()})
                continue
            data=json.loads(dest.read_text());assert data['bones']==base['bones']
            for section in data['sections']:
                section['texturePng']=default.get(part,default[1]);section['part']=part
            data.update(model=model,assetName=name,assetFolder='/Game/DAoC/Equipment/Geometry',skeletonAsset=f'/Game/DAoC/Characters/SK_daoc_{model}_Skeleton.SK_daoc_{model}_Skeleton')
            dest.write_text(json.dumps(data,separators=(',',':')));geometry.append(dest.name)
            figure_geometry.append({'part':part,'bit':bit,'mesh':'/Game/DAoC/Equipment/Geometry/'+name+'.'+name})
        figures.append({'model':model,'figure':fid,'sections':[s['part'] for s in base['sections']],'geometry':figure_geometry})
        family_geometry[fid]=figure_geometry
        entries.extend(figure_entries)
    dyes={int(r[0]):[number(r,i)/255 for i in (11,12,13)] for r in rows(root/'tints.csv') if len(r)>13}
    result={'version':1,'figures':figures,'items':entries,'geometry':geometry,'textures':list(texture_cache.values()),'dyes':dyes,'preparationFailures':failures}
    (output/'catalog.json').write_text(json.dumps(result,indent=2))
    (output/'manifest.json').write_text(json.dumps({'version':1,'models':static_models,'failures':[]},indent=2))
    print(f'Prepared {len(figures)} figures, {len(geometry)} armor pieces, {len(entries)} item mappings, {len(static_models)} rigid meshes, {len(texture_cache)} textures; {len(failures)} unavailable assets',flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--root',type=Path,required=True);p.add_argument('--client',type=Path,required=True);p.add_argument('--converter',type=Path,required=True);p.add_argument('--characters',type=Path,nargs='+',required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();prepare(a.root,a.client,a.converter,a.characters,a.output)
