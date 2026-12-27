# ChanduLAN — Testing and Verification

## Source-reported verification

ChanduLAN_Final/README_FINAL.md records:
- Python source syntax check passed.
- Windows tests: 10 passed, 1 failed.
- The existing failing test is test_zip_and_persistence; it expected a ValueError that the current implementation did not raise.
- Android Gradle build was not run in the packaging environment because Android SDK was unavailable.

These are the recorded results for that source revision, not a claim that all tests pass.

## Windows tests

From ChanduLAN_Final/windows_app:

    python -m pip install -r requirements.txt
    python -m pytest -q

Investigate the recorded test_zip_and_persistence failure rather than suppressing or rewriting it without understanding the expected contract.

## Android validation

On a machine with JDK 17 and Android SDK:

    Set-ExecutionPolicy -Scope Process Bypass
    .\BUILD_ANDROID_APK.ps1

Then install the APK on a test device and validate NSD discovery, manual host entry, pairing, token persistence, folder navigation, downloads, pause/resume/cancel, streaming and playback.

## Integration test matrix

1. Share only a disposable test folder.
2. Confirm system/application paths cannot be shared.
3. Pair from Android and verify invalid password/rate-limit behaviour.
4. Browse nested folders and attempt path traversal and link/junction cases.
5. Search and verify truncation/limit behaviour.
6. Download files and ZIP folders; interrupt a transfer and inspect history.
7. Stream supported and unsupported media formats.
8. Change Wi-Fi networks and test discovery/reconnection.
9. Test Windows firewall and optional Windows Service start/stop.
10. Confirm data and credentials remain on the intended local devices.

Record OS versions, Android model/API level, Python/Gradle versions, command output and test results for every release.
