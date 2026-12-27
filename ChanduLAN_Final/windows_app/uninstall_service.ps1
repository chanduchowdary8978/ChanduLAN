$ErrorActionPreference = "Stop"
$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
$principal = New-Object Security.Principal.WindowsPrincipal($identity)
if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    throw "Run PowerShell as Administrator."
}

$service = Get-Service -Name "ChanduLAN" -ErrorAction SilentlyContinue
if ($service) {
    if ($service.Status -ne "Stopped") {
        Stop-Service -Name "ChanduLAN" -Force
        (Get-Service -Name "ChanduLAN").WaitForStatus("Stopped",[TimeSpan]::FromSeconds(20))
    }
    $appRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
    $python = (Get-Command python -ErrorAction Stop).Source
    Push-Location $appRoot
    try { & $python (Join-Path $appRoot "windows_service.py") remove } finally { Pop-Location }
    if ($LASTEXITCODE -ne 0) { & sc.exe delete ChanduLAN | Out-Null }
}
Write-Host "ChanduLAN service removed. Your config, paired devices, and logs were preserved."
