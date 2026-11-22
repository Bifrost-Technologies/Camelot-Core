"""Resumable, offline DAoC migration. Original client files are never modified.

Each stage records its own status; prepared does not mean imported or play-tested.
Use --stage inventory first, then extract, characters, zones and equipment.
"""
import argparse
import configparser
import hashlib
import json
import shutil
import struct
import subprocess
import time
import zlib
from collections import Counter
from pathlib import Path, PurePosixPath
from prepare_character import prepare, rows

VERSION = 2
EXTENSIONS = {'.nif', '.kfa', '.kf', '.dds', '.tga', '.bmp', '.png', '.pcx',
              '.csv', '.dat', '.ini', '.log'}


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + '.tmp')
    temporary.write_text(json.dumps(value, indent=2), encoding='utf-8')
    temporary.replace(path)


def read(path, default=None):
    return json.loads(path.read_text(encoding='utf-8-sig')) if path.exists() else default


def signature(path):
    stat = path.stat()
    return [stat.st_size, stat.st_mtime_ns]


def reserve(output, byte_count=0):
    if shutil.disk_usage(output).free < byte_count + 8 * 1024**3:
        raise RuntimeError('Migration stopped to preserve 8 GiB of free disk space')


def archive_entries(path):
    """Read TinyMPK's directory without inflating every asset into memory."""
    with path.open('rb') as stream:
        header = stream.read(21)
        if len(header) != 21 or header[:4] != b'MPAK':
            raise ValueError('Unsupported archive signature')
        crc, size, name_size, count = struct.unpack('<4I', bytes(v ^ i for i, v in enumerate(header[5:])))
        if count > 100000 or size > 128 * 1024**2 or name_size > 1024**2:
            raise ValueError('Invalid archive directory bounds')
        stream.seek(21 + name_size)
        compressed = stream.read(size)
        if len(compressed) != size or zlib.crc32(compressed) != crc:
            raise ValueError('Archive directory CRC mismatch')
        raw = zlib.decompress(compressed)
        if len(raw) != count * 284:
            raise ValueError('Archive directory size mismatch')
        base = 21 + name_size + size
        file_size = path.stat().st_size
        result = []
        for i in range(count):
            entry = raw[i * 284:(i + 1) * 284]
            name = entry[:256].split(b'\0', 1)[0].decode('cp1252').replace('\\', '/')
            safe = PurePosixPath(name)
            if not name or safe.is_absolute() or '..' in safe.parts or ':' in name:
                raise ValueError('Unsafe archive entry: ' + name)
            unpacked, offset, packed, checksum = struct.unpack('<4I', entry[268:284])
            if base + offset + packed > file_size or unpacked > 512 * 1024**2:
                raise ValueError('Archive entry outside bounds: ' + name)
            result.append(dict(name=name, size=unpacked, offset=base + offset,
                               packed=packed, crc=checksum))
        return result


def inventory(args):
    previous = read(args.output / 'inventory.json', {'archives': []})
    known = {a['path']: a for a in previous['archives']}
    archives = []
    for path in sorted(p for p in args.client.rglob('*') if p.is_file() and p.suffix.lower() in ('.mpk','.npk')):
        relative = path.relative_to(args.client).as_posix()
        old = known.get(relative)
        if old and old.get('signature') == signature(path) and old.get('status') == 'indexed':
            archives.append(old)
            continue
        entry = dict(path=relative, signature=signature(path))
        try:
            entry.update(status='indexed', entries=archive_entries(path))
        except (ValueError, OSError, zlib.error) as error:
            entry.update(status='failed', error=str(error))
        archives.append(entry)
    loose = [dict(path=p.relative_to(args.client).as_posix(), signature=signature(p))
             for p in sorted(args.client.rglob('*')) if p.is_file() and p.suffix.lower() in EXTENSIONS]
    result = dict(version=VERSION, client=str(args.client), archives=archives, loose=loose)
    save(args.output / 'inventory.json', result)
    print('Archive inventory:', dict(Counter(a['status'] for a in archives)),
          'loose assets:', len(loose), flush=True)
    return result


