param(
    [string]$Cache='D:/DAoCMigration',
    [ValidateSet('characters','zones','animations')][string]$Kind='characters',
    [int]$BatchSize=128,
    [string]$Project='D:/Unreal Projects/Camelot/Camelot.uproject',
    [string]$Engine
)
$ErrorActionPreference='Stop'
. (Join-Path $PSScriptRoot 'UnrealEngine.ps1')
$Engine = Get-CamelotEngineRoot $Engine
Assert-CamelotEngineReady $Engine | Out-Null
Assert-CamelotHostProject $Project
if (Get-Process UnrealEditor -ErrorAction SilentlyContinue) { throw 'Save and close Unreal Editor before importing assets.' }
if ($BatchSize -lt 1 -or $BatchSize -gt 256) { throw 'BatchSize must be 1..256.' }
$env:DAOC_MIGRATION_ROOT=$Cache
$env:DAOC_MIGRATION_KIND=$Kind
$env:DAOC_MIGRATION_LIMIT=$BatchSize.ToString()
$taskReport=Join-Path $Cache 'unreal-import.json'
$taskCount=-1
for ($taskBatch=0; $taskBatch -lt 1000; $taskBatch++) {
    $taskPrevious=$taskCount
    if (Test-Path -LiteralPath $taskReport) {
        $taskState=Get-Content -LiteralPath $taskReport -Raw | ConvertFrom-Json
        $taskCount=@($taskState.$Kind.psobject.Properties).Count
    } else { $taskCount=0 }
    if ($taskCount -eq $taskPrevious) { break }
    $taskLog=Join-Path $Cache ("import-$Kind-$taskBatch.log")
    & "$Engine/Engine/Binaries/Win64/UnrealEditor-Cmd.exe" $Project -EnablePlugins=PythonScriptPlugin -run=pythonscript "-script=$PSScriptRoot/import_migration.py" -unattended -nop4 -nosound -NoXGEShaderCompile -NullRHI -stdout -FullStdOutLogOutput *> $taskLog
    if ($LASTEXITCODE -ne 0) { throw "Import process failed; see $taskLog" }
    Write-Output "$Kind batch $taskBatch finished; $taskCount previously recorded jobs."
}
Write-Output "Import finished. Coverage and per-job errors are in $taskReport."
