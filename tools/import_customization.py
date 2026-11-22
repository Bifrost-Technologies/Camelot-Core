"""Unreal PythonScript commandlet: -CustomizationRoot=<prepared output>."""
import json
from pathlib import Path
import re
import unreal as ue
match = re.search(r'-CustomizationRoot=(?:"([^"]+)"|(\S+))', ue.SystemLibrary.get_command_line())
if not match:
    raise RuntimeError('-CustomizationRoot required')
root = Path(match.group(1) or match.group(2))
data = json.loads((root / 'customization.json').read_text())
catalog = ue.load_asset('/Game/DAoC/Equipment/DA_EquipmentCatalog')
if not catalog:
    raise RuntimeError('Import equipment catalog first')
editor = ue.EditorAssetLibrary
for filename in data['geometry']:
    info = json.loads((root / filename).read_text())
    body = ue.load_asset('/Game/DAoC/Characters/SK_daoc_' + str(info['model']))
    if not body:
        raise RuntimeError('Missing creation body: ' + str(info['model']))
    info['skeletonAsset'] = body.get_editor_property('skeleton').get_path_name()
    (root / filename).write_text(json.dumps(info, separators=(',', ':')))
    if not editor.does_asset_exist(info['assetFolder'] + '/' + info['assetName']):
        if not ue.DaocCharactersCommandlet.import_manifest(str(root / filename)):
            raise RuntimeError('Hair import failed: ' + filename)
textures = {}
for filename in data['textures']:
    textures[filename] = ue.DaocObjectsCommandlet.import_texture_asset(str(root), filename)
    if not textures[filename]:
        raise RuntimeError('Texture import failed: ' + filename)
tools = ue.AssetToolsHelpers.get_asset_tools()
mel = ue.MaterialEditingLibrary
materials = []
for name, masked in (('M_DaocFace', False), ('M_DaocHair', True)):
    path = '/Game/DAoC/Customization/' + name
    material = ue.load_asset(path)
    if not material:
        material = tools.create_asset(name, '/Game/DAoC/Customization', ue.Material, ue.MaterialFactoryNew())
    mel.delete_all_material_expressions(material)
    material.set_editor_property('used_with_skeletal_mesh', True)
    material.set_editor_property('two_sided', masked)
    material.set_editor_property('blend_mode', ue.BlendMode.BLEND_MASKED if masked else ue.BlendMode.BLEND_OPAQUE)
    sample = mel.create_material_expression(material, ue.MaterialExpressionTextureSampleParameter2D)
    sample.set_editor_property('parameter_name', 'EquipmentTexture')
    sample.set_editor_property('texture', next(iter(textures.values())))
    tint = mel.create_material_expression(material, ue.MaterialExpressionVectorParameter)
    tint.set_editor_property('parameter_name', 'DyeColor');tint.set_editor_property('default_value', ue.LinearColor(1, 1, 1, 1))
    multiply = mel.create_material_expression(material, ue.MaterialExpressionMultiply)
    mel.connect_material_expressions(sample, 'RGB', multiply, 'A');mel.connect_material_expressions(tint, '', multiply, 'B')
    mel.connect_material_property(multiply, '', ue.MaterialProperty.MP_BASE_COLOR)
    if masked:
        mel.connect_material_property(sample, 'A', ue.MaterialProperty.MP_OPACITY_MASK)
    rough = mel.create_material_expression(material, ue.MaterialExpressionConstant);rough.set_editor_property('r', .8)
    mel.connect_material_property(rough, '', ue.MaterialProperty.MP_ROUGHNESS)
    mel.recompile_material(material);editor.save_loaded_asset(material, False);materials.append(material)
figures = []
for source in data['figures']:
    figure = ue.DaocFigureCustomization();figure.set_editor_property('figure', source['figure'])
    figure.set_editor_property('face_textures', [textures[name] for name in source['faces']])
    variations = []
    for value in source['hair']:
        hair = ue.DaocHairVariation();hair.set_editor_property('style', value['style'])
        hair.set_editor_property('mesh', ue.load_asset(value['mesh']))
        hair.set_editor_property('textures', [textures[name] for name in value['textures']])
        hair.set_editor_property('tints', [ue.LinearColor(*color, 1) for color in value['tints']])
        variations.append(hair)
    figure.set_editor_property('hair', variations);figures.append(figure)
catalog.set_editor_property('customizations', figures)
catalog.set_editor_property('face_material', materials[0]);catalog.set_editor_property('hair_material', materials[1])
if not editor.save_loaded_asset(catalog, False):
    raise RuntimeError('Could not save customization catalog')
print('Imported customization for', len(figures), 'figures')
