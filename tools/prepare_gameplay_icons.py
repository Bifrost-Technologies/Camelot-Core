"""Prepare host-owned classic icon artwork using the server's catalog identifiers."""
import json
import sqlite3
from pathlib import Path
from PIL import Image

root = Path('D:/CamelotCore/tests/build/combat-review/icons')
root.mkdir(parents=True, exist_ok=True)
client = Path('C:/Mythic/Catacombs/icons')
files = {p.name.lower(): p for p in client.iterdir()}
database = sqlite3.connect('file:C:/Users/proje/source/repos/DOLSharp/Debug/dol.sqlite3.db?mode=ro', uri=True)
maps = {'ability_icons': {}, 'style_icons': {}, 'skill_icons': {}}
images = {}
atlases = {}

def crop(kind, index):
    prefix = {'spell': 'spl', 'style': 'combat', 'skill': 'skill'}[kind]
    sheet, cell = divmod(index, 100)
    filename = f'{prefix}{sheet + 1}_b.bmp'
    if filename not in files:
        return None
    key = f'{kind}_{index:04}'
    if key not in images:
        if filename not in atlases:
            atlas = Image.open(files[filename]).convert('RGBA')
            if atlas.size != (320, 320):
                raise ValueError(f'Unexpected classic atlas dimensions: {filename}')
            atlases[filename] = atlas
        x, y = cell % 10 * 32, cell // 10 * 32
        output = key + '.png'
        atlases[filename].crop((x, y, x + 32, y + 32)).save(root / output)
        images[key] = output
    return key

for (identifier,) in database.execute('select distinct Icon from Spell'):
    index = identifier - 5000 if 5000 <= identifier < 7300 else identifier
    if 0 <= index < 2300:
        key = crop('spell', index)
        if key:
            maps['ability_icons'][identifier] = key
for (identifier,) in database.execute('select distinct Icon from Style'):
    index = identifier - 20000 if 20000 <= identifier < 20500 else identifier
    if 0 <= index < 500:
        key = crop('style', index)
        if key:
            maps['style_icons'][identifier] = key
for identifier in range(100):
    key = crop('skill', identifier)
    maps['skill_icons'][identifier] = key
fallback = crop('skill', 0)
(root / 'icons.json').write_text(json.dumps({'images': images, 'maps': maps, 'fallback': fallback}))
print(f'Prepared {len(images)} images and {sum(map(len, maps.values()))} explicit catalog mappings.')
