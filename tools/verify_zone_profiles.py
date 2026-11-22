"""Reload the shared level and exercise prepared zones without export-file access."""
import json
from pathlib import Path
import unreal as ue
root=Path(r'D:\CamelotCore\tests\build')
levels=ue.get_editor_subsystem(ue.LevelEditorSubsystem)
assert levels.load_level('/Game/DAoC/Maps/DAoCWorld')
actors=ue.get_editor_subsystem(ue.EditorActorSubsystem)
zone=next(a for a in actors.get_all_level_actors() if isinstance(a,ue.DaocZoneActor))
assert len(zone.get_editor_property('zone_profiles'))==2
profiles=list(zone.get_editor_property('zone_profiles'))
report=[]
for p in profiles:
    directory=p.get_editor_property('export_directory')
    # Loading a prepared profile must not depend on the original PCX/CSV path.
    p.set_editor_property('export_directory','Z:/UnavailableOriginalExports/zone'+str(p.get_editor_property('zone_id')))
    assert zone.load_zone_profile(p)
    assert not zone.get_editor_property('missing_fixture_meshes')
    report.append({'zone':p.get_editor_property('zone_id'),'fixtures':zone.get_editor_property('visible_fixture_count'),'grass':zone.get_editor_property('ground_cover_instance_count'),'mappings':len(zone.get_editor_property('scenery_replacements'))})
    p.set_editor_property('export_directory',directory)
assert zone.load_zone_by_id(0)
invalid=ue.new_object(ue.DaocZoneProfile)
assert not zone.load_zone_profile(invalid)
assert zone.get_editor_property('zone_id')==0
assert zone.get_editor_property('visible_fixture_count')==1538
# Refreshing imported data must preserve customized appearance and mask data.
camelot=next(p for p in profiles if p.get_editor_property('zone_id')==0)
before=[(str(r.nif_name),r.mesh.get_path_name(),r.height_multiplier,r.width_multiplier) for r in camelot.get_editor_property('scenery_replacements')]
assert zone.capture_zone_profile(camelot,False)
after=[(str(r.nif_name),r.mesh.get_path_name(),r.height_multiplier,r.width_multiplier) for r in camelot.get_editor_property('scenery_replacements')]
assert before==after and camelot.get_editor_property('ground_cover_mask_width')==512
ue.DaocTerrainTexturesCommandlet.finish_asset_compilation()
(root/'zone-profile-reload-report.json').write_text(json.dumps(report,indent=2))
ue.log('DAOC_ZONE_PROFILE_RELOAD_PASSED '+json.dumps(report))
