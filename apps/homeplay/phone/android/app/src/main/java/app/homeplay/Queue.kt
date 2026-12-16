// SPDX-License-Identifier: AGPL-3.0-or-later
package app.homeplay

import android.net.Uri
import android.os.Bundle
import androidx.media3.common.C
import androidx.media3.common.MediaItem
import androidx.media3.common.MediaMetadata
import androidx.media3.common.Player
import androidx.media3.common.Timeline

/** The phone's songs as a queue's address; a web playlist's is its link. */
const val PHONE = "phone"

/** What the player is doing, for the screens. [queue] is the address of what it plays, [index] the song's place in it. */
data class Now(
    val queue: String?,
    val queueName: String,
    val index: Int,
    val song: Song,
    val playing: Boolean,
    val failed: Boolean,
    val shuffle: Boolean,
    val repeat: Int,
)

/** How far into the song it is. The length is 0 until it is known. */
data class Progress(val positionMs: Long = 0, val lengthMs: Long = 0)

fun nowOf(player: Player): Now? {
    val song = player.currentMediaItem ?: return null
    return Now(
        queue = player.playlistMetadata.description?.toString(),
        queueName = player.playlistMetadata.title?.toString().orEmpty(),
        index = player.currentMediaItemIndex,
        song = songOf(song),
        playing = player.playWhenReady && player.playbackState != Player.STATE_ENDED,
        failed = player.playerError != null && !player.playWhenReady,
        shuffle = player.shuffleModeEnabled,
        repeat = player.repeatMode,
    )
}

fun progressOf(player: Player) = Progress(player.currentPosition, player.duration.takeIf { it != C.TIME_UNSET } ?: 0)

private const val TRACK = "track"

fun itemOf(song: Song): MediaItem {
    val about =
        MediaMetadata.Builder()
            .setTitle(song.title)
            .setArtist(song.artist)
            .setAlbumTitle(song.album)
            .setArtworkUri(song.cover?.let(Uri::parse))
            .setExtras(Bundle().apply { putInt(TRACK, song.track) })
            .build()
    return MediaItem.Builder().setMediaId(song.address).setMediaMetadata(about).build()
}

/** The same song for the player itself: addresses are stripped on the way from the app to its service, ids aren't. */
fun playable(item: MediaItem): MediaItem = item.buildUpon().setUri(item.mediaId).build()

fun songOf(item: MediaItem): Song {
    val about = item.mediaMetadata
    return Song(
        item.mediaId,
        about.title?.toString().orEmpty(),
        about.artist?.toString().orEmpty(),
        about.albumTitle?.toString().orEmpty(),
        about.extras?.getInt(TRACK) ?: 0,
        about.artworkUri?.toString(),
    )
}

/** Whether the player's queue is exactly these songs. */
fun Player.holds(songs: List<Song>) = mediaItemCount == songs.size && songs.indices.all { getMediaItemAt(it).mediaId == songs[it].address }

/** The places in the queue of the songs to come, at most [MOST_NEXT]. Repeating one song doesn't change what Next plays. */
fun upNext(queue: Timeline, current: Int, repeat: Int, shuffle: Boolean): List<Int> {
    if (current >= queue.windowCount) return emptyList()
    val mode = if (repeat == Player.REPEAT_MODE_ALL) repeat else Player.REPEAT_MODE_OFF
    return generateSequence(current) { queue.getNextWindowIndex(it, mode, shuffle).takeIf { next -> next != C.INDEX_UNSET && next != current } }
        .drop(1)
        .take(MOST_NEXT)
        .toList()
}

private const val MOST_NEXT = 100

/** What the full player offers for the song: a radio, or saving the radio (a playlist that never ends) playing. */
enum class RadioState { RADIO, STARTING, SAVE, SAVING, SAVED }

/** Nothing for a song with no radio, as the phone's songs. */
fun radioState(now: Now, saved: List<SavedPlaylist>, starting: Boolean, saving: Boolean): RadioState? =
    when {
        WebSources.endless(now.queue) ->
            when {
                saved.any { it.link == now.queue } -> RadioState.SAVED
                saving -> RadioState.SAVING
                else -> RadioState.SAVE
            }
        WebSources.radioLink(now.song.address) == null -> null
        starting -> RadioState.STARTING
        else -> RadioState.RADIO
    }

fun nextRepeat(mode: Int) =
    when (mode) {
        Player.REPEAT_MODE_OFF -> Player.REPEAT_MODE_ALL
        Player.REPEAT_MODE_ALL -> Player.REPEAT_MODE_ONE
        else -> Player.REPEAT_MODE_OFF
    }
