#Requires -Version 7
<#
.SYNOPSIS
Start one CUA (mouse + keyboard) evaluation run: a visible client with a pinned window.

.DESCRIPTION
The client is always visible — the Agent drives it through a window-level mouse/keyboard endpoint,
and there is no `-Headless` for that. The game itself pins the client area (`--cua=<window.json>`),
so no tool ever moves or resizes the window: whatever `-ClientSize`/`-ClientPos` say is what the
whole match uses.

What travels with the run is the CUA participant kit, not the CLI kit:

  * `docs\`   — `prompt_CUA.md` (actions, coordinates, in-game keys), `百科.md` (unit tables) and
    `docs\strategy\` (the `agent-operation\strategy` play guide: openings, economy, tactics)
  * `tool\`   — `cua_server.py` (the endpoint the Agent starts), `cua-cli.ps1` (its client) and
    `start-match.ps1` (the administrator's one-shot "start this match", no arguments at all)

`rwx.cmd`, `help_zh.md` and the map pack are deliberately not copied: the Agent's only channel is
the mouse and the keyboard.

With `-Match <json>` the script **only configures** the room (map, seats, teams, fog, income) and
stops there — starting is a separate, deliberate step:

```powershell
& '<run>\tool\start-match.ps1'      # the only thing it sends is rwx-battleroom-start --cua --record
```

Without `-Match` the run is only launched and the administrator configures the room by hand (the
script prints the commands), then starts it with the same `<run>\tool\start-match.ps1`.

`-Terminal` opens an interactive keyboard/mouse shell in the run directory: type an action
(`CLICK 640,480`) and it is sent once, `!start` starts the match, `exit` ends the shell. Useful for
trying the controls by hand before handing the run over.

.PARAMETER Match
Match config JSON, applied to the room **without starting it**. Seats are
`spawn → {"role": <AI id|name|Player>, "team": 1-10|A-J}` — a CUA match needs exactly one `Player` and
at least one seat on another team, unlisted spawns stay empty. Team is mandatory: left out, the room
puts everyone in one team and the match has no opponent. `fog` defaults to `los` (重雾), `income`
to 2. Start the match with `<run>\tool\start-match.ps1` when the Agent is ready.

.PARAMETER Terminal
Open an interactive keyboard/mouse terminal in the run: each typed line is sent once (no persistent
connection), `!start` starts the configured match, `exit` ends the shell. The window starts the CUA
endpoint itself when none is running, so the administrator can play by hand without any other tool.

.PARAMETER DatasetCollection
Open the battle room for human setup and arm the engine replay and result files for its next game.
Use the battle room's Start Game button. The external dataset recorder watches this run separately.

.PARAMETER Dataset
Copy start-dataset-match.ps1 to the run root. After configuring the room, run that script to start
the match and automatically capture video, mouse, keyboard, and replay to RWX-Dataset.
The dataset window disables its minimize and close buttons. End the match to let it close automatically.

.EXAMPLE
# 只开客户端 + 把一张图搬进 run，然后照脚本打印的命令自己开局
.\agent-operation\server\start-cua-evaluation-run.ps1 -Run X:\game\RWX-multiagent\cua-001 `
    -ClientSize 1480x810 -Map 'Whale_[2p]_[By Tstis]'

