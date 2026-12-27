param(
    [string]$Python = "python"
)

$ErrorActionPreference = "Stop"

$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
$principal = New-Object Security.Principal.WindowsPrincipal($identity)
if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    throw "Run PowerShell as Administrator, then execute this script again."
}

$appRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$pythonCommand = Get-Command $Python -ErrorAction Stop
$pythonExe = $pythonCommand.Source

Write-Host "Installing ChanduLAN Python dependencies..."
& $pythonExe -m pip install -r (Join-Path $appRoot "requirements.txt")
if ($LASTEXITCODE -ne 0) { throw "Python dependency installation failed." }

$appData = Join-Path $env:APPDATA "ChanduLAN"
$localData = Join-Path $env:LOCALAPPDATA "ChanduLAN"
$programData = Join-Path $env:ProgramData "ChanduLAN"
New-Item -ItemType Directory -Force -Path $appData,$localData,$programData | Out-Null

$settings = @{
    config_dir = $appData
    log_dir = (Join-Path $localData "logs")
}
$settings | ConvertTo-Json | Set-Content -Encoding UTF8 (Join-Path $programData "service.json")

Write-Host "Installing Windows service..."
Push-Location $appRoot
try {
    & $pythonExe (Join-Path $appRoot "windows_service.py") --startup auto install
    if ($LASTEXITCODE -ne 0) { throw "Windows service installation failed." }
}
finally { Pop-Location }

& sc.exe config ChanduLAN start= auto | Out-Null
if ($LASTEXITCODE -ne 0) { throw "Could not configure automatic startup." }

& sc.exe failure ChanduLAN reset= 86400 actions= restart/5000/restart/15000/restart/30000 | Out-Null
if ($LASTEXITCODE -ne 0) { throw "Could not configure service recovery actions." }

& sc.exe failureflag ChanduLAN 1 | Out-Null
if ($LASTEXITCODE -ne 0) { throw "Could not enable service failure actions." }

Write-Host ""
Write-Host "ChanduLAN service installed."
Write-Host "IMPORTANT: Configure the service to run as your Windows user before starting it:"
Write-Host "  1. Run services.msc"
Write-Host "  2. Open 'ChanduLAN Server' -> Properties -> Log On"
Write-Host "  3. Select 'This account' and enter: $env:USERDOMAIN\$env:USERNAME"
Write-Host "  4. Enter your Windows account password (not your Windows Hello PIN)."
Write-Host "  5. Apply, then start 'ChanduLAN Server'."
Write-Host ""
Write-Host "The service uses your existing config at: $appData\config.db"
Write-Host "Logs: $localData\logs\server.log"
Write-Host "Do not run the desktop GUI server at the same time on the same port."
