"""Verify the repaired profile and actual terrain material in a fresh editor."""
import json
from pathlib import Path
import unreal as ue
profile=ue.load_asset('/Game/DAoC/ClassicZones/DA_ClassicZone105');assert profile
texture=profile.get_editor_property('terrain_diffuse_texture');assert texture,'Atlas not persisted'
assert texture.get_path_name()=='/Game/DAoC/ZoneTextures/T_ClassicTerrain105.T_ClassicTerrain105'
assert profile.get_editor_property('terrain_roughness')==1.
assert ue.get_editor_subsystem(ue.LevelEditorSubsystem).load_level('/Game/DAoC/Maps/DAoCLogin')
actors=ue.get_editor_subsystem(ue.EditorActorSubsystem)
zone=actors.spawn_actor_from_class(ue.DaocZoneActor,ue.Vector(0,0,0))
assert zone.load_zone_profile(profile),'Profile failed to render'
terrain=zone.get_component_by_class(ue.ProceduralMeshComponent)
material=terrain.get_material(0);assert material
assert material.get_texture_parameter_value('ZoneDiffuse')==texture
assert material.get_scalar_parameter_value('ZoneRoughness')==1.
out=Path(__file__).resolve().parents[1]/'tests/build/terrain-repair'
(out/'myrkwood-validation.json').write_text(json.dumps({'passed':True,'zone':105,
    'atlas':texture.get_path_name(),'roughness':1.,'material':material.get_name()},indent=2))
ue.log('MYRKWOOD_TERRAIN_VALIDATION_PASSED')
