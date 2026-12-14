param(
    [string]$MsiPath = 'F:\Reverse\reverse\work\teacher_extract\teacher.msi',
    [string]$ExtractDir = 'F:\Reverse\reverse\work\teacher_msi',
    [string]$OutDir = 'F:\Reverse\reverse\work\teacher_installed'
)

$ErrorActionPreference = 'Stop'

if (Test-Path $OutDir) {
    Remove-Item $OutDir -Recurse -Force
}
New-Item -ItemType Directory -Force -Path $OutDir | Out-Null

$installer = New-Object -ComObject WindowsInstaller.Installer
$db = $installer.OpenDatabase($MsiPath, 0)

# Directory 表：Directory, Directory_Parent, DefaultDir
$view = $db.OpenView('SELECT Directory,Directory_Parent,DefaultDir FROM Directory')
$view.Execute()
$dirs = @{}
while ($true) {
    $r = $view.Fetch()
    if (-not $r) { break }
    $dirs[$r.StringData(1)] = @{ Parent = $r.StringData(2); Name = $r.StringData(3) }
}
Write-Host "Directory rows: $($dirs.Count)"

function Get-InstallRelativeDir([string]$DirId) {
    if ($DirId -eq 'INSTALLDIR') { return '' }
    if (-not $dirs.ContainsKey($DirId)) { return $null }

    $chain = @()
    $cur = $DirId
    $seen = @{}
    while ($cur -and $cur -ne 'INSTALLDIR') {
        if ($seen.ContainsKey($cur)) { return $null }
        $seen[$cur] = $true
        $entry = $dirs[$cur]
        $name = $entry.Name
        if ($name -match '\|') { $name = $name.Split('|')[-1] }
        if ($name -and $name -ne '.') { $chain = @($name) + $chain }
        $cur = $entry.Parent
    }
    if ($cur -ne 'INSTALLDIR') { return $null }
    return ($chain -join '\')
}

# Component 表：Component, Directory_
$view = $db.OpenView('SELECT Component,Directory_ FROM Component')
$view.Execute()
$compDir = @{}
while ($true) {
    $r = $view.Fetch()
    if (-not $r) { break }
    $compDir[$r.StringData(1)] = $r.StringData(2)
}
Write-Host "Component rows: $($compDir.Count)"

# File 表：File, Component_, FileName
$view = $db.OpenView('SELECT File,Component_,FileName FROM File')
$view.Execute()
$copied = 0
$skippedOutside = 0
$missing = @()
$renamed = @()
while ($true) {
    $r = $view.Fetch()
    if (-not $r) { break }
    $fileId = $r.StringData(1)
    $compId = $r.StringData(2)
    $targetName = $r.StringData(3)
    if ($targetName -match '\|') { $targetName = $targetName.Split('|')[-1] }

    if (-not $compDir.ContainsKey($compId)) {
        $skippedOutside++
        continue
    }
    $relDir = Get-InstallRelativeDir $compDir[$compId]
    if ($null -eq $relDir) {
        $skippedOutside++
        continue
    }

    $src = Join-Path $ExtractDir $fileId
    if (-not (Test-Path $src -PathType Leaf)) {
        $missing += $fileId
        continue
    }

    $dstDir = if ($relDir) { Join-Path $OutDir $relDir } else { $OutDir }
    New-Item -ItemType Directory -Force -Path $dstDir | Out-Null
    $dst = Join-Path $dstDir $targetName
    Copy-Item $src $dst -Force
    $copied++
    if ($fileId -ne $targetName) { $renamed += "$fileId -> $relDir\$targetName" }
}

Write-Host "COPIED=$copied SKIPPED_OUTSIDE=$skippedOutside MISSING=$($missing.Count) RENAMED=$($renamed.Count)"
if ($missing.Count) { Write-Host 'MISSING FILES:'; $missing | Select-Object -First 30 }
Write-Host 'KEY RENAMES:'
$renamed | Where-Object { $_ -match 'TeacherMain|LibAppPolicy|LibWebPolicy|TeacherResEx|Resource.xml|Skin.xml|TeacInfo|ELCStand|Rockey' } | Select-Object -First 40
Write-Host "OUT=$OutDir"
