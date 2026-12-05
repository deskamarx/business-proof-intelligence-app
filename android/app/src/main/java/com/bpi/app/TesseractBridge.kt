package com.bpi.app

import android.content.Context
import android.util.Log
import com.googlecode.tesseract.android.ResultIterator
import com.googlecode.tesseract.android.TessBaseAPI
import java.io.File

object TesseractBridge {
    private const val TAG = "BPI-Tesseract"
    private var appContext: Context? = null
    private var initialized = false
    private var languageList = ""

    @JvmStatic
    @Synchronized
    fun init(context: Context) {
        if (initialized) return
        appContext = context.applicationContext
        val target = File(appContext!!.filesDir, "tesseract/tessdata")
        target.mkdirs()
        val names = try {
            context.assets.list("tessdata").orEmpty()
        } catch (exc: Exception) {
            Log.e(TAG, "Cannot list tessdata assets", exc)
            emptyArray()
        }
        for (name in names) {
            if (!name.endsWith(".traineddata")) continue
            val file = File(target, name)
            if (file.exists() && file.length() > 0L) continue
            try {
                context.assets.open("tessdata/$name").use { input ->
                    file.outputStream().use { output -> input.copyTo(output) }
                }
            } catch (exc: Exception) {
                Log.e(TAG, "Cannot copy $name", exc)
            }
        }
        languageList = target.listFiles()
            ?.filter { it.name.endsWith(".traineddata") }
            ?.map { it.name.removeSuffix(".traineddata") }
            ?.sorted()
            ?.joinToString(",")
            ?: ""
        initialized = languageList.isNotEmpty()
        Log.i(TAG, "Tesseract ready=$initialized languages=$languageList")
    }

    @JvmStatic
    fun isAvailable(): Boolean = initialized && languageList.isNotEmpty()

    @JvmStatic
    fun version(): String = "tesseract4android 4.9.0"

    @JvmStatic
    fun languages(): String = languageList

    @JvmStatic
    @Synchronized
    fun recognizeTsv(imagePath: String, language: String, psm: Int): String {
        val context = appContext ?: throw IllegalStateException("TesseractBridge is not initialised")
        val dataPath = File(context.filesDir, "tesseract").absolutePath
        val api = TessBaseAPI()
        var iterator: ResultIterator? = null
        try {
            if (!api.init(dataPath, language)) {
                throw IllegalStateException("Tesseract init failed for language $language")
            }
            api.pageSegMode = psm
            api.setImage(File(imagePath))
            api.getUTF8Text()
            val resultIterator = api.resultIterator
                ?: throw IllegalStateException("Tesseract returned no result iterator")
            iterator = resultIterator

            val wordLevel = TessBaseAPI.PageIteratorLevel.RIL_WORD
            val lineLevel = TessBaseAPI.PageIteratorLevel.RIL_TEXTLINE
            val builder = StringBuilder()
            var line = -1
            var word = 0
            resultIterator.begin()
            do {
                if (resultIterator.isAtBeginningOf(lineLevel)) line += 1
                val text = (resultIterator.getUTF8Text(wordLevel) ?: "")
                    .replace('\t', ' ')
                    .replace('\n', ' ')
                    .trim()
                val box = resultIterator.getBoundingBox(wordLevel)
                if (text.isNotEmpty() && box != null && box.size >= 4) {
                    val confidence = resultIterator.confidence(wordLevel)
                    builder.append("5\t1\t0\t0\t")
                        .append(if (line < 0) 0 else line).append('\t')
                        .append(word).append('\t')
                        .append(box[0]).append('\t')
                        .append(box[1]).append('\t')
                        .append(box[2] - box[0]).append('\t')
                        .append(box[3] - box[1]).append('\t')
                        .append(confidence).append('\t')
                        .append(text).append('\n')
                    word += 1
                }
            } while (resultIterator.next(wordLevel))
            return builder.toString()
        } finally {
            try {
                iterator?.delete()
            } catch (exc: Exception) {
                Log.w(TAG, "iterator delete failed", exc)
            }
            try {
                api.recycle()
            } catch (exc: Exception) {
                Log.w(TAG, "recycle failed", exc)
            }
        }
    }
}
