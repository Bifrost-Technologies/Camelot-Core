import json
from pathlib import Path
import unreal as ue
paths=json.loads(Path('D:/DAoCMigration/troll-animation-repair.json').read_text())
for path in paths:
    assert ue.DaocAnimationsCommandlet.import_manifest(path,True),path
ue.DaocTerrainTexturesCommandlet.finish_asset_compilation()
ue.log('DAOC_TROLL_ANIMATION_REPAIR_COMPLETE '+str(len(paths)))
