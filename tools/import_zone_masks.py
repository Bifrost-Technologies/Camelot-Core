"""Unreal Python helper: attach prepared per-zone terrain and grass masks."""
import json
from pathlib import Path
import unreal as ue

def attach_masks(profile, directory):
    folder=Path(directory)/'enhancement'
    image=folder/'terrain-weights.png'
    if not image.exists():
        ue.log_warning('Zone %s has no prepared enhancement weights: %s' % (profile.get_editor_property('zone_id'),image))
        return False
    identifier=profile.get_editor_property('zone_id')
    editor=ue.get_editor_subsystem(ue.EditorAssetSubsystem)
    name='T_Weights_%03d'%identifier
    path='/Game/DAoC/Foliage/Settings/TerrainWeights/'+name
    texture=ue.load_asset(path) if editor.does_asset_exist(path) else None
    if not texture:
        task=ue.AssetImportTask()
        for key,value in dict(filename=str(image),destination_path=path.rsplit('/',1)[0],destination_name=name,
            automated=True,replace_existing=False,save=False).items():task.set_editor_property(key,value)
        ue.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
        texture=ue.load_asset(path)
    if not texture:raise RuntimeError('Terrain weight import failed: '+path)
    texture.set_editor_property('srgb',False)
    texture.set_editor_property('compression_settings',ue.TextureCompressionSettings.TC_MASKS)
    texture.set_editor_property('address_x',ue.TextureAddress.TA_CLAMP)
    texture.set_editor_property('address_y',ue.TextureAddress.TA_CLAMP)
    assert editor.save_loaded_asset(texture,only_if_is_dirty=False)
    if not profile.get_editor_property('enhanced_terrain_weights'):
        profile.set_editor_property('enhanced_terrain_weights',texture)
    cover=folder/'ground-cover.json'
    if cover.exists() and not profile.get_editor_property('ground_cover_mask_width'):
        data=json.loads(cover.read_text())
        assert ue.DaocTerrainTexturesCommandlet.set_profile_ground_cover_mask(profile,data['width'],data['samples'])
    assert editor.save_loaded_asset(profile,only_if_is_dirty=False)
    return True
