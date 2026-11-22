import unreal as ue
levels=ue.get_editor_subsystem(ue.LevelEditorSubsystem)
assert levels.load_level('/Game/DAoC/Maps/DAoCCharacterPreview')
actors=ue.get_editor_subsystem(ue.EditorActorSubsystem)
world=ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world()
for actor in actors.get_all_level_actors():
    if isinstance(actor,ue.DirectionalLight):
        actor.get_component_by_class(ue.DirectionalLightComponent).set_editor_property('intensity',20000.0)
    if isinstance(actor,ue.SkeletalMeshActor):
        actor.get_component_by_class(ue.SkeletalMeshComponent).set_update_animation_in_editor(True)
capture=actors.spawn_actor_from_class(ue.SceneCapture2D,ue.Vector(250,350,110),ue.Rotator(pitch=-3,yaw=-125.54,roll=0))
component=capture.get_component_by_class(ue.SceneCaptureComponent2D)
target=ue.RenderingLibrary.create_render_target2d(world,720,720,ue.TextureRenderTargetFormat.RTF_RGBA8)
component.set_editor_property('texture_target',target)
component.set_editor_property('capture_source',ue.SceneCaptureSource.SCS_BASE_COLOR)
component.set_editor_property('fov_angle',32.0)
component.set_editor_property('capture_every_frame',False)
ue.DaocTerrainTexturesCommandlet.finish_asset_compilation()
component.capture_scene()
ue.DaocTerrainTexturesCommandlet.finish_asset_compilation()
ue.RenderingLibrary.export_render_target(world,target,ue.Paths.project_saved_dir(),'DAoCCharacterPreview.png')
ue.log('DAOC_CHARACTER_CAPTURE_COMPLETE')


