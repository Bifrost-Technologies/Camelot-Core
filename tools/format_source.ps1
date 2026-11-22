param(
    [string]$ClangFormat = 'clang-format'
)
$ErrorActionPreference = 'Stop'
$taskRoot = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$taskFiles = @(
    Get-ChildItem -LiteralPath (Join-Path $taskRoot 'Source') -Recurse -File |
        Where-Object { $_.Extension -in '.h', '.cpp', '.hpp', '.c', '.cc', '.cxx' } |
        ForEach-Object { $_.FullName }
    Get-ChildItem -LiteralPath (Join-Path $taskRoot 'tests') -File |
        Where-Object { $_.Extension -in '.h', '.cpp', '.hpp', '.c', '.cc', '.cxx' } |
        ForEach-Object { $_.FullName }
)
Push-Location $taskRoot
try {
    # ColumnLimit 0 retains existing wraps. First unwrap using a generous limit,
    # then apply the repository's unlimited-width policy.
    $taskStylePath = Join-Path $taskRoot 'tools/.clang-format.unwrap'
    try {
        $taskStyle = [IO.File]::ReadAllText((Join-Path $taskRoot '.clang-format')).Replace('ColumnLimit: 0', 'ColumnLimit: 100000')
        [IO.File]::WriteAllText($taskStylePath, $taskStyle)
        & $ClangFormat -i "--style=file:$taskStylePath" @taskFiles
        if ($LASTEXITCODE -ne 0) { throw 'Could not unwrap source files.' }
    }
    finally { if (Test-Path -LiteralPath $taskStylePath) { Remove-Item -LiteralPath $taskStylePath } }
    & $ClangFormat -i --style=file @taskFiles
    if ($LASTEXITCODE -ne 0) { throw 'Could not format source files.' }
    Write-Output "Formatted $($taskFiles.Count) source files."
}
finally { Pop-Location }
