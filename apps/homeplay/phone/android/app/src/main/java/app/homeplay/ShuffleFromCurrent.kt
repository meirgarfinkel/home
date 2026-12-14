// SPDX-License-Identifier: AGPL-3.0-or-later
package app.homeplay

import androidx.annotation.OptIn
import androidx.media3.common.Player
import androidx.media3.common.Timeline
import androidx.media3.common.util.UnstableApi
import androidx.media3.exoplayer.ExoPlayer
import androidx.media3.exoplayer.source.ShuffleOrder.DefaultShuffleOrder
import kotlin.random.Random

/**
 * Makes shuffle play every song. The player puts the current song anywhere in its random order and never plays the
 * ones before it, so whenever a song is picked the order is made again with that song first.
 */
@OptIn(UnstableApi::class)
class ShuffleFromCurrent(private val player: ExoPlayer) : Player.Listener {
    override fun onShuffleModeEnabledChanged(enabled: Boolean) {
        if (enabled) reshuffle()
    }

    override fun onTimelineChanged(timeline: Timeline, reason: Int) {
        // Reshuffling lands here too, but then the current song is already first
        val newPlaylist = reason == Player.TIMELINE_CHANGE_REASON_PLAYLIST_CHANGED
        if (newPlaylist && timeline.getFirstWindowIndex(true) != player.currentMediaItemIndex) reshuffle()
    }

    override fun onPositionDiscontinuity(old: Player.PositionInfo, new: Player.PositionInfo, reason: Int) {
        if (reason != Player.DISCONTINUITY_REASON_SEEK || old.mediaItemIndex == new.mediaItemIndex) return
        val songs = player.currentTimeline
        if (old.mediaItemIndex >= songs.windowCount) return
        val next = songs.getNextWindowIndex(old.mediaItemIndex, Player.REPEAT_MODE_OFF, true)
        val previous = songs.getPreviousWindowIndex(old.mediaItemIndex, Player.REPEAT_MODE_OFF, true)
        if (new.mediaItemIndex != next && new.mediaItemIndex != previous) reshuffle()
    }

    private fun reshuffle() {
        val count = player.mediaItemCount
        if (!player.shuffleModeEnabled || count == 0) return
        val current = player.currentMediaItemIndex
        val order = intArrayOf(current) + (0 until count).filter { it != current }.shuffled()
        player.setShuffleOrder(DefaultShuffleOrder(order, Random.nextLong()))
    }
}
