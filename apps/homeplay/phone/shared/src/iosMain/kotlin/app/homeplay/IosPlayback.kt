// SPDX-License-Identifier: AGPL-3.0-or-later
package app.homeplay

import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import kotlinx.cinterop.ExperimentalForeignApi
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.delay
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import platform.AVFAudio.AVAudioSession
import platform.AVFAudio.AVAudioSessionCategoryPlayback
import platform.AVFAudio.setActive
import platform.AVFoundation.AVPlayer
import platform.AVFoundation.AVPlayerItem
import platform.AVFoundation.AVPlayerItemDidPlayToEndTimeNotification
import platform.AVFoundation.AVPlayerItemErrorLogEvent
import platform.AVFoundation.errorLog
import platform.AVFoundation.AVPlayerItemStatusFailed
import platform.AVFoundation.AVURLAsset
import platform.AVFoundation.currentItem
import platform.AVFoundation.currentTime
import platform.AVFoundation.duration
import platform.AVFoundation.pause
import platform.AVFoundation.play
import platform.AVFoundation.rate
import platform.AVFoundation.replaceCurrentItemWithPlayerItem
import platform.AVFoundation.seekToTime
import platform.CoreMedia.CMTimeGetSeconds
import platform.CoreMedia.CMTimeMakeWithSeconds
import platform.Foundation.NSLog
import platform.Foundation.NSNotificationCenter
import platform.Foundation.NSOperationQueue
import platform.Foundation.NSURL
import platform.MediaPlayer.MPMediaItemPropertyAlbumTitle
import platform.MediaPlayer.MPMediaItemPropertyArtist
import platform.MediaPlayer.MPMediaItemPropertyPlaybackDuration
import platform.MediaPlayer.MPMediaItemPropertyTitle
import platform.MediaPlayer.MPNowPlayingInfoCenter
import platform.MediaPlayer.MPNowPlayingInfoPropertyElapsedPlaybackTime
import platform.MediaPlayer.MPNowPlayingInfoPropertyPlaybackRate
import platform.MediaPlayer.MPRemoteCommandCenter
import platform.MediaPlayer.MPRemoteCommandHandlerStatusSuccess
import platform.MediaPlayer.MPChangePlaybackPositionCommandEvent
import kotlin.math.roundToLong

/**
 * [Playback] on the iPhone: one AVPlayer, the queue kept by [SongQueue], each song's audio looked up as it comes up
 * (with the headers YouTube wants). It plays on with the screen off (the app's audio background mode) and answers the
 * lock screen's controls. A Mix is topped up near its end with the same rules as on Android.
 */
