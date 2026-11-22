"""Create DAoC-owned fading grass meshes/materials; leave source packs intact."""
import unreal as ue

ASSETS='/Game/DAoC/Enhanced/Grass'
SOURCES=(
    '/Game/MegascansMeadowPack/Grass_01/Var1/Grass_01_Var1_LOD0',
    '/Game/MegascansMeadowPack/Grass_02/Var1/Grass_02_Var1_LOD0',
    '/Game/MegascansMeadowPack/Clovers_01/Var1/Clovers_01_Var1_LOD0')

def prepare_grass():
    editor=ue.get_editor_subsystem(ue.EditorAssetSubsystem)
    editor.make_directory(ASSETS)
    mel=ue.MaterialEditingLibrary
    copies={}
    def clone_material(source):
        path=source.get_path_name()
        if path in copies: return copies[path]
        target=ASSETS+'/'+source.get_name()+'_DaocFade'
        result=ue.load_asset(target) if editor.does_asset_exist(target) else None
        if result is None:
            result=editor.duplicate_asset(path,target)
            assert result, 'Cannot duplicate '+path
            if isinstance(result,ue.MaterialInstanceConstant):
                parent=clone_material(source.get_editor_property('parent'))
                mel.set_material_instance_parent(result,parent)
                mel.update_material_instance(result)
            elif isinstance(result,ue.Material):
                mask=mel.get_material_property_input_node(result,ue.MaterialProperty.MP_OPACITY_MASK)
                output=mel.get_material_property_input_node_output_name(result,ue.MaterialProperty.MP_OPACITY_MASK)
                assert mask, 'Missing grass opacity mask'
                fade=mel.create_material_expression(result,ue.MaterialExpressionPerInstanceFadeAmount,1800,700)
                multiply=mel.create_material_expression(result,ue.MaterialExpressionMultiply,2000,600)
                assert mel.connect_material_expressions(mask,output,multiply,'A')
                assert mel.connect_material_expressions(fade,'',multiply,'B')
                assert mel.connect_material_property(multiply,'',ue.MaterialProperty.MP_OPACITY_MASK)
                mel.recompile_material(result)
            else:
                raise RuntimeError('Unsupported grass material '+path)
            assert editor.save_loaded_asset(result,only_if_is_dirty=False)
        copies[path]=result
        return result
    meshes=[]
    for path in SOURCES:
        source=ue.load_asset(path)
        target=ASSETS+'/SM_Daoc_'+source.get_name()
        mesh=ue.load_asset(target) if editor.does_asset_exist(target) else None
        if mesh is None:
            mesh=editor.duplicate_asset(path,target)
            assert mesh
        for index,slot in enumerate(source.get_editor_property('static_materials')):
            mesh.set_material(index,clone_material(slot.material_interface))
        assert editor.save_loaded_asset(mesh,only_if_is_dirty=False)
        meshes.append(mesh)
    return meshes
