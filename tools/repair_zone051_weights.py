import sys
from pathlib import Path
import unreal as ue
sys.path.insert(0,str(Path(__file__).parent))
from import_zone_masks import attach_masks
editor=ue.get_editor_subsystem(ue.EditorAssetSubsystem)
for path in ('/Game/DAoC/ClassicZones/DA_ClassicZone051','/Game/DAoC/ZoneProfiles/DA_Zone051'):
    if not editor.does_asset_exist(path):continue
    profile=ue.load_asset(path)
    assert profile.get_editor_property('zone_id')==51
    assert attach_masks(profile,r'D:\DAoCMigration\zones\zone051')
    ue.log('ZONE051_WEIGHTS_SAVED '+profile.get_path_name())
