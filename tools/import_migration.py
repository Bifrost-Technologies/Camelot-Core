"""Run in UnrealEditor-Cmd Python, with DAOC_MIGRATION_ROOT set to the cache.

Imports are resumable and never overwrite existing enhancement profiles.
DAOC_MIGRATION_LIMIT caps jobs per process to bound editor memory usage.
"""
import gc
import csv
import json
import os
import sys
from pathlib import Path
import unreal as ue
sys.path.insert(0,str(Path(__file__).parent))

root = Path(os.environ['DAOC_MIGRATION_ROOT'])
limit = int(os.environ.get('DAOC_MIGRATION_LIMIT', '32'))
kind = os.environ.get('DAOC_MIGRATION_KIND', 'characters')
editor = ue.get_editor_subsystem(ue.EditorAssetSubsystem)
tools = ue.AssetToolsHelpers.get_asset_tools()
report_file = root / 'unreal-import.json'
report = json.loads(report_file.read_text()) if report_file.exists() else {'characters': {}, 'zones': {}, 'animations': {}}


def checkpoint():
    temporary = report_file.with_suffix('.tmp')
    temporary.write_text(json.dumps(report, indent=2))
    temporary.replace(report_file)


def asset(name, folder, cls):
    path = folder + '/' + name
    if editor.does_asset_exist(path):
        return ue.load_asset(path)
    factory = ue.DataAssetFactory()
    factory.set_editor_property('data_asset_class', cls)
    return tools.create_asset(name, folder, cls, factory)


