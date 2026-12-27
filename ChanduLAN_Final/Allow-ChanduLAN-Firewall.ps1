$ErrorActionPreference = "Stop"

$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
$principal = New-Object Security.Principal.WindowsPrincipal($identity)
if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    throw "Run this script once from an elevated PowerShell window (Run as Administrator)."
}

$Exe = Join-Path $env:LOCALAPPDATA "Programs\ChanduLAN\ChanduLAN.exe"
if (!(Test-Path $Exe)) { throw "Installed ChanduLAN.exe not found: $Exe. Run Install-ChanduLAN-Windows.ps1 first." }

Get-NetFirewallRule -DisplayName "ChanduLAN Private LAN (TCP)" -ErrorAction SilentlyContinue | Remove-NetFirewallRule
Get-NetFirewallRule -DisplayName "ChanduLAN mDNS Discovery (UDP)" -ErrorAction SilentlyContinue | Remove-NetFirewallRule

New-NetFirewallRule -DisplayName "ChanduLAN Private LAN (TCP)" `
    -Description "Allow ChanduLAN file sharing from devices on the local private network." `
    -Direction Inbound -Action Allow -Program $Exe -Protocol TCP `
    -LocalPort Any -RemoteAddress LocalSubnet -Profile Private | Out-Null

New-NetFirewallRule -DisplayName "ChanduLAN mDNS Discovery (UDP)" `
    -Description "Allow ChanduLAN local-network service discovery." `
    -Direction Inbound -Action Allow -Program $Exe -Protocol UDP `
    -LocalPort 5353 -RemoteAddress LocalSubnet -Profile Private | Out-Null

Write-Host "ChanduLAN firewall rules installed for Private networks." -ForegroundColor Green
Write-Host "No repeated firewall approval should be needed for this installed executable."
Write-Host "Keep your trusted Wi-Fi network set to the Private profile."
