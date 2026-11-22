"""Refresh CamelotHills after fixing NIF row/column matrix composition."""
import json
from pathlib import Path
import unreal as ue
ROOT=Path(r'D:\CamelotCore\tests\build')
levels=ue.get_editor_subsystem(ue.LevelEditorSubsystem)
assert levels.load_level('/Game/CamelotHills')
actor=next(a for a in ue.get_editor_subsystem(ue.EditorActorSubsystem).get_all_level_actors() if isinstance(a,ue.DaocZoneActor))
actor.rebuild_zone()
assert actor.get_editor_property('visible_fixture_count')==1538
assert actor.get_editor_property('ground_cover_cull_distance')==2500
checks=[]
for name,expected_z in [('bpinea',(-18.55,1193.37)),('cotssign',(-14.83,89.38))]:
    mesh=ue.load_asset('/Game/DAoC/Nifs/SM_daoc_'+name)
    box=mesh.get_bounding_box()
    assert abs(box.min.z-expected_z[0])<.1 and abs(box.max.z-expected_z[1])<.1
    components=[c for c in actor.get_components_by_class(ue.InstancedStaticMeshComponent) if c.get_editor_property('static_mesh')==mesh]
    count=sum(c.get_instance_count() for c in components)
    assert count>0
    for component in components:
        for i in range(component.get_instance_count()):
            t=component.get_instance_transform(i,world_space=False)
            if isinstance(t,tuple):t=next(v for v in t if isinstance(v,ue.Transform))
            assert t.rotation.rotator().pitch==0 and t.rotation.rotator().roll==0
    checks.append({'mesh':name,'instances':count,'local_z_bounds':[box.min.z,box.max.z]})
modern=sum(c.get_instance_count() for c in actor.get_components_by_class(ue.InstancedStaticMeshComponent) if c.get_editor_property('static_mesh') and c.get_editor_property('static_mesh').get_path_name().startswith('/Game/BlackAlder/'))
assert modern==1047
cover=actor.get_editor_property('ground_cover_instance_count')
assert 30000<cover<45000
actor.rebuild_zone()
assert actor.get_editor_property('ground_cover_instance_count')==cover
ue.DaocTerrainTexturesCommandlet.finish_asset_compilation()
assert levels.save_current_level()
report={'fixtures':1538,'modern_trees':modern,'ground_cover':cover,'models':checks}
(ROOT/'nif-transform-report.json').write_text(json.dumps(report,indent=2))
ue.log('DAOC_NIF_TRANSFORM_PASSED '+json.dumps(report))
