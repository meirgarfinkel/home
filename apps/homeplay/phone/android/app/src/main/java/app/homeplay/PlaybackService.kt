// SPDX-License-Identifier: AGPL-3.0-or-later
package app.homeplay

import kotlinx.coroutines.runBlocking
import android.app.PendingIntent
import android.content.Intent
import android.net.Uri
import androidx.annotation.OptIn
import androidx.media3.common.AudioAttributes
import androidx.media3.common.C
import androidx.media3.common.MediaItem
import androidx.media3.common.PlaybackException
import androidx.media3.common.Player
import androidx.media3.common.util.Log
import androidx.media3.common.util.UnstableApi
import androidx.media3.datasource.DefaultDataSource
import androidx.media3.datasource.DefaultHttpDataSource
import androidx.media3.datasource.ResolvingDataSource
import androidx.media3.exoplayer.ExoPlayer
import androidx.media3.exoplayer.source.DefaultMediaSourceFactory
import androidx.media3.session.DefaultMediaNotificationProvider
import androidx.media3.session.MediaSession
import androidx.media3.session.MediaSessionService
import androidx.core.content.ContextCompat
import com.google.common.util.concurrent.Futures
import com.google.common.util.concurrent.ListenableFuture
import java.util.concurrent.Executors

/** Plays the songs. A foreground service with a wake lock, so Android lets it continue with the screen off. */
@OptIn(UnstableApi::class)
class PlaybackService : MediaSessionService() {
    private var session: MediaSession? = null
    private val reading = Executors.newSingleThreadExecutor()

    override fun onCreate() {
        super.onCreate()
        // A web song's address is its page; the real audio link is looked up when the player opens it. A phone song's
        // is the file itself.
        val http = DefaultHttpDataSource.Factory().setUserAgent(USER_AGENT)
        val source =
            ResolvingDataSource.Factory(DefaultDataSource.Factory(this, http)) { spec ->
                val address = spec.uri.toString()
                val web = WebSources.of(address) ?: return@Factory spec
                // (the player handles a song it can't read as an IOException)
                val audio = try {
                    runBlocking { web.audio(address) }
                } catch (e: WebProblem) {
                    throw java.io.IOException(e.message, e)
                }
                val direct = spec.withUri(Uri.parse(audio.url)).withAdditionalHeaders(audio.headers)
                // The player asks for a range only when starting mid-song, and YouTube is too slow without one
                val fromStart = spec.position == 0L && spec.length == C.LENGTH_UNSET.toLong()
                if (fromStart) direct.withAdditionalHeaders(mapOf("Range" to "bytes=0-")) else direct
            }
        val music =
            AudioAttributes
                .Builder()
                .setUsage(C.USAGE_MEDIA)
                .setContentType(C.AUDIO_CONTENT_TYPE_MUSIC)
                .build()
        val player =
            ExoPlayer
                .Builder(this)
                .setMediaSourceFactory(DefaultMediaSourceFactory(source))
                .setAudioAttributes(music, true)
                .setHandleAudioBecomingNoisy(true)
                .setWakeMode(C.WAKE_MODE_NETWORK)
                .build()
        player.addListener(Events(player))
        player.addListener(ShuffleFromCurrent(player))
        val main = ContextCompat.getMainExecutor(this)
        player.addListener(EndlessQueue(player, { link, after -> runBlocking { WebSources.of(link)?.more(link, after).orEmpty() } }, reading, main))
        val open = PendingIntent.getActivity(this, 0, Intent(this, MainActivity::class.java), PendingIntent.FLAG_IMMUTABLE)
        session = MediaSession.Builder(this, player).setCallback(Callback()).setSessionActivity(open).build()
        setMediaNotificationProvider(DefaultMediaNotificationProvider(this).apply { setSmallIcon(R.drawable.ic_note) })
    }

    override fun onGetSession(controllerInfo: MediaSession.ControllerInfo) = session

    override fun onDestroy() {
        session?.run {
            player.release()
            release()
        }
        session = null
        reading.shutdownNow()
        super.onDestroy()
    }

    /** The app sends songs by id only (addresses are stripped on the way here), so the address is put back. */
    private class Callback : MediaSession.Callback {
        override fun onAddMediaItems(
            mediaSession: MediaSession,
            controller: MediaSession.ControllerInfo,
            mediaItems: MutableList<MediaItem>,
        ): ListenableFuture<MutableList<MediaItem>> =
            Futures.immediateFuture(mediaItems.map(::playable).toMutableList())
    }

    private class Events(private val player: Player) : Player.Listener {
        private val rule = FailureRule()

        override fun onIsPlayingChanged(isPlaying: Boolean) {
            if (isPlaying) rule.playing()
        }

        override fun onPlayerError(error: PlaybackException) {
            val song = player.currentMediaItem?.mediaId ?: return
            Log.w("PlaybackService", "Song failed: $song", error)
            WebSources.of(song)?.let { runBlocking { it.forget(song) } }
            when (rule.failed(song, player.hasNextMediaItem())) {
                FailureRule.Action.RETRY -> player.prepare()
                FailureRule.Action.SKIP -> {
                    player.seekToNextMediaItem()
                    player.prepare()
                }
                FailureRule.Action.STOP -> player.pause()
            }
        }
    }
}
