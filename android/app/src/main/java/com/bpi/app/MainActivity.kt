package com.bpi.app

import android.Manifest
import android.app.Activity
import android.app.DownloadManager
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.Environment
import android.util.Log
import android.view.ViewGroup
import android.webkit.DownloadListener
import android.webkit.JavascriptInterface
import android.webkit.URLUtil
import android.webkit.ValueCallback
import android.webkit.WebChromeClient
import android.webkit.WebResourceRequest
import android.webkit.WebView
import android.webkit.WebViewClient
import java.net.HttpURLConnection
import java.net.URL

class MainActivity : Activity() {
    private lateinit var webView: WebView
    private var filePathCallback: ValueCallback<Array<Uri>>? = null

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        if (Build.VERSION.SDK_INT in 23..28 &&
            checkSelfPermission(Manifest.permission.WRITE_EXTERNAL_STORAGE) != PackageManager.PERMISSION_GRANTED
        ) {
            requestPermissions(arrayOf(Manifest.permission.WRITE_EXTERNAL_STORAGE), REQUEST_STORAGE)
        }

        webView = WebView(this)
        webView.layoutParams = ViewGroup.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT,
            ViewGroup.LayoutParams.MATCH_PARENT,
        )
        setContentView(webView)
        configureWebView()
        showLoading()
        waitForServer()
    }

    private fun configureWebView() {
        webView.settings.apply {
            javaScriptEnabled = true
            domStorageEnabled = true
            databaseEnabled = true
            allowFileAccess = false
            allowContentAccess = false
            loadWithOverviewMode = true
            useWideViewPort = true
            builtInZoomControls = false
            displayZoomControls = false
            mediaPlaybackRequiresUserGesture = false
            textZoom = 100
        }
        webView.addJavascriptInterface(AndroidBridge(), "BpiAndroid")
        webView.webViewClient = object : WebViewClient() {
            override fun shouldOverrideUrlLoading(view: WebView, request: WebResourceRequest): Boolean {
                val url = request.url
                if (url.scheme == "http" || url.scheme == "https") {
                    val local = url.host == "127.0.0.1" || url.host == "localhost"
                    if (!local) {
                        startActivity(Intent(Intent.ACTION_VIEW, url))
                        return true
                    }
                }
                return false
            }
        }
        webView.webChromeClient = object : WebChromeClient() {
            override fun onShowFileChooser(
                view: WebView,
                callback: ValueCallback<Array<Uri>>,
                params: FileChooserParams,
            ): Boolean {
                filePathCallback?.onReceiveValue(null)
                filePathCallback = callback
                val intent = params.createIntent()
                intent.addCategory(Intent.CATEGORY_OPENABLE)
                if (params.mode == FileChooserParams.MODE_OPEN_MULTIPLE) {
                    intent.putExtra(Intent.EXTRA_ALLOW_MULTIPLE, true)
                }
                return try {
                    startActivityForResult(Intent.createChooser(intent, "Select evidence"), REQUEST_FILE)
                    true
                } catch (exc: Exception) {
                    Log.e(TAG, "File chooser failed", exc)
                    filePathCallback = null
                    false
                }
            }
        }
        webView.setDownloadListener(DownloadListener { url, userAgent, disposition, mimeType, _ ->
            try {
                val request = DownloadManager.Request(Uri.parse(url))
                request.addRequestHeader("User-Agent", userAgent)
                if (!mimeType.isNullOrEmpty()) request.setMimeType(mimeType)
                request.setNotificationVisibility(DownloadManager.Request.VISIBILITY_VISIBLE_NOTIFY_COMPLETED)
                request.setDestinationInExternalPublicDir(
                    Environment.DIRECTORY_DOWNLOADS,
                    URLUtil.guessFileName(url, disposition, mimeType),
                )
                (getSystemService(Context.DOWNLOAD_SERVICE) as DownloadManager).enqueue(request)
            } catch (exc: Exception) {
                Log.e(TAG, "Download failed: $url", exc)
            }
        })
    }

    private fun showLoading() {
        webView.loadDataWithBaseURL(
            null,
            """<!doctype html><html><head><meta name="viewport" content="width=device-width,initial-scale=1">
               <style>body{margin:0;height:100vh;display:flex;align-items:center;justify-content:center;
               font-family:sans-serif;background:#0f172a;color:#e2e8f0}div{text-align:center}
               p{opacity:.7;font-size:14px}</style></head><body><div>
               <h2>Business Proof Intelligence</h2><p>Starting local engine…</p></div></body></html>""",
            "text/html",
            "utf-8",
            null,
        )
    }

    private fun waitForServer() {
        Thread {
            val deadline = System.currentTimeMillis() + 180_000L
            while (System.currentTimeMillis() < deadline) {
                if (probe()) {
                    runOnUiThread {
                        webView.loadUrl(SERVER_URL)
                        UpdateManager.checkForUpdates(this@MainActivity, manual = false)
                    }
                    return@Thread
                }
                BpiApplication.startupError?.let { detail ->
                    runOnUiThread { showError(detail) }
                    return@Thread
                }
                Thread.sleep(500L)
            }
            val detail = BpiApplication.startupError ?: "Timed out waiting for the local server."
            runOnUiThread { showError(detail) }
        }.apply {
            name = "bpi-wait"
            isDaemon = true
            start()
        }
    }

    private fun probe(): Boolean {
        var connection: HttpURLConnection? = null
        return try {
            connection = URL("$SERVER_URL/api/health").openConnection() as HttpURLConnection
            connection.connectTimeout = 800
            connection.readTimeout = 800
            connection.requestMethod = "GET"
            connection.responseCode == 200
        } catch (exc: Exception) {
            false
        } finally {
            connection?.disconnect()
        }
    }

    private fun showError(detail: String) {
        val safe = detail.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        webView.loadDataWithBaseURL(
            null,
            """<!doctype html><html><head><meta name="viewport" content="width=device-width,initial-scale=1">
               <style>body{margin:24px;font-family:sans-serif;background:#0f172a;color:#e2e8f0}
               pre{white-space:pre-wrap;font-size:12px;opacity:.8}</style></head><body>
               <h2>Could not start the local engine</h2><pre>$safe</pre></body></html>""",
            "text/html",
            "utf-8",
            null,
        )
    }

    @Deprecated("Deprecated in Java")
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        if (requestCode == REQUEST_FILE) {
            val callback = filePathCallback
            filePathCallback = null
            if (callback == null) return
            if (resultCode != RESULT_OK || data == null) {
                callback.onReceiveValue(null)
                return
            }
            val clip = data.clipData
            val uris = if (clip != null) {
                Array(clip.itemCount) { clip.getItemAt(it).uri }
            } else {
                data.data?.let { arrayOf(it) }
            }
            callback.onReceiveValue(uris)
            return
        }
        super.onActivityResult(requestCode, resultCode, data)
    }

    @Deprecated("Deprecated in Java")
    override fun onBackPressed() {
        if (::webView.isInitialized && webView.canGoBack()) webView.goBack() else super.onBackPressed()
    }

    override fun onDestroy() {
        if (::webView.isInitialized) webView.destroy()
        super.onDestroy()
    }

    inner class AndroidBridge {
        @JavascriptInterface
        fun getAppVersion(): String = UpdateManager.getCurrentVersionName(this@MainActivity)

        @JavascriptInterface
        fun getAppVersionCode(): Long = UpdateManager.getCurrentVersionCode(this@MainActivity)

        @JavascriptInterface
        fun getUpdateManifestUrl(): String = UpdateManager.getManifestUrl(this@MainActivity)

        @JavascriptInterface
        fun setUpdateManifestUrl(url: String) {
            UpdateManager.setManifestUrl(this@MainActivity, url)
        }

        @JavascriptInterface
        fun checkForUpdates() {
            UpdateManager.checkForUpdates(this@MainActivity, manual = true)
        }
    }

    companion object {
        private const val TAG = "BPI"
        private const val SERVER_URL = "http://127.0.0.1:8722"
        private const val REQUEST_FILE = 1001
        private const val REQUEST_STORAGE = 1002
    }
}
