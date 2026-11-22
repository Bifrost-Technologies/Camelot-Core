"""Copy Tropical weather packages and game dependencies, preserving existing assets.

Staging uses original /Game paths so Unreal can read references. The Zone Toolbox's
Prepare Weather Assets button makes the final owned copies under /Game/DAoC/Weather.
Close the editor before copying assets. No build or play test is launched.
"""
import argparse
import json
from pathlib import Path
import re
import shutil

ROOTS = [
    '/Game/Tropical/FX/NiagaraParticles/PS_RainEmitter',
    '/Game/Tropical/Blueprints/RainSystem/MPC/MPC_GlobalWetness',
    '/Game/Tropical/Materials/SnowBuildup/MF_SnowBuildup',
]

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-content', type=Path, default=Path(r'D:\Unreal Projects\VivaionSurvival\Vivaion\Content'))
    parser.add_argument('--target-content', type=Path, default=Path(r'D:\Unreal Projects\Camelot\Content'))
    parser.add_argument('--report', type=Path, default=Path(__file__).resolve().parents[1] / 'artifacts/weather/migration.json')
    args = parser.parse_args()
    source = args.source_content.resolve()
    target = args.target_content.resolve()
    if source == target or not source.is_dir() or not target.is_dir():
        parser.error('Source and target must be different, existing Content directories.')
    pending = list(ROOTS)
    seen = set()
    copied, existing, missing = [], [], []
    while pending:
        package = pending.pop()
        if package in seen or not package.startswith('/Game/'):
            continue
        seen.add(package)
        relative = Path(package[6:] + '.uasset')
        original, destination = source / relative, target / relative
        if not original.exists():
            if not destination.exists():
                missing.append(package)
            continue
        # Unreal serializes import package FNames uncompressed. Unreal's AssetRegistry
        # performs the authoritative dependency duplication/remapping in the toolbox.
        pending.extend(value.decode() for value in re.findall(rb'/Game/[A-Za-z0-9_/]+', original.read_bytes()))
        if destination.exists():
            existing.append(package)
            continue
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(original, destination)
        for extension in ('.uexp', '.ubulk'):
            sidecar = original.with_suffix(extension)
            if sidecar.exists():
                shutil.copy2(sidecar, destination.with_suffix(extension))
        copied.append(package)
    report = dict(source=str(source), destination=str(target), copied=copied,
                  existing=existing, missing=sorted(set(missing)))
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, indent=2))
    print(f'Copied {len(copied)} weather packages; preserved {len(existing)} existing packages.')
    if missing:
        raise SystemExit('Missing game dependencies: ' + ', '.join(sorted(set(missing))))

if __name__ == '__main__':
    main()
