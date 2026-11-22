"""Select rounder alder crowns and validate their height against DAoC meshes."""
import json
from pathlib import Path
import unreal as ue

ROOT=Path(r"D:\CamelotCore\tests\build")
levels=ue.get_editor_subsystem(ue.LevelEditorSubsystem)
assert levels.load_level("/Game/CamelotHills")
actors=ue.get_editor_subsystem(ue.EditorActorSubsystem)
actor=next(a for a in actors.get_all_level_actors() if isinstance(a,ue.DaocZoneActor))
actor.rebuild_zone()
grass=actor.get_editor_property("ground_cover_instance_count")
fixtures=actor.get_editor_property("visible_fixture_count")
profile=[("elm1","Field_02"),("elm2","Field_01"),("oak1","Field_05"),("bwillow","Field_03"),("bpinea","Field_04")]
replacements=[]
for name,variant in profile:
    replacement=ue.DaocSceneryReplacement()
    replacement.set_editor_property("nif_name",name)
    replacement.set_editor_property("mesh",ue.load_asset("/Game/BlackAlder/Geometry/SimpleWind/SM_BlackAlder_"+variant))
    replacement.set_editor_property("height_multiplier",.78)
    replacement.set_editor_property("width_multiplier",1.0)
    replacements.append(replacement)
actor.set_editor_property("scenery_replacements",replacements)
ue.DaocTerrainTexturesCommandlet.finish_asset_compilation()
actor.rebuild_zone()
assert actor.get_editor_property("ground_cover_instance_count")==grass
assert actor.get_editor_property("visible_fixture_count")==fixtures
placements=actor.get_editor_property("placements")
factor=actor.get_editor_property("world_units_per_daoc_unit")*255/65536
trees=0
report=[]
for name,variant in profile:
    original=ue.load_asset("/Game/DAoC/Nifs/SM_daoc_"+name)
    original_height=original.get_bounds().box_extent.z*2
    expected=sorted(p.geometry_scale*factor*original_height*.78 for p in placements if str(p.nif_name).lower()==name)
    component=next(c for c in actor.get_components_by_class(ue.InstancedStaticMeshComponent)
        if c.get_editor_property("static_mesh") and c.get_editor_property("static_mesh").get_name()=="SM_BlackAlder_"+variant)
    mesh=component.get_editor_property("static_mesh")
    actual=[]
    for index in range(component.get_instance_count()):
        transform=component.get_instance_transform(index,world_space=False)
        if isinstance(transform,tuple): transform=next(t for t in transform if isinstance(t,ue.Transform))
        actual.append(abs(transform.scale3d.z)*mesh.get_bounds().box_extent.z*2)
    actual.sort()
    assert len(actual)==len(expected)
    assert all(abs(a-e)<max(1,e*.002) for a,e in zip(actual,expected)),"Tree height does not match its intended source-relative size"
    for slot in range(len(mesh.get_editor_property("static_materials"))):
        material=component.get_material(slot)
        assert isinstance(material,ue.MaterialInstanceDynamic)
        assert material.get_scalar_parameter_value("Wind Animation Strength")==0
    trees+=len(actual)
    report.append({"nif":name,"variant":variant,"instances":len(actual),"height_multiplier":.78,
        "height_cm_range":[min(actual),max(actual)]})
assert trees==1380
assert levels.save_current_level()
(ROOT/"broadleaf-shape-report.json").write_text(json.dumps(report,indent=2))
ue.log("DAOC_BROADLEAF_FIT_PASSED "+json.dumps(report))
