"""Persist missing zone atlases and their profile references; retain biome colors."""
import json
from pathlib import Path
import unreal as ue
editor=ue.get_editor_subsystem(ue.EditorAssetSubsystem)
out=Path(__file__).resolve().parents[1]/'tests/build/terrain-repair';out.mkdir(parents=True,exist_ok=True)
parent=ue.load_asset('/Game/DAoC/Materials/M_DaocTerrain');assert parent
for prop,value in [(ue.MaterialProperty.MP_SPECULAR,0.),(ue.MaterialProperty.MP_METALLIC,0.)]:
    node=ue.MaterialEditingLibrary.get_material_property_input_node(parent,prop)
    if not isinstance(node,ue.MaterialExpressionConstant):node=ue.MaterialEditingLibrary.create_material_expression(parent,ue.MaterialExpressionConstant)
    node.set_editor_property('r',value);assert ue.MaterialEditingLibrary.connect_material_property(node,'',prop)
rough=ue.MaterialEditingLibrary.get_material_property_input_node(parent,ue.MaterialProperty.MP_ROUGHNESS)
assert isinstance(rough,ue.MaterialExpressionScalarParameter);rough.set_editor_property('default_value',1.)
ue.MaterialEditingLibrary.recompile_material(parent);assert editor.save_loaded_asset(parent,False)
report=[]
paths=editor.list_assets('/Game/DAoC/ClassicZones',recursive=True,include_folder=False)
for path in paths:
    profile=ue.load_asset(path)
    if not isinstance(profile,ue.DaocZoneProfile) or not profile.get_editor_property('has_terrain'):continue
    zone=profile.get_editor_property('zone_id')
    if profile.get_editor_property('terrain_diffuse_texture'):continue
    directory=Path(profile.get_editor_property('export_directory'))
    png=out/f'zone{zone:03d}.png'
    if not png.exists():
        report.append({'zone':zone,'error':'Prepared atlas missing','directory':str(directory)});continue
    task=ue.AssetImportTask();task.set_editor_property('filename',str(png))
    task.set_editor_property('destination_path','/Game/DAoC/ZoneTextures')
    task.set_editor_property('destination_name',f'T_ClassicTerrain{zone:03d}')
    task.set_editor_property('automated',True);task.set_editor_property('replace_existing',True)
    task.set_editor_property('save',False);ue.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    texture=ue.load_asset(task.get_editor_property('imported_object_paths')[0]);assert texture
    texture.set_editor_property('srgb',True);texture.set_editor_property('address_x',ue.TextureAddress.TA_CLAMP)
    texture.set_editor_property('address_y',ue.TextureAddress.TA_CLAMP)
    assert editor.save_loaded_asset(texture,False)
    assert ue.DaocTerrainTexturesCommandlet.set_profile_terrain_texture(profile,texture)
    profile.set_editor_property('original_terrain_material',parent);profile.set_editor_property('terrain_roughness',1.)
    assert editor.save_loaded_asset(profile,False)
    report.append({'zone':zone,'texture':texture.get_path_name(),'source':str(png)})
    ue.log('CLASSIC_TERRAIN_REPAIRED '+str(zone))
ue.DaocTerrainTexturesCommandlet.finish_asset_compilation()
(out/'report.json').write_text(json.dumps(report,indent=2))
assert any(r['zone']==105 and 'texture' in r for r in report) or ue.load_asset('/Game/DAoC/ClassicZones/DA_ClassicZone105').get_editor_property('terrain_diffuse_texture')
ue.log('CLASSIC_TERRAIN_REPAIR_COMPLETE '+str(len(report)))