def extract(args):
    data = inventory(args)
    root = args.output / 'client'
    state_path = args.output / 'extraction.json'
    state = read(state_path, {'archives': {}, 'loose': {}, 'collisions': []})
    owners = {}
    for archive in data['archives']:
        if archive['status'] != 'indexed':
            continue
        name = archive['path']
        old = state['archives'].get(name, {})
        wanted = [e for e in archive['entries'] if Path(e['name']).suffix.lower() in EXTENSIONS]
        targets = [(e, root / Path(name).parent / e['name']) for e in wanted]
        # Loose, real assets win over archive copies. Placeholder files do not.
        for e, target in targets:
            key = str(target).lower()
            if key in owners and owners[key] != name:
                state['collisions'].append(dict(path=str(target.relative_to(root)),
                                                archives=[owners[key], name]))
            owners[key] = name
        if old.get('signature') == archive['signature'] and old.get('status') == 'extracted' and all(
                p.exists() and p.stat().st_size == e['size'] for e, p in targets):
            continue
        try:
            reserve(args.output, sum(e['size'] for e in wanted))
            with (args.client / name).open('rb') as stream:
                for entry, target in targets:
                    stream.seek(entry['offset'])
                    compressed = stream.read(entry['packed'])
                    if zlib.crc32(compressed) != entry['crc']:
                        raise ValueError('Asset CRC mismatch: ' + entry['name'])
                    content = zlib.decompress(compressed)
                    if len(content) != entry['size']:
                        raise ValueError('Asset size mismatch: ' + entry['name'])
                    if target.exists() and target.read_bytes() == content:
                        continue
                    target.parent.mkdir(parents=True, exist_ok=True)
                    temporary = target.with_suffix(target.suffix + '.tmp')
                    temporary.write_bytes(content)
                    temporary.replace(target)
            state['archives'][name] = dict(status='extracted', signature=archive['signature'],
                                           assets=len(wanted))
        except (ValueError, OSError, RuntimeError, zlib.error) as error:
            state['archives'][name] = dict(status='failed', error=str(error))
            if isinstance(error, RuntimeError):
                save(state_path, state)
                raise
        save(state_path, state)
    for entry in data['loose']:
        if entry['signature'][0] <= 1:
            continue
        name = entry['path']
        target = root / name
        # An archive retry may have restored a same-path archived copy. Compare
        # the actual destination too, rather than trusting the loose checkpoint.
        if state['loose'].get(name) != entry['signature'] or not target.exists() or signature(target)!=entry['signature']:
            reserve(args.output, entry['signature'][0])
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(args.client / name, target)
            state['loose'][name] = entry['signature']
    save(state_path, state)
    print('Extraction:', dict(Counter(a['status'] for a in state['archives'].values())), flush=True)


def catalog(args):
    root = args.output / 'client'
    if not (root / 'monsters.csv').exists():
        raise RuntimeError('Run extraction first: gamedata.mpk supplies the authoritative tables')
    nifs = {int(r[0]): r for r in rows(root / 'monnifs.csv')}
    models = []
    for row in rows(root / 'monsters.csv'):
        modern = len(row) > 77 and row[67].strip() not in ('', '0')
        nif_id = int(row[67]) if modern else int(row[2])
        nif = nifs.get(nif_id)
        family = int(nif[13] or 0) if nif and len(nif) > 13 and modern else 0
        models.append(dict(id=int(row[0]), name=row[1], nifId=nif_id,
                           figureId=family, figure=nif[2] if nif else '',
                           animationSet=int(nif[3] or 0) if nif else 0))
    config = configparser.ConfigParser(strict=False, interpolation=None, inline_comment_prefixes=(';',))
    # Shipped zones.dat contains prose headings and two malformed proxy lines.
    # Retain section/key lines, matching the native tolerant INI reader.
    config.read_string('\n'.join(line for line in (root / 'zones/zones.dat').read_text(encoding='cp1252').splitlines()
                                  if line.lstrip().startswith(('[', ';')) or ('=' in line and line.split('=', 1)[0].strip())))
    zones = []
    for section in config.sections():
        if not section.lower().startswith('zone') or not section[4:].isdigit():
            continue
        value = config[section]
        zones.append(dict(id=int(section[4:]), name=value.get('name', section),
                          type=int(value.get('type', '0')), region=int(value.get('region', '0')),
                          proxy=int(value.get('proxy_zone', '-1')),
                          enabled=value.get('enabled', '0') == '1',
                          originX=int(value.get('region_offset_x', '0')) * 8192,
                          originY=int(value.get('region_offset_y', '0')) * 8192))
    result = dict(version=VERSION, models=models, zones=zones,
                  figures=sorted({m['figureId'] for m in models if m['figureId']}))
    save(args.output / 'source-catalog.json', result)
    return result


