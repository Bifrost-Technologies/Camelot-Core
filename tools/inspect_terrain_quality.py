import unreal as ue,json
from pathlib import Path
out=Path(__file__).resolve().parents[1]/'artifacts/terrain-quality';out.mkdir(parents=True,exist_ok=True)
r=[]
for path in ['/Game/DAoC/ClassicZones/DA_ClassicZone105','/Game/DAoC/ZoneProfiles/DA_Zone001','/Game/PN_interactiveSpruceForest/Materials/MaterialInstances/ground/MI_GroundSummer']:
 a=ue.load_asset(path)
 if isinstance(a,ue.DaocZoneProfile):
  t=a.get_editor_property('terrain_diffuse_texture');r.append(dict(path=path,texture=t.get_path_name() if t else None,size=[t.blueprint_get_size_x(),t.blueprint_get_size_y()] if t else None,maxSize=t.get_editor_property('max_texture_size') if t else None,material=str(a.get_editor_property('original_terrain_material'))))
 elif isinstance(a,ue.MaterialInstanceConstant):
  r.append(dict(path=path,textures={str(n):str(ue.MaterialEditingLibrary.get_material_instance_texture_parameter_value(a,n)) for n in ue.MaterialEditingLibrary.get_texture_parameter_names(a)}))
(out/'inspection.json').write_text(json.dumps(r,indent=2));ue.log('TERRAIN_INSPECTION_COMPLETE')
