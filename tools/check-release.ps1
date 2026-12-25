[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$self = $MyInvocation.MyCommand.Path
$textExtensions = @('.md', '.json', '.html', '.js', '.mjs', '.css', '.py', '.txt', '.ps1', '.yml', '.yaml')
$skipDirs = @('.git', 'node_modules', '__pycache__', '.venv', 'output', 'generated')

$files = Get-ChildItem -LiteralPath $root -Recurse -File | Where-Object {
  $relative = $_.FullName.Substring($root.Length + 1)
  $parts = $relative -split '[\\/]'
  if ($parts | Where-Object { $skipDirs -contains $_ }) { return $false }
  return ($textExtensions -contains $_.Extension.ToLowerInvariant())
}

$patterns = New-Object System.Collections.ArrayList
function Add-Pattern([string]$label, [string]$pattern) {
  [void]$patterns.Add([pscustomobject]@{
    Label = $label
    Regex = New-Object System.Text.RegularExpressions.Regex($pattern, [System.Text.RegularExpressions.RegexOptions]::IgnoreCase)
  })
}

Add-Pattern 'Windows 绝对路径' '(?<![A-Za-z0-9])[A-Za-z]:[\\/][A-Za-z0-9_.$~-]'
Add-Pattern 'UNC 路径' '\\\\[A-Za-z0-9_.-]+\\[A-Za-z0-9_.$-]+'
Add-Pattern '邮箱地址' '[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}'
Add-Pattern '疑似手机号' '(?<!\d)1[3-9]\d{9}(?!\d)'
Add-Pattern 'OpenAI 风格密钥' 'sk-[A-Za-z0-9_-]{20,}'
Add-Pattern 'Google API 密钥' 'AIza[0-9A-Za-z_-]{30,}'
Add-Pattern 'GitHub Token' '(?:ghp_|gho_|ghs_|ghu_|github_pat_)[A-Za-z0-9_]{20,}'
Add-Pattern 'Slack Token' 'xox[baprs]-[A-Za-z0-9-]{10,}'
Add-Pattern '私钥块' '-----BEGIN [A-Z ]*PRIVATE KEY-----'
Add-Pattern 'Cookie 头' '(?:^|[\r\n])\s*(?:Cookie|Set-Cookie)\s*:\s*[^\r\n]+'

$commonUsers = @('user', 'admin', 'administrator', 'runner', 'test', 'guest', 'windows', 'root', 'home')
$userName = $env:USERNAME
if ($userName -and $userName.Length -ge 3 -and ($commonUsers -notcontains $userName.ToLowerInvariant())) {
  Add-Pattern ("当前系统用户名 ({0})" -f $userName) ([regex]::Escape($userName))
}
$userProfile = $env:USERPROFILE
if ($userProfile) {
  Add-Pattern '当前用户主目录' ([regex]::Escape($userProfile))
}

$findings = 0
$scanned = 0
foreach ($file in $files) {
  if ($self -and ($file.FullName -ieq $self)) { continue }
  $scanned += 1
  $relative = $file.FullName.Substring($root.Length + 1)
  $lines = [System.IO.File]::ReadAllLines($file.FullName, [System.Text.Encoding]::UTF8)
  for ($i = 0; $i -lt $lines.Length; $i++) {
    $line = $lines[$i]
    if ([string]::IsNullOrWhiteSpace($line)) { continue }
    foreach ($p in $patterns) {
      if ($p.Regex.IsMatch($line)) {
        $findings += 1
        $excerpt = $line.Trim()
        if ($excerpt.Length -gt 140) { $excerpt = $excerpt.Substring(0, 140) + '...' }
        Write-Host ("[{0}] {1}:{2}  {3}" -f $p.Label, $relative, ($i + 1), $excerpt)
        break
      }
    }
  }
}

$manifestPath = Join-Path $root 'orca-plugin.json'
try {
  $manifest = [System.IO.File]::ReadAllText($manifestPath, [System.Text.Encoding]::UTF8) | ConvertFrom-Json
  if ([string]::IsNullOrWhiteSpace([string]$manifest.name)) {
    Write-Host '[清单] orca-plugin.json 的 name 为空'
    $findings += 1
  }
} catch {
  Write-Host ("[清单] orca-plugin.json 无法解析：{0}" -f $_.Exception.Message)
  $findings += 1
}

$forbidden = @('.env', '.env.local', '.env.production', 'panel-prefs.json', 'panel-history.json', 'panel-language.json')
foreach ($name in $forbidden) {
  $path = Join-Path $root $name
  if (Test-Path -LiteralPath $path) {
    Write-Host ("[禁止文件] 发现不应提交的本地文件：{0}" -f $name)
    $findings += 1
  }
}
if (Test-Path -LiteralPath (Join-Path $root '.orca')) {
  Write-Host '[禁止目录] 发现 .orca 生成目录，请先移除'
  $findings += 1
}

Write-Host ("扫描完成：{0} 个文本文件，{1} 处需要人工确认的问题。" -f $scanned, $findings)
if ($findings -gt 0) {
  Write-Host '请清理以上问题后再发布。'
  exit 1
}
Write-Host '未发现敏感信息、绝对路径、个人标识或禁止文件。'
exit 0
