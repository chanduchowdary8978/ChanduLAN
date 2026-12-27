package com.chandu.lan

import android.net.Uri
import java.net.HttpURLConnection
import java.net.URL
import org.json.JSONObject

class Api(val base: String, var token: String = "") {
    fun url(route: String, vararg query: Pair<String, String>): String {
        val b = Uri.parse("$base/api/v1/$route").buildUpon()
        query.forEach { b.appendQueryParameter(it.first, it.second) }
        return b.build().toString()
    }

    /** Blocking; call from Dispatchers.IO. */
    fun request(url: String, body: JSONObject? = null): String {
        val c = URL(url).openConnection() as HttpURLConnection
        try {
            c.connectTimeout = 5000
            c.readTimeout = 15000
            if (body != null) {
                c.requestMethod = "POST"
                c.doOutput = true
                c.setRequestProperty("Content-Type", "application/json; charset=utf-8")
            }
            if (token.isNotEmpty()) c.setRequestProperty("Authorization", "Bearer $token")
            if (body != null) {
                c.outputStream.use { it.write(body.toString().toByteArray(Charsets.UTF_8)) }
            }
            val code = c.responseCode
            val stream = if (code in 200..299) c.inputStream else c.errorStream
            val response = stream?.bufferedReader()?.use { it.readText() } ?: ""
            if (code in 200..299) return response
            val detail = try { JSONObject(response).optString("detail", response) } catch (_: Exception) { response }
            when (code) {
                401 -> error("Not authorized: $detail")
                429 -> error("Too many attempts: $detail")
                else -> error("HTTP $code: ${detail.ifBlank { "No server details" }}")
            }
        } finally {
            c.disconnect()
        }
    }
}
