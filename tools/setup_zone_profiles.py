"""Create initial outdoor profiles and a shared level without zone-specific Blueprints."""
import json
from pathlib import Path
import unreal as ue
ROOT=Path(r'D:\CamelotCore\tests\build')
editor=ue.get_editor_subsystem(ue.EditorAssetSubsystem)
levels=ue.get_editor_subsystem(ue.LevelEditorSubsystem)
actors=ue.get_editor_subsystem(ue.EditorActorSubsystem)
assets=ue.AssetToolsHelpers.get_asset_tools()
def create_profile(name):
    path='/Game/DAoC/ZoneProfiles/'+name
    if editor.does_asset_exist(path):return ue.load_asset(path)
    factory=ue.DataAssetFactory()
    factory.set_editor_property('data_asset_class',ue.DaocZoneProfile)
    return assets.create_asset(name,'/Game/DAoC/ZoneProfiles',ue.DaocZoneProfile,factory)
assert levels.load_level('/Game/CamelotHills')
original=next(a for a in actors.get_all_level_actors() if isinstance(a,ue.DaocZoneActor))
original.rebuild_zone()
camelot=create_profile('DA_Zone000_CamelotHills')
assert original.capture_zone_profile(camelot)
camelot.set_editor_property('display_name','Camelot Hills / Cotswold')
assert len(camelot.get_editor_property('scenery_replacements'))==5
assert editor.save_loaded_asset(camelot,only_if_is_dirty=False)
# Preserve the original level and its Blueprint; only snapshot its lighting.
lighting=[]
for a in actors.get_all_level_actors():
    if isinstance(a,(ue.DirectionalLight,ue.SkyLight,ue.SkyAtmosphere,ue.ExponentialHeightFog,ue.VolumetricCloud,ue.PostProcessVolume)):
        props={}
        for p in ('settings','blend_weight','unbound'):
            try:props[p]=a.get_editor_property(p)
            except Exception:pass
        component_props={}
        components=a.get_components_by_class(ue.ActorComponent)
        for c in components:
            cp={}
            for p in ('intensity','light_color','source_angle','indirect_lighting_intensity','volumetric_scattering_intensity','real_time_capture','fog_density','fog_height_falloff'):
                try:cp[p]=c.get_editor_property(p)
                except Exception:pass
            if cp:component_props[c.get_class().get_name()]=cp
        lighting.append((a.get_class(),a.get_actor_transform(),props,component_props))
prepared=actors.spawn_actor_from_class(ue.DaocZoneActor,ue.Vector(0,0,0))
assert prepared.load_zone_export_from_directory(r'D:\extract173\zones\zone001')
salisbury=create_profile('DA_Zone001_SalisburyPlains')
assert prepared.capture_zone_profile(salisbury)
salisbury.set_editor_property('display_name','Salisbury Plains')
assert not salisbury.get_editor_property('scenery_replacements')
assert editor.save_loaded_asset(salisbury,only_if_is_dirty=False)
actors.destroy_actor(prepared)
main='/Game/DAoC/Maps/DAoCWorld'
if editor.does_asset_exist(main):
    assert levels.load_level(main)
else:
    assert levels.new_level(main)
    for cls,transform,props,component_props in lighting:
        a=actors.spawn_actor_from_class(cls,transform.translation,transform.rotation.rotator())
        for p,v in props.items():a.set_editor_property(p,v)
        for c in a.get_components_by_class(ue.ActorComponent):
            for p,v in component_props.get(c.get_class().get_name(),{}).items():c.set_editor_property(p,v)
    actors.spawn_actor_from_class(ue.PlayerStart,ue.Vector(9900,19500,1800))
zone=next((a for a in actors.get_all_level_actors() if isinstance(a,ue.DaocZoneActor)),None)
if zone is None:zone=actors.spawn_actor_from_class(ue.DaocZoneActor,ue.Vector(0,0,0))
zone.set_actor_label('DAoC Zone Renderer')
zone.set_editor_property('zone_profiles',[camelot,salisbury])
zone.set_editor_property('enable_enhancement',True)
assert zone.load_zone_by_id(0)
assert zone.get_editor_property('ground_cover_instance_count')>30000
assert zone.get_editor_property('visible_fixture_count')==1538
assert zone.load_zone_by_id(1)
assert zone.get_editor_property('visible_fixture_count')==552
assert zone.get_editor_property('ground_cover_instance_count')==0
assert not zone.get_editor_property('scenery_replacements')
assert zone.get_editor_property('enhanced_terrain_material') is None
assert zone.get_editor_property('terrain_diffuse_texture')==salisbury.get_editor_property('terrain_diffuse_texture')
# Test a willow-only override without committing it as a zone's art direction.
willow=ue.DaocSceneryReplacement()
willow.set_editor_property('nif_name','BWILLOW.NIF')
willow.set_editor_property('mesh',ue.load_asset('/Game/BlackAlder/Geometry/SimpleWind/SM_BlackAlder_Field_03'))
salisbury.set_editor_property('scenery_replacements',[willow])
zone.rebuild_zone()
modern=legacy=0
for c in zone.get_components_by_class(ue.InstancedStaticMeshComponent):
    if 'DAoCGeneratedFixture' not in [str(t) for t in c.get_editor_property('component_tags')]:continue
    mesh=c.get_editor_property('static_mesh')
    if mesh.get_path_name().startswith('/Game/BlackAlder/'):
        assert mesh==willow.mesh
        modern+=c.get_instance_count()
    else:legacy+=c.get_instance_count()
assert modern>0 and legacy>0 and modern+legacy==552
salisbury.set_editor_property('scenery_replacements',[])
assert editor.save_loaded_asset(salisbury,only_if_is_dirty=False)
assert zone.load_zone_by_id(0)
assert len(zone.get_editor_property('scenery_replacements'))==5
zone.set_editor_property('enable_enhancement',False)
zone.rebuild_zone()
assert zone.get_editor_property('ground_cover_instance_count')==0
assert not any(c.get_editor_property('static_mesh').get_path_name().startswith('/Game/BlackAlder/') for c in zone.get_components_by_class(ue.InstancedStaticMeshComponent))
zone.set_editor_property('enable_enhancement',True)
assert zone.load_zone_by_id(1)
assert zone.load_zone_by_id(0)
ue.DaocTerrainTexturesCommandlet.finish_asset_compilation()
assert levels.save_current_level()
report={'main_level':main,'profiles':[camelot.get_path_name(),salisbury.get_path_name()],'willow_only_instances':modern,'unmapped_original_instances':legacy,'zone_switching_and_legacy_mode':True}
(ROOT/'zone-profile-report.json').write_text(json.dumps(report,indent=2))
ue.log('DAOC_ZONE_PROFILES_PASSED '+json.dumps(report))
