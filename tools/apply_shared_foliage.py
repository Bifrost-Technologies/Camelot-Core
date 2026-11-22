"""Copy a remapped foliage dependency graph and configure shared outdoor defaults.

Run inside Unreal Python after prepare_shared_foliage_masks.py. No source pack is deleted.
"""
import gc
import json
from pathlib import Path
import unreal as ue

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'tests/build/shared-foliage'
LIB='/Game/DAoC/Foliage/Library'
SETTINGS='/Game/DAoC/Foliage/Settings'
editor=ue.get_editor_subsystem(ue.EditorAssetSubsystem)
tools=ue.AssetToolsHelpers.get_asset_tools()
mel=ue.MaterialEditingLibrary
registry=ue.AssetRegistryHelpers.get_asset_registry()
registry.search_all_assets(True)

def package(asset):return asset.get_path_name().split('.')[0]
def load(path):
    asset=ue.load_asset(path)
    assert asset is not None,'Missing '+path
    return asset
def save(asset):assert editor.save_loaded_asset(asset,only_if_is_dirty=False),package(asset)
def owned(path):return LIB+'/'+path.removeprefix('/Game/')
def create(name,cls,factory):
    if isinstance(factory,ue.DataAssetFactory):factory.set_editor_property('data_asset_class',cls)
    return ue.load_asset(SETTINGS+'/'+name) or tools.create_asset(name,SETTINGS,cls,factory)

alder=['/Game/BlackAlder/Geometry/SimpleWind/SM_BlackAlder_Field_'+v for v in ('01','02','03','04','05')]
spruce=['/Game/PN_interactiveSpruceForest/Meshes/full/high/spruce_full_0'+str(v) for v in (1,2,3)]
willow=['/Game/Stylized_Tree_Pack/Meshes/Willow/SM_Stylized_Tree_Willow_0'+str(v) for v in (1,2,3)]
grass=['/Game/PN_GrassLibrary/Meshes/grassMesh/grass_0'+str(v)+'_01_mesh' for v in (1,2,3)]
enhanced=[str(d.package_name) for d in registry.get_assets_by_path('/Game/DAoC/Enhanced',recursive=True)]
sources=alder+spruce+willow+grass+enhanced
ue.log('DAOC_SHARED_COPY_BEGIN roots='+str(len(sources)))
checkpoint=OUT/'copy-complete.json'
if not (checkpoint.exists() and sorted(json.loads(checkpoint.read_text()))==sorted(sources)
        and all(editor.does_asset_exist(owned(p)) for p in sources)):
    assert ue.DaocTerrainTexturesCommandlet.copy_foliage_packages(sources,LIB),'Dependency copy failed'
    checkpoint.write_text(json.dumps(sources))
ue.log('DAOC_SHARED_COPY_COMPLETE')

# Add fade and a common tint control to the copied grass parent graph only.
import sys
sys.path.insert(0,str(Path(__file__).parent))
from prepare_owned_grass_materials import prepare_parent
for path in grass+[p for p in enhanced if '/Grass/SM_' in p]:
    mesh=load(owned(path))
    for slot in mesh.get_editor_property('static_materials'):
        if slot.material_interface:prepare_parent(slot.material_interface)

inventory=json.loads((ROOT/'data/foliage-inventory.json').read_text())
defaults=create('DA_DefaultOutdoorEnhancement',ue.DaocZoneProfile,ue.DataAssetFactory())
defaults.set_editor_property('zone_id',-1)
defaults.set_editor_property('display_name','Shared outdoor enhancement defaults')
defaults.set_editor_property('enhanced_terrain_material',load(owned('/Game/DAoC/Enhanced/M_DaocEnhancedGround')))
defaults.set_editor_property('ground_cover_meshes',[load(owned(p)) for p in grass])
defaults.set_editor_property('ground_cover_spacing',90)
defaults.set_editor_property('ground_cover_scale_multiplier',.5)
defaults.set_editor_property('ground_cover_tall_scale_multiplier',.8)
defaults.set_editor_property('ground_cover_tall_patch_chance',.12)
defaults.set_editor_property('ground_cover_cull_distance',2500)
replacements=[]
for row in inventory:
    species=row['species']
    if species not in ('elm','oak','pine','spruce','willow'):continue
    names=alder if species in ('elm','oak') else willow if species=='willow' else spruce
    # Stable variation independent of enumeration order or Python's randomized hash.
    index=sum(row['nif'].encode())%len(names)
    r=ue.DaocSceneryReplacement(nif_name=row['nif'],mesh=load(owned(names[index])),
                               height_multiplier=.78 if species in ('elm','oak') else 1.,
                               width_multiplier=1.,force_lod0=species in ('pine','spruce'))
    replacements.append(r)
