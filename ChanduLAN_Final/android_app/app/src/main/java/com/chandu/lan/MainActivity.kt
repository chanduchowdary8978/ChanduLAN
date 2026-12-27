package com.chandu.lan

import android.app.DownloadManager
import android.content.Intent
import android.net.Uri
import android.os.*
import android.widget.Toast
import androidx.activity.ComponentActivity
import androidx.lifecycle.lifecycleScope
import androidx.activity.compose.BackHandler
import androidx.activity.compose.setContent
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.*
import org.json.*

data class Entry(val share: String, val path: String, val name: String, val dir: Boolean, val size: Long = -1)

private data class FileVisual(val icon: androidx.compose.ui.graphics.vector.ImageVector, val tint: Color)

private fun fileVisual(name: String, directory: Boolean): FileVisual {
    if (directory) return FileVisual(Icons.Outlined.Folder, Color(0xFFE5A000))
    return when (name.substringAfterLast('.', "").lowercase()) {
        "pdf" -> FileVisual(Icons.Outlined.PictureAsPdf, Color(0xFFE53935))
        "png", "jpg", "jpeg", "gif", "webp", "bmp", "svg", "heic" -> FileVisual(Icons.Outlined.Image, Color(0xFF43A047))
        "mp4", "mkv", "webm", "mov", "avi", "mpeg", "3gp" -> FileVisual(Icons.Outlined.Movie, Color(0xFF8E24AA))
        "mp3", "wav", "m4a", "aac", "flac", "ogg" -> FileVisual(Icons.Outlined.MusicNote, Color(0xFF00897B))
        "py" -> FileVisual(Icons.Outlined.Terminal, Color(0xFF3776AB))
        "c" -> FileVisual(Icons.Outlined.Memory, Color(0xFF1565C0))
        "h", "hpp" -> FileVisual(Icons.Outlined.DeveloperBoard, Color(0xFF0277BD))
        "cpp", "cc", "cxx" -> FileVisual(Icons.Outlined.Code, Color(0xFF00599C))
        "cs" -> FileVisual(Icons.Outlined.DataObject, Color(0xFF68217A))
        "java", "kt" -> FileVisual(Icons.Outlined.DataObject, Color(0xFFEF6C00))
        "js", "ts", "jsx", "tsx" -> FileVisual(Icons.Outlined.Javascript, Color(0xFFF9A825))
        "html", "htm", "css" -> FileVisual(Icons.Outlined.Web, Color(0xFF039BE5))
        "tex", "bib" -> FileVisual(Icons.Outlined.Functions, Color(0xFF00838F))
        "sql", "db", "sqlite" -> FileVisual(Icons.Outlined.Storage, Color(0xFF5E35B1))
        "json", "xml", "yaml", "yml", "toml" -> FileVisual(Icons.Outlined.DataObject, Color(0xFF546E7A))
        "doc", "docx", "odt", "rtf" -> FileVisual(Icons.Outlined.Description, Color(0xFF1565C0))
        "xls", "xlsx", "csv" -> FileVisual(Icons.Outlined.TableChart, Color(0xFF2E7D32))
        "ppt", "pptx" -> FileVisual(Icons.Outlined.Slideshow, Color(0xFFD84315))
        "zip", "rar", "7z", "tar", "gz" -> FileVisual(Icons.Outlined.Archive, Color(0xFF795548))
        "md", "txt", "log" -> FileVisual(Icons.Outlined.Article, Color(0xFF607D8B))
        "exe", "msi", "apk" -> FileVisual(Icons.Outlined.Apps, Color(0xFF455A64))
        else -> FileVisual(Icons.Outlined.InsertDriveFile, Color(0xFF78909C))
    }
}

class MainActivity : ComponentActivity() {
    override fun onCreate(state: Bundle?) {
        super.onCreate(state)
        setContent { App() }
    }

    private fun toast(text: String?) = Toast.makeText(this, text ?: "Failed", Toast.LENGTH_LONG).show()

    private fun openFile(api: Api, e: Entry) {
        lifecycleScope.launch {
            try {
                val url = api.url("download", "directory_id" to e.share, "path" to e.path)
                FileOpener.downloadAndOpen(this@MainActivity, url, api.token, e.name)
            } catch (x: Exception) { toast(x.message) }
        }
    }

    private fun isStreamable(name: String): Boolean =
        name.substringAfterLast('.', "").lowercase() in setOf(
            "mp4", "m4v", "mkv", "webm", "mov", "avi", "mpeg", "mpg", "3gp",
            "mp3", "m4a", "wav", "aac", "flac", "ogg"
        )

