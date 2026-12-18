#Requires -Version 7
<#
.SYNOPSIS
Start the match that was configured for this run: `rwx-battleroom-start --cua --record`.

.DESCRIPTION
The launcher only *configures* a run (`-Match`): map, seats, teams, fog, income. Starting is a separate,
deliberate step, and this is that step — it takes **no arguments on purpose**, so nothing except
"start this match in CUA mode with recording" can be sent from here. It talks to the run's own CLI
endpoint (`<run>\port`), not to the keyboard/mouse endpoint, and prints the engine's reply.

The game must already be running (the launcher started it) in the configured room.
#>
$ErrorActionPreference = 'Stop'

# 没有任何参数入口：多给一个参数就直接拒绝，避免被当成通用 CLI 通道。
if ($args.Count) {
    throw 'start-match.ps1 不接受参数：它只会发送 rwx-battleroom-start --cua --record。'
}

# 位置即契约：本脚本只认自己所在 run 的 <run>\port，没有任何 --port/--command 之类的入口。
$runDirectory = Split-Path -Parent $PSScriptRoot
$portFile = Join-Path $runDirectory 'port'
if (-not (Test-Path -LiteralPath $portFile)) {
    throw "找不到 $portFile —— 这一局的游戏没在跑？先用 start-cua-evaluation-run.ps1 开一局。"
}
$port = 0
if (-not [int]::TryParse((Get-Content -LiteralPath $portFile -Raw).Trim(), [ref]$port) -or $port -le 0) {
    throw "端口文件无效：$portFile"
}

# CLI 传输格式：命令 \t 逗号分隔的 base64 参数，发完半关闭，然后读回整段回执。
$arguments = @('--cua', '--record')
$encoded = ($arguments | ForEach-Object { [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($_)) }) -join ','
$payload = [Text.Encoding]::UTF8.GetBytes("rwx-battleroom-start`t$encoded`n")

$client = [System.Net.Sockets.TcpClient]::new()
try {
    $client.Connect('127.0.0.1', $port)
    $client.NoDelay = $true
    $client.ReceiveTimeout = 180000
    $stream = $client.GetStream()
    $stream.Write($payload, 0, $payload.Length)
    $stream.Flush()
    $client.Client.Shutdown([System.Net.Sockets.SocketShutdown]::Send)
    $reader = [System.IO.StreamReader]::new($stream, [Text.UTF8Encoding]::new($false))
    $reply = $reader.ReadToEnd().TrimEnd("`r", "`n")
}
finally {
    $client.Dispose()
}

if (-not $reply) { throw '游戏没有回执（连上了但没说话）。' }
$reply
if ($reply.StartsWith('error:')) { exit 1 }
exit 0
