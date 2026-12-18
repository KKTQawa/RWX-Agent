#Requires -Version 7
<#
.SYNOPSIS
交互式键鼠终端：一行输入 = 一条 CUA 动作（单条发送，不建持久连接）。

.DESCRIPTION
管理员用 `start-cua-evaluation-run.ps1 -Terminal` 打开这个窗口，然后直接敲动作：

    MOVE_TO 640,480
    CLICK
    CLICK 900,500 button=right
    MOVE_TO 640,480 && CLICK && CLICK 900,500 button=right
    shot
    info
    sync
    quit              # 这个会关掉键鼠服务（不是关终端）
    !start            # 开局：只调用 tool\start-match.ps1（rwx-battleroom-start --cua --record）
    !help             # 再看一遍这份提示
    exit / !exit      # 结束这个交互终端（窗口本身留着，直接关窗即可）

每敲一行都会跑一次 `tool\cua-cli.ps1 <那一行>`：新建一次连接、发一行、收回执、打印，所以不需要
维护常驻连接。回执里的 `img`/`path` 就是这一动作之后自动截的图。

如果打开窗口时还没有键鼠服务（`cua-port` 不存在或不回应），这里会在后台替你起
`python tool\cua_server.py`，把日志写到 `logs\cua.log`。
#>
$ErrorActionPreference = 'Stop'

$runDirectory = Split-Path -Parent $PSScriptRoot
$client = Join-Path $PSScriptRoot 'cua-cli.ps1'
$startMatch = Join-Path $PSScriptRoot 'start-match.ps1'
Set-Location -LiteralPath $runDirectory

function Get-Port {
    $file = Join-Path $runDirectory 'cua-port'
    if (-not (Test-Path -LiteralPath $file)) { return $null }
    $port = 0
    if ([int]::TryParse((Get-Content -LiteralPath $file -Raw).Trim(), [ref]$port) -and $port -gt 0) { return $port }
    return $null
}

function Test-Endpoint {
    if (-not (Get-Port)) { return $false }
    $reply = & pwsh -NoProfile -File $client info 2>&1 | Out-String
    return $reply -match '"ok"\s*:\s*true'
}

function Show-Help {
    Write-Host ''
    Write-Host '  CUA 键鼠终端（单条发送，不需要常驻连接）' -ForegroundColor Cyan
    Write-Host '  动作：MOVE_TO x,y | MOVE_BY dx,dy | CLICK [x,y] [button=right] [n=2] | DRAG_TO x1,y1 x2,y2'
    Write-Host '        SCROLL 3 | PRESS space | HOTKEY ctrl+1 | 一串动作用 && 串联'
    Write-Host '  控制：info（尺寸/区域/状态） shot（主动截图） sync（把现在记成 0 秒） quit（关服务）'
    Write-Host '  本地：!start（开局） !help（本提示） exit（结束终端；quit 是关键鼠服务）'
    Write-Host ''
}

# 没有端点就先起服务：管理员打开窗口就该能直接打动作。
if (-not (Test-Endpoint)) {
    Write-Host '起键鼠服务 …' -ForegroundColor DarkGray
    Start-Process python -ArgumentList 'tool\cua_server.py' `
        -RedirectStandardOutput 'logs\cua.log' -RedirectStandardError 'logs\cua.err.log' `
        -WorkingDirectory $runDirectory | Out-Null
    for ($attempt = 0; $attempt -lt 40; $attempt++) {
        Start-Sleep -Milliseconds 500
        if (Test-Endpoint) { break }
    }
    if (-not (Test-Endpoint)) {
        Write-Host '服务没起来：看 logs\cua.log / logs\cua.err.log（游戏在跑吗？）' -ForegroundColor Yellow
    }
}

Write-Host "CUA 键鼠终端：$runDirectory" -ForegroundColor Cyan
Show-Help

while ($true) {
    Write-Host 'cua> ' -NoNewline -ForegroundColor Green
    $line = [Console]::In.ReadLine()
    if ($null -eq $line) { break }              # 终端被关掉/输入结束
    $line = $line.Trim()
    if (-not $line) { continue }

    if ($line -match '^(exit|:q|!exit|!q)$') {
        Write-Host '结束键鼠终端（窗口留着，关掉即可）。' -ForegroundColor DarkGray
        return
    }
    if ($line -match '^!(help|h|\?)$') { Show-Help; continue }
    if ($line -match '^!start$') {
        try { & $startMatch } catch { Write-Host "开局失败：$($_.Exception.Message)" -ForegroundColor Yellow }
        continue
    }
    if ($line.StartsWith('!')) {
        Write-Host '只认 !start / !help / !exit；键鼠动作不用加前缀。' -ForegroundColor Yellow
        continue
    }

    # 一行 = 一次单发：新建连接、发一行、读一行回执。
    & pwsh -NoProfile -File $client $line
}
