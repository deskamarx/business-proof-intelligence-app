# Pushing Online Updates to the Android App

The signed release APK (`com.bpi.app`) includes an in-app updater (`UpdateManager.kt`) that checks a hosted JSON manifest on startup and on demand from **Settings → About → Online app updates**.

## 1. Host an `update.json` manifest

Upload a JSON file to any HTTPS URL (e.g. GitHub Releases, Cloudflare R2, S3, or your own server):

```json
{
  "versionCode": 2,
  "versionName": "1.0.1",
  "apkUrl": "https://your-domain.example/bpi/BPI-Android-1.0.1-release-signed.apk",
  "sha256": "paste-the-sha256-hex-of-the-apk-here",
  "notes": "OCR improvements and bug fixes.",
  "mandatory": false
}
```

- `versionCode` must be strictly greater than the installed build's `versionCode` (currently `1`).
- `sha256` is verified after download before launching the Android installer.
- Always sign new releases with the same keystore so Android allows seamless in-place upgrades without uninstalling. The signing keystore and `android/keystore.properties` are local and gitignored; back up the keystore and keep its passwords safe.

The latest signed APK is published at:

```
https://github.com/deskamarx/business-proof-intelligence-app/releases/latest/download/BPI-android-release.apk
```

## 2. Configure the app

In the Android app, open **Settings → About → Online app updates**, paste your `update.json` URL, and tap **Save update URL**.
