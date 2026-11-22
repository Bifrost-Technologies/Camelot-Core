"""Regenerate only modular model-scale data; sizing policy stays in C++."""
import argparse
import csv
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--root', type=Path, required=True, help='Directory containing monsters.csv')
args = parser.parse_args()
models = {}
with (args.root / 'monsters.csv').open(encoding='cp1252', newline='') as stream:
    for row in csv.reader(stream):
        if row and row[0].isdigit() and len(row) > 81 and row[67].strip() and row[77].strip():
            scale = float(row[81] or row[12] or 100) / 100
            if scale <= 0:
                raise ValueError('Invalid model scale')
            model = int(row[0])
            if model in models:
                raise ValueError('Duplicate modular model ID')
            models[model] = scale
ranges = []
for model, scale in sorted(models.items()):
    if scale == 1:
        continue
    if ranges and ranges[-1][1] + 1 == model and ranges[-1][2] == scale:
        ranges[-1][1] = model
    else:
        ranges.append([model, model, scale])
output = Path(__file__).resolve().parents[1] / 'Source/CamelotCore/Private/DaocCharacterModelScales.inl'
text = '// Modular model scales from monsters.csv column 81 (Cata Scale).\n'
text += '// Inclusive ID ranges; sorted and non-overlapping. Unlisted models use 1.\n'
text += ''.join(f'    {{{first}, {last}, {scale:.4f}f}},\n' for first, last, scale in ranges)
output.write_text(text, encoding='utf-8', newline='\n')
print('Generated', len(ranges), 'model-scale ranges')
