"""Prepare an explicit mesh plan in the Unreal editor; dry run unless -DaocNaniteApply.

Run with PythonScriptPlugin, -DaocNanitePlan=<JSON> and offline flags.
-DaocNaniteBatch=8 batches compilation for plans containing owned meshes only.
The plan lists assets, foliage flags, owned_roots and reference profiles. Originals
outside owned_roots are cloned. Material compatibility is checked before editing.
Existing packages are backed up under the host's Saved directory.
"""
import hashlib
import json
from pathlib import Path
import re
import shutil
from datetime import datetime, timezone
import unreal as ue

command = ue.SystemLibrary.get_command_line()
match = re.search(r'-DaocNanitePlan=(?:"([^"]+)"|(\S+))', command)
assert match, 'Supply -DaocNanitePlan=<absolute JSON path>'
plan_path = Path(match.group(1) or match.group(2))
plan = json.loads(plan_path.read_text(encoding='utf-8-sig'))
apply = bool(re.search(r'(?:^|\s)-DaocNaniteApply(?:\s|$)', command))
batch_match = re.search(r'-DaocNaniteBatch=(\d+)', command)
batch_size = min(16, max(1, int(batch_match.group(1)))) if batch_match else 1
assert '-CamelotNoAutoConnect' in command and '-DaocOffline' in command
content = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_content_dir())).resolve()
saved = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_saved_dir())).resolve()
backup = saved / ('ZoneRenderingBackup-' + datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S'))
editor = ue.new_object(ue.StaticMeshEditorSubsystem)
library = ue.EditorAssetLibrary
report = {'apply': apply, 'batchSize': batch_size, 'backup': str(backup), 'assets': [], 'materials': [], 'references': [], 'files': []}
clones = {}
backed_up = set()

def checkpoint():
    if apply:
        backup.mkdir(parents=True, exist_ok=True)
        (backup / 'manifest.json').write_text(json.dumps(report, indent=2), encoding='utf-8')

def back_up(asset):
    package = asset.get_path_name().split('.')[0]
    assert package.startswith('/Game/'), 'Only host content can be changed'
    relative = Path(package[len('/Game/'):])
    for extension in ('.uasset', '.uexp', '.ubulk'):
        source = (content / relative).with_suffix(extension).resolve()
        assert source.is_relative_to(content), 'Asset escapes the content directory'
        if source.exists() and source not in backed_up:
            target = (backup / 'Content' / relative).with_suffix(extension)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
            report['files'].append({'path': str(source), 'backup': str(target),
                                    'sha256': hashlib.sha256(source.read_bytes()).hexdigest()})
            backed_up.add(source)
    checkpoint()

def prepare_materials(mesh, finish_compilation=True):
    for slot in mesh.get_editor_property('static_materials'):
        material = slot.get_editor_property('material_interface')
        usage = ue.MaterialUsage.MATUSAGE_NANITE
        if not ue.MaterialEditingLibrary.has_material_usage(material, usage):
            back_up(material)
            if isinstance(material, ue.MaterialInstanceConstant):
                ue.MaterialEditingLibrary.set_material_usage_override(material, usage, True, True)
            else:
                ue.MaterialEditingLibrary.set_base_material_usage(material, usage, True)
            if finish_compilation:
                ue.DaocTerrainTexturesCommandlet.finish_asset_compilation()
            assert library.save_loaded_asset(material, only_if_is_dirty=False)
            report['materials'].append(material.get_path_name())
            checkpoint()

def compatible(mesh):
    slots = mesh.get_editor_property('static_materials')
    if not slots:
        return False
    for slot in slots:
        material = slot.get_editor_property('material_interface')
        if not material:
            return False
        blend = material.get_base_material().get_editor_property('blend_mode')
        shading = material.get_base_material().get_editor_property('shading_model')
        parent = material
        found_blend = found_shading = False
        while isinstance(parent, ue.MaterialInstance):
            overrides = parent.get_editor_property('base_property_overrides')
            if not found_blend and overrides.get_editor_property('override_blend_mode'):
                blend = overrides.get_editor_property('blend_mode')
                found_blend = True
            if not found_shading and overrides.get_editor_property('override_shading_model'):
                shading = overrides.get_editor_property('shading_model')
                found_shading = True
            parent = parent.get_editor_property('parent')
        if blend not in (ue.BlendMode.BLEND_OPAQUE, ue.BlendMode.BLEND_MASKED):
            return False
        if material.get_base_material().get_editor_property('material_domain') != ue.MaterialDomain.MD_SURFACE:
            return False
        if 'SINGLELAYERWATER' in str(shading).upper().replace('_', ''):
            return False
    return True

# Preflight all inputs before any package edits.
assets = []
for entry in plan['assets']:
    mesh = ue.load_asset(entry['path'])
    assert isinstance(mesh, ue.StaticMesh), entry['path']
    row = {'source': mesh.get_path_name(), 'foliage': bool(entry.get('foliage')), 'compatible': compatible(mesh)}
    row['alreadyNanite'] = editor.get_nanite_settings(mesh).get_editor_property('enabled')
    row['sourceTriangles'] = mesh.get_num_triangles(0)
    report['assets'].append(row)
    assets.append((mesh, entry, row))
references = [ue.load_asset(path) for path in plan.get('references', [])]
assert all(isinstance(p, ue.DaocZoneProfile) for p in references)

if apply:
    if batch_size > 1:
        # Finish material preparation before queueing mesh builds; flushing all
        # compilers for each material would serialize unrelated distance fields.
        assert all(any(mesh.get_path_name().split('.')[0].startswith(root.rstrip('/') + '/')
                       for root in plan['owned_roots']) for mesh, _, _ in assets), 'Batched preparation requires owned meshes'
        for mesh, _, row in assets:
            if row['compatible']:
                prepare_materials(mesh, finish_compilation=False)
        ue.DaocTerrainTexturesCommandlet.finish_asset_compilation()

    pending = []
    def finish_pending():
        if not pending:
            return
        ue.DaocTerrainTexturesCommandlet.finish_asset_compilation()
        for mesh, row in pending:
            assert library.save_loaded_asset(mesh, only_if_is_dirty=False), 'Mesh save failed'
            row['preparedTriangles'] = mesh.get_num_triangles(0)
            checkpoint()
            ue.log('NANITE_PREPARED ' + mesh.get_path_name())
        pending.clear()

    for source, entry, row in assets:
        if not row['compatible']:
            continue
        if row['alreadyNanite']:
            if batch_size == 1:
                prepare_materials(source)
            continue
        path = source.get_path_name().split('.')[0]
        if any(path.startswith(root.rstrip('/') + '/') for root in plan['owned_roots']):
            mesh = source
            back_up(mesh)
        else:
            name = source.get_name() + '_Nanite_' + hashlib.sha256(path.encode()).hexdigest()[:8]
            destination = plan['clone_root'].rstrip('/') + '/' + name
            if library.does_asset_exist(destination):
                # Reuse only a previously reviewed clone explicitly named in the plan.
                assert plan.get('existing_clones', {}).get(source.get_path_name()) == destination + '.' + name
                mesh = ue.load_asset(destination)
                existing = editor.get_nanite_settings(mesh)
                assert compatible(mesh) and existing.get_editor_property('enabled')
                assert existing.get_editor_property('keep_percent_triangles') == 1.0
                assert existing.get_editor_property('fallback_percent_triangles') == 1.0
                # Source LOD0 can itself be reduced; Nanite's full-source
                # fallback may contain more triangles, but never fewer.
                assert mesh.get_num_triangles(0) >= source.get_num_triangles(0)
            else:
                mesh = ue.AssetToolsHelpers.get_asset_tools().duplicate_asset(name, plan['clone_root'], source)
            assert mesh
            clones[source.get_path_name()] = mesh
        row['prepared'] = mesh.get_path_name()
        checkpoint()
        if batch_size == 1:
            prepare_materials(mesh)
        if editor.get_nanite_settings(mesh).get_editor_property('enabled'):
            row['reused'] = True
            checkpoint()
            continue
        settings = editor.get_nanite_settings(mesh)
        settings.set_editor_property('enabled', True)
        settings.set_editor_property('keep_percent_triangles', 1.0)
        settings.set_editor_property('trim_relative_error', 0.0)
        settings.set_editor_property('explicit_tangents', True)
        settings.set_editor_property('fallback_target', ue.NaniteFallbackTarget.PERCENT_TRIANGLES)
        settings.set_editor_property('fallback_percent_triangles', 1.0)
        settings.set_editor_property('fallback_relative_error', 0.0)
        if entry.get('foliage'):
            settings.set_editor_property('shape_preservation', ue.NaniteShapePreservation.PRESERVE_AREA)
        editor.set_nanite_settings(mesh, settings, True)
        pending.append((mesh, row))
        if len(pending) >= batch_size:
            finish_pending()
    finish_pending()
    for profile in references:
        cover = list(profile.get_editor_property('ground_cover_meshes'))
        replacements = list(profile.get_editor_property('scenery_replacements'))
        imported = list(profile.get_editor_property('imported_nifs'))
        changed = False
        for i, mesh in enumerate(cover):
            if mesh and mesh.get_path_name() in clones:
                cover[i] = clones[mesh.get_path_name()]
                changed = True
        for replacement in replacements:
            mesh = replacement.get_editor_property('mesh')
            if mesh and mesh.get_path_name() in clones:
                replacement.set_editor_property('mesh', clones[mesh.get_path_name()])
                changed = True
        for nif in imported:
            mesh = nif.get_editor_property('visible_mesh')
            if mesh and mesh.get_path_name() in clones:
                nif.set_editor_property('visible_mesh', clones[mesh.get_path_name()])
                changed = True
        if changed:
            back_up(profile)
            profile.set_editor_property('ground_cover_meshes', cover)
            profile.set_editor_property('scenery_replacements', replacements)
            profile.set_editor_property('imported_nifs', imported)
            assert library.save_loaded_asset(profile, only_if_is_dirty=False)
            report['references'].append(profile.get_path_name())
            checkpoint()

output = plan_path.with_name(plan_path.stem + ('-applied.json' if apply else '-dry-run.json'))
output.write_text(json.dumps(report, indent=2), encoding='utf-8')
if apply:
    backup.mkdir(parents=True, exist_ok=True)
    (backup / 'manifest.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
ue.log('NANITE_PREPARATION_COMPLETE ' + str(output))
