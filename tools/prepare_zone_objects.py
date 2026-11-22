"""Convert extracted NIF scenery and its textures for the UE object commandlet.

Requires Pillow; no game assets are distributed with the plugin.
"""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import subprocess
import shutil
import os
from PIL import Image
from functools import lru_cache


@lru_cache(maxsize=8)
def source_files(root,textures_root):
    # DAoC references textures by name, often with obsolete absolute client paths.
    files = {}
    for folder in (root / "zones" / "Nifs", root / "zones" / "Trees", root / "zones", root):
        for path in folder.rglob("*"):
            if path.is_file():
                files.setdefault(path.name.lower(), path)
    if textures_root:
        for path in textures_root.rglob("*"):
            if path.is_file() and path.suffix.lower() in (".dds", ".png", ".bmp", ".tga"):
                files.setdefault(path.name.lower(), path)
    return files


def prepare(zone, root, converter, output, textures_root=None, cache=None):
    output.mkdir(parents=True, exist_ok=True)
    files=source_files(root,textures_root)
    if (zone/'placements.tsv').exists():
        # The native C# port expands tree clusters and resolves logical tree
        # aliases; the raw fixture NIF names can intentionally have no file.
        with (zone/'placements.tsv').open(encoding='utf-8-sig') as stream:
            names=sorted({r['NifName'] for r in csv.DictReader(stream,delimiter='\t')})
        rows=[[str(i),'',name] for i,name in enumerate(names)]
        used=set(range(len(rows)))
    else:
        rows = list(csv.reader((zone / "nifs.csv").open(encoding="utf-8-sig")))
        used = {int(r[1]) for r in csv.reader((zone / "fixtures.csv").open(encoding="utf-8-sig"))
                if len(r) > 2 and r[0].strip().isdigit() and r[1].strip().isdigit()}
    manifest = {"version": 1, "zone": str(zone), "models": [], "failures": [], "emptyModels": []}
    textures = {}
    for row in rows:
        if len(row) < 3 or not row[0].strip().isdigit() or int(row[0]) not in used:
            continue
        name = Path(row[2].strip().replace("\\", "/")).name.lower()
        path = files.get(name)
        if not path:
            manifest["failures"].append({"name": name, "error": "Missing NIF"})
            continue
        dest = output / (Path(name).stem + ".json")
        entry=None
        if cache:
            cache.mkdir(parents=True,exist_ok=True)
            key=hashlib.sha256(repr([(str(p.resolve()).lower(),p.stat().st_size,p.stat().st_mtime_ns)
                                     for p in (path,converter)]).encode()).hexdigest()
            entry=cache/(key+'.json')
            if entry.exists():
                saved=json.loads(entry.read_text())
                valid=all(Path(t['source']).exists() and [Path(t['source']).stat().st_size,Path(t['source']).stat().st_mtime_ns]==t['signature']
                          and (cache/t['name']).exists() for t in saved['textures'])
                if valid:
                    for t in saved['textures']:
                        target=output/t['name']
                        if not target.exists():
                            try:os.link(cache/t['name'],target)
                            except OSError:shutil.copy2(cache/t['name'],target)
                    dest.write_text(json.dumps(saved['mesh'],separators=(',',':')))
                    if saved['mesh'].get('empty'):manifest['emptyModels'].append(name)
                    else:manifest['models'].append({'name':name,'file':dest.name})
                    continue
        result = subprocess.run([str(converter), str(path), str(dest)], capture_output=True, text=True)
        if result.returncode:
            diagnostic = result.stderr.strip()
            # Particle-only effects cannot produce a static scenery mesh. Keep
            # genuine missing/corrupt geometry failures fatal; only recognize
            # an explicit emitter diagnostic plus the no-triangles result.
            if "No visible triangle geometry" in diagnostic and "Emitter flags=" in diagnostic:
                manifest["emptyModels"].append(name)
            else:
                manifest["failures"].append({"name": name, "error": diagnostic})
            continue
        mesh = json.loads(dest.read_text())
        if mesh.get('empty'):
            manifest['emptyModels'].append(name)
            if entry:entry.write_text(json.dumps({'mesh':mesh,'textures':[]}))
            continue
        sources=[];failed=False
        for section in mesh["sections"]:
            texture = Path(section["texture"].replace("\\", "/")).name.lower()
            section["texturePng"] = ""
            if texture:
                source = files.get(texture)
                if not source:
                    for extension in (".dds", ".tga", ".bmp", ".png"):
                        source = files.get(Path(texture).stem + extension)
                        if source:
                            break
                if not source:
                    manifest['failures'].append({'name':name,'error':'Missing referenced texture '+texture})
                    failed=True;break
                if source not in textures:
                    target = output / ("T_" + hashlib.sha1(str(source).lower().encode()).hexdigest()[:16] + ".png")
                    with Image.open(source) as image:
                        image.convert("RGBA").save(target)
                    textures[source] = target
                section["texturePng"] = textures[source].name
                sources.append({'source':str(source),'signature':[source.stat().st_size,source.stat().st_mtime_ns],'name':textures[source].name})
        if failed:continue
        dest.write_text(json.dumps(mesh, separators=(",", ":")))
        manifest["models"].append({"name": name, "file": dest.name})
        if entry:
            for t in sources:
                target=cache/t['name']
                if not target.exists():
                    try:os.link(output/t['name'],target)
                    except OSError:shutil.copy2(output/t['name'],target)
            entry.write_text(json.dumps({'mesh':mesh,'textures':sources},separators=(',',':')))
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2))
    print(f"Prepared {len(manifest['models'])} models, {len(textures)} textures; {len(manifest['failures'])} failures")
    for failure in manifest["failures"]:
        print(f"  {failure['name']}: {failure['error']}")
    return 1 if manifest["failures"] else 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--zone", type=Path, required=True)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--converter", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--textures-root", type=Path, help="Optional client directory supplying textures absent from the extraction")
    args = parser.parse_args()
    raise SystemExit(prepare(args.zone, args.root, args.converter, args.output, args.textures_root))
