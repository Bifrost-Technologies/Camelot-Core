"""Create a separate preview map for imported skeletal model 14. No zone map edits."""
import unreal as ue
levels=ue.get_editor_subsystem(ue.LevelEditorSubsystem)
actors=ue.get_editor_subsystem(ue.EditorActorSubsystem)
assets=ue.get_editor_subsystem(ue.EditorAssetSubsystem)
mesh=ue.load_asset('/Game/DAoC/Characters/SK_daoc_14')
assert mesh and mesh.get_editor_property('skeleton')
path='/Game/DAoC/Maps/DAoCCharacterPreview'
if not assets.does_asset_exist(path):
    assert levels.new_level(path)
    figure=actors.spawn_actor_from_class(ue.SkeletalMeshActor,ue.Vector(0,0,0))
    figure.set_actor_label('DAoC Briton Male — Skeletal Reference Pose')
    component=figure.get_component_by_class(ue.SkeletalMeshComponent)
    component.set_skeletal_mesh_asset(mesh)
    ground=actors.spawn_actor_from_class(ue.StaticMeshActor,ue.Vector(0,0,-5))
    ground.static_mesh_component.set_static_mesh(ue.load_asset('/Engine/BasicShapes/Cube'))
    ground.set_actor_scale3d(ue.Vector(15,15,0.1))
    light=actors.spawn_actor_from_class(ue.DirectionalLight,ue.Vector(0,0,300),ue.Rotator(-35,-45,0))
    light.get_component_by_class(ue.DirectionalLightComponent).set_editor_property('intensity',20000.0)
    sky=actors.spawn_actor_from_class(ue.SkyLight,ue.Vector(0,0,300))
    sky.light_component.set_editor_property('intensity',0.7)
    ue.get_editor_subsystem(ue.UnrealEditorSubsystem).set_level_viewport_camera_info(ue.Vector(300,-350,150),ue.Rotator(-7,131,0))
    assert levels.save_current_level()
else:
    assert levels.load_level(path)
    for actor in actors.get_all_level_actors():
        if isinstance(actor,ue.DirectionalLight):
            actor.get_component_by_class(ue.DirectionalLightComponent).set_editor_property('intensity',20000.0)
    assert levels.save_current_level()
ue.get_editor_subsystem(ue.UnrealEditorSubsystem).set_level_viewport_camera_info(ue.Vector(250,350,110),ue.Rotator(pitch=-3,yaw=-125.54,roll=0))
ue.DaocTerrainTexturesCommandlet.finish_asset_compilation()
ue.log('DAOC_CHARACTER_PREVIEW_READY '+path)

