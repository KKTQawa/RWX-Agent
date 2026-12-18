[CmdletBinding()]
param(
    [Parameter(Mandatory)]
    [ValidateNotNullOrEmpty()]
    [string]$Run,

    # full  = a full match run (start-evaluation-run.ps1)
    # micro = a CASE run (start-micro-evaluation-run.ps1)
    [Parameter(Mandatory)]
    [ValidateSet('full', 'micro')]
    [string]$Kind,

    # Required for -Kind micro; the managed case whose docs go into the run.
    [string]$Case
)

$ErrorActionPreference = 'Stop'

$repo = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$runPath = [System.IO.Path]::GetFullPath($Run)

# --- documents -------------------------------------------------------------
# The Agent only ever sees <run>, so the rules, the command manual and the background material
# travel with the run instead of being read back out of the repository.
$docsDir = Join-Path $runPath 'docs'
New-Item -ItemType Directory -Path $docsDir -Force | Out-Null

if ($Kind -eq 'full') {
    # 独立工具链（元工具 mcp__rwx__rwx）用 *_independent.md 作为交给 Agent 的规则与提示词，
    # 但复制进 <run>\docs 时仍用 Agent 认得的固定名字 START.md。
    # 提示词不再进 <run>：它是评测方按局下发的，留在仓库里只有一份，避免 Agent 读到别的局/旧版。
    # 不再复制 tools\：独立链不经过 rwx-cli.py。
    New-Item -ItemType Directory -Path (Join-Path $docsDir 'strategy') -Force | Out-Null
    $items = @(
        @{ From = 'strategy\strategy_human.md'; To = 'strategy\strategy_human.md' },
        @{ From = 'help_zh.md';                  To = 'help_zh.md' },
        @{ From = 'help.md';                     To = 'help.md' },
        @{ From = 'map_show_id.md';              To = 'map_show_id.md' },
        @{ From = 'START_independent.md';        To = 'START.md' }
    )
    foreach ($item in $items) {
        $source = Join-Path $repo "agent-operation\$($item.From)"
        if (-not (Test-Path -LiteralPath $source)) {
            throw "Missing document to copy into the run: $source"
        }
        Copy-Item -LiteralPath $source -Destination (Join-Path $docsDir $item.To)
    }
}
else {
    if (-not $Case) { throw '-Kind micro needs -Case <CASE1-duel|CASE2-LTE|CASE3-Transport|CASE4-Retreat>.' }
    # The case docs travel with the run; its prompt is handed to the Agent, not copied into <run>.
    $items = @('START.md', 'commands.md')
    foreach ($item in $items) {
        $source = Join-Path $repo "evaluate\micro\$Case\$item"
        if (-not (Test-Path -LiteralPath $source)) {
            throw "Missing document to copy into the run: $source"
        }
        Copy-Item -LiteralPath $source -Destination $docsDir
    }
}

# --- maps ------------------------------------------------------------------
# A full match picks its map out of the lobby list, so every run carries the same map pack instead of
# depending on what happens to be enabled in the repository. Merged over <run>\mods; `-Force` replaces
# files of the same name. CASE runs load their own scenario map directly and need none of these.
if ($Kind -eq 'full') {
    $modsSource = Join-Path $repo 'mods\maps_tmx\mods'
    if (-not (Test-Path -LiteralPath $modsSource)) {
        throw "Missing map pack to copy into the run: $modsSource"
    }
    Copy-Item -LiteralPath $modsSource -Destination $runPath -Recurse -Force
}

Get-ChildItem -LiteralPath $docsDir | Select-Object -ExpandProperty Name
