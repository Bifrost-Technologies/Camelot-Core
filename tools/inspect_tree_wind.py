import json
from pathlib import Path
import unreal as ue

mel = ue.MaterialEditingLibrary
report = []
for variant in ("Forest_03", "Forest_01", "Field_05", "Forest_02"):
    mesh = ue.load_asset("/Game/BlackAlder/Geometry/SimpleWind/SM_BlackAlder_" + variant)
    for slot in mesh.get_editor_property("static_materials"):
        material = slot.material_interface
        scalars = {str(n): mel.get_material_instance_scalar_parameter_value(material,n)
            for n in mel.get_scalar_parameter_names(material) if any(s in str(n).lower() for s in ("wind","sway","gust"))}
        switches = {str(n): mel.get_material_instance_static_switch_parameter_value(material,n)
            for n in mel.get_static_switch_parameter_names(material) if any(s in str(n).lower() for s in ("wind","sway","gust"))}
        report.append({"mesh":mesh.get_name(),"material":material.get_path_name(),"scalars":scalars,"switches":switches})
Path(r"D:\CamelotCore\tests\build\tree-wind-inspection.json").write_text(json.dumps(report,indent=2))
ue.log("DAOC_TREE_WIND_INSPECTION_COMPLETE")
