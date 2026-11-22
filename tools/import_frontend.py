"""Unreal PythonScript commandlet: -FrontendRoot=<prepare_frontend output>."""
import json
from pathlib import Path
import re
import unreal

match = re.search(r'-FrontendRoot=(?:"([^"]+)"|(\S+))', unreal.SystemLibrary.get_command_line())
if not match:
    raise RuntimeError('-FrontendRoot is required')
root = Path(match.group(1) or match.group(2))
report = json.loads((root / 'frontend.json').read_text())
tools = unreal.AssetToolsHelpers.get_asset_tools()
themes = []
for name in ('DA_ClassicFrontend', 'DA_EnhancedFrontend'):
    asset = unreal.load_asset('/Game/DAoC/UI/' + name)
    if not asset:
        factory = unreal.DataAssetFactory()
        factory.set_editor_property('data_asset_class', unreal.DaocFrontendTheme)
        asset = tools.create_asset(name, '/Game/DAoC/UI', unreal.DaocFrontendTheme, factory)
    if not asset:
        raise RuntimeError('Cannot create ' + name)
    themes.append(asset)
classic, enhanced = themes
for key, filename in report['images'].items():
    task = unreal.AssetImportTask()
    task.filename = str(root / filename)
    task.destination_path = '/Game/DAoC/UI/Textures'
    task.destination_name = 'T_ui_' + key
    task.automated = True
    task.replace_existing = True
    task.save = True
    tools.import_asset_tasks([task])
    path = task.destination_path + '/' + task.destination_name
    texture = unreal.load_asset(path)
    if not texture:
        raise RuntimeError('Cannot import ' + filename)
    texture.set_editor_property('compression_settings', unreal.TextureCompressionSettings.TC_EDITOR_ICON)
    texture.set_editor_property('mip_gen_settings', unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS)
    texture.set_editor_property('lod_group', unreal.TextureGroup.TEXTUREGROUP_UI)
    texture.set_editor_property('never_stream', True)
    unreal.EditorAssetLibrary.save_loaded_asset(texture, False)
    classic.set_image(key, texture.get_path_name())
if not unreal.DaocObjectsCommandlet.import_manifest(str(root), False):
    raise RuntimeError('Preview room import failed')
stages = {}
for realm, suffix in ((1, 'alb'), (2, 'mid'), (3, 'hib')):
    mesh = unreal.load_asset('/Game/DAoC/Nifs/SM_daoc_charscreen' + suffix)
    if not mesh:
        raise RuntimeError('Missing preview room for realm ' + str(realm))
    stages[realm] = mesh
classic.set_editor_property('preview_stages', stages)
classic.set_editor_property('creation_rules_json', (root / 'creation-rules.json').read_text())
enhanced.set_editor_property('fallback', classic)
for asset in themes:
    if not unreal.EditorAssetLibrary.save_loaded_asset(asset, False):
        raise RuntimeError('Cannot save ' + asset.get_name())
print('DAoC frontend assets imported successfully')

# Slate must sample the capture RGB as opaque: scene-capture alpha is not UI opacity.
name = 'M_FrontendPreview'
material = unreal.load_asset('/Game/DAoC/UI/' + name)
if not material:
    material = tools.create_asset(name, '/Game/DAoC/UI', unreal.Material, unreal.MaterialFactoryNew())
material.set_editor_property('material_domain', unreal.MaterialDomain.MD_UI)
material.set_editor_property('blend_mode', unreal.BlendMode.BLEND_OPAQUE)
mel = unreal.MaterialEditingLibrary
mel.delete_all_material_expressions(material)
sample = mel.create_material_expression(material, unreal.MaterialExpressionTextureSampleParameter2D)
sample.set_editor_property('parameter_name', 'PreviewTexture')
sample.set_editor_property('texture', unreal.load_asset('/Game/DAoC/UI/Textures/T_ui_splash'))
mel.connect_material_property(sample, 'RGB', unreal.MaterialProperty.MP_EMISSIVE_COLOR)
mel.recompile_material(material)
if not unreal.EditorAssetLibrary.save_loaded_asset(material, False):
    raise RuntimeError('Could not save preview UI material')
