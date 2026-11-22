"""Build native classic terrain and shared enhanced layers. Run with UE Python commandlet.

Assets are owned by /Game/DAoC/Terrain; source packs and the Vivaion project stay unchanged.
"""
import json,math,gc
from pathlib import Path
import unreal as ue
OUT=Path(__file__).resolve().parents[1]/'artifacts/terrain-quality'
ASSETS='/Game/DAoC/Terrain'
editor=ue.get_editor_subsystem(ue.EditorAssetSubsystem)
tools=ue.AssetToolsHelpers.get_asset_tools();mel=ue.MaterialEditingLibrary
manifest=json.loads((OUT/'manifest.json').read_text())

def save(a):
    if not editor.save_loaded_asset(a,only_if_is_dirty=False):raise RuntimeError('Save failed '+a.get_path_name())

def load(path):
    a=ue.load_asset(path)
    if not a:raise RuntimeError('Missing '+path)
    return a

def create(path,cls,factory):
    return ue.load_asset(path) or tools.create_asset(path.rsplit('/',1)[1],path.rsplit('/',1)[0],cls,factory)

def quality(t,mask=False):
    t.set_editor_property('srgb',not mask)
    t.set_editor_property('max_texture_size',8192)
    t.set_editor_property('virtual_texture_streaming',False)
    t.set_editor_property('lod_bias',0)
    t.set_editor_property('filter',ue.TextureFilter.TF_DEFAULT)
    t.set_editor_property('mip_gen_settings',ue.TextureMipGenSettings.TMGS_SIMPLE_AVERAGE if mask else ue.TextureMipGenSettings.TMGS_SHARPEN4)
    if mask:
        t.set_editor_property('compression_settings',ue.TextureCompressionSettings.TC_MASKS)
        t.set_editor_property('address_x',ue.TextureAddress.TA_CLAMP);t.set_editor_property('address_y',ue.TextureAddress.TA_CLAMP)
    save(t);return t

def import_texture(file,path,mask=False):
    if editor.does_asset_exist(path):return load(path)
    task=ue.AssetImportTask()
    for key,value in dict(filename=str(file),destination_path=path.rsplit('/',1)[0],destination_name=path.rsplit('/',1)[1],automated=True,replace_existing=True,save=False).items():task.set_editor_property(key,value)
    tools.import_asset_tasks([task]);return quality(load(path),mask)

