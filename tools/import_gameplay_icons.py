"""Unreal commandlet importing authorized artwork into the host project only."""
import json
from pathlib import Path
import unreal

root = Path('D:/CamelotCore/tests/build/combat-review/icons')
manifest = json.loads((root / 'icons.json').read_text())
tools = unreal.AssetToolsHelpers.get_asset_tools()
theme_path = '/Game/DAoC/UI/DA_GameplayTheme'
theme = unreal.load_asset(theme_path)
if not theme:
    factory = unreal.DataAssetFactory()
    factory.set_editor_property('data_asset_class', unreal.CamelotUITheme)
    theme = tools.create_asset('DA_GameplayTheme', '/Game/DAoC/UI', unreal.CamelotUITheme, factory)
if not theme:
    raise RuntimeError('Cannot create gameplay theme')
tasks = []
for key, filename in manifest['images'].items():
    path = '/Game/DAoC/UI/AbilityIcons/T_' + key
    if unreal.EditorAssetLibrary.does_asset_exist(path):
        continue
    task = unreal.AssetImportTask()
    task.filename = str(root / filename)
    task.destination_path = '/Game/DAoC/UI/AbilityIcons'
    task.destination_name = 'T_' + key
    task.automated = True
    task.replace_existing = False
    task.save = False
    tasks.append(task)
for start in range(0, len(tasks), 100):
    tools.import_asset_tasks(tasks[start:start + 100])
textures = {}
for key in manifest['images']:
    texture = unreal.load_asset('/Game/DAoC/UI/AbilityIcons/T_' + key)
    if not texture:
        raise RuntimeError('Missing imported texture: ' + key)
    texture.set_editor_property('virtual_texture_streaming', False)
    texture.set_editor_property('compression_settings', unreal.TextureCompressionSettings.TC_EDITOR_ICON)
    texture.set_editor_property('mip_gen_settings', unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS)
    texture.set_editor_property('lod_group', unreal.TextureGroup.TEXTUREGROUP_UI)
    texture.set_editor_property('never_stream', True)
    textures[key] = texture
for name, mapping in manifest['maps'].items():
    theme.set_editor_property(name, {int(identifier): textures[key] for identifier, key in mapping.items()})
theme.set_editor_property('missing_ability_icon', textures[manifest['fallback']])
if not unreal.EditorAssetLibrary.save_directory('/Game/DAoC/UI/AbilityIcons', False, True):
    raise RuntimeError('Could not save icon textures')
if not unreal.EditorAssetLibrary.save_loaded_asset(theme, False):
    raise RuntimeError('Could not save gameplay theme')
print(f'GAMEPLAY_ICONS_SUCCESS {len(textures)} imported images; theme={theme_path}')
