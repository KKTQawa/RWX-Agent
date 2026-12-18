#Requires -Version 7
<#
.SYNOPSIS
Start a configured CUA room and capture its video, input, and replay.
.DESCRIPTION
Run the copy placed at the root of a CUA run by start-cua-evaluation-run.ps1 -Dataset.
Keep this PowerShell terminal open until the match ends.
#>
[CmdletBinding()]
param(
    [string]$DatasetRoot,
    [string]$Data
)

$ErrorActionPreference = 'Stop'
$run = $PSScriptRoot
if (-not (Test-Path -LiteralPath (Join-Path $run 'port') -PathType Leaf)) {
    throw "找不到对局端口文件：$run\port"
}
if (-not $DatasetRoot) {
    $windowConfig = Get-Content -LiteralPath (Join-Path $run 'cua-window.json') -Raw | ConvertFrom-Json
    $DatasetRoot = $windowConfig.datasetRoot
}
if (-not $DatasetRoot) {
    $DatasetRoot = Join-Path $run '..\..\RWX-Dataset'
}
$entry = Join-Path $DatasetRoot 'start_match.py'
if (-not (Test-Path -LiteralPath $entry -PathType Leaf)) {
    throw "找不到 $entry。请用 -DatasetRoot 指定 RWX-Dataset 目录。"
}
$pythonArguments = @($entry, '--start-run', $run)
if ($Data) { $pythonArguments += @('--data', $Data) }
& python @pythonArguments
exit $LASTEXITCODE
