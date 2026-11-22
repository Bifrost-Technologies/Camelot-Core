param(
    [string]$Config,
    [string]$Executable,
    [string]$Project='D:/Unreal Projects/Camelot/Camelot.uproject',
    [string]$Map='/Game/DAoC/Maps/DAoCWorld',
    [string]$ServerAddress,
    [ValidateRange(1,65535)][int]$ServerPort=10300,
    [string]$Username,
    [string]$CharacterName,
    [ValidateRange(1,3)][int]$Realm=1,
    [PSCredential]$Credential,
    [switch]$Packaged,
    [string[]]$AdditionalArguments=@()
)
$ErrorActionPreference='Stop'
. (Join-Path $PSScriptRoot 'UnrealEngine.ps1')
if (!$Packaged) {
    $Executable = Get-CamelotEditorExecutable $Executable 'UnrealEditor.exe'
    Assert-CamelotHostProject $Project
} elseif (!$Executable) {
    throw 'Supply the packaged game executable explicitly.'
}
if (!(Test-Path -LiteralPath $Executable -PathType Leaf)) { throw 'Game executable not found.' }
if (!$Config -and !$Username -and !$Credential) { throw 'Provide a login config, Username, or Credential.' }
$launchArguments=[System.Collections.Generic.List[string]]::new()
if (!$Packaged) { $launchArguments.Add($Project) }
if ($Map) { $launchArguments.Add($Map) }
if (!$Packaged) { $launchArguments.Add('-game') }
if ($Config) { $launchArguments.Add('-CamelotConfig='+(Resolve-Path -LiteralPath $Config).Path) }
if ($Credential) { $Username=$Credential.UserName }
if ($ServerAddress) { $launchArguments.Add('-CamelotServer='+$ServerAddress) }
if ($PSBoundParameters.ContainsKey('ServerPort')) { $launchArguments.Add('-CamelotPort='+$ServerPort) }
if ($Username) { $launchArguments.Add('-CamelotUsername='+$Username) }
if ($CharacterName) { $launchArguments.Add('-CamelotCharacter='+$CharacterName) }
if ($PSBoundParameters.ContainsKey('Realm')) { $launchArguments.Add('-CamelotRealm='+$Realm) }
$launchArguments.Add('-CamelotAutoConnect')
foreach ($extraArgument in $AdditionalArguments) { $launchArguments.Add($extraArgument) }
$launchInfo=[System.Diagnostics.ProcessStartInfo]::new()
$launchInfo.FileName=$Executable
$launchInfo.UseShellExecute=$false
$launchInfo.WorkingDirectory=Split-Path -Parent $Executable
if ($launchInfo.PSObject.Properties.Name -contains 'ArgumentList') {
    foreach ($launchArgument in $launchArguments) { $launchInfo.ArgumentList.Add($launchArgument) }
} else {
    # Windows command line quoting, including trailing backslashes.
    $launchInfo.Arguments=($launchArguments | ForEach-Object { '"'+[regex]::Replace([regex]::Replace($_,'(\\*)"','$1$1\"'),'(\\+)$','$1$1')+'"' }) -join ' '
}
if ($Credential) { $launchInfo.EnvironmentVariables['CAMELOT_PASSWORD']=$Credential.GetNetworkCredential().Password }
$launchProcess=[System.Diagnostics.Process]::Start($launchInfo)
Write-Output "Camelot started (PID $($launchProcess.Id))."