def characters(args):
    source = catalog(args)
    root = args.output / 'client'
    status_path = args.output / 'characters.json'
    state = read(status_path, {'version': VERSION, 'models': {}})
    # Version/source stamps invalidate jobs after resolver or source changes.
    stamp = hashlib.sha256((str(VERSION) + str(signature(root / 'monsters.csv')) +
                            str(signature(root / 'monnifs.csv')) +
                            hashlib.sha256(Path(__file__).with_name('prepare_character.py').read_bytes()).hexdigest() +
                            str(signature(args.converter))).encode()).hexdigest()
    selected = source['models']
    if args.models:
        selected = [m for m in selected if m['id'] in args.models]
    elif args.families:
        representatives = {}
        for m in selected:
            if m['figureId']:
                representatives.setdefault(m['figureId'], m)
        selected = list(representatives.values())
    for model in selected:
        key = str(model['id'])
        output = args.output / 'characters' / key
        manifest = output / 'character.json'
        old = state['models'].get(key, {})
        if args.failed_only and old.get('status')!='failed':continue
        if old.get('stamp') == stamp and old.get('status') == 'prepared' and manifest.exists():
            continue
        record = dict(model, stamp=stamp, status='preparing')
        try:
            reserve(args.output)
            result = prepare(root, args.converter, model['id'], output, client=args.client,
                             cache=args.output/'cache'/'skinning')
            if not result['bones'] or not result['sections']:
                raise ValueError('Empty skeletal export')
            save(manifest, result)
            record.update(status='prepared', manifest=str(manifest), bones=len(result['bones']),
                          sections=len(result['sections']))
        except (KeyError, ValueError, OSError, RuntimeError, subprocess.CalledProcessError) as error:
            record.update(status='failed', error=str(error))
        state['models'][key] = record
        save(status_path, state)
        print('Model', key, record['status'], record.get('error', ''), flush=True)


