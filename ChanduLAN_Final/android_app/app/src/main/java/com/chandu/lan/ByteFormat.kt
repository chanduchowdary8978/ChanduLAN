package com.chandu.lan

import java.util.Locale

/** Consistent IEC-style human-readable byte formatting across the Android UI. */
object ByteFormat {
    fun format(bytes: Long): String {
        if (bytes < 0L) return "—"
        if (bytes < 1024L) return "$bytes B"
        val units = arrayOf("KB", "MB", "GB", "TB", "PB")
        var value = bytes.toDouble()
        var unit = -1
        do {
            value /= 1024.0
            unit++
        } while (value >= 1024.0 && unit < units.lastIndex)
        val rounded = String.format(Locale.US, "%.2f", value).trimEnd('0').trimEnd('.')
        return "$rounded ${units[unit]}"
    }
}