class Graph:
    def __init__(self,path):
        self.material=create(path,ue.Material,ue.MaterialFactoryNew());self.count=0
        mel.delete_all_material_expressions(self.material)
        self.material.set_editor_property('two_sided',False)
    def node(self,cls,**properties):
        n=mel.create_material_expression(self.material,cls,-1800+(self.count%8)*200,(self.count//8)*180);self.count+=1
        for k,v in properties.items():n.set_editor_property(k,v)
        return n
    def link(self,a,b,pin,output=''):
        if not mel.connect_material_expressions(a,output,b,pin):raise RuntimeError('Connection '+pin)
    def op(self,cls,a,b):
        n=self.node(cls);self.link(a,n,'A');self.link(b,n,'B');return n
    def constant(self,v):return self.node(ue.MaterialExpressionConstant,r=v)
    def param(self,name,v):return self.node(ue.MaterialExpressionScalarParameter,parameter_name=name,default_value=v)
    def channel(self,a,c,output='RGBA'):
        n=self.node(ue.MaterialExpressionComponentMask,r=c==0,g=c==1,b=c==2,a=c==3);self.link(a,n,'',output);return n
    def sample(self,t,uv,mask=False,normal=False,param=None,clamp=False):
        n=self.node(ue.MaterialExpressionTextureSampleParameter2D if param else ue.MaterialExpressionTextureSample,texture=t,
            sampler_type=ue.MaterialSamplerType.SAMPLERTYPE_NORMAL if normal else ue.MaterialSamplerType.SAMPLERTYPE_MASKS if mask else ue.MaterialSamplerType.SAMPLERTYPE_COLOR,
            sampler_source=ue.SamplerSourceMode.SSM_CLAMP_WORLD_GROUP_SETTINGS if clamp else ue.SamplerSourceMode.SSM_WRAP_WORLD_GROUP_SETTINGS)
        if param:n.set_editor_property('parameter_name',param)
        self.link(uv,n,'');return n
    def finish(self,color,normal=None,rough=None):
        mel.connect_material_property(color,'',ue.MaterialProperty.MP_BASE_COLOR)
        mel.connect_material_property(rough or self.param('ZoneRoughness',1.),'',ue.MaterialProperty.MP_ROUGHNESS)
        mel.connect_material_property(self.constant(0.),'',ue.MaterialProperty.MP_SPECULAR)
        mel.connect_material_property(self.constant(0.),'',ue.MaterialProperty.MP_METALLIC)
        if normal:mel.connect_material_property(normal,'',ue.MaterialProperty.MP_NORMAL)
        mel.recompile_material(self.material);save(self.material);return self.material

sources={}
for name,source in manifest['sources'].items():sources[name]=import_texture(source['file'],ASSETS+'/Classic/Textures/T_'+name)

# Copy individual textures rather than retaining material references to removable packs.
def owned(source):
    path=ASSETS+'/Library/'+source.rsplit('/',1)[1]
    a=ue.load_asset(path) or editor.duplicate_asset(source,path)
    if not a:raise RuntimeError('Copy failed '+source)
    a.set_editor_property('max_texture_size',8192);a.set_editor_property('lod_bias',0);a.set_editor_property('virtual_texture_streaming',False);save(a);return a

layers=[]
for folder,prefix in [('T_Wake_Soil_01_Grassy','T_Wake_Soil_01_Grassy'),('T_Wake_Soil_01','T_Wake_Soil_01'),('T_Tropical_DetailedStone','T_DetailedStone'),('T_Wake_Sand','T_Wake_Sand')]:
    root='/Game/Tropical/Textures/Surfaces/'+folder+'/'+prefix
    color=owned(root+'_Albedo');normal=owned(root+'_Normal')
    rough=owned(root+'_Roughness') if editor.does_asset_exist(root+'_Roughness') else None
    if rough:
        rough.set_editor_property('srgb',False);rough.set_editor_property('compression_settings',ue.TextureCompressionSettings.TC_MASKS);save(rough)
    layers.append((color,normal,rough))
summer_color=owned('/Game/PN_interactiveSpruceForest/Textures/MasterTextures/GroundTextures/ground_A')
summer_normal=owned('/Game/PN_interactiveSpruceForest/Textures/MasterTextures/GroundTextures/ground_N')
# Transparent black semantic weights retain original diffuse when a zone has no layer map.
from_png=OUT/'empty-weights.png'
empty=import_texture(from_png,ASSETS+'/Masks/T_EmptyWeights',True)

g=Graph(ASSETS+'/Enhanced/M_EnhancedOutdoor')
zone_uv=g.node(ue.MaterialExpressionTextureCoordinate)
world=g.node(ue.MaterialExpressionWorldPosition)
xy=g.node(ue.MaterialExpressionComponentMask,r=True,g=True);g.link(world,xy,'')
uv=g.op(ue.MaterialExpressionMultiply,xy,g.param('GroundUVScale',.0025))
w=g.sample(empty,zone_uv,mask=True,param='GroundWeights',clamp=True)
channels=[g.channel(w,i) for i in range(4)]
total=g.op(ue.MaterialExpressionAdd,g.op(ue.MaterialExpressionAdd,channels[0],channels[1]),g.op(ue.MaterialExpressionAdd,channels[2],channels[3]))
den=g.op(ue.MaterialExpressionMax,total,g.constant(1.))
channels=[g.op(ue.MaterialExpressionDivide,c,den) for c in channels]
residual=g.op(ue.MaterialExpressionSubtract,g.constant(1.),g.op(ue.MaterialExpressionMin,total,g.constant(1.)))
atlas=next(iter(sources.values()))
original=g.sample(atlas,zone_uv,param='ZoneDiffuse',clamp=True)
color=g.op(ue.MaterialExpressionMultiply,original,residual)
flat=g.node(ue.MaterialExpressionConstant3Vector,constant=ue.LinearColor(0,0,1,1))
normal=g.op(ue.MaterialExpressionMultiply,flat,residual)
rough=g.op(ue.MaterialExpressionMultiply,g.constant(1.),residual)
for name,(c,n,r),weight in zip(('Grass','Soil','Rock','Sand'),layers,channels):
    color=g.op(ue.MaterialExpressionAdd,color,g.op(ue.MaterialExpressionMultiply,g.sample(c,uv,param=name+'Diffuse'),weight))
    normal=g.op(ue.MaterialExpressionAdd,normal,g.op(ue.MaterialExpressionMultiply,g.sample(n,uv,normal=True,param=name+'Normal'),weight))
    rv=g.sample(r,uv,mask=True,param=name+'Roughness') if r else g.constant(.95)
    if r:rv=g.channel(rv,0)
    rough=g.op(ue.MaterialExpressionAdd,rough,g.op(ue.MaterialExpressionMultiply,rv,weight))
normal_unit=g.node(ue.MaterialExpressionNormalize);g.link(normal,normal_unit,'')
rough=g.op(ue.MaterialExpressionMax,rough,g.constant(.8))
parent=g.finish(color,normal_unit,rough)
forest=create(ASSETS+'/Enhanced/MI_EnhancedForest',ue.MaterialInstanceConstant,ue.MaterialInstanceConstantFactoryNew())
mel.set_material_instance_parent(forest,parent)
mel.set_material_instance_texture_parameter_value(forest,'GrassDiffuse',summer_color)
mel.set_material_instance_texture_parameter_value(forest,'GrassNormal',summer_normal)
mel.update_material_instance(forest);save(forest)
defaults=load('/Game/DAoC/Foliage/Settings/DA_DefaultOutdoorEnhancement')
defaults.set_editor_property('enhanced_terrain_material',parent);save(defaults)

registry=ue.AssetRegistryHelpers.get_asset_registry();registry.search_all_assets(True)
profiles={}
for folder in ('/Game/DAoC/ClassicZones','/Game/DAoC/ZoneProfiles'):
    for data in registry.get_assets_by_path(folder,recursive=True):
        if str(data.asset_class_path.asset_name)!='DaocZoneProfile':continue
        profile=data.get_asset();profiles.setdefault(profile.get_editor_property('zone_id'),[]).append(str(data.package_name))
report=[]
for z in manifest['zones']:
    if 'error' in z or z['id'] not in profiles:continue
    if any(abs(a['rotation'])>1e-5 for a in z['layers']):
        ue.log_warning('Retaining classic atlas for rotated UV zone '+str(z['id']))
        ew=import_texture(z['enhancedWeights'],ASSETS+f'/Masks/T_EnhancedZone{z["id"]:03d}',True)
        for path in profiles[z['id']]:
            p=load(path);p.set_editor_property('enhanced_terrain_weights',ew);p.set_editor_property('enhanced_terrain_material',None);save(p)
        report.append(dict(zone=z['id'],profiles=profiles[z['id']],classic='retained atlas: rotated UV convention',layers=0))
        continue
    masks=[import_texture(f,ASSETS+f'/Classic/Masks/T_{z["id"]:03d}_{i}',True) for i,f in enumerate(z['masks'])]
    g=Graph(ASSETS+f'/Classic/Materials/M_ClassicZone{z["id"]:03d}')
    zone_uv=g.node(ue.MaterialExpressionTextureCoordinate)
    sampled=[g.sample(t,zone_uv,mask=True,clamp=True) for t in masks]
    result=None;sum_weight=None
    for a in z['layers']:
        count=a['repeat'];sx,sy=a['scale'];ox,oy=a['offset']
        if a['tiled'] and abs(count-round(count))<1e-5:
            coords=g.node(ue.MaterialExpressionTextureCoordinate,u_tiling=8*count*sx,v_tiling=8*count*sy)
        elif a['tiled']:
            local=g.node(ue.MaterialExpressionFrac);g.link(g.node(ue.MaterialExpressionTextureCoordinate,u_tiling=8.,v_tiling=8.),local,'')
            scale=g.node(ue.MaterialExpressionConstant2Vector,r=count*sx,g=count*sy)
            coords=g.op(ue.MaterialExpressionMultiply,local,scale)
        else:coords=g.node(ue.MaterialExpressionTextureCoordinate,u_tiling=sx,v_tiling=sy)
        offset=g.node(ue.MaterialExpressionConstant2Vector,r=ox*sx*count,g=oy*sy*count)
        coords=g.op(ue.MaterialExpressionAdd,coords,offset)
        c=g.sample(sources[a['name']],coords,clamp=not a['tiled'])
        weight=g.channel(sampled[a['mask']],a['channel'])
        contribution=g.op(ue.MaterialExpressionMultiply,c,weight)
        result=contribution if result is None else g.op(ue.MaterialExpressionAdd,result,contribution)
        sum_weight=weight if sum_weight is None else g.op(ue.MaterialExpressionAdd,sum_weight,weight)
    result=g.op(ue.MaterialExpressionDivide,result,g.op(ue.MaterialExpressionMax,sum_weight,g.constant(.001)))
    classic=g.finish(result)
    enhanced_weights=import_texture(z['enhancedWeights'],ASSETS+f'/Masks/T_EnhancedZone{z["id"]:03d}',True)
    for path in profiles[z['id']]:
        profile=load(path);profile.set_editor_property('original_terrain_material',classic)
        profile.set_editor_property('enhanced_terrain_weights',enhanced_weights)
        current=profile.get_editor_property('enhanced_terrain_material')
        if current is None or '/DAoC/Enhanced/' in current.get_path_name():profile.set_editor_property('enhanced_terrain_material',None)
        profile.set_editor_property('terrain_roughness',1.);save(profile)
    report.append(dict(zone=z['id'],profiles=profiles[z['id']],classic=classic.get_path_name(),layers=len(z['layers'])))
    (OUT/'applied.json').write_text(json.dumps(dict(zones=report,default=parent.get_path_name(),forest=forest.get_path_name()),indent=2))
    ue.log('NATIVE_TERRAIN_APPLIED '+str(z['id']))
    del g,classic,masks,enhanced_weights,profile
    gc.collect()
# Save editor-preview appearance; gameplay subsequently selects the current zone profile.
levels=ue.get_editor_subsystem(ue.LevelEditorSubsystem)
for level in ('/Game/CamelotHills','/Game/DAoC/Maps/DAoCWorld','/Game/DAoC/Maps/DAoCGameplay'):
    if not levels.load_level(level):continue
    for actor in ue.get_editor_subsystem(ue.EditorActorSubsystem).get_all_level_actors():
        if not isinstance(actor,ue.DaocZoneActor):continue
        zone=actor.get_editor_property('zone_id')
        if zone in profiles:
            p=load(profiles[zone][-1]);actor.set_editor_property('terrain_texture_material',p.get_editor_property('original_terrain_material'))
            actor.set_editor_property('enhanced_terrain_material',parent)
    if not levels.save_current_level():raise RuntimeError('Map save '+level)
ue.log('TERRAIN_QUALITY_COMPLETE '+str(len(report)))
