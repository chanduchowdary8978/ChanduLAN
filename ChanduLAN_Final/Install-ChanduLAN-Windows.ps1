$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$AppRoot = Join-Path $ProjectRoot "windows_app"
$Spec = Join-Path $AppRoot "packaging\ChanduLAN.spec"
$PythonCommand = Get-Command python -ErrorAction Stop
$Python = $PythonCommand.Source
$BuildEnv = Join-Path $env:LOCALAPPDATA "ChanduLAN\build-env"
$BuildPython = Join-Path $BuildEnv "Scripts\python.exe"
$InstallDir = Join-Path $env:LOCALAPPDATA "Programs\ChanduLAN"
$InstalledExe = Join-Path $InstallDir "ChanduLAN.exe"
$StartMenu = Join-Path $env:APPDATA "Microsoft\Windows\Start Menu\Programs"
$ShortcutPath = Join-Path $StartMenu "ChanduLAN.lnk"
$BuildDist = Join-Path $env:LOCALAPPDATA "ChanduLAN\build-dist"
$BuildWork = Join-Path $env:LOCALAPPDATA "ChanduLAN\build-work"

if (!(Test-Path $Spec)) { throw "ChanduLAN Windows source not found: $Spec" }

Write-Host "Preparing isolated build environment..." -ForegroundColor Cyan
if (!(Test-Path $BuildPython)) {
    New-Item -ItemType Directory -Force -Path (Split-Path $BuildEnv) | Out-Null
    & $Python -m venv $BuildEnv
    if ($LASTEXITCODE -ne 0) { throw "Could not create build environment." }
}

Write-Host "Installing build dependencies..." -ForegroundColor Cyan
& $BuildPython -m pip install --upgrade pip
if ($LASTEXITCODE -ne 0) { throw "pip upgrade failed." }
& $BuildPython -m pip install -r (Join-Path $AppRoot "requirements.txt")
if ($LASTEXITCODE -ne 0) { throw "Dependency installation failed." }

Write-Host "Building standalone ChanduLAN.exe..." -ForegroundColor Cyan
New-Item -ItemType Directory -Force -Path $BuildDist,$BuildWork | Out-Null
Push-Location $AppRoot
try {
    & $BuildPython -m PyInstaller --noconfirm --clean --distpath $BuildDist --workpath $BuildWork $Spec
    if ($LASTEXITCODE -ne 0) { throw "PyInstaller build failed." }
}
finally { Pop-Location }

$BuiltExe = Join-Path $BuildDist "ChanduLAN.exe"
if (!(Test-Path $BuiltExe)) { throw "Build completed but ChanduLAN.exe was not found at $BuiltExe" }

Write-Host "Installing app for the current Windows user..." -ForegroundColor Cyan
New-Item -ItemType Directory -Force -Path $InstallDir,$StartMenu | Out-Null
Copy-Item $BuiltExe $InstalledExe -Force

$Shell = New-Object -ComObject WScript.Shell
$Shortcut = $Shell.CreateShortcut($ShortcutPath)
$Shortcut.TargetPath = $InstalledExe
$Shortcut.WorkingDirectory = $InstallDir
$Shortcut.Description = "ChanduLAN - Private network file sharing"
$Shortcut.IconLocation = "$InstalledExe,0"
$Shortcut.Save()

# Per-user auto-start. No administrator elevation is needed for HKCU Run.
$RunKey = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Run"
New-Item -Path $RunKey -Force | Out-Null
Set-ItemProperty -Path $RunKey -Name "ChanduLAN" -Value ('"' + $InstalledExe + '" --startup')

Write-Host "`nChanduLAN installed successfully." -ForegroundColor Green
Write-Host "Start Menu: Search for ChanduLAN"
Write-Host "Executable: $InstalledExe"
Write-Host "Auto-start: Enabled for the current Windows user"
Write-Host "Data/config: %APPDATA%\ChanduLAN (existing config is preserved)"
Write-Host "`nOne-time network access: run Allow-ChanduLAN-Firewall.ps1 as Administrator if Windows Firewall blocks LAN connections."
