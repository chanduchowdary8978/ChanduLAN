package com.chandu.lan

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.Context
import android.content.Intent
import android.os.Build
import android.os.IBinder
import androidx.core.app.NotificationCompat
import kotlinx.coroutines.*

/**
 * Keeps the process alive while downloads run and exposes batch controls
 * from the persistent notification. Transfer bytes are still written by Downloads.
 */
class TransferService : Service() {
    companion object {
        const val ACTION_START = "com.chandu.lan.transfer.START"
        const val ACTION_PAUSE_ALL = "com.chandu.lan.transfer.PAUSE_ALL"
        const val ACTION_RESUME_ALL = "com.chandu.lan.transfer.RESUME_ALL"
        const val ACTION_CANCEL_ALL = "com.chandu.lan.transfer.CANCEL_ALL"
        const val EXTRA_FILE = "transfer_file"
        private const val CHANNEL_ID = "chandulan_transfers"
        private const val NOTIFICATION_ID = 7101
    }

    private val serviceScope = CoroutineScope(SupervisorJob() + Dispatchers.Main.immediate)
    private var monitor: Job? = null

    override fun onCreate() {
        super.onCreate()
        createChannel()
        startForeground(NOTIFICATION_ID, notification("Preparing transfers"))
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        when (intent?.action) {
            ACTION_START -> {
                val file = intent.getStringExtra(EXTRA_FILE)
                if (!file.isNullOrBlank()) Downloads.startLocal(applicationContext, file)
            }
            ACTION_PAUSE_ALL -> Downloads.pauseAll(applicationContext)
            ACTION_RESUME_ALL -> Downloads.resumeAll(applicationContext)
            ACTION_CANCEL_ALL -> Downloads.cancelAll(applicationContext)
        }
        monitor?.cancel()
        monitor = serviceScope.launch {
            while (isActive) {
                val active = Downloads.activeTasks()
                if (active.isEmpty()) {
                    val pending = Downloads.pausedTasks()
                    if (pending.isEmpty()) {
                        stopForeground(STOP_FOREGROUND_REMOVE)
                        stopSelf()
                        break
                    }
                    updateNotification("No active transfers • ${pending.size} paused")
                    // Keep service only while there is at least one active transfer.
                    stopForeground(STOP_FOREGROUND_REMOVE)
                    stopSelf()
                    break
                }
                val total = active.size
                val label = if (total == 1) active.first().name else "$total active downloads"
                updateNotification(label)
                delay(1000)
            }
        }
        return START_NOT_STICKY
    }

    private fun createChannel() {
        if (Build.VERSION.SDK_INT >= 26) {
            val manager = getSystemService(NotificationManager::class.java)
            manager.createNotificationChannel(
                NotificationChannel(CHANNEL_ID, "File transfers", NotificationManager.IMPORTANCE_LOW).apply {
                    description = "Shows active ChanduLAN downloads"
                    setShowBadge(false)
                }
            )
        }
    }

    private fun notification(text: String): Notification {
        val openIntent = packageManager.getLaunchIntentForPackage(packageName)
        val openPending = openIntent?.let {
            PendingIntent.getActivity(this, 1, it, PendingIntent.FLAG_UPDATE_CURRENT or immutableFlag())
        }
        fun action(label: String, action: String, request: Int) =
            NotificationCompat.Action.Builder(
                0, label,
                PendingIntent.getService(
                    this, request, Intent(this, TransferService::class.java).setAction(action),
                    PendingIntent.FLAG_UPDATE_CURRENT or immutableFlag()
                )
            ).build()

        return NotificationCompat.Builder(this, CHANNEL_ID)
            .setSmallIcon(android.R.drawable.stat_sys_download)
            .setContentTitle("ChanduLAN transfers")
            .setContentText(text)
            .setContentIntent(openPending)
            .setOngoing(Downloads.activeTasks().isNotEmpty())
            .setOnlyAlertOnce(true)
            .addAction(action("Pause all", ACTION_PAUSE_ALL, 2))
            .addAction(action("Resume all", ACTION_RESUME_ALL, 3))
            .addAction(action("Cancel all", ACTION_CANCEL_ALL, 4))
            .build()
    }

    private fun immutableFlag() =
        if (Build.VERSION.SDK_INT >= 23) PendingIntent.FLAG_IMMUTABLE else 0

    private fun updateNotification(text: String) {
        getSystemService(NotificationManager::class.java).notify(NOTIFICATION_ID, notification(text))
    }

    override fun onDestroy() {
        monitor?.cancel()
        serviceScope.cancel()
        super.onDestroy()
    }

    override fun onBind(intent: Intent?): IBinder? = null
}
