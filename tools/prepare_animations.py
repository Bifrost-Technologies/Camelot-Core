"""Sample original KFA local tracks for a prepared player or creature model."""
import argparse
import csv
import json
import math
from pathlib import Path
import re
import subprocess
import numpy as np
from prepare_character import rows


def quat_mul(a,b):
    x,y,z,w=a; X,Y,Z,W=b
    return np.array([w*X+x*W+y*Z-z*Y,w*Y-x*Z+y*W+z*X,w*Z+x*Y-y*X+z*W,w*W-x*X-y*Y-z*Z])


def matrix_quat(row_matrix):
    m=np.array(row_matrix).reshape(3,3).T
    # Stable conversion including 180-degree bind rotations.
    candidates=np.array([1+m[0,0]-m[1,1]-m[2,2],1-m[0,0]+m[1,1]-m[2,2],
                         1-m[0,0]-m[1,1]+m[2,2],1+np.trace(m)])
    i=int(np.argmax(candidates)); q=np.zeros(4);q[i]=math.sqrt(max(0,candidates[i]))/2
    d=4*q[i]
    if i==3:q[:3]=[(m[2,1]-m[1,2])/d,(m[0,2]-m[2,0])/d,(m[1,0]-m[0,1])/d]
    else:
        j,k=(i+1)%3,(i+2)%3;q[j]=(m[j,i]+m[i,j])/d;q[k]=(m[k,i]+m[i,k])/d;q[3]=(m[k,j]-m[j,k])/d
    return q/np.linalg.norm(q)


def segment(keys,t):
    i=max(0,min(len(keys)-2,int(np.searchsorted([k[0] for k in keys],t,side='right'))-1))
    a,b=keys[i:i+2];return a,b,max(0,min(1,(t-a[0])/(b[0]-a[0])))


def sample_values(keys,kind,t,default,dimension):
    if not keys:return np.array(default,ndmin=1,dtype=float)
    if len(keys)==1:return np.array(keys[0][1:1+dimension])
    a,b,u=segment(keys,t);v=np.array(a[1:1+dimension]);w=np.array(b[1:1+dimension])
    if kind==1:return v+(w-v)*u
    if kind==5:return v
    if kind==2:
        # NIF's Backward field is the outgoing tangent; Forward is incoming.
        outgoing=np.array(a[1+2*dimension:1+3*dimension]);incoming=np.array(b[1+dimension:1+2*dimension])
        return (2*u**3-3*u*u+1)*v+(u**3-2*u*u+u)*outgoing+(-2*u**3+3*u*u)*w+(u**3-u*u)*incoming
    if np.max(np.abs(np.array([k[1:1+dimension] for k in keys])-v))<1e-6:return v
    raise ValueError(f'Unsupported varying scalar/vector key type {kind}')


def sample_rotation(track,t,default,allow_tcb=False):
    if track['euler']:
        angles=[sample_values(g['keys'],g['type'],t,[0],1)[0] for g in track['euler']]
        q=np.array([0.,0.,0.,1.])
        for i,angle in enumerate(angles):
            # Apply local X, then Y, then Z: column-vector composition Rz Ry Rx.
            a=np.zeros(4);a[i]=math.sin(angle/2);a[3]=math.cos(angle/2);q=quat_mul(a,q)
        return q
    keys=track['rotations']
    if not keys:return matrix_quat(track.get('rotation',default))
    def quat(k):
        q=np.array([k[2],k[3],k[4],k[1]]);return q/np.linalg.norm(q)
    if len(keys)==1:return quat(keys[0])
    a,b,u=segment(keys,t);q,r=quat(a),quat(b);dot=float(np.dot(q,r))
    if dot<0:r=-r;dot=-dot
    kind=track['rotationType']
    if kind not in ((1,3,5) if allow_tcb else (1,5)) and any(abs(np.dot(quat(k),q))<1-1e-6 for k in keys):
        raise ValueError(f'Unsupported varying quaternion key type {kind}')
    if kind==5:return q
    if dot>0.9995:
        result=q+(r-q)*u;return result/np.linalg.norm(result)
    angle=math.acos(max(-1,min(1,dot)))
    return (math.sin((1-u)*angle)*q+math.sin(u*angle)*r)/math.sin(angle)


