#Requires -Version 7
<#
.SYNOPSIS
CUA 键鼠客户端：把一行命令送进 cua_server.py，取回回执和截图路径。

.DESCRIPTION
每次调用新起一个 PowerShell 进程（没有 python 那种启动开销），连上同一台机器上的键鼠端点，
发一行、收一行 JSON。端口来自 -PortFile / RWX_CUA_PORT_FILE / 当前目录的 cua-port。

    .\tool\cua-cli.ps1 info                          # 窗口尺寸、区域分布、状态
    .\tool\cua-cli.ps1 "CLICK 640,360"               # 执行一条命令，打印回执
    .\tool\cua-cli.ps1 "MOVE_TO 500,300 && CLICK"    # && 串联一串动作
    .\tool\cua-cli.ps1 shot                          # 主动截一张图
    .\tool\cua-cli.ps1 sync                          # 把“现在”记成 0 秒
    .\tool\cua-cli.ps1 quit                          # 结束工具服务

要连续打很多步时不要每条都新起进程：自己拿一条 TcpClient 反复写一行读一行即可，
协议是回环 TCP、一行一条命令、单行 JSON 回执。

.EXAMPLE
.\agent-operation\..\tool\cua-cli.ps1 "MOVE_TO 960,540 && CLICK n=2 && HOTKEY ctrl+1"
#>
# 参数自己解析：命令要能整行传（`"CLICK 960,540"`），而 PowerShell 的声明式参数会把第一个
# 不带名字的值绑给 $PortFile，做不到“其余全是命令”。
$portFile = $null
$timeout = 300
$rest = [System.Collections.Generic.List[string]]::new()
$index = 0
while ($index -lt $args.Count) {
    $argument = [string]$args[$index]
    switch -Regex ($argument) {
        '^-{1,2}PortFile$' { $portFile = [string]$args[$index + 1]; $index += 2; continue }
        '^-{1,2}Timeout$' { $timeout = [int]$args[$index + 1]; $index += 2; continue }
        default { $rest.Add($argument); $index++ }
    }
}

$ErrorActionPreference = 'Stop'

$aliases = @{
    'info' = 'INFO'; 'shot' = 'SHOT'; 'ping' = 'PING'
    'sync' = 'SYNC'; 'quit' = 'QUIT'; 'exit' = 'QUIT'
}

function Read-PortFile {
    param([string]$Path)
    if (-not (Test-Path -LiteralPath $Path)) { return $null }
    $value = 0
    if ([int]::TryParse((Get-Content -LiteralPath $Path -Raw).Trim(), [ref]$value) -and $value -gt 0) { return $value }
    return $null
}

function Resolve-CuaPort {
    param([string]$Path)
    # -PortFile 优先；$env:RWX_CUA_PORT_FILE 既可能是端口文件也可能是端口号；最后看当前目录。
    $configured = if ($Path) { $Path } else { $env:RWX_CUA_PORT_FILE }
    if ($configured) {
        if ($configured -match '^\d+$') { return [int]$configured }
        foreach ($candidate in @($configured, "$configured.port")) {
            $port = Read-PortFile $candidate
            if ($port) { return $port }
        }
    }
    foreach ($candidate in @('cua-port', 'cua-port.port')) {
        $port = Read-PortFile $candidate
        if ($port) { return $port }
    }
    throw "找不到 CUA 端口文件；用 -PortFile 指定运行目录里的 cua-port"
}


$text = ($rest -join ' ').Trim()
if (-not $text) { $text = 'INFO' }
$alias = $aliases[$text.ToLowerInvariant()]
if ($alias) { $text = $alias }

$port = Resolve-CuaPort $portFile
$client = [System.Net.Sockets.TcpClient]::new()
try {
    $client.Connect('127.0.0.1', $port)
    $client.NoDelay = $true
    $client.ReceiveTimeout = $timeout * 1000
    $stream = $client.GetStream()
    $utf8 = [System.Text.UTF8Encoding]::new($false)
    $writer = [System.IO.StreamWriter]::new($stream, $utf8)
    $writer.NewLine = "`n"
    $reader = [System.IO.StreamReader]::new($stream, $utf8)
    $writer.WriteLine($text)
    $writer.Flush()
    $reply = $reader.ReadLine()
    if ($null -eq $reply) { throw '服务端关闭了连接（进程退出？）' }
    $reply
    if ($reply -match '"ok"\s*:\s*false') { exit 1 }
    exit 0
}
catch {
    '{"ok":false,"error":' + (ConvertTo-Json -Compress -InputObject $_.Exception.Message) + '}'
    exit 2
}
finally {
    $client.Dispose()
}