defaults.set_editor_property('scenery_replacements',replacements)
save(defaults)
catalog=load('/Game/DAoC/Catalogs/DA_ClientAssets')
catalog.set_editor_property('default_enhancement_settings',defaults)
save(catalog)

# Keep authored zone choices; update only superseded willow/conifer placeholders.
# Copy external references on all local foliage and terrain overrides into the library.
mask_report={r['id']:r for r in json.loads((OUT/'masks.json').read_text()) if 'error' not in r}
species_by_name={r['nif']:r['species'] for r in inventory}
profiles=[str(d.package_name) for folder in ('/Game/DAoC/ZoneProfiles','/Game/DAoC/ClassicZones')
          for d in registry.get_assets_by_path(folder,recursive=True) if str(d.asset_class_path.asset_name)=='DaocZoneProfile']
profile_report=[]
for path in profiles:
    p=load(path);zone=p.get_editor_property('zone_id')
    local=[]
    for r in p.get_editor_property('scenery_replacements'):
        name=Path(str(r.nif_name)).stem.lower()
        if species_by_name.get(name) in ('willow','pine','spruce'):
            # Existing Black Alder placeholder now inherits the correct shared species.
            if r.mesh and '/BlackAlder/' in package(r.mesh):continue
        if r.mesh and editor.does_asset_exist(owned(package(r.mesh))):r.set_editor_property('mesh',load(owned(package(r.mesh))))
        local.append(r)
    p.set_editor_property('scenery_replacements',local)
    p.set_editor_property('ground_cover_meshes',[load(owned(package(m))) if editor.does_asset_exist(owned(package(m))) else m
                                              for m in p.get_editor_property('ground_cover_meshes')])
    old=p.get_editor_property('enhanced_terrain_material')
    if old and editor.does_asset_exist(owned(package(old))):p.set_editor_property('enhanced_terrain_material',load(owned(package(old))))
    # Explicit Camelot ground cover remains intact; other zones inherit the new library.
    if zone in mask_report:
        folder=OUT/'masks'/str(zone)
        samples=list((folder/'grass.bin').read_bytes());width=256
        assert ue.DaocTerrainTexturesCommandlet.set_profile_ground_cover_mask(p,width,samples)
        if mask_report[zone]['enhancedTerrain'] and not p.get_editor_property('enhanced_terrain_material'):
            task=ue.AssetImportTask()
            for key,value in dict(filename=str(folder/'weights.png'),destination_path=SETTINGS+'/TerrainWeights',
                destination_name='T_Weights_%03d'%zone,automated=True,replace_existing=True,save=False).items():
                task.set_editor_property(key,value)
            tools.import_asset_tasks([task])
            tex=load(SETTINGS+'/TerrainWeights/'+task.destination_name)
            tex.set_editor_property('srgb',False)
            tex.set_editor_property('compression_settings',ue.TextureCompressionSettings.TC_MASKS)
            tex.set_editor_property('address_x',ue.TextureAddress.TA_CLAMP)
            tex.set_editor_property('address_y',ue.TextureAddress.TA_CLAMP)
            save(tex);p.set_editor_property('enhanced_terrain_weights',tex)
    save(p)
    profile_report.append({'path':path,'id':zone,'mask':p.get_editor_property('ground_cover_mask_width')})
    ue.log('DAOC_SHARED_PROFILE_SAVED '+path)
    del p,local
    gc.collect();ue.SystemLibrary.collect_garbage()

# Graph audit reports every copied package and its remaining external dependencies.
options=ue.AssetRegistryDependencyOptions(include_soft_package_references=True,include_hard_package_references=True)
registry.scan_paths_synchronous([LIB],force_rescan=True)
copied=[str(d.package_name) for d in registry.get_assets_by_path(LIB,recursive=True)]
external=[]
for path in copied:
    for dep in registry.get_dependencies(path,options):
        dep=str(dep)
        if dep.startswith('/Game/') and not dep.startswith(LIB+'/'):external.append({'asset':path,'dependency':dep})
report={'copiedPackages':copied,'externalLibraryReferences':external,'profiles':profile_report,
        'defaultSettings':package(defaults),'replacementNifs':len(replacements),'grassMeshes':[owned(p) for p in grass]}
(OUT/'applied.json').write_text(json.dumps(report,indent=2))
assert not external,'Owned foliage retains source pack references; see applied.json'
ue.log('DAOC_SHARED_FOLIAGE_COMPLETE packages=%d profiles=%d'%(len(copied),len(profiles)))
