param(
    [string]$Client='C:/Mythic/Catacombs',
    [string]$Cache='D:/DAoCMigration',
    [string]$Project='D:/Unreal Projects/Camelot/Camelot.uproject',
    [string]$Engine,
    [string]$Python='python',
    [switch]$PrepareOnly,
    [switch]$SkipCombat
)
$ErrorActionPreference='Stop'
. (Join-Path $PSScriptRoot 'UnrealEngine.ps1')
if (!$PrepareOnly) {
    $Engine = Get-CamelotEngineRoot $Engine
    Assert-CamelotEngineReady $Engine | Out-Null
    Assert-CamelotHostProject $Project
}
$taskPluginRoot=Split-Path -Parent $PSScriptRoot
$taskConverter=Join-Path $taskPluginRoot 'tests/build/nif-export/Release/daoc_nif_export.exe'
$taskZoneExporter=Join-Path $taskPluginRoot 'tests/build/client-native/DaocClientLib.Native/Release/daoc_zone_exporter.exe'
if (!(Test-Path -LiteralPath $taskConverter) -or !(Test-Path -LiteralPath $taskZoneExporter)) { throw 'Build the native zone and NIF exporters first; see MIGRATION.md.' }
if (!$PrepareOnly -and (Get-Process UnrealEditor -ErrorAction SilentlyContinue)) { throw 'Save and close Unreal Editor before importing or saving levels.' }
$taskArguments=@('--client',$Client,'--output',$Cache,'--converter',$taskConverter,'--zone-exporter',$taskZoneExporter)
foreach ($taskStage in 'inventory','extract','catalog','characters','animations','equipment','zones') {
    & $Python "$PSScriptRoot/migrate_client.py" @taskArguments --stage $taskStage
    if ($LASTEXITCODE -ne 0) { throw "Preparation failed in $taskStage." }
}
if (!$SkipCombat) {
    & $Python "$PSScriptRoot/prepare_combat.py" --root $Cache --converter $taskConverter
    if ($LASTEXITCODE -ne 0) { throw 'Combat animation preparation failed.' }
}
if (!$PrepareOnly) {
    foreach ($taskKind in 'characters','animations','zones') {
        & "$PSScriptRoot/import_migration.ps1" -Cache $Cache -Kind $taskKind -BatchSize 8 -Project $Project -Engine $Engine
    }
    $env:DAOC_MIGRATION_ROOT=$Cache
    foreach ($taskScript in 'import_equipment.py','bind_migration.py') {
        & "$Engine/Engine/Binaries/Win64/UnrealEditor-Cmd.exe" $Project -EnablePlugins=PythonScriptPlugin -run=pythonscript "-script=$PSScriptRoot/$taskScript" -unattended -nop4 -nosound -NoXGEShaderCompile -NullRHI
        if ($LASTEXITCODE -ne 0) { throw "Import/binding failed in $taskScript." }
    }
    if (!$SkipCombat) {
        & "$PSScriptRoot/import_combat.ps1" -Root $Cache -Client $Client -Project $Project -Editor "$Engine/Engine/Binaries/Win64/UnrealEditor-Cmd.exe"
    }
}
& $Python "$PSScriptRoot/migrate_client.py" @taskArguments --stage report
if ($LASTEXITCODE -ne 0) { throw 'Coverage report failed.' }
Write-Output "Migration finished. Inspect $Cache/coverage.json for unresolved models, animations and zones."
