import json,hashlib
from pathlib import Path
import unreal as u
out=Path(__file__).resolve().parents[1]/'artifacts/current-fixes';editor=u.get_editor_subsystem(u.EditorAssetSubsystem);registry=u.AssetRegistryHelpers.get_asset_registry();registry.search_all_assets(True)
mel=u.MaterialEditingLibrary;parent=u.load_asset('/Game/DAoC/Terrain/Enhanced/M_EnhancedOutdoor');assert parent
assert str(mel.get_material_default_texture_parameter_value(parent,'GrassDiffuse').get_path_name()).startswith('/Game/DAoC/Terrain/Library/gl1_ground_IV_albedo')
assert mel.get_material_default_scalar_parameter_value(parent,'GroundRoughness')==1.
report={'materials':[],'profiles':[],'grass':[],'external':[]}
options=u.AssetRegistryDependencyOptions(include_soft_package_references=True,include_hard_package_references=True)
for d in registry.get_assets_by_path('/Game/DAoC/Terrain',recursive=True):
 for dep in registry.get_dependencies(d.package_name,options):
  if str(dep).startswith('/Game/') and not str(dep).startswith('/Game/DAoC/'):report['external'].append({'asset':str(d.package_name),'dep':str(dep)})
assert not report['external']
for name in ['/Game/DAoC/ZoneProfiles/DA_Zone100','/Game/DAoC/ClassicZones/DA_ClassicZone100','/Game/DAoC/ZoneProfiles/DA_Zone000_CamelotHills']:
 a=u.load_asset(name);assert a
 report['profiles'].append(dict(path=name,zone=a.get_editor_property('zone_id'),export=a.get_editor_property('export_directory'),spacing=a.get_editor_property('ground_cover_spacing'),cull=a.get_editor_property('ground_cover_cull_distance'),material=str(a.get_editor_property('enhanced_terrain_material'))))
# Compare Mularn's authored profile against the catalog's independently migrated profile.
a=u.load_asset('/Game/DAoC/ZoneProfiles/DA_Zone100');b=u.load_asset('/Game/DAoC/ClassicZones/DA_ClassicZone100')
assert a.get_editor_property('terrain_width')==b.get_editor_property('terrain_width')
# Export only aggregate results; do not expose giant arrays.
ha=list(a.get_editor_property('terrain_height_samples'));hb=list(b.get_editor_property('terrain_height_samples'))
report['mularnHeightsMatch']=ha==hb
report['mularnHeightRange']=[min(ha),max(ha)]
assert report['mularnHeightsMatch'],'Authored Mularn terrain differs from migrated zone 100'
assert ha!=list(u.load_asset('/Game/DAoC/ClassicZones/DA_ClassicZone001').get_editor_property('terrain_height_samples'))
level=u.get_editor_subsystem(u.LevelEditorSubsystem);assert level.load_level('/Game/CamelotHills')
actor=next(a for a in u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors() if isinstance(a,u.DaocZoneActor))
actor.rebuild_zone()
for c in actor.get_components_by_class(u.HierarchicalInstancedStaticMeshComponent):
 if 'DAoCGroundCover' not in [str(t) for t in c.get_editor_property('component_tags')]:continue
 report['grass'].append(dict(mesh=c.get_editor_property('static_mesh').get_path_name(),count=c.get_instance_count(),fade=c.get_editor_property('instance_start_cull_distance'),cull=c.get_editor_property('instance_end_cull_distance'),shadows=c.get_editor_property('cast_shadow'),collision=str(c.get_editor_property('body_instance').get_editor_property('collision_enabled'))))
 assert c.get_editor_property('instance_end_cull_distance')==4000.
 assert not c.get_editor_property('cast_shadow')
report['grassTotal']=sum(r['count'] for r in report['grass']);assert report['grassTotal']>0
(out/'asset-audit.json').write_text(json.dumps(report,indent=2));u.log('CURRENT_FIX_ASSET_AUDIT_COMPLETE '+str(report['grassTotal']))
