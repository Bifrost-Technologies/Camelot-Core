"""Reload saved enhancements, check geometry/placement, and capture a preview."""
import json
from pathlib import Path
import unreal as ue

ROOT = Path(r"D:\CamelotCore\tests\build")
levels = ue.get_editor_subsystem(ue.LevelEditorSubsystem)
assert levels.load_level("/Game/CamelotHills")
actors = ue.get_editor_subsystem(ue.EditorActorSubsystem)
all_actors = actors.get_all_level_actors()
report = []
for actor in all_actors:
    if not isinstance(actor,ue.DaocZoneActor): continue
    assert actor.get_editor_property("enable_enhancement")
    actor.rebuild_zone()
    count = actor.get_editor_property("ground_cover_instance_count")
    assert count > 1000
    replacements = 0
    zone = Path(actor.get_editor_property("zone_export_directory")).name.replace("zone","")
    source_mask = json.loads((ROOT/("enhancement"+zone)/"ground-cover.json").read_text())
    mask, width = source_mask["samples"], source_mask["width"]
    zone_size_x = (actor.get_editor_property("terrain_width")-1)*actor.get_editor_property("world_units_per_daoc_unit")
    zone_size_y = (actor.get_editor_property("terrain_height")-1)*actor.get_editor_property("world_units_per_daoc_unit")
    checked_grass = 0
    for component in actor.get_components_by_class(ue.InstancedStaticMeshComponent):
        tags = [str(t) for t in component.get_editor_property("component_tags")]
        if "DAoCGroundCover" in tags:
            for index in range(0,component.get_instance_count(),25):
                transform = component.get_instance_transform(index,world_space=False)
                if isinstance(transform,tuple): transform = next(t for t in transform if isinstance(t,ue.Transform))
                point = transform.translation
                mx = min(width-1,int(point.x/zone_size_x*width))
                my = min(width-1,int(point.y/zone_size_y*width))
                assert 0 <= mx < width and 0 <= my < width
                assert mask[my*width+mx] >= 184, "Grass placed outside its cleared terrain mask"
                checked_grass += 1
        if "DAoCGeneratedFixture" not in tags: continue
        mesh = component.get_editor_property("static_mesh")
        if mesh.get_path_name().startswith("/Game/BlackAlder/"):
            replacements += component.get_instance_count()
    assert replacements > 0
    report.append({"actor":actor.get_actor_label(),"grass":count,"grass_samples_checked":checked_grass,"modern_trees":replacements,
        "fixtures":actor.get_editor_property("visible_fixture_count")})

world = ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world()
start = next((a for a in all_actors if isinstance(a,ue.PlayerStart)),None)
# Find a ground-level camera beside the village tavern when there is no PlayerStart.
zone_actor = next(a for a in all_actors if isinstance(a,ue.DaocZoneActor))
placement = next((p for p in zone_actor.get_editor_property("placements") if str(p.nif_name).lower()=="btavern"),None)
location = start.get_actor_location() if start else ue.Vector(10000,10000,3000)
rotation = start.get_actor_rotation() if start else ue.Rotator(pitch=-8,yaw=0,roll=0)
if not start and placement:
    factor = zone_actor.get_editor_property("world_units_per_daoc_unit")*255/65536
    origin = zone_actor.get_actor_location()
    location = ue.Vector(origin.x+placement.game_position.x*factor-700,
        origin.y+placement.game_position.y*factor-900,origin.z+placement.game_position.z*factor+180)
    rotation = ue.Rotator(pitch=-3,yaw=45,roll=0)
ue.log("DAOC_CAPTURE_CAMERA " + str(location) + " " + str(rotation))
location.z += 100
capture_actor = actors.spawn_actor_from_class(ue.SceneCapture2D,location,rotation)
capture = capture_actor.get_component_by_class(ue.SceneCaptureComponent2D)
target = ue.RenderingLibrary.create_render_target2d(world,1280,720,ue.TextureRenderTargetFormat.RTF_RGBA8)
capture.set_editor_property("texture_target",target)
capture.set_editor_property("capture_source",ue.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
capture.set_editor_property("capture_every_frame",False)
capture.set_editor_property("fov_angle",80.0)
settings = capture.get_editor_property("post_process_settings")
settings.set_editor_property("override_auto_exposure_method",True)
settings.set_editor_property("auto_exposure_method",ue.AutoExposureMethod.AEM_MANUAL)
settings.set_editor_property("override_auto_exposure_apply_physical_camera_exposure",True)
settings.set_editor_property("auto_exposure_apply_physical_camera_exposure",False)
settings.set_editor_property("override_auto_exposure_bias",True)
settings.set_editor_property("auto_exposure_bias",0.0)
capture.set_editor_property("post_process_settings",settings)
capture.set_editor_property("post_process_blend_weight",1.0)
ue.DaocTerrainTexturesCommandlet.finish_asset_compilation()
capture.capture_scene()
ue.RenderingLibrary.export_render_target(world,target,str(ROOT),"enhancement-preview.png")
actors.destroy_actor(capture_actor)
(ROOT/"enhancement-reload-report.json").write_text(json.dumps(report,indent=2))
ue.log("DAOC_ENHANCEMENT_RELOAD_PASSED " + json.dumps(report))
