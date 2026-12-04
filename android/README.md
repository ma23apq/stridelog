# StrideLog for Android

Work in progress. See the [Android plan](../docs/ANDROID.md).

Built with Kotlin and Jetpack Compose. There is no Gradle wrapper: GitHub Actions
runs Gradle 8.14.3 and builds every change (`.github/workflows/android.yml`).

## Settings and uploads

Open **Settings** in the app and enter the server address (HTTPS only) and an API
token made with `flask --app stridelog token create`. The token is stored encrypted
with a key held in the Android Keystore. Finished recordings are uploaded in the
background when there is a network, with growing delays after failures. A
recording is never deleted by an upload.

## Signing

The release APK is signed on `main` with a key kept in GitHub Actions secrets
(`ANDROID_KEYSTORE_BASE64`, `ANDROID_KEYSTORE_PASSWORD`, `ANDROID_KEY_ALIAS`,
`ANDROID_KEY_PASSWORD`). The key file is never committed. Android only installs
an update if it is signed with the same key, so the owner keeps a private backup.

## Get a build

Open the latest **Android** run on the Actions tab, and download
`stridelog-release-apk` from the Artifacts section. It is a zip containing the
APK.
