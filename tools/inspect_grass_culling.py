import json
from pathlib import Path
import unreal as ue
report=[]
for path in ('/Game/MegascansMeadowPack/Grass_01/Var1/Grass_01_Var1_LOD0','/Game/MegascansMeadowPack/Grass_02/Var1/Grass_02_Var1_LOD0','/Game/MegascansMeadowPack/Clovers_01/Var1/Clovers_01_Var1_LOD0'):
    mesh=ue.load_asset(path)
    for slot in mesh.get_editor_property('static_materials'):
        mat=slot.material_interface
        chain=[]
        while isinstance(mat,ue.MaterialInstanceConstant):
            chain.append(mat.get_path_name())
            mat=mat.get_editor_property('parent')
        node=ue.MaterialEditingLibrary.get_material_property_input_node(mat,ue.MaterialProperty.MP_OPACITY_MASK)
        report.append({'mesh':path,'chain':chain,'parent':mat.get_path_name(),'blend':str(mat.get_editor_property('blend_mode')),'mask_node':node.get_class().get_name() if node else None,'mask_output':ue.MaterialEditingLibrary.get_material_property_input_node_output_name(mat,ue.MaterialProperty.MP_OPACITY_MASK)})
Path(r'D:\CamelotCore\tests\build\grass-material-inspection.json').write_text(json.dumps(report,indent=2))
ue.log('DAOC_GRASS_INSPECT_PASSED '+json.dumps(report))