    private fun playStream(api: Api, e: Entry) {
        startActivity(
            Intent(this, PlayerActivity::class.java)
                .putExtra("url", api.url("stream", "directory_id" to e.share, "path" to e.path))
                .putExtra("token", api.token)
        )
    }

    private fun download(api: Api, e: Entry, tokenKey: String) {
        val name = if (e.dir) "${e.name}.zip" else e.name
        val route = if (e.dir) "zip" else "download"
        if (Downloads.folder(this) != null) {
            Downloads.add(this, name, api.url(route, "directory_id" to e.share, "path" to e.path), api.base, tokenKey)
            return
        }
        try {
            val request = DownloadManager.Request(Uri.parse(api.url(route, "directory_id" to e.share, "path" to e.path)))
                .addRequestHeader("Authorization", "Bearer ${api.token}")
                .setTitle(name)
                .setNotificationVisibility(DownloadManager.Request.VISIBILITY_VISIBLE_NOTIFY_COMPLETED)
                .setDestinationInExternalPublicDir(Environment.DIRECTORY_DOWNLOADS, "ChanduLAN/$name")
            getSystemService(DownloadManager::class.java).enqueue(request)
            toast("Download started")
        } catch (x: Exception) { toast(x.message) }
    }

    @Composable
    fun App() {
        val prefs = remember { getSharedPreferences("lan", MODE_PRIVATE) }
        val scope = rememberCoroutineScope()
        var host by remember { mutableStateOf(prefs.getString("host", "") ?: "") }
        var port by remember { mutableStateOf(prefs.getString("port", "8801") ?: "8801") }
        var password by remember { mutableStateOf("") }
        val discoveredServers = remember { mutableStateListOf<DiscoveredServer>() }
        val discovery = remember { ServerDiscovery(this@MainActivity) }
        var discoveryMessage by remember { mutableStateOf("Searching for ChanduLAN servers...") }
        var api by remember { mutableStateOf<Api?>(null) }
        var connectedTokenKey by remember { mutableStateOf("") }
        var connectedServerId by remember { mutableStateOf(prefs.getString("connected_server_id", null)) }
        var connectionStatus by remember { mutableStateOf("Disconnected") }
        var reconnectRefresh by remember { mutableIntStateOf(0) }
        var stack by remember { mutableStateOf(listOf<Entry>()) }
        var entries by remember { mutableStateOf(listOf<Entry>()) }
        var query by remember { mutableStateOf("") }
        var sort by remember { mutableStateOf("name") }
        var total by remember { mutableIntStateOf(0) }
        var job by remember { mutableStateOf<Job?>(null) }
        var themeMode by remember { mutableStateOf(prefs.getString("theme", "system") ?: "system") }
        val dark = when (themeMode) {
            "dark" -> true
            "light" -> false
            else -> androidx.compose.foundation.isSystemInDarkTheme()
        }

        MaterialTheme(colorScheme = if (dark) darkColorScheme() else lightColorScheme()) {
            Surface(Modifier.fillMaxSize()) {
                fun load(more: Boolean = false) {
                    val a = api ?: return
                    val here = stack.lastOrNull()
                    val offset = if (more) entries.size else 0
                    job?.cancel()
                    if (!more) entries = emptyList()
                    job = scope.launch {
                        try {
                            val found = withContext(Dispatchers.IO) {
                                var count = 0
                                val list = if (query.isNotBlank()) {
                                    val r = JSONArray(a.request(a.url("search", "q" to query)))
                                    List(r.length()) { r.getJSONObject(it) }.map {
                                        Entry(it.getString("directory_id"), it.getString("path"), it.getString("name"), it.getBoolean("is_dir"))
                                    }
                                } else if (here == null) {
                                    val r = JSONArray(a.request(a.url("shared-directories")))
                                    List(r.length()) { r.getJSONObject(it) }.map { Entry(it.getString("id"), "", it.getString("name"), true) }
                                } else {
                                    val r = JSONObject(a.request(a.url("files", "directory_id" to here.share, "path" to here.path, "sort" to sort, "offset" to "$offset")))
                                    count = r.getInt("total")
                                    val items = r.getJSONArray("items")
                                    List(items.length()) { items.getJSONObject(it) }.map {
                                        Entry(here.share, it.getString("path"), it.getString("name"), it.getBoolean("is_dir"), it.getLong("size"))
                                    }
                                }
                                list to count
                            }
                            entries = if (more) entries + found.first else found.first
                            total = found.second
                        } catch (x: CancellationException) { throw x }
                        catch (x: Exception) { toast(x.message) }
                    }
                }

                fun connect() {
                    val selectedHost = host.trim()
                    val selectedPort = port.trim()
                    val suppliedPassword = password
                    val candidate = Api("http://$selectedHost:$selectedPort")
                    scope.launch {
                        try {
                            val identityAndTokenKey = withContext(Dispatchers.IO) {
                                // Health is unauthenticated: identify the server before selecting its saved token.
                                val health = JSONObject(candidate.request(candidate.url("health")))
                                check(health.optString("status") == "ok") { "Server health check failed." }
                                val serverId = health.optString("server_id").takeIf { it.isNotBlank() }
                                val identityKey = serverId?.let { "token@server:$it" }
                                val legacyKey = "token@${candidate.base}"
                                if (suppliedPassword.isNotEmpty()) {
                                    val body = JSONObject().put("password", suppliedPassword).put("device_name", Build.MODEL)
                                    candidate.token = JSONObject(candidate.request(candidate.url("auth/login"), body)).getString("token")
                                } else {
                                    candidate.token = (identityKey?.let { prefs.getString(it, "") }?.takeIf { it.isNotBlank() }
                                        ?: prefs.getString(legacyKey, "").orEmpty())
                                    check(candidate.token.isNotBlank()) { "Enter your server password to connect." }
                                }
                                candidate.request(candidate.url("shared-directories"))
                                (identityKey ?: legacyKey) to serverId
                            }
                            val (key, serverId) = identityAndTokenKey
                            val editor = prefs.edit().putString("host", selectedHost).putString("port", selectedPort).putString(key, candidate.token)
                            if (serverId != null) editor.remove("token@${candidate.base}").putString("connected_server_id", serverId)
                            else editor.remove("connected_server_id")
                            editor.apply()
                            connectedTokenKey = key
                            connectedServerId = serverId
                            connectionStatus = "Connected"
                            password = ""
                            api = candidate
                            stack = emptyList()
                            query = ""
                            load()
                        } catch (x: Exception) { toast(x.message) }
                    }
                }

                // Keep mDNS discovery active on the connection screen and while browsing.
                val latestDiscoveryHandler by rememberUpdatedState<(List<DiscoveredServer>) -> Unit> { found ->
                    discoveredServers.clear()
                    discoveredServers.addAll(found)
                    discoveryMessage = if (found.isEmpty()) "No servers found yet. Make sure your laptop server is running and both devices are on the same Wi-Fi." else "${found.size} server(s) found"
                }
                DisposableEffect(discovery) {
                    discovery.start { found -> latestDiscoveryHandler(found) }
                    onDispose { discovery.stop() }
                }
                val latestDiscoveredServers by rememberUpdatedState(discoveredServers.toList())
                val latestConnectedServerId by rememberUpdatedState(connectedServerId)

                // Monitor the paired server and recover its new address after router/DHCP changes.
                LaunchedEffect(api) {
                    var monitored = api ?: return@LaunchedEffect
                    var retryDelay = 2000L
                    while (isActive && api === monitored) {
                        delay(5000L)
                        if (api !== monitored) break
                        val expectedId = latestConnectedServerId
                        val healthy = withContext(Dispatchers.IO) {
                            try {
                                val health = JSONObject(monitored.request(monitored.url("health")))
                                health.optString("status") == "ok" &&
                                    (expectedId.isNullOrBlank() || health.optString("server_id") == expectedId)
                            } catch (_: Exception) { false }
                        }
                        if (healthy) {
                            connectionStatus = "Connected"
                            retryDelay = 2000L
                            continue
                        }

                        connectionStatus = "Connection lost — searching for paired server..."
                        var recovered = false
                        while (isActive && api === monitored && !recovered) {
                            val pairedId = latestConnectedServerId
                            // Never auto-switch to an unrelated server. A stable server UUID is required
                            // before accepting a different IP address.
                            val discovered = pairedId?.takeIf { it.isNotBlank() }?.let { id ->
                                latestDiscoveredServers.firstOrNull { it.serverId == id }
                            }
                            if (discovered != null) {
                                val replacement = Api("http://${discovered.host}:${discovered.port}", monitored.token)
                                val valid = withContext(Dispatchers.IO) {
                                    try {
                                        val health = JSONObject(replacement.request(replacement.url("health")))
                                        health.optString("status") == "ok" && health.optString("server_id") == pairedId &&
                                            runCatching { replacement.request(replacement.url("shared-directories")); true }.getOrDefault(false)
                                    } catch (_: Exception) { false }
                                }
                                if (valid) {
                                    host = discovered.host
                                    port = discovered.port.toString()
                                    prefs.edit().putString("host", discovered.host).putString("port", discovered.port.toString()).apply()
                                    api = replacement
                                    connectionStatus = "Connected"
                                    entries = emptyList()
                                    reconnectRefresh++
                                    recovered = true
                                    break
                                }
                            }

                            // The server may have restarted at the same address.
                            val oldEndpointValid = withContext(Dispatchers.IO) {
                                try {
                                    val health = JSONObject(monitored.request(monitored.url("health")))
                                    val identityMatches = pairedId.isNullOrBlank() || health.optString("server_id") == pairedId
                                    health.optString("status") == "ok" && identityMatches &&
                                        runCatching { monitored.request(monitored.url("shared-directories")); true }.getOrDefault(false)
                                } catch (_: Exception) { false }
                            }
                            if (oldEndpointValid) {
                                connectionStatus = "Connected"
                                retryDelay = 2000L
                                recovered = true
                                break
                            }

                            connectionStatus = if (pairedId.isNullOrBlank())
                                "Offline — reconnecting to saved address (IP changes require reconnect)"
                            else if (latestDiscoveredServers.any { !it.serverId.isNullOrBlank() && it.serverId != pairedId })
                                "Different server detected — waiting for paired server..."
                            else "Reconnecting to paired server..."
                            delay(retryDelay)
                            retryDelay = (retryDelay * 2).coerceAtMost(30000L)
                        }
                        if (api !== monitored) break
                        if (recovered) retryDelay = 2000L
                    }
                }

                LaunchedEffect(reconnectRefresh) {
                    if (reconnectRefresh > 0 && api != null) load()
                }

                val a = api
                if (a == null) {
                    Box(Modifier.fillMaxSize().padding(24.dp), contentAlignment = Alignment.Center) {
                        Card(Modifier.fillMaxWidth().widthIn(max = 440.dp), shape = RoundedCornerShape(24.dp), elevation = CardDefaults.cardElevation(8.dp)) {
                            Column(Modifier.fillMaxWidth().padding(28.dp), horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(14.dp)) {
                                Icon(Icons.Outlined.Lan, null, Modifier.size(52.dp), tint = MaterialTheme.colorScheme.primary)
                                Text("ChanduLAN", style = MaterialTheme.typography.headlineLarge, fontWeight = FontWeight.Bold)
                                Text("Secure file sharing over your local network", style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                Spacer(Modifier.height(8.dp))
                                OutlinedTextField(host, { host = it }, Modifier.fillMaxWidth(), label = { Text("Server IP address") }, singleLine = true)
                                OutlinedTextField(port, { port = it }, Modifier.fillMaxWidth(), label = { Text("Port") }, singleLine = true)
                                OutlinedTextField(password, { password = it }, Modifier.fillMaxWidth(), label = { Text("Server password") }, visualTransformation = PasswordVisualTransformation(), singleLine = true)
                                Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                                    Text("Nearby servers", style = MaterialTheme.typography.titleSmall, modifier = Modifier.weight(1f))
                                    TextButton(onClick = {
                                        discoveryMessage = "Restarting mDNS discovery..."
                                        discovery.restart()
                                    }) { Text("Scan again") }
                                }
                                Text(discoveryMessage, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                if (discoveredServers.isNotEmpty()) {
                                    LazyColumn(Modifier.fillMaxWidth().heightIn(max = 150.dp)) {
                                        items(discoveredServers, key = { it.name }) { server ->
                                            TextButton(
                                                onClick = { host = server.host; port = server.port.toString() },
                                                modifier = Modifier.fillMaxWidth()
                                            ) {
                                                Column(Modifier.fillMaxWidth()) {
                                                    Text(server.name, fontWeight = FontWeight.SemiBold)
                                                    Text("${server.host}:${server.port}" + (server.serverId?.let { "  •  ID ${it.take(8)}" } ?: ""), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                                }
                                            }
                                        }
                                    }
                                }
                                Button({ connect() }, Modifier.fillMaxWidth().height(50.dp)) { Text("Connect") }
                                Text("Theme", style = MaterialTheme.typography.labelLarge)
                                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                    FilterChip(themeMode == "system", { themeMode = "system"; prefs.edit().putString("theme", themeMode).apply() }, label = { Text("System") })
                                    FilterChip(themeMode == "light", { themeMode = "light"; prefs.edit().putString("theme", themeMode).apply() }, label = { Text("Light") })
                                    FilterChip(themeMode == "dark", { themeMode = "dark"; prefs.edit().putString("theme", themeMode).apply() }, label = { Text("Dark") })
                                }
                            }
                        }
                    }
                } else {
                    BackHandler(stack.isNotEmpty()) { stack = stack.dropLast(1); query = ""; load() }
                    Column(Modifier.fillMaxSize().safeDrawingPadding().padding(horizontal = 12.dp)) {
                        Row(Modifier.fillMaxWidth().padding(vertical = 8.dp), verticalAlignment = Alignment.CenterVertically) {
                            Column(Modifier.weight(1f)) {
                                Text("ChanduLAN", style = MaterialTheme.typography.titleLarge, fontWeight = FontWeight.Bold)
                                Text((listOf("Shares") + stack.map { it.name }).joinToString("  /  "), style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant, maxLines = 1)
                                Text(connectionStatus, style = MaterialTheme.typography.labelSmall,
                                    color = if (connectionStatus == "Connected") Color(0xFF2E7D32) else MaterialTheme.colorScheme.error)
                            }
                            var menu by remember { mutableStateOf(false) }
                            Box {
                                IconButton({ menu = true }) { Icon(Icons.Outlined.Palette, "Theme") }
                                DropdownMenu(menu, { menu = false }) {
                                    listOf("system", "light", "dark").forEach { mode ->
                                        DropdownMenuItem(text = { Text(mode.replaceFirstChar { it.uppercase() }) }, onClick = {
                                            themeMode = mode
                                            prefs.edit().putString("theme", mode).apply()
                                            menu = false
                                        })
                                    }
                                }
                            }
                            IconButton({
                                job?.cancel()
                                if (connectedTokenKey.isNotBlank()) prefs.edit().remove(connectedTokenKey).apply()
                                prefs.edit().remove("token@${a.base}").apply()
                                connectedTokenKey = ""
                                connectedServerId = null
                                connectionStatus = "Disconnected"
                                prefs.edit().remove("connected_server_id").apply()
                                api = null
                                stack = emptyList()
                                entries = emptyList()
                                query = ""
                                password = ""
                            }) { Icon(Icons.Outlined.Logout, "Disconnect") }
                        }
                        HorizontalDivider()
                        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(4.dp), verticalAlignment = Alignment.CenterVertically) {
                            TextButton({ stack = emptyList(); query = ""; load() }) { Text("Home") }
                            TextButton({ load() }) { Text("Refresh") }
                            TextButton({ sort = mapOf("name" to "size", "size" to "modified", "modified" to "name")[sort]!!; load() }) { Text("Sort: $sort") }
                        }
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            OutlinedTextField(query, { query = it }, Modifier.weight(1f), label = { Text("Search files and folders") }, singleLine = true)
                            TextButton({ load() }) { Text("Search") }
                        }
                        TextButton({ startActivity(Intent(DownloadManager.ACTION_VIEW_DOWNLOADS)) }) { Text("View downloads") }
                        Downloads.Panel(a)
                        LazyColumn(Modifier.weight(1f), contentPadding = PaddingValues(bottom = 16.dp)) {
                            items(entries, key = { it.share + ":" + it.path }) { e ->
                                val visual = fileVisual(e.name, e.dir)
                                Row(Modifier.fillMaxWidth().clickable {
                                    if (e.dir) { stack = stack + e; query = ""; load() }
                                    else if (isStreamable(e.name)) { playStream(a, e) }
                                    else { openFile(a, e) }
                                }.padding(vertical = 9.dp), verticalAlignment = Alignment.CenterVertically) {
                                    Icon(visual.icon, null, Modifier.size(32.dp), tint = visual.tint)
                                    Spacer(Modifier.width(12.dp))
                                    Column(Modifier.weight(1f)) {
                                        Text(e.name, style = MaterialTheme.typography.bodyLarge, maxLines = 2)
                                        if (!e.dir && e.size >= 0) Text(ByteFormat.format(e.size), style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                        else if (e.dir) Text("Folder", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                    }
                                    
                                    if (!e.dir) {
                                        TextButton({
                                            if (isStreamable(e.name)) playStream(a, e) else openFile(a, e)
                                        }) { Text(if (isStreamable(e.name)) "Play" else "Open") }
                                    }
                                    TextButton({ download(a, e, connectedTokenKey) }) { Text(if (e.dir) "ZIP" else "Get") }
                                }
                                HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant.copy(alpha = 0.45f))
                            }
                            if (query.isBlank() && entries.size < total) item { Button({ load(true) }, Modifier.fillMaxWidth()) { Text("Load more") } }
                        }
                    }
                }
            }
        }
    }
}
