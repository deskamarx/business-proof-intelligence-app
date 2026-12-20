# Pushing Online Updates to the Android App

The signed release APK (`com.bpi.app`) includes an in-app updater (`UpdateManager.kt`) that checks a hosted JSON manifest on launch and on demand from **Settings → About → Online app updates**.

By default the app uses the manifest published with the latest GitHub release:

```
https://github.com/deskamarx/business-proof-intelligence-app/releases/latest/download/update.json
```

## 1. Publish an `update.json` manifest

The manifest for the latest release lives at [`docs/update.json`](update.json) and is uploaded to the GitHub Release as `update.json`:

```json
{
  "versionCode": 3,
  "versionName": "1.0.2",
  "apkUrl": "https://github.com/deskamarx/business-proof-intelligence-app/releases/latest/download/BPI-android-release.apk",
  "sha256": "2036b12ef86cb556bbe24fea6a3bc4b3592f752394b75e5953f51b6da572503f",
  "notes": "Release notes shown in the update prompt.",
  "mandatory": false
}
```

- `versionCode` must be strictly greater than the installed build's `versionCode` (current release: `3`).
- `sha256` is verified after download before launching the Android installer.
- `docs/update.json` is also attached to the GitHub Release so the default URL always resolves to the latest manifest.
- Always sign new releases with the same keystore so Android allows seamless in-place upgrades without uninstalling. The signing keystore and `android/keystore.properties` are local and gitignored; back up the keystore and keep its passwords safe.

The latest signed APK is published at:

```
https://github.com/deskamarx/business-proof-intelligence-app/releases/latest/download/BPI-android-release.apk
```

## 2. Configure or override the URL

In the Android app, open **Settings → About → Online app updates**, enter a custom `update.json` URL, and tap **Save update URL**. Clearing the field restores the default GitHub release manifest.
