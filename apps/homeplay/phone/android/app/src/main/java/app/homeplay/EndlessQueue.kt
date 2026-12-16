// SPDX-License-Identifier: AGPL-3.0-or-later
package app.homeplay

import android.util.Log
import androidx.media3.common.C
import androidx.media3.common.MediaItem
import androidx.media3.common.MediaMetadata
import androidx.media3.common.Player
import java.io.IOException
import java.util.concurrent.Executor

/** Whether a queue that never ends should read more, with [left] songs to come. */
fun wantsMore(left: Int) = left <= 5

/**
 * Keeps a queue that never ends going: near its end, more is read (after [wanderFrom]'s song) and added, spread. It lives with the
 * player in the service, so it goes on with the screen off. Nothing is kept between readings; one that brings nothing
 * new is the end of that queue. [read] runs on [background], the player is only touched on [main].
 */
class EndlessQueue(
    private val player: Player,
    private val read: (link: String, after: Song) -> List<Song>,
    private val background: Executor,
    private val main: Executor,
) : Player.Listener {
    private var reading = false
    private var ended: String? = null

    // What was done with the songs of this queue, so that it wanders only from songs listened to
    private var playing: Song? = null
    private val heard = mutableListOf<Song>()
    private val skipped = mutableSetOf<String>()

    override fun onMediaItemTransition(mediaItem: MediaItem?, reason: Int) {
        playing?.let {
            when (reason) {
                Player.MEDIA_ITEM_TRANSITION_REASON_AUTO, Player.MEDIA_ITEM_TRANSITION_REASON_REPEAT -> heard += it
                Player.MEDIA_ITEM_TRANSITION_REASON_SEEK -> skipped += it.address
            }
        }
        playing = mediaItem?.let(::songOf)
    }

    override fun onPlaylistMetadataChanged(mediaMetadata: MediaMetadata) {
        heard.clear()
        skipped.clear()
        playing = player.currentMediaItem?.let(::songOf)
    }

    override fun onEvents(player: Player, events: Player.Events) {
        if (events.containsAny(Player.EVENT_MEDIA_ITEM_TRANSITION, Player.EVENT_TIMELINE_CHANGED, Player.EVENT_PLAYLIST_METADATA_CHANGED,
                Player.EVENT_SHUFFLE_MODE_ENABLED_CHANGED)) check()
    }

    private fun queue() = player.playlistMetadata.description?.toString()

    private fun left(): Int {
        val songs = player.currentTimeline
        var at = player.currentMediaItemIndex
        var left = 0
        while (left <= 5) {
            at = songs.getNextWindowIndex(at, Player.REPEAT_MODE_OFF, player.shuffleModeEnabled).takeIf { it != C.INDEX_UNSET } ?: break
            left++
        }
        return left
    }

    private fun check() {
        val link = queue()
        if (reading || link == null || link == ended || !WebSources.endless(link) || player.mediaItemCount == 0 || !wantsMore(left())) return
        val have = List(player.mediaItemCount) { songOf(player.getMediaItemAt(it)) }
        val after = wanderFrom(have, heard, skipped)
        reading = true
        background.execute {
            val read =
                try {
                    read(link, after)
                } catch (e: IOException) {
                    Log.w("EndlessQueue", "Couldn't read more of $link", e)
                    null
                }
            main.execute {
                reading = false
                if (read == null || queue() != link) return@execute
                val fresh = nextSongs(List(player.mediaItemCount) { songOf(player.getMediaItemAt(it)) }, read)
                if (fresh.isEmpty()) ended = link else player.addMediaItems(fresh.map { playable(itemOf(it)) })
            }
        }
    }
}