.EXAMPLE
# 按配置把房间摆好（不自动开局），准备好后用 run 里的开局脚本开
.\agent-operation\server\start-cua-evaluation-run.ps1 -Run X:\game\RWX-multiagent\cua-002 `
    -Match evaluate\CUA\match.example.json -ClientSize 1280x960
& 'X:\game\RWX-multiagent\cua-002\tool\start-match.ps1'

.PARAMETER Map
Copy this map into the run: the same-named `.tmx` (plus its `_map.png` preview) is taken from
`-MapsFrom\maps` (default `<repo>\mods\maps`) and put under `<run>\mods\maps`, because the game only
lists maps that physically sit there. With `-Match` the config's `map` is copied as well; without
`-Match` the script prints the commands that start the match on that map.

.PARAMETER ClientSize
Client area in pixels the game pins itself to (`1280x720`). `-Dsun.java2d.uiScale=1` is passed so
these are real client pixels, not DPI-scaled ones.

.PARAMETER ClientPos
`x,y` to pin the window's top-left corner. Omitted: the game centres the **client area** in the work
area, so a `-ClientSize` box of that size lands dead centre on screen.

.EXAMPLE
.\agent-operation\server\start-cua-evaluation-run.ps1 -Run X:\game\RWX-multiagent\cua-001 `
    -Match .\matches\cua-1v1.json -ClientSize 1280x960
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory)]
    [ValidateNotNullOrEmpty()]
    [string]$Run,

    [ValidateRange(1, 3)]
    [int]$Tier = 2,

    [bool]$CommandCenterWinCondition = $true,

    [string]$Match,

    [string]$Map,

    [string]$MapsFrom,

    [switch]$ListMaps,

    [ValidatePattern('^\d+x\d+$')]
    [string]$ClientSize = '1280x720',

    [ValidatePattern('^-?\d+,-?\d+$')]
    [string]$ClientPos,

    # 打开一个交互式键鼠终端：直接敲动作（`CLICK 640,480`），一行一条单发；`!start` 开局，`!exit` 关窗。
    [switch]$Terminal,

    [switch]$Dataset,

    [switch]$DatasetCollection
)

$ErrorActionPreference = 'Stop'

$repo = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$cuaDir = Join-Path $repo 'evaluate\CUA'
$cliPath = Join-Path $repo 'agent-operation\tools\rwx-cli.py'
if (-not $MapsFrom) { $MapsFrom = Join-Path $repo 'mods' }

# --- 地图查找 ---------------------------------------------------------------
function Normalize-MapName([string]$value) { ($value -replace '[^\p{L}\p{N}]', '').ToLowerInvariant() }
$mapsDir = Join-Path $MapsFrom 'maps'
$mapCandidates = if (Test-Path -LiteralPath $mapsDir) {
    @(Get-ChildItem -LiteralPath $mapsDir -Filter '*.tmx' -File | Sort-Object BaseName)
} else { @() }
if ($ListMaps) {
    if (-not $mapCandidates.Count) { throw "找不到地图目录：$mapsDir（用 -MapsFrom 指定含 maps\ 的目录）" }
    $mapCandidates | ForEach-Object { $_.BaseName }
    return
}
function Find-MapFile([string]$name) {
    if (-not $name) { return $null }
    if (-not $mapCandidates.Count) { throw "找不到地图目录：$mapsDir（用 -MapsFrom 指定含 maps\ 的目录）" }
    $wanted = ($name -replace '\.tmx$', '')
    $hit = $mapCandidates | Where-Object { $_.BaseName -eq $wanted } | Select-Object -First 1
    if (-not $hit) { $hit = $mapCandidates | Where-Object { $_.BaseName -ieq $wanted } | Select-Object -First 1 }
    if (-not $hit) {
        $target = Normalize-MapName $wanted
        $hit = $mapCandidates | Where-Object { (Normalize-MapName $_.BaseName) -eq $target } | Select-Object -First 1
        if (-not $hit) {
            $hit = $mapCandidates | Where-Object { (Normalize-MapName $_.BaseName).Contains($target) } | Select-Object -First 1
        }
    }
    if (-not $hit) {
        $names = ($mapCandidates | ForEach-Object { '  ' + $_.BaseName }) -join "`n"
        throw "找不到地图：$name。$mapsDir 下可选：`n$names"
    }
    return $hit
}

# --- 阵营 -------------------------------------------------------------------
# 房间里的阵营是 1-10（界面显示 A-J），`rwx-battleroom-set-player --switch` 两种都收。
function Resolve-TeamValue([object]$value) {
    $text = ([string]$value).Trim()
    if ($text -match '^[A-Ja-j]$') { return ([int][char]$text.ToUpperInvariant()) - [int][char]'A' + 1 }
    $number = 0
    if ([int]::TryParse($text, [ref]$number) -and $number -ge 1 -and $number -le 10) { return $number }
    throw "阵营必须是 1-10 或 A-J：$value"
}
function TeamLabel([int]$team) { [string][char]([int][char]'A' + $team - 1) }

