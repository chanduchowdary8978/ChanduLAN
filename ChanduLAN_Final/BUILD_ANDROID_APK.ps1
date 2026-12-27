$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$AndroidRoot = Join-Path $ProjectRoot "android_app"
$GradleWrapper = Join-Path $AndroidRoot "gradlew.bat"
$ApkSource = Join-Path $AndroidRoot "app\build\outputs\apk\debug\app-debug.apk"
$ApkDestination = "C:\Users\kasth\OneDrive\Desktop\ChanduLAN.apk"

if (-not (Test-Path $GradleWrapper)) { throw "Gradle wrapper not found: $GradleWrapper" }
if (-not (Get-Command java -ErrorAction SilentlyContinue)) { throw "JDK is required. Install JDK 17 and ensure java is on PATH." }
if (-not ($env:ANDROID_HOME -or $env:ANDROID_SDK_ROOT)) {
    Write-Warning "ANDROID_HOME/ANDROID_SDK_ROOT is not set. Gradle may still find the SDK from local.properties."
}
Push-Location $AndroidRoot
try {
    & $GradleWrapper --no-daemon clean assembleDebug
    if ($LASTEXITCODE -ne 0) { throw "Gradle build failed with exit code $LASTEXITCODE" }
} finally { Pop-Location }

if (-not (Test-Path $ApkSource)) { throw "Build completed but APK was not found: $ApkSource" }
$Desktop = Split-Path -Parent $ApkDestination
if (-not (Test-Path $Desktop)) { New-Item -ItemType Directory -Path $Desktop -Force | Out-Null }
Copy-Item -LiteralPath $ApkSource -Destination $ApkDestination -Force
$apk = Get-Item -LiteralPath $ApkDestination
Write-Host "APK created successfully:" -ForegroundColor Green
Write-Host $ApkDestination
Write-Host ("Size: {0:N2} MB" -f ($apk.Length / 1MB))
