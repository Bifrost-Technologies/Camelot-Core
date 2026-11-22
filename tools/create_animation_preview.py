"""Separate preview: original idle, walk, and run for player and creature models."""
import unreal as ue
levels=ue.get_editor_subsystem(ue.LevelEditorSubsystem)
actors=ue.get_editor_subsystem(ue.EditorActorSubsystem)
assets=ue.get_editor_subsystem(ue.EditorAssetSubsystem)
path='/Game/DAoC/Maps/DAoCAnimationPreview'
assert not assets.does_asset_exist(path), 'Preview already exists; preserve manual changes'
assert levels.new_level(path)
for row,model in enumerate((14,47)):
    mesh=ue.load_asset(f'/Game/DAoC/Characters/SK_daoc_{model}')
    assert mesh
    for column,action in enumerate(('Idle','Walk','Run')):
        clip=ue.load_asset(f'/Game/DAoC/Animations/A_daoc_{model}_{action}')
        assert clip
        actor=actors.spawn_actor_from_class(ue.SkeletalMeshActor,ue.Vector(column*220,row*220,0))
        actor.set_actor_label(f'DAoC model {model} — {action}')
        component=actor.get_component_by_class(ue.SkeletalMeshComponent)
        component.set_skeletal_mesh_asset(mesh)
        component.override_animation_data(clip,True,True,0.0,1.0)
        component.set_update_animation_in_editor(True)
ground=actors.spawn_actor_from_class(ue.StaticMeshActor,ue.Vector(220,110,-5))
ground.static_mesh_component.set_static_mesh(ue.load_asset('/Engine/BasicShapes/Cube'))
ground.set_actor_scale3d(ue.Vector(15,15,0.1))
light=actors.spawn_actor_from_class(ue.DirectionalLight,ue.Vector(0,0,300),ue.Rotator(pitch=-35,yaw=-120,roll=0))
light.light_component.set_editor_property('intensity',20000.0)
sky=actors.spawn_actor_from_class(ue.SkyLight,ue.Vector(0,0,300))
sky.light_component.set_editor_property('intensity',0.7)
ue.get_editor_subsystem(ue.UnrealEditorSubsystem).set_level_viewport_camera_info(ue.Vector(700,850,400),ue.Rotator(pitch=-20,yaw=-123,roll=0))
ue.DaocTerrainTexturesCommandlet.finish_asset_compilation()
assert levels.save_current_level()
ue.log('DAOC_ANIMATION_PREVIEW_READY '+path)
