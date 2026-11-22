"""Repair stale imported data in the authored Mularn profile, retaining appearance settings."""
import unreal as u,json
from pathlib import Path
ed=u.get_editor_subsystem(u.EditorAssetSubsystem)
source=u.load_asset('/Game/DAoC/ClassicZones/DA_ClassicZone100');target=u.load_asset('/Game/DAoC/ZoneProfiles/DA_Zone100');assert source and target
backup='/Game/DAoC/Backups/DA_Zone100_BeforeDataRepair'
if not ed.does_asset_exist(backup):assert ed.duplicate_asset('/Game/DAoC/ZoneProfiles/DA_Zone100',backup)
fields=['terrain_width','terrain_height','terrain_height_samples','terrain_diffuse_texture','imported_nifs','placements','required_nif_names','has_terrain']
levels=u.get_editor_subsystem(u.LevelEditorSubsystem);assert levels.load_level('/Game/DAoC/Maps/DAoCLogin')
actors=u.get_editor_subsystem(u.EditorActorSubsystem);temp=actors.spawn_actor_from_class(u.DaocZoneActor,u.Vector(0,0,0))
assert temp.load_zone_profile(source)
assert temp.capture_zone_profile(target,False)
actors.destroy_actor(temp)
width=256;samples=list((Path(__file__).resolve().parents[1]/'tests/build/shared-foliage/masks/100/grass.bin').read_bytes())
assert u.DaocTerrainTexturesCommandlet.set_profile_ground_cover_mask(target,width,samples)
assert ed.save_loaded_asset(target,False)
assert list(target.get_editor_property('terrain_height_samples'))==list(source.get_editor_property('terrain_height_samples'))
r=u.AssetRegistryHelpers.get_asset_registry();r.search_all_assets(True);checks=[]
for d in r.get_assets_by_path('/Game/DAoC/ZoneProfiles',recursive=True):
 if str(d.asset_class_path.asset_name)!='DaocZoneProfile':continue
 p=d.get_asset();z=p.get_editor_property('zone_id');s=u.load_asset(f'/Game/DAoC/ClassicZones/DA_ClassicZone{z:03d}')
 if s:checks.append(dict(profile=str(d.package_name),zone=z,heightsMatch=list(p.get_editor_property('terrain_height_samples'))==list(s.get_editor_property('terrain_height_samples'))))
(Path(__file__).resolve().parents[1]/'artifacts/current-fixes/profile-repair.json').write_text(json.dumps(dict(backup=backup,repaired='/Game/DAoC/ZoneProfiles/DA_Zone100',checks=checks),indent=2))
u.log('MULARN_PROFILE_REPAIRED')
