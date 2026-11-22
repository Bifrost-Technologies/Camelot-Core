param(
    [string]$Root = 'D:/DAoCMigration',
    [string]$Client = 'C:/Mythic/Catacombs',
    [string]$Editor,
    [string]$Project = 'D:/Unreal Projects/Camelot/Camelot.uproject',
    [int]$BatchSize = 3
)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'UnrealEngine.ps1')
$Editor = Get-CamelotEditorExecutable $Editor
Assert-CamelotHostProject $Project
if ($BatchSize -lt 1) { throw 'BatchSize must be positive' }
$combatScript = Join-Path $PSScriptRoot 'import_combat.py'
$combatReport = Get-Content -LiteralPath (Join-Path $Root 'combat-preparation.json') -Raw | ConvertFrom-Json
$combatModels = @($combatReport.models.PSObject.Properties.Name)
function Import-CombatPhase([string]$Phase, [string]$Models = '') {
    $combatLog = Join-Path $Root ("combat-import-$Phase-$Models.log")
    & $Editor $Project '-run=PythonScript' "-script=$combatScript" "-CombatRoot=$Root" "-CombatClient=$Client" "-CombatPhase=$Phase" "-CombatModels=$Models" '-DaocOffline' '-unattended' '-nop4' '-nosplash' '-NullRHI' '-AllowCommandletAudio' "-abslog=$combatLog" *> ($combatLog + '.console')
    if ($LASTEXITCODE -ne 0) { throw "Combat import failed: $combatLog" }
}
for ($combatIndex = 0; $combatIndex -lt $combatModels.Count; $combatIndex += $BatchSize) {
    $combatLast = [Math]::Min($combatIndex + $BatchSize - 1, $combatModels.Count - 1)
    $combatBatch = $combatModels[$combatIndex..$combatLast] -join ','
    Write-Output "Importing combat models $combatBatch"
    Import-CombatPhase 'animations' $combatBatch
}
Import-CombatPhase 'sounds'
Import-CombatPhase 'catalog'
Import-CombatPhase 'aliases'
Write-Output 'Combat animations, sounds and mappings imported.'
