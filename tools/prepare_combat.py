"""Prepare shared combat/casting action indexes against each model's own skeleton."""
import argparse, csv, json, re, time, copy, subprocess, hashlib
import numpy as np
from prepare_animations import matrix_quat
from pathlib import Path
from prepare_animations import prepare
from prepare_character import rows

CLIP_CACHE={}
def reuse_clip(root,info,clip):
    candidates=list((root/'combat').glob(f'*/clip_{clip}.json'))
    if not candidates:return None
    report=json.loads((root/'combat-preparation.json').read_text())['models']
    source=None
    for candidate in candidates:
        actions=report.get(candidate.parent.name,{}).get('actions',{})
        action=next((a for a,k in actions.items() if k==f'K_{clip}' and (candidate.parent/f'{a}_keys.json').exists()),None)
        if action:
            source=candidate;break
    if source is None:return None
    reference=json.loads((root/'characters'/source.parent.name/'character.json').read_text())
    if reference.get('unitScale',2.54)!=info.get('unitScale',2.54):return None
    key=str(source)
    if key not in CLIP_CACHE:
        data=json.loads(source.read_text())
        raw=json.loads((source.parent/f'{action}_keys.json').read_text())['tracks']
        identifiers={m[1]:m[2] for line in (root/'client'/'animnode.log').read_text().splitlines() if (m:=re.match(r'AnimNode #(\d+): \[(.*)\]',line))}
        raw={identifiers.get(t['bone'],t['bone']):t for t in raw};CLIP_CACHE[key]=(data,raw)
    data,raw=CLIP_CACHE[key];refs={b['name']:b for b in info['bones']};available={t['bone'] for t in data['tracks']}
    if any(name in refs and name not in available for name in raw):return None
    output=dict(data);output['tracks']=[];scale=info.get('unitScale',2.54)
    for track in data['tracks']:
        bone=track['bone']
        if bone not in refs:continue
        t=raw[bone];ref=refs[bone];new={'bone':bone,'keys':[]}
        position=np.array(t.get('translation',ref['translation']))*np.array([scale,-scale,scale]) if not t['translations'] else None
        rotation=matrix_quat(t.get('rotation',ref['rotation']))*np.array([-1,1,-1,1]) if not t['rotations'] and not t['euler'] else None
        size=t.get('scale',ref['scale']) if not t['scales'] else None
        for frame in track['keys']:
            values=frame.copy()
            if position is not None:values[:3]=[float(v) for v in position]
            if rotation is not None:values[3:7]=[float(v) for v in rotation]
            if size is not None:values[7:]=[size]*3
            new['keys'].append(values)
        output['tracks'].append(new)
    return output if len(output['tracks'])>=2 else None

def prepare_model(root, converter, model):
    output=root/'combat'/str(model);output.mkdir(parents=True,exist_ok=True)
    character=root/'characters'/str(model)/'character.json'
    info=json.loads(character.read_text());tables=root/'client'
    sets={int(r[0]):r for r in rows(tables/'anims.csv')};combat={int(r[0]):r for r in rows(tables/'canims.csv')}
    selected={};aliases={};failures=[]
    for prefix,record,indexes in [('G',sets.get(info['animationSet'],[]),[9,*range(16,54)]),('C',combat.get(info['animationSet'],[]),range(136))]:
        for index in indexes:
            value=record[2+index] if 2+index<len(record) else ''
            if value.strip() and int(value)>0:
                key=f'{prefix}_{index}';clip=int(value);aliases[key]=clip;selected.setdefault(clip,key)
    result=[];available={}
    for clip,action in selected.items():
        cache=output/f'clip_{clip}.json'
        try:
            if cache.exists():data=json.loads(cache.read_text())
            else:
                data=reuse_clip(root,info,clip)
                if data is None:prepare(character,tables,tables,converter,output,[action],allow_tcb=True)
                else:(output/'animations.json').write_text(json.dumps({'clips':[data]},separators=(',',':')))
                data=json.loads((output/'animations.json').read_text())['clips'][0];data['action']=f'K_{clip}'
                cache.write_text(json.dumps(data,separators=(',',':')))
            result.append(data);available[clip]=data['action']
        except (ValueError,KeyError,OSError,RuntimeError,subprocess.CalledProcessError) as error:failures.append({'clip':clip,'action':action,'error':str(error)})
    manifest={'model':model,'clips':result}
    (output/'animations.json').write_text(json.dumps(manifest,separators=(',',':')))
    return {'model':model,'figure':info.get('figureId',0),'manifest':str(output/'animations.json'),'actions':{k:available[v] for k,v in aliases.items() if v in available},'failures':failures}

def main():
    a=argparse.ArgumentParser(description=__doc__);a.add_argument('--root',type=Path,required=True);a.add_argument('--converter',type=Path,required=True);a.add_argument('--models',type=int,nargs='*');a.add_argument('--all-models',action='store_true');args=a.parse_args()
    jobs=json.loads((args.root/'characters.json').read_text())['models'];models=args.models
    if args.all_models:models=sorted(int(k) for k,v in jobs.items() if v['status']=='prepared' and v.get('animationSet',0)>0)
    if not models:
        families={}
        for key,entry in jobs.items():
            figure=entry.get('figureId',0)
            if entry['status']=='prepared' and 1<=figure<=39:families.setdefault(figure,int(key))
        models=sorted(set([*families.values(),14,479,47]))
    report_file=args.root/'combat-preparation.json';report=json.loads(report_file.read_text()) if report_file.exists() else {'models':{}}
    for model in models:
        if str(model) in report['models'] and not report['models'][str(model)].get('failures') and Path(report['models'][str(model)]['manifest']).exists():continue
        report['models'][str(model)]=prepare_model(args.root,args.converter,model);report_file.write_text(json.dumps(report,indent=2));print('Prepared combat',model,len(report['models'][str(model)]['actions']),'actions',flush=True)
    print('Combat models prepared:',len(report['models']),flush=True)
    # Share clips only when the complete bind pose and animation set match.
    donors={};aliases={}
    def signature(info):
        return (info['animationSet'],hashlib.sha256(json.dumps(info['bones'],sort_keys=True).encode()).hexdigest(),info.get('unitScale',2.54))
    for model,entry in report['models'].items():
        if entry['actions']:
            info=json.loads((args.root/'characters'/model/'character.json').read_text())
            donors.setdefault(signature(info),int(model))
    for model,entry in jobs.items():
        if entry['status']=='prepared' and model not in report['models']:
            info=json.loads((args.root/'characters'/model/'character.json').read_text())
            donor=donors.get(signature(info))
            if donor is not None:aliases[model]=donor
    (args.root/'combat-aliases.json').write_text(json.dumps(aliases,indent=2))
    print('Additional models with identical rigs:',len(aliases),flush=True)
if __name__=='__main__':main()
