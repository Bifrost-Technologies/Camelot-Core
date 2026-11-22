"""Unreal Python commandlet: import prepared Christmas tree meshes/materials into owned game content."""
import unreal as ue,json
from pathlib import Path
PREPARED=Path(r'D:\CamelotCore\artifacts\christmas-trees\prepared')
BASE='/Game/DAoC/Foliage/ChristmasTrees'
manifest=json.loads((PREPARED/'manifest.json').read_text())
assets=ue.AssetToolsHelpers.get_asset_tools();editor=ue.EditorAssetLibrary;mel=ue.MaterialEditingLibrary
sme=ue.get_editor_subsystem(ue.StaticMeshEditorSubsystem) or ue.new_object(ue.StaticMeshEditorSubsystem)
report={'folder':BASE,'textures':[],'materials':[],'trees':[]}
def load(path):
 return editor.load_asset(path) if editor.does_asset_exist(path) else None
def save(a):
 if not editor.save_loaded_asset(a,False):raise RuntimeError('Could not save '+a.get_path_name())
def import_file(file,folder,name,options=None,factory=None):
 task=ue.AssetImportTask();task.filename=str(file);task.destination_path=folder;task.destination_name=name
 task.automated=True;task.replace_existing=False;task.save=True
 if options:task.options=options
 if factory:task.factory=factory
 assets.import_asset_tasks([task])
 result=load(folder+'/'+name)
 if not result:raise RuntimeError('Import failed: '+str(file))
 return result
textures={}
for file in manifest['textures']:
 stem=Path(file).stem.replace('Brunches','Branches');name='T_ChristmasTree_'+stem
 t=load(BASE+'/Textures/'+name) or import_file(PREPARED/'textures'/file,BASE+'/Textures',name)
 normal='_normal' in file;mask='_MRAO' in file
 t.set_editor_property('srgb',not (normal or mask));t.set_editor_property('lod_bias',0)
 t.set_editor_property('compression_settings',ue.TextureCompressionSettings.TC_NORMALMAP if normal else ue.TextureCompressionSettings.TC_MASKS if mask else ue.TextureCompressionSettings.TC_DEFAULT)
 if normal:t.set_editor_property('flip_green_channel',True) # Blender tangent normals are OpenGL; UE uses DirectX.
 save(t);textures[file]=t;report['textures'].append(t.get_path_name())
def node(m,kind,**values):
 e=mel.create_material_expression(m,kind)
 for k,v in values.items():e.set_editor_property(k,v)
 return e
def sample(m,file):
 kind=ue.MaterialSamplerType.SAMPLERTYPE_NORMAL if '_normal' in file else ue.MaterialSamplerType.SAMPLERTYPE_MASKS if '_MRAO' in file else ue.MaterialSamplerType.SAMPLERTYPE_COLOR
 return node(m,ue.MaterialExpressionTextureSample,texture=textures[file],sampler_type=kind)
def material(name,prefix,foliage):
 path=BASE+'/Materials/'+name
 m=load(path)
 if not m:m=assets.create_asset(name,BASE+'/Materials',ue.Material,ue.MaterialFactoryNew())
 else:mel.delete_all_material_expressions(m)
 if not m:raise RuntimeError('Material creation failed '+name)
 m.set_editor_property('two_sided',foliage)
 if foliage:
  m.set_editor_property('blend_mode',ue.BlendMode.BLEND_MASKED)
  m.set_editor_property('opacity_mask_clip_value',.333)
  m.set_editor_property('shading_model',ue.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
 color=sample(m,prefix+'Albedo.png');normal=sample(m,prefix+'_normal.png');mrao=sample(m,prefix+'_MRAO.png')
 mel.connect_material_property(color,'RGB',ue.MaterialProperty.MP_BASE_COLOR)
 mel.connect_material_property(normal,'RGB',ue.MaterialProperty.MP_NORMAL)
 rough=node(m,ue.MaterialExpressionMax,const_b=.7)
 mel.connect_material_expressions(mrao,'G',rough,'A');mel.connect_material_property(rough,'',ue.MaterialProperty.MP_ROUGHNESS)
 mel.connect_material_property(mrao,'B',ue.MaterialProperty.MP_AMBIENT_OCCLUSION)
 metal=node(m,ue.MaterialExpressionConstant,r=0.)
 spec=node(m,ue.MaterialExpressionConstant,r=0. if foliage else .1)
 mel.connect_material_property(metal,'',ue.MaterialProperty.MP_METALLIC);mel.connect_material_property(spec,'',ue.MaterialProperty.MP_SPECULAR)
 if foliage:
  mel.connect_material_property(color,'A',ue.MaterialProperty.MP_OPACITY_MASK)
  ss=sample(m,'Brunches_SS.png');mel.connect_material_property(ss,'RGB',ue.MaterialProperty.MP_SUBSURFACE_COLOR)
 mel.layout_material_expressions(m);mel.recompile_material(m);save(m);return m
bark=material('M_ChristmasTree_Bark','Bark',False)
branches=material('M_ChristmasTree_Foliage','Brunches',True)
report['materials']=[bark.get_path_name(),branches.get_path_name()]
for tree in manifest['trees']:
 name=tree['asset'];path=BASE+'/Meshes/'+name
 mesh=load(path)
 if not mesh:
  opts=ue.FbxImportUI();opts.import_mesh=True;opts.import_as_skeletal=False;opts.import_materials=False;opts.import_textures=False;opts.import_animations=False
  opts.mesh_type_to_import=ue.FBXImportType.FBXIT_STATIC_MESH;opts.automated_import_should_detect_type=False
  data=opts.static_mesh_import_data;data.combine_meshes=True;data.auto_generate_collision=False;data.generate_lightmap_u_vs=True
  data.normal_import_method=ue.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
  data.convert_scene=True;data.convert_scene_unit=True;data.import_mesh_lods=False
  mesh=import_file(tree['lods'][0]['file'],BASE+'/Meshes',name,opts,ue.FbxFactory())
 for lod in (1,2):
  if sme.get_lod_count(mesh)<=lod:
   result=sme.import_lod(mesh,lod,tree['lods'][lod]['file'])
   if result!=lod:raise RuntimeError('Failed to import LOD '+str(lod)+' into '+name)
 for i,slot in enumerate(mesh.get_editor_property('static_materials')):
  slot_name=str(slot.get_editor_property('material_slot_name')).lower()
  if 'bark' in slot_name:mesh.set_material(i,bark)
  elif 'brunch' in slot_name or 'branch' in slot_name:mesh.set_material(i,branches)
  else:raise RuntimeError('Unexpected material slot '+slot_name+' in '+name)
 settings=mesh.get_editor_property('nanite_settings');settings.enabled=False;mesh.set_editor_property('nanite_settings',settings)
 sme.set_lod_screen_sizes(mesh,[1.,.3,.12]);save(mesh)
 bounds=mesh.get_bounding_box();height=bounds.max.z-bounds.min.z
 if abs(height-tree['lods'][0]['height_m']*100)>2:raise RuntimeError('Unexpected import units/orientation for '+name+': height '+str(height))
 report['trees'].append({'mesh':mesh.get_path_name(),'variant':tree['variant'],'lod_count':sme.get_lod_count(mesh),'height_cm':height,'minimum_z':bounds.min.z,'materials':[bark.get_path_name(),branches.get_path_name()]})
 ue.log('CHRISTMAS_TREE_IMPORTED '+name)
(PREPARED.parent/'unreal-import.json').write_text(json.dumps(report,indent=2))
ue.log('CHRISTMAS_TREES_COMPLETE: 9 trees, 3 modeled LODs each; no zone profile changes.')
