import unreal as ue,json
from pathlib import Path
changes={(x['model'],x['figure']):x['mesh'] for x in json.loads(Path('D:/CamelotCore/tests/build/equipment-review/fallbacks.json').read_text())}
c=ue.load_asset('/Game/DAoC/Equipment/DA_EquipmentCatalog');items=c.get_editor_property('items');count=0
for item in items:
 path=changes.get((item.get_editor_property('model'),item.get_editor_property('figure')))
 if path:
  mesh=ue.load_asset(path);assert mesh,path
  item.set_editor_property('mesh',mesh);count+=1
c.set_editor_property('items',items)
assert ue.get_editor_subsystem(ue.EditorAssetSubsystem).save_loaded_asset(c,only_if_is_dirty=False)
ue.log('HELMET_FALLBACKS_UPDATED '+str(count))
