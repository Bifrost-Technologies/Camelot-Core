"""Import a prepared equipment catalog and bind it to the shared character renderers."""
import json
import os
from pathlib import Path
import unreal as ue
ROOT=Path(os.environ.get('DAOC_MIGRATION_ROOT',r'D:\CamelotCore\tests\build'))
SOURCE=ROOT/'equipment';data=json.loads((SOURCE/'catalog.json').read_text())
editor=ue.get_editor_subsystem(ue.EditorAssetSubsystem)
assets=ue.AssetToolsHelpers.get_asset_tools();mel=ue.MaterialEditingLibrary
# Geometry reuses the character skeleton, preserving leader-pose animation.
for filename in data['geometry']:
    info=json.loads((SOURCE/filename).read_text());path=info['assetFolder']+'/'+info['assetName']
    if not editor.does_asset_exist(path):assert ue.DaocCharactersCommandlet.import_manifest(str(SOURCE/filename)),filename
assert ue.DaocObjectsCommandlet.import_manifest(str(SOURCE))
textures={}
for filename in data['textures']:
    textures[filename]=ue.DaocObjectsCommandlet.import_texture_asset(str(SOURCE),filename)
    assert textures[filename],filename
path='/Game/DAoC/Equipment/M_DaocArmor'
material=ue.load_asset(path) if editor.does_asset_exist(path) else assets.create_asset('M_DaocArmor','/Game/DAoC/Equipment',ue.Material,ue.MaterialFactoryNew())
mel.delete_all_material_expressions(material)
material.set_editor_property('used_with_skeletal_mesh',True)
material.set_editor_property('two_sided',True)
sample=mel.create_material_expression(material,ue.MaterialExpressionTextureSampleParameter2D)
sample.set_editor_property('parameter_name','EquipmentTexture');sample.set_editor_property('texture',next(iter(textures.values())))
dye=mel.create_material_expression(material,ue.MaterialExpressionVectorParameter)
dye.set_editor_property('parameter_name','DyeColor');dye.set_editor_property('default_value',ue.LinearColor(1,1,1,1))
multiply=mel.create_material_expression(material,ue.MaterialExpressionMultiply)
assert mel.connect_material_expressions(sample,'RGB',multiply,'A')
assert mel.connect_material_expressions(dye,'',multiply,'B')
assert mel.connect_material_property(multiply,'',ue.MaterialProperty.MP_BASE_COLOR)
rough=mel.create_material_expression(material,ue.MaterialExpressionConstant);rough.set_editor_property('r',.85)
assert mel.connect_material_property(rough,'',ue.MaterialProperty.MP_ROUGHNESS)
mel.recompile_material(material)
assert editor.save_loaded_asset(material,only_if_is_dirty=False)
path='/Game/DAoC/Equipment/DA_EquipmentCatalog'
if editor.does_asset_exist(path):catalog=ue.load_asset(path)
else:
    factory=ue.DataAssetFactory();factory.set_editor_property('data_asset_class',ue.DaocEquipmentCatalog)
    catalog=assets.create_asset('DA_EquipmentCatalog','/Game/DAoC/Equipment',ue.DaocEquipmentCatalog,factory)
figures=[]
for f in data['figures']:
    figure=ue.DaocEquipmentFigure();figure.set_editor_property('model',f['model']);figure.set_editor_property('figure',f['figure']);figure.set_editor_property('base_section_parts',f['sections'])
    geometry=[]
    for g in f['geometry']:
        item=ue.DaocEquipmentGeometry();item.set_editor_property('part',g['part']);item.set_editor_property('bit',g['bit']);item.set_editor_property('mesh',ue.load_asset(g['mesh']));geometry.append(item)
    figure.set_editor_property('geometry',geometry);figures.append(figure)
items=[]
for entry in data['items']:
    item=ue.DaocEquipmentItem()
    for name in ('model','figure','name'):item.set_editor_property(name,entry[name])
    if entry.get('mesh'):
        mesh=ue.load_asset(entry['mesh']);assert mesh,entry
        item.set_editor_property('mesh',mesh);item.set_editor_property('shield',entry.get('shield',False))
        item.set_editor_property('hide_hair',entry.get('hideHair',True))
    else:
        item.set_editor_property('part_masks',entry['masks'])
        item.set_editor_property('part_textures',[textures.get(t) for t in entry['textures']])
    items.append(item)
catalog.set_editor_property('figures',figures);catalog.set_editor_property('items',items)
catalog.set_editor_property('armor_material',material)
catalog.set_editor_property('dye_colors',{int(k):ue.LinearColor(*v,1) for k,v in data['dyes'].items()})
assert editor.save_loaded_asset(catalog,only_if_is_dirty=False)
# The game-instance network subsystem loads this catalog directly.
report={'figures':len(figures),'item_mappings':len(items),'armor_geometry':len(data['geometry']),'rigid_meshes':len(json.loads((SOURCE/'manifest.json').read_text())['models']),'textures':len(textures),'preparation_failures':len(data['preparationFailures'])}
(ROOT/'equipment-import-report.json').write_text(json.dumps(report,indent=2))
ue.log('DAOC_EQUIPMENT_IMPORT_COMPLETE '+json.dumps(report))
