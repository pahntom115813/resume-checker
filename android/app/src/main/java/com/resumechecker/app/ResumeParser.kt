package com.resumechecker.app

import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.pdf.PdfRenderer
import android.os.ParcelFileDescriptor
import android.util.Xml
import com.google.mlkit.vision.common.InputImage
import com.google.mlkit.vision.text.TextRecognition
import com.google.mlkit.vision.text.latin.TextRecognizerOptions
import com.tom_roush.pdfbox.android.PDFBoxResourceLoader
import com.tom_roush.pdfbox.pdmodel.PDDocument
import com.tom_roush.pdfbox.text.PDFTextStripper
import org.json.JSONArray
import org.json.JSONObject
import org.xmlpull.v1.XmlPullParser
import java.io.ByteArrayInputStream
import java.io.File
import java.io.FileOutputStream
import java.nio.charset.Charset
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit
import java.util.zip.ZipInputStream

object ResumeParser {

    private val IMAGE_EXTS = setOf("png", "jpg", "jpeg", "webp", "bmp", "tif", "tiff")
    @Volatile private var pdfBoxInitialized = false

    fun parseBytes(context: Context, filename: String, data: ByteArray): JSONObject {
        val ext = filename.substringAfterLast('.', "").lowercase()
        val result = JSONObject()
            .put("text", "")
            .put("filename", filename)
            .put("fileType", if (ext.isEmpty()) "unknown" else ext)
            .put("sizeBytes", data.size)
            .put("pageCount", 1)
            .put("usedOcr", false)
            .put("hasTables", false)
            .put("hasImages", false)
            .put("hasHeaderFooterText", false)
            .put("hasMultiColumn", false)
            .put("warnings", JSONArray())
            .put("error", "")

        if (data.isEmpty()) {
            return result.put("error", "The selected file is empty.")
        }

        val warnings = result.getJSONArray("warnings")

        try {
            when (ext) {
                "pdf" -> parsePdf(context, data, result, warnings)
                "docx" -> parseDocx(data, result, warnings)
                "odt" -> parseOdt(data, result)
                "pptx" -> parsePptx(data, result, warnings)
                "doc" -> parseDocFallback(data, result, warnings)
                "rtf" -> result.put("text", stripRtf(decodeText(data)))
                "html", "htm" -> parseHtml(data, result)
                "md", "markdown" -> result.put("text", stripMarkdown(decodeText(data)))
                "csv", "tsv" -> {
                    result.put("hasTables", true)
                    result.put("text", parseDelimited(decodeText(data), if (ext == "tsv") '\t' else ','))
                }
                "json" -> result.put("text", parseJson(decodeText(data)))
                "xml" -> result.put("text", parseXmlText(data))
                "txt", "text" -> result.put("text", decodeText(data))
                in IMAGE_EXTS -> parseImage(data, result, warnings)
                else -> {
                    val decoded = decodeText(data)
                    val sample = decoded.take(1500)
                    val printable = sample.count { it.isLetterOrDigit() || it.isWhitespace() || it in ".,;:!?@#()-_/+&*[]{}'\"|\\" }
                    if (sample.isNotEmpty() && printable.toDouble() / sample.length > 0.88 && decoded.trim().length >= 20) {
                        result.put("text", decoded)
                        warnings.put("Unknown extension '.$ext' - read as plain text.")
                    } else {
                        result.put("error", "Unsupported file type '.$ext'. Try PDF, DOCX, TXT, RTF, ODT, PPTX, HTML, MD, CSV, JSON, XML, or an image.")
                    }
                }
            }
        } catch (e: Exception) {
            result.put("error", "Could not parse $filename: ${e.message ?: e.javaClass.simpleName}")
        }

        result.put("text", cleanText(result.optString("text", "")))
        return result
    }

