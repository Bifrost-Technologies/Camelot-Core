"""Capture frontend layouts through Unreal's own development-only screenshot path."""
import argparse
from pathlib import Path
import subprocess

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--editor', type=Path, required=True)
parser.add_argument('--project', type=Path, required=True)
parser.add_argument('--output', type=Path, required=True)
parser.add_argument('--pages', nargs='+', default=['Login', 'Realm', 'Creation', 'Customize', 'Location'])
args = parser.parse_args()
args.output.mkdir(parents=True, exist_ok=True)
for page in args.pages:
    if page not in ('Login', 'Realm', 'Creation', 'Customize', 'Location', 'LiveRealm'):
        raise ValueError('Unknown preview page: ' + page)
    image = args.output.resolve() / ('frontend-' + page.lower() + '.png')
    command = [str(args.editor), str(args.project), '/Game/DAoC/Maps/DAoCLogin', '-game',
               '-windowed', '-ResX=1024', '-ResY=768', '-unattended', '-nosound', '-seconds=90',
               '-CamelotFrontendScreenshot=' + str(image), '-abslog=' + str(image.with_suffix('.log'))]
    command.append('-CamelotFrontend' if page == 'LiveRealm' else '-CamelotFrontendPreview=' + page)
    process = subprocess.run(command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=150)
    if process.returncode or not image.exists():
        raise RuntimeError('Capture failed: ' + page)
    print('Captured ' + page + ': ' + str(image), flush=True)