def prepare(character_path, tables, client, converter, output, actions, fps=30, allow_tcb=False):
    character=json.loads(character_path.read_text());output.mkdir(parents=True,exist_ok=True)
    bone_names={b['name'] for b in character['bones']}
    identifiers={m[1]:m[2] for line in (client/'animnode.log').read_text().splitlines()
                 if (m:=re.match(r'AnimNode #(\d+): \[(.*)\]',line))}
    sets={int(r[0]):r for r in rows(tables/'anims.csv')}
    clips={int(r[0]):r for r in rows(tables/'animnifs.csv')}
    with (tables/'anims.csv').open(encoding='cp1252') as stream:headers=list(csv.reader(stream))[1]
    files={p.name.lower():p for p in (client/'anims').rglob('*.kfa') if p.stat().st_size>1}
    combat_sets={int(r[0]):r for r in rows(tables/'canims.csv')}
    animation_set=sets[character['animationSet']];result={'model':character['model'],'clips':[]}
    scale=character.get('unitScale',2.54)
    for action in actions:
        if action.startswith(('G_', 'C_')):
            source_row=animation_set if action.startswith('G_') else combat_sets[character['animationSet']]
            column=2+int(action[2:])
            clip_id=int(source_row[column] or 0) if column<len(source_row) else 0
        else:
            clip_id=int(animation_set[headers.index(action)] or 0)
        if not clip_id:raise ValueError(f'{action} is not available for this animation set')
        row=clips[clip_id];source=files[row[2].lower()];raw_path=output/(action+'_keys.json')
        subprocess.run([str(converter),'--animation',str(source),str(raw_path)],check=True)
        raw=json.loads(raw_path.read_text())['tracks']
        start=min(t['start'] for t in raw);stop=max(t['stop'] for t in raw)
        if not (0<stop-start<300):raise ValueError('Invalid animation duration')
        frames=max(1,round((stop-start)*fps));duration=frames/fps
        clip={'action':action,'id':clip_id,'source':str(source),'fps':fps,'frames':frames,
              'loop':row[6].lower()=='loop','tracks':[],
              'quaternionApproximation':allow_tcb and any(t['rotationType']==3 and len(t['rotations'])>1 for t in raw)}
        used=set()
        for track in raw:
            name=identifiers.get(track['bone'],track['bone'])
            if name not in bone_names:continue
            if name in used:raise ValueError(f'Duplicate animation bone {name}')
            used.add(name);ref=next(b for b in character['bones'] if b['name']==name)
            samples=[]
            for frame in range(frames+1):
                t=(start+frame/frames*(stop-start))*track['frequency']+track['phase']
                p=sample_values(track['translations'],track['translationType'],t,track.get('translation',ref['translation']),3)
                q=sample_rotation(track,t,ref['rotation'],allow_tcb);s=sample_values(track['scales'],track['scaleType'],t,[track.get('scale',ref['scale'])],1)[0]
                p=p*np.array([scale,-scale,scale]);q=q*np.array([-1,1,-1,1])
                samples.append([float(v) for v in [*p,*q,s,s,s]])
            if not np.isfinite(samples).all():raise ValueError('Non-finite animation samples')
            if character.get('figureId') in (31,32) and name=='Bip01 EyeLids':
                # Shared Catacombs clips carry another head's absolute eyelid
                # placement. Retain the troll socket and animate its deltas.
                anchor=np.array(samples[0][:3])
                bind=np.array(ref['translation'])*np.array([scale,-scale,scale])
                first=np.array(samples[0][3:7]);inverse=first*np.array([-1,-1,-1,1])
                rotation=matrix_quat(ref['rotation'])*np.array([-1,1,-1,1])
                for sample in samples:
                    sample[:3]=[float(v) for v in np.array(sample[:3])-anchor+bind]
                    sample[3:7]=[float(v) for v in quat_mul(rotation,quat_mul(inverse,np.array(sample[3:7]))) ]
            clip['tracks'].append({'bone':name,'keys':samples})
            if character.get('figureId') in (31,32):clip['trollEyelidBindingCorrected']=True
        if len(used)<2:raise ValueError('Animation does not match the model skeleton')
        result['clips'].append(clip)
        print(f'{action}: {clip_id}, {duration:.3f}s, {len(used)} matched bone tracks')
    (output/'animations.json').write_text(json.dumps(result,separators=(',',':')))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('character','tables','client','converter','output'):parser.add_argument('--'+name,type=Path,required=True)
    parser.add_argument('--actions',nargs='+',default=['Idle','Walk','Run'])
    parser.add_argument('--fps',type=int,default=30,choices=range(1,121))
    a=parser.parse_args();prepare(a.character,a.tables,a.client,a.converter,a.output,a.actions,a.fps)
