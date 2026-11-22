import json
from pathlib import Path
import unreal

out = Path(r"D:\CamelotCore\tests\build\enhancement-inspection")
out.mkdir(parents=True, exist_ok=True)
registry = unreal.AssetRegistryHelpers.get_asset_registry()
registry.search_all_assets(True)
report = []
for folder in ("/Game/GrassLandscape/Textures/4k", "/Game/PN_FoliageCollection/Textures/LandscapeTextures",
               "/Game/BlackAlder/Geometry/SimpleWind", "/Game/MegascansMeadowPack/Grass_01/Var1",
               "/Game/MegascansMeadowPack/Grass_02/Var1", "/Game/MegascansMeadowPack/Clovers_01/Var1"):
    for data in registry.get_assets_by_path(folder, recursive=True):
        asset = data.get_asset()
        entry = {"path": asset.get_path_name(), "class": asset.get_class().get_name()}
        if isinstance(asset, unreal.StaticMesh):
            b = asset.get_bounds()
            entry["extent"] = [b.box_extent.x, b.box_extent.y, b.box_extent.z]
            entry["origin"] = [b.origin.x, b.origin.y, b.origin.z]
            entry["lods"] = asset.get_num_lods()
        if isinstance(asset, unreal.Texture2D) and "albedo" in asset.get_name().lower():
            task = unreal.AssetExportTask()
            task.object = asset
            task.filename = str(out / (asset.get_name() + ".tga"))
            task.automated = True
            task.prompt = False
            task.exporter = unreal.TextureExporterTGA()
            entry["exported"] = unreal.Exporter.run_asset_export_task(task)
        report.append(entry)
(out / "assets.json").write_text(json.dumps(report, indent=2))
unreal.log("DAOC_INSPECTION_COMPLETE " + str(len(report)))
