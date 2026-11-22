"""Rebase existing troll eyelid clips, then reimport only affected animations."""
import json
from pathlib import Path
import numpy as np
from prepare_animations import matrix_quat,quat_mul
root=Path('D:/DAoCMigration')
changed=[]
for path in (root/'characters').glob('*/character.json'):
    body=json.loads(path.read_text())
    if body.get('figureId') not in (31,32):continue
    animation=root/'animations'/str(body['model'])/'animations.json'
    if not animation.exists():continue
    data=json.loads(animation.read_text())
    ref=next(b for b in body['bones'] if b['name']=='Bip01 EyeLids')
    bind=np.array(ref['translation'])*np.array([2.54,-2.54,2.54])
    rotation=matrix_quat(ref['rotation'])*np.array([-1,1,-1,1])
    for clip in data['clips']:
        if clip.get('trollEyelidBindingCorrected'):continue
        for track in clip['tracks']:
            if track['bone']!='Bip01 EyeLids':continue
            first=np.array(track['keys'][0]);anchor=first[:3];inverse=first[3:7]*np.array([-1,-1,-1,1])
            for sample in track['keys']:
                sample[:3]=[float(v) for v in np.array(sample[:3])-anchor+bind]
                sample[3:7]=[float(v) for v in quat_mul(rotation,quat_mul(inverse,np.array(sample[3:7]))) ]
        clip['trollEyelidBindingCorrected']=True
    animation.write_text(json.dumps(data,separators=(',',':')))
    changed.append(str(animation))
(root/'troll-animation-repair.json').write_text(json.dumps(changed,indent=2))
print('Troll animation manifests ready:',len(changed))
