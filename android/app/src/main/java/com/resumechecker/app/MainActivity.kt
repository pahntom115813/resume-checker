package com.resumechecker.app

import android.Manifest
import android.annotation.SuppressLint
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Bundle
import android.provider.OpenableColumns
import android.webkit.JavascriptInterface
import android.webkit.WebChromeClient
import android.webkit.WebSettings
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.Toast
import androidx.activity.result.contract.ActivityResultContracts
import androidx.appcompat.app.AppCompatActivity
import androidx.core.content.ContextCompat
import androidx.core.content.FileProvider
import org.json.JSONObject
import java.io.File
import java.util.concurrent.Executors

class MainActivity : AppCompatActivity() {

    private lateinit var webView: WebView
    private val ioExecutor = Executors.newSingleThreadExecutor()
    private var pendingCameraFile: File? = null

    private val pickResumeLauncher = registerForActivityResult(
        ActivityResultContracts.OpenDocument()
    ) { uri: Uri? ->
        if (uri != null) handlePickedUri(uri, isJd = false)
    }

    private val pickJdLauncher = registerForActivityResult(
        ActivityResultContracts.OpenDocument()
    ) { uri: Uri? ->
        if (uri != null) handlePickedUri(uri, isJd = true)
    }

    private val takePictureLauncher = registerForActivityResult(
        ActivityResultContracts.TakePicture()
    ) { success: Boolean ->
        val photoFile = pendingCameraFile
        if (success && photoFile != null && photoFile.exists()) {
            notifyBusy("Running offline OCR on photo...")
            ioExecutor.execute {
                val bytes = photoFile.readBytes()
                val json = ResumeParser.parseBytes(this, "scanned_resume.jpg", bytes)
                photoFile.delete()
                sendToJs("window.onNativeFileParsed(${JSONObject.quote(json.toString())})")
            }
        } else {
            photoFile?.delete()
        }
    }

    private val cameraPermLauncher = registerForActivityResult(
        ActivityResultContracts.RequestPermission()
    ) { granted: Boolean ->
        if (granted) launchCamera()
        else Toast.makeText(this, "Camera permission is needed to scan a printed resume.", Toast.LENGTH_SHORT).show()
    }

    @SuppressLint("SetJavaScriptEnabled")
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        webView = WebView(this).apply {
            settings.javaScriptEnabled = true
            settings.domStorageEnabled = true
            settings.allowFileAccess = true
            settings.cacheMode = WebSettings.LOAD_NO_CACHE
            settings.mixedContentMode = WebSettings.MIXED_CONTENT_NEVER_ALLOW
            webViewClient = WebViewClient()
            webChromeClient = WebChromeClient()
            addJavascriptInterface(WebBridge(), "AndroidBridge")
        }
        setContentView(webView)
        webView.loadUrl("file:///android_asset/index.html")
    }

    private fun handlePickedUri(uri: Uri, isJd: Boolean) {
        val displayName = queryDisplayName(uri) ?: "resume.txt"
        notifyBusy("Parsing $displayName locally...")
        ioExecutor.execute {
            val json = try {
                val bytes = contentResolver.openInputStream(uri)?.use { it.readBytes() } ?: ByteArray(0)
                ResumeParser.parseBytes(this, displayName, bytes)
            } catch (e: Exception) {
                JSONObject()
                    .put("text", "")
                    .put("filename", displayName)
                    .put("error", "Could not open file: ${e.message}")
            }
            val fn = if (isJd) "window.onNativeJdParsed" else "window.onNativeFileParsed"
            sendToJs("$fn(${JSONObject.quote(json.toString())})")
        }
    }

    private fun queryDisplayName(uri: Uri): String? {
        contentResolver.query(uri, arrayOf(OpenableColumns.DISPLAY_NAME), null, null, null)?.use { cursor ->
            if (cursor.moveToFirst()) {
                val idx = cursor.getColumnIndex(OpenableColumns.DISPLAY_NAME)
                if (idx >= 0) return cursor.getString(idx)
            }
        }
        return uri.lastPathSegment?.substringAfterLast('/')
    }

    private fun launchCamera() {
        val dir = File(cacheDir, "camera").apply { mkdirs() }
        val file = File(dir, "scan_${System.currentTimeMillis()}.jpg")
        pendingCameraFile = file
        val uri = FileProvider.getUriForFile(this, "$packageName.fileprovider", file)
        takePictureLauncher.launch(uri)
    }

    private fun notifyBusy(msg: String) {
        sendToJs("window.onNativeBusy(${JSONObject.quote(msg)})")
    }

    private fun sendToJs(js: String) {
        runOnUiThread { webView.evaluateJavascript(js, null) }
    }

    override fun onDestroy() {
        ioExecutor.shutdownNow()
        super.onDestroy()
    }

    inner class WebBridge {
        @JavascriptInterface
        fun pickResumeFile() {
            runOnUiThread { pickResumeLauncher.launch(arrayOf("*/*")) }
        }

        @JavascriptInterface
        fun pickJdFile() {
            runOnUiThread { pickJdLauncher.launch(arrayOf("*/*")) }
        }

        @JavascriptInterface
        fun scanFromCamera() {
            runOnUiThread {
                if (ContextCompat.checkSelfPermission(this@MainActivity, Manifest.permission.CAMERA) == PackageManager.PERMISSION_GRANTED) {
                    launchCamera()
                } else {
                    cameraPermLauncher.launch(Manifest.permission.CAMERA)
                }
            }
        }

        @JavascriptInterface
        fun shareReport(filename: String, mimeType: String, content: String) {
            runOnUiThread {
                try {
                    val dir = File(cacheDir, "reports").apply { mkdirs() }
                    val outFile = File(dir, filename.replace(Regex("[^a-zA-Z0-9._-]"), "_"))
                    outFile.writeText(content, Charsets.UTF_8)
                    val uri = FileProvider.getUriForFile(this@MainActivity, "$packageName.fileprovider", outFile)
                    val intent = Intent(Intent.ACTION_SEND).apply {
                        type = mimeType
                        putExtra(Intent.EXTRA_STREAM, uri)
                        putExtra(Intent.EXTRA_SUBJECT, "Resume Checker Report")
                        addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
                    }
                    startActivity(Intent.createChooser(intent, "Share or save report"))
                } catch (e: Exception) {
                    Toast.makeText(this@MainActivity, "Export failed: ${e.message}", Toast.LENGTH_SHORT).show()
                }
            }
        }
    }
}
