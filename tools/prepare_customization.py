"""Prepare Catacombs face textures and hair geometry/palettes for every creation race."""
import argparse
import hashlib
import json
from pathlib import Path
from PIL import Image
from prepare_character import rows, figure_files, export_skin


def prepare(root, client, characters, converter, output):
    output.mkdir(parents=True, exist_ok=True)
    rules = json.loads((Path(__file__).parent.parent / 'Data/CharacterCreation.json').read_text())
    files = dict(figure_files(root, client))
    skins = {int(r[0]): r[2].strip() for r in rows(root / 'skins.csv')}
    parts = {int(r[0]): r[2].strip() for r in rows(root / 'fig3parts.csv')}
    mappings = {(int(r[0]), int(r[1])): [int(v or 0) for v in r[3:]] for r in rows(root / 'fig3map.csv')}
    faces = {int(r[0]): [int(v or 0) for v in r[2:]] for r in rows(root / 'fig3facemap.csv')}
    hair = {(int(r[0]), int(r[1])): r for r in rows(root / 'fig3haircolormap.csv')}
    tints = {int(r[0]): [int(v) / 255 for v in r[2:5]] for r in rows(root / 'fig3tints.csv')}
    converted = {}

    def texture(identifier):
        if identifier in converted:
            return converted[identifier]
        source = files.get(Path(skins[identifier].replace('\\', '/')).name.lower())
        if not source:
            raise FileNotFoundError(skins[identifier])
        name = 'T_appearance_' + hashlib.sha1(str(source).lower().encode()).hexdigest()[:16] + '.png'
        with Image.open(source) as image:
            image.convert('RGBA').save(output / name)
        converted[identifier] = name
        return name

    result = {'figures': [], 'geometry': [], 'textures': []}
    done = set()
    for race in rules['races']:
        for model in (race['male'], race['female']):
            base = json.loads((characters / str(model) / 'character.json').read_text())
            figure = base['figureId']
            if figure in done:
                continue
            done.add(figure)
            row = {'figure': figure, 'faces': [texture(v) for v in faces.get(figure, []) if v], 'hair': []}
            skeleton = files[base['figure'].lower() + '_skeleton.nif']
            for style, part in enumerate(mappings.get((figure, 8), [])):
                palette = hair.get((figure, style + 1))
                if not part or part not in parts or not palette:
                    continue
                textures = [texture(int(palette[3 + color * 2])) for color in range(16)]
                colors = [tints.get(int(palette[4 + color * 2] or 0), [1, 1, 1]) for color in range(16)]
                name = f'SK_appearance_f{figure}_hair{style}'
                target = output / (name + '.json')
                data = export_skin(converter, skeleton, files[parts[part].lower() + '.nif'], target, output / 'cache')
                if data['bones'] != base['bones']:
                    raise ValueError('Hair skeleton differs: ' + name)
                for section in data['sections']:
                    section.update(texturePng=textures[11], part=8, alphaFlags=512, threshold=128)
                data.update(model=model, assetName=name, assetFolder='/Game/DAoC/Customization',
                            skeletonAsset=f'/Game/DAoC/Characters/SK_daoc_{model}_Skeleton.SK_daoc_{model}_Skeleton')
                target.write_text(json.dumps(data, separators=(',', ':')))
                result['geometry'].append(target.name)
                row['hair'].append({'style': style, 'mesh': '/Game/DAoC/Customization/' + name + '.' + name,
                                    'textures': textures, 'tints': colors})
            result['figures'].append(row)
    result['textures'] = list(converted.values())
    (output / 'customization.json').write_text(json.dumps(result, indent=2))
    print('Prepared', len(done), 'figures,', len(result['geometry']), 'hair meshes and', len(converted), 'textures')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ('root', 'client', 'characters', 'converter', 'output'):
        parser.add_argument('--' + option, required=True, type=Path)
    args = parser.parse_args()
    prepare(args.root, args.client, args.characters, args.converter, args.output)
