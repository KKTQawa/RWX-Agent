<#
    Points every installed agent harness at the rwx MCP server, pinned to one run directory.

    The pin matters: the server talks to whatever `RWX_RUN` names, and a wrong directory means
    commands land in a different game. There is deliberately no "find the newest run" fallback --
    the launcher already knows the exact directory it just created, so it passes it here.

    Harnesses read their MCP config at session start, so a session that is already open keeps the
    run it started with. Run this before launching the agent, or restart that session. DSH has no
    `mcp add` command and is edited by hand (the `mcp-rwx` block in its cordis.patch.yml).

    Safe to repeat: `mcp add` replaces an existing entry instead of adding a second one.
#>
[CmdletBinding()]
param(
    # Run directory to pin. Omit it to re-register without changing the current pin.
    [string]$Run
)

$ErrorActionPreference = 'Stop'

$node = Get-Command node.exe -ErrorAction SilentlyContinue
if (-not $node) {
    Write-Warning 'node.exe is not on PATH; leaving MCP registration alone.'
    return
}
$server = Join-Path $PSScriptRoot 'mcp-rwx.js'
if ($Run) { $Run = [System.IO.Path]::GetFullPath($Run) }

foreach ($harness in 'codex', 'pi') {
    if (-not (Get-Command $harness -ErrorAction SilentlyContinue)) { continue }
    $cliArgs = @('mcp', 'add', 'rwx')
    if ($Run) { $cliArgs += @('--env', "RWX_RUN=$Run") }
    $cliArgs += @('--', $node.Source, $server)
    & $harness @cliArgs 2>&1 | Out-Null
    if ($LASTEXITCODE -ne 0) {
        Write-Warning "$harness mcp add failed with exit code $LASTEXITCODE; its rwx entry is unchanged."
    } else {
        Write-Host ("{0}: rwx MCP registered{1}." -f $harness, $(if ($Run) { " -> $Run" } else { '' }))
    }
}
