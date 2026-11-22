"""Refresh enhanced layer masks and compile terrain shaders; no test suite is run."""
import json
from pathlib import Path
import unreal as ue
OUT=Path(__file__).resolve().parents[1]/'artifacts/terrain-quality'
r=json.loads((OUT/'manifest.json').read_text());editor=ue.get_editor_subsystem(ue.EditorAssetSubsystem)
tools=ue.AssetToolsHelpers.get_asset_tools();registry=ue.AssetRegistryHelpers.get_asset_registry();registry.search_all_assets(True)
for z in r['zones']:
    target=f'/Game/DAoC/Terrain/Masks/T_EnhancedZone{z["id"]:03d}'
    if not editor.does_asset_exist(target):continue
    task=ue.AssetImportTask()
    for k,v in dict(filename=z['enhancedWeights'],destination_path='/Game/DAoC/Terrain/Masks',destination_name=target.rsplit('/',1)[1],automated=True,replace_existing=True,save=False).items():task.set_editor_property(k,v)
    tools.import_asset_tasks([task]);t=ue.load_asset(target);t.set_editor_property('srgb',False);t.set_editor_property('compression_settings',ue.TextureCompressionSettings.TC_MASKS)
    t.set_editor_property('address_x',ue.TextureAddress.TA_CLAMP);t.set_editor_property('address_y',ue.TextureAddress.TA_CLAMP)
    if not editor.save_loaded_asset(t,False):raise RuntimeError(target)
# This material uses regular shared samplers; copied pack textures may have VT enabled.
for data in registry.get_assets_by_path('/Game/DAoC/Terrain',recursive=True):
    if str(data.asset_class_path.asset_name)=='Texture2D':
        t=data.get_asset()
        if t.get_editor_property('virtual_texture_streaming'):
            t.set_editor_property('virtual_texture_streaming',False)
            if not editor.save_loaded_asset(t,False):raise RuntimeError(t.get_path_name())
materials=[]
for data in registry.get_assets_by_path('/Game/DAoC/Terrain',recursive=True):
    if str(data.asset_class_path.asset_name)=='Material':materials.append(data.get_asset())
ue.DaocTerrainTexturesCommandlet.finish_asset_compilation()
options=ue.AssetRegistryDependencyOptions(include_soft_package_references=True,include_hard_package_references=True)
external=[]
for data in registry.get_assets_by_path('/Game/DAoC/Terrain',recursive=True):
    for dep in registry.get_dependencies(data.package_name,options):
        if str(dep).startswith('/Game/') and not str(dep).startswith('/Game/DAoC/'):
            external.append(dict(asset=str(data.package_name),dependency=str(dep)))
if external:raise RuntimeError('External terrain dependencies '+str(external))
(OUT/'asset-audit.json').write_text(json.dumps(dict(materials=len(materials),externalReferences=external,compiled="-nullrhi" not in ue.SystemLibrary.get_command_line().lower()),indent=2))
ue.log('TERRAIN_ASSET_AUDIT_COMPLETE '+str(len(materials)))