def zones(args):
    from prepare_zone_objects import prepare as prepare_objects
    source = catalog(args)
    if not args.zone_exporter or not args.zone_exporter.exists():
        raise RuntimeError('--zone-exporter must name the built native daoc_zone_exporter.exe')
    status_path = args.output / 'zones.json'
    state = read(status_path, {'zones': {}})
    for zone in source['zones']:
        if zone['type'] not in (0,1,3) or not zone['enabled'] or (args.zones and zone['id'] not in args.zones):
            continue
        key = str(zone['id'])
        old = state['zones'].get(key, {})
        if args.failed_only and old.get('status')!='failed':continue
        directory = args.output / 'zones' / ('zone%03d' % zone['id'])
        objects = directory / 'objects'
        stamp = [VERSION, signature(args.zone_exporter), signature(args.converter),args.allow_incomplete_fixtures]
        if old.get('stamp') == stamp and old.get('status') == 'prepared' and (objects / 'manifest.json').exists():
            if zone['type']==0 and not (directory/'enhancement'/'terrain-weights.png').exists():
                from prepare_enhancement_masks import prepare as prepare_masks
                try:prepare_masks(directory,directory/'enhancement')
                except (ValueError,FileNotFoundError) as error:print('Enhancement masks unavailable:',zone['id'],error)
            continue
        record = dict(zone, stamp=stamp)
        try:
            reserve(args.output)
            source_id=zone['proxy'] if zone.get('proxy',-1)>=0 else zone['id']
            result = subprocess.run([str(args.zone_exporter), str(args.client), str(source_id), str(directory)],
                                    capture_output=True, text=True)
            if result.returncode:
                raise ValueError(result.stderr.strip() or result.stdout.strip())
            # Native exporter verifies heights and placement interpretation;
            # Unreal's texture/fixture importer also needs the original zone
            # CSVs, sector factors and individual texXX-YY tiles.
            folders = ('zones', 'frontiers/zones', 'phousing/zones')
            raw_zone = next((args.output/'client'/folder/('zone%03d' % source_id)
                             for folder in folders if (args.output/'client'/folder/('zone%03d' % source_id)).is_dir()), None)
            if raw_zone is None:raise ValueError('Original zone directory not found')
            for path in raw_zone.iterdir():
                if path.is_file() and path.suffix.lower() in EXTENSIONS:
                    shutil.copy2(path, directory / path.name)
            record['terrainTextureSource']=prepare_terrain_tiles(directory) if zone['type']!=1 else 'none'
            if zone['type']==0:
                try:
                    from prepare_enhancement_masks import prepare as prepare_masks
                    prepare_masks(directory,directory/'enhancement')
                except (ValueError,FileNotFoundError) as error:
                    record['enhancementMaskWarning']=str(error)
            if prepare_objects(directory, args.output / 'client', args.converter, objects, args.client,args.output/'cache'/'scenery'):
                if not args.allow_incomplete_fixtures:
                    raise ValueError('Fixture preparation incomplete; see objects/manifest.json')
                manifest=read(objects/'manifest.json')
                record['omittedFixtures']=manifest['failures']
                manifest['omittedFixtures']=manifest['failures']
                manifest['failures']=[]
                save(objects/'manifest.json',manifest)
            record.update(status='prepared', directory=str(directory), objects=str(objects))
        except (ValueError, OSError, RuntimeError) as error:
            record.update(status='failed', error=str(error))
        state['zones'][key] = record
        save(status_path, state)
        print('Zone', key, record['status'], record.get('error', ''), flush=True)


def prepare_terrain_tiles(directory):
    """Use original close-up tiles, or the client's LOD color tiles when absent."""
    from PIL import Image
    mode='tex'
    for y in range(8):
        for x in range(8):
            stem=f'tex{x:02d}-{y:02d}'
            if any((directory/(stem+ext)).exists() for ext in ('.png','.bmp','.tga')):continue
            source=directory/(stem+'.dds')
            if not source.exists():
                source=directory/f'lod{x:02d}-{y:02d}.dds'
                mode='lod'
            if not source.exists():raise FileNotFoundError('No terrain color tile for '+stem)
            with Image.open(source) as image:image.convert('RGBA').save(directory/(stem+'.png'),compress_level=1)
    return mode


def animations(args):
    from prepare_animations import prepare as prepare_clips
    models=read(args.output/'characters.json',{'models':{}})['models']
    path=args.output/'animation-preparation.json'
    state=read(path,{'models':{}})
    sampled={}
    def clip_signature(model):
        character=read(Path(model['manifest']))
        return hashlib.sha256(json.dumps([character['bones'],character['animationSet'],character.get('unitScale',2.54)],sort_keys=True).encode()).hexdigest()
    for key,record in state['models'].items():
        manifest=args.output/'animations'/key/'animations.json'
        if key in models and record['status']=='prepared' and manifest.exists():
            sampled[clip_signature(models[key])]=(read(manifest)['clips'],record.get('failures',[]))
    for key,model in models.items():
        if model['status']!='prepared' or (args.models and int(key) not in args.models):continue
        output=args.output/'animations'/key
        if state['models'].get(key,{}).get('status')=='prepared' and (output/'animations.json').exists():continue
        signature_key=clip_signature(model)
        if signature_key in sampled:
            clips,failures=sampled[signature_key]
            save(output/'animations.json',dict(model=int(key),clips=clips))
            state['models'][key]=dict(status='prepared',clips=len(clips),failures=failures)
            save(path,state)
            print('Animations',key,len(clips),'cached clips',flush=True)
            continue
        clips=[];failures=[]
        for action in ('Idle','Walk','Run','Jump'):
            try:
                reserve(args.output)
                prepare_clips(Path(model['manifest']),args.output/'client',args.output/'client',args.converter,output,[action])
                clips.extend(read(output/'animations.json')['clips'])
            except (KeyError,ValueError,OSError,RuntimeError,subprocess.CalledProcessError) as error:
                failures.append(dict(action=action,error=str(error)))
        save(output/'animations.json',dict(model=int(key),clips=clips))
        state['models'][key]=dict(status='prepared' if clips else 'failed',clips=len(clips),failures=failures)
        if clips:sampled[signature_key]=(clips,failures)
        save(path,state)
        print('Animations',key,len(clips),'clips',len(failures),'unavailable',flush=True)


