# 启动器共用：运行包（desktop\build\headless）是不是比源码旧。
#
# 三个评测启动器都是用 java -cp desktop\build\headless\lib\* 起客户端的，这个目录是
# `.\gradlew.bat :desktop:headlessDist` 的产物、**不会跟着源码自动更新**。改完引擎却忘了重建，
# 跑出来的就是旧代码（task-470 就踩过：胜利条件改完仍然开局 Victory，因为用的是 22:49 的旧包）。
# 这里按 jar 与 src 的 mtime 判断，陈旧就顺手重建，省得靠人记。
param(
    [Parameter(Mandatory = $true)][string]$Repo,
    [switch]$SkipBuild
)

$distDir = Join-Path $Repo 'desktop\build\headless'
$libDir = Join-Path $distDir 'lib'
if (-not (Test-Path -LiteralPath $libDir)) {
    throw "Missing runtime distribution: $libDir. Build it first with .\gradlew.bat :desktop:headlessDist"
}

$stamp = Get-ChildItem -LiteralPath $libDir -Filter 'desktop-*.jar' |
    Sort-Object LastWriteTime -Descending | Select-Object -First 1
if ($null -eq $stamp) {
    throw "运行包里没有 desktop-*.jar：$libDir（先 .\gradlew.bat :desktop:headlessDist）"
}

$srcDirs = @('core\src', 'desktop\src', 'ui\src', 'slick2d-lwjgl3\src') |
    ForEach-Object { Join-Path $Repo $_ } | Where-Object { Test-Path -LiteralPath $_ }
$newestSource = $null
if ($srcDirs.Count -gt 0) {
    $newestSource = Get-ChildItem -LiteralPath $srcDirs -Recurse -File -Include *.java, *.kt -ErrorAction SilentlyContinue |
        Sort-Object LastWriteTime -Descending | Select-Object -First 1
}

$stale = ($null -ne $newestSource) -and ($newestSource.LastWriteTime -gt $stamp.LastWriteTime)
Write-Host ("运行包：$($stamp.FullName)（{0:MM-dd HH:mm}）" -f $stamp.LastWriteTime)
if (-not $stale) { return }

if ($SkipBuild) {
    Write-Warning ("源码比运行包新（{0} {1:MM-dd HH:mm}），当前 -SkipBuild，将用旧代码跑" -f $newestSource.Name, $newestSource.LastWriteTime)
    return
}
$gradlew = Join-Path $Repo 'gradlew.bat'
if (-not (Test-Path -LiteralPath $gradlew)) {
    Write-Warning "源码比运行包新，但找不到 $gradlew，无法重建；本次用旧代码跑"
    return
}
Write-Host ("源码比运行包新（{0} {1:MM-dd HH:mm}），重建 :desktop:headlessDist ..." -f $newestSource.Name, $newestSource.LastWriteTime) -ForegroundColor Yellow
& $gradlew :desktop:headlessDist --console=plain -q
if ($LASTEXITCODE -ne 0) {
    throw "重建运行包失败（exit $LASTEXITCODE）：在仓库根跑 .\gradlew.bat :desktop:headlessDist 看完整错误"
}
