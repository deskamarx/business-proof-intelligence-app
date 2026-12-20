package com.bpi.app

import android.app.Activity
import android.app.AlertDialog
import android.app.ProgressDialog
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.Build
import android.provider.Settings
import android.util.Log
import android.widget.Toast
import androidx.core.content.FileProvider
import org.json.JSONObject
import java.io.File
import java.net.HttpURLConnection
import java.net.URL
import java.security.MessageDigest

object UpdateManager {
    private const val TAG = "BPI-Update"
    private const val PREFS_NAME = "bpi_updates"
    private const val KEY_MANIFEST_URL = "manifest_url"
    const val DEFAULT_MANIFEST_URL =
        "https://github.com/deskamarx/business-proof-intelligence-app/releases/latest/download/update.json"

    fun getManifestUrl(context: Context): String {
        val prefs = context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
        val saved = prefs.getString(KEY_MANIFEST_URL, "")?.trim().orEmpty()
        return saved.ifEmpty { DEFAULT_MANIFEST_URL }
    }

    fun setManifestUrl(context: Context, url: String) {
        context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
            .edit()
            .putString(KEY_MANIFEST_URL, url.trim())
            .apply()
    }

    fun getCurrentVersionCode(context: Context): Long {
        val info = context.packageManager.getPackageInfo(context.packageName, 0)
        return if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.P) {
            info.longVersionCode
        } else {
            @Suppress("DEPRECATION")
            info.versionCode.toLong()
        }
    }

    fun getCurrentVersionName(context: Context): String {
        val info = context.packageManager.getPackageInfo(context.packageName, 0)
        return info.versionName ?: "1.0.0"
    }

    fun checkForUpdates(activity: Activity, manual: Boolean) {
        val manifestUrl = getManifestUrl(activity)
        if (manifestUrl.isEmpty()) {
            if (manual) {
                activity.runOnUiThread {
                    AlertDialog.Builder(activity)
                        .setTitle("Online Updates")
                        .setMessage("No Update Manifest URL is configured yet. Enter your update JSON URL in Settings → About.")
                        .setPositiveButton("OK", null)
                        .show()
                }
            }
            return
        }

        Thread {
            try {
                val jsonText = fetchText(manifestUrl)
                val obj = JSONObject(jsonText)
                val remoteCode = obj.optLong("versionCode", 0L)
                val remoteName = obj.optString("versionName", remoteCode.toString())
                val apkUrl = obj.optString("apkUrl", "").trim()
                val sha256 = obj.optString("sha256", "").trim().lowercase()
                val notes = obj.optString("notes", "A new version is available.")
                val mandatory = obj.optBoolean("mandatory", false)
                val currentCode = getCurrentVersionCode(activity)

                if (remoteCode <= currentCode || apkUrl.isEmpty()) {
                    if (manual) {
                        activity.runOnUiThread {
                            AlertDialog.Builder(activity)
                                .setTitle("Up to Date")
                                .setMessage("You are running the latest version (${getCurrentVersionName(activity)} / build $currentCode).")
                                .setPositiveButton("OK", null)
                                .show()
                        }
                    }
                    return@Thread
                }

                activity.runOnUiThread {
                    val builder = AlertDialog.Builder(activity)
                        .setTitle("Update Available (v$remoteName)")
                        .setMessage(notes)
                        .setPositiveButton("Download & Install") { _, _ ->
                            downloadAndInstall(activity, apkUrl, sha256)
                        }
                    if (mandatory) {
                        builder.setCancelable(false)
                    } else {
                        builder.setNegativeButton("Later", null)
                    }
                    builder.show()
                }
            } catch (exc: Exception) {
                Log.w(TAG, "Update check failed", exc)
                if (manual) {
                    activity.runOnUiThread {
                        Toast.makeText(activity, "Update check failed: ${exc.message}", Toast.LENGTH_LONG).show()
                    }
                }
            }
        }.apply {
            name = "bpi-update-check"
            isDaemon = true
            start()
        }
    }

    private fun downloadAndInstall(activity: Activity, apkUrl: String, expectedSha256: String) {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O && !activity.packageManager.canRequestPackageInstalls()) {
            AlertDialog.Builder(activity)
                .setTitle("Allow App Installs")
                .setMessage("Please allow Business Proof Intelligence to install updates from this source, then tap Check for updates again.")
                .setPositiveButton("Open Settings") { _, _ ->
                    val intent = Intent(
                        Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES,
                        Uri.parse("package:${activity.packageName}"),
                    )
                    activity.startActivity(intent)
                }
                .setNegativeButton("Cancel", null)
                .show()
            return
        }

        @Suppress("DEPRECATION")
        val progress = ProgressDialog(activity).apply {
            setTitle("Downloading Update")
            setMessage("Fetching signed release APK…")
            setProgressStyle(ProgressDialog.STYLE_HORIZONTAL)
            isIndeterminate = true
            setCancelable(false)
            show()
        }

        Thread {
            try {
                val updatesDir = File(activity.filesDir, "updates").apply { mkdirs() }
                val outFile = File(updatesDir, "bpi-update.apk")
                val conn = (URL(apkUrl).openConnection() as HttpURLConnection).apply {
                    connectTimeout = 15_000
                    readTimeout = 60_000
                    instanceFollowRedirects = true
                }
                val code = conn.responseCode
                if (code !in 200..299) {
                    throw IllegalStateException("HTTP $code downloading update")
                }
                val total = conn.contentLengthLong
                if (total > 0) {
                    activity.runOnUiThread {
                        progress.isIndeterminate = false
                        progress.max = 100
                    }
                }
                val digest = MessageDigest.getInstance("SHA-256")
                var downloaded = 0L
                conn.inputStream.use { input ->
                    outFile.outputStream().use { output ->
                        val buf = ByteArray(32 * 1024)
                        while (true) {
                            val read = input.read(buf)
                            if (read <= 0) break
                            output.write(buf, 0, read)
                            digest.update(buf, 0, read)
                            downloaded += read
                            if (total > 0) {
                                val pct = ((downloaded * 100L) / total).toInt().coerceIn(0, 100)
                                activity.runOnUiThread { progress.progress = pct }
                            }
                        }
                    }
                }
                conn.disconnect()

                if (expectedSha256.isNotEmpty()) {
                    val actual = digest.digest().joinToString("") { "%02x".format(it) }
                    if (!actual.equals(expectedSha256, ignoreCase = true)) {
                        outFile.delete()
                        throw SecurityException("APK checksum mismatch (expected $expectedSha256, got $actual)")
                    }
                }

                activity.runOnUiThread {
                    progress.dismiss()
                    launchInstaller(activity, outFile)
                }
            } catch (exc: Exception) {
                Log.e(TAG, "Update download failed", exc)
                activity.runOnUiThread {
                    progress.dismiss()
                    AlertDialog.Builder(activity)
                        .setTitle("Update Failed")
                        .setMessage(exc.message ?: "Could not download update.")
                        .setPositiveButton("OK", null)
                        .show()
                }
            }
        }.apply {
            name = "bpi-update-download"
            isDaemon = true
            start()
        }
    }

    private fun launchInstaller(activity: Activity, apkFile: File) {
        val uri = FileProvider.getUriForFile(activity, "${activity.packageName}.fileprovider", apkFile)
        val intent = Intent(Intent.ACTION_VIEW).apply {
            setDataAndType(uri, "application/vnd.android.package-archive")
            addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION or Intent.FLAG_ACTIVITY_NEW_TASK)
        }
        activity.startActivity(intent)
    }

    private fun fetchText(url: String): String {
        val conn = (URL(url).openConnection() as HttpURLConnection).apply {
            connectTimeout = 10_000
            readTimeout = 10_000
            instanceFollowRedirects = true
        }
        return try {
            if (conn.responseCode !in 200..299) {
                throw IllegalStateException("HTTP ${conn.responseCode}")
            }
            conn.inputStream.bufferedReader(Charsets.UTF_8).use { it.readText() }
        } finally {
            conn.disconnect()
        }
    }
}