    private fun parsePdf(context: Context, data: ByteArray, result: JSONObject, warnings: JSONArray) {
        if (!pdfBoxInitialized) {
            PDFBoxResourceLoader.init(context.applicationContext)
            pdfBoxInitialized = true
        }
        var extracted = ""
        var pages = 1
        try {
            PDDocument.load(ByteArrayInputStream(data)).use { doc ->
                pages = doc.numberOfPages.coerceAtLeast(1)
                val stripper = PDFTextStripper()
                extracted = stripper.getText(doc) ?: ""
            }
        } catch (e: Exception) {
            warnings.put("PDF text layer failed (${e.message}); trying OCR.")
        }

        result.put("pageCount", pages)

        if (extracted.trim().length < 80) {
            val ocrText = ocrPdfPages(context, data, maxPages = 5)
            if (ocrText.trim().length > extracted.trim().length) {
                extracted = ocrText
                result.put("usedOcr", true)
                result.put("hasImages", true)
                warnings.put("This PDF looks scanned/image-based and was read with offline OCR. Export a text-based PDF for ATS compatibility.")
                if (pages > 5) warnings.put("OCR scanned the first 5 of $pages pages.")
            } else if (extracted.trim().length < 20) {
                result.put("error", "Could not extract text from this PDF.")
            }
        }
        result.put("text", extracted)
    }