# --- 对局配置 ---------------------------------------------------------------
# -Match 决定打哪张图、谁坐哪、谁和谁一伙、雾和收入；没有它就只有“窗口开好”这一件事。
$config = $null
$matchMap = $null
# 出生点 → @{ Role = 'hard' | 'Player'; Team = 1..10 }
$seats = @{}
$playerSpawn = $null
$fog = 'los'
$income = 2
if ($Match) {
    $matchPath = (Resolve-Path -LiteralPath $Match).Path
    $config = Get-Content -LiteralPath $matchPath -Raw | ConvertFrom-Json
    $matchMap = [string]$config.map
    if (-not $matchMap) { throw "对局配置缺少 `"map`"：$matchPath" }
    if ($config.fog) { $fog = [string]$config.fog }
    if ($null -ne $config.income) { $income = [double]$config.income }
    if ($config.seats) {
        foreach ($property in $config.seats.PSObject.Properties) {
            $spawn = 0
            if (-not [int]::TryParse($property.Name, [ref]$spawn) -or $spawn -lt 1) {
                throw "对局配置的席位必须是出生点编号（1 起）：$($property.Name)"
            }
            $spec = $property.Value
            $role = if ($spec -is [string]) { [string]$spec } else { [string]$spec.role }
            if (-not $role) { throw "出生点 $spawn 的角色是空的（写成 {'role': '<AI id|Player>', 'team': 1}）" }
            # 阵营必须显式给：留空时房间会把所有人塞进同一队，开局就没有敌人。
            $team = if ($spec -is [string]) { $null } else { $spec.team }
            if ($null -eq $team) {
                throw "出生点 $spawn 缺少 `"team`"：CUA 对局必须显式指定阵营（1-10，或 A-J）"
            }
            $teamValue = Resolve-TeamValue $team
            $seats[$spawn] = @{ Role = $role; Team = $teamValue }
        }
    }
    $players = @($seats.Keys | Where-Object { $seats[$_].Role -match '^player$' })
    if ($players.Count -ne 1) {
        throw "CUA 对局必须正好有一个 Player 席位（当前 $($players.Count) 个）"
    }
    $playerSpawn = $players[0]
    if ($seats.Count -lt 2) { throw '对局配置至少要有一个 AI 席位' }
    $others = @($seats.Keys | Where-Object { $_ -ne $playerSpawn -and $seats[$_].Team -ne $seats[$playerSpawn].Team })
    if (-not $others.Count) { throw '本地玩家和所有 AI 都在同一阵营，这局不会有敌人' }
}

# 要搬进 run 的地图：对局配置里那张、和/或 -Map 指的那张（同名 `.tmx` 从 -MapsFrom\maps 里找）。
# 游戏只在启动时扫一次地图索引，所以必须在大厅打开前就把文件放好。
$matchMapFile = if ($matchMap) { Find-MapFile $matchMap } else { $null }
$extraMapFile = if ($Map) { Find-MapFile $Map } else { $null }
$copyMapFiles = @(@($matchMapFile) + @($extraMapFile) | Where-Object { $_ } |
    Sort-Object FullName -Unique)
$mapFile = if ($matchMapFile) { $matchMapFile } else { $extraMapFile }

# --- 运行目录 ---------------------------------------------------------------
$runPath = [System.IO.Path]::GetFullPath($Run)
$repoPrefix = $repo.TrimEnd('\') + '\'
if ($runPath.StartsWith($repoPrefix, [System.StringComparison]::OrdinalIgnoreCase)) {
    throw "Run must be outside the repository so it cannot share runtime files: $runPath"
}
if (Test-Path -LiteralPath $runPath) {
    throw "Run directory already exists; choose a new run id instead of reusing it: $runPath"
}

$distDir = Join-Path $repo 'desktop\build\headless'
# 运行包不会跟着源码更新：源码更新过就重建（否则悄悄用旧代码跑，见 task-470）。
& (Join-Path $PSScriptRoot 'sync-runtime-dist.ps1') -Repo $repo
if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
    throw 'python is required by the CUA endpoint and was not found on PATH.'
}

$runName = [System.IO.Path]::GetFileName($runPath)
New-Item -ItemType Directory -Path $runPath | Out-Null
@('tmp', 'replays', 'commands', 'events-live', 'logs', 'docs', 'tool', 'img') |
    ForEach-Object { New-Item -ItemType Directory -Path (Join-Path $runPath $_) | Out-Null }

