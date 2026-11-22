param(
    [string]$EngineRoot,
    [switch]$PrepareOnly,
    # The full socket/rendering test requires imported /Game/DAoC assets in the host.
    [switch]$SkipContentTests
)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'UnrealEngine.ps1')
$target = Get-CamelotEngineTarget
if (!$PrepareOnly) {
    $EngineRoot = Get-CamelotEngineRoot $EngineRoot
    Assert-CamelotEngineReady $EngineRoot | Out-Null
}
$pluginRoot = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$buildRoot = Join-Path $pluginRoot "tests/build/ue-$($target.Version)"
$hostRoot = Join-Path $buildRoot 'network-host'
$pluginTarget = Join-Path $hostRoot 'Plugins\CamelotCore'
$moduleRoot = Join-Path $hostRoot 'Source\NetworkHost'
New-Item -ItemType Directory -Force -Path $pluginTarget,$moduleRoot | Out-Null
foreach ($directory in 'Source','Config','Data','ThirdParty') {
    Copy-Item -LiteralPath (Join-Path $pluginRoot $directory) -Destination $pluginTarget -Recurse -Force
}
Copy-Item -LiteralPath (Join-Path $pluginRoot 'CamelotCore.uplugin') -Destination $pluginTarget -Force
@{
    FileVersion = 3
    EngineAssociation = $target.EngineAssociation
    Modules = @(@{ Name='NetworkHost'; Type='Runtime'; LoadingPhase='Default' })
    Plugins = @(@{ Name='CamelotCore'; Enabled=$true })
} | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath (Join-Path $hostRoot 'NetworkHost.uproject') -Encoding utf8
foreach ($kind in 'Editor','Game') {
    $suffix = if ($kind -eq 'Editor') { 'Editor' } else { '' }
    $rules = @"
using UnrealBuildTool;
public class NetworkHost${suffix}Target : TargetRules
{
    public NetworkHost${suffix}Target(TargetInfo Target) : base(Target)
    {
        Type = TargetType.$kind;
        DefaultBuildSettings = BuildSettingsVersion.$($target.BuildSettingsVersion);
        IncludeOrderVersion = EngineIncludeOrderVersion.$($target.IncludeOrderVersion);
        ExtraModuleNames.Add("NetworkHost");
    }
}
"@
    $rules | Set-Content -LiteralPath (Join-Path $hostRoot "Source/NetworkHost$suffix.Target.cs") -Encoding utf8
}
'using UnrealBuildTool; public class NetworkHost : ModuleRules { public NetworkHost(ReadOnlyTargetRules Target) : base(Target) { PCHUsage=PCHUsageMode.UseExplicitOrSharedPCHs; PublicDependencyModuleNames.AddRange(new[]{"Core","CoreUObject","Engine"}); } }' | Set-Content -LiteralPath (Join-Path $moduleRoot 'NetworkHost.Build.cs')
@'
#include "Modules/ModuleManager.h"
IMPLEMENT_PRIMARY_GAME_MODULE(FDefaultGameModuleImpl, NetworkHost, "NetworkHost");
'@ | Set-Content -LiteralPath (Join-Path $moduleRoot 'NetworkHost.cpp')
if ($PrepareOnly) {
    Write-Output "Prepared UE $($target.Version) Editor and Game targets: $hostRoot"
    Write-Output 'No Unreal build, asset conversion, or host-project upgrade was run.'
    return
}
foreach ($buildTarget in 'NetworkHost','NetworkHostEditor') {
    & (Join-Path $EngineRoot 'Engine/Build/BatchFiles/Build.bat') $buildTarget Win64 Development "-Project=$hostRoot/NetworkHost.uproject" -WaitMutex -NoHotReloadFromIDE -NoUBTMakefiles -NoUBA
    if ($LASTEXITCODE -ne 0) { throw "UE $($target.Version) $buildTarget build failed" }
}
$reportName = if ($SkipContentTests) { 'core-report' } else { 'network-report' }
$report = Join-Path $buildRoot $reportName
$testLog = Join-Path $buildRoot "$reportName.log"
$testFilter = if ($SkipContentTests) { 'DAoC.Network.CamelotCoreIdentity' } else { 'DAoC.Network.' }
$expectedTests = if ($SkipContentTests) { 1 } else { 2 }
& (Join-Path $EngineRoot 'Engine\Binaries\Win64\UnrealEditor-Cmd.exe') "$hostRoot\NetworkHost.uproject" "-ExecCmds=Automation RunTests $testFilter" '-TestExit=Automation Test Queue Empty' -unattended -NullRHI -nosplash -nop4 -nosound "-ReportExportPath=$report" "-abslog=$testLog"
if ($LASTEXITCODE -ne 0) { throw "UE5 automation failed; see $testLog" }
$reportFile = Join-Path $report 'index.json'
if (!(Test-Path -LiteralPath $reportFile)) { throw "UE automation produced no report; check test discovery and plugin loading in $testLog" }
$results = Get-Content -LiteralPath $reportFile -Raw | ConvertFrom-Json
if ($results.failed -gt 0 -or $results.succeeded -lt $expectedTests) { throw "UE5 automation did not pass; see $report" }
Write-Output "Camelot Core UE $($target.Version) verification passed ($($results.succeeded) tests); report: $report"
