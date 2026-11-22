"""Explicit engine selection and migration readiness checks; never launch Unreal."""
import json
import os
from pathlib import Path

TARGET_FILE = Path(__file__).resolve().parents[1] / 'Config/EngineTarget.json'


def resolve_editor_executable(name='UnrealEditor-Cmd.exe', engine_root=None):
    configured = engine_root or os.environ.get('CAMELOT_ENGINE_ROOT')
    if not configured:
        raise RuntimeError('Supply an engine root or set CAMELOT_ENGINE_ROOT.')
    root = Path(configured).resolve()
    target = json.loads(TARGET_FILE.read_text(encoding='utf-8'))['Version']
    required = (
        'Engine/Build/Build.version',
        'Engine/Build/BatchFiles/Build.bat',
        'Engine/Source/UnrealGame.Target.cs',
        'Engine/Source/UnrealEditor.Target.cs',
        'Engine/Binaries/DotNET/UnrealBuildTool/UnrealBuildTool.dll',
        f'Engine/Binaries/Win64/{name}',
    )
    for relative in required:
        if not (root / relative).is_file():
            raise RuntimeError(f'UE {target} is not ready: missing {relative}. Finish installation first.')
    build = json.loads((root / required[0]).read_text(encoding='utf-8-sig'))
    actual = '.'.join(str(build[key]) for key in ('MajorVersion', 'MinorVersion', 'PatchVersion'))
    if actual != target:
        raise RuntimeError(f'Engine version mismatch: target {target}, found {actual}.')
    return root / required[-1]
