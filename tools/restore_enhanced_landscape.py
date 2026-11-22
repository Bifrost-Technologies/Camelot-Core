"""Restore the original enhanced grass surface and give inland Albion brown dirt.
Uses only DAoC-owned textures; source packs are unchanged. No test suite is run.
"""
from pathlib import Path
exec((Path(__file__).parent/'apply_terrain_quality.py').read_text().split('sources={}')[0],globals())
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'artifacts/current-fixes';OUT.mkdir(exist_ok=True)
LIB='/Game/DAoC/Foliage/Library'
def owned(path):
 target=ASSETS+'/Library/'+path.rsplit('/',1)[1]
 a=ue.load_asset(target) or editor.duplicate_asset(path,target)
 if not a:raise RuntimeError('Missing owned texture '+path)
 a.set_editor_property('virtual_texture_streaming',False);a.set_editor_property('lod_bias',0);save(a);return a
grass=owned(LIB+'/GrassLandscape/Textures/4k/gl1_ground_IV_albedo')
grass_n=owned(LIB+'/GrassLandscape/Textures/4k/gl1_ground_IV_normal')
soil=owned(LIB+'/PN_FoliageCollection/Textures/LandscapeTextures/ground_II_albedo')
soil_n=owned(LIB+'/PN_FoliageCollection/Textures/LandscapeTextures/ground_II_normal')
empty=load(ASSETS+'/Masks/T_EmptyWeights')
g=Graph(ASSETS+'/Enhanced/M_EnhancedOutdoor');zu=g.node(ue.MaterialExpressionTextureCoordinate)
world=g.node(ue.MaterialExpressionWorldPosition);xy=g.node(ue.MaterialExpressionComponentMask,r=True,g=True);g.link(world,xy,'')
uv=g.op(ue.MaterialExpressionMultiply,xy,g.param('GroundUVScale',.0025))
w=g.sample(empty,zu,mask=True,param='GroundWeights',clamp=True);cs=[g.channel(w,i) for i in range(4)]
total=g.op(ue.MaterialExpressionAdd,g.op(ue.MaterialExpressionAdd,cs[0],cs[1]),g.op(ue.MaterialExpressionAdd,cs[2],cs[3]))
den=g.op(ue.MaterialExpressionMax,total,g.constant(1));cs=[g.op(ue.MaterialExpressionDivide,c,den) for c in cs]
res=g.op(ue.MaterialExpressionSubtract,g.constant(1),g.op(ue.MaterialExpressionMin,total,g.constant(1)))
original=g.sample(load(ASSETS+'/Classic/Textures/T_lightgrass2'),zu,param='ZoneDiffuse',clamp=True)
color=g.op(ue.MaterialExpressionMultiply,original,res)
flat=g.node(ue.MaterialExpressionConstant3Vector,constant=ue.LinearColor(0,0,1,1));normal=g.op(ue.MaterialExpressionMultiply,flat,res)
layer_data=[('Grass',grass,grass_n,ue.LinearColor(1,1,1,1),.35),('Soil',soil,soil_n,ue.LinearColor(.85,.72,.58,1),.45),('Rock',load(ASSETS+'/Library/T_DetailedStone_Albedo'),load(ASSETS+'/Library/T_DetailedStone_Normal'),ue.LinearColor(1,1,1,1),.65),('Sand',load(ASSETS+'/Library/T_Wake_Sand_Albedo'),load(ASSETS+'/Library/T_Wake_Sand_Normal'),ue.LinearColor(1,1,1,1),.3)]
for (name,c,n,tint,strength),weight in zip(layer_data,cs):
 tintnode=g.node(ue.MaterialExpressionVectorParameter,parameter_name=name+'Tint',default_value=tint)
 rgb=g.op(ue.MaterialExpressionMultiply,g.sample(c,uv,param=name+'Diffuse'),tintnode)
 color=g.op(ue.MaterialExpressionAdd,color,g.op(ue.MaterialExpressionMultiply,rgb,weight))
 normaltex=g.sample(n,uv,normal=True,param=name+'Normal')
 blend=g.node(ue.MaterialExpressionLinearInterpolate);g.link(flat,blend,'A');g.link(normaltex,blend,'B');g.link(g.param(name+'NormalStrength',strength),blend,'Alpha')
 normal=g.op(ue.MaterialExpressionAdd,normal,g.op(ue.MaterialExpressionMultiply,blend,weight))
unit=g.node(ue.MaterialExpressionNormalize);g.link(normal,unit,'')
parent=g.finish(color,unit,g.param('GroundRoughness',1.))
# Inland Camelot's sandy-looking agricultural/path patches receive the same brown soil surface.
albion=create(ASSETS+'/Enhanced/MI_CamelotHills',ue.MaterialInstanceConstant,ue.MaterialInstanceConstantFactoryNew());mel.set_material_instance_parent(albion,parent)
for name,t in [('SandDiffuse',soil),('SandNormal',soil_n)]:mel.set_material_instance_texture_parameter_value(albion,name,t)
mel.set_material_instance_vector_parameter_value(albion,'SandTint',ue.LinearColor(.85,.72,.58,1));mel.update_material_instance(albion);save(albion)
defaults=load('/Game/DAoC/Foliage/Settings/DA_DefaultOutdoorEnhancement');defaults.set_editor_property('enhanced_terrain_material',parent)
defaults.set_editor_property('ground_cover_spacing',60.);defaults.set_editor_property('ground_cover_cull_distance',4000.);save(defaults)
registry=ue.AssetRegistryHelpers.get_asset_registry();registry.search_all_assets(True);profiles=[]
for folder in ['/Game/DAoC/ClassicZones','/Game/DAoC/ZoneProfiles']:
 for d in registry.get_assets_by_path(folder,recursive=True):
  if str(d.asset_class_path.asset_name)!='DaocZoneProfile':continue
  p=d.get_asset();z=p.get_editor_property('zone_id');export=p.get_editor_property('export_directory')
  if export and Path(export).name.lower()!=f'zone{z:03d}':raise RuntimeError('Incorrect zone export '+str(d.package_name))
  if z==0:p.set_editor_property('enhanced_terrain_material',albion)
  if p.get_editor_property('ground_cover_meshes'):
   p.set_editor_property('ground_cover_spacing',min(45.,p.get_editor_property('ground_cover_spacing')))
   p.set_editor_property('ground_cover_cull_distance',4000.)
  save(p);profiles.append(dict(path=str(d.package_name),zone=z,export=export))
# Save existing preview maps with their profiles so opening the map also displays the change.
levels=ue.get_editor_subsystem(ue.LevelEditorSubsystem)
for path in ['/Game/CamelotHills','/Game/DAoC/Maps/DAoCWorld','/Game/DAoC/Maps/DAoCGameplay']:
 if not levels.load_level(path):continue
 for a in ue.get_editor_subsystem(ue.EditorActorSubsystem).get_all_level_actors():
  if isinstance(a,ue.DaocZoneActor):
   a.set_editor_property('enhanced_terrain_material',albion if a.get_editor_property('zone_id')==0 else parent)
   a.set_editor_property('ground_cover_spacing',45.);a.set_editor_property('ground_cover_cull_distance',4000.)
 assert levels.save_current_level()
(OUT/'landscape-applied.json').write_text(json.dumps(dict(profiles=profiles,grass=grass.get_path_name(),soil=soil.get_path_name(),densitySpacing=60,cullEnd=4000),indent=2))
ue.log('LANDSCAPE_RESTORATION_COMPLETE')