catalog = asset('DA_ClientAssets', '/Game/DAoC/Catalogs', ue.DaocClientAssetCatalog)
jobs_file = root / ('zones.json' if kind == 'zones' else 'characters.json')
jobs = json.loads(jobs_file.read_text())['zones' if kind == 'zones' else 'models']
selected={int(v) for v in os.environ.get('DAOC_MIGRATION_IDS','').split(',') if v}
done = 0
for key, job in jobs.items():
    if job['status'] != 'prepared':
        continue
    if done >= limit:
        break
    identifier = int(key)
    if selected and identifier not in selected:continue
    clips = []
    if kind == 'animations':
        manifest = root / 'animations' / key / 'animations.json'
        if not manifest.exists():
            continue
        clips = json.loads(manifest.read_text())['clips']
        if not clips:
            continue
    record = report[kind].get(key, {})
    expected = ('/Game/DAoC/ClassicZones/DA_ClassicZone%03d' % identifier) if kind == 'zones' else (
        '/Game/DAoC/Animations/A_daoc_%d_%s' % (identifier, clips[0]['action']) if kind == 'animations' else
        '/Game/DAoC/Characters/SK_daoc_%d' % identifier)
    if record.get('status')=='failed' and not editor.does_asset_exist(expected) and os.environ.get('DAOC_MIGRATION_RETRY')!='1':
        continue
    if record.get('status') == 'imported' and editor.does_asset_exist(expected):
        if kind == 'characters':
            catalog.set_character(identifier, expected + '.' + expected.rsplit('/', 1)[-1])
        elif kind == 'zones':
            catalog.set_classic_zone(identifier, expected + '.' + expected.rsplit('/', 1)[-1])
            from import_zone_masks import attach_masks
            attach_masks(ue.load_asset(expected), job['directory'])
        continue
    try:
        if kind == 'characters':
            if not editor.does_asset_exist(expected):
                assert ue.DaocCharactersCommandlet.import_manifest(job['manifest']), 'Skeletal mesh import failed'
            mesh = ue.load_asset(expected)
            assert mesh and mesh.get_editor_property('skeleton'), 'Imported mesh has no skeleton'
            catalog.set_character(identifier, mesh.get_path_name())
        elif kind == 'animations':
            manifest = root / 'animations' / key / 'animations.json'
            if not manifest.exists():
                continue
            assert ue.DaocAnimationsCommandlet.import_manifest(str(manifest)), 'Animation import failed'
        elif kind == 'zones':
            objects = json.loads((Path(job['objects']) / 'manifest.json').read_text())
            if objects['models']:
                assert ue.DaocObjectsCommandlet.import_manifest(job['objects']), 'Fixture import failed'
            # Use an empty editor map: loading DAoCWorld here would repeatedly
            # build its enhanced foliage and retain every zone's assets.
            assert ue.EditorLoadingAndSavingUtils.new_blank_map(False), 'Could not create temporary world'
            actors = ue.get_editor_subsystem(ue.EditorActorSubsystem)
            actor = actors.spawn_actor_from_class(ue.DaocZoneActor, ue.Vector())
            actor.set_editor_property('enable_enhancement', False)
            terrain=job['type']!=1
            actor.set_editor_property('zone_export_directory',job['directory'])
            if terrain:assert actor.load_zone_export_from_directory(job['directory']), 'Terrain import failed'
            empty={name.lower() for name in objects.get('emptyModels',[])}
            empty.update(f['name'].lower() for f in job.get('omittedFixtures',[]))
            resolved=Path(job['directory'])/'placements.tsv'
            if resolved.exists():
                placements=[]
                with resolved.open(encoding='utf-8-sig') as stream:
                    for row in csv.DictReader(stream,delimiter='\t'):
                        if row['NifName'].lower() in empty:continue
                        p=ue.DaocZonePlacement()
                        p.set_editor_property('nif_name',Path(row['NifName']).stem)
                        p.set_editor_property('game_position',ue.Vector(*[float(row[k]) for k in ('X','Y','Z')]))
                        p.set_editor_property('geometry_scale',float(row['Scale']))
                        p.set_editor_property('rotation_angle_radians',float(row['Angle']))
                        p.set_editor_property('rotation_axis',ue.Vector(*[float(row[k]) for k in ('RotationX','RotationY','RotationZ')]))
                        p.set_editor_property('flip',row['Flip']=='1')
                        p.set_editor_property('on_ground',row['OnGround']=='1')
                        p.set_editor_property('position_offset',ue.Vector(*[float(row[k]) for k in ('OffsetX','OffsetY','OffsetZ')]))
                        placements.append(p)
                actor.set_prepared_placements(identifier,placements,terrain)
            elif empty:
                placements=[p for p in actor.get_editor_property('placements') if str(p.get_editor_property('nif_name')).lower() not in empty]
                actor.set_editor_property('placements',placements)
                actor.rebuild_zone()
            if terrain:
                texture=actor.get_editor_property('terrain_diffuse_texture')
                assert texture, 'Terrain atlas missing'
                # Saving a profile only serializes its references, not the referenced assets.
                assert editor.save_loaded_asset(texture,only_if_is_dirty=False)
                parent=actor.get_editor_property('terrain_texture_material')
                if parent:assert editor.save_loaded_asset(parent,only_if_is_dirty=False)
            profile = asset('DA_ClassicZone%03d' % identifier, '/Game/DAoC/ClassicZones', ue.DaocZoneProfile)
            assert actor.capture_zone_profile(profile, True), 'Zone has unresolved fixtures'
            profile.set_editor_property('display_name', job['name'])
            from import_zone_masks import attach_masks
            attach_masks(profile, job['directory'])
            ue.DaocTerrainTexturesCommandlet.finish_asset_compilation()
            assert editor.save_loaded_asset(profile, only_if_is_dirty=False)
            catalog.set_classic_zone(identifier, profile.get_path_name())
            actors.destroy_actor(actor)
        else:
            raise ValueError('Unknown migration import kind: ' + kind)
        report[kind][key] = dict(status='imported', asset=expected)
        if job.get('omittedFixtures'):report[kind][key]['omittedFixtures']=job['omittedFixtures']
    except Exception as error:
        report[kind][key] = dict(status='failed', error=str(error))
        ue.log_error('DAOC_MIGRATION_FAILED %s %s: %s' % (kind, key, error))
    done += 1
    checkpoint()
    if done % 8 == 0:
        gc.collect()
        ue.SystemLibrary.collect_garbage()

assert editor.save_loaded_asset(catalog, only_if_is_dirty=False)
ue.log('DAOC_MIGRATION_BATCH_COMPLETE %s jobs=%d' % (kind, done))
