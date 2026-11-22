param([string]$NativeDirectory = (Join-Path $PSScriptRoot '..\..\..\..\DOLSharp\Camelot\Native'))
$ErrorActionPreference = 'Stop'
$destination = Join-Path $PSScriptRoot '..\Source\CamelotCore\Private\Camelot'
New-Item -ItemType Directory -Force -Path $destination | Out-Null
Copy-Item -LiteralPath (Join-Path $NativeDirectory 'include\CamelotClient.h') -Destination (Join-Path $destination 'CamelotClient.h')
Copy-Item -LiteralPath (Join-Path $NativeDirectory 'src\CamelotClient.cpp') -Destination (Join-Path $destination 'CamelotClient.cpp')
Write-Output "Synced native Camelot protocol sources to $destination"
