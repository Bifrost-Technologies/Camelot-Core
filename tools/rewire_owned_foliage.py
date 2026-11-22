"""Remove selected-pack references from older DAoC materials and saved client levels."""
import gc
import json
from pathlib import Path
import unreal as ue

OUT=Path(__file__).resolve().parents[1]/'tests/build/shared-foliage'
registry=ue.AssetRegistryHelpers.get_asset_registry();registry.search_all_assets(True)
editor=ue.get_editor_subsystem(ue.EditorAssetSubsystem)
library='/Game/DAoC/Foliage/Library'
report=[]
options=ue.AssetRegistryDependencyOptions(include_soft_package_references=True,include_hard_package_references=True)
for data in (list(registry.get_assets_by_path('/Game/DAoC/Enhanced',recursive=True))+
             list(registry.get_assets_by_path(library,recursive=True))):
    deps=registry.get_dependencies(data.package_name,options)
    if not any(str(d).startswith('/Game/') and not str(d).startswith('/Game/DAoC/') for d in deps):continue
    asset=data.get_asset()
    count=ue.DaocTerrainTexturesCommandlet.remap_foliage_references(asset,library)
    assert count>=0,asset.get_path_name()
    if count:assert editor.save_loaded_asset(asset,only_if_is_dirty=False)
    report.append({'asset':asset.get_path_name(),'referencesChanged':count})
    del asset
    gc.collect();ue.SystemLibrary.collect_garbage()
levels=ue.get_editor_subsystem(ue.LevelEditorSubsystem)
actors=ue.get_editor_subsystem(ue.EditorActorSubsystem)
catalog=ue.load_asset('/Game/DAoC/Catalogs/DA_ClientAssets')
for path in ('/Game/CamelotHills','/Game/DAoC/Maps/DAoCWorld','/Game/DAoC/Maps/DAoCGameplay'):
    assert levels.load_level(path)
    world=ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world()
    count=ue.DaocTerrainTexturesCommandlet.remap_foliage_references(world,library)
    assert count>=0,path
    for actor in actors.get_all_level_actors():
        if isinstance(actor,ue.DaocZoneActor):
            actor.set_editor_property('client_asset_catalog',catalog)
            actor.rebuild_zone()
    ue.DaocTerrainTexturesCommandlet.finish_asset_compilation()
    assert levels.save_current_level(),path
    report.append({'asset':path,'referencesChanged':count})
options=ue.AssetRegistryDependencyOptions(include_soft_package_references=True,include_hard_package_references=True)
registry.scan_paths_synchronous(['/Game/DAoC','/Game/CamelotHills'],force_rescan=True)
external=[]
# DAoC-owned runtime and preview assets must not require a removable source pack.
for data in registry.get_assets_by_path('/Game/DAoC',recursive=True):
    for dep in registry.get_dependencies(data.package_name,options):
        if str(dep).startswith('/Game/') and not str(dep).startswith('/Game/DAoC/'):
            external.append({'asset':str(data.package_name),'dependency':str(dep)})
(OUT/'project-dependency-audit.json').write_text(json.dumps({'rewired':report,'externalDAoCReferences':external},indent=2))
assert not external,'Some DAoC assets still depend on source packs; see project-dependency-audit.json'
ue.log('DAOC_OWNED_FOLIAGE_REWIRED '+str(sum(r['referencesChanged'] for r in report)))
