"""Compare the available Inconnu plate shoulder variants on the troll body."""
import json
from pathlib import Path
import unreal as ue
levels=ue.get_editor_subsystem(ue.LevelEditorSubsystem)
actors=ue.get_editor_subsystem(ue.EditorActorSubsystem)
assert levels.load_level('/Game/DAoC/Maps/DAoCCharacterPreview')
for actor in actors.get_all_level_actors():
    if isinstance(actor,(ue.SkeletalMeshActor,ue.DaocPlayerCharacter)):actors.destroy_actor(actor)
catalog=ue.load_asset('/Game/DAoC/Equipment/DA_EquipmentCatalog');assert catalog
report=[]
for index,extension in enumerate((2,3)):
    actor=actors.spawn_actor_from_class(ue.DaocPlayerCharacter,ue.Vector(index*140,0,0))
    body=actor.get_component_by_class(ue.SkeletalMeshComponent)
    body.set_skeletal_mesh_asset(ue.load_asset('/Game/DAoC/Characters/SK_daoc_137'))
    body.set_relative_location(ue.Vector(0,0,0),False,False)
    body.set_relative_rotation(ue.Rotator(0,0,0),False,False)
    body.set_relative_scale3d(ue.Vector(1,1,1));body.set_forced_lod(1)
    body.set_update_animation_in_editor(True)
    body.play_animation(ue.load_asset('/Game/DAoC/Animations/A_daoc_137_Idle'),True)
    appearance=ue.DaocCharacterAppearance(model=137,equipment_known=True,equipment=[
        ue.DaocEquipmentAppearance(slot=slot,model=model,extension=extension)
        for slot,model in ((25,2787),(27,2788),(28,2789),(23,2791),(22,2792))])
    renderer=actor.get_component_by_class(ue.DaocEquipmentComponent)
    renderer.apply_appearance(body,catalog,appearance)
    ue.DaocAnimationsCommandlet.evaluate_preview_pose(body,.35)
    assert renderer.get_editor_property('armor_part_count')==5
    report.append({'extension':extension,'armorParts':renderer.get_editor_property('armor_part_count')})
world=ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world()
capture=actors.spawn_actor_from_class(ue.SceneCapture2D,ue.Vector(70,420,100),ue.Rotator(pitch=0,yaw=-90,roll=0))
component=capture.get_component_by_class(ue.SceneCaptureComponent2D)
target=ue.RenderingLibrary.create_render_target2d(world,1600,1200,ue.TextureRenderTargetFormat.RTF_RGBA8)
component.set_editor_property('texture_target',target)
component.set_editor_property('capture_source',ue.SceneCaptureSource.SCS_BASE_COLOR)
component.set_editor_property('fov_angle',42.0);component.set_editor_property('capture_every_frame',False)
ue.DaocTerrainTexturesCommandlet.finish_asset_compilation();component.capture_scene()
ue.DaocTerrainTexturesCommandlet.finish_asset_compilation()
ue.RenderingLibrary.export_render_target(world,target,ue.Paths.project_saved_dir(),'DAoCTrollArmor.png')
Path(__file__).resolve().parents[1].joinpath('tests/build/troll-armor/render-validation.json').write_text(json.dumps(report,indent=2))
ue.log('DAOC_TROLL_ARMOR_CAPTURE_COMPLETE '+json.dumps(report))
