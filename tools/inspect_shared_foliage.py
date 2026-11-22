"""Headless inventory of replacement meshes and grass material controls."""
import json
from pathlib import Path
import unreal as ue

OUT = Path(__file__).resolve().parents[1] / 'tests/build/shared-foliage'
OUT.mkdir(parents=True, exist_ok=True)
registry = ue.AssetRegistryHelpers.get_asset_registry()
registry.search_all_assets(True)
report = []
for folder in ('BlackAlder/Geometry/SimpleWind', 'PN_interactiveSpruceForest/Meshes/full/high',
               'PN_GrassLibrary/Meshes', 'Stylized_Tree_Pack/Meshes', 'DAoC/Enhanced'):
    for data in registry.get_assets_by_path('/Game/' + folder, recursive=True):
        if str(data.asset_class_path.asset_name) != 'StaticMesh':
            continue
        path = str(data.package_name)
        row = {'path': path}
        # Load only representative grass variants; retain every name in the inventory.
        inspect = 'PN_GrassLibrary' not in path or any(v in path for v in ('grass_01_01_mesh', 'grass_02_01_mesh', 'grass_03_01_mesh'))
        if inspect:
            mesh = data.get_asset()
            bounds = mesh.get_bounds()
            row.update(extent=[bounds.box_extent.x, bounds.box_extent.y, bounds.box_extent.z], lods=mesh.get_num_lods())
            row['materials'] = []
            for slot in mesh.get_editor_property('static_materials'):
                material = slot.material_interface
                if material:
                    row['materials'].append({'path': material.get_path_name(),
                        'scalars': [str(n) for n in ue.MaterialEditingLibrary.get_scalar_parameter_names(material)],
                        'vectors': [str(n) for n in ue.MaterialEditingLibrary.get_vector_parameter_names(material)]})
        report.append(row)
(OUT/'assets.json').write_text(json.dumps(report, indent=2))
ue.log('DAOC_SHARED_FOLIAGE_INSPECTED ' + str(len(report)))
