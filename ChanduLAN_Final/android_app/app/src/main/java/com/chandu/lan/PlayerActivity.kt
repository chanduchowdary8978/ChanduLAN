@file:androidx.annotation.OptIn(androidx.media3.common.util.UnstableApi::class)
package com.chandu.lan

import android.os.Bundle
import android.widget.Toast
import androidx.activity.ComponentActivity
import androidx.media3.common.*
import androidx.media3.datasource.DefaultHttpDataSource
import androidx.media3.exoplayer.ExoPlayer
import androidx.media3.exoplayer.source.DefaultMediaSourceFactory
import androidx.media3.ui.PlayerView

class PlayerActivity : ComponentActivity() {
    private lateinit var player: ExoPlayer
    private val url by lazy { intent.getStringExtra("url")!! }
    private val prefs by lazy { getSharedPreferences("positions", MODE_PRIVATE) }

    override fun onCreate(state: Bundle?) {
        super.onCreate(state)
        val http = DefaultHttpDataSource.Factory()
            .setDefaultRequestProperties(mapOf("Authorization" to "Bearer ${intent.getStringExtra("token")}"))
        player = ExoPlayer.Builder(this).setMediaSourceFactory(DefaultMediaSourceFactory(http)).build()
        val view = PlayerView(this)
        view.player = player
        view.keepScreenOn = true
        view.setShowSubtitleButton(true)
        setContentView(view)
        player.addListener(object : Player.Listener {
            override fun onPlayerError(error: PlaybackException) {
                Toast.makeText(this@PlayerActivity, "Cannot play (${error.errorCodeName}). Press play to retry.", Toast.LENGTH_LONG).show()
            }
        })
        player.setMediaItem(MediaItem.fromUri(url), prefs.getLong(url, 0))
        player.prepare()
        player.play()
    }

    override fun onStop() {
        val ended = player.playbackState == Player.STATE_ENDED
        prefs.edit().putLong(url, if (ended) 0 else player.currentPosition).apply()
        player.pause()
        super.onStop()
    }

    override fun onDestroy() {
        player.release()
        super.onDestroy()
    }
}
