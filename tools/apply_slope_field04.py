"""Apply Field 04 pines and verify terrain-aligned ground cover and rollback."""
import json
from pathlib import Path
import unreal as ue
ROOT=Path(r'D:\CamelotCore\tests\build')
levels=ue.get_editor_subsystem(ue.LevelEditorSubsystem)
assert levels.load_level('/Game/CamelotHills')
actor=next(a for a in ue.get_editor_subsystem(ue.EditorActorSubsystem).get_all_level_actors() if isinstance(a,ue.DaocZoneActor))
replacements=list(actor.get_editor_property('scenery_replacements'))
replacements=[r for r in replacements if str(r.nif_name).lower()!='bpinea']
pine=ue.DaocSceneryReplacement()
pine.set_editor_property('nif_name','bpinea')
pine.set_editor_property('mesh',ue.load_asset('/Game/BlackAlder/Geometry/SimpleWind/SM_BlackAlder_Field_04'))
pine.set_editor_property('height_multiplier',.78)
pine.set_editor_property('width_multiplier',1.)
replacements.append(pine)
actor.set_editor_property('scenery_replacements',replacements)
actor.rebuild_zone()
width=actor.get_editor_property('terrain_width')
height=actor.get_editor_property('terrain_height')
samples=actor.get_editor_property('terrain_height_samples')
unit=actor.get_editor_property('world_units_per_daoc_unit')
def cell(x,y):
    x,y=x/unit,y/unit
    if not (0<=x<=width-1 and 0<=y<=height-1):return None
    cx,cy=min(int(x),width-2),min(int(y),height-2)
    tl,tr=samples[cy*width+cx],samples[cy*width+cx+1]
    bl,br=samples[(cy+1)*width+cx],samples[(cy+1)*width+cx+1]
    return x-cx,y-cy,tl,tr,bl,br
def surface(x,y):
    c=cell(x,y)
    if c is None:return None
    dx,dy,tl,tr,bl,br=c
    return unit*(tl*(1-dx)+tr*(dx-dy)+br*dy if dx>=dy else tl*(1-dy)+bl*(dy-dx)+br*dx)
checked=tilted=0
for component in actor.get_components_by_class(ue.HierarchicalInstancedStaticMeshComponent):
    if 'DAoCGroundCover' not in [str(t) for t in component.get_editor_property('component_tags')]:continue
    box=component.get_editor_property('static_mesh').get_bounding_box()
    for index in range(0,component.get_instance_count(),25):
        t=component.get_instance_transform(index,world_space=False)
        if isinstance(t,tuple):t=next(v for v in t if isinstance(v,ue.Transform))
        normal=t.rotation.rotate_vector(ue.Vector(0,0,1))
        anchor=t.translation+normal*(box.min.z*t.scale3d.z+2)
        dx,dy,tl,tr,bl,br=cell(anchor.x,anchor.y)
        gx,gy=(tr-tl,br-tr) if dx>=dy else (br-bl,bl-tl)
        length=(gx*gx+gy*gy+1)**.5
        agreement=(-normal.x*gx-normal.y*gy+normal.z)/length
        assert agreement>.99999,'Ground cover does not follow its terrain triangle'
        if normal.z<.999:tilted+=1
        for ix in range(3):
            for iy in range(3):
                v=ue.Vector((box.min.x+(box.max.x-box.min.x)*ix*.5)*t.scale3d.x,(box.min.y+(box.max.y-box.min.y)*iy*.5)*t.scale3d.y,box.min.z*t.scale3d.z)
                base=t.translation+t.rotation.rotate_vector(v)
                ground=surface(base.x,base.y)
                if ground is not None:assert base.z<=ground+.15,'Floating ground-cover base'
        checked+=1
assert checked>1000 and tilted>500
components=actor.get_components_by_class(ue.InstancedStaticMeshComponent)
modern=sum(c.get_instance_count() for c in components if c.get_editor_property('static_mesh').get_path_name().startswith('/Game/BlackAlder/'))
assert modern==1380
assert sum(c.get_instance_count() for c in components if c.get_editor_property('static_mesh')==pine.mesh)==333
assert not any(c.get_editor_property('static_mesh').get_name()=='SM_daoc_bpinea' for c in components)
cover=actor.get_editor_property('ground_cover_instance_count')
actor.set_editor_property('enable_enhancement',False)
actor.rebuild_zone()
components=actor.get_components_by_class(ue.InstancedStaticMeshComponent)
assert sum(c.get_instance_count() for c in components if c.get_editor_property('static_mesh').get_name()=='SM_daoc_bpinea')==333
assert not any(c.get_editor_property('static_mesh').get_path_name().startswith('/Game/BlackAlder/') for c in components)
assert actor.get_editor_property('ground_cover_instance_count')==0
assert actor.get_editor_property('visible_fixture_count')==1538
actor.set_editor_property('enable_enhancement',True)
actor.rebuild_zone()
assert actor.get_editor_property('ground_cover_instance_count')==cover
ue.DaocTerrainTexturesCommandlet.finish_asset_compilation()
assert levels.save_current_level()
report={'field04_pines':333,'modern_trees':modern,'grass':cover,'base_footprints_checked':checked,'tilted_samples':tilted,'legacy_mode_verified':True}
(ROOT/'slope-field04-report.json').write_text(json.dumps(report,indent=2))
ue.log('DAOC_SLOPE_FIELD04_PASSED '+json.dumps(report))
