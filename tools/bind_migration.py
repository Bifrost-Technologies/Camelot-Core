"""Bind the migrated soft catalog and validate representative render assets in UE."""
import json
import os
from pathlib import Path
import unreal as ue

root=Path(os.environ['DAOC_MIGRATION_ROOT'])
catalog=ue.load_asset('/Game/DAoC/Catalogs/DA_ClientAssets')
assert catalog, 'Run character and zone imports first'
levels=ue.get_editor_subsystem(ue.LevelEditorSubsystem)
actors=ue.get_editor_subsystem(ue.EditorActorSubsystem)
bound=[]
for level in ('/Game/CamelotHills','/Game/DAoC/Maps/DAoCWorld'):
    assert levels.load_level(level),level
    count=0
    for actor in actors.get_all_level_actors():
        if isinstance(actor,ue.DaocZoneActor):
            actor.set_editor_property('client_asset_catalog',catalog)
            count+=1
    assert count,level+' has no zone renderer'
    ue.DaocTerrainTexturesCommandlet.finish_asset_compilation()
    assert levels.save_current_level(),level
    bound.append(level)

source=json.loads((root/'source-catalog.json').read_text())
representatives={}
for model in source['models']:
    if 1<=model['figureId']<=36:
        representatives.setdefault(model['figureId'],model['id'])
validated=[]
for family,identifier in representatives.items():
    mesh=ue.load_asset('/Game/DAoC/Characters/SK_daoc_%d'%identifier)
    assert mesh and mesh.get_editor_property('skeleton'),(family,identifier)
    materials=mesh.get_editor_property('materials')
    assert materials and all(m.get_editor_property('material_interface') for m in materials),(family,identifier)
    validated.append(dict(figureId=family,model=identifier,materials=len(materials)))
assert len(validated)==36,'Missing a standard race/gender family'

assert ue.EditorLoadingAndSavingUtils.new_blank_map(False)
actor=actors.spawn_actor_from_class(ue.DaocZoneActor,ue.Vector())
actor.set_editor_property('client_asset_catalog',catalog)
actor.set_editor_property('enable_enhancement',False)
tested=[]
for identifier in (2,26,238):
    assert actor.load_zone_by_id(identifier),'Classic fallback failed for zone '+str(identifier)
    assert actor.get_editor_property('zone_id')==identifier
    tested.append(identifier)
actors.destroy_actor(actor)
report=dict(bound_levels=bound,standard_race_gender_families=validated,classic_fallback_zones=tested)
(root/'binding-validation.json').write_text(json.dumps(report,indent=2))
ue.log('DAOC_MIGRATION_BOUND '+json.dumps(dict(families=len(validated),zones=tested)))
