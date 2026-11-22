"""Apply and validate shorter ground cover, retaining deterministic taller patches."""
import json
from pathlib import Path
import unreal as ue
ROOT=Path(r'D:\CamelotCore\tests\build')
levels=ue.get_editor_subsystem(ue.LevelEditorSubsystem)
actors=ue.get_editor_subsystem(ue.EditorActorSubsystem)
editor=ue.get_editor_subsystem(ue.EditorAssetSubsystem)
settings={'ground_cover_scale_multiplier':.5,'ground_cover_tall_scale_multiplier':.8,'ground_cover_tall_patch_chance':.12}
profile=ue.load_asset('/Game/DAoC/ZoneProfiles/DA_Zone000_CamelotHills')
assert profile
for name,value in settings.items():profile.set_editor_property(name,value)
assert editor.save_loaded_asset(profile,only_if_is_dirty=False)
reports=[]
for level in ('/Game/CamelotHills','/Game/DAoC/Maps/DAoCWorld'):
    assert levels.load_level(level)
    for actor in actors.get_all_level_actors():
        if not isinstance(actor,ue.DaocZoneActor):continue
        if not actor.get_editor_property('ground_cover_meshes'):continue
        before=actor.get_editor_property('ground_cover_instance_count')
        fixtures=actor.get_editor_property('visible_fixture_count')
        for name,value in settings.items():actor.set_editor_property(name,value)
        actor.rebuild_zone()
        ue.DaocTerrainTexturesCommandlet.finish_asset_compilation()
        assert actor.get_editor_property('ground_cover_instance_count')==before
        assert actor.get_editor_property('visible_fixture_count')==fixtures
        scales=[]; snapshots=[]; components=[]
        def signature(mesh,t):
            return (mesh,round(t.translation.x,3),round(t.translation.y,3),round(t.translation.z,3),round(t.scale3d.z,6))
        for c in actor.get_components_by_class(ue.HierarchicalInstancedStaticMeshComponent):
            if 'DAoCGroundCover' not in [str(t) for t in c.get_editor_property('component_tags')]:continue
            components.append(c)
            mesh=c.get_editor_property("static_mesh").get_path_name()
            for i in range(c.get_instance_count()):
                t=c.get_instance_transform(i,world_space=False)
                scales.append(t.scale3d.z)
                snapshots.append(signature(mesh,t))
        assert scales and min(scales)>=.325-.0001 and max(scales)<=.84+.0001
        tall=sum(v>.525 for v in scales)/len(scales)
        assert .04<tall<.25,tall
        actor.rebuild_zone()
        ue.DaocTerrainTexturesCommandlet.finish_asset_compilation()
        rebuilt=[]
        for c in actor.get_components_by_class(ue.HierarchicalInstancedStaticMeshComponent):
            if 'DAoCGroundCover' not in [str(t) for t in c.get_editor_property('component_tags')]:continue
            mesh=c.get_editor_property('static_mesh').get_path_name()
            for i in range(c.get_instance_count()):rebuilt.append(signature(mesh,c.get_instance_transform(i,world_space=False)))
        # Multiple groups can use the same mesh; compare placements, not component order.
        assert sorted(snapshots)==sorted(rebuilt)
        reports.append({'level':level,'instances':len(scales),'fixtures':fixtures,'scale_min':min(scales),'scale_max':max(scales),'taller_fraction':tall,'repeatable':True})
    ue.DaocTerrainTexturesCommandlet.finish_asset_compilation()
    assert levels.save_current_level()
# Reload saved assets to verify persisted settings and profile application.
for level in ('/Game/CamelotHills','/Game/DAoC/Maps/DAoCWorld'):
    assert levels.load_level(level)
    for actor in actors.get_all_level_actors():
        if isinstance(actor,ue.DaocZoneActor) and actor.get_editor_property('ground_cover_meshes'):
            actor.rebuild_zone()
            for name,value in settings.items():assert abs(actor.get_editor_property(name)-value)<.00001
(ROOT/'grass-size-report.json').write_text(json.dumps({'settings':settings,'maps':reports},indent=2))
ue.log('DAOC_GRASS_SIZE_PASSED '+json.dumps(reports))