    private fun ocrPdfPages(context: Context, data: ByteArray, maxPages: Int): String {
        val tempFile = File.createTempFile("scan_", ".pdf", context.cacheDir)
        val out = StringBuilder()
        try {
            FileOutputStream(tempFile).use { it.write(data) }
            ParcelFileDescriptor.open(tempFile, ParcelFileDescriptor.MODE_READ_ONLY).use { pfd ->
                PdfRenderer(pfd).use { renderer ->
                    val count = renderer.pageCount.coerceAtMost(maxPages)
                    for (i in 0 until count) {
                        renderer.openPage(i).use { page ->
                            val scale = 2
                            val w = (page.width * scale).coerceAtMost(2200)
                            val h = (page.height * scale).coerceAtMost(2800)
                            val bmp = Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888)
                            bmp.eraseColor(android.graphics.Color.WHITE)
                            page.render(bmp, null, null, PdfRenderer.Page.RENDER_MODE_FOR_DISPLAY)
                            val txt = runMlKitOcr(bmp)
                            bmp.recycle()
                            if (txt.isNotBlank()) {
                                if (out.isNotEmpty()) out.append("\n\n")
                                out.append(txt)
                            }
                        }
                    }
                }
            }
        } finally {
            tempFile.delete()
        }
        return out.toString()
    }

    private fun parseImage(data: ByteArray, result: JSONObject, warnings: JSONArray) {
        result.put("hasImages", true)
        val bmp = BitmapFactory.decodeByteArray(data, 0, data.size)
            ?: run {
                result.put("error", "Could not decode image file.")
                return
            }
        if (bmp.width < 500 || bmp.height < 500) {
            warnings.put("Low image resolution (${bmp.width}x${bmp.height}). Clearer photos improve OCR accuracy.")
        }
        val text = runMlKitOcr(bmp)
        bmp.recycle()
        result.put("usedOcr", true)
        result.put("text", text)
        warnings.put("Image resume parsed with offline OCR. Most ATS portals reject image files; apply with a text-based PDF or DOCX.")
        if (text.isBlank()) result.put("error", "OCR did not detect readable text in this image.")
    }

    fun runMlKitOcr(bitmap: Bitmap): String {
        val recognizer = TextRecognition.getClient(TextRecognizerOptions.DEFAULT_OPTIONS)
        val image = InputImage.fromBitmap(bitmap, 0)
        val latch = CountDownLatch(1)
        var resultText = ""
        recognizer.process(image)
            .addOnSuccessListener { visionText ->
                resultText = visionText.text ?: ""
                latch.countDown()
            }
            .addOnFailureListener {
                latch.countDown()
            }
        latch.await(25, TimeUnit.SECONDS)
        recognizer.close()
        return resultText
    }

    private fun parseDocx(data: ByteArray, result: JSONObject, warnings: JSONArray) {
        val bodyParts = mutableListOf<String>()
        val hfParts = mutableListOf<String>()
        var hasTables = false
        var hasImages = false
        var hasTextBox = false

        ZipInputStream(ByteArrayInputStream(data)).use { zis ->
            var entry = zis.nextEntry
            while (entry != null) {
                val name = entry.name
                when {
                    name.startsWith("word/media/") -> hasImages = true
                    name == "word/document.xml" -> {
                        val bytes = zis.readBytes()
                        val xmlStr = String(bytes, Charsets.UTF_8)
                        if (xmlStr.contains("<w:tbl") || xmlStr.contains("<tbl")) hasTables = true
                        if (xmlStr.contains("txbxContent")) hasTextBox = true
                        bodyParts.addAll(extractParagraphsFromXml(bytes, setOf("p")))
                    }
                    (name.startsWith("word/header") || name.startsWith("word/footer")) && name.endsWith(".xml") -> {
                        hfParts.addAll(extractParagraphsFromXml(zis.readBytes(), setOf("p")))
                    }
                }
                entry = zis.nextEntry
            }
        }

        if (hfParts.isNotEmpty()) result.put("hasHeaderFooterText", true)
        if (hasTables) result.put("hasTables", true)
        if (hasImages) result.put("hasImages", true)
        if (hasTextBox) warnings.put("Text boxes detected in DOCX. Some ATS parsers ignore text boxes.")

        val combined = (hfParts + bodyParts).joinToString("\n")
        val words = combined.trim().split(Regex("\\s+")).count { it.isNotEmpty() }
        result.put("pageCount", ((words + 499) / 500).coerceAtLeast(1))
        result.put("text", combined)
    }

    private fun parseOdt(data: ByteArray, result: JSONObject) {
        val lines = mutableListOf<String>()
        var hasTables = false
        ZipInputStream(ByteArrayInputStream(data)).use { zis ->
            var entry = zis.nextEntry
            while (entry != null) {
                if (entry.name == "content.xml") {
                    val bytes = zis.readBytes()
                    if (String(bytes, Charsets.UTF_8).contains("table:table")) hasTables = true
                    lines.addAll(extractParagraphsFromXml(bytes, setOf("p", "h", "list-item")))
                }
                entry = zis.nextEntry
            }
        }
        result.put("hasTables", hasTables)
        result.put("text", lines.joinToString("\n"))
    }

    private fun parsePptx(data: ByteArray, result: JSONObject, warnings: JSONArray) {
        val slides = mutableListOf<Pair<Int, String>>()
        var hasTables = false
        var hasImages = false
        val slideRe = Regex("^ppt/slides/slide(\\d+)\\.xml$")

        ZipInputStream(ByteArrayInputStream(data)).use { zis ->
            var entry = zis.nextEntry
            while (entry != null) {
                val m = slideRe.matchEntire(entry.name)
                if (m != null) {
                    val idx = m.groupValues[1].toIntOrNull() ?: 0
                    val bytes = zis.readBytes()
                    if (String(bytes, Charsets.UTF_8).contains("a:tbl")) hasTables = true
                    val text = extractParagraphsFromXml(bytes, setOf("p")).joinToString("\n")
                    slides.add(idx to text)
                } else if (entry.name.startsWith("ppt/media/")) {
                    hasImages = true
                }
                entry = zis.nextEntry
            }
        }
        slides.sortBy { it.first }
        result.put("pageCount", slides.size.coerceAtLeast(1))
        result.put("hasTables", hasTables)
        result.put("hasImages", hasImages)
        result.put("text", slides.joinToString("\n\n") { it.second })
        warnings.put("PowerPoint (.pptx) resume detected. Export to a single-column PDF or DOCX when applying.")
    }

    private fun extractParagraphsFromXml(xmlBytes: ByteArray, blockTags: Set<String>): List<String> {
        val out = mutableListOf<String>()
        val parser = Xml.newPullParser()
        parser.setFeature(XmlPullParser.FEATURE_PROCESS_NAMESPACES, true)
        parser.setInput(ByteArrayInputStream(xmlBytes), "UTF-8")

        val buf = StringBuilder()
        var depth = 0
        var event = parser.eventType
        while (event != XmlPullParser.END_DOCUMENT) {
            when (event) {
                XmlPullParser.START_TAG -> {
                    if (parser.name in blockTags) {
                        depth++
                    }
                }
                XmlPullParser.TEXT -> {
                    if (depth > 0 && !parser.text.isNullOrEmpty()) {
                        buf.append(parser.text)
                    }
                }
                XmlPullParser.END_TAG -> {
                    if (parser.name in blockTags && depth > 0) {
                        depth--
                        if (depth == 0) {
                            val line = buf.toString().trim()
                            if (line.isNotEmpty()) out.add(line)
                            buf.clear()
                        } else {
                            buf.append(' ')
                        }
                    }
                }
            }
            event = parser.next()
        }
        return out
    }

    private fun parseDocFallback(data: ByteArray, result: JSONObject, warnings: JSONArray) {
        val ascii = Regex("[ -~\\r\\n\\t]{12,}").findAll(String(data, Charsets.ISO_8859_1))
            .map { it.value }
            .filter { s -> !s.contains("Microsoft Word") && !s.contains("Times New Roman") && !s.contains("Normal.dot") }
            .toList()
        result.put("text", ascii.joinToString("\n"))
        warnings.put("Legacy .doc read with best-effort extraction. Re-save as .docx or .pdf for better accuracy.")
    }

    private fun parseHtml(data: ByteArray, result: JSONObject) {
        val raw = decodeText(data)
        if (raw.contains("<table", ignoreCase = true)) result.put("hasTables", true)
        if (raw.contains("<img", ignoreCase = true)) result.put("hasImages", true)
        val noScripts = raw.replace(Regex("(?is)<(script|style|noscript).*?>.*?</\\1>"), "")
        val withBreaks = noScripts.replace(Regex("(?i)<br\\s*/?>|</p>|</div>|</li>|</h[1-6]>"), "\n")
        val stripped = withBreaks.replace(Regex("<[^>]+>"), " ")
            .replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">").replace("&nbsp;", " ")
        result.put("text", stripped)
    }

    private fun stripMarkdown(text: String): String {
        return text
            .replace(Regex("!\\[[^\\]]*]\\([^)]*\\)"), "")
            .replace(Regex("\\[([^\\]]+)]\\(([^)]+)\\)"), "$1 ($2)")
            .replace(Regex("(?m)^#{1,6}\\s*"), "")
            .replace(Regex("[*_`]{1,3}"), "")
    }

    private fun stripRtf(raw: String): String {
        return raw
            .replace(Regex("\\\\par\\b"), "\n")
            .replace(Regex("\\\\line\\b"), "\n")
            .replace(Regex("\\\\tab\\b"), " ")
            .replace(Regex("\\\\[a-zA-Z]+-?\\d* ?"), "")
            .replace("{", "")
            .replace("}", "")
    }

    private fun parseDelimited(raw: String, sep: Char): String {
        return raw.lines().mapNotNull { ln ->
            val cleaned = ln.split(sep).map { it.trim().trim('"') }.filter { it.isNotEmpty() }.joinToString(" - ")
            cleaned.ifEmpty { null }
        }.joinToString("\n")
    }

    private fun parseJson(raw: String): String {
        val out = mutableListOf<String>()
        fun walk(obj: Any?) {
            when (obj) {
                is JSONObject -> {
                    val keys = obj.keys()
                    while (keys.hasNext()) {
                        val k = keys.next()
                        val v = obj.opt(k)
                        val label = k.replace('_', ' ')
                        if (v is JSONObject || v is JSONArray) {
                            out.add("\n$label")
                            walk(v)
                        } else if (v != null && v != JSONObject.NULL) {
                            out.add("$label: $v")
                        }
                    }
                }
                is JSONArray -> {
                    for (i in 0 until obj.length()) {
                        val item = obj.opt(i)
                        if (item is JSONObject || item is JSONArray) walk(item)
                        else if (item != null && item != JSONObject.NULL) out.add("- $item")
                    }
                }
                null -> {}
                else -> out.add(obj.toString())
            }
        }
        walk(org.json.JSONTokener(raw).nextValue())
        return out.joinToString("\n")
    }

    private fun parseXmlText(data: ByteArray): String {
        val out = mutableListOf<String>()
        val parser = Xml.newPullParser()
        parser.setInput(ByteArrayInputStream(data), "UTF-8")
        var ev = parser.eventType
        while (ev != XmlPullParser.END_DOCUMENT) {
            if (ev == XmlPullParser.TEXT && !parser.text.isNullOrBlank()) {
                out.add(parser.text.trim())
            }
            ev = parser.next()
        }
        return out.joinToString("\n")
    }

    private fun decodeText(data: ByteArray): String {
        val charsets = listOf(Charsets.UTF_8, Charset.forName("windows-1252"), Charsets.ISO_8859_1)
        for (cs in charsets) {
            try {
                return String(data, cs).removePrefix("\uFEFF")
            } catch (_: Exception) {}
        }
        return String(data, Charsets.UTF_8)
    }

    private fun cleanText(text: String): String {
        return text
            .replace("\u0000", "")
            .replace("\r\n", "\n")
            .replace('\r', '\n')
            .replace(Regex("[\u200B\u200C\u200D\uFEFF]"), "")
            .replace(Regex("[ \\t]{2,}"), " ")
            .replace(Regex("\\n{3,}"), "\n\n")
            .trim()
    }
}
