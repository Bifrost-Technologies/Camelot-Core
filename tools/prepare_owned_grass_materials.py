"""Add a common zone tint and distance fade to DAoC-owned grass parents."""
import unreal as ue
LIB='/Game/DAoC/Foliage/Library'
editor=ue.get_editor_subsystem(ue.EditorAssetSubsystem)
mel=ue.MaterialEditingLibrary
def package(asset):return asset.get_path_name().split('.')[0]
def save(asset):assert editor.save_loaded_asset(asset,only_if_is_dirty=False)
processed=set()
def prepare_parent(material):
    if isinstance(material,ue.MaterialInstanceConstant):
        prepare_parent(material.get_editor_property('parent'))
        return
    if not isinstance(material,ue.Material) or package(material) in processed:return
    processed.add(package(material))
    assert package(material).startswith(LIB),'Grass parent escaped owned graph'
    if 'DaocGrassTint' not in [str(n) for n in mel.get_vector_parameter_names(material)]:
        base=mel.get_material_property_input_node(material,ue.MaterialProperty.MP_BASE_COLOR)
        output=mel.get_material_property_input_node_output_name(material,ue.MaterialProperty.MP_BASE_COLOR)
        assert base,'Missing grass base color'
        tint=mel.create_material_expression(material,ue.MaterialExpressionVectorParameter,1800,100)
        tint.set_editor_property('parameter_name','DaocGrassTint')
        tint.set_editor_property('default_value',ue.LinearColor(1,1,1,1))
        multiply=mel.create_material_expression(material,ue.MaterialExpressionMultiply,2000,100)
        assert mel.connect_material_expressions(base,output,multiply,'A')
        assert mel.connect_material_expressions(tint,'',multiply,'B')
        assert mel.connect_material_property(multiply,'',ue.MaterialProperty.MP_BASE_COLOR)
        if not material.get_name().endswith('_DaocFade'):
            mask=mel.get_material_property_input_node(material,ue.MaterialProperty.MP_OPACITY_MASK)
            output=mel.get_material_property_input_node_output_name(material,ue.MaterialProperty.MP_OPACITY_MASK)
            assert mask,'Grass requires masked opacity'
            fade=mel.create_material_expression(material,ue.MaterialExpressionPerInstanceFadeAmount,1800,400)
            multiply=mel.create_material_expression(material,ue.MaterialExpressionMultiply,2000,400)
            assert mel.connect_material_expressions(mask,output,multiply,'A')
            assert mel.connect_material_expressions(fade,'',multiply,'B')
            assert mel.connect_material_property(multiply,'',ue.MaterialProperty.MP_OPACITY_MASK)
        mel.recompile_material(material)
        save(material)
