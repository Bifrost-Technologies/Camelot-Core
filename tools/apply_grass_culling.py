"""Apply or reload-check close-range grass culling in CamelotHills."""
import json
import sys
from pathlib import Path
import unreal as ue
sys.path.insert(0,str(Path(__file__).parent))
from prepare_grass_culling import prepare_grass
ROOT=Path(r'D:\CamelotCore\tests\build')
verify='--verify' in sys.argv
levels=ue.get_editor_subsystem(ue.LevelEditorSubsystem)
assert levels.load_level('/Game/CamelotHills')
actor=next(a for a in ue.get_editor_subsystem(ue.EditorActorSubsystem).get_all_level_actors() if isinstance(a,ue.DaocZoneActor))
if not verify:
    actor.set_editor_property('ground_cover_meshes',prepare_grass())
    actor.set_editor_property('ground_cover_cull_distance',2500.)
    actor.rebuild_zone()
assert actor.get_editor_property('ground_cover_cull_distance')==2500
assert 30000<actor.get_editor_property('ground_cover_instance_count')<45000
assert actor.get_editor_property('visible_fixture_count')==1538
report=[]
for component in actor.get_components_by_class(ue.HierarchicalInstancedStaticMeshComponent):
    if 'DAoCGroundCover' not in [str(t) for t in component.get_editor_property('component_tags')]: continue
    assert component.get_editor_property('forced_lod_model')==1
    assert component.get_editor_property('instance_start_cull_distance')==1750
    assert component.get_editor_property('instance_end_cull_distance')==2500
    mesh=component.get_editor_property('static_mesh')
    assert mesh.get_path_name().startswith('/Game/DAoC/Enhanced/Grass/')
    # UE 5.6's HISM renderer treats ForcedLodModel=1 as LOD index 1.
    # Confirm that both close-detail LODs use atlas geometry, not billboards.
    slots=mesh.get_editor_property('static_materials')
    mesh_editor=ue.get_editor_subsystem(ue.StaticMeshEditorSubsystem) or ue.new_object(ue.StaticMeshEditorSubsystem)
    for lod in (0,1):
        for section in range(mesh.get_num_sections(lod)):
            index=mesh_editor.get_lod_material_slot(mesh,lod,section)
            assert index>=0
            assert 'Billboard' not in slots[index].material_interface.get_name()
    for slot in mesh.get_editor_property('static_materials'):
        material=slot.material_interface
        while isinstance(material,ue.MaterialInstanceConstant):
            assert material.get_path_name().startswith('/Game/DAoC/Enhanced/Grass/'),material.get_path_name()
            material=material.get_editor_property('parent')
        mask=ue.MaterialEditingLibrary.get_material_property_input_node(material,ue.MaterialProperty.MP_OPACITY_MASK)
        assert isinstance(mask,ue.MaterialExpressionMultiply)
        inputs=ue.MaterialEditingLibrary.get_inputs_for_material_expression(material,mask)
        assert any(isinstance(node,ue.MaterialExpressionPerInstanceFadeAmount) for node in inputs)
    report.append({'mesh':mesh.get_name(),'instances':component.get_instance_count(),'fade_start_cm':1750,'cull_end_cm':2500,'forced_lod':1})
assert len(report)==3
ue.DaocTerrainTexturesCommandlet.finish_asset_compilation()
if not verify: assert levels.save_current_level()
(ROOT/'grass-culling-report.json').write_text(json.dumps(report,indent=2))
ue.log('DAOC_GRASS_CULL_PASSED '+json.dumps(report))
