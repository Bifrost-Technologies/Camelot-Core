"""Complete dependency isolation for authored zone overrides and stale pack defaults."""
import gc
import json
from pathlib import Path
import unreal as ue
import sys
sys.path.insert(0,str(Path(__file__).parent))
from prepare_owned_grass_materials import prepare_parent
OUT=Path(__file__).resolve().parents[1]/'tests/build/shared-foliage'
LIB='/Game/DAoC/Foliage/Library'
editor=ue.get_editor_subsystem(ue.EditorAssetSubsystem)
registry=ue.AssetRegistryHelpers.get_asset_registry();registry.search_all_assets(True)
options=ue.AssetRegistryDependencyOptions(include_soft_package_references=True,include_hard_package_references=True)
roots=set()
profiles=[]
for folder in ('/Game/DAoC/ZoneProfiles','/Game/DAoC/ClassicZones'):
    for data in registry.get_assets_by_path(folder,recursive=True):
        if str(data.asset_class_path.asset_name)!='DaocZoneProfile':continue
        profiles.append(str(data.package_name))
        for dep in registry.get_dependencies(data.package_name,options):
            if str(dep).startswith('/Game/') and not str(dep).startswith('/Game/DAoC/'):
                roots.add(str(dep))
if roots:
    ue.SystemLibrary.execute_console_command(ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world(),
        'AssetTools.UseHeaderPatchingAdvancedCopy 0')
    assert ue.DaocTerrainTexturesCommandlet.copy_foliage_packages(sorted(roots),LIB)
    registry.scan_paths_synchronous([LIB],force_rescan=True)
    for path in profiles:
        asset=ue.load_asset(path)
        count=ue.DaocTerrainTexturesCommandlet.remap_foliage_references(asset,LIB)
        assert count>=0,path
        nifs=list(asset.get_editor_property('scenery_replacements'))
        for r in nifs:
            if r.mesh and '/PN_interactiveSpruceForest/' in r.mesh.get_path_name():r.set_editor_property('force_lod0',True)
        asset.set_editor_property('scenery_replacements',nifs)
        assert editor.save_loaded_asset(asset,only_if_is_dirty=False)
        del asset
        gc.collect();ue.SystemLibrary.collect_garbage()

fixed=[]
for path in ('/Game/DAoC/Foliage/Library/MegascansMeadowPack/Grass_04/Var1/Grass_04_Var1_LOD0',
             '/Game/DAoC/Foliage/Library/PN_FoliageCollection/Meshes/grassMesh/grass_02_01_mesh'):
    mesh=ue.load_asset(path)
    if mesh:
        for slot in mesh.get_editor_property('static_materials'):
            if slot.material_interface:prepare_parent(slot.material_interface)
for data in registry.get_assets_by_path(LIB,recursive=True):
    if any(str(d).startswith('/Game/') and not editor.does_asset_exist(str(d))
           for d in registry.get_dependencies(data.package_name,options)):
        material=data.get_asset()
        assert isinstance(material,ue.MaterialInstanceConstant)
        values=list(material.get_editor_property('texture_parameter_values'))
        # The source pack retains obsolete unresolved Pivot Painter overrides.
        # Active spruce_*_PIV / *_VEC overrides remain untouched; tree WPO is disabled.
        missing=[str(v.parameter_info.name) for v in values if v.parameter_value is None]
        material.set_editor_property('texture_parameter_values',[v for v in values if v.parameter_value is not None])
        ue.MaterialEditingLibrary.update_material_instance(material)
        assert editor.save_loaded_asset(material,only_if_is_dirty=False)
        fixed.append({'material':str(data.package_name),'removedStaleOverrides':missing})

# Reuse the level/reference audit; it now also covers newly copied authored overrides.
import runpy
runpy.run_path(str(Path(__file__).with_name('rewire_owned_foliage.py')),run_name='__main__')
copied=[str(d.package_name) for d in registry.get_assets_by_path(LIB,recursive=True)]
report={'copiedPackages':copied,'additionalAuthoredRoots':sorted(roots),'staleTemplateRepairs':fixed,
        'profiles':profiles,'defaultSettings':'/Game/DAoC/Foliage/Settings/DA_DefaultOutdoorEnhancement'}
(OUT/'applied.json').write_text(json.dumps(report,indent=2))
ue.log('DAOC_SHARED_FOLIAGE_FINISHED '+str(len(copied)))
