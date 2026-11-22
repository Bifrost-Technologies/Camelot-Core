"""Create a dedicated frontend and empty runtime zone host; preserve authored maps."""
from pathlib import Path
import unreal as ue
editor=ue.get_editor_subsystem(ue.EditorAssetSubsystem)
levels=ue.get_editor_subsystem(ue.LevelEditorSubsystem)
actors=ue.get_editor_subsystem(ue.EditorActorSubsystem)
gameplay='/Game/DAoC/Maps/DAoCGameplay'
login='/Game/DAoC/Maps/DAoCLogin'
if not editor.does_asset_exist(gameplay):
    assert levels.load_level('/Game/DAoC/Maps/DAoCWorld')
    assert editor.duplicate_asset('/Game/DAoC/Maps/DAoCWorld',gameplay)
    assert levels.load_level(gameplay)
else:assert levels.load_level(gameplay)
assert ue.DaocTerrainTexturesCommandlet.clear_runtime_level_script(ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world())
old=[a for a in actors.get_all_level_actors() if isinstance(a,ue.DaocZoneActor)]
profiles=old[0].get_editor_property('zone_profiles') if old else []
for a in old:actors.destroy_actor(a)
zone=actors.spawn_actor_from_class(ue.DaocZoneActor,ue.Vector())
zone.set_actor_label('Runtime destination zone renderer')
zone.set_editor_property('client_asset_catalog',ue.load_asset('/Game/DAoC/Catalogs/DA_ClientAssets'))
zone.set_editor_property('zone_profiles',profiles)
zone.set_editor_property('auto_load_terrain_textures',False)
zone.set_editor_property('enable_enhancement',True)
ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world().get_world_settings().set_editor_property('default_game_mode',ue.DaocGameMode.static_class())
assert levels.save_current_level()
if editor.does_asset_exist(login):assert levels.load_level(login)
else:assert levels.new_level(login)
for a in actors.get_all_level_actors():
    if isinstance(a,(ue.DaocZoneActor,ue.DirectionalLight,ue.SkyLight,ue.SkyAtmosphere,ue.VolumetricCloud,ue.ExponentialHeightFog,ue.PlayerStart)):
        actors.destroy_actor(a)
start=actors.spawn_actor_from_class(ue.PlayerStart,ue.Vector(0,0,300))
ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world().get_world_settings().set_editor_property('default_game_mode',ue.DaocLoginGameMode.static_class())
assert levels.save_current_level()
enhanced=ue.load_asset('/Game/DAoC/UI/DA_EnhancedFrontend')
enhanced.set_editor_property('black_preview_stage',True)
assert editor.save_loaded_asset(enhanced,only_if_is_dirty=False)
material=ue.load_asset('/Game/DAoC/UI/M_LoginStage')
if not material:material=ue.AssetToolsHelpers.get_asset_tools().create_asset('M_LoginStage','/Game/DAoC/UI',ue.Material,ue.MaterialFactoryNew())
ue.MaterialEditingLibrary.delete_all_material_expressions(material)
color=ue.MaterialEditingLibrary.create_material_expression(material,ue.MaterialExpressionConstant3Vector,0,0)
color.set_editor_property('constant',ue.LinearColor(.008,.008,.008,1))
ue.MaterialEditingLibrary.connect_material_property(color,'',ue.MaterialProperty.MP_BASE_COLOR)
rough=ue.MaterialEditingLibrary.create_material_expression(material,ue.MaterialExpressionConstant,0,150)
rough.set_editor_property('r',.85)
ue.MaterialEditingLibrary.connect_material_property(rough,'',ue.MaterialProperty.MP_ROUGHNESS)
ue.MaterialEditingLibrary.recompile_material(material)
assert editor.save_loaded_asset(material,only_if_is_dirty=False)
ue.DaocTerrainTexturesCommandlet.finish_asset_compilation()
ue.log('DAOC_CLIENT_MAPS_READY login='+login+' gameplay='+gameplay)
