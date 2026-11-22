"""Run with Unreal's PythonScript commandlet; see import_combat.ps1."""
import csv
import json
from pathlib import Path
import re
import unreal

command = unreal.SystemLibrary.get_command_line()
def option(name, default=''):
    match = re.search(r'-' + name + r'=(?:"([^"]+)"|(\S+))', command)
    return (match.group(1) or match.group(2)) if match else default

root = Path(option('CombatRoot', 'D:/DAoCMigration'))
client = Path(option('CombatClient', 'C:/Mythic/Catacombs'))
phase = option('CombatPhase', 'catalog')
report = json.loads((root / 'combat-preparation.json').read_text())
path = '/Game/DAoC/Catalogs/DA_CombatAnimations'
asset = unreal.load_asset(path)
if not asset:
    factory = unreal.DataAssetFactory()
    factory.set_editor_property('data_asset_class', unreal.DaocCombatAnimationCatalog)
    asset = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
        'DA_CombatAnimations', '/Game/DAoC/Catalogs', unreal.DaocCombatAnimationCatalog, factory)
if not asset:
    raise RuntimeError('Cannot create combat catalog')

def save():
    if not unreal.EditorAssetLibrary.save_loaded_asset(asset, False):
        raise RuntimeError('Cannot save combat catalog')

def rows(name):
    with (root / 'client' / name).open(encoding='cp1252') as stream:
        return [row for row in csv.reader(stream) if row and row[0].strip().isdigit()]

def number(row, index, default=0):
    try:
        return int(row[index].strip())
    except (IndexError, ValueError):
        return default

if phase == 'animations':
    for model in option('CombatModels').split(','):
        entry = report['models'][model]
        if not unreal.DaocAnimationsCommandlet.import_manifest(entry['manifest'], False):
            raise RuntimeError('Combat animation import failed: ' + model)
        for action, clip in entry['actions'].items():
            name = f'A_daoc_{model}_{clip}'
            asset.set_clip(int(model), action, f'/Game/DAoC/Animations/{name}.{name}')
        save()
        unreal.SystemLibrary.collect_garbage()
elif phase == 'sounds':
    result = {'imported': [], 'missing': [], 'failed': []}
    for row in rows('sndfiles.csv'):
        identifier = int(row[0])
        filename = row[1].strip()
        if not filename:
            continue
        source = client / 'sounds' / filename
        if not source.is_file() or source.stat().st_size < 44:
            source = root / 'client' / 'sounds' / filename
        if not source.is_file() or source.stat().st_size < 44:
            result['missing'].append({'id': identifier, 'file': filename})
            continue
        name = f'S_daoc_{identifier}'
        sound_path = f'/Game/DAoC/Sounds/{name}'
        if not unreal.EditorAssetLibrary.does_asset_exist(sound_path):
            task = unreal.AssetImportTask()
            task.filename = str(source)
            task.destination_path = '/Game/DAoC/Sounds'
            task.destination_name = name
            task.automated = True
            task.save = True
            unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
        if unreal.EditorAssetLibrary.does_asset_exist(sound_path):
            asset.set_sound(identifier, sound_path + '.' + name, number(row, 2), max(1, number(row, 3, 1000)))
            result['imported'].append(identifier)
        else:
            result['failed'].append({'id': identifier, 'file': filename})
        if identifier % 32 == 0:
            save()
            unreal.SystemLibrary.collect_garbage()
    save()
    (root / 'combat-sounds.json').write_text(json.dumps(result, indent=2))
    if result['failed']:
        raise RuntimeError('Sound import failures: see combat-sounds.json')
elif phase == 'aliases':
    aliases=json.loads((root/'combat-aliases.json').read_text())
    asset.set_editor_property('model_aliases',{int(k):v for k,v in aliases.items()})
    save()
elif phase == 'catalog':
    asset.set_editor_property('styles', {int(row[0]): number(row, 3) for row in rows('styles.csv')})
    sound_sets = {int(row[0]): row for row in rows('splsnds.csv')}
    for row in rows('spells.csv'):
        sounds = sound_sets.get(number(row, 14), [])
        # Zero is an explicit no-animation entry in the client tables.
        animations = [number(row, i, -1) for i in (3, 4, 5)]
        if not number(row, 18, 1):
            animations = [-1, -1, -1]
        asset.set_spell(int(row[0]), *animations,
                        *[number(sounds, i) for i in (2, 4, 6, 9)])
    weapons = {}
    for row in rows('items.csv'):
        text = ' '.join(row[1:3]).lower()
        kind = None
        for needles, enum in [
            (('crossbow', 'xbow'), 'CROSSBOW'), (('bow',), 'BOW'),
            (('scythe',), 'SCYTHE'), (('staff', 'stave'), 'STAFF'),
            (('pole', 'spear', 'pike', 'halberd', 'lance'), 'POLE'),
            (('two hand', 'twohand', '2h', 'great sword', 'greatsword'), 'TWO_HAND'),
            (('claw', 'fist', 'hand to hand'), 'HAND_TO_HAND'),
            (('flex', 'whip'), 'FLEXIBLE')]:
            if any(needle in text for needle in needles):
                kind = getattr(unreal.DaocWeaponAnimation, enum)
                break
        if kind is not None:
            weapons[int(row[0])] = kind
    asset.set_editor_property('weapons', weapons)
    save()
else:
    raise ValueError('Unknown CombatPhase: ' + phase)
unreal.log('DAoC combat import finished: ' + phase)
