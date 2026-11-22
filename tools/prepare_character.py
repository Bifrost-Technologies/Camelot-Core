"""Resolve a DAoC model to its Catacombs skeleton, default parts and skin tables.

This first skeletal pass imports the base appearance. Equipment IDs are retained
by the network component; armor/weapon substitution is a separate assembly pass.
"""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import subprocess
from functools import lru_cache
from PIL import Image


@lru_cache(maxsize=64)
def rows(path):
    with path.open(encoding="cp1252") as stream:
        return [r for r in csv.reader(stream) if r and r[0].strip().isdigit()]


@lru_cache(maxsize=8)
def figure_files(root, client=None):
    files={}
    for base in ([client,root] if client else [root]):
        files.update({p.name.lower():p for p in (base/'figures').rglob('*') if p.is_file() and p.stat().st_size>1})
        for p in (base/'figures'/'Mskins').rglob('*'):
            if p.is_file() and p.stat().st_size>1:files[p.name.lower()]=p
    return files


def export_skin(converter, skeleton, path, target, cache=None):
    source=None
    if cache:
        cache.mkdir(parents=True,exist_ok=True)
        inputs=[converter,skeleton,path]
        key=hashlib.sha256(repr([(str(p.resolve()).lower(),p.stat().st_size,p.stat().st_mtime_ns) for p in inputs]).encode()).hexdigest()
        source=cache/(key+'.json')
    if source and source.exists():
        return json.loads(source.read_text())
    converted=subprocess.run([str(converter), '--skeletal', str(skeleton), str(target), str(path)], capture_output=True,text=True)
    if converted.returncode:raise ValueError(path.name+': '+converted.stderr.strip())
    result=json.loads(target.read_text())
    if source:source.write_text(json.dumps(result,separators=(',',':')))
    return result


def prepare(root, converter, model, output, hair_color=12, client=None, cache=None):
    output.mkdir(parents=True, exist_ok=True)
    monsters = {int(r[0]): r for r in rows(root / "monsters.csv")}
    nifs = {int(r[0]): r for r in rows(root / "monnifs.csv")}
    parts = {int(r[0]): r[2].strip() for r in rows(root / "fig3parts.csv")}
    skins = {int(r[0]): r[2].strip() for r in rows(root / "skins.csv")}
    # Some shipped NPC/Bainshee records reference the player-skin namespace.
    # Preserve the modern skin namespace where IDs overlap.
    for r in rows(root / 'pskins.csv'):
        skins.setdefault(int(r[0]), r[2].strip())
    monster = monsters[model]
    if len(monster) <= 77 or not monster[67].strip() or not monster[77].strip():
        return prepare_creature(root, converter, monster, nifs, skins, output, client, cache)
    figure = nifs[int(monster[67])][2].strip()
    figure_id = int(nifs[int(monster[67])][13])
    mapping = {(int(r[0]), int(r[1])): [int(v) if v.strip() else 0 for v in r[3:]]
               for r in rows(root / "fig3map.csv")}
    hair_mapping = {(int(r[0]), int(r[1])): r for r in rows(root / "fig3haircolormap.csv")}
    files = dict(figure_files(root,client))
    # Catacombs figure skins live in Mskins. Legacy skins can have identical
    # filenames but different atlases and must not win a flattened lookup.
    for p in (root / "figures" / "Mskins").rglob("*"):
        if p.is_file():
            files[p.name.lower()] = p
    skeleton = files[figure.lower() + "_skeleton.nif"]
    # fig3map head/body/lbody/legs/boots/arms/gloves/cloak/hair -> monsters skin columns.
    skin_columns = {0: 70, 1: 68, 2: 69, 3: 73, 4: 74, 5: 71, 6: 72, 7: 75, 8: 76}
    manifest = {"version": 1, "model": model, "name": monster[1], "figure": figure,
                "animationSet": int(nifs[int(monster[67])][3]), "figureId": figure_id,"sections": []}
    combined = None
    for part, column in skin_columns.items():
        choices = mapping.get((figure_id, part), [])
        has_palette = part == 8 and (figure_id, 1) in hair_mapping and monster[18].strip() not in ("", "0")
        if not choices or not choices[0] or (not monster[column].strip() and not has_palette):
            continue
        # Troll fig3map reserves hair IDs that have no fig3parts records.
        # Their heads already include the rocky scalp; no hair mesh exists.
        if part == 8 and choices[0] not in parts and figure_id in (31,32):
            continue
        path = files[parts[choices[0]].lower() + ".nif"]
        target = output / f"part_{part}.json"
        exported = export_skin(converter,skeleton,path,target,cache)
        if combined is None:
            combined = {"version": 1, "bones": exported["bones"], "sections": []}
        if exported["bones"] != combined["bones"]:
            raise ValueError("Part skeleton differs")
        skin_id = int(monster[column] or 0)
        if part == 8 and (figure_id, 1) in hair_mapping:
            # The generic hair atlas contains visible placeholders. The color
            # table selects the finished skin with real beard/eyebrow cutouts.
            palette = hair_mapping[(figure_id, 1)]
            selected = palette[3 + 2 * (hair_color - 1)].strip()
            if selected:
                skin_id = int(selected)
        if skin_id not in skins:raise ValueError(f'{figure}: missing skins.csv ID {skin_id} for part {part}')
        skin_name = skins[skin_id].replace("\\", "/").split("/")[-1].lower()
        source = files.get(skin_name)
        if source is None:
            source = next((files.get(Path(skin_name).stem + ext) for ext in (".dds", ".tga", ".bmp", ".png")
                           if files.get(Path(skin_name).stem + ext)), None)
        if source is None:
            raise FileNotFoundError(f"Missing skin {skin_name}")
        texture = "T_char_" + hashlib.sha1(str(source).lower().encode()).hexdigest()[:16] + ".png"
        with Image.open(source) as image:
            rgba = image.convert("RGBA")
            has_cutouts = part == 8 and rgba.getchannel("A").getextrema()[0] < 255
            rgba.save(output / texture)
        for section in exported["sections"]:
            # DAoC hair/beard visibility comes from the selected skin's alpha,
            # even when the reusable figure NIF lacks a NiAlphaProperty.
            if has_cutouts:
                section["alphaFlags"] = (section["alphaFlags"] & ~1) | 512
                section["threshold"] = 128
            section.update(texturePng=texture, part=part, sourceNif=path.name, skin=skin_name, skinSource=str(source))
            combined["sections"].append(section)
    if combined is None:
        raise ValueError("No character parts resolved")
    manifest.pop("sections")
    combined.update(manifest)
    return combined


