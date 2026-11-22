import json
from pathlib import Path
import unreal as ue

levels = ue.get_editor_subsystem(ue.LevelEditorSubsystem)
assert levels.load_level("/Game/CamelotHills")
actors = ue.get_editor_subsystem(ue.EditorActorSubsystem)
actor = next(a for a in actors.get_all_level_actors() if isinstance(a,ue.DaocZoneActor))
for replacement in actor.get_editor_property("scenery_replacements"):
    # Existing broadleaf profiles may have been tuned in the editor.
    assert .25 <= replacement.height_multiplier <= 2.0
    assert .25 <= replacement.width_multiplier <= 2.0
    assert "Field_" in replacement.mesh.get_name()
    if str(replacement.nif_name).lower()=="bpinea":
        assert replacement.mesh.get_name()=="SM_BlackAlder_Field_04"
        assert abs(replacement.height_multiplier-.78)<1e-6
baseline_grass = actor.get_editor_property("ground_cover_instance_count")
actor.rebuild_zone()
checked = 0
trees = 0
for component in actor.get_components_by_class(ue.InstancedStaticMeshComponent):
    mesh = component.get_editor_property("static_mesh")
    if not mesh or not mesh.get_path_name().startswith("/Game/BlackAlder/"): continue
    trees += component.get_instance_count()
    for index,slot in enumerate(mesh.get_editor_property("static_materials")):
        source = slot.material_interface
        if not source: continue
        material = component.get_material(index)
        assert isinstance(material,ue.MaterialInstanceDynamic)
        names = ue.MaterialEditingLibrary.get_scalar_parameter_names(source)
        for name in names:
            if str(name) in ("Wind Animation Strength","Wind Noise Strength","Additional Wind Animation Noise Strength",
                "Local Wind Strength 1","Local Wind Strength 2","Local Wind Strength 3","Local Wind Strength 4"):
                assert material.get_scalar_parameter_value(name) == 0.0
                checked += 1
        # Pack source materials retain their original animation settings.
        assert ue.MaterialEditingLibrary.get_material_instance_scalar_parameter_value(source,"Wind Animation Strength") > 0
assert trees == 1380 and checked > 0
assert actor.get_editor_property("visible_fixture_count") == 1538
assert actor.get_editor_property("ground_cover_instance_count") == baseline_grass
ue.DaocTerrainTexturesCommandlet.finish_asset_compilation()
report={"replacement_trees":trees,"zero_wind_parameters_checked":checked,
    "fixtures":actor.get_editor_property("visible_fixture_count"),"grass":baseline_grass}
Path(r"D:\CamelotCore\tests\build\tree-wind-fix-report.json").write_text(json.dumps(report,indent=2))
ue.log("DAOC_TREE_WIND_FIX_PASSED " + json.dumps(report))
