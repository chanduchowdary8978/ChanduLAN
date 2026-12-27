package com.chandu.lan

import android.content.*
import android.net.Uri
import android.provider.DocumentsContract as Docs
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import java.net.HttpURLConnection
import java.net.URL
import kotlinx.coroutines.*
import org.json.*
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

/** Transfer manager for resumable downloads into a user-selected folder. */
object Downloads {
    data class Task(
        val name: String,
        val url: String,
        val base: String,
        val file: String,
        val done: Long = 0,
        val total: Long = -1,
        val speed: Long = 0,
        val status: String = "paused",
        val tokenKey: String = "",
        val validator: String = ""
    )

    private enum class Filter(val label: String) {
        ALL("All"), ACTIVE("Active"), PAUSED("Paused"), COMPLETED("Completed"), FAILED("Failed")
    }

    private val tasks = mutableStateListOf<Task>()
    private val jobs = HashMap<String, Job>()
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.Main)
    private var loaded = false

    private fun prefs(c: Context) = c.getSharedPreferences("downloads", Context.MODE_PRIVATE)
    fun folder(c: Context): Uri? = prefs(c).getString("folder", null)?.let(Uri::parse)

    private fun load(c: Context) {
        if (loaded) return
        loaded = true
        val a = JSONArray(prefs(c).getString("tasks", "[]"))
        for (i in 0 until a.length()) {
            val item = a.getJSONObject(i)
            val oldStatus = item.optString("status", "paused")
            tasks.add(
                Task(
                    item.getString("name"), item.getString("url"), item.getString("base"),
                    item.getString("file"), item.optLong("done", 0), item.optLong("total", -1),
                    0, if (oldStatus == "active") "paused" else oldStatus,
                    item.optString("tokenKey", ""), item.optString("validator", "")
                )
            )
        }
        save(c)
    }

    private fun save(c: Context) {
        val array = JSONArray()
        tasks.forEach { task ->
            array.put(
                JSONObject()
                    .put("name", task.name).put("url", task.url).put("base", task.base)
                    .put("file", task.file).put("done", task.done).put("total", task.total)
                    .put("status", task.status).put("tokenKey", task.tokenKey)
                    .put("validator", task.validator)
            )
        }
        prefs(c).edit().putString("tasks", array.toString()).apply()
    }

    private fun update(file: String, change: (Task) -> Task) {
        val index = tasks.indexOfFirst { it.file == file }
        if (index >= 0) tasks[index] = change(tasks[index])
    }

    fun add(context: Context, name: String, url: String, base: String, tokenKey: String) {
        val c = context.applicationContext
        load(c)
        try {
            val tree = folder(c) ?: error("Choose a download folder first")
            val parent = Docs.buildDocumentUriUsingTree(tree, Docs.getTreeDocumentId(tree))
            val file = Docs.createDocument(c.contentResolver, parent, "application/octet-stream", name)
                ?: error("Could not create the destination file")
            val task = Task(name, url, base, file.toString(), tokenKey = tokenKey)
            tasks.add(0, task)
            save(c)
            start(c, task.file)
        } catch (x: Exception) {
            android.widget.Toast.makeText(c, x.message ?: "Cannot create download file", android.widget.Toast.LENGTH_LONG).show()
        }
    }

    private fun start(c: Context, file: String) {
        if (jobs[file]?.isActive == true) return
        val intent = Intent(c, TransferService::class.java).apply {
            action = TransferService.ACTION_START
            putExtra(TransferService.EXTRA_FILE, file)
        }
        if (android.os.Build.VERSION.SDK_INT >= 26) c.startForegroundService(intent) else c.startService(intent)
    }

    internal fun startLocal(c: Context, file: String) {
        load(c)
        if (jobs[file]?.isActive == true) return
        val task = tasks.firstOrNull { it.file == file } ?: return
        update(file) { it.copy(status = "active", speed = 0) }
        save(c)
        jobs[file] = scope.launch {
            try {
                withContext(Dispatchers.IO) { transfer(c, task) }
                update(file) { it.copy(status = "complete", speed = 0) }
            } catch (x: CancellationException) {
                throw x
            } catch (x: Exception) {
                update(file) { it.copy(status = "failed: ${x.message ?: "Unknown error"}", speed = 0) }
            } finally {
                jobs.remove(file)
                save(c)
            }
        }
    }

    internal fun activeTasks(): List<Task> = tasks.filter { it.status == "active" }
    internal fun pausedTasks(): List<Task> = tasks.filter { it.status == "paused" || it.status.startsWith("failed:") }

    internal fun pauseAll(c: Context) {
        tasks.filter { it.status == "active" }.map { it.file }.forEach { file ->
            jobs.remove(file)?.cancel()
            update(file) { it.copy(status = "paused", speed = 0) }
        }
        save(c)
    }

    internal fun resumeAll(c: Context) {
        load(c)
        tasks.filter { it.status == "paused" || it.status.startsWith("failed:") }
            .map { it.file }.forEach { startLocal(c, it) }
    }

    internal fun cancelAll(c: Context) {
        val active = tasks.filter { it.status == "active" }.map { it.file }
        active.forEach { file -> jobs.remove(file)?.cancel() }
        tasks.filter { it.status != "complete" }.toList().forEach { task ->
            runCatching { Docs.deleteDocument(c.contentResolver, Uri.parse(task.file)) }
            tasks.removeAll { it.file == task.file }
        }
        save(c)
    }

    private suspend fun transfer(c: Context, task: Task) = coroutineScope {
        val uri = Uri.parse(task.file)
        var have = c.contentResolver.openFileDescriptor(uri, "r")!!.use { it.statSize }.coerceAtLeast(0)
        val isZip = task.url.contains("/zip?")
        if (isZip) have = 0
        if (have > 0 && task.validator.isBlank()) have = 0

        val http = URL(task.url).openConnection() as HttpURLConnection
        try {
            http.connectTimeout = 10000
            http.readTimeout = 30000
            val lanPrefs = c.getSharedPreferences("lan", Context.MODE_PRIVATE)
            val key = task.tokenKey.takeIf { it.isNotBlank() } ?: "token@${task.base}"
            val token = lanPrefs.getString(key, "").orEmpty()
            check(token.isNotBlank()) { "Server login expired. Reconnect, then retry." }
            http.setRequestProperty("Authorization", "Bearer $token")
            if (have > 0) {
                http.setRequestProperty("Range", "bytes=$have-")
                http.setRequestProperty("If-Range", task.validator)
            }

            val code = http.responseCode
            if (code == 416 && have == task.total) return@coroutineScope
            check(code == 200 || code == 206) { "HTTP $code" }
            if (code == 206) {
                val contentRange = http.getHeaderField("Content-Range") ?: ""
                val match = Regex("""bytes (\d+)-(\d+)/(\d+)""").matchEntire(contentRange)
                    ?: error("Server returned an invalid Content-Range")
                check(match.groupValues[1].toLong() == have) { "Resume offset mismatch; retry the download" }
            } else {
                have = 0
            }

            val validator = http.getHeaderField("ETag") ?: http.getHeaderField("Last-Modified") ?: ""
            val rangeTotal = if (code == 206) {
                Regex("""bytes \d+-\d+/(\d+)""").matchEntire(http.getHeaderField("Content-Range") ?: "")
                    ?.groupValues?.get(1)?.toLongOrNull()
            } else null
            val length = http.contentLengthLong
            val total = rangeTotal ?: if (length < 0) -1 else have + length

            withContext(Dispatchers.Main) {
                update(task.file) { it.copy(done = have, total = total, validator = validator, speed = 0) }
                save(c)
            }

            val startedAt = System.currentTimeMillis()
            var received = 0L
            var lastUiUpdate = startedAt
            var lastPersist = startedAt
            c.contentResolver.openOutputStream(uri, if (have > 0) "wa" else "wt")!!.use { output ->
                http.inputStream.use { input ->
                    val buffer = ByteArray(65536)
                    while (true) {
                        ensureActive()
                        val count = input.read(buffer)
                        if (count < 0) break
                        output.write(buffer, 0, count)
                        received += count
                        val now = System.currentTimeMillis()
                        if (now - lastUiUpdate >= 400) {
                            lastUiUpdate = now
                            val currentDone = have + received
                            val speed = received * 1000 / (now - startedAt).coerceAtLeast(1)
                            withContext(Dispatchers.Main) {
                                update(task.file) { it.copy(done = currentDone, total = total, speed = speed) }
                            }
                        }
                        if (now - lastPersist >= 1500) {
                            lastPersist = now
                            withContext(Dispatchers.Main) {
                                update(task.file) { it.copy(done = have + received, total = total) }
                                save(c)
                            }
                        }
                    }
                }
            }
            check(total < 0 || have + received == total) { "Incomplete download; resume to continue" }
            withContext(Dispatchers.Main) {
                update(task.file) { it.copy(done = have + received, total = total, speed = 0) }
                save(c)
            }
        } finally {
            http.disconnect()
        }
    }

    private fun pause(c: Context, file: String) {
        val job = jobs.remove(file)
        update(file) { it.copy(status = "paused", speed = 0) }
        save(c)
        job?.cancel()
    }

    private fun remove(c: Context, task: Task) {
        jobs.remove(task.file)?.cancel()
        if (task.status != "complete") {
            runCatching { Docs.deleteDocument(c.contentResolver, Uri.parse(task.file)) }
        }
        tasks.removeAll { it.file == task.file }
        save(c)
    }

    private fun clearCompleted(c: Context) {
        tasks.removeAll { it.status == "complete" }
        save(c)
    }

    private fun statusLabel(status: String): String = when {
        status == "active" -> "Downloading"
        status == "paused" -> "Paused"
        status == "complete" -> "Completed"
        status.startsWith("failed:") -> "Failed"
        else -> status.replaceFirstChar { it.uppercase() }
    }

    @Composable
    fun Panel(api: Api?) {
        val context = LocalContext.current.applicationContext
        var expanded by remember { mutableStateOf(false) }
        var filter by remember { mutableStateOf(Filter.ALL) }
        var remoteHistory by remember { mutableStateOf<List<JSONObject>>(emptyList()) }
        var remoteStats by remember { mutableStateOf<JSONObject?>(null) }
        var remoteError by remember { mutableStateOf("") }
        var remotePeriod by remember { mutableStateOf("all") }
        var refreshKey by remember { mutableIntStateOf(0) }
        LaunchedEffect(Unit) { load(context) }
        LaunchedEffect(api?.base, api?.token, refreshKey, remotePeriod) {
            val connected = api
            if (connected != null) {
                try {
                    val result = withContext(Dispatchers.IO) {
                        val history = JSONArray(connected.request(connected.url("history", "limit" to "200", "period" to remotePeriod)))
                        val stats = JSONObject(connected.request(connected.url("stats", "period" to remotePeriod)))
                        Pair(List(history.length()) { history.getJSONObject(it) }, stats)
                    }
                    remoteHistory = result.first
                    remoteStats = result.second
                    remoteError = ""
                } catch (x: Exception) {
                    remoteError = x.message ?: "Could not sync server history"
                }
            } else {
                remoteHistory = emptyList()
                remoteStats = null
                remoteError = "Connect to a ChanduLAN server to view synchronized history."
            }
        }

        val activeCount = tasks.count { it.status == "active" }
        val completedCount = tasks.count { it.status == "complete" }
        val failedCount = tasks.count { it.status.startsWith("failed:") }
        val totalDownloaded = tasks.sumOf { it.done }
        val completedBytes = tasks.filter { it.status == "complete" }.sumOf { it.total.coerceAtLeast(it.done) }
        val visibleTasks = when (filter) {
            Filter.ALL -> tasks.toList()
            Filter.ACTIVE -> tasks.filter { it.status == "active" }
            Filter.PAUSED -> tasks.filter { it.status == "paused" }
            Filter.COMPLETED -> tasks.filter { it.status == "complete" }
            Filter.FAILED -> tasks.filter { it.status.startsWith("failed:") }
        }

        Column(Modifier.fillMaxWidth()) {
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                TextButton({
                    expanded = !expanded
                    if (expanded) load(context)
                }) {
                    Text("Transfers (${tasks.size})  •  $activeCount active")
                }
                TextButton({
                    val picker = Unit
                    expanded = true
                    filter = Filter.ALL
                }) { Text(if (expanded) "Hide" else "Manage") }
            }
            if (expanded) {
                Card(Modifier.fillMaxWidth().padding(vertical = 6.dp)) {
                    Column(Modifier.fillMaxWidth().padding(12.dp)) {
                        Text("Transfer statistics", style = MaterialTheme.typography.titleSmall)
                        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                            Column { Text("${tasks.size}", style = MaterialTheme.typography.titleLarge); Text("Total tasks", style = MaterialTheme.typography.labelSmall) }
                            Column { Text("$completedCount", style = MaterialTheme.typography.titleLarge); Text("Completed", style = MaterialTheme.typography.labelSmall) }
                            Column { Text("$failedCount", style = MaterialTheme.typography.titleLarge); Text("Failed", style = MaterialTheme.typography.labelSmall) }
                        }
                        Text("Downloaded: ${ByteFormat.format(totalDownloaded)}", style = MaterialTheme.typography.bodySmall)
                        Text("Completed data: ${ByteFormat.format(completedBytes)}", style = MaterialTheme.typography.bodySmall)
                        HorizontalDivider(Modifier.padding(vertical = 8.dp))
                        Text("Server-wide history (this paired device)", style = MaterialTheme.typography.titleSmall)
                        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                            listOf("all" to "All", "day" to "Today", "week" to "7 days", "month" to "30 days").forEach { (value, label) ->
                                FilterChip(selected = remotePeriod == value, onClick = { remotePeriod = value }, label = { Text(label) })
                            }
                        }
                        TextButton(onClick = { refreshKey++ }, enabled = api != null) { Text("Sync history") }
                        remoteStats?.let { stats ->
                            val bytes = stats.optLong("bytes", 0)
                            Text("${stats.optInt("total")} transfers • ${stats.optInt("completed")} completed • ${stats.optInt("failed")} failed/interrupted")
                            Text("Downloaded to this device: ${ByteFormat.format(stats.optLong("download_bytes", bytes))}")
                            Text("Uploaded from this device: ${ByteFormat.format(stats.optLong("upload_bytes", 0))}")
                            Text("Total server-recorded data: ${ByteFormat.format(bytes)}")
                            Text("Average completed speed: ${ByteFormat.format(stats.optLong("avg_speed"))}/s", style = MaterialTheme.typography.bodySmall)
                        }
                        if (remoteError.isNotBlank()) Text(remoteError, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.error)
                        if (remoteHistory.isEmpty() && remoteError.isBlank()) Text("No server transfer history yet.", style = MaterialTheme.typography.bodySmall)
                        val daily = remoteStats?.optJSONArray("daily")
                        if (daily != null && daily.length() > 0) {
                            Text("Daily activity", style = MaterialTheme.typography.titleSmall)
                            for (i in 0 until minOf(daily.length(), 7)) {
                                val day = daily.getJSONObject(i)
                                Text("${day.optString("day")} • ${day.optInt("transfers")} transfers • ${ByteFormat.format(day.optLong("bytes"))}",
                                    style = MaterialTheme.typography.bodySmall)
                            }
                        }
                        remoteHistory.forEach { item ->
                            val started = item.optDouble("started", 0.0).toLong() * 1000
                            val date = if (started > 0) SimpleDateFormat("dd MMM yyyy, HH:mm", Locale.getDefault()).format(Date(started)) else "-"
                            val fileName = item.optString("file", "Unknown file")
                            val status = item.optString("status", "unknown")
                            Text(fileName, style = MaterialTheme.typography.bodyMedium, maxLines = 1)
                            Text("$date • ${item.optString("direction", "download")} • ${ByteFormat.format(item.optLong("transferred", 0))} • $status",
                                style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                            HorizontalDivider()
                        }
                    }
                }
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                    TextButton({ clearCompleted(context) }, enabled = completedCount > 0) { Text("Clear completed ($completedCount)") }
                    Text("Folder: ${if (folder(context) == null) "Not selected" else "Selected"}",
                        modifier = Modifier.padding(top = 12.dp), style = MaterialTheme.typography.labelSmall)
                }
                val launcher = rememberLauncherForActivityResult(ActivityResultContracts.OpenDocumentTree()) { uri ->
                    if (uri != null) {
                        context.contentResolver.takePersistableUriPermission(
                            uri, Intent.FLAG_GRANT_READ_URI_PERMISSION or Intent.FLAG_GRANT_WRITE_URI_PERMISSION
                        )
                        prefs(context).edit().putString("folder", uri.toString()).apply()
                    }
                }
                TextButton({ launcher.launch(null) }) { Text("Choose download folder") }
                Row(Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(2.dp)) {
                    Filter.values().forEach { option ->
                        FilterChip(
                            selected = filter == option,
                            onClick = { filter = option },
                            label = { Text(option.label) }
                        )
                    }
                }
                if (visibleTasks.isEmpty()) {
                    Text("No ${filter.label.lowercase()} transfers.", modifier = Modifier.padding(12.dp), color = MaterialTheme.colorScheme.onSurfaceVariant)
                } else {
                    Column(Modifier.heightIn(max = 360.dp).verticalScroll(rememberScrollState())) {
                        visibleTasks.forEach { task ->
                            val percent = if (task.total > 0) {
                                (task.done * 100 / task.total).coerceIn(0, 100).toInt()
                            } else -1
                            val statusText = statusLabel(task.status)
                            Card(Modifier.fillMaxWidth().padding(vertical = 4.dp)) {
                                Column(Modifier.fillMaxWidth().padding(12.dp)) {
                                    Text(task.name, style = MaterialTheme.typography.titleSmall, maxLines = 2)
                                    Text(statusText, style = MaterialTheme.typography.labelMedium,
                                        color = when {
                                            task.status == "complete" -> MaterialTheme.colorScheme.primary
                                            task.status.startsWith("failed:") -> MaterialTheme.colorScheme.error
                                            else -> MaterialTheme.colorScheme.onSurfaceVariant
                                        })
                                    if (task.status == "active" || task.done > 0 || task.total > 0) {
                                        LinearProgressIndicator(
                                            progress = if (task.total > 0) (task.done.toFloat() / task.total).coerceIn(0f, 1f) else 0f,
                                            modifier = Modifier.fillMaxWidth().padding(vertical = 6.dp)
                                        )
                                    }
                                    val sizeText = if (task.total > 0) {
                                        "${ByteFormat.format(task.done)} / ${ByteFormat.format(task.total)}"
                                    } else ByteFormat.format(task.done)
                                    val speedText = if (task.status == "active") " • ${ByteFormat.format(task.speed)}/s" else ""
                                    val etaText = if (task.speed > 0 && task.total > task.done) {
                                        val seconds = (task.total - task.done) / task.speed
                                        " • ${seconds}s left"
                                    } else ""
                                    Text((if (percent >= 0) "$percent% • " else "") + sizeText + speedText + etaText,
                                        style = MaterialTheme.typography.bodySmall)
                                    if (task.status.startsWith("failed:")) {
                                        Text(task.status.removePrefix("failed:").trim(), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.error)
                                    }
                                    Row(horizontalArrangement = Arrangement.End, modifier = Modifier.fillMaxWidth()) {
                                        if (task.status == "active") {
                                            TextButton({ pause(context, task.file) }) { Text("Pause") }
                                        } else if (task.status != "complete") {
                                            TextButton({ start(context, task.file) }) { Text(if (task.status.startsWith("failed:")) "Retry" else "Resume") }
                                        }
                                        TextButton({ remove(context, task) }) {
                                            Text(if (task.status == "complete") "Remove history" else "Cancel")
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
                Text("Downloads run while ChanduLAN is open. ZIP downloads restart from zero after interruption.",
                    style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
        }
    }
}

