"""Render initialized armor/weapon combinations without modifying the outdoor maps."""
import json
from pathlib import Path
import unreal as ue
levels=ue.get_editor_subsystem(ue.LevelEditorSubsystem)
actors=ue.get_editor_subsystem(ue.EditorActorSubsystem)
assert levels.load_level('/Game/DAoC/Maps/DAoCCharacterPreview')
for actor in actors.get_all_level_actors():
    if isinstance(actor,(ue.SkeletalMeshActor,ue.DaocPlayerCharacter)):actors.destroy_actor(actor)
    if isinstance(actor,ue.DirectionalLight):
        actor.light_component.set_editor_property('intensity',10.0)
        actor.set_actor_rotation(ue.Rotator(pitch=-35,yaw=-90,roll=0),False)
catalog=ue.load_asset('/Game/DAoC/Equipment/DA_EquipmentCatalog');assert catalog
fill=actors.spawn_actor_from_class(ue.PointLight,ue.Vector(180,180,170))
fill.light_component.set_editor_property('intensity',15.0)
fill.light_component.set_editor_property('cast_shadows',False)
report=[]
for i,(model,chest,head,hood) in enumerate(((716,804,1290,False),(14,804,1290,False),(14,804,93,False),(479,804,2251,False))):
    actor=actors.spawn_actor_from_class(ue.DaocPlayerCharacter,ue.Vector(i*180,0,0))
    actor.set_actor_location(ue.Vector(i*180,0,0),False,False)
    body=actor.get_component_by_class(ue.SkeletalMeshComponent)
    body.set_skeletal_mesh_asset(ue.load_asset('/Game/DAoC/Characters/SK_daoc_'+str(model)))
    body.set_relative_location(ue.Vector(0,0,0),False,False)
    body.set_relative_rotation(ue.Rotator(0,0,0),False,False)
    body.set_relative_scale3d(ue.Vector(1,1,1))
    body.set_update_animation_in_editor(True)
    body.play_animation(ue.load_asset('/Game/DAoC/Animations/A_daoc_'+str(model)+'_Idle'),True)
    ue.DaocAnimationsCommandlet.evaluate_preview_pose(body,.35)
    equipment=[]
    for slot,item in ((25,chest),(27,140),(28,141),(22,142),(23,143),(21,head)):
        if not item:continue
        equipment.append(ue.DaocEquipmentAppearance(slot=slot,model=item))
    appearance=ue.DaocCharacterAppearance(model=model,equipment_known=True,right_weapon=0,left_weapon=1,hood_up=hood,equipment=equipment)
    renderer=actor.get_component_by_class(ue.DaocEquipmentComponent);renderer.apply_appearance(body,catalog,appearance)
    ue.DaocAnimationsCommandlet.evaluate_preview_pose(body,.35)
    report.append({'model':model,'chest':chest,'head':head,'armor':renderer.get_editor_property('armor_part_count'),'weapons':renderer.get_editor_property('weapon_count')})
world=ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world()
capture=actors.spawn_actor_from_class(ue.SceneCapture2D,ue.Vector(270,500,150),ue.Rotator(pitch=-7,yaw=-90,roll=0))
component=capture.get_component_by_class(ue.SceneCaptureComponent2D)
target=ue.RenderingLibrary.create_render_target2d(world,1600,900,ue.TextureRenderTargetFormat.RTF_RGBA8)
component.set_editor_property('texture_target',target);component.set_editor_property('capture_source',ue.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
component.set_editor_property('fov_angle',70.0);component.set_editor_property('capture_every_frame',False)
ue.DaocTerrainTexturesCommandlet.finish_asset_compilation();component.capture_scene();ue.DaocTerrainTexturesCommandlet.finish_asset_compilation()
ue.RenderingLibrary.export_render_target(world,target,ue.Paths.project_saved_dir(),'DAoCHelmetReview.png')
Path(__file__).resolve().parents[1].joinpath('tests/build/equipment-review/capture-report.json').write_text(json.dumps(report,indent=2))
ue.log('DAOC_EQUIPMENT_PREVIEW_COMPLETE '+json.dumps(report))