def equipment(args):
    from prepare_equipment import prepare as prepare_items
    models=read(args.output/'characters.json',{'models':{}})['models']
    manifests=[Path(m['manifest']) for m in models.values() if m['status']=='prepared' and m.get('figureId')]
    reserve(args.output)
    prepare_items(args.output/'client',args.client,args.converter,manifests,args.output/'equipment')


def report(args):
    result = {'version': VERSION, 'updated': time.strftime('%Y-%m-%dT%H:%M:%S')}
    for name, field in [('extraction', 'archives'), ('characters', 'models'), ('zones', 'zones'), ('animation-preparation','models')]:
        data = read(args.output / (name + '.json'), {field: {}})
        records = list(data[field].values())
        result[name] = dict(counts=dict(Counter(r['status'] for r in records)),
                            failures=[dict(id=k,**r) for k,r in data[field].items() if r['status'] == 'failed'])
    imports=read(args.output/'unreal-import.json',{})
    result['unreal_imports']={kind:dict(counts=dict(Counter(r['status'] for r in jobs.values())),
                                     failures=[dict(id=k,**r) for k,r in jobs.items() if r['status']=='failed'])
                              for kind,jobs in imports.items()}
    result['equipment_import']=read(args.output/'equipment-import-report.json',{})
    source=read(args.output/'source-catalog.json',{})
    result['scope']={'model_ids':len(source.get('models',[])), 'figure_families':source.get('figures',[]),
                     'zones_by_type':dict(Counter(str(z['type']) for z in source.get('zones',[]))),
                     'excluded_zone_types':[2,4],
                     'appearance':'Raw DOL customization fields decoded; base appearance imported. Full runtime face morphs and skin/hair selection are not implemented.',
                     'unsupported_assets':'SpeedTree binaries, particle-only meshes and failed NIFs remain in the per-job failure reports.'}
    save(args.output / 'coverage.json', result)
    print(json.dumps({k: v['counts'] for k, v in result.items() if isinstance(v, dict) and 'counts' in v}, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--client', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--converter', type=Path)
    parser.add_argument('--zone-exporter', type=Path)
    parser.add_argument('--stage', choices=['inventory', 'extract', 'catalog', 'characters', 'animations', 'equipment', 'zones', 'report'], required=True)
    parser.add_argument('--models', nargs='+', type=int)
    parser.add_argument('--zones', nargs='+', type=int)
    parser.add_argument('--families', action='store_true', help='Prepare one representative of each modular figure family')
    parser.add_argument('--failed-only', action='store_true', help='Retry only failed preparation jobs')
    parser.add_argument('--allow-incomplete-fixtures', action='store_true', help='Prepare terrain and valid scenery, recording unresolved fixture omissions')
    args = parser.parse_args()
    args.client = args.client.resolve()
    args.output = args.output.resolve()
    if args.output == args.client or args.client in args.output.parents or args.output in args.client.parents:
        parser.error('Output must be separate from the original game directory')
    args.output.mkdir(parents=True, exist_ok=True)
    if args.stage in ('characters', 'animations', 'equipment', 'zones') and (not args.converter or not args.converter.exists()):
        parser.error('A built --converter is required')
    globals()[args.stage](args)
