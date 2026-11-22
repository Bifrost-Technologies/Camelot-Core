# Shared engine selection for builds, imports, and launchers.
function Get-CamelotEngineTarget {
    Get-Content -LiteralPath (Join-Path $PSScriptRoot '../Config/EngineTarget.json') -Raw | ConvertFrom-Json
}

function Get-CamelotEngineRoot([string]$EngineRoot) {
    if (!$EngineRoot) { $EngineRoot = $env:CAMELOT_ENGINE_ROOT }
    if (!$EngineRoot) {
        $association = (Get-CamelotEngineTarget).EngineAssociation
        $install = Get-ItemProperty -LiteralPath "HKLM:\SOFTWARE\EpicGames\Unreal Engine\$association" -ErrorAction SilentlyContinue
        if ($install) { $EngineRoot = $install.InstalledDirectory }
    }
    if (!$EngineRoot) { throw 'Pass an engine directory or set CAMELOT_ENGINE_ROOT.' }
    [IO.Path]::GetFullPath($EngineRoot)
}

function Assert-CamelotEngineReady([string]$EngineRoot) {
    $target = Get-CamelotEngineTarget
    $required = @(
        'Engine/Build/Build.version',
        'Engine/Build/BatchFiles/Build.bat',
        'Engine/Source/UnrealGame.Target.cs',
        'Engine/Source/UnrealEditor.Target.cs',
        'Engine/Binaries/DotNET/UnrealBuildTool/UnrealBuildTool.dll',
        'Engine/Binaries/Win64/UnrealEditor-Cmd.exe'
    )
    foreach ($relative in $required) {
        if (!(Test-Path -LiteralPath (Join-Path $EngineRoot $relative) -PathType Leaf)) {
            throw "UE $($target.Version) is not ready: missing $relative. Finish installation before building or importing."
        }
    }
    $build = Get-Content -LiteralPath (Join-Path $EngineRoot 'Engine/Build/Build.version') -Raw | ConvertFrom-Json
    $actual = "$($build.MajorVersion).$($build.MinorVersion).$($build.PatchVersion)"
    if ($actual -ne $target.Version) {
        throw "Engine version mismatch: target $($target.Version), found $actual. Select the intended installation explicitly."
    }
    $build
}

function Get-CamelotEditorExecutable([string]$Executable, [string]$Name = 'UnrealEditor-Cmd.exe') {
    if ($Executable) {
        $root = [IO.Path]::GetFullPath((Join-Path (Split-Path -Parent $Executable) '../../..'))
    } else {
        $root = Get-CamelotEngineRoot ''
        $Executable = Join-Path $root "Engine/Binaries/Win64/$Name"
    }
    Assert-CamelotEngineReady $root | Out-Null
    if (!(Test-Path -LiteralPath $Executable -PathType Leaf)) { throw "Editor executable not found: $Executable" }
    $Executable
}

function Assert-CamelotHostProject([string]$Project) {
    $descriptor = Get-Content -LiteralPath $Project -Raw | ConvertFrom-Json
    $association = (Get-CamelotEngineTarget).EngineAssociation
    if ($descriptor.EngineAssociation -ne $association) {
        throw "Host EngineAssociation must be $association. Upgrade a copy explicitly before using migration/import tools; no project was changed."
    }
}