# --- 参与者材料（CUA 方式） -------------------------------------------------
# 文档与工具随 <run> 一起走：Agent 的边界只有这一个目录，端点和客户端都由它自己启动。
$docsSource = @(Get-ChildItem -LiteralPath $cuaDir -Filter '*.md' -File)
if (-not $docsSource.Count) { throw "找不到 CUA 文档：$cuaDir\*.md" }
$docsDir = Join-Path $runPath 'docs'
foreach ($doc in $docsSource) { Copy-Item -LiteralPath $doc.FullName -Destination $docsDir }
# 打法文档（开局/经济/侦察/兵种克制…）一起给：没有它 Agent 只知道按键，不知道该怎么打。
$strategySource = Join-Path $repo 'agent-operation\strategy'
if (Test-Path -LiteralPath $strategySource) {
    Copy-Item -LiteralPath $strategySource -Destination (Join-Path $docsDir 'strategy') -Recurse
} else {
    Write-Warning "没有找到打法文档目录：$strategySource"
}
$toolDir = Join-Path $runPath 'tool'
foreach ($name in @('cua_server.py', 'cua-cli.ps1', 'cua_link.py', 'start-match.ps1', 'cua-shell.ps1')) {
    $source = Join-Path $cuaDir "tools\$name"
    if (-not (Test-Path -LiteralPath $source)) { throw "缺少 CUA 工具：$source" }
    Copy-Item -LiteralPath $source -Destination $toolDir
}
$startScript = Join-Path $toolDir 'start-match.ps1'
if ($Dataset) {
    $startScript = Join-Path $runPath 'start-dataset-match.ps1'
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'start-cua-dataset-match.ps1') -Destination $startScript
}

# 只搬这几张图（含 `_map.png` 预览）：整包 25 MB 会让每局材料多背一份用不到的地图。
if ($copyMapFiles.Count) {
    $runMaps = Join-Path $runPath 'mods\maps'
    New-Item -ItemType Directory -Path $runMaps -Force | Out-Null
    foreach ($file in $copyMapFiles) {
        Copy-Item -LiteralPath $file.FullName -Destination $runMaps
        $preview = Join-Path $file.DirectoryName ($file.BaseName + '_map.png')
        if (Test-Path -LiteralPath $preview) { Copy-Item -LiteralPath $preview -Destination $runMaps }
        Write-Host "地图已复制：$($file.BaseName).tmx -> $runMaps"
    }
}

# 可见客户端用自己那份设置根，并且显式落成窗口模式（默认值随平台走，会变成全屏）。
@'
[preferences]
slick2dFullScreen = "false"
'@ | Set-Content -LiteralPath (Join-Path $runPath 'preferences.toml') -Encoding utf8

# 窗口几何交给游戏自己钉：客户区尺寸（和可选的位置）写进 --cua 的配置。
# 不给 -ClientPos 就只写尺寸——游戏把客户区摆到工作区正中央。
$clientWidth, $clientHeight = $ClientSize.Split('x')
$windowConfig = @{
    window = @{ width = [int]$clientWidth; height = [int]$clientHeight }
    # 端点按标题找窗口；写在这里，Agent 起 cua_server.py 时不用再记一遍。
    title = "RWX-$runName"
}
if ($Dataset) { $windowConfig.datasetRoot = Join-Path (Split-Path -Parent $repo) 'RWX-Dataset' }
if ($ClientPos) {
    $posX, $posY = $ClientPos.Split(',')
    $windowConfig.window.x = [int]$posX
    $windowConfig.window.y = [int]$posY
}
$windowPath = Join-Path $runPath 'cua-window.json'
$windowConfig | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath $windowPath -Encoding utf8
$portFile = Join-Path $runPath 'port'
$java = Get-Command java -ErrorAction Stop
# JVM options must all sit before the main class: anything after it is parsed by `AppOptions`, which
# rejects unknown arguments (`Unsupported app argument: -Drwx.windowTitle=…`).
$jvmOptions = @(
    '-Xms256m', '-Xmx1536m', '-Dfile.encoding=UTF-8',
    # 关掉 Java 自带缩放：--cua 里的客户区像素必须是真实像素，截图坐标才对得上。
    '-Dsun.java2d.uiScale=1',
    '-Dorg.lwjgl.opengl.contextAPI=native', '-Dorg.lwjgl.system.stackSize=512',
    '--enable-native-access=ALL-UNNAMED', '--sun-misc-unsafe-memory-access=allow',
    "-Dlaunch.dir=$runPath", "-Drwx.repoDir=$repo", "-Drwx.log.dir=$(Join-Path $runPath 'logs')",
    "-Drwx.evaluate.dir=$(Join-Path $runPath 'events-live')",
    "-Drwx.cli.recordingDir=$(Join-Path $runPath 'commands')", '-Drwx.cli.terminal=false',
    "-Drwx.assetsDir=$(Join-Path $repo 'assets')",
    # 键鼠端点按窗口标题找窗口；标题里带 run 名，两个窗口并排时也不会认错。
    "-Drwx.windowTitle=RWX-$runName"
)
if ($DatasetCollection) { $jvmOptions += '-Drwx.cua.collectOnStart=true' }
$javaArguments = @($jvmOptions) + @(
    '-cp', (Join-Path $distDir 'lib\*'),
    'io.github.rwx.DesktopMain', '--no-steam', "--evaluate=$Tier", "--data-dir=$runPath",
    "--cli-port-file=$portFile", "--cua=$windowPath"
)
if ($CommandCenterWinCondition) { $javaArguments += '--win-condition=commandCenter' }