@OptIn(ExperimentalForeignApi::class)
class IosPlayback : Playback {
    private val player = AVPlayer()
    private val queue = SongQueue()
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.Main)
    private val failures = FailureRule()
    private var loading: Job? = null
    private var reading = false
    private var ended: String? = null
    private var wantsToPlay = false
    private var failed = false
    private var problem: String? = null // why the last song failed, for the screen
    private var knownLengthMs: Long? = null // the song's own length: its audio file's can be wrong (see heard)

    override var now by mutableStateOf<Now?>(null)
        private set
    override var progress by mutableStateOf(Progress())
        private set
    override var next by mutableStateOf<List<Pair<Int, Song>>>(emptyList())
        private set
    override var shuffle by mutableStateOf(false)
        private set

    init {
        AVAudioSession.sharedInstance().setCategory(AVAudioSessionCategoryPlayback, null)
        NSNotificationCenter.defaultCenter.addObserverForName(AVPlayerItemDidPlayToEndTimeNotification, null, NSOperationQueue.mainQueue) { note ->
            if (note?.`object` == player.currentItem) ended()
        }
        lockScreen()
        // Failures are noticed, and the lock screen kept up to date, twice a second
        scope.launch {
            while (isActive) {
                watch()
                delay(500)
            }
        }
    }

    private fun lockScreen() {
        val commands = MPRemoteCommandCenter.sharedCommandCenter()
        commands.playCommand.addTargetWithHandler { _ ->
            if (now?.playing != true) playPause()
            MPRemoteCommandHandlerStatusSuccess
        }
        commands.pauseCommand.addTargetWithHandler { _ ->
            if (now?.playing == true) playPause()
            MPRemoteCommandHandlerStatusSuccess
        }
        commands.togglePlayPauseCommand.addTargetWithHandler { _ ->
            playPause()
            MPRemoteCommandHandlerStatusSuccess
        }
        commands.nextTrackCommand.addTargetWithHandler { _ ->
            next()
            MPRemoteCommandHandlerStatusSuccess
        }
        commands.previousTrackCommand.addTargetWithHandler { _ ->
            previous()
            MPRemoteCommandHandlerStatusSuccess
        }
        commands.changePlaybackPositionCommand.addTargetWithHandler { event ->
            (event as? MPChangePlaybackPositionCommandEvent)?.let { seek((it.positionTime * 1000).roundToLong()) }
            MPRemoteCommandHandlerStatusSuccess
        }
    }

    private fun watch() {
        val item = player.currentItem
        if (item != null && item.status == AVPlayerItemStatusFailed && !failed) {
            // What the player met (often the web's answer, such as 403), for the phone's log
            val event = item.errorLog()?.events?.lastOrNull() as? AVPlayerItemErrorLogEvent
            problem = playerProblem(item.error?.localizedDescription, event?.errorStatusCode, event?.errorComment)
            NSLog("HomePlay: the player failed on %@: %@", queue.current()?.address ?: "", problem ?: "")
            failedSong()
        }
        tick()
        if (item != null && wantsToPlay && pastEnd(CMTimeGetSeconds(player.currentTime()).toMs(), knownLengthMs)) {
            ended()
            return
        }
        val song = queue.current() ?: return
        val info = mutableMapOf<Any?, Any?>(
            MPMediaItemPropertyTitle to song.title,
            MPMediaItemPropertyArtist to song.artist,
            MPMediaItemPropertyAlbumTitle to song.album,
            MPNowPlayingInfoPropertyElapsedPlaybackTime to progress.positionMs / 1000.0,
            MPNowPlayingInfoPropertyPlaybackRate to if (player.rate > 0f) 1.0 else 0.0,
        )
        if (progress.lengthMs > 0) info[MPMediaItemPropertyPlaybackDuration] = progress.lengthMs / 1000.0
        MPNowPlayingInfoCenter.defaultCenter().nowPlayingInfo = info
    }

    /** Tells the screens what is now, and reads more of a Mix if it is near its end. */
    private fun changed() {
        val song = queue.current()
        now =
            song?.let {
                Now(queue.link, queue.name, queue.index, it, wantsToPlay, failed, queue.shuffled, queue.repeat, problem)
            }
        next = queue.upNext()
        shuffle = queue.shuffled
        topUp()
    }

    private fun topUp() {
        val link = queue.link ?: return
        if (reading || link == ended || !WebSources.endless(link) || queue.songs.isEmpty() || !wantsMore(queue.left())) return
        val after = wanderFrom(queue.songs, queue.heard, queue.skipped)
        reading = true
        scope.launch {
            val read =
                try {
                    WebSources.of(link)?.more(link, after)
                } catch (e: Exception) {
                    report("Couldn't read more of $link", e)
                    null
                }
            reading = false
            if (read == null || queue.link != link) return@launch
            val fresh = nextSongs(queue.songs, read)
            if (fresh.isEmpty()) ended = link else queue.add(fresh)
            changed()
        }
    }

    /** Looks the song's audio up and plays it, from the start. */
    private fun load() {
        loading?.cancel()
        player.pause()
        player.replaceCurrentItemWithPlayerItem(null)
        failed = false
        knownLengthMs = null
        progress = Progress()
        changed()
        val song = queue.current() ?: return
        loading =
            scope.launch {
                try {
                    val web = WebSources.of(song.address) ?: error("No platform for ${song.address}")
                    val audio = web.audio(song.address)
                    knownLengthMs = audio.lengthMs
                    val url = NSURL.URLWithString(audio.url) ?: error("Not an address")
                    val asset = AVURLAsset(url, mapOf<Any?, Any?>("AVURLAssetHTTPHeaderFieldsKey" to audio.headers))
                    player.replaceCurrentItemWithPlayerItem(AVPlayerItem(asset))
                    if (wantsToPlay) player.play()
                } catch (e: kotlinx.coroutines.CancellationException) {
                    throw e
                } catch (e: Exception) {
                    report("Couldn't play ${song.address}", e)
                    problem = e.message ?: e.toString()
                    failedSong()
                }
            }
    }

    private fun failedSong() {
        val song = queue.current() ?: return
        when (failures.failed(song.address, queue.left() > 0 || queue.repeat == Repeat.ALL)) {
            FailureRule.Action.RETRY -> scope.launch {
                WebSources.of(song.address)?.forget(song.address)
                load()
            }
            FailureRule.Action.SKIP -> if (queue.advance(auto = false)) load()
            FailureRule.Action.STOP -> {
                failed = true
                wantsToPlay = false
                player.pause()
                changed()
            }
        }
    }

    private fun ended() {
        failures.playing()
        if (queue.repeat == Repeat.ONE) {
            queue.advance(auto = true)
            player.seekToTime(CMTimeMakeWithSeconds(0.0, 1000))
            player.play()
            changed()
            return
        }
        if (queue.advance(auto = true)) {
            load()
        } else {
            wantsToPlay = false
            player.pause()
            changed()
        }
    }

    override fun songs() = queue.songs

    override fun play(queue: String, name: String, songs: List<Song>, index: Int) {
        AVAudioSession.sharedInstance().setActive(true, null)
        wantsToPlay = true
        problem = null
        if (this.queue.link == queue && this.queue.songs == songs) {
            this.queue.jump(index)
        } else {
            ended = null
            this.queue.play(queue, name, songs, index)
        }
        load()
    }

    override fun startRadio(radio: Radio) {
        queue.startRadio(radio)
        ended = null
        changed()
    }

    override fun add(songs: List<Song>) {
        queue.add(songs)
        changed()
    }

    override fun playPause() {
        if (queue.current() == null) return
        wantsToPlay = !wantsToPlay
        if (wantsToPlay) {
            AVAudioSession.sharedInstance().setActive(true, null)
            if (player.currentItem == null || failed) load() else player.play()
        } else {
            player.pause()
        }
        changed()
    }

    override fun next() {
        if (queue.advance(auto = false)) load()
    }

    override fun previous() {
        // As on Android: a few seconds in, back to the song's start; at its start, the song before
        if (progress.positionMs > 3000) {
            seek(0)
            return
        }
        queue.previous()
        load()
    }

    override fun seek(positionMs: Long) {
        player.seekToTime(CMTimeMakeWithSeconds(positionMs / 1000.0, 1000))
        progress = progress.copy(positionMs = positionMs)
    }

    override fun shuffle(on: Boolean) {
        queue.shuffle(on)
        changed()
    }

    override fun repeat(mode: Repeat) {
        queue.repeat = mode
        changed()
    }

    override fun jump(index: Int) {
        wantsToPlay = true
        queue.jump(index)
        load()
    }

    override fun tick() {
        val item = player.currentItem ?: return
        progress = heard(CMTimeGetSeconds(player.currentTime()).toMs(), CMTimeGetSeconds(item.duration).toMs(), knownLengthMs)
    }

    private fun Double.toMs() = if (isFinite()) (this * 1000).roundToLong() else 0
}
