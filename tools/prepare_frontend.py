"""Extract the original pregame UI and three preview rooms without changing the client."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import zlib
from PIL import Image
from migrate_client import archive_entries


def extract(archive, output):
    result = []
    with archive.open('rb') as stream:
        for entry in archive_entries(archive):
            stream.seek(entry['offset'])
            packed = stream.read(entry['packed'])
            if zlib.crc32(packed) != entry['crc']:
                raise ValueError('Archive CRC mismatch: ' + entry['name'])
            data = zlib.decompress(packed)
            if len(data) != entry['size']:
                raise ValueError('Archive size mismatch: ' + entry['name'])
            target = output / entry['name']
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            result.append(target)
    return result


def prepare(client, output, converter):
    output.mkdir(parents=True, exist_ok=True)
    images = {}
    for source in extract(client / 'pregame/pregame.mpk', output / 'original'):
        if source.suffix.lower() == '.tga':
            destination = output / (source.stem + '.png')
            with Image.open(source) as image:
                image.convert('RGBA').save(destination)
            images[source.stem] = destination.name
    for name, box in {'albion': (133, 8, 247, 158), 'hibernia': (149, 1, 297, 151),
                      'midgard': (130, 0, 252, 150)}.items():
        destination = output / (name + '_icon.png')
        with Image.open(output / (name + '_button.png')) as image:
            image.crop(box).save(destination)
        images[name + '_icon'] = destination.name
    for name, y in (('button_normal', 45), ('button_pressed', 0), ('button_hover', 22), ('button_disabled', 67)):
        with Image.open(output / 'small_button.png') as image:
            image.crop((0, y, 64, y + 20)).save(output / (name + '.png'))
        images[name] = name + '.png'
    textures = {path.name.lower(): path for path in (client / 'pregame').rglob('*') if path.is_file()}
    stages = []
    for name in ('charScreenAlb', 'charScreenHib', 'charScreenMid'):
        source = next(path for path in extract(client / ('pregame/' + name + '.npk'), output / 'stages')
                      if path.suffix.lower() == '.nif')
        target = output / (name + '.json')
        subprocess.run([str(converter), str(source), str(target)], check=True, capture_output=True, text=True)
        mesh = json.loads(target.read_text())
        for section in mesh['sections']:
            original = Path(section['texture'].replace('\\', '/')).name.lower()
            if not original:
                section['texturePng'] = ''
                continue
            texture = textures.get(original)
            if not texture:
                raise FileNotFoundError('Preview room texture: ' + original)
            filename = 'T_frontend_' + hashlib.sha1(original.encode()).hexdigest()[:12] + '.png'
            with Image.open(texture) as image:
                image.convert('RGBA').save(output / filename)
            section['texturePng'] = filename
        target.write_text(json.dumps(mesh, separators=(',', ':')))
        stages.append({'name': source.name, 'file': target.name})
    (output / 'manifest.json').write_text(json.dumps({'version': 1, 'models': stages, 'failures': [], 'emptyModels': []}))
    rules = Path(__file__).resolve().parent.parent / 'Data/CharacterCreation.json'
    (output / 'creation-rules.json').write_bytes(rules.read_bytes())
    (output / 'frontend.json').write_text(json.dumps({'images': images, 'stages': stages}, indent=2))
    print('Prepared', len(images), 'images and', len(stages), 'preview rooms in', output)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--client', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--converter', type=Path, required=True)
    args = parser.parse_args()
    prepare(args.client, args.output, args.converter)
