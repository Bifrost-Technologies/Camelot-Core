"""Refresh generated classic scenery only; preserve textures, tint and alpha."""
import json
from pathlib import Path
import unreal as ue
editor=ue.get_editor_subsystem(ue.EditorAssetSubsystem)
changed=[]
properties=[(ue.MaterialProperty.MP_ROUGHNESS,1.),(ue.MaterialProperty.MP_SPECULAR,0.),(ue.MaterialProperty.MP_METALLIC,0.)]
for path in editor.list_assets('/Game/DAoC/ObjectMaterials',recursive=True,include_folder=False):
    material=ue.load_asset(path)
    if not isinstance(material,ue.Material):continue
    dirty=False
    for prop,value in properties:
        node=ue.MaterialEditingLibrary.get_material_property_input_node(material,prop)
        if isinstance(node,ue.MaterialExpressionConstant) and abs(node.get_editor_property('r')-value)<.0001:continue
        if not isinstance(node,ue.MaterialExpressionConstant):node=ue.MaterialEditingLibrary.create_material_expression(material,ue.MaterialExpressionConstant)
        node.set_editor_property('r',value)
        assert ue.MaterialEditingLibrary.connect_material_property(node,'',prop)
        dirty=True
    if dirty:
        ue.MaterialEditingLibrary.recompile_material(material)
        assert editor.save_loaded_asset(material,only_if_is_dirty=False)
        changed.append(path)
        if len(changed)%100==0:ue.log('CLASSIC_MATERIAL_REFRESH '+str(len(changed)))
ue.DaocTerrainTexturesCommandlet.finish_asset_compilation()
report=(Path(__file__).resolve().parents[1] / 'tests/build/classic-material-refresh.json')
report.write_text(json.dumps(dict(changed=changed,roughness=1,specular=0,metallic=0),indent=2))
ue.log('CLASSIC_MATERIAL_REFRESH_COMPLETE '+str(len(changed)))
