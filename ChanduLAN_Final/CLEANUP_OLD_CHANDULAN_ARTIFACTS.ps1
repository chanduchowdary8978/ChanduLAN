$ErrorActionPreference = "Stop"
$KeepProject = "D:\UseFulSoftwares\ChanduLANFinal"
$Roots = @("D:\", (Join-Path $env:USERPROFILE "Downloads"))
$Candidates = New-Object System.Collections.Generic.List[System.IO.FileSystemInfo]

foreach ($Root in $Roots) {
    if (-not (Test-Path -LiteralPath $Root)) { continue }
    Get-ChildItem -LiteralPath $Root -Force -Recurse -ErrorAction SilentlyContinue |
        Where-Object {
            $full = $_.FullName
            $insideKeep = ($full -eq $KeepProject) -or $full.StartsWith(($KeepProject.TrimEnd("\") + "\"), [System.StringComparison]::OrdinalIgnoreCase)
            if ($insideKeep) { return $false }

            if ($_.PSIsContainer) {
                return ($_.Name -match '^(ChanduLAN.*|Backup.*ChanduLAN|Backup_Before_Drive_Name_Fix.*)$')
            }
            return (
                $_.Extension -in @(".zip", ".apk") -and
                ($_.Name -match 'ChanduLAN|Backup_Before_Drive_Name_Fix')
            )
        } | ForEach-Object { $Candidates.Add($_) }
}

$Unique = $Candidates | Sort-Object FullName -Unique
if (-not $Unique -or $Unique.Count -eq 0) {
    Write-Host "No matching ChanduLAN ZIP/APK/backup artifacts found. Nothing deleted."
    exit 0
}

Write-Host "`nThe following items will be deleted:" -ForegroundColor Yellow
$Unique | ForEach-Object { Write-Host $_.FullName }
Write-Host "`nThe canonical source folder is protected: $KeepProject" -ForegroundColor Green
$confirm = Read-Host "Type DELETE to remove only the listed ZIP/APK/backup artifacts"
if ($confirm -cne "DELETE") {
    Write-Host "Cancelled. No files were deleted."
    exit 0
}

foreach ($item in ($Unique | Sort-Object { $_.FullName.Length } -Descending)) {
    if (Test-Path -LiteralPath $item.FullName) {
        Remove-Item -LiteralPath $item.FullName -Recurse -Force
        Write-Host "Deleted: $($item.FullName)"
    }
}
Write-Host "Cleanup completed. Existing installed app and %APPDATA%\ChanduLAN configuration were not targeted."
