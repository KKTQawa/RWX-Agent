#Requires -Version 7
[CmdletBinding()]
param([Parameter(Mandatory)][string]$Run)

$ErrorActionPreference = 'Stop'
$runPath = (Resolve-Path -LiteralPath $Run).Path
$config = Get-Content -LiteralPath (Join-Path $runPath 'cua-window.json') -Raw | ConvertFrom-Json
if (-not $config.datasetRoot -or -not $config.title) { throw "该窗口不是 -Dataset 启动的 CUA 窗口：$runPath" }
$port = [int](Get-Content -LiteralPath (Join-Path $runPath 'port') -Raw).Trim()
$instances = @(Get-ChildItem -LiteralPath (Join-Path $runPath 'port.instances') -File -Filter "*-$port.port")
if ($instances.Count -ne 1 -or $instances[0].BaseName -notmatch '^\d+-\d+$') {
    throw "无法确定该对局的游戏进程：$runPath"
}
$game = Get-Process -Id ([int]$instances[0].BaseName.Split('-')[0])
$window = $game.MainWindowHandle
if ($window -eq [IntPtr]::Zero -or $game.MainWindowTitle -cne $config.title) {
    throw "找不到该对局的可见窗口：$($config.title)"
}

if (-not ('RwxDatasetWindowControls' -as [type])) {
    Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;

public static class RwxDatasetWindowControls
{
    private const int WindowStyle = -16;
    private const int MinimizeBox = 0x00020000;
    private const uint MinimizeCommand = 0xF020;
    private const uint CloseCommand = 0xF060;
    private const uint Grayed = 0x0001;
    private const uint DisabledOrGrayed = 0x0003;
    private const uint FrameChanged = 0x0020;
    private const uint KeepGeometryAndOrder = 0x0017; // NOSIZE | NOMOVE | NOZORDER | NOACTIVATE

    [DllImport("user32.dll", EntryPoint = "GetWindowLongW")]
    private static extern int GetWindowLong(IntPtr window, int index);
    [DllImport("user32.dll", EntryPoint = "SetWindowLongW")]
    private static extern int SetWindowLong(IntPtr window, int index, int value);
    [DllImport("user32.dll")]
    private static extern bool SetWindowPos(IntPtr window, IntPtr after, int x, int y, int width, int height, uint flags);
    [DllImport("user32.dll")]
    private static extern IntPtr GetSystemMenu(IntPtr window, bool revert);
    [DllImport("user32.dll")]
    private static extern uint EnableMenuItem(IntPtr menu, uint command, uint flags);
    [DllImport("user32.dll")]
    private static extern uint GetMenuState(IntPtr menu, uint command, uint flags);
    [DllImport("user32.dll")]
    private static extern bool DrawMenuBar(IntPtr window);

    public static void Lock(IntPtr window)
    {
        int style = GetWindowLong(window, WindowStyle);
        if (style == 0) throw new InvalidOperationException("Cannot read the game window style.");
        if ((style & MinimizeBox) != 0)
        {
            SetWindowLong(window, WindowStyle, style & ~MinimizeBox);
            if (GetWindowLong(window, WindowStyle) != (style & ~MinimizeBox) ||
                !SetWindowPos(window, IntPtr.Zero, 0, 0, 0, 0, FrameChanged | KeepGeometryAndOrder))
                throw new InvalidOperationException("Cannot disable the game minimize button.");
        }

        IntPtr menu = GetSystemMenu(window, false);
        if (menu == IntPtr.Zero) throw new InvalidOperationException("Cannot open the game window system menu.");
        EnableMenuItem(menu, MinimizeCommand, Grayed);
        if (EnableMenuItem(menu, CloseCommand, Grayed) == uint.MaxValue || !DrawMenuBar(window))
            throw new InvalidOperationException("Cannot disable the game close button.");
        if ((GetMenuState(menu, CloseCommand, 0) & DisabledOrGrayed) == 0 ||
            (GetMenuState(menu, MinimizeCommand, 0) & DisabledOrGrayed) == 0)
            throw new InvalidOperationException("The game window controls are still enabled.");
    }
}
'@
}

[RwxDatasetWindowControls]::Lock($window)
Write-Host "采集窗口已禁用标题栏最小化和关闭：$($config.title)"
