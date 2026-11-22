"""Record actual instance counts and mesh LOD costs without changing assets."""
import unreal as ue
import json
from pathlib import Path
levels=ue.get_editor_subsystem(ue.LevelEditorSubsystem)
assert levels.load_level('/Game/CamelotHills')
zone=next(a for a in ue.get_editor_subsystem(ue.EditorActorSubsystem).get_all_level_actors() if isinstance(a,ue.DaocZoneActor))
ue.DaocTerrainTexturesCommandlet.finish_asset_compilation()
rows=[]
for c in zone.get_components_by_class(ue.InstancedStaticMeshComponent):
    mesh=c.get_editor_property('static_mesh')
    if not mesh:continue
    rows.append({'mesh':mesh.get_path_name(),'instances':c.get_instance_count(),
        'triangles_per_lod':[mesh.get_num_triangles(i) for i in range(mesh.get_num_lods())],
        'nanite':mesh.get_editor_property('nanite_settings').enabled,
        'hierarchical':isinstance(c,ue.HierarchicalInstancedStaticMeshComponent),
        'forced_lod':c.get_editor_property('forced_lod_model'),
        'cull_distance':c.get_editor_property('instance_end_cull_distance'),
        'casts_shadow':c.get_editor_property('cast_shadow'),
        'ray_tracing':c.get_editor_property('visible_in_ray_tracing')})
(Path(__file__).resolve().parents[1] / 'tests/build/rendering-audit.json').write_text(json.dumps(rows,indent=2))
ue.log('DAOC_RENDERING_AUDIT_COMPLETE')
