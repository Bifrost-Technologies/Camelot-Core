"""Exercise defaults, NIF overrides, classic mode, color and zone switching in UE."""
import json
from pathlib import Path
import unreal as ue

OUT=Path(__file__).resolve().parents[1]/'tests/build/shared-foliage'
catalog=ue.load_asset('/Game/DAoC/Catalogs/DA_ClientAssets')
defaults=catalog.get_editor_property('default_enhancement_settings')
assert defaults
library='/Game/DAoC/Foliage/Library/'
replacements={str(r.nif_name).lower():r for r in defaults.get_editor_property('scenery_replacements')}
assert replacements and all(r.mesh.get_path_name().startswith(library) for r in replacements.values())
grass=list(defaults.get_editor_property('ground_cover_meshes'))
assert len(grass)==3
for mesh in grass:
    for slot in mesh.get_editor_property('static_materials'):
        params=[str(n) for n in ue.MaterialEditingLibrary.get_vector_parameter_names(slot.material_interface)]
        assert 'DaocGrassTint' in params

assert ue.EditorLoadingAndSavingUtils.new_blank_map(False)
actors=ue.get_editor_subsystem(ue.EditorActorSubsystem)
actor=actors.spawn_actor_from_class(ue.DaocZoneActor,ue.Vector())
actor.set_editor_property('client_asset_catalog',catalog)
actor.set_editor_property('enable_enhancement',True)
names=[next(k for k,r in replacements.items() if '/BlackAlder/' in r.mesh.get_path_name()),
       next(k for k,r in replacements.items() if '/PN_interactiveSpruceForest/' in r.mesh.get_path_name()),
       next(k for k,r in replacements.items() if '/Stylized_Tree_Pack/' in r.mesh.get_path_name()),'unmapped_test']
original=grass[0]
profile=ue.new_object(ue.DaocZoneProfile)
actor.set_editor_property('zone_export_directory',r'D:\Validation\zone65000')
actor.set_terrain_data(16,16,[0.]*256)
actor.set_imported_nifs([ue.DaocImportedNif(nif_name=n,visible_mesh=original,daoc_z_up=True) for n in names])
actor.set_placements([ue.DaocZonePlacement(nif_name=n,game_position=ue.Vector(1000+i*500,1000,0),on_ground=True) for i,n in enumerate(names)])
actor.rebuild_zone()
assert actor.capture_zone_profile(profile,False)
assert ue.DaocTerrainTexturesCommandlet.set_profile_ground_cover_mask(profile,32,[255]*1024)
assert actor.load_zone_profile(profile)
def fixture_paths():
    return {c.get_editor_property('static_mesh').get_path_name():c for c in actor.get_components_by_class(ue.InstancedStaticMeshComponent)
            if 'DAoCGeneratedFixture' in [str(t) for t in c.get_editor_property('component_tags')]}
paths=fixture_paths()
for n in names[:-1]:assert replacements[n].mesh.get_path_name() in paths
assert original.get_path_name() in paths,'Unknown NIF must retain original mesh'
spruce=paths[replacements[names[1]].mesh.get_path_name()]
assert spruce.get_editor_property('forced_lod_model')==1,'Spruce must use LOD0'
assert actor.get_editor_property('ground_cover_instance_count')>0

# A null local entry opts a particular NIF out; explicit empty cover disables grass.
profile.set_editor_property('scenery_replacements',[ue.DaocSceneryReplacement(nif_name=names[1])])
profile.set_editor_property('override_ground_cover',True)
profile.set_editor_property('ground_cover_meshes',[grass[0]])
profile.set_editor_property('ground_cover_spacing',130.)
profile.set_editor_property('ground_cover_scale_multiplier',.35)
profile.set_editor_property('ground_cover_tint',ue.LinearColor(.4,.7,.3,1))
assert actor.load_zone_profile(profile)
assert replacements[names[1]].mesh.get_path_name() not in fixture_paths()
assert actor.get_editor_property('ground_cover_instance_count')>0
assert abs(actor.get_editor_property('ground_cover_tint').r-.4)<.001
assert actor.get_editor_property('ground_cover_spacing')==130.
for component in actor.get_components_by_class(ue.HierarchicalInstancedStaticMeshComponent):
    if 'DAoCGroundCover' in [str(t) for t in component.get_editor_property('component_tags')]:
        tint=component.get_material(0).get_vector_parameter_value('DaocGrassTint')
        assert abs(tint.r-.4)<.001,'Zone tint did not reach grass material'
profile.set_editor_property('ground_cover_meshes',[])
assert actor.load_zone_profile(profile)
assert actor.get_editor_property('ground_cover_instance_count')==0

# Switch to another zone: no retained opt-out, color or density choices.
other=ue.new_object(ue.DaocZoneProfile)
assert actor.capture_zone_profile(other,False)
other.set_editor_property('zone_id',65001)
assert ue.DaocTerrainTexturesCommandlet.set_profile_ground_cover_mask(other,32,[255]*1024)
assert actor.load_zone_profile(other)
assert replacements[names[1]].mesh.get_path_name() in fixture_paths()
assert actor.get_editor_property('ground_cover_instance_count')>0
assert actor.get_editor_property('ground_cover_tint')==ue.LinearColor(1,1,1,1)
actor.set_editor_property('enable_enhancement',False);actor.rebuild_zone()
assert list(fixture_paths())==[original.get_path_name()]
assert actor.get_editor_property('ground_cover_instance_count')==0
actors.destroy_actor(actor)

options=ue.AssetRegistryDependencyOptions(include_soft_package_references=True,include_hard_package_references=True)
registry=ue.AssetRegistryHelpers.get_asset_registry();registry.search_all_assets(True)
external=[]
for data in registry.get_assets_by_path('/Game/DAoC/Foliage',recursive=True):
    for dep in registry.get_dependencies(data.package_name,options):
        if str(dep).startswith('/Game/') and not str(dep).startswith('/Game/DAoC/'):
            external.append([str(data.package_name),str(dep)])
assert not external,external
report=dict(checks=['species defaults','unknown NIF preserved','spruce LOD0','generated grass',
                    'local NIF opt-out','empty ground cover override','per-zone tint',
                    'material receives zone tint','per-zone grass density','zone switching resets choices',
                    'classic originals','copied dependency graph'],
            externalReferences=external,replacementNifs=len(replacements))
(OUT/'verification.json').write_text(json.dumps(report,indent=2))
ue.log('DAOC_SHARED_FOLIAGE_VERIFIED '+str(len(report['checks'])))