def prepare_creature(root, converter, monster, nifs, skins, output, client=None, cache=None):
    """Non-modular figures embed their skeleton and geometry in one NIF."""
    nif_id = int(monster[67]) if len(monster)>67 and monster[67].strip() not in ('', '0') else int(monster[2])
    if nif_id not in nifs:raise ValueError(f'Missing monnifs.csv ID {nif_id}')
    nif = nifs[nif_id]
    files = figure_files(root,client)
    path = files.get(nif[2].lower()+'.nif')
    if not path:raise FileNotFoundError('Missing creature NIF '+nif[2])
    target = output/'creature.json'
    combined=export_skin(converter,path,path,target,cache)
    if not combined['sections']:
        raise ValueError('Creature has no skinned geometry')
    for section in combined['sections']:
        name=Path(section['texture'].replace('\\','/')).name.lower()
        if not name:
            # The single-body models obtain their skin from monsters.csv.
            skin_id=int(monster[68]) if nif_id!=int(monster[2]) and len(monster)>68 and monster[68].strip() not in ('','0') else int(monster[3])
            if skin_id not in skins:raise ValueError(f'{nif[2]}: missing skins.csv ID {skin_id}')
            name=Path(skins[skin_id].replace('\\','/')).name.lower()
        source=files.get(name)
        if source is None:
            source=next((files.get(Path(name).stem+ext) for ext in ('.dds','.tga','.bmp','.png') if files.get(Path(name).stem+ext)),None)
        if source is None:raise FileNotFoundError(f'Missing creature skin {name}')
        texture='T_char_'+hashlib.sha1(str(source).lower().encode()).hexdigest()[:16]+'.png'
        with Image.open(source) as image:image.convert('RGBA').save(output/texture)
        section.update(texturePng=texture,sourceNif=path.name,skin=name,skinSource=str(source),part=0)
    combined.update(model=int(monster[0]),name=monster[1],figure=nif[2],animationSet=int(nif[3]),
                    unitScale=2.54*float(monster[12] or 100)/100)
    return combined


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--client", type=Path, help="Original client asset fallback, including creature NIFs")
    parser.add_argument("--converter", type=Path, required=True)
    parser.add_argument("--model", type=int, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--hair-color", type=int, choices=range(1,17), default=12,
                        help="Default hair color column in fig3haircolormap.csv (1..16)")
    args = parser.parse_args()
    result = prepare(args.root, args.converter, args.model, args.output, args.hair_color,args.client)
    (args.output / "character.json").write_text(json.dumps(result, separators=(",", ":")))
    print(f"Prepared model {args.model}: {len(result['bones'])} bones, {len(result['sections'])} sections")



