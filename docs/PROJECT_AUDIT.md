# ChanduLAN - Source Audit

Generated: 2026-12-27 16:30:37

## Project source inventory
.gitignore
README.md
ChanduLAN_Final\Allow-ChanduLAN-Firewall.ps1
ChanduLAN_Final\BUILD_ANDROID_APK.ps1
ChanduLAN_Final\CLEANUP_OLD_CHANDULAN_ARTIFACTS.ps1
ChanduLAN_Final\Install-ChanduLAN-Windows.ps1
ChanduLAN_Final\README_FINAL.md
ChanduLAN_Final\WINDOWS_REDESIGN_NOTES.md
ChanduLAN_Final\android_app\build.gradle.kts
ChanduLAN_Final\android_app\gradle.properties
ChanduLAN_Final\android_app\gradlew
ChanduLAN_Final\android_app\gradlew.bat
ChanduLAN_Final\android_app\local.properties
ChanduLAN_Final\android_app\settings.gradle.kts
ChanduLAN_Final\android_app\.gradle\file-system.probe
ChanduLAN_Final\android_app\.gradle\8.9\gc.properties
ChanduLAN_Final\android_app\.gradle\8.9\checksums\checksums.lock
ChanduLAN_Final\android_app\.gradle\8.9\dependencies-accessors\gc.properties
ChanduLAN_Final\android_app\.gradle\8.9\executionHistory\executionHistory.bin
ChanduLAN_Final\android_app\.gradle\8.9\executionHistory\executionHistory.lock
ChanduLAN_Final\android_app\.gradle\8.9\fileChanges\last-build.bin
ChanduLAN_Final\android_app\.gradle\8.9\fileHashes\fileHashes.bin
ChanduLAN_Final\android_app\.gradle\8.9\fileHashes\fileHashes.lock
ChanduLAN_Final\android_app\.gradle\8.9\fileHashes\resourceHashesCache.bin
ChanduLAN_Final\android_app\.gradle\buildOutputCleanup\buildOutputCleanup.lock
ChanduLAN_Final\android_app\.gradle\buildOutputCleanup\cache.properties
ChanduLAN_Final\android_app\.gradle\buildOutputCleanup\outputFiles.bin
ChanduLAN_Final\android_app\.gradle\vcs-1\gc.properties
ChanduLAN_Final\android_app\app\build.gradle.kts
ChanduLAN_Final\android_app\app\src\main\AndroidManifest.xml
ChanduLAN_Final\android_app\app\src\main\java\com\chandu\lan\Api.kt
ChanduLAN_Final\android_app\app\src\main\java\com\chandu\lan\ByteFormat.kt
ChanduLAN_Final\android_app\app\src\main\java\com\chandu\lan\Downloads.kt
ChanduLAN_Final\android_app\app\src\main\java\com\chandu\lan\FileOpener.kt
ChanduLAN_Final\android_app\app\src\main\java\com\chandu\lan\MainActivity.kt
ChanduLAN_Final\android_app\app\src\main\java\com\chandu\lan\PlayerActivity.kt
ChanduLAN_Final\android_app\app\src\main\java\com\chandu\lan\ServerDiscovery.kt
ChanduLAN_Final\android_app\app\src\main\java\com\chandu\lan\TransferService.kt
ChanduLAN_Final\android_app\app\src\main\res\mipmap-hdpi\ic_launcher.png
ChanduLAN_Final\android_app\app\src\main\res\mipmap-mdpi\ic_launcher.png
ChanduLAN_Final\android_app\app\src\main\res\mipmap-xhdpi\ic_launcher.png
ChanduLAN_Final\android_app\app\src\main\res\mipmap-xxhdpi\ic_launcher.png
ChanduLAN_Final\android_app\app\src\main\res\mipmap-xxxhdpi\ic_launcher.png
ChanduLAN_Final\android_app\app\src\main\res\xml\file_paths.xml
ChanduLAN_Final\android_app\gradle\wrapper\gradle-wrapper.jar
ChanduLAN_Final\android_app\gradle\wrapper\gradle-wrapper.properties
ChanduLAN_Final\windows_app\gui.py
ChanduLAN_Final\windows_app\install_service.ps1
ChanduLAN_Final\windows_app\main.py
ChanduLAN_Final\windows_app\requirements.txt
ChanduLAN_Final\windows_app\uninstall_service.ps1
ChanduLAN_Final\windows_app\windows_service.py
ChanduLAN_Final\windows_app\assets\chandulan.ico
ChanduLAN_Final\windows_app\backend\controller.py
ChanduLAN_Final\windows_app\backend\core.py
ChanduLAN_Final\windows_app\backend\discovery.py
ChanduLAN_Final\windows_app\backend\logs.py
ChanduLAN_Final\windows_app\backend\monitor.py
ChanduLAN_Final\windows_app\backend\server.py
ChanduLAN_Final\windows_app\backend\zipstream.py
ChanduLAN_Final\windows_app\backend\__init__.py
ChanduLAN_Final\windows_app\packaging\ChanduLAN.spec
ChanduLAN_Final\windows_app\tests\conftest.py
ChanduLAN_Final\windows_app\tests\test_api.py
ChanduLAN_Final\windows_app\tests\test_full.py
ChanduLAN_Final\windows_app\tests\test_new.py
ChanduLAN_Final\windows_app\tests\test_security.py
docs\ARCHITECTURE.md
docs\CHANGELOG.md
docs\DEVELOPMENT.md
docs\IMPLEMENTATION.md
docs\ROADMAP.md
docs\TESTING.md

## Dependency and build manifests
### requirements.txt
fastapi>=0.110
uvicorn[standard]>=0.27
httpx>=0.27
zeroconf>=0.132,<1
PySide6>=6.7
pyinstaller>=6.10


## Documentation requirements
Document actual entry points, modules, component responsibilities, feature implementations, data flow, APIs, persistence, error handling, configuration, build process, tests, engineering decisions and limitations. Only claim behaviour verified from source.
