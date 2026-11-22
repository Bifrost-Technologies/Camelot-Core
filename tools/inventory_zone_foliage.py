"""Inventory actual outdoor NIF names, descriptions and placement counts."""
import csv
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPECIES = ('willow', 'spruce', 'pine', 'elm', 'oak', 'birch', 'beech', 'ash', 'maple', 'palm',
           'cypress', 'fir', 'cedar', 'poplar', 'aspen', 'yew', 'mangrove', 'bamboo', 'acacia')
SPECIES += ('alder', 'apple', 'chestnut', 'holly', 'lemon', 'olive')

def classify(name, descriptions):
    text = name.lower() + ' ' + ' '.join(descriptions).lower()
    # Avoid treating buildings, logs, stumps and dead trees as living replacements.
    if any(v in text for v in ('stump', 'log ', 'house', 'tower', 'reeds', 'dead', 'fallen', 'burnt', 'burned')):
        return None
    for species in SPECIES:
        if species in text:
            return species
    if any(v in text for v in ('evergreen', 'vrgrn', 'pintre', 'pintree')):
        return 'pine'
    if any(v in text for v in ('tree', 'tre1', 'tre2', 'tre3')):
        return 'unclassified tree'
    return None

def inventory(migration=Path(r'D:\DAoCMigration')):
    descriptions = defaultdict(set)
    counts = defaultdict(Counter)
    zones = json.loads((migration/'zones.json').read_text())['zones']
    for key, zone in zones.items():
        if int(zone['type']) != 0 or 'directory' not in zone:
            continue
        directory = Path(zone['directory'])
        if (directory/'nifs.csv').exists():
            for row in csv.reader((directory/'nifs.csv').open(encoding='cp1252')):
                if len(row) >= 3 and row[0].strip().isdigit():
                    descriptions[Path(row[2]).stem.lower()].add(row[1])
        if (directory/'placements.tsv').exists():
            for row in csv.DictReader((directory/'placements.tsv').open(), delimiter='\t'):
                if row['Kind'] in ('collidee', 'pickee'):
                    continue
                counts[Path(row['NifName']).stem.lower()][int(key)] += 1
    rows = []
    for name in sorted(descriptions.keys() | counts.keys()):
        species = classify(name, descriptions[name])
        if species:
            rows.append(dict(nif=name, species=species, descriptions=sorted(descriptions[name]),
                             placements=sum(counts[name].values()), zones=dict(sorted(counts[name].items()))))
    destination = ROOT/'data/foliage-inventory.json'
    destination.write_text(json.dumps(rows, indent=2))
    print(json.dumps({s: sum(r['placements'] for r in rows if r['species']==s) for s in sorted({r['species'] for r in rows})}, indent=2))
    return rows

if __name__ == '__main__':
    inventory()

