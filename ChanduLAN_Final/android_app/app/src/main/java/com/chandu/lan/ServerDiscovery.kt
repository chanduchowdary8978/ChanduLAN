package com.chandu.lan

import android.content.Context
import android.net.nsd.NsdManager
import android.net.nsd.NsdServiceInfo
import android.os.Handler
import android.os.Looper
import android.util.Log

data class DiscoveredServer(
    val name: String,
    val host: String,
    val port: Int,
    val serverId: String?
)

class ServerDiscovery(context: Context) {
    companion object {
        private const val TAG = "ChanduLAN-NSD"
        private const val SERVICE_TYPE = "_chandulan._tcp."
        private const val MAX_RETRY_MS = 30000L
    }

    private val manager = context.applicationContext
        .getSystemService(Context.NSD_SERVICE) as NsdManager
    private val handler = Handler(Looper.getMainLooper())
    private var listener: NsdManager.DiscoveryListener? = null
    private val servers = linkedMapOf<String, DiscoveredServer>()
    private var onChanged: ((List<DiscoveredServer>) -> Unit)? = null
    private var manuallyStopped = true
    private var retryDelayMs = 2000L
    private var retryRunnable: Runnable? = null
    private var discoveryGeneration = 0L

    @Synchronized
    fun start(onServersChanged: (List<DiscoveredServer>) -> Unit) {
        onChanged = onServersChanged
        manuallyStopped = false
        if (listener == null) startInternal()
    }

    /** Explicitly restarts discovery, useful after changing Wi-Fi/router. */
    @Synchronized
    fun restart() {
        if (onChanged == null) return
        manuallyStopped = false
        retryRunnable?.let(handler::removeCallbacks)
        retryRunnable = null
        val active = listener
        listener = null
        if (active != null) {
            try { manager.stopServiceDiscovery(active) }
            catch (error: Exception) { Log.w(TAG, "Could not stop old discovery", error) }
        }
        servers.clear()
        publish()
        retryDelayMs = 2000L
        startInternal()
    }

    @Synchronized
    fun stop() {
        manuallyStopped = true
        retryRunnable?.let(handler::removeCallbacks)
        retryRunnable = null
        val active = listener
        listener = null
        if (active != null) {
            try { manager.stopServiceDiscovery(active) }
            catch (error: Exception) { Log.w(TAG, "Discovery already stopped", error) }
        }
        servers.clear()
        onChanged = null
    }

    @Synchronized
    private fun startInternal() {
        if (manuallyStopped || listener != null || onChanged == null) return

        val generation = ++discoveryGeneration
        val discovery = object : NsdManager.DiscoveryListener {
            override fun onDiscoveryStarted(serviceType: String) {
                synchronized(this@ServerDiscovery) {
                    if (generation != discoveryGeneration) return
                    retryDelayMs = 2000L
                    retryRunnable?.let(handler::removeCallbacks)
                    retryRunnable = null
                }
                Log.d(TAG, "mDNS discovery started: $serviceType")
            }

            override fun onServiceFound(serviceInfo: NsdServiceInfo) {
                synchronized(this@ServerDiscovery) {
                    if (manuallyStopped || generation != discoveryGeneration || listener == null) return
                }
                if (!serviceInfo.serviceType.trimEnd('.').equals(SERVICE_TYPE.trimEnd('.'), true)) return
                if (!serviceInfo.serviceName.startsWith("ChanduLAN", true)) return
                try {
                    manager.resolveService(serviceInfo, object : NsdManager.ResolveListener {
                        override fun onResolveFailed(info: NsdServiceInfo, errorCode: Int) {
                            Log.w(TAG, "Could not resolve ${info.serviceName}: $errorCode")
                        }

                        override fun onServiceResolved(info: NsdServiceInfo) {
                            val address = info.host?.hostAddress ?: return
                            if (address == "0.0.0.0" || address == "127.0.0.1") return
                            synchronized(this@ServerDiscovery) {
                                if (manuallyStopped || generation != discoveryGeneration || listener == null) return
                                servers[info.serviceName] = DiscoveredServer(
                                    name = info.serviceName.removeSuffix("._chandulan._tcp.local."),
                                    host = address,
                                    port = info.port,
                                    serverId = info.attributes["server_id"]?.toString(Charsets.UTF_8)
                                )
                                publish()
                            }
                        }
                    })
                } catch (error: Exception) {
                    Log.w(TAG, "Could not resolve ${serviceInfo.serviceName}", error)
                }
            }

            override fun onServiceLost(serviceInfo: NsdServiceInfo) {
                synchronized(this@ServerDiscovery) {
                    if (manuallyStopped || generation != discoveryGeneration) return
                    if (servers.remove(serviceInfo.serviceName) != null) publish()
                }
            }

            override fun onDiscoveryStopped(serviceType: String) {
                Log.d(TAG, "mDNS discovery stopped")
            }

            override fun onStartDiscoveryFailed(serviceType: String, errorCode: Int) {
                Log.e(TAG, "mDNS discovery start failed: $errorCode")
                handleDiscoveryFailure(this)
            }

            override fun onStopDiscoveryFailed(serviceType: String, errorCode: Int) {
                Log.e(TAG, "mDNS discovery stop failed: $errorCode")
                try { manager.stopServiceDiscovery(this) } catch (_: Exception) { }
                handleDiscoveryFailure(this)
            }
        }

        listener = discovery
        try {
            manager.discoverServices(SERVICE_TYPE, NsdManager.PROTOCOL_DNS_SD, discovery)
        } catch (error: Exception) {
            Log.e(TAG, "Unable to start mDNS discovery", error)
            handleDiscoveryFailure(discovery)
        }
    }

    @Synchronized
    private fun handleDiscoveryFailure(failed: NsdManager.DiscoveryListener) {
        if (listener !== failed) return
        listener = null
        if (manuallyStopped || onChanged == null) return
        retryRunnable?.let(handler::removeCallbacks)
        val wait = retryDelayMs
        retryDelayMs = (retryDelayMs * 2).coerceAtMost(MAX_RETRY_MS)
        val retry = Runnable {
            synchronized(this@ServerDiscovery) {
                retryRunnable = null
                if (!manuallyStopped && listener == null && onChanged != null) startInternal()
            }
        }
        retryRunnable = retry
        handler.postDelayed(retry, wait)
    }

    private fun publish() {
        onChanged?.invoke(servers.values.sortedBy { it.name.lowercase() })
    }
}
