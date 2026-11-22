import unreal as u,json
from pathlib import Path
out=(Path(__file__).resolve().parents[1] / 'artifacts/current-fixes');out.mkdir(parents=True,exist_ok=True)
r=u.AssetRegistryHelpers.get_asset_registry();r.search_all_assets(True)
rows=[]
for root in ['/Game/DAoC/Terrain','/Game/DAoC/Foliage/Library/GrassLandscape','/Game/DAoC/Foliage/Library/PN_FoliageCollection','/Game/DAoC/ZoneProfiles','/Game/DAoC/ClassicZones']:
 for d in r.get_assets_by_path(root,recursive=True):
  name=str(d.package_name)
  if str(d.asset_class_path.asset_name)=='DaocZoneProfile':
   a=d.get_asset();z=a.get_editor_property('zone_id')
   if z in [0,1,100,200]:rows.append(dict(path=name,zone=z,export=a.get_editor_property('export_directory'),material=str(a.get_editor_property('enhanced_terrain_material')),cover=[m.get_path_name() for m in a.get_editor_property('ground_cover_meshes')],spacing=a.get_editor_property('ground_cover_spacing')))
  elif str(d.asset_class_path.asset_name)=='Texture2D' and any(s in name for s in ['ground_IV_albedo','ground_II_albedo','Wake_Soil_01_Albedo']):
   a=d.get_asset();task=u.AssetExportTask();task.object=a;task.filename=str(out/(a.get_name()+'.tga'));task.automated=True;task.prompt=False;task.exporter=u.TextureExporterTGA();u.Exporter.run_asset_export_task(task);rows.append(dict(texture=name))
(out/'inspection.json').write_text(json.dumps(rows,indent=2));u.log('CURRENT_FIX_INSPECTION_COMPLETE')
