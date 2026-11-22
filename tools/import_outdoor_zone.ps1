param(
    [Parameter(Mandatory=$true)][string]$ZoneDirectory,
    [Parameter(Mandatory=$true)][string]$ExtractRoot,
    [string]$DisplayName='',
    [string]$Project='D:\Unreal Projects\Camelot\Camelot.uproject',
    [string]$Engine,
    [string]$TexturesRoot='C:\Program Files (x86)\Electronic Arts\Dark Age of Camelot',
    [string]$Python='C:\Users\proje\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe'
)
$ErrorActionPreference='Stop'
. (Join-Path $PSScriptRoot 'UnrealEngine.ps1')
$Engine = Get-CamelotEngineRoot $Engine
Assert-CamelotEngineReady $Engine | Out-Null
Assert-CamelotHostProject $Project
$resolvedZone=(Resolve-Path -LiteralPath $ZoneDirectory).Path
$zoneFolder=Split-Path -Path $resolvedZone -Leaf
if ($zoneFolder -notmatch '^zone([0-9]+)$') { throw 'Expected an extracted outdoor zoneNNN directory.' }
$zoneNumber=[int]$Matches[1]
$zoneDigits=$zoneNumber.ToString('000')
if (!(Test-Path -LiteralPath "$resolvedZone/terrain.pcx") -and !(Test-Path -LiteralPath "$resolvedZone/terrain.png")) { throw 'Outdoor terrain export required; dungeons are excluded.' }
if (Get-Process UnrealEditor -ErrorAction SilentlyContinue) { throw 'Save and close Unreal Editor before importing zone assets.' }
$pluginRoot=Split-Path -Path $PSScriptRoot -Parent
$converter=Join-Path $pluginRoot 'tests/build/nif-export/Release/daoc_nif_export.exe'
if (!(Test-Path -LiteralPath $converter)) { throw 'Build tools/nif-export first; see README.' }
$output=Join-Path $pluginRoot "tests/build/profile-import-$zoneDigits"
New-Item -ItemType Directory -Path $output -Force | Out-Null
& $Python (Join-Path $PSScriptRoot 'prepare_zone_objects.py') --zone $resolvedZone --root $ExtractRoot --converter $converter --output $output --textures-root $TexturesRoot
if ($LASTEXITCODE -ne 0) { throw 'NIF preparation failed; inspect reported missing assets.' }
$commandlet=Join-Path $Engine 'Engine/Binaries/Win64/UnrealEditor-Cmd.exe'
& $commandlet $Project '-run=DaocObjects' "-ObjectDirectory=$output" '-Reimport' '-SelfTest' '-unattended' '-nop4' '-nosound' '-NoXGEShaderCompile' '-NullRHI'
if ($LASTEXITCODE -ne 0) { throw 'NIF import failed.' }
$job=Join-Path $output 'profile-job.json'
@{directory=$resolvedZone;zone_id=$zoneDigits;display_name=$DisplayName} | ConvertTo-Json | Set-Content -LiteralPath $job -Encoding utf8
$previousJob=$env:DAOC_ZONE_PROFILE_JOB
try {
    $env:DAOC_ZONE_PROFILE_JOB=$job
    & $commandlet $Project '-EnablePlugins=PythonScriptPlugin' '-run=pythonscript' "-script=$(Join-Path $PSScriptRoot 'create_outdoor_profile.py')" '-unattended' '-nop4' '-nosound' '-NoXGEShaderCompile' '-AllowCommandletRendering' '-RenderOffscreen'
    if ($LASTEXITCODE -ne 0) { throw 'Profile creation failed.' }
} finally { $env:DAOC_ZONE_PROFILE_JOB=$previousJob }
Write-Output "Prepared zone $zoneDigits and registered its profile in DAoCWorld. Edit its Scenery Replacements and Enhanced Terrain Material in Content Browser."