$stdout = Join-Path $runPath 'logs\game.stdout.log'
$stderr = Join-Path $runPath 'logs\game.stderr.log'
$quotedJavaArguments = $javaArguments | ForEach-Object { if ($_ -match '\s') { '"' + $_ + '"' } else { $_ } }
$process = Start-Process -FilePath $java.Source -ArgumentList $quotedJavaArguments -WorkingDirectory $runPath `
    -RedirectStandardOutput $stdout -RedirectStandardError $stderr -PassThru

$ready = $false
$deadline = [DateTime]::UtcNow.AddSeconds(60)
while ([DateTime]::UtcNow -lt $deadline -and -not $process.HasExited) {
    if (Test-Path -LiteralPath $portFile) {
        & python $cliPath --port-file $portFile rwx-ping | Out-Null
        if ($LASTEXITCODE -eq 0) { $ready = $true; break }
    }
    Start-Sleep -Milliseconds 250
}
if (-not $ready) {
    throw "RWX did not become ready within 60 seconds. Inspect $stdout and $stderr; process id=$($process.Id)."
}

# 窗口钉住由游戏自己做（CuaWindow.kt）：等它打出 settled 那一行，尺寸不对就别把 Agent 放进来。
$pinned = $false
$deadline = [DateTime]::UtcNow.AddSeconds(20)
while ([DateTime]::UtcNow -lt $deadline) {
    $line = Select-String -LiteralPath $stdout -Pattern 'RWX_CUA_WINDOW' -ErrorAction SilentlyContinue |
        Select-Object -Last 1
    if ($line) {
        if ($line.Line -match 'pinned') { $pinned = $true; break }
        throw "窗口没有按 ${ClientSize} 钉住：$($line.Line)"
    }
    Start-Sleep -Milliseconds 250
}
if (-not $pinned) { Write-Warning "20 秒内没有看到 RWX_CUA_WINDOW；窗口可能还在收敛，看图确认尺寸。" }
if ($Dataset) { & (Join-Path $PSScriptRoot 'lock-cua-dataset-window.ps1') -Run $runPath }

# --- 开局（只有给了 -Match 才做） -------------------------------------------
function Send-Rwx([string[]]$Arguments, [switch]$Retry) {
    $attempts = if ($Retry) { 10 } else { 1 }
    for ($attempt = 1; $attempt -le $attempts; $attempt++) {
        & python $cliPath --port-file $portFile --timeout 180 @Arguments | Out-Host
        if ($LASTEXITCODE -eq 0) { return }
        if ($attempt -lt $attempts) {
            Write-Host "  （界面还没就绪，2 秒后重试 $attempt/$attempts）"
            Start-Sleep -Seconds 2
        }
    }
    throw "rwx-cli 执行失败：$($Arguments -join ' ')"
}
function Send-RwxSoft([string[]]$Arguments) {
    & python $cliPath --port-file $portFile --timeout 60 @Arguments 2>&1 | Out-Null
}
# 战役室列表：`名称 | 阵营 X | 出生点 N | 颜色 …`，第三列不是出生点编号的是旁观者。
# 只按位置和行尾字符解析，不认中文标签——控制台编码不同也不会读错。
function Read-Seats {
    $text = & python $cliPath --port-file $portFile --timeout 60 rwx-battleroom-show --player
    $found = @{}
    foreach ($line in $text) {
        $parts = $line -split '\|'
        if ($parts.Count -lt 3) { continue }
        $spawn = 0
        if ($parts[2] -match '(\d+)\s*$' -and [int]::TryParse($Matches[1], [ref]$spawn)) {
            $team = if ($parts[1] -match '([A-Za-z])\s*$') { $Matches[1].ToUpperInvariant() } else { '?' }
            $found[$spawn] = @{ Name = $parts[0].Trim(); Team = $team }
        }
    }
    return $found
}

if ($config -or $DatasetCollection) {
    Send-Rwx -Arguments @('rwx-skirmish') -Retry
}
if ($config) {
    # `--name` 只认显示名或带 `.tmx` 的文件名，裸的 base name 会报 "Map is not enabled"。
    Send-Rwx -Arguments @('rwx-battleroom-select-map', '--name', $mapFile.Name)
    Send-Rwx -Arguments @('rwx-battleroom-settings', '--fog', $fog, '--income', [string]$income)

    # 席位：先把非本地玩家清空，把本地玩家搬到它的席位，再按出生点升序补 AI。
    for ($spawn = 2; $spawn -le 10; $spawn++) {
        Send-RwxSoft -Arguments @('rwx-battleroom-set-player', '--player', "$spawn", '--kick')
    }
    if ($playerSpawn -ne 1) {
        Send-Rwx -Arguments @('rwx-battleroom-set-player', '--player', '1', '--move', "$playerSpawn")
    }
    $aiSeats = @($seats.Keys | Where-Object { $seats[$_].Role -notmatch '^player$' } | Sort-Object)
    foreach ($spawn in $aiSeats) {
        $before = Read-Seats
        Send-Rwx -Arguments @('rwx-battleroom-add-ai', '--difficulty', $seats[$spawn].Role)
        $after = Read-Seats
        $added = @($after.Keys | Where-Object { -not $before.ContainsKey($_) }) | Select-Object -First 1
        if ($null -eq $added) { throw "加完 AI 没找到新席位（出生点 $spawn）" }
        if ($added -ne $spawn) {
            Send-Rwx -Arguments @('rwx-battleroom-set-player', '--player', "$added", '--move', "$spawn")
        }
    }

    # 阵营：必须在所有搬家动作之后设（`--move` 会和占位玩家换阵营），逐个席位显式给。
    foreach ($spawn in ($seats.Keys | Sort-Object)) {
        Send-Rwx -Arguments @('rwx-battleroom-set-player', '--player', "$spawn", '--switch', "$($seats[$spawn].Team)")
    }

    # 核对：配置里的席位必须坐满且阵营对得上，没写的位置必须空——不然这局的条件就不是配置说的那个。
    $final = Read-Seats
    foreach ($spawn in $seats.Keys) {
        if (-not $final.ContainsKey($spawn)) { throw "出生点 $spawn 应该坐着 $($seats[$spawn].Role)，实际是空的" }
        $expected = TeamLabel $seats[$spawn].Team
        if ($final[$spawn].Team -ne $expected) {
            throw "出生点 $spawn 的阵营应该是 $expected，实际是 $($final[$spawn].Team)"
        }
    }
    foreach ($spawn in $final.Keys) {
        if ($seats.ContainsKey($spawn)) { continue }
        if ($final[$spawn].Name -eq 'Player') { throw "本地玩家被挤到了未配置的出生点 $spawn" }
        Send-Rwx -Arguments @('rwx-battleroom-set-player', '--player', "$spawn", '--kick')
    }
    $check = Read-Seats
    $playerTeam = $check[$playerSpawn].Team
    $enemyTeams = @($check.Keys | Where-Object { $_ -ne $playerSpawn -and $check[$_].Team -ne $playerTeam })
    if (-not $enemyTeams.Count) { throw "本地玩家所在阵营 $playerTeam 没有敌人，这局打不起来" }
    Write-Host "席位：$((($check.Keys | Sort-Object | ForEach-Object { "$_=$($check[$_].Name)@$($check[$_].Team)" }) -join '，'))"

    if (-not $DatasetCollection) {
        Write-Host ''
        Write-Host "房间已按配置就绪（还没开局）。开局：& '$startScript'" -ForegroundColor Cyan
        if (-not $Dataset) { Write-Host '  （该脚本只发 rwx-battleroom-start --cua --record，没有别的命令入口）' }
        Write-Host ''
    }
}
elseif (-not $DatasetCollection) {
    # 没有 -Match：只把客户端开好，对局由管理员自己配。这里把下一步要敲的命令原样列出来，
    # 地图已经复制进 run 的话直接就是「选图 → 开 AI → 落阵营 → 开始（CUA + 录制）」。
    $cli = "python agent-operation\tools\rwx-cli.py --port-file `"$portFile`""
    $lines = @("$cli rwx-skirmish")
    if ($mapFile) {
        $lines += "$cli rwx-battleroom-select-map --name `"$($mapFile.Name)`""
    } else {
        $lines += "# 还没搬地图：先用 -Map '<地图名>' 重开，或 $cli rwx-battleroom-show --enabledmap 看现成的"
    }
    $lines += @(
        "$cli rwx-battleroom-settings --fog los --income 2",
        "$cli rwx-battleroom-add-ai --difficulty hard",
        "$cli rwx-battleroom-set-player --player 1 --switch 1",
        "$cli rwx-battleroom-set-player --player 2 --switch 2",
        "# 阵营必须两边不同，否则开局就没有敌人；人数/席位按需加 set-player --move / --kick",
        "& '$startScript'",
        "$cli rwx-game-state --summary"
    )
    Write-Host ''
    Write-Host '没有 -Match：对局要你自己开。在仓库根目录依次执行：' -ForegroundColor Cyan
    $lines | ForEach-Object { Write-Host "  $_" }
    Write-Host ''
}

if ($DatasetCollection) {
    if (-not (Test-Path -LiteralPath (Join-Path $runPath 'cua-collection-ready.json'))) {
        throw "RWX did not arm dataset collection. Inspect $stdout and $stderr."
    }
    Write-Host '在战役室配置对局，然后点「开始游戏」。' -ForegroundColor Cyan
}

# -Terminal：给管理员开一个交互式键鼠终端（一行一条单发，`!start` 开局，`!exit` 关窗）。
# 放在房间配置之后：窗口里第一眼看到的就是已经摆好的战役室。
if ($Terminal) {
    $shellScript = Join-Path $runPath 'tool\cua-shell.ps1'
    $shellExe = (Get-Command pwsh -ErrorAction SilentlyContinue)?.Source
    if (-not $shellExe) { $shellExe = (Get-Command powershell -ErrorAction Stop).Source }
    Start-Process -FilePath $shellExe -WorkingDirectory $runPath `
        -ArgumentList @('-NoLogo', '-NoExit', '-ExecutionPolicy', 'Bypass', '-File', "`"$shellScript`"") | Out-Null
    Write-Host "键鼠终端已打开：直接敲动作（如 CLICK 640,480），!start 开局，!exit 关窗。" -ForegroundColor Cyan
}

[PSCustomObject]@{
    Run = $runPath
    ProcessId = $process.Id
    ClientSize = $ClientSize
    WindowPinned = $pinned
    WindowPos = if ($ClientPos) { $ClientPos } else { 'center' }
    WinCondition = if ($CommandCenterWinCondition) { 'commandCenter' } else { 'map' }
    Map = if ($mapFile) { $mapFile.BaseName } else { $null }
    Fog = if ($config) { $fog } else { $null }
    Income = if ($config) { $income } else { $null }
    Seats = if ($config) { ($seats.Keys | Sort-Object | ForEach-Object { "$_=$($seats[$_].Role)@$(TeamLabel $seats[$_].Team)" }) -join '，' } else { $null }
    MatchConfigured = [bool]$config
    StartScript = $startScript
    TerminalScript = Join-Path $runPath 'tool\cua-shell.ps1'
    TerminalOpened = [bool]$Terminal
    ReplayDirectory = Join-Path $runPath 'replays'
    AgentPrompt = "在 $runPath 里先跑 python tool\cua_server.py（常驻），再用 .\tool\cua-cli.ps1 info 开始操作；动作与坐标见 docs\prompt_CUA.md，单位数值见 docs\百科.md，打法见 docs\strategy\。"
}
