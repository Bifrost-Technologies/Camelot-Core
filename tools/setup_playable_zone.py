"""Enable player controls on outdoor levels; preserve their existing art and starts."""
import unreal as ue
import json
from pathlib import Path
actors=ue.get_editor_subsystem(ue.EditorActorSubsystem)
levels=ue.get_editor_subsystem(ue.LevelEditorSubsystem)
editor=ue.EditorAssetLibrary
report=[]
for path in ('/Game/CamelotHills','/Game/DAoC/Maps/DAoCWorld'):
    assert levels.load_level(path)
    settings=ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world().get_world_settings()
    settings.set_editor_property('default_game_mode',ue.DaocGameMode.static_class())
    zone=next(a for a in actors.get_all_level_actors() if isinstance(a,ue.DaocZoneActor))
    if not any(isinstance(a,ue.PlayerStart) for a in actors.get_all_level_actors()):
        # Existing Camelot Hills was authored for the editor's flying camera.
        actors.spawn_actor_from_class(ue.PlayerStart,ue.Vector(9900,19500,1800),ue.Rotator(yaw=0))
    zone.rebuild_zone()
    # The NIF export retains triangles but old assets have no walking collision.
    repaired=set()
    groups=[]
    for c in zone.get_components_by_class(ue.InstancedStaticMeshComponent):
        mesh=c.get_editor_property('static_mesh')
        if 'DAoCGeneratedFixture' not in [str(t) for t in c.get_editor_property('component_tags')]:continue
        if mesh.get_path_name().startswith('/Game/DAoC/Nifs/') and mesh.get_path_name() not in repaired:
            assert ue.DaocObjectsCommandlet.enable_walking_collision(mesh)
            assert editor.save_loaded_asset(mesh,only_if_is_dirty=False)
            repaired.add(mesh.get_path_name())
        groups.append({'mesh':mesh.get_path_name(),'instances':c.get_instance_count(),'hierarchical':isinstance(c,ue.HierarchicalInstancedStaticMeshComponent)})
    # Recreate physics states using the newly cooked collision.
    zone.rebuild_zone()
    ue.DaocTerrainTexturesCommandlet.finish_asset_compilation()
    assert levels.save_current_level()
    report.append({'map':path,'game_mode':settings.get_editor_property('default_game_mode').get_path_name(),
                   'fixture_count':zone.get_editor_property('visible_fixture_count'),'fixture_groups':groups,
                   'ground_cover_count':zone.get_editor_property('ground_cover_instance_count'),'collision_meshes':len(repaired)})
(Path(__file__).resolve().parents[1] / 'tests/build/playable-zone-report.json').write_text(json.dumps(report,indent=2))
ue.log('DAOC_PLAYABLE_ZONES_CONFIGURED')
