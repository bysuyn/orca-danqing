[CmdletBinding()]
param(
  [Parameter(Mandatory = $true)]
  [string]$Name
)

$ErrorActionPreference = 'Stop'
$pending = '【待审核名称】'
$Name = $Name.Trim()

if ([string]::IsNullOrWhiteSpace($Name)) { throw '名称不能为空。' }
if ($Name -eq $pending) { throw '请提供一个审核通过的新名称，而不是旧的占位符。' }
if ($Name -match '[\\/:*?"<>|\r\n\t]') { throw '名称不能包含路径分隔符、控制字符或文件名非法字符。' }
if ($Name.Length -gt 60) { throw '名称过长（最多 60 个字符）。' }

$root = Split-Path -Parent $PSScriptRoot
$targets = @(
  'orca-plugin.json',
  'src\panel.html',
  'src\i18n.js',
  'README.md',
  'LICENSE',
  'CHANGELOG.md'
)
$encoding = New-Object System.Text.UTF8Encoding($false)
$total = 0
$changedFiles = 0

foreach ($relative in $targets) {
  $path = Join-Path $root $relative
  if (-not (Test-Path -LiteralPath $path)) { throw "找不到文件：$relative" }
  $text = [System.IO.File]::ReadAllText($path, $encoding)
  $count = ([regex]::Matches($text, [regex]::Escape($pending))).Count
  if ($count -eq 0) {
    Write-Host ("跳过 {0}（没有占位符）" -f $relative)
    continue
  }
  $updated = $text.Replace($pending, $Name)
  [System.IO.File]::WriteAllText($path, $updated, $encoding)
  $total += $count
  $changedFiles += 1
  Write-Host ("已更新 {0}：{1} 处" -f $relative, $count)
}

Write-Host ("完成：{0} 个文件，共替换 {1} 处。" -f $changedFiles, $total)
if ($total -eq 0) { Write-Warning '没有找到占位符；请确认是否已经替换过。' }
Write-Host '后续请手动：更新 README 状态说明与 docs/NAMING.md 的审核记录，运行 tools/check-release.ps1 与 orca plugin validate，再按 docs/RELEASE_CHECKLIST.md 发布。'
