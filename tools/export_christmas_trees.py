"""Run with Blender 5.2 --factory-startup --background --disable-autoexec pack.blend --python this_file."""
import bpy,json,re
from pathlib import Path
from mathutils import Vector,Matrix
OUT=Path(r'D:\CamelotCore\artifacts\christmas-trees\prepared')
(OUT/'textures').mkdir(parents=True,exist_ok=True);(OUT/'meshes').mkdir(exist_ok=True)
IMAGES=['BarkAlbedo.png','Bark_normal.png','Bark_MRAO.png','BrunchesAlbedo.png','Brunches_normal.png','Brunches_MRAO.png','Brunches_SS.png']
for name in IMAGES:
 image=bpy.data.images.get(name)
 if not image:raise RuntimeError('Missing tree texture '+name)
 target=OUT/'textures'/name
 if image.packed_file:target.write_bytes(image.packed_file.data)
 else:
  image.filepath_raw=str(target);image.file_format='PNG';image.save()
manifest={'source':bpy.data.filepath,'blender':bpy.app.version_string,'textures':IMAGES,'trees':[]}
bpy.ops.preferences.addon_enable(module='io_scene_fbx')
bpy.context.scene.unit_settings.system='METRIC';bpy.context.scene.unit_settings.scale_length=1
for source in sorted([o for o in bpy.data.objects if o.type=='MESH' and o.name.endswith('_LOD0')],key=lambda o:o.parent.name):
 group=source.parent.name
 match=re.match(r'(Large|Medium|Small) tree_(\d+)$',group)
 if not match:raise RuntimeError('Unknown tree variant '+group)
 asset='SM_ChristmasTree_'+match[1]+'_'+match[2].zfill(2)
 stem=source.name[:-4];lods=[]
 # All scene layout translations are removed; retain the authored rotation/scale.
 orientation=source.matrix_world.copy();orientation.translation=Vector((0,0,0))
 base_z=min((orientation@v.co).z for v in source.data.vertices)
 for lod in range(3):
  original=bpy.data.objects.get(stem+'LOD'+str(lod))
  if not original:raise RuntimeError('Missing modeled LOD '+str(lod)+' for '+group)
  evaluated=original.evaluated_get(bpy.context.evaluated_depsgraph_get())
  mesh=bpy.data.meshes.new_from_object(evaluated,preserve_all_data_layers=True,depsgraph=bpy.context.evaluated_depsgraph_get())
  transform=original.matrix_world.copy();transform.translation=Vector((0,0,-base_z));mesh.transform(transform);mesh.update()
  obj=bpy.data.objects.new(asset+'_LOD'+str(lod),mesh);bpy.context.collection.objects.link(obj)
  bpy.ops.object.select_all(action='DESELECT');obj.select_set(True);bpy.context.view_layer.objects.active=obj
  target=OUT/'meshes'/(asset+'_LOD'+str(lod)+'.fbx')
  bpy.ops.export_scene.fbx(filepath=str(target),use_selection=True,object_types={'MESH'},global_scale=1,apply_unit_scale=True,apply_scale_options='FBX_SCALE_UNITS',axis_forward='-Y',axis_up='Z',use_mesh_modifiers=True,mesh_smooth_type='FACE',use_triangles=True,use_tspace=True,add_leaf_bones=False,bake_anim=False,path_mode='STRIP',embed_textures=False)
  vertices=[v.co for v in mesh.vertices]
  lods.append({'file':str(target),'triangles':sum(len(p.vertices)-2 for p in mesh.polygons),'materials':[m.name for m in mesh.materials],'height_m':max(v.z for v in vertices)-min(v.z for v in vertices)})
  bpy.data.objects.remove(obj,do_unlink=True);bpy.data.meshes.remove(mesh)
 manifest['trees'].append({'asset':asset,'variant':group,'lods':lods})
(OUT/'manifest.json').write_text(json.dumps(manifest,indent=2))
print('TREE_EXPORT_COMPLETE',len(manifest['trees']),'trees with 3 modeled LODs each, 7 original packed textures.')
