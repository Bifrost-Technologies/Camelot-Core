import unreal as ue,json
from pathlib import Path
levels=ue.get_editor_subsystem(ue.LevelEditorSubsystem)
actors=ue.get_editor_subsystem(ue.EditorActorSubsystem)
assert levels.load_level('/Game/DAoC/Maps/DAoCCharacterPreview')
for actor in actors.get_all_level_actors():
 if isinstance(actor,(ue.SkeletalMeshActor,ue.DaocPlayerCharacter)):actors.destroy_actor(actor)
catalog=ue.load_asset('/Game/DAoC/Effects/DA_Effects');assert catalog
world=ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world()
ue.SystemLibrary.execute_console_command(world,'r.EyeAdaptationQuality 0')
for actor in actors.get_all_level_actors():
 if isinstance(actor,ue.DirectionalLight):actor.light_component.set_editor_property('intensity',10.0)

effects=catalog.get_editor_property('effects')
components=[]
for i,fx in enumerate([4,7,33]):
 entry=effects[fx];system=entry.get_editor_property('system')
 c=ue.NiagaraFunctionLibrary.spawn_system_at_location(world,system,ue.Vector(i*250,0,90),ue.Rotator(),ue.Vector(1,1,1),False,True,ue.NCPoolMethod.NONE,False)
 assert c,fx
 c.set_force_solo(True)
 components.append(c)
ue.DaocTerrainTexturesCommandlet.finish_asset_compilation()
for c in components:
 c.activate(True)
capture=actors.spawn_actor_from_class(ue.SceneCapture2D,ue.Vector(250,650,180),ue.Rotator(pitch=-7,yaw=-90,roll=0))
component=capture.get_component_by_class(ue.SceneCaptureComponent2D)
target=ue.RenderingLibrary.create_render_target2d(world,1400,800,ue.TextureRenderTargetFormat.RTF_RGBA8)
component.set_editor_property('texture_target',target);component.set_editor_property('capture_source',ue.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
component.set_editor_property('fov_angle',70.0);component.set_editor_property('capture_every_frame',False)
ticks=0
handle=None
def finish(dt):
 global ticks
 ticks+=1
 for c in components:c.advance_simulation(1,1.0/60.0)
 if ticks<12:return
 ue.unregister_slate_post_tick_callback(handle)
 component.capture_scene();ue.DaocTerrainTexturesCommandlet.finish_asset_compilation()
 ue.RenderingLibrary.export_render_target(world,target,'D:/CamelotCore/tests/build/effects-review','effects-gallery.png')
 ue.log('DAOC_EFFECT_CAPTURE_COMPLETE active='+str([c.is_active() for c in components]))
 ue.SystemLibrary.quit_editor()
handle=ue.register_slate_post_tick_callback(finish)

