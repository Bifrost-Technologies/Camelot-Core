"""Create/refresh an outdoor profile from a job written by import_outdoor_zone.ps1."""
import json
import os
from pathlib import Path
import unreal as ue
job=json.loads(Path(os.environ['DAOC_ZONE_PROFILE_JOB']).read_text(encoding='utf-8-sig'))
editor=ue.get_editor_subsystem(ue.EditorAssetSubsystem)
actors=ue.get_editor_subsystem(ue.EditorActorSubsystem)
levels=ue.get_editor_subsystem(ue.LevelEditorSubsystem)
main='/Game/DAoC/Maps/DAoCWorld'
assert levels.load_level(main),'Create the shared DAoCWorld level first'
zone=next(a for a in actors.get_all_level_actors() if isinstance(a,ue.DaocZoneActor))
profile_path='/Game/DAoC/ZoneProfiles/DA_Zone'+job['zone_id']
registered=[p for p in zone.get_editor_property('zone_profiles') if p.get_editor_property('zone_id')==int(job['zone_id'])]
assert len(registered)<2,'Duplicate zone IDs in the shared level'
existing=bool(registered) or editor.does_asset_exist(profile_path)
if existing:
    profile=registered[0] if registered else ue.load_asset(profile_path)
else:
    factory=ue.DataAssetFactory()
    factory.set_editor_property('data_asset_class',ue.DaocZoneProfile)
    profile=ue.AssetToolsHelpers.get_asset_tools().create_asset('DA_Zone'+job['zone_id'],'/Game/DAoC/ZoneProfiles',ue.DaocZoneProfile,factory)
temp=actors.spawn_actor_from_class(ue.DaocZoneActor,ue.Vector(0,0,0))
assert temp.load_zone_export_from_directory(job['directory'])
assert temp.get_editor_property('terrain_diffuse_texture'),'Terrain atlas import failed'
assert temp.capture_zone_profile(profile,not existing),'Prepare all missing NIFs before capturing a profile'
if job.get('display_name'):profile.set_editor_property('display_name',job['display_name'])
ue.DaocTerrainTexturesCommandlet.finish_asset_compilation()
assert editor.save_loaded_asset(profile,only_if_is_dirty=False)
actors.destroy_actor(temp)
profiles=list(zone.get_editor_property('zone_profiles'))
# Replace registrations by ID to prevent ambiguous LoadZoneById lookups.
profiles=[p for p in profiles if p.get_editor_property('zone_id')!=profile.get_editor_property('zone_id')]
profiles.append(profile)
zone.set_editor_property('zone_profiles',profiles)
zone.rebuild_zone()
assert levels.save_current_level()
ue.log('DAOC_OUTDOOR_PROFILE_READY '+profile.get_path_name())
