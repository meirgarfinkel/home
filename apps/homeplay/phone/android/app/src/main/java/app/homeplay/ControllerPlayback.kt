// SPDX-License-Identifier: AGPL-3.0-or-later
package app.homeplay

import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.media3.common.MediaMetadata
import androidx.media3.common.Player
import androidx.media3.session.MediaController

/** [Playback] over the playback service's media session, while the screen is connected to it. */
class ControllerPlayback : Playback {
    private var controller: MediaController? = null
    private val listener =
        object : Player.Listener {
            override fun onEvents(player: Player, events: Player.Events) {
                read()
                if (events.containsAny(Player.EVENT_TIMELINE_CHANGED, Player.EVENT_MEDIA_ITEM_TRANSITION, Player.EVENT_POSITION_DISCONTINUITY,
                        Player.EVENT_REPEAT_MODE_CHANGED, Player.EVENT_SHUFFLE_MODE_ENABLED_CHANGED)) queue()
            }
        }

    override var now by mutableStateOf<Now?>(null)
        private set
    override var progress by mutableStateOf(Progress())
        private set
    override var next by mutableStateOf<List<Pair<Int, Song>>>(emptyList())
        private set

    // Kept here because the player only reports it once it has a song
    override var shuffle by mutableStateOf(false)
        private set

    /** The media session's controller, or null when the screen lets it go. */
    fun connect(to: MediaController?) {
        controller?.removeListener(listener)
        controller = to
        if (to == null) return
        to.addListener(listener)
        shuffle = to.shuffleModeEnabled
        read()
        queue()
    }

    private fun read() {
        val c = controller ?: return
        now = nowOf(c)
        progress = progressOf(c)
        now?.let { shuffle = it.shuffle }
    }

    private fun queue() {
        val c = controller ?: return
        val comes = upNext(c.currentTimeline, c.currentMediaItemIndex, c.repeatMode, c.shuffleModeEnabled)
        next = comes.map { it to songOf(c.getMediaItemAt(it)) }
    }

    override fun songs(): List<Song> {
        val c = controller ?: return emptyList()
        return List(c.mediaItemCount) { songOf(c.getMediaItemAt(it)) }
    }

    override fun play(queue: String, name: String, songs: List<Song>, index: Int) {
        val c = controller ?: return
        if (now?.queue == queue && c.holds(songs)) {
            c.seekTo(index, 0)
        } else {
            // The address goes along as the description, to know what is playing when the app is reopened
            c.setMediaItems(songs.map(::itemOf), index, 0)
            c.playlistMetadata = MediaMetadata.Builder().setTitle(name).setDescription(queue).build()
        }
        c.prepare()
        c.play()
    }

    override fun startRadio(radio: Radio) {
        val c = controller ?: return
        val current = c.currentMediaItemIndex
        if (c.mediaItemCount == 0 || current < 0) return
        val song = songOf(c.getMediaItemAt(current))
        c.removeMediaItems(current + 1, c.mediaItemCount)
        c.removeMediaItems(0, current)
        c.addMediaItems(nextSongs(listOf(song), radio.songs).map(::itemOf))
        c.playlistMetadata = MediaMetadata.Builder().setTitle(radio.name).setDescription(radio.link).build()
    }

    override fun add(songs: List<Song>) {
        controller?.addMediaItems(songs.map(::itemOf))
    }

    override fun playPause() {
        val c = controller ?: return
        if (now?.playing == true) {
            c.pause()
            return
        }
        if (c.playbackState == Player.STATE_IDLE) c.prepare()
        if (c.playbackState == Player.STATE_ENDED) c.seekTo(c.currentTimeline.getFirstWindowIndex(c.shuffleModeEnabled), 0)
        c.play()
    }

    override fun next() {
        controller?.seekToNextMediaItem()
    }

    override fun previous() {
        controller?.seekToPrevious()
    }

    override fun seek(positionMs: Long) {
        controller?.seekTo(positionMs)
        progress = progress.copy(positionMs = positionMs)
    }

    override fun shuffle(on: Boolean) {
        val c = controller ?: return
        c.shuffleModeEnabled = on
        shuffle = on
    }

    override fun repeat(mode: Repeat) {
        controller?.repeatMode = modeOf(mode)
    }

    override fun jump(index: Int) {
        controller?.run {
            seekTo(index, 0)
            prepare() // (after a failure the player has stopped)
            play()
        }
    }

    override fun tick() {
        controller?.let { progress = progressOf(it) }
    }
}
