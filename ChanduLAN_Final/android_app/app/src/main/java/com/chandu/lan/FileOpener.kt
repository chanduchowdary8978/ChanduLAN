package com.chandu.lan

import android.content.ActivityNotFoundException
import android.content.Context
import android.content.Intent
import android.webkit.MimeTypeMap
import androidx.core.content.FileProvider
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.io.File
import java.net.HttpURLConnection
import java.net.URL
import java.security.MessageDigest

object FileOpener {
    suspend fun downloadAndOpen(context: Context, url: String, token: String, originalName: String) {
        val file = withContext(Dispatchers.IO) {
            val folder = File(context.cacheDir, "opened_files").apply { mkdirs() }
            val safeName = originalName.substringAfterLast('/').substringAfterLast('\\').replace(Regex("[^A-Za-z0-9._ -]"), "_")
            val key = MessageDigest.getInstance("SHA-256").digest(url.toByteArray()).joinToString("") { "%02x".format(it) }
            val output = File(folder, "${key}_$safeName")
            val fresh = output.exists() && output.length() > 0 && System.currentTimeMillis() - output.lastModified() < 300000L
            if (fresh) return@withContext output
            val temp = File(folder, "${key}_download.tmp")
            val connection = URL(url).openConnection() as HttpURLConnection
            try {
                connection.connectTimeout = 5000
                connection.readTimeout = 30000
                connection.setRequestProperty("Authorization", "Bearer $token")
                connection.setRequestProperty("Connection", "keep-alive")
                val code = connection.responseCode
                check(code in 200..299) { "Download failed: HTTP $code" }
                connection.inputStream.use { input -> temp.outputStream().buffered(65536).use { out -> input.copyTo(out, 65536) } }
                check(temp.exists() && temp.length() > 0) { "Downloaded file is empty" }
                if (output.exists()) output.delete()
                check(temp.renameTo(output)) { "Could not save downloaded file" }
                output
            } catch (e: Exception) {
                temp.delete()
                throw e
            } finally {
                connection.disconnect()
            }
        }
        val extension = file.name.substringAfterLast('.', "").lowercase()
        val mime = MimeTypeMap.getSingleton().getMimeTypeFromExtension(extension) ?: when (extension) {
            "md" -> "text/markdown"
            "tex", "txt", "log" -> "text/plain"
            "csv" -> "text/csv"
            "json" -> "application/json"
            "docx" -> "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
            "xlsx" -> "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            "pptx" -> "application/vnd.openxmlformats-officedocument.presentationml.presentation"
            else -> "*/*"
        }
        val uri = FileProvider.getUriForFile(context, "${context.packageName}.fileprovider", file)
        val intent = Intent(Intent.ACTION_VIEW).apply {
            setDataAndType(uri, mime)
            addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
        }
        try {
            context.startActivity(intent)
        } catch (e: ActivityNotFoundException) {
            throw IllegalStateException("No compatible app installed for .$extension files")
        }
    }
}
