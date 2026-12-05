package com.bpi.app

import android.app.Application
import android.util.Log
import com.chaquo.python.Python
import com.chaquo.python.android.AndroidPlatform
import java.io.File

class BpiApplication : Application() {
    override fun onCreate() {
        super.onCreate()
        if (!Python.isStarted()) {
            Python.start(AndroidPlatform(this))
        }

        val dataDir = File(filesDir, "bpi")
        val frontendDir = File(filesDir, "frontend")

        Thread {
            try {
                copyAssetDir("frontend", frontendDir)
                TesseractBridge.init(this)
                val boot = Python.getInstance().getModule("mobile_boot")
                boot.callAttr("configure", dataDir.absolutePath, frontendDir.absolutePath)
                boot.callAttr("run")
            } catch (exc: Throwable) {
                startupError = exc.stackTraceToString()
                Log.e(TAG, "Backend failed to start", exc)
            }
        }.apply {
            name = "bpi-server"
            isDaemon = true
            start()
        }
    }

    private fun copyAssetDir(assetPath: String, target: File) {
        val children = assets.list(assetPath).orEmpty()
        target.mkdirs()
        for (child in children) {
            val childAsset = "$assetPath/$child"
            val grandChildren = assets.list(childAsset)
            if (grandChildren == null) {
                assets.open(childAsset).use { input ->
                    File(target, child).outputStream().use { output -> input.copyTo(output) }
                }
            } else {
                copyAssetDir(childAsset, File(target, child))
            }
        }
    }

    companion object {
        private const val TAG = "BPI"
        @Volatile
        var startupError: String? = null
    }
}
